import assert from "node:assert/strict";
import test from "node:test";
import { parse } from "yaml";
import { preserveMihomoHosts } from "./mihomo-hosts";

const complete = `dns:
  enable: true
  listen: 127.0.0.1:1053
  enhanced-mode: fake-ip
  nameserver: [223.5.5.5]
  proxy-server-nameserver: [119.29.29.29]
  proxy-server-nameserver-policy:
    other.example: [9.9.9.9]
  fake-ip-filter: ['*.lan']
proxies:
  - {name: node, type: ss, server: entry.example, port: 443, password: 00123}
proxy-groups:
  - {name: Select, type: select, proxies: [node]}
rules:
  - MATCH,Select
`;

const androidUserAgent = "ClashMetaForAndroid/2.11.15.Meta";
const port53 = complete.replace("127.0.0.1:1053", "127.0.0.1:53");

test("moves the Android DNS listener and generated resolver together for used aliases", () => {
  const body = port53.replace("  proxy-server-nameserver-policy:\n    other.example: [9.9.9.9]\n", "");
  const sources = ["hosts: {entry.example: relay.example}\n"];
  const android = parse(preserveMihomoHosts(body, sources, androidUserAgent));
  assert.equal(android.dns.listen, "127.0.0.1:7874");
  assert.deepEqual(android.dns["proxy-server-nameserver"], ["udp://127.0.0.1:7874"]);

  const standard = preserveMihomoHosts(body, sources);
  assert.equal(parse(standard).dns.listen, "127.0.0.1:53");
  for (const agent of ["clash.meta", "clash-verge/v2.5.10", "other ClashMetaForAndroid/2.11.15.Meta"]) {
    assert.equal(preserveMihomoHosts(body, sources, agent), standard);
  }
});

test("leaves Android DNS alone for missing or unused aliases and configured high ports", () => {
  assert.equal(preserveMihomoHosts(port53, ["proxies: []\n"], androidUserAgent), port53);
  const unused = ["hosts: {entry.example: 192.0.2.1, other.example: relay.example}\n"];
  assert.equal(preserveMihomoHosts(port53, unused, androidUserAgent), preserveMihomoHosts(port53, unused));
  const alias = ["hosts: {entry.example: relay.example}\n"];
  assert.equal(preserveMihomoHosts(complete, alias, androidUserAgent), preserveMihomoHosts(complete, alias));
});

test("uses Mihomo wildcard precedence for Android node aliases", () => {
  for (const pattern of ["*.example", ".example", "+.entry.example"]) {
    const sources = [`hosts: {'${pattern}': relay.example}\n`];
    const config = parse(preserveMihomoHosts(port53, sources, androidUserAgent));
    assert.equal(config.dns.listen, "127.0.0.1:7874");
    assert.deepEqual(config.dns["proxy-server-nameserver-policy"][pattern], ["udp://127.0.0.1:7874"]);
  }

  const exactIp = ["hosts: {'*.example': relay.example, entry.example: 192.0.2.1}\n"];
  assert.equal(parse(preserveMihomoHosts(port53, exactIp, androidUserAgent)).dns.listen, "127.0.0.1:53");
});

test("moves only DNS references to the relocated listener in an Android mixed subscription", () => {
  const body = port53
    .replace("127.0.0.1:53", "0.0.0.0:53")
    .replace("nameserver: [223.5.5.5]", "nameserver: ['127.0.0.1', 'https://127.0.0.1:53/dns-query']")
    .replace("other.example: [9.9.9.9]", "other.example: 'tcp://localhost:53#DIRECT'\n    ipv6.example: 'udp://[::1]:53'")
    .replace("proxy-groups:", "  - {name: other, type: ss, server: other.example, port: 443, password: example}\nproxy-groups:");
  const config = parse(preserveMihomoHosts(body, ["hosts: {entry.example: relay.example}\n"], androidUserAgent));
  assert.equal(config.dns.listen, "0.0.0.0:7874");
  assert.deepEqual(config.dns.nameserver, ["udp://127.0.0.1:7874", "https://127.0.0.1:53/dns-query"]);
  assert.deepEqual(config.dns["proxy-server-nameserver"], ["119.29.29.29"]);
  assert.deepEqual(config.dns["proxy-server-nameserver-policy"], {
    "entry.example": ["udp://127.0.0.1:7874"],
    "other.example": "tcp://localhost:7874#DIRECT",
    "ipv6.example": "udp://[::1]:53",
  });
});

test("leaves subscriptions without hosts byte-for-byte unchanged", () => {
  for (const source of ["ss://example", "c3M6Ly9leGFtcGxl", "proxies: []\n", "hosts: {}\n", "hosts: null\n"]) {
    assert.equal(preserveMihomoHosts(complete, [source]), complete);
  }
});

