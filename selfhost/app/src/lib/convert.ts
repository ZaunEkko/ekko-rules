import { createHash, randomUUID, timingSafeEqual } from "node:crypto";
import { mkdir, readdir, writeFile, rm } from "node:fs/promises";
import * as http from "node:http";
import * as https from "node:https";
import { isIP, type LookupFunction } from "node:net";
import path from "node:path";
import {
  assertPublicHostname,
  parsePublicHttpUrl,
  redactUrl,
  type SafeUrl,
} from "./ssrf";
import {
  isSupportedTarget,
  targetDefinition,
  usesMihomoOutput,
  type MihomoTarget,
  type TargetFormat,
} from "./capabilities";
import {
  DEFAULT_CONVERT_OPTIONS,
  parseConvertOptions,
  type ConvertOptions,
} from "./options";
import { applyTargetOutputOptions } from "./output-options";
import { evaluateDeployment, type DeployMode } from "./deployment";
import {
  quoteCredentialsForClient,
  repairNodesForEngine,
} from "./node-compat";
import {
  findProxyProviderUrls,
  MAX_PROXY_PROVIDERS,
  stripProxyProviders,
} from "./proxy-providers";
import { parseRemoteConfigPresets } from "./remote-configs";
import { buildShadowrocketConfig } from "./shadowrocket";
import { preserveMihomoHosts } from "./mihomo-hosts";
import { parseSubscriptionSources } from "./subscription-sources";

export type ConvertRequest = {
  subscriptionUrls: string[];
  target: TargetFormat;
  options: ConvertOptions;
  accessPassword?: string;
};

export type ConvertResult = {
  filename: string;
  contentType: string;
  body: string;
  bytes: number;
  target: TargetFormat;
  requestId: string;
  subscriptionUserinfo?: string;
};

const SUBSCRIPTION_USERINFO_FIELDS = [
  "upload",
  "download",
  "total",
  "expire",
] as const;

export function sanitizeSubscriptionUserinfo(
  value: string | null,
): string | undefined {
  if (!value) return undefined;

  const fields = new Map<string, string>();
  for (const part of value.split(";")) {
    const separator = part.indexOf("=");
    if (separator < 1) continue;
    const key = part.slice(0, separator).trim().toLowerCase();
    const fieldValue = part.slice(separator + 1).trim();
    if (
      SUBSCRIPTION_USERINFO_FIELDS.includes(
        key as (typeof SUBSCRIPTION_USERINFO_FIELDS)[number],
      ) &&
      /^\d{1,20}$/.test(fieldValue)
    ) {
      fields.set(key, fieldValue);
    }
  }

  const normalized = SUBSCRIPTION_USERINFO_FIELDS.flatMap((key) => {
    const fieldValue = fields.get(key);
    return fieldValue === undefined ? [] : [`${key}=${fieldValue}`];
  });
  return normalized.length ? normalized.join("; ") : undefined;
}

/**
 * Some providers send their counters only as a STATUS line inside a base64
 * node list. That line must be removed before conversion, but its structured
 * traffic values can still supply the same standard response header.
 */
export function subscriptionUserinfoFromStatus(content: string): string | undefined {
  const text = decodeBase64NodeList(content) ?? content;
  const status = text
    .split(/\r?\n/)
    .find((line) => /^STATUS\s*=/i.test(line.trim()));
  if (!status) return undefined;
  const bytes = (label: string): string | undefined => {
    const match = status.match(
      new RegExp(`${label}:\\s*(\\d+(?:\\.\\d{1,3})?)\\s*(KB|MB|GB|TB)`, "iu"),
    );
    if (!match) return undefined;
    const unit = { KB: 1, MB: 2, GB: 3, TB: 4 }[
      match[2].toUpperCase() as "KB" | "MB" | "GB" | "TB"
    ];
    const value = Math.round(Number(match[1]) * 1024 ** unit);
    return Number.isSafeInteger(value) ? String(value) : undefined;
  };
  const upload = bytes("↑");
  const download = bytes("↓");
  const total = bytes("TOT");
  const date = status.match(/Expires:\s*(\d{4}-\d{2}-\d{2})\b/i)?.[1];
  const timestamp = date ? Date.parse(`${date}T00:00:00Z`) : NaN;
  const expire =
    Number.isFinite(timestamp) &&
    new Date(timestamp).toISOString().startsWith(date ?? "!")
      ? String(timestamp / 1000)
      : undefined;
  if (!upload || !download || !total || !expire) return undefined;
  return sanitizeSubscriptionUserinfo(`upload=${upload}; download=${download}; total=${total}; expire=${expire}`);
}

export function sanitizeSourceUserAgent(
  value: string | null | undefined,
): string | undefined {
  if (!value) return undefined;
  const trimmed = value.trim();
  if (!trimmed || trimmed.length > 256 || /[\u0000-\u001f\u007f]/.test(trimmed)) {
    return undefined;
  }
  return trimmed;
}

const DEFAULT_UPSTREAM_USER_AGENTS: Record<TargetFormat, string> = {
  clash: "clash.meta",
  singbox: "sing-box",
  // The native Shadowrocket config is assembled from a lossless Mihomo node
  // pass. Asking a provider as Shadowrocket can instead return a reduced legacy
  // list that has already discarded fields needed by that pass.
  shadowrocket: "clash.meta",
  surge: "Surge",
  quanx: "Quantumult X",
  loon: "Loon",
  surfboard: "Surfboard",
  quan: "Quantumult",
  mellow: "Mellow",
};

/**
 * What a client of the family each target's output is written for looks like.
 *
 * Passing the requesting client's own agent upstream buys something real: a
 * provider that answers only to clients it knows sees one, instead of seeing a
 * converter. But it buys that only while the client asking and the file being
 * built are the same family. Shadowrocket needs a lossless Mihomo node pass;
 * a provider that switches format by agent can instead answer with a legacy
 * node list that has already lost required fields. Measured
 * against one provider: as `clash.meta` a 49 KB Clash document, as
 * `Shadowrocket/2.2.70` a 22 KB base64 list, and the conversion fails on the
 * second.
 *
 * So the agent follows the output, not the caller — except when the caller is
 * already of the output's family, where passing it on keeps the first benefit
 * at no cost. Nobody has to know any of this: the field on the page is an
 * override for a provider with its own ideas, not a step in the flow.
 */
const CLIENT_FAMILY_PATTERNS: Record<TargetFormat, RegExp> = {
  clash: /clash|mihomo|meta|stash|flclash/i,
  // Its native config still depends on a lossless Mihomo node pass.
  shadowrocket: /clash|mihomo|meta/i,
  singbox: /sing-?box|sfa|sfi|sfm|sfw/i,
  surge: /surge/i,
  quanx: /quantumult\s*x/i,
  loon: /loon/i,
  surfboard: /surfboard/i,
  quan: /quantumult/i,
  mellow: /mellow/i,
};

/** The agent a target's own output is written for. */
export function defaultUpstreamUserAgent(target: TargetFormat): string {
  return DEFAULT_UPSTREAM_USER_AGENTS[target];
}

/**
 * The agents to try upstream, in order.
 *
 * Providers decide what to answer by who is asking, and they get it wrong in
 * both directions: one hands Stash an error page ("遇到了些问题，我们正在进行
 * 处理"), another hands Shadowrocket a legacy node list where the requested
 * output needs a Clash document. Both reached the visitor as a 502 that named
 * nothing, and neither is something a visitor could be expected to diagnose.
 *
 * So the agent is not a single guess: the first attempt suits the caller, and
 * the second is the client this target's own output is written for. An agent
 * the person typed is used alone — overriding this is exactly what they asked
 * for by typing it.
 */
export function upstreamUserAgentAttempts(
  target: TargetFormat,
  customValue: string | null | undefined,
  sourceValue: string | null | undefined,
): string[] {
  const chosen = selectUpstreamUserAgent(target, customValue, sourceValue);
  const fallback = defaultUpstreamUserAgent(target);
  if (sanitizeSourceUserAgent(customValue) || chosen === fallback) {
    return [chosen];
  }
  return [chosen, fallback];
}

export function selectUpstreamUserAgent(
  target: TargetFormat,
  customValue: string | null | undefined,
  sourceValue: string | null | undefined,
): string {
  const custom = sanitizeSourceUserAgent(customValue);
  if (custom) return custom;
  const source = sanitizeSourceUserAgent(sourceValue);
  if (
    source &&
    !/^Mozilla\/5\.0\b/i.test(source) &&
    CLIENT_FAMILY_PATTERNS[target].test(source)
  ) {
    return source;
  }
  return DEFAULT_UPSTREAM_USER_AGENTS[target];
}

export function isLoopbackBindHost(host: string): boolean {
  const normalized = host.trim().replace(/^\[|\]$/g, "").toLowerCase();
  return normalized === "127.0.0.1" || normalized === "::1" || normalized === "localhost";
}

export function normalizeSubscriptionBaseUrl(raw: string | undefined): {
  value: string;
  error: string;
} {
  const value = raw?.trim() || "";
  if (!value) return { value: "", error: "" };
  try {
    const parsed = new URL(value);
    if (
      (parsed.protocol !== "http:" && parsed.protocol !== "https:") ||
      parsed.username ||
      parsed.password ||
      (parsed.pathname !== "/" && parsed.pathname !== "") ||
      parsed.search ||
      parsed.hash
    ) {
      throw new Error("invalid base URL");
    }
    return { value: parsed.origin, error: "" };
  } catch {
    return {
      value: "",
      error: "LAN_BASE_URL must be an http(s) origin without a path or credentials.",
    };
  }
}

function envInt(name: string, fallback: number): number {
  const raw = process.env[name];
  if (!raw) return fallback;
  const value = Number(raw);
  return Number.isFinite(value) && value > 0 ? value : fallback;
}

const FIXED_CONFIG_PATH = "config/ekko-rules-selfhost.ini";
const CONVERSION_TIMED_OUT = "Conversion timed out.";

/**
 * `requestTextWithLimits` words its own timeout after the request label, so a
 * spent budget reaches a caller as either that or the conversion deadline.
 */
function isTimeoutFailure(error: unknown): boolean {
  return / timed out\.$/.test(publicErrorMessage(error));
}
/** A rule template is text; anything this large is not one. */
const REMOTE_CONFIG_MAX_BYTES = 1_048_576;
const REMOTE_CONFIG_CACHE_TTL_MS = 30 * 60_000;
/**
 * A refresh is shared between everyone who wants the same config, so it cannot
 * run on any one requester's clock: a caller that arrives with two seconds
 * left would otherwise cancel the fetch that a caller with a full budget is
 * waiting on. Each caller races its own budget against the shared work.
 */
const REMOTE_CONFIG_FETCH_TIMEOUT_MS = 15_000;
const REMOTE_CONFIG_CACHE_MAX_ENTRIES = 8;

/**
 * Pasted configs are fetched by the gateway rather than the engine, which
 * means the engine's own `cache_config` can no longer reuse them: it sees a
 * fresh per-request path every time. So the cache moves here, keyed by URL and
 * bounded in both age and count — one upstream fetch per config per half hour,
 * the same window the engine would have used.
 */
const remoteConfigCache = new Map<string, { body: string; expiresAt: number }>();

/**
 * One refresh per config at a time. Without this, every conversion that arrives
 * on a cold or just-expired entry starts its own upstream request for the same
 * file.
 */
const remoteConfigRefreshes = new Map<string, Promise<string>>();

/**
 * An expired entry is kept rather than dropped: if the refresh then fails, the
 * stale copy is still better than a failed conversion. This mirrors the
 * engine's own `serve_cache_on_fetch_fail`, which the gateway took over
 * responsibility for when it started fetching these itself.
 */
function readCachedRemoteConfig(
  url: string,
  nowMs = Date.now(),
): { body: string; fresh: boolean } | null {
  const hit = remoteConfigCache.get(url);
  if (!hit) return null;
  return { body: hit.body, fresh: hit.expiresAt > nowMs };
}

function cacheRemoteConfig(url: string, body: string, nowMs = Date.now()): void {
  // Eviction is by count only. Age decides freshness, not retention.
  remoteConfigCache.delete(url);
  while (remoteConfigCache.size >= REMOTE_CONFIG_CACHE_MAX_ENTRIES) {
    const oldest = remoteConfigCache.keys().next();
    if (oldest.done) break;
    remoteConfigCache.delete(oldest.value);
  }
  remoteConfigCache.set(url, {
    body,
    expiresAt: nowMs + REMOTE_CONFIG_CACHE_TTL_MS,
  });
}

function envIntAllowZero(name: string, fallback: number): number {
  const raw = process.env[name];
  if (raw === undefined || raw.trim() === "") return fallback;
  const value = Number(raw);
  return Number.isFinite(value) && value >= 0 ? Math.floor(value) : fallback;
}

function requiredEnv(name: string, fallback: string): string {
  const value = process.env[name];
  return value && value.trim() ? value.trim() : fallback;
}