test("preserves CNAME hosts, scopes node DNS to aliases and excludes their targets from fake-IP", () => {
  const source = `hosts:
  entry.example: relay.example
  relay.example: final.example
  '*.fixed.example': [192.0.2.1, '2001:db8::1']
`;
  const result = preserveMihomoHosts(complete, [source]);
  const config = parse(result);
  assert.deepEqual(config.hosts, parse(source).hosts);
  assert.deepEqual(config.dns["proxy-server-nameserver"], ["119.29.29.29"]);
  assert.deepEqual(config.dns["proxy-server-nameserver-policy"], {
    "other.example": ["9.9.9.9"],
    "entry.example": ["udp://127.0.0.1:1053"],
    "relay.example": ["udp://127.0.0.1:1053"],
  });
  assert.deepEqual(config.dns["fake-ip-filter"], ["*.lan", "relay.example", "final.example"]);
  assert.equal(config.dns["use-hosts"], true);
  assert.equal(result.slice(result.indexOf("proxies:"), result.search(/^hosts:/m)), complete.slice(complete.indexOf("proxies:")));
  assert.match(result, /password: 00123/);
});

test("IP-valued hosts do not change the template DNS", () => {
  const source = `hosts: {entry.example: 192.0.2.1, ipv6.example: '2001:db8::1'}\n`;
  const result = preserveMihomoHosts(complete, [source]);
  assert.deepEqual(parse(result).hosts, parse(source).hosts);
  assert.ok(result.startsWith(complete));
});

test("merges template, provider and subscription hosts without duplicate keys", () => {
  const body = `${complete}hosts: {template.example: 192.0.2.2, shared.example: 192.0.2.3}\n`;
  const result = preserveMihomoHosts(body, [
    '"hosts": {shared.example: 192.0.2.4}\n',
    "hosts: {provider.example: 192.0.2.5, shared.example: 192.0.2.6}\n",
  ]);
  assert.deepEqual(parse(result).hosts, {
    "template.example": "192.0.2.2",
    "provider.example": "192.0.2.5",
    "shared.example": "192.0.2.4",
  });
  assert.equal((result.match(/^hosts:/gm) ?? []).length, 1);
});

test("uses the generated listener rather than copying a provider's local port", () => {
  const source = `dns:
  listen: 0.0.0.0:9876
  proxy-server-nameserver: [udp://127.0.0.1:9876]
hosts: {entry.example: relay.example}
`;
  const config = parse(preserveMihomoHosts(complete, [source]));
  assert.equal(config.dns.listen, "127.0.0.1:1053");
  assert.deepEqual(config.dns["proxy-server-nameserver-policy"]["entry.example"], ["udp://127.0.0.1:1053"]);
});

test("handles wildcard listeners and missing DNS sections", () => {
  const source = "hosts: {entry.example: relay.example}\n";
  const wildcard = parse(preserveMihomoHosts(complete.replace("127.0.0.1:1053", "0.0.0.0:1053"), [source]));
  assert.deepEqual(wildcard.dns["proxy-server-nameserver-policy"]["entry.example"], ["udp://127.0.0.1:1053"]);
  const absent = parse(preserveMihomoHosts("proxies: []\n", [source]));
  assert.equal(absent.dns.listen, "127.0.0.1:53");
  assert.equal(absent.dns.enable, true);
});

test("keeps alias destinations real with rule-based and whitelist fake-IP filters", () => {
  const source = "hosts: {entry.example: relay.example}\n";
  const rule = parse(preserveMihomoHosts(complete.replace("  fake-ip-filter: ['*.lan']", "  fake-ip-filter-mode: rule\n  fake-ip-filter: ['MATCH,fake-ip']"), [source]));
  assert.deepEqual(rule.dns["fake-ip-filter"], ["DOMAIN,relay.example,real-ip", "MATCH,fake-ip"]);
  const whitelist = parse(preserveMihomoHosts(complete.replace("  fake-ip-filter: ['*.lan']", "  fake-ip-filter-mode: whitelist\n  fake-ip-filter: ['+.example', '*.lan', 'geosite:cn', 'rule-set:private']"), [source]));
  assert.equal(whitelist.dns["fake-ip-filter-mode"], "rule");
  assert.deepEqual(whitelist.dns["fake-ip-filter"], [
    "DOMAIN,relay.example,real-ip", "DOMAIN-SUFFIX,example,fake-ip",
    "DOMAIN-WILDCARD,*.lan,fake-ip", "GEOSITE,cn,fake-ip",
    "RULE-SET,private,fake-ip", "MATCH,real-ip",
  ]);
});

test("never leaks subscription text in a YAML error", () => {
  assert.throws(
    () => preserveMihomoHosts(complete, ["hosts: {broken\npassword: private-value\n"]),
    error => error instanceof Error && !error.message.includes("private-value"),
  );
});

test("reads anchored, quoted, flow-style and BOM-prefixed hosts", () => {
  const source = "\uFEFFknown: &address 192.0.2.7\n'hosts': {entry.example: *address}\n";
  assert.equal(parse(preserveMihomoHosts(complete, [source])).hosts["entry.example"], "192.0.2.7");
  assert.equal(parse(preserveMihomoHosts(complete, ["\uFEFFhosts: {entry.example: 192.0.2.8}\n"])).hosts["entry.example"], "192.0.2.8");
});