export function getRuntimeConfig() {
  const accessPassword = process.env.ACCESS_PASSWORD?.trim() || "";
  const webBindHost = requiredEnv("WEB_BIND_HOST", "0.0.0.0");
  const lanAccessEnabled = !isLoopbackBindHost(webBindHost);
  const deployment = evaluateDeployment({
    mode: process.env.SELFHOST_MODE,
    accessPassword,
    publicBaseUrl: process.env.PUBLIC_BASE_URL,
    trustProxyHeaders: process.env.TRUST_PROXY_HEADERS,
    webBindHost,
    altOrigins: process.env.PUBLIC_ALT_ORIGINS,
  });
  const lanBaseUrl = normalizeSubscriptionBaseUrl(process.env.LAN_BASE_URL);
  // A public deployment exports its own origin; LAN_BASE_URL stays for the
  // personal computer / trusted LAN deployment.
  const subscriptionBaseUrl =
    deployment.mode === "lan"
      ? lanBaseUrl
      : {
          value: deployment.publicBaseUrl,
          error: deployment.publicBaseUrlError,
        };
  return {
    subconverterBaseUrl: requiredEnv(
      "SUBCONVERTER_BASE_URL",
      "http://127.0.0.1:25500",
    ).replace(/\/$/, ""),
    /*
     * What this image is, not what the rules are.
     *
     * The two are released on separate tags, so this number answers only for
     * the site. The rules answer for themselves: the engine image carries its
     * own version and the gateway reads it at runtime.
     */
    siteVersion: requiredEnv("EKKO_SITE_VERSION", "local"),
    subconverterVersion: requiredEnv(
      "SUBCONVERTER_VERSION",
      "v1.3.0",
    ),
    timeoutMs: envInt("CONVERT_TIMEOUT_MS", 30_000),
    maxSubscriptionBytes: envInt("MAX_SUBSCRIPTION_BYTES", 5_242_880),
    accessPassword,
    webBindHost,
    webPort: envInt("WEB_PORT", 8787),
    lanAccessEnabled,
    deployMode: deployment.mode as DeployMode,
    storedProfilesEnabled: deployment.storesProfiles,
    deploymentError: deployment.error,
    deploymentWarning: deployment.warning,
    altOrigins: deployment.altOrigins,
    trustProxyHeaders: deployment.trustProxyHeaders,
    manageRateLimitPerMinute: envIntAllowZero(
      "RATE_LIMIT_MANAGE_PER_MINUTE",
      deployment.mode === "public" ? 30 : 0,
    ),
    subscribeRateLimitPerMinute: envIntAllowZero(
      "RATE_LIMIT_SUBSCRIBE_PER_MINUTE",
      deployment.mode === "public" ? 60 : 0,
    ),
    subscriptionBaseUrl: subscriptionBaseUrl.value,
    subscriptionBaseUrlError: subscriptionBaseUrl.error,
    hostNetworkInfoPath: requiredEnv(
      "HOST_NETWORK_INFO_PATH",
      "/host-runtime/lan-address.json",
    ),
    fixedConfigPath: FIXED_CONFIG_PATH,
    remoteConfigs: parseRemoteConfigPresets(
      process.env.REMOTE_CONFIGS,
      FIXED_CONFIG_PATH,
      (process.env.THIRD_PARTY_REMOTE_CONFIGS || "").trim() !== "0",
    ),
    allowCustomRemoteConfig:
      (process.env.ALLOW_CUSTOM_REMOTE_CONFIG || "").trim() !== "0",
    // Gateway stores short-lived inputs here for its internal HTTP handoff route.
    profileDataDir: requiredEnv("PROFILE_DATA_DIR", "/data"),
    // Aggregate counters only, and only where the site is public enough for
    // them to mean anything.
    metricsEnabled:
      deployment.mode === "public" &&
      (process.env.PUBLIC_METRICS || "").trim() !== "0",
    sharedDir: requiredEnv("CONVERT_SHARED_DIR", "/shared"),
    sharedUrlPrefix: requiredEnv("CONVERT_SHARED_URL_PREFIX", "file:///shared"),
  };
}

export function authorizeLocalAccess(provided?: string): void {
  const runtime = getRuntimeConfig();
  if (runtime.deploymentError) {
    throw new Error(runtime.deploymentError);
  }
  // An open deployment stores nothing and its conversion entry is public by
  // design, so a password there would only half-close a door that is meant to
  // be open. ACCESS_PASSWORD stays the optional guard for the personal one.
  if (runtime.deployMode === "public") return;
  const expected = runtime.accessPassword;
  if (!expected) return;
  const providedDigest = createHash("sha256").update(provided ?? "").digest();
  const expectedDigest = createHash("sha256").update(expected).digest();
  if (!provided || !timingSafeEqual(providedDigest, expectedDigest)) {
    throw new Error("Access password required.");
  }
}

export function isJsonRequestContentType(value: string | null): boolean {
  const mediaType = (value ?? "").split(";", 1)[0].trim().toLowerCase();
  return (
    mediaType === "application/json" ||
    /^application\/[a-z0-9!#$&^_.+-]+\+json$/.test(mediaType)
  );
}

export function parseConvertRequest(input: unknown): ConvertRequest {
  if (!input || typeof input !== "object") {
    throw new Error("Request body must be a JSON object.");
  }
  const body = input as Record<string, unknown>;
  const subscriptionUrls = parseSubscriptionSources(body.subscriptionUrls, body.subscriptionUrl);
  const target = body.target;
  const convertOptions = parseConvertOptions(body.options);
  const accessPassword = body.accessPassword;

  if (typeof target !== "string" || !isSupportedTarget(target)) {
    throw new Error("A supported target is required.");
  }
  if (accessPassword !== undefined && typeof accessPassword !== "string") {
    throw new Error("accessPassword must be a string when provided.");
  }

  return {
    subscriptionUrls,
    target,
    options: convertOptions,
    accessPassword,
  };
}

type LimitedTextResponse = {
  ok: boolean;
  status: number;
  headers: Headers;
  body: string;
};

type LimitedRequestOptions = {
  method?: string;
  timeoutMs: number;
  maxBytes: number;
  userAgent?: string;
  requestLabel?: string;
  headers?: Record<string, string>;
  resolvedAddresses?: readonly string[];
  bodyBudget?: { remaining: number };
};

function createPinnedLookup(addresses: readonly string[]): LookupFunction {
  const records = addresses
    .map((address) => ({ address, family: isIP(address) }))
    .filter(
      (record): record is { address: string; family: 4 | 6 } =>
        record.family === 4 || record.family === 6,
    )
    .sort((left, right) => left.family - right.family);
  if (!records.length) {
    throw new Error("Subscription host has no usable address.");
  }

  return (_hostname, options, callback) => {
    const requestedFamily =
      options.family === "IPv4"
        ? 4
        : options.family === "IPv6"
          ? 6
          : options.family;
    const candidates =
      requestedFamily === 4 || requestedFamily === 6
        ? records.filter((record) => record.family === requestedFamily)
        : records;
    if (!candidates.length) {
      const error = new Error(
        "Subscription host has no address in the requested family.",
      ) as NodeJS.ErrnoException;
      error.code = "ENOTFOUND";
      callback(error, "", 0);
      return;
    }
    if (options.all) {
      callback(null, candidates);
      return;
    }
    callback(null, candidates[0].address, candidates[0].family);
  };
}

function responseHeaders(headers: http.IncomingHttpHeaders): Headers {
  const result = new Headers();
  for (const [name, value] of Object.entries(headers)) {
    if (Array.isArray(value)) {
      for (const item of value) result.append(name, item);
    } else if (value !== undefined) {
      result.set(name, value);
    }
  }
  return result;
}

function publicRequestError(label: string, error: unknown): Error {
  if (
    error instanceof Error &&
    (error.message === "Upstream response exceeds size limit." ||
      error.message === `${label} timed out.`)
  ) {
    return error;
  }
  const cause =
    error instanceof Error && error.cause && typeof error.cause === "object"
      ? (error.cause as { code?: unknown })
      : error && typeof error === "object"
        ? (error as { code?: unknown })
        : undefined;
  const code = typeof cause?.code === "string" ? ` (${cause.code})` : "";
  return new Error(`${label} failed${code}.`, { cause: error });
}

export async function requestTextWithLimits(
  url: string,
  init: LimitedRequestOptions,
): Promise<LimitedTextResponse> {
  const endpoint = new URL(url);
  if (endpoint.protocol !== "http:" && endpoint.protocol !== "https:") {
    throw new Error("Only http and https requests are supported.");
  }
  const label = init.requestLabel || "HTTP request";
  const transport = endpoint.protocol === "https:" ? https : http;
  const lookup = init.resolvedAddresses
    ? createPinnedLookup(init.resolvedAddresses)
    : undefined;

  return new Promise<LimitedTextResponse>((resolve, reject) => {
    let settled = false;
    let timer: NodeJS.Timeout;
    const finish = (action: () => void) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      action();
    };
    const fail = (error: unknown) => {
      finish(() => reject(publicRequestError(label, error)));
    };

    const request = transport.request(
      endpoint,
      {
        method: init.method || "GET",
        headers: {
          "user-agent": init.userAgent || "ekko-rules-selfhost/0.1",
          accept: "*/*",
          "accept-encoding": "identity",
          ...(init.headers || {}),
        },
        lookup,
      },
      (response) => {
        const chunks: Buffer[] = [];
        let total = 0;
        response.on("data", (chunk: Buffer) => {
          total += chunk.byteLength;
          if (init.bodyBudget) init.bodyBudget.remaining -= chunk.byteLength;
          if (total > init.maxBytes || (init.bodyBudget && init.bodyBudget.remaining < 0)) {
            const error = new Error("Upstream response exceeds size limit.");
            fail(error);
            response.destroy(error);
            request.destroy(error);
            return;
          }
          chunks.push(chunk);
        });
        response.once("aborted", () => fail(new Error("Response aborted.")));
        response.once("error", fail);
        response.once("end", () => {
          const status = response.statusCode || 0;
          finish(() =>
            resolve({
              ok: status >= 200 && status < 300,
              status,
              headers: responseHeaders(response.headers),
              body: Buffer.concat(chunks).toString("utf8"),
            }),
          );
        });
      },
    );
    request.once("error", fail);
    timer = setTimeout(() => {
      request.destroy(new Error(`${label} timed out.`));
    }, init.timeoutMs);
    request.end();
  });
}

const NODE_LINK_PATTERN =
  /^(ss|ssr|vmess|vless|trojan|hysteria2?|hy2|tuic|anytls):\/\//i;

export function looksLikeSubscription(content: string): boolean {
  const trimmed = content.trim();
  if (!trimmed) return false;
  if (trimmed.includes("proxies:") || trimmed.includes("Proxy,")) return true;
  // Nodes behind a second URL rather than in the body. The gateway follows it.
  if (trimmed.includes("proxy-providers:")) return true;
  // base64-ish subscription dumps
  if (/^[A-Za-z0-9+/=\r\n]+$/.test(trimmed) && trimmed.length > 32) return true;
  if (
    trimmed
      .split(/\r?\n/)
      .some((line) => NODE_LINK_PATTERN.test(line.trim()))
  ) {
    return true;
  }
  return false;
}

/**
 * Decode a base64 subscription body, or return null when it is not one.
 *
 * A node list arrives base64-encoded far more often than in the clear, and the
 * junk this exists to find sits inside that encoding, not outside it.
 */
function decodeBase64NodeList(content: string): string | null {
  const compact = content.replace(/\s+/g, "");
  if (compact.length < 32 || !/^[A-Za-z0-9+/_=-]+$/.test(compact)) return null;
  const standard = compact.replace(/-/g, "+").replace(/_/g, "/");
  const padded = standard.padEnd(
    standard.length + ((4 - (standard.length % 4)) % 4),
    "=",
  );
  let decoded: string;
  try {
    decoded = Buffer.from(padded, "base64").toString("utf8");
  } catch {
    return null;
  }
  // A wrong guess decodes to bytes, not to a node list. Requiring a link back
  // keeps this from rewriting anything it merely managed to decode.
  if (
    !decoded.split(/\r?\n/).some((line) => NODE_LINK_PATTERN.test(line.trim()))
  ) {
    return null;
  }
  return decoded;
}

/**
 * Hand the engine a node list with nothing in it but nodes.
 *
 * Providers routinely keep their traffic counter in the list itself, as a
 * first line like `STATUS=🚀↑:0.01GB,↓:5.98GB,TOT:100GB💡Expires:2026-11-26`.
 * The compatible parser skips a line it cannot read; the Mihomo bridge refuses
 * the whole list, and that reaches the visitor as a 502 that says nothing
 * about which line was at fault. Reproduced against the deployed site with two
 * fixtures differing only by that line: with it `target=clash` answers 502 and
 * `target=surge` answers 200; without it both answer 200.
 *
 * Only a line carrying no URL at all is dropped. Anything else — a format this
 * does not recognise, a document that merely happens to hold a node link — is
 * left exactly as it arrived rather than half-rewritten.
 */
export function normalizeSubscriptionContent(content: string): string {
  const decoded = decodeBase64NodeList(content);
  const lines = (decoded ?? content)
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  const nodes = lines.filter((line) => NODE_LINK_PATTERN.test(line));
  if (!nodes.length) return content;

  const others = lines.filter((line) => !NODE_LINK_PATTERN.test(line));
  if (others.some((line) => line.includes("://"))) return content;
  // Already clean and already encoded: re-encoding would only churn the bytes.
  if (decoded !== null && !others.length) return content;

  return Buffer.from(`${nodes.join("\n")}\n`, "utf8").toString("base64");
}

const CONVERSION_WORK_DIR_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export async function cleanupOrphanedConversionInputs(
  sharedDir = getRuntimeConfig().sharedDir,
): Promise<number> {
  let entries;
  try {
    entries = await readdir(sharedDir, { withFileTypes: true });
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return 0;
    throw error;
  }

  const orphanedDirectories = entries.filter(
    (entry) =>
      entry.isDirectory() && CONVERSION_WORK_DIR_PATTERN.test(entry.name),
  );
  await Promise.all(
    orphanedDirectories.map((entry) =>
      rm(path.join(sharedDir, entry.name), { recursive: true, force: true }),
    ),
  );
  return orphanedDirectories.length;
}

function topLevelSectionEnd(lines: string[], start: number): number {
  for (let index = start + 1; index < lines.length; index += 1) {
    if (/^[A-Za-z][A-Za-z0-9-]*:\s*/.test(lines[index])) return index;
  }
  return lines.length;
}

function parseYamlScalar(value: string): string {
  const trimmed = value.trim();
  if (trimmed.startsWith('"') && trimmed.endsWith('"')) {
    try {
      const parsed = JSON.parse(trimmed) as unknown;
      if (typeof parsed === "string") return parsed;
    } catch {
      // Fall through to the unquoted representation for unusual YAML escapes.
    }
    return trimmed.slice(1, -1);
  }
  if (trimmed.startsWith("'") && trimmed.endsWith("'")) {
    return trimmed.slice(1, -1).replace(/''/g, "'");
  }
  return trimmed;
}