test("uses one local resolver when every node needs an alias and the template has no custom policy", () => {
  const body = complete.replace("  proxy-server-nameserver-policy:\n    other.example: [9.9.9.9]\n", "");
  const result = parse(preserveMihomoHosts(body, ["hosts: {entry.example: relay.example}\n"]));
  assert.deepEqual(result.dns["proxy-server-nameserver"], ["udp://127.0.0.1:1053"]);
  assert.equal(result.dns["proxy-server-nameserver-policy"], undefined);
  assert.ok(result.dns["fake-ip-filter"].includes("relay.example"));
});

test("keeps the existing resolver for unrelated nodes in a mixed subscription", () => {
  const body = complete
    .replace("  proxy-server-nameserver-policy:\n    other.example: [9.9.9.9]\n", "")
    .replace("proxy-groups:", "  - {name: other, type: ss, server: unrelated.example, port: 443, password: example}\nproxy-groups:");
  const result = parse(preserveMihomoHosts(body, ["hosts: {entry.example: relay.example}\n"]));
  assert.deepEqual(result.dns["proxy-server-nameserver"], ["119.29.29.29"]);
  assert.deepEqual(result.dns["proxy-server-nameserver-policy"], {"entry.example": ["udp://127.0.0.1:1053"]});
});

test("bootstraps alias endpoints independently of proxied fallback and overseas policy", () => {
  const body = complete.replace("  fake-ip-filter:",
    "  fallback: ['https://dns.google/dns-query#RULES']\n  direct-nameserver: ['https://223.5.5.5/dns-query']\n  nameserver-policy: {unrelated.example: 'https://dns.google/dns-query#RULES'}\n  fake-ip-filter:");
  const result = parse(preserveMihomoHosts(body, [
    "hosts: {entry.example: relay.example, relay.example: final.example}\n",
  ]));
  const policy = result.dns["nameserver-policy"];
  assert.equal(policy["unrelated.example"], "https://dns.google/dns-query#RULES");
  const guarded = Object.entries(policy).filter(([key]) => key.split(",").includes("relay.example"));
  assert.equal(guarded.length, 1);
  assert.deepEqual(guarded[0][1], ["https://223.5.5.5/dns-query"]);
  assert.ok(guarded[0][0].split(",").includes("final.example"));
  assert.ok(result.dns["fake-ip-filter"].includes("final.example"));
});

test("does not treat DoH parameters as a proxy and bounds grouped bootstrap keys", () => {
  const direct = complete.replace("  fake-ip-filter:",
    "  fallback: ['https://dns.google/dns-query#h3=true']\n  fake-ip-filter:");
  const unchanged = parse(preserveMihomoHosts(direct, ["hosts: {entry.example: relay.example}\n"]));
  assert.equal(unchanged.dns["nameserver-policy"], undefined);

  const mappings = Object.fromEntries(Array.from({length:40}, (_, index) =>
    [`node-${index}.example`, `${"a".repeat(40)}-${index}.endpoint.example`]));
  const proxied = complete.replace("  fake-ip-filter:", "  fallback: ['https://dns.google/dns-query#RULES']\n  fake-ip-filter:");
  const result = parse(preserveMihomoHosts(proxied, [`hosts: ${JSON.stringify(mappings)}\n`]));
  const keys = Object.keys(result.dns["nameserver-policy"]);
  assert.ok(keys.length > 1);
  assert.ok(keys.every(key => key.length <= 900));
  assert.equal(keys.flatMap(key => key.split(",")).length, 40);
});

test("preserves independent custom DNS for an alias endpoint", () => {
  const body = complete.replace("  fake-ip-filter:",
    "  fallback: ['https://dns.google/dns-query#RULES']\n  nameserver-policy: {relay.example: 'https://custom-resolver.example/dns-query'}\n  fake-ip-filter:");
  const result = parse(preserveMihomoHosts(body, ["hosts: {entry.example: relay.example}\n"]));
  assert.deepEqual(result.dns["nameserver-policy"], {
    "relay.example": "https://custom-resolver.example/dns-query",
  });
});

test("rejects its own DNS listener as bootstrap but permits a separate local HTTPS resolver", () => {
  const body = complete.replace("  nameserver: [223.5.5.5]",
    "  nameserver: [system]\n  direct-nameserver: ['udp://localhost:1053#DIRECT']\n  default-nameserver: [223.5.5.5]\n  fallback: ['https://dns.google/dns-query#RULES']");
  const result = parse(preserveMihomoHosts(body, ["hosts: {entry.example: relay.example}\n"]));
  assert.deepEqual(Object.values(result.dns["nameserver-policy"]), [["223.5.5.5"]]);

  const separate = complete.replace("127.0.0.1:1053", "127.0.0.1:53")
    .replace("  fake-ip-filter:", "  fallback: ['https://dns.google/dns-query#RULES']\n  nameserver-policy: {relay.example: 'https://127.0.0.1'}\n  fake-ip-filter:");
  const preserved = parse(preserveMihomoHosts(separate, ["hosts: {entry.example: relay.example}\n"]));
  assert.equal(preserved.dns["nameserver-policy"]["relay.example"], "https://127.0.0.1");
});