function mihomoProxyNames(proxySection: string[]): string[] {
  return proxySection.flatMap((line) => {
    const flow = line.match(
      /^  - \{\s*name:\s*("(?:\\.|[^"\\])*"|'(?:''|[^'])*'|[^,}]+)/,
    );
    const block = line.match(/^  - name:\s*(.+)$/);
    const scalar = flow?.[1] ?? block?.[1];
    return scalar === undefined ? [] : [parseYamlScalar(scalar)];
  });
}

function removeYamlSequenceProperty(
  block: string[],
  property: string,
): string[] {
  const result: string[] = [];
  for (let index = 0; index < block.length; index += 1) {
    const match = block[index].match(
      new RegExp(`^(\\s+)${property}:\\s*$`),
    );
    if (!match) {
      result.push(block[index]);
      continue;
    }

    const propertyIndent = match[1].length;
    while (index + 1 < block.length) {
      const next = block[index + 1];
      if (!next.trim()) {
        index += 1;
        continue;
      }
      const nextIndent = next.match(/^\s*/)?.[0].length ?? 0;
      if (nextIndent <= propertyIndent) break;
      index += 1;
    }
  }
  return result;
}

function appendOrderedNodesToGroup(
  groupBlock: string[],
  nodeNames: string[],
): string[] {
  if (!groupBlock.some((line) => /^\s+use:\s*$/.test(line))) {
    return groupBlock;
  }

  const rewritten = removeYamlSequenceProperty(groupBlock, "use");
  const proxiesIndex = rewritten.findIndex((line) => /^\s+proxies:\s*$/.test(line));
  const entries = nodeNames.map((name) => `      - ${JSON.stringify(name)}`);
  if (proxiesIndex < 0) {
    return [...rewritten, "    proxies:", ...entries];
  }

  const propertyIndent = rewritten[proxiesIndex].match(/^\s*/)?.[0].length ?? 0;
  let insertAt = proxiesIndex + 1;
  while (insertAt < rewritten.length) {
    const line = rewritten[insertAt];
    if (!line.trim()) {
      insertAt += 1;
      continue;
    }
    const indent = line.match(/^\s*/)?.[0].length ?? 0;
    if (indent <= propertyIndent) break;
    insertAt += 1;
  }
  rewritten.splice(insertAt, 0, ...entries);
  return rewritten;
}

function inlineOrderedNodesIntoGroups(
  lines: string[],
  nodeNames: string[],
): string[] {
  const groupsStart = lines.findIndex((line) => /^proxy-groups:\s*$/.test(line));
  if (groupsStart < 0) return lines;
  const groupsEnd = topLevelSectionEnd(lines, groupsStart);
  const groupLines = lines.slice(groupsStart + 1, groupsEnd);
  const rewritten: string[] = [];

  for (let index = 0; index < groupLines.length; ) {
    if (!/^  - name:\s*/.test(groupLines[index])) {
      rewritten.push(groupLines[index]);
      index += 1;
      continue;
    }
    let end = index + 1;
    while (end < groupLines.length && !/^  - name:\s*/.test(groupLines[end])) {
      end += 1;
    }
    rewritten.push(
      ...appendOrderedNodesToGroup(groupLines.slice(index, end), nodeNames),
    );
    index = end;
  }

  lines.splice(groupsStart + 1, groupsEnd - groupsStart - 1, ...rewritten);
  return lines;
}

export function inlineMihomoProviderNodes(
  completeConfig: string,
  providerNodes: string,
): string {
  const completeLines = completeConfig.replace(/\r\n/g, "\n").split("\n");
  const nodeLines = providerNodes.replace(/\r\n/g, "\n").split("\n");
  const providerStart = completeLines.findIndex((line) =>
    /^proxy-providers:\s*$/.test(line),
  );
  const existingProxies = completeLines.some((line) => /^proxies:\s*$/.test(line));
  if (providerStart < 0) {
    if (existingProxies) return completeConfig;
    throw new Error("Complete Mihomo config contains no node section.");
  }
  if (existingProxies) {
    throw new Error(
      "Complete Mihomo config contains both inline and provider node sections.",
    );
  }

  const nodesStart = nodeLines.findIndex((line) => /^proxies:\s*$/.test(line));
  if (nodesStart < 0) {
    throw new Error("Mihomo node conversion contains no proxies.");
  }
  const nodesEnd = topLevelSectionEnd(nodeLines, nodesStart);
  const replacement = nodeLines.slice(nodesStart, nodesEnd);
  while (replacement.length > 1 && replacement.at(-1) === "") replacement.pop();
  const nodeNames = mihomoProxyNames(replacement);
  if (!nodeNames.length) {
    throw new Error("Mihomo node conversion contains no named proxies.");
  }

  const providerEnd = topLevelSectionEnd(completeLines, providerStart);
  completeLines.splice(providerStart, providerEnd - providerStart, ...replacement);
  const inlined = inlineOrderedNodesIntoGroups(completeLines, nodeNames);
  return `${inlined.join("\n").replace(/\n+$/, "")}\n`;
}

export async function convertSubscription(
  request: ConvertRequest,
  options: {
    authorize?: boolean;
    outputMode?: "complete" | "clash-provider-nodes";
    sourceUserAgent?: string | null;
    /** Curated value: a local path or an operator-vetted URL. */
    remoteConfigValue?: string;
    /**
     * A visitor-supplied config URL. It is never handed to the engine: the
     * gateway fetches it with DNS pinned to the addresses it validated, and
     * the engine only ever sees the resulting local file.
     */
    remoteConfigFetchUrl?: string;
  } = {},
): Promise<ConvertResult> {
  const runtime = getRuntimeConfig();
  if (options.authorize !== false) {
    authorizeLocalAccess(request.accessPassword);
  }
  const definition = targetDefinition(request.target);
  const outputMode = options.outputMode ?? "complete";
  const convertOptions = request.options ?? DEFAULT_CONVERT_OPTIONS;
  const upstreamUserAgent = selectUpstreamUserAgent(
    request.target,
    convertOptions.customUserAgent,
    options.sourceUserAgent,
  );

  if (outputMode === "clash-provider-nodes" && request.target !== "clash") {
    throw new Error("Node provider output is only available for Mihomo.");
  }

  // CONVERT_TIMEOUT_MS is the budget for the whole conversion, not for each
  // leg of it. A conversion can take four sequential network trips — the
  // subscription, its providers, the config, the node pass — and granting each
  // the full timeout would let a valid subscription outlast the reverse proxy
  // in front of this service before the last one started.
  const deadline = Date.now() + runtime.timeoutMs;
  const remainingMs = (): number => {
    const left = deadline - Date.now();
    if (left <= 0) throw new Error(CONVERSION_TIMED_OUT);
    return left;
  };
  /**
   * A name lookup has no timeout of its own, and every stage starts with one.
   * Without this a stalled resolver outlasts the budget the rest of the
   * conversion is being held to.
   */
  const raceDeadline = async <T,>(work: Promise<T>, budgetMs: number): Promise<T> => {
    let timer: NodeJS.Timeout | undefined;
    try {
      return await Promise.race([
        work,
        new Promise<never>((_, reject) => {
          timer = setTimeout(
            () => reject(new Error(CONVERSION_TIMED_OUT)),
            Math.max(1, budgetMs),
          );
        }),
      ]);
    } finally {
      if (timer) clearTimeout(timer);
    }
  };
  const resolveWithinDeadline = async (
    hostname: string,
    budgetMs: number,
    { shared = false }: { shared?: boolean } = {},
  ): Promise<string[]> =>
    raceDeadline(
      assertPublicHostname(hostname),
      // Work shared with other conversions keeps its own clock; everything
      // else may not outlive this request.
      shared ? budgetMs : Math.min(budgetMs, remainingMs()),
    );

  const multipleSources = request.subscriptionUrls.length > 1;
  const bodyBudget = multipleSources ? { remaining: runtime.maxSubscriptionBytes } : undefined;
  const userAgentAttempts = upstreamUserAgentAttempts(
    request.target,
    convertOptions.customUserAgent,
    options.sourceUserAgent,
  );
  const fetchSubscription = async (url: string) => {
    const safeUrl = parsePublicHttpUrl(url);
    const resolvedAddresses = await resolveWithinDeadline(safeUrl.hostname, remainingMs());
    let refusal = "Subscription content is empty or unsupported.";
    for (const agent of userAgentAttempts) {
      const response = await requestTextWithLimits(safeUrl.href, {
        method: "GET",
        timeoutMs: remainingMs(),
        maxBytes: runtime.maxSubscriptionBytes,
        userAgent: agent,
        requestLabel: "Subscription fetch",
        resolvedAddresses,
        bodyBudget,
      });
      if (!response.ok) {
        refusal = `Subscription fetch failed with HTTP ${response.status}.`;
        continue;
      }
      if (!looksLikeSubscription(response.body)) {
        refusal = "Subscription content is empty or unsupported.";
        continue;
      }
      if (agent !== upstreamUserAgent) {
        safeLog("subscription.user_agent_fallback", { target: request.target });
      }
      return {
        response,
        agent,
        providerUrls: findProxyProviderUrls(
          response.body,
          multipleSources ? MAX_PROXY_PROVIDERS + 1 : MAX_PROXY_PROVIDERS,
        ),
      };
    }
    throw new Error(refusal);
  };
  const fetched = await Promise.allSettled(request.subscriptionUrls.map(fetchSubscription));
  const sources = fetched.map((result, index) => {
    if (result.status === "fulfilled") return result.value;
    throw multipleSources ? new SubscriptionSourceError(index, result.reason) : result.reason;
  });
  const subscriptionUserinfo = multipleSources ? undefined
    : sanitizeSubscriptionUserinfo(sources[0].response.headers.get("subscription-userinfo"))
      ?? subscriptionUserinfoFromStatus(sources[0].response.body);

  const providers = sources.flatMap(({ agent, providerUrls }, sourceIndex) =>
    providerUrls.map((url) => ({ agent, url, sourceIndex })),
  );
  if (providers.length > MAX_PROXY_PROVIDERS) {
    throw new Error(`subscriptionUrls reference more than ${MAX_PROXY_PROVIDERS} proxy providers in total.`);
  }

  // A shared provider deadline leaves room for the engine and applies to DNS
  // and download together. The request-wide budget also counts retried bodies.
  const providerStageMs = Math.min(
    remainingMs(),
    Math.max(5_000, Math.floor(remainingMs() / 2)),
  );
  const providerDeadline = Date.now() + providerStageMs;
  const providerRemainingMs = () =>
    Math.min(remainingMs(), Math.max(1, providerDeadline - Date.now()));
  const providerResults = await Promise.allSettled(
    providers.map(async ({ agent, url }) => {
      const safeUrl = parsePublicHttpUrl(url);
      const resolvedAddresses = await resolveWithinDeadline(safeUrl.hostname, providerRemainingMs());
      const response = await requestTextWithLimits(safeUrl.href, {
        method: "GET",
        timeoutMs: providerRemainingMs(),
        maxBytes: runtime.maxSubscriptionBytes,
        userAgent: agent,
        requestLabel: "Proxy provider fetch",
        resolvedAddresses,
        bodyBudget,
      });
      if (!response.ok) throw new Error(`Proxy provider fetch failed with HTTP ${response.status}.`);
      if (!looksLikeSubscription(response.body)) {
        throw new Error("Proxy provider content is empty or unsupported.");
      }
      return response.body;
    }),
  );
  const providerBodies = sources.map((): string[] => []);
  let providerFailure: string | undefined;
  let providerTimedOut = false;
  for (const [index, result] of providerResults.entries()) {
    const { sourceIndex } = providers[index];
    if (result.status === "fulfilled") {
      providerBodies[sourceIndex].push(result.value);
    } else {
      if (multipleSources) throw new SubscriptionSourceError(sourceIndex, result.reason);
      if (isTimeoutFailure(result.reason)) providerTimedOut = true;
      providerFailure = publicErrorMessage(result.reason);
    }
  }
  if (providers.length && !multipleSources && !providerBodies[0].length) {
    if (providerTimedOut) throw new Error(CONVERSION_TIMED_OUT);
    throw new Error(
      `This subscription keeps its nodes in proxy-providers, and none could be read${providerFailure ? ` (${providerFailure})` : ""}.`,
    );
  }

  const requestId = randomUUID();
  const workDir = path.join(runtime.sharedDir, requestId);
  const sharedPrefix = runtime.sharedUrlPrefix.replace(/\/$/, "");
  const engineInputUrls: string[] = [];
  const sourceRenames: string[] = [];
  let providerIndex = 0;

  await mkdir(workDir, { recursive: true, mode: 0o700 });
  try {
    for (const [index, { response }] of sources.entries()) {
      const bodies = providerBodies[index];
      const inputBody = bodies.length ? stripProxyProviders(response.body) : response.body;
      const inputs = [
        { name: `subscription-${index + 1}.input`, body: inputBody },
        ...bodies.map((body) => ({ name: `provider-${++providerIndex}.input`, body })),
      ];
      for (const { name, body } of inputs) {
        if (multipleSources) {
          sourceRenames.push(`!!GROUPID=${engineInputUrls.length}!!^@${sourceNodePrefix(index)}`);
        }
        await writeFile(
          path.join(workDir, name),
          normalizeSubscriptionContent(repairNodesForEngine(body)),
          { encoding: "utf8", mode: 0o600 },
        );
        engineInputUrls.push(`${sharedPrefix}/${requestId}/${name}`);
      }
    }

    // A pasted config URL is fetched here rather than by the engine: this
    // client pins DNS to the addresses assertPublicHostname just checked, so
    // the name cannot rebind to a private address between the two.
    let configValue = options.remoteConfigValue || runtime.fixedConfigPath;
    if (options.remoteConfigFetchUrl) {
      let safeConfigUrl: SafeUrl;
      try {
        safeConfigUrl = parsePublicHttpUrl(options.remoteConfigFetchUrl);
        if (safeConfigUrl.protocol !== "https:") {
          throw new Error("not https");
        }
      } catch {
        // The underlying checks are worded for subscriptions; say which field
        // the visitor actually got wrong.
        throw new Error("remoteConfig host is not allowed.");
      }

      const configUrl = safeConfigUrl.href;
      const configHostname = safeConfigUrl.hostname;
      const cachedConfig = readCachedRemoteConfig(configUrl);
      let configBody = cachedConfig?.fresh ? cachedConfig.body : null;
      if (configBody === null) {
        try {
          // Resolution happens inside the refresh: a transient DNS failure is
          // a reason to fall back to the cached copy, not to fail outright.
          let refresh = remoteConfigRefreshes.get(configUrl);
          if (!refresh) {
            refresh = (async () => {
              const configAddresses = await resolveWithinDeadline(
                configHostname,
                REMOTE_CONFIG_FETCH_TIMEOUT_MS,
                { shared: true },
              );
              const fetchedConfig = await requestTextWithLimits(configUrl, {
                method: "GET",
                timeoutMs: REMOTE_CONFIG_FETCH_TIMEOUT_MS,
                maxBytes: REMOTE_CONFIG_MAX_BYTES,
                requestLabel: "Remote config fetch",
                resolvedAddresses: configAddresses,
              });
              if (!fetchedConfig.ok) {
                throw new Error(
                  `Remote config fetch failed with HTTP ${fetchedConfig.status}.`,
                );
              }
              cacheRemoteConfig(configUrl, fetchedConfig.body);
              return fetchedConfig.body;
            })();
            remoteConfigRefreshes.set(configUrl, refresh);
            void refresh
              .catch(() => undefined)
              .finally(() => remoteConfigRefreshes.delete(configUrl));
          }
          // The refresh is shared, so its own deadline belongs to whoever
          // started it. Each caller waits only as long as its own budget.
          configBody = await raceDeadline(refresh, remainingMs());
        } catch (error) {
          // Running out of budget says nothing about the host, and reporting
          // it as one would answer 400 to what is really a timeout.
          if (isTimeoutFailure(error)) throw error;
          if (!cachedConfig) {
            // Nothing cached and nothing fetched: the host is the problem.
            throw new Error("remoteConfig host is not allowed.");
          }
          safeLog("remote_config.served_stale", {
            reason: publicErrorMessage(error),
          });
          configBody = cachedConfig.body;
        }
      }

      const configName = "remote.ini";
      await writeFile(path.join(workDir, configName), configBody, {
        encoding: "utf8",
        mode: 0o600,
      });
      configValue = `${sharedPrefix}/${requestId}/${configName}`;
    }

    const endpoint = new URL("/sub", `${runtime.subconverterBaseUrl}/`);
    endpoint.searchParams.set("target", definition.engineTarget);
    for (const [name, value] of Object.entries(definition.engineParams)) {
      endpoint.searchParams.set(name, value);
    }
    endpoint.searchParams.set("url", engineInputUrls.join("|"));
    endpoint.searchParams.set("config", configValue);
    endpoint.searchParams.set("emoji", String(convertOptions.emoji));
    endpoint.searchParams.set(
      "list",
      outputMode === "clash-provider-nodes" ? "true" : "false",
    );
    endpoint.searchParams.set("expand", "true");
    applyConvertOptions(endpoint, convertOptions, request.target);

    if (multipleSources) {
      // The engine may skip an unparsable input when other inputs have nodes.
      // Verify each source before applying the user's optional node filters.
      const validation = new URL("/sub", `${runtime.subconverterBaseUrl}/`);
      validation.searchParams.set("target", "clash");
      validation.searchParams.set("list", "true");
      validation.searchParams.set("url", engineInputUrls.join("|"));
      validation.searchParams.set("emoji", "false");
      validation.searchParams.set("rename", sourceRenames.join("`"));
      const checked = await requestTextWithLimits(validation.href, {
        timeoutMs: remainingMs(),
        maxBytes: runtime.maxSubscriptionBytes * 4,
        requestLabel: "Subscription validation",
        userAgent: "clash.meta",
      });
      if (!checked.ok && checked.status !== 400) {
        throw new Error(`Subscription validation failed with HTTP ${checked.status}.`);
      }
      const lines = checked.body.split(/\r?\n/);
      const start = lines.findIndex((line) => /^proxies:/.test(line));
      const names = start < 0 ? [] : mihomoProxyNames(
        lines.slice(start + 1, topLevelSectionEnd(lines, start)),
      );
      for (const index of sources.keys()) {
        if (!names.some((name) => name.startsWith(sourceNodePrefix(index)))) {
          throw new SubscriptionSourceError(index, new Error("Subscription content is empty or unsupported."));
        }
      }
      const rename = [endpoint.searchParams.get("rename"), ...sourceRenames].filter(Boolean);
      endpoint.searchParams.set("rename", rename.join("`"));
    }

    const converted = await requestTextWithLimits(endpoint.toString(), {
      method: "GET",
      timeoutMs: remainingMs(),
      maxBytes: runtime.maxSubscriptionBytes * 4,
      requestLabel: "Complete conversion",
      headers: usesMihomoOutput(request.target)
        ? { "user-agent": "clash.meta" }
        : {},
    });
    if (!converted.ok) {
      throw new Error(`Conversion failed with HTTP ${converted.status}.`);
    }

    let body = converted.body;
    if (
      usesMihomoOutput(request.target) &&
      outputMode === "complete" &&
      body.includes("proxy-providers:")
    ) {
      const nodeEndpoint = new URL(endpoint);
      nodeEndpoint.searchParams.set("list", "true");
      const nodeResponse = await requestTextWithLimits(nodeEndpoint.toString(), {
        method: "GET",
        timeoutMs: remainingMs(),
        maxBytes: runtime.maxSubscriptionBytes * 4,
        requestLabel: "Node conversion",
        headers: { "user-agent": "clash.meta" },
      });
      if (!nodeResponse.ok) {
        throw new Error(`Node conversion failed with HTTP ${nodeResponse.status}.`);
      }
      const nodeBody = nodeResponse.body;
      body = inlineMihomoProviderNodes(body, nodeBody);
    }
    if (request.target === "shadowrocket" && outputMode === "complete") {
      // This second engine pass reads the same gateway-staged input file; it
      // does not pull the provider subscription a second time. Only the output
      // dialect changes so the native skeleton can recover rich node fields.
      const nodeEndpoint = new URL(endpoint);
      nodeEndpoint.searchParams.set("target", "clash");
      nodeEndpoint.searchParams.delete("ver");
      nodeEndpoint.searchParams.set("list", "true");
      const nodeResponse = await requestTextWithLimits(nodeEndpoint.toString(), {
        method: "GET",
        timeoutMs: remainingMs(),
        maxBytes: runtime.maxSubscriptionBytes * 4,
        requestLabel: "Shadowrocket node conversion",
        headers: { "user-agent": "clash.meta" },
      });
      if (!nodeResponse.ok) {
        throw new Error(
          `Shadowrocket node conversion failed with HTTP ${nodeResponse.status}.`,
        );
      }
      body = buildShadowrocketConfig(body, nodeResponse.body);
    }
    assertConvertedBody(body, request.target, outputMode);
    if (usesMihomoOutput(request.target) && outputMode === "complete") {
      body = preserveMihomoHosts(
        body,
        sources.flatMap(({ response }, index) => [response.body, ...providerBodies[index]]),
        options.sourceUserAgent,
      );
    }
    body = applyTargetOutputOptions(body, request.target, convertOptions);
    if (usesMihomoOutput(request.target)) {
      // Last stop before the client parses it. A credential the engine wrote
      // back unquoted would be reinterpreted there instead of here.
      body = quoteCredentialsForClient(body);
    }
    assertConvertedBody(body, request.target, outputMode);

    return {
      filename:
        outputMode === "clash-provider-nodes"
          ? "ekko-rules-provider.yaml"
          : `ekko-rules-${request.target}.${definition.extension}`,
      contentType:
        outputMode === "clash-provider-nodes"
          ? "text/yaml; charset=utf-8"
          : definition.contentType,
      body,
      bytes: Buffer.byteLength(body, "utf8"),
      target: request.target,
      requestId,
      subscriptionUserinfo,
    };
  } finally {
    await rm(workDir, { recursive: true, force: true });
  }
}

export function applyConvertOptions(
  endpoint: URL,
  options: ConvertOptions,
  target: TargetFormat,
): void {
  // Preserving provider order is a user-visible contract. Send the disabled
  // value explicitly instead of inheriting a backend image's default.
  endpoint.searchParams.set("sort", String(options.sort));
  const enabledSwitches: Array<[boolean, string]> = [
    [options.udp, "udp"],
    [options.tfo, "tfo"],
    [options.skipCertVerify, "scv"],
    [options.tls13, "tls13"],
    [options.filterUnsupported, "fdn"],
    [options.appendType, "append_type"],
  ];
  for (const [enabled, name] of enabledSwitches) {
    if (enabled) endpoint.searchParams.set(name, "true");
  }
  if (options.include) endpoint.searchParams.set("include", options.include);
  if (options.exclude) endpoint.searchParams.set("exclude", options.exclude);
  if (options.rename) endpoint.searchParams.set("rename", options.rename);
}

function assertConvertedBody(
  body: string,
  target: TargetFormat,
  outputMode: "complete" | "clash-provider-nodes",
): void {
  if (!body.trim()) {
    throw new Error("Conversion result is empty.");
  }

  if (outputMode === "clash-provider-nodes") {
    if (!body.includes("proxies:")) {
      throw new Error("Conversion result is not a Mihomo provider node list.");
    }
    return;
  }

  if (usesMihomoOutput(target)) {
    if (
      !body.includes("proxies:") ||
      body.includes("proxy-providers:") ||
      !body.includes("proxy-groups:") ||
      !body.includes("rules:")
    ) {
      throw new Error("Conversion result is not a complete Mihomo config.");
    }
    return;
  }

  if (target === "singbox") {
    try {
      const parsed = JSON.parse(body) as Record<string, unknown>;
      if (!Array.isArray(parsed.outbounds) || !parsed.route) {
        throw new Error("missing sing-box sections");
      }
    } catch {
      throw new Error("Conversion result is not a complete sing-box config.");
    }
    return;
  }

  if (target === "shadowrocket") {
    const required = ["[Proxy]", "[Proxy Group]", "[Rule]"];
    const lines = body.replace(/\r\n/g, "\n").split("\n");
    const groupStart = lines.indexOf("[Proxy Group]");
    const ruleStart = lines.indexOf("[Rule]");
    const selectGroups = groupStart < 0 || ruleStart <= groupStart
      ? []
      : lines.slice(groupStart + 1, ruleStart).filter((line) => {
          const trimmed = line.trim();
          if (!trimmed || trimmed.startsWith("#") || trimmed.startsWith(";")) {
            return false;
          }
          const separator = line.indexOf("=");
          return separator > 0 && /^\s*select\s*,/i.test(line.slice(separator + 1));
        });
    if (
      !required.every((marker) => body.includes(marker)) ||
      !selectGroups.length ||
      selectGroups.some((line) => !/policy-select-name=/i.test(line))
    ) {
      throw new Error(
        "Conversion result is not a complete native Shadowrocket config.",
      );
    }
    return;
  }

  const markers: Record<
    Exclude<TargetFormat, MihomoTarget | "singbox" | "shadowrocket">,
    string[]
  > = {
    surge: ["[Proxy]", "[Proxy Group]", "[Rule]"],
    quanx: ["[server_local]", "[policy]", "[filter_local]"],
    loon: ["[Proxy]", "[Proxy Group]", "[Rule]"],
    surfboard: ["[Proxy]", "[Proxy Group]", "[Rule]"],
    quan: ["[SERVER]", "[POLICY]", "[TCP]"],
    mellow: ["[Endpoint]", "[EndpointGroup]", "[RoutingRule]"],
  };
  if (!markers[target].every((marker) => body.includes(marker))) {
    throw new Error(
      `Conversion result is not a complete ${targetDefinition(target).label} config.`,
    );
  }
}

function sourceNodePrefix(index: number): string {
  return `订阅 ${index + 1} · `;
}

class SubscriptionSourceError extends Error {
  constructor(index: number, cause: unknown) {
    super(`第 ${index + 1} 条订阅失败：${publicErrorMessage(cause)}`, { cause });
  }
}

export function publicErrorMessage(error: unknown): string {
  if (error instanceof Error) {
    const message = error.message;
    if (/abort|AbortError/i.test(message)) {
      return "Conversion timed out.";
    }
    return message;
  }
  return "Conversion failed.";
}

export function isDeploymentConfigurationError(message: string): boolean {
  return /^PUBLIC_BASE_URL must be/.test(message);
}

export function publicErrorStatus(error: unknown): number {
  if (error instanceof SubscriptionSourceError) {
    return isTimeoutFailure(error.cause) ? 504 : publicErrorStatus(error.cause);
  }
  const message = typeof error === "string" ? error : publicErrorMessage(error);
  if (isDeploymentConfigurationError(message)) return 503;
  if (/password/i.test(message)) return 401;
  if (
    /^(?:Request body|subscriptionUrls?|A supported target|accessPassword|remoteConfig|options|autoUpdate|emoji|udp|xudp|tfo|skipCertVerify|tls13|sort|filterUnsupported|appendType|singboxIpv6|include|exclude|rename|customUserAgent|updateIntervalHours|Profile name)\b/i.test(
      message,
    ) ||
    /^(?:Invalid subscription URL|Only http and https subscription URLs|Subscription URLs must not include credentials|Subscription URL is too long|Subscription host (?:is not allowed|resolves to a blocked address)|Encoded hostnames are not allowed|Subscription content is empty or unsupported|This subscription keeps its nodes in proxy-providers|Node provider output is only available)/i.test(
      message,
    )
  ) {
    return 400;
  }
  return 502;
}

export function safeLog(event: string, detail?: Record<string, unknown>) {
  const payload: Record<string, unknown> = {
    event,
    ts: new Date().toISOString(),
    ...(detail ?? {}),
  };
  if (typeof payload.subscriptionUrl === "string") {
    payload.subscriptionUrl = redactUrl(payload.subscriptionUrl);
  }
  console.info(JSON.stringify(payload));
}
