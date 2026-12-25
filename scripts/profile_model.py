from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from ipaddress import IPv4Network, IPv6Network, ip_network
from collections.abc import Set as AbstractSet
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, NamedTuple
from urllib.parse import urlsplit

import yaml


FINAL_TARGET = "🐟 漏网之鱼"
NODE_PLACEHOLDER = "__ALL_SUBSCRIPTION_NODES__"
CORE_PRODUCT = "core"
LITE_PRODUCT = "lite"
PRODUCTS = (CORE_PRODUCT, LITE_PRODUCT)
# A segment or group is shared by both products, or belongs to exactly one.
# The rule corpus is identical between them: the lite product differs only in
# which policy a segment points at, so nothing here can change what a rule says.
SHARED_SCOPE = "both"
SCOPES = (SHARED_SCOPE, CORE_PRODUCT, LITE_PRODUCT)


class GeneratedRulesetAlias(NamedTuple):
    canonical: str
    start: int
    end: int
    list_sha256: str
    provider_sha256: str


GENERATED_RULESET_ALIASES = {
    # ER-067 consolidates every adjacent same-policy chain to create durable
    # segment headroom. Retired Raw URLs keep serving their original slices
    # behind frozen hashes; active canonical files preserve matcher order.
    "microsoft-ai": GeneratedRulesetAlias(
        canonical="google-ai",
        start=12,
        end=20,
        list_sha256="02eb19c08a0001ae47d2d190cd97127630b78ee7db8053e2ab1be9afc3a785c7",
        provider_sha256="c2589ffae36f271e4a3f076b7371da0342474d683a53d2a4911d5e9c4429a182",
    ),
    "ai-developer": GeneratedRulesetAlias(
        canonical="google-ai",
        start=20,
        end=31,
        list_sha256="064c45c6b25dfd29ce123eb9147f4e46466e355462f34dde01fcec98ce5e7934",
        provider_sha256="ef5dbdb989a3412fa0752b4da94ec064e5a59da5574f11b5686d2aea6b8c9fc8",
    ),
    "ai-platforms": GeneratedRulesetAlias(
        canonical="google-ai",
        start=31,
        end=56,
        list_sha256="793736cfef9a327432179949b23d3e18215e2b7bd316179a02d49be921c1f487",
        provider_sha256="77d50c0bacf75268f35b4603200bf102110dee0b4adfaea7e74f8f2043938a32",
    ),
    "onedrive": GeneratedRulesetAlias(
        canonical="cloud-storage",
        start=0,
        end=23,
        list_sha256="70b2124935f9ed33e71bd6b2f6ee8ebb255fc0c31e1c9daea67312f42ed2e551",
        provider_sha256="402e08c9c0bf57fa829a3ab35f90997e02d33a640b5bc53e4c26507766f0cd31",
    ),
    "icloud": GeneratedRulesetAlias(
        canonical="cloud-storage",
        start=23,
        end=81,
        list_sha256="a18ea06b044741747d770012fed661d9226f1bc87613b101a9d34ca28795bc84",
        provider_sha256="b3cf1286b7fbd0becc1dbf8ef7dbc1384d3264077d49c53455b1e339557fb328",
    ),
    "kakao-talk": GeneratedRulesetAlias(
        canonical="line",
        start=36,
        end=51,
        list_sha256="4d7a40149baa508048e0258477af4df12e84a2c5a03de92602c744026da79244",
        provider_sha256="a585752df3b3752c55a28cdff6e8724152f821f893390870ea9aa87f96f3745d",
    ),
    "xai": GeneratedRulesetAlias(
        canonical="google-ai",
        start=53,
        end=56,
        list_sha256="82b8ec35bac749f1cdf2b449645ba4eff36fe5c7a878c5e3986168ab2d504781",
        provider_sha256="c528ddafca25108e32bca53a4de650b0ba9a96b20667ab02fc5b95a774cf3eb6",
    ),
    "telegram": GeneratedRulesetAlias(
        canonical="whatsapp",
        start=26,
        end=60,
        list_sha256="554877570fcd1b181d04a9c9be3a5ee3f24e595249106c91ee06c1a5551cc0ac",
        provider_sha256="8b82042a532564ab726ad30e9bbc5ca2f13cbbf71cae39111f62027719dd711c",
    ),
    "kktv": GeneratedRulesetAlias(
        canonical="viutv",
        start=11,
        end=23,
        list_sha256="09f1a9cfa70487669b5bb4b28cc50999917ce2f3d768b2153cbcd5967475107c",
        provider_sha256="6afc9b4d3860688f79f3a8af16c2367c3262248c5a2585354946d9a46a127460",
    ),
    "bahamut": GeneratedRulesetAlias(
        canonical="viutv",
        start=23,
        end=32,
        list_sha256="5f29c59cd853201826dd02d42bb38ad8094d0871b7df57b46fcdf91a602b6596",
        provider_sha256="3821a4c2147f4bd5b906e417f477b62d7403c6026daed5c3385bd9e9c257a2f6",
    ),
    "hbo-max": GeneratedRulesetAlias(
        canonical="hbo-go",
        start=26,
        end=42,
        list_sha256="76a309cf767328e4b45f4e7f92a0974a3203e450e36ac24d54b40038f1e94464",
        provider_sha256="80b025db9fd58216c1becee57c65c3f8facf3352f15993ed1be522cf12f5efee",
    ),
    "spotify-2": GeneratedRulesetAlias(
        canonical="spotify",
        start=7,
        end=21,
        list_sha256="1197e4bd8607004d93075d893352879fd9e45d252278b5c695dfca4115a28e81",
        provider_sha256="06da8a204ae8ebd52082fd18c3766ee9929873b9e5b28484077cb5c662a7700d",
    ),
    "qobuz": GeneratedRulesetAlias(
        canonical="spotify",
        start=21,
        end=45,
        list_sha256="d52e027f2ccf3ce1e4ee0b8a35b1be5f26cd8ae0bcb5df44ca9381f9a53ab37d",
        provider_sha256="529926626d0b869314a5e706b14413615d122cc5e203970a06438b8d20860f09",
    ),
    "apple-music": GeneratedRulesetAlias(
        canonical="spotify",
        start=45,
        end=55,
        list_sha256="8fce260b8ce8b5e63c0d995bf94de155cea12176123f74635db357b099eaecf9",
        provider_sha256="3e251d93e64dd313dac4c3cf62c9556bc18c50732f241b3260aba9994117ace1",
    ),
}
DESTINATION_IP_RULE_TYPES = {
    "IP-CIDR",
    "IP-CIDR6",
    "IP-SUFFIX",
    "IP-ASN",
    "GEOIP",
}
SUPPORTED_RULE_TYPES = {
    "DOMAIN",
    "DOMAIN-SUFFIX",
    "DOMAIN-KEYWORD",
    "PROCESS-NAME",
    *DESTINATION_IP_RULE_TYPES,
}
SLUG_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
WINDOWS_ABSOLUTE_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]")
POSIX_ABSOLUTE_PATH = re.compile(r"(?m)(?<![:/\w.])/(?!/)[^\s`\"'<>]+")
SENSITIVE_FIELD = re.compile(
    r"(?im)^\s*(password|uuid|private-key|public-key|psk|secret|token):\s*\S+"
)
KNOWN_CREDENTIAL_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    r"gh[pousr]_[A-Za-z0-9]{36,255}|"
    r"github_pat_[A-Za-z0-9_]{40,255}|"
    r"glpat-[A-Za-z0-9_-]{20,255}|"
    r"(?:AKIA|ASIA)[A-Z0-9]{16}"
    r")(?![A-Za-z0-9])"
)
SCOPE_METRIC_KEYS = {
    "rule_files",
    "rule_segments",
    "terminal_segments",
    "proxy_groups",
    "rules_in_files",
    "rules_with_terminal",
    "destination_ip_rules",
    "destination_ip_rules_without_no_resolve",
}


class ProfileError(ValueError):
    pass


def _reject_duplicate_yaml_keys(node: yaml.Node, *, context: str) -> None:
    if isinstance(node, yaml.MappingNode):
        seen: set[tuple[str, str]] = set()
        for key_node, value_node in node.value:
            require(
                isinstance(key_node, yaml.ScalarNode),
                f"YAML mapping keys must be scalar in {context}",
            )
            key = (key_node.tag, key_node.value)
            require(key not in seen, f"Duplicate YAML key {key_node.value!r} in {context}")
            seen.add(key)
            _reject_duplicate_yaml_keys(value_node, context=context)
    elif isinstance(node, yaml.SequenceNode):
        for child in node.value:
            _reject_duplicate_yaml_keys(child, context=context)


def parse_yaml_document(text: str, *, context: str) -> Any:
    try:
        node = yaml.compose(text, Loader=yaml.SafeLoader)
        if node is not None:
            _reject_duplicate_yaml_keys(node, context=context)
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ProfileError(f"Cannot parse YAML {context}: {exc}") from exc


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProfileError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def parse_json_document(text: str, *, context: str) -> Any:
    try:
        return json.loads(text, object_pairs_hook=_unique_json_object)
    except json.JSONDecodeError as exc:
        raise ProfileError(f"Cannot parse JSON {context}: {exc}") from exc
    except ProfileError as exc:
        raise ProfileError(f"Cannot parse JSON {context}: {exc}") from exc


def require_no_symlinks(root: Path, *, context: str) -> None:
    require(not root.is_symlink(), f"{context} root must not be a symbolic link")
    if not root.exists():
        return
    links = sorted(
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_symlink()
    )
    require(not links, f"{context} contains symbolic links: {links}")


@dataclass(frozen=True)
class Segment:
    order: int
    kind: str
    slug: str
    target: str
    scope: str
    source: str | None = None
    matcher: str | None = None
    lite_target: str | None = None

    def target_for(self, product: str) -> str:
        """The policy this segment points at in ``product``.

        Only the lite product may redirect, and only to a group the lite
        product actually publishes; a segment without a redirect keeps the one
        target both products share.
        """
        if product == LITE_PRODUCT and self.lite_target is not None:
            return self.lite_target
        return self.target


@dataclass(frozen=True)
class ProxyGroup:
    order: int
    name: str
    type: str
    scope: str
    members: tuple[str, ...]


@dataclass(frozen=True)
class HistoricalRule:
    slug: str
    target: str
    rule: str


@dataclass(frozen=True)
class RecoverySelection:
    historical_direct_default: tuple[HistoricalRule, ...]
    explicitly_covered: tuple[HistoricalRule, ...]
    raw_residual: tuple[HistoricalRule, ...]
    historical_shadowed: tuple[HistoricalRule, ...]
    selected: tuple[HistoricalRule, ...]
    security_excluded: tuple[HistoricalRule, ...]
    security_replacements: tuple[HistoricalRule, ...]
    emitted: tuple[HistoricalRule, ...]
    proxy_residual: tuple[HistoricalRule, ...]
    proxy_capture_violations: tuple[HistoricalRule, ...]


@dataclass(frozen=True)
class ProfileSources:
    root: Path
    manifest: dict[str, Any]
    proxy_groups_document: dict[str, Any]
    quality_baseline: dict[str, Any]
    upstreams: dict[str, Any]
    review: dict[str, Any]
    segments: tuple[Segment, ...]
    proxy_groups: tuple[ProxyGroup, ...]
    rules: dict[str, tuple[str, ...]]

    @property
    def rule_segments(self) -> tuple[Segment, ...]:
        return tuple(segment for segment in self.segments if segment.kind == "ruleset")

    @property
    def terminal(self) -> Segment:
        return self.segments[-1]

    def segments_for(self, product: str) -> tuple[Segment, ...]:
        require(product in PRODUCTS, f"Unknown product: {product}")
        return tuple(
            segment
            for segment in self.segments
            if segment.scope in (SHARED_SCOPE, product)
        )

    def rule_segments_for(self, product: str) -> tuple[Segment, ...]:
        return tuple(
            segment
            for segment in self.segments_for(product)
            if segment.kind == "ruleset"
        )

    def proxy_groups_for(self, product: str) -> tuple[ProxyGroup, ...]:
        require(product in PRODUCTS, f"Unknown product: {product}")
        return tuple(
            group
            for group in self.proxy_groups
            if group.scope in (SHARED_SCOPE, product)
        )


@dataclass(frozen=True)
class TreeDiff:
    missing: tuple[str, ...]
    extra: tuple[str, ...]
    changed: tuple[str, ...]
    missing_directories: tuple[str, ...] = ()
    extra_directories: tuple[str, ...] = ()

    @property
    def clean(self) -> bool:
        return not (
            self.missing
            or self.extra
            or self.changed
            or self.missing_directories
            or self.extra_directories
        )

    def as_dict(self) -> dict[str, list[str]]:
        return {
            "missing": list(self.missing),
            "extra": list(self.extra),
            "changed": list(self.changed),
            "missing_directories": list(self.missing_directories),
            "extra_directories": list(self.extra_directories),
        }


def load_yaml_mapping(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ProfileError(f"Cannot read YAML {path}: {exc}") from exc
    data = parse_yaml_document(text, context=str(path))
    if not isinstance(data, dict):
        raise ProfileError(f"Expected a YAML mapping in {path}")
    return data


def require(condition: object, message: str) -> None:
    if not condition:
        raise ProfileError(message)


def validate_https_url(value: Any, *, context: str) -> str:
    require(isinstance(value, str), f"{context} must be a string")
    parsed = urlsplit(value)
    require(parsed.scheme == "https" and parsed.hostname, f"{context} must use HTTPS")
    require(parsed.username is None and parsed.password is None, f"{context} must not contain userinfo")
    require(not parsed.query, f"{context} must not contain a query string")
    require(not parsed.fragment, f"{context} must not contain a fragment")
    return value


def validate_relative_posix_path(value: Any, *, expected: str, context: str) -> str:
    require(isinstance(value, str), f"{context} must be a string")
    require(value == expected, f"{context} must be {expected}")
    path = PurePosixPath(value)
    require(not path.is_absolute() and ".." not in path.parts, f"{context} must be relative")
    require("\\" not in value and not WINDOWS_ABSOLUTE_PATH.search(value), f"{context} is not portable")
    return value


def require_keys(
    mapping: dict[str, Any],
    *,
    required: AbstractSet[str],
    optional: AbstractSet[str] = frozenset(),
    context: str,
) -> None:
    keys = set(mapping)
    missing = required - keys
    extra = keys - required - optional
    require(not missing, f"{context} is missing keys: {sorted(missing)}")
    require(not extra, f"{context} has unsupported keys: {sorted(extra)}")


def read_rule_lines(path: Path) -> tuple[str, ...]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ProfileError(f"Cannot read rule file {path}: {exc}") from exc
    lines = tuple(text.splitlines())
    require(lines, f"Rule file is empty: {path}")
    require(all(line and line == line.strip() for line in lines), f"Blank or padded rule in {path}")
    require(not any(line.startswith("#") for line in lines), f"Comments are not allowed in {path}")
    return lines


def parse_rule(entry: str, *, context: str) -> tuple[str, str, bool]:
    parts = [part.strip() for part in entry.split(",")]
    require(len(parts) >= 2, f"Malformed rule in {context}: {entry}")
    rule_type = parts[0]
    require(rule_type in SUPPORTED_RULE_TYPES, f"Unsupported rule type {rule_type} in {context}")
    has_no_resolve = parts[-1] == "no-resolve"
    value_parts = parts[1:-1] if has_no_resolve else parts[1:]
    require(len(value_parts) == 1 and value_parts[0], f"Malformed rule in {context}: {entry}")
    require(
        not has_no_resolve or rule_type in DESTINATION_IP_RULE_TYPES,
        f"no-resolve is only valid on destination-IP rules in {context}: {entry}",
    )
    require(
        rule_type not in DESTINATION_IP_RULE_TYPES or has_no_resolve,
        f"Destination-IP rule lacks no-resolve in {context}: {entry}",
    )
    return rule_type, value_parts[0], has_no_resolve


def _validate_review_schema(review: dict[str, Any], *, phase: str) -> None:
    require_keys(
        review,
        required={
            "schema_version",
            "reviewed_on",
            "purpose",
            "allowed_statuses",
            "items",
        },
        context="sources/review.yaml",
    )
    require(review["schema_version"] == 1, "Unsupported review schema_version")
    unreviewed_legacy_candidate = (
        phase == "legacy-import-candidate"
        and review["reviewed_on"] is None
        and review["items"] == []
    )
    require(
        isinstance(review["reviewed_on"], (str, date))
        or unreviewed_legacy_candidate,
        "review.reviewed_on must be a date",
    )
    require(isinstance(review["purpose"], str) and review["purpose"], "review.purpose must be text")
    allowed = review["allowed_statuses"]
    require(
        isinstance(allowed, list)
        and allowed
        and all(isinstance(status, str) and status for status in allowed),
        "review.allowed_statuses must be a non-empty string list",
    )
    require(len(allowed) == len(set(allowed)), "review.allowed_statuses must be unique")
    items = review["items"]
    require(isinstance(items, list), "review.items must be a list")
    item_ids: list[str] = []
    required_item_keys = {
        "id",
        "status",
        "scope",
        "summary",
        "evidence",
        "first_observed",
        "last_verified",
        "phase_2_candidate",
        "recommended_action",
        "current_product",
        "resolution",
    }
    for index, item in enumerate(items, start=1):
        require(isinstance(item, dict), f"review item {index} must be a mapping")
        require_keys(
            item,
            required=required_item_keys,
            context=f"review item {index}",
        )
        require(isinstance(item["id"], str) and item["id"], f"review item {index} has invalid id")
        item_ids.append(item["id"])
        require(
            item["status"] in allowed,
            f"review item {item['id']} uses undeclared status {item['status']}",
        )
        for key in {
            "scope",
            "summary",
            "phase_2_candidate",
            "recommended_action",
            "current_product",
            "resolution",
        }:
            require(
                isinstance(item[key], str) and item[key],
                f"review item {item['id']} has invalid {key}",
            )
        require(
            isinstance(item["evidence"], list)
            and all(isinstance(value, str) and value for value in item["evidence"]),
            f"review item {item['id']} has invalid evidence",
        )
        for key in {"first_observed", "last_verified"}:
            require(
                isinstance(item[key], (str, date)),
                f"review item {item['id']} has invalid {key}",
            )
    require(len(item_ids) == len(set(item_ids)), "review item ids must be unique")


def _validate_manifest(data: dict[str, Any]) -> tuple[Segment, ...]:
    require_keys(
        data,
        required={"schema_version", "profile", "urls", "rule_provider", "segments"},
        context="sources/manifest.yaml",
    )
    require(data["schema_version"] == 1, "Unsupported manifest schema_version")

    profile = data["profile"]
    require(isinstance(profile, dict), "manifest.profile must be a mapping")
    require_keys(
        profile,
        required={"id", "repository", "branch", "generated_root"},
        context="manifest.profile",
    )
    require(profile["id"] == "reversed-profile", "Unexpected profile id")
    require(profile["generated_root"] == "generated/reversed-profile", "Unexpected generated_root")

    urls = data["urls"]
    require(isinstance(urls, dict), "manifest.urls must be a mapping")
    require_keys(
        urls,
        required={"rules_base", "providers_base"},
        context="manifest.urls",
    )
    for key, value in urls.items():
        validate_https_url(value, context=f"manifest.urls.{key}")
    raw_root = (
        f"https://raw.githubusercontent.com/{profile['repository']}/"
        f"{profile['branch']}/{profile['generated_root']}"
    )
    require(
        urls
        == {
            "rules_base": f"{raw_root}/Ruleset",
            "providers_base": f"{raw_root}/Providers/Ruleset",
        },
        "Published URLs must match the configured GitHub repository and generated root",
    )

    provider = data["rule_provider"]
    require(isinstance(provider, dict), "manifest.rule_provider must be a mapping")
    require_keys(
        provider,
        required={"type", "behavior", "format", "interval", "path_template"},
        context="manifest.rule_provider",
    )
    require(
        provider
        == {
            "type": "http",
            "behavior": "classical",
            "format": "yaml",
            "interval": 86400,
            "path_template": "./ruleset/{slug}.yaml",
        },
        "Unsupported rule-provider rendering configuration",
    )

    records = data["segments"]
    require(isinstance(records, list) and records, "manifest.segments must be a non-empty list")
    segments: list[Segment] = []
    for expected_order, record in enumerate(records, start=1):
        require(isinstance(record, dict), f"Segment {expected_order} must be a mapping")
        kind = record.get("kind")
        if kind == "ruleset":
            require_keys(
                record,
                required={"order", "kind", "slug", "target", "scope", "source"},
                optional={"lite_target"},
                context=f"segment {expected_order}",
            )
        elif kind == "terminal":
            require_keys(
                record,
                required={"order", "kind", "slug", "target", "scope", "matcher"},
                context=f"segment {expected_order}",
            )
        else:
            raise ProfileError(f"Unsupported segment kind at {expected_order}: {kind}")
        require(record["order"] == expected_order, f"Segment order mismatch at {expected_order}")
        require(
            isinstance(record["slug"], str) and SLUG_PATTERN.fullmatch(record["slug"]),
            f"Invalid segment slug at {expected_order}",
        )
        require(
            isinstance(record["target"], str) and record["target"],
            f"Invalid segment target at {expected_order}",
        )
        require(
            record["scope"] in SCOPES,
            f"Invalid segment scope at {expected_order}",
        )
        if kind == "terminal":
            require(record["scope"] == SHARED_SCOPE, "FINAL segment must be shared by both products")
        segments.append(
            Segment(
                order=record["order"],
                kind=kind,
                slug=record["slug"],
                target=record["target"],
                scope=record["scope"],
                source=record.get("source"),
                matcher=record.get("matcher"),
                lite_target=record.get("lite_target"),
            )
        )

    terminals = [segment for segment in segments if segment.kind == "terminal"]
    require(len(terminals) == 1, "Manifest must contain exactly one terminal segment")
    require(segments[-1] == terminals[0], "Terminal segment must be last")
    require(
        terminals[0].slug == "final"
        and terminals[0].target == FINAL_TARGET
        and terminals[0].matcher == "MATCH",
        "Invalid FINAL segment",
    )
    rule_segments = [segment for segment in segments if segment.kind == "ruleset"]
    slugs = [segment.slug for segment in rule_segments]
    require(len(slugs) == len(set(slugs)), "Ruleset slugs must be unique")
    require("final" not in slugs, "The final slug is reserved")
    return tuple(segments)


def _validate_proxy_groups(data: dict[str, Any]) -> tuple[ProxyGroup, ...]:
    require_keys(
        data,
        required={"schema_version", "node_placeholder", "proxy_provider", "groups"},
        context="sources/proxy-groups.yaml",
    )
    require(data["schema_version"] == 1, "Unsupported proxy-group schema_version")
    require(data["node_placeholder"] == NODE_PLACEHOLDER, "Unexpected node placeholder")

    proxy_provider = data["proxy_provider"]
    require(isinstance(proxy_provider, dict), "proxy_provider must be a mapping")
    require_keys(
        proxy_provider,
        required={
            "name",
            "type",
            "url",
            "path",
            "interval",
            "subconverter_filter",
        },
        context="proxy_provider",
    )
    require(proxy_provider["name"] == "subscription", "Unexpected proxy-provider name")
    require(proxy_provider["type"] == "http", "Only HTTP proxy providers are supported")
    require(proxy_provider["url"] == "PUT_YOUR_SUBSCRIPTION_URL_HERE", "Real subscription URL is forbidden")
    validate_relative_posix_path(
        proxy_provider["path"],
        expected="./proxy_provider/subscription.yaml",
        context="proxy_provider.path",
    )
    require(proxy_provider["interval"] == 3600, "Unexpected proxy-provider refresh interval")
    require(proxy_provider["subconverter_filter"] == ".*", "Unexpected Subconverter node filter")

    records = data["groups"]
    require(isinstance(records, list) and records, "groups must be a non-empty list")
    groups: list[ProxyGroup] = []
    for expected_order, record in enumerate(records, start=1):
        require(isinstance(record, dict), f"Proxy group {expected_order} must be a mapping")
        require_keys(
            record,
            required={"order", "name", "type", "scope", "members"},
            context=f"proxy group {expected_order}",
        )
        require(record["order"] == expected_order, f"Proxy-group order mismatch at {expected_order}")
        require(isinstance(record["name"], str) and record["name"], f"Invalid group name at {expected_order}")
        require(record["type"] == "select", f"Unsupported group type for {record['name']}")
        require(
            record["scope"] in SCOPES,
            f"Invalid proxy-group scope for {record['name']}",
        )
        members = record["members"]
        require(
            isinstance(members, list) and all(isinstance(member, str) and member for member in members),
            f"Invalid members for {record['name']}",
        )
        require(
            members.count(NODE_PLACEHOLDER) == 1 and members[-1] == NODE_PLACEHOLDER,
            f"Subscription nodes must be a unique suffix in {record['name']}",
        )
        groups.append(
            ProxyGroup(
                order=record["order"],
                name=record["name"],
                type=record["type"],
                scope=record["scope"],
                members=tuple(members),
            )
        )

    names = [group.name for group in groups]
    require(len(names) == len(set(names)), "Proxy-group names must be unique")
    name_set = set(names)
    for group in groups:
        for member in group.members[:-1]:
            require(
                member in {"DIRECT", "REJECT"} or member in name_set,
                f"Proxy group {group.name} references unknown member {member}",
            )
    return tuple(groups)


def _validate_quality_baseline_schema(quality: dict[str, Any]) -> None:
    require_keys(
        quality,
        required={
            "schema_version",
            "phase",
            "measured_on",
            "products",
            "exact_duplicates_within_segment",
            "known_non_strict_cidrs",
            "next_gate",
        },
        context="sources/quality-baseline.yaml",
    )
    require(quality["schema_version"] == 1, "Unsupported quality-baseline schema")
    products = quality["products"]
    require(
        isinstance(products, dict) and set(products) == set(PRODUCTS),
        "Quality baseline must define exactly the standard product",
    )
    for product in PRODUCTS:
        section = products[product]
        require(isinstance(section, dict), f"Quality baseline {product} must be a mapping")
        require_keys(
            section,
            required={"scope", "first_match_unreachable"},
            context=f"quality baseline {product}",
        )
        scope = section["scope"]
        require(
            isinstance(scope, dict) and set(scope) == SCOPE_METRIC_KEYS,
            f"Quality baseline {product} scope schema differs",
        )
        require(
            all(isinstance(scope[key], int) and not isinstance(scope[key], bool) for key in SCOPE_METRIC_KEYS),
            f"Quality baseline {product} scope metrics must be integers",
        )
        coverage = section["first_match_unreachable"]
        require(
            isinstance(coverage, dict)
            and set(coverage) == {"global", "within_same_segment", "cross_segment_only"},
            f"Quality baseline {product} coverage schema differs",
        )
        for category in ("global", "within_same_segment"):
            metrics = coverage[category]
            require(
                isinstance(metrics, dict)
                and set(metrics)
                == {
                    "exact_occurrences",
                    "broad_coverage_occurrences",
                    "overlap_between_categories",
                    "union",
                }
                and all(
                    isinstance(value, int) and not isinstance(value, bool)
                    for value in metrics.values()
                ),
                f"Quality baseline {product} {category} coverage differs",
            )
        require(
            isinstance(coverage["cross_segment_only"], dict)
            and set(coverage["cross_segment_only"]) == {"union"}
            and isinstance(coverage["cross_segment_only"]["union"], int)
            and not isinstance(coverage["cross_segment_only"]["union"], bool),
            f"Quality baseline {product} cross-segment coverage differs",
        )

    next_gate = quality["next_gate"]
    require(
        isinstance(next_gate, dict),
        "quality baseline next_gate must be a mapping",
    )
    common_gate = {
        "exact_duplicate_occurrences_beyond_first",
        "non_strict_cidr_entries",
        "semantic_coverage_must_not_increase",
        "cross_segment_dependencies_must_not_increase",
    }
    phase = quality["phase"]
    if phase in {"phase-3-direct-recovery", "public-single-product"}:
        require_keys(
            next_gate,
            required=common_gate
            | {
                "direct_default_to_final_violations",
                "recovery_ledger",
                "intentional_cloud_capture_count",
                "cloud_routing_ledger",
            },
            context="quality baseline next_gate",
        )
        require(
            next_gate
            == {
                "exact_duplicate_occurrences_beyond_first": 0,
                "non_strict_cidr_entries": 0,
                "semantic_coverage_must_not_increase": True,
                "cross_segment_dependencies_must_not_increase": True,
                "direct_default_to_final_violations": 0,
                "recovery_ledger": "tests/fixtures/phase-3-recovery-ledger.json",
                "intentional_cloud_capture_count": 19,
                "cloud_routing_ledger": "tests/fixtures/cloud-routing-ledger.json",
            },
            "Unsupported Phase 3 recovery next_gate",
        )
    elif phase == "legacy-import-candidate":
        require_keys(
            next_gate,
            required=common_gate,
            context="quality baseline next_gate",
        )
        require(
            next_gate
            == {
                "exact_duplicate_occurrences_beyond_first": quality[
                    "exact_duplicates_within_segment"
                ]["occurrences_beyond_first"],
                "non_strict_cidr_entries": len(
                    quality["known_non_strict_cidrs"]["entries"]
                ),
                "semantic_coverage_must_not_increase": True,
                "cross_segment_dependencies_must_not_increase": True,
            },
            "Unsupported legacy-import next_gate",
        )
    else:
        raise ProfileError(f"Unsupported quality baseline phase: {phase!r}")


def scope_metrics(sources: ProfileSources, *, product: str) -> dict[str, int]:
    rule_segments = sources.rule_segments_for(product)
    entries = [
        entry
        for segment in rule_segments
        for entry in sources.rules[segment.slug]
    ]
    destination_entries = [
        entry
        for entry in entries
        if entry.split(",", 1)[0] in DESTINATION_IP_RULE_TYPES
    ]
    return {
        "rule_files": len(rule_segments),
        "rule_segments": len(rule_segments),
        "terminal_segments": sum(
            segment.kind == "terminal" for segment in sources.segments_for(product)
        ),
        "proxy_groups": len(sources.proxy_groups_for(product)),
        "rules_in_files": len(entries),
        "rules_with_terminal": len(entries) + 1,
        "destination_ip_rules": len(destination_entries),
        "destination_ip_rules_without_no_resolve": sum(
            not parse_rule(entry, context=f"{product} scope metric")[2]
            for entry in destination_entries
        ),
    }


def _known_non_strict_cidrs(quality: dict[str, Any]) -> list[dict[str, str]]:
    section = quality.get("known_non_strict_cidrs")
    if not isinstance(section, dict):
        raise ProfileError("quality baseline lacks known_non_strict_cidrs")
    records = section.get("entries")
    if not isinstance(records, list):
        raise ProfileError("known_non_strict_cidrs.entries must be a list")
    result: list[dict[str, str]] = []
    for record in records:
        require(
            isinstance(record, dict)
            and set(record) == {"slug", "rule"}
            and isinstance(record["slug"], str)
            and isinstance(record["rule"], str),
            "Invalid known non-strict CIDR record",
        )
        result.append({"slug": record["slug"], "rule": record["rule"]})
    return result


def _validate_rules(
    root: Path,
    segments: tuple[Segment, ...],
    quality: dict[str, Any],
    *,
    direct_default_targets: AbstractSet[str],
) -> dict[str, tuple[str, ...]]:
    rules_dir = (root / "rules").resolve()
    rules: dict[str, tuple[str, ...]] = {}
    expected_names: set[str] = set()
    invalid_cidrs: list[dict[str, str]] = []
    for segment in segments:
        if segment.kind != "ruleset":
            continue
        if segment.source is None:
            raise ProfileError(f"Ruleset {segment.slug} lacks a source")
        source = segment.source
        source_path = (root / source).resolve()
        require(source_path.is_relative_to(root.resolve()), f"Rule source escapes sources/: {source}")
        require(
            source_path == rules_dir / f"{segment.slug}.list",
            f"Rule source must match its slug: {segment.slug}",
        )
        expected_names.add(source_path.name)
        entries = read_rule_lines(source_path)
        for entry in entries:
            rule_type, value, _ = parse_rule(entry, context=source)
            # Checked per product rather than on the full build's target. The
            # two currently agree, but that is a property of how the lite build
            # folds today, not a guarantee — a future fold that landed a
            # keyword rule on a DIRECT policy would otherwise pass unnoticed.
            require(
                not (
                    any(
                        segment.target_for(product) in direct_default_targets
                        for product in PRODUCTS
                    )
                    and rule_type == "DOMAIN-KEYWORD"
                ),
                f"DIRECT-default rules must use anchored domain matchers: {segment.slug}: {entry}",
            )
            if rule_type in {"IP-CIDR", "IP-CIDR6"}:
                try:
                    network = ip_network(value, strict=True)
                    require(
                        (rule_type == "IP-CIDR" and isinstance(network, IPv4Network))
                        or (rule_type == "IP-CIDR6" and isinstance(network, IPv6Network)),
                        f"CIDR family differs from rule type in {segment.source}: {entry}",
                    )
                except ValueError:
                    invalid_cidrs.append({"slug": segment.slug, "rule": entry})
            rules[segment.slug] = entries

    actual_names = {path.name for path in rules_dir.glob("*.list")}
    require(actual_names == expected_names, "Canonical rule files do not exactly match manifest")
    require(
        invalid_cidrs == _known_non_strict_cidrs(quality),
        "Non-strict CIDR set differs from the explicit temporary baseline",
    )

    duplicate_section = quality.get("exact_duplicates_within_segment")
    if not isinstance(duplicate_section, dict):
        raise ProfileError("Quality baseline lacks exact duplicate metrics")
    actual_by_slug: dict[str, int] = {}
    for slug, entries in rules.items():
        counts = Counter(entries)
        duplicates = sum(count - 1 for count in counts.values() if count > 1)
        if duplicates:
            actual_by_slug[slug] = duplicates
    require(
        actual_by_slug == duplicate_section.get("by_slug"),
        "Per-segment exact duplicate baseline differs from canonical rules",
    )
    require(
        sum(actual_by_slug.values()) == duplicate_section.get("occurrences_beyond_first"),
        "Exact duplicate total differs from canonical rules",
    )
    return rules


def load_profile_sources(root: Path) -> ProfileSources:
    require_no_symlinks(root, context="Canonical sources")
    root = root.resolve()
    require(root.is_dir(), f"Sources directory does not exist: {root}")
    expected_root_files = {
        "manifest.yaml",
        "proxy-groups.yaml",
        "upstreams.yaml",
        "quality-baseline.yaml",
        "review.yaml",
    }
    actual_root_files = {path.name for path in root.iterdir() if path.is_file()}
    require(actual_root_files == expected_root_files, "Unexpected or missing source metadata files")
    require(
        {path.name for path in root.iterdir() if path.is_dir()} == {"rules"},
        "sources/ may only contain the rules/ directory",
    )

    manifest = load_yaml_mapping(root / "manifest.yaml")
    proxy_groups_document = load_yaml_mapping(root / "proxy-groups.yaml")
    quality = load_yaml_mapping(root / "quality-baseline.yaml")
    upstreams = load_yaml_mapping(root / "upstreams.yaml")
    review = load_yaml_mapping(root / "review.yaml")

    segments = _validate_manifest(manifest)
    proxy_groups = _validate_proxy_groups(proxy_groups_document)
    _validate_quality_baseline_schema(quality)
    _validate_review_schema(review, phase=quality["phase"])
    group_names = {group.name for group in proxy_groups}
    direct_default_targets = {"DIRECT"} | {
        group.name for group in proxy_groups if group.members[0] == "DIRECT"
    }
    rules = _validate_rules(
        root,
        segments,
        quality,
        direct_default_targets=direct_default_targets,
    )
    for product in PRODUCTS:
        published = {
            group.name
            for group in proxy_groups
            if group.scope in (SHARED_SCOPE, product)
        }
        for segment in segments:
            if segment.kind != "ruleset" or segment.scope not in (SHARED_SCOPE, product):
                continue
            target = segment.target_for(product)
            require(
                target == "DIRECT" or target in published,
                f"Ruleset {segment.slug} targets policy {target}, which {product} does not publish",
            )
    # A redirect that points somewhere both products publish is not a redirect,
    # it is a second way to write the same thing; the lite mapping stays legible
    # only while every entry in it actually moves the segment somewhere else.
    for segment in segments:
        if segment.lite_target is None:
            continue
        require(
            segment.lite_target != segment.target,
            f"Ruleset {segment.slug} redirects to the policy it already uses",
        )
    require(
        segments[-1].kind == "terminal" and segments[-1].scope == SHARED_SCOPE,
        "Every product must inherit one final terminal segment",
    )

    source_text = "\n".join(
        path.read_text(encoding="utf-8")
        for path in root.rglob("*")
        if path.is_file()
    )
    require(not WINDOWS_ABSOLUTE_PATH.search(source_text), "Absolute Windows path found in sources")
    require(not POSIX_ABSOLUTE_PATH.search(source_text), "Absolute POSIX path found in sources")
    require(not SENSITIVE_FIELD.search(source_text), "Sensitive connection field found in sources")
    require(
        not KNOWN_CREDENTIAL_PATTERN.search(source_text),
        "Credential-shaped token found in sources",
    )

    loaded = ProfileSources(
        root=root,
        manifest=manifest,
        proxy_groups_document=proxy_groups_document,
        quality_baseline=quality,
        upstreams=upstreams,
        review=review,
        segments=segments,
        proxy_groups=proxy_groups,
        rules=rules,
    )
    for product in PRODUCTS:
        require(
            scope_metrics(loaded, product=product)
            == quality["products"][product]["scope"],
            f"Canonical {product} scope differs from the quality baseline",
        )
    return loaded


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8", newline="\n")


def write_yaml(path: Path, data: Any) -> None:
    write_text(
        path,
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=1000),
    )


def ini_group_line(group: ProxyGroup, node_filter: str) -> str:
    tokens = [node_filter if member == NODE_PLACEHOLDER else f"[]{member}" for member in group.members]
    return "`".join([f"custom_proxy_group={group.name}", group.type, *tokens])


def _write_ruleset_files(
    output: Path,
    *,
    slug: str,
    source_path: Path | None,
    entries: tuple[str, ...],
) -> None:
    destination = output / "Ruleset" / f"{slug}.list"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source_path is None:
        write_text(destination, "\n".join(entries))
    else:
        destination.write_bytes(source_path.read_bytes())
    write_yaml(
        output / "Providers" / "Ruleset" / f"{slug}.yaml",
        {"payload": list(entries)},
    )


def generated_ruleset_alias_entries(
    sources: ProfileSources, alias: GeneratedRulesetAlias
) -> tuple[str, ...] | None:
    entries = sources.rules.get(alias.canonical)
    if entries is None:
        return None
    selected = entries[alias.start : alias.end]
    require(
        len(selected) == alias.end - alias.start,
        f"Generated compatibility alias range is incomplete: {alias.canonical}",
    )
    return selected


def _write_rulesets(output: Path, sources: ProfileSources) -> None:
    for segment in sources.rule_segments:
        _write_ruleset_files(
            output,
            slug=segment.slug,
            source_path=sources.root / str(segment.source),
            entries=sources.rules[segment.slug],
        )
    for alias_slug, alias in GENERATED_RULESET_ALIASES.items():
        entries = generated_ruleset_alias_entries(sources, alias)
        if entries is None:
            continue
        _write_ruleset_files(
            output,
            slug=alias_slug,
            source_path=None,
            entries=entries,
        )
        require(
            file_sha256(output / "Ruleset" / f"{alias_slug}.list")
            == alias.list_sha256,
            f"Generated compatibility Ruleset changed: {alias_slug}",
        )
        require(
            file_sha256(output / "Providers" / "Ruleset" / f"{alias_slug}.yaml")
            == alias.provider_sha256,
            f"Generated compatibility provider changed: {alias_slug}",
        )


def _subconverter_lines(
    sources: ProfileSources,
    *,
    product: str,
    local: bool,
) -> list[str]:
    urls = sources.manifest["urls"]
    lines = ["[custom]", ""]
    for segment in sources.segments_for(product):
        if segment.kind == "terminal":
            lines.append(f"ruleset={segment.target_for(product)},[]FINAL")
        elif local:
            lines.append(f"ruleset={segment.target_for(product)},Ruleset/{segment.slug}.list")
        else:
            lines.append(
                f"ruleset={segment.target_for(product)},{urls['rules_base']}/{segment.slug}.list"
            )

    node_filter = sources.proxy_groups_document["proxy_provider"]["subconverter_filter"]
    group_lines = [
        ini_group_line(group, node_filter)
        for group in sources.proxy_groups_for(product)
    ]
    lines.extend(
        [
            "",
            "enable_rule_generator=true",
            "overwrite_original_rules=true",
            "",
            *group_lines,
            "",
            "# Subscription nodes are supplied dynamically; ports, DNS, and TUN remain client-owned.",
        ]
    )
    return lines


# The two products share every rule file; only the policy a segment points at
# differs, so the lite entry point is a second rendering of the same corpus
# rather than a second corpus.
PRODUCT_CONFIG_NAMES = {
    CORE_PRODUCT: "ekko-rules.ini",
    LITE_PRODUCT: "ekko-rules-lite.ini",
}
PRODUCT_TEMPLATE_NAMES = {
    CORE_PRODUCT: "reversed-template.yaml",
    LITE_PRODUCT: "reversed-template-lite.yaml",
}


def _write_subconverter(output: Path, sources: ProfileSources) -> None:
    for product in PRODUCTS:
        write_text(
            output / "config" / PRODUCT_CONFIG_NAMES[product],
            "\n".join(
                _subconverter_lines(
                    sources,
                    product=product,
                    local=False,
                )
            ),
        )


def _mihomo_config(sources: ProfileSources, *, product: str) -> dict[str, Any]:
    provider_settings = sources.manifest["rule_provider"]
    providers_base = sources.manifest["urls"]["providers_base"]
    rule_providers: dict[str, Any] = {}
    rules: list[str] = []
    for segment in sources.segments_for(product):
        if segment.kind == "terminal":
            rules.append(f"MATCH,{segment.target_for(product)}")
            continue
        rule_providers[segment.slug] = {
            "type": provider_settings["type"],
            "behavior": provider_settings["behavior"],
            "format": provider_settings["format"],
            "url": f"{providers_base}/{segment.slug}.yaml",
            "path": provider_settings["path_template"].format(slug=segment.slug),
            "interval": provider_settings["interval"],
        }
        rules.append(f"RULE-SET,{segment.slug},{segment.target_for(product)}")

    proxy_provider = sources.proxy_groups_document["proxy_provider"]
    config: dict[str, Any] = {}
    config["proxy-providers"] = {
        proxy_provider["name"]: {
            "type": proxy_provider["type"],
            "url": proxy_provider["url"],
            "path": proxy_provider["path"],
            "interval": proxy_provider["interval"],
        }
    }
    config["proxy-groups"] = [
        {
            "name": group.name,
            "type": group.type,
            "proxies": [
                member for member in group.members if member != NODE_PLACEHOLDER
            ],
            "use": [proxy_provider["name"]],
        }
        for group in sources.proxy_groups_for(product)
    ]
    config["rule-providers"] = rule_providers
    config["rules"] = rules
    return config


def _write_mihomo(output: Path, sources: ProfileSources) -> None:
    for product in PRODUCTS:
        write_yaml(
            output / "Mihomo" / PRODUCT_TEMPLATE_NAMES[product],
            _mihomo_config(sources, product=product),
        )


def _restored_rule(entry: str, target: str) -> str:
    parts = entry.split(",")
    if parts[-1] == "no-resolve":
        return ",".join([*parts[:-1], target, "no-resolve"])
    return f"{entry},{target}"


def _rule_matcher(entry: str) -> str:
    parts = entry.split(",")
    return ",".join(parts[:-1]) if parts[-1] == "no-resolve" else entry


def _product_analysis(sources: ProfileSources, product: str) -> dict[str, Any]:
    restored_rules: list[str] = []
    matcher_targets: dict[str, set[str]] = defaultdict(set)
    segment_records: list[dict[str, Any]] = []
    position = 1
    for product_index, segment in enumerate(sources.segments_for(product), start=1):
        # A product's analysis must describe that product. Reading `target`
        # here named the full build's policies in the lite build's analysis,
        # for groups the lite configuration does not even define.
        target = segment.target_for(product)
        if segment.kind == "terminal":
            segment_records.append(
                {
                    "index": product_index,
                    "manifest_order": segment.order,
                    "start": position,
                    "end": position,
                    "count": 1,
                    "target": target,
                    "slug": segment.slug,
                    "scope": segment.scope,
                    "rule_types": {"MATCH": 1},
                }
            )
            continue
        entries = sources.rules[segment.slug]
        types = Counter(entry.split(",", 1)[0] for entry in entries)
        for entry in entries:
            restored = _restored_rule(entry, target)
            restored_rules.append(restored)
            matcher_targets[_rule_matcher(entry)].add(target)
        segment_records.append(
            {
                "index": product_index,
                "manifest_order": segment.order,
                "start": position,
                "end": position + len(entries) - 1,
                "count": len(entries),
                "target": target,
                "slug": segment.slug,
                "scope": segment.scope,
                "rule_types": dict(types),
            }
        )
        position += len(entries)

    duplicate_counts = Counter(restored_rules)
    product_slugs = {segment.slug for segment in sources.rule_segments_for(product)}
    destination_ip_rules = destination_ip_rule_count(
        sources.rules[slug] for slug in product_slugs
    )
    return {
        "summary": {
            "proxy_group_count": len(sources.proxy_groups_for(product)),
            "ruleset_count": len(sources.rule_segments_for(product)),
            "segment_count": len(sources.segments_for(product)),
            "rule_count": len(restored_rules) + 1,
            "destination_ip_rule_count": destination_ip_rules,
        },
        "quality": {
            "first_match_unreachable": coverage_metrics(sources, product=product),
            "exact_duplicate_occurrences_beyond_first": sum(
                count - 1 for count in duplicate_counts.values() if count > 1
            ),
            "exact_duplicate_rule_keys": sum(
                1 for count in duplicate_counts.values() if count > 1
            ),
            "matchers_routed_to_multiple_targets": sum(
                1 for targets in matcher_targets.values() if len(targets) > 1
            ),
        },
        "segments": segment_records,
    }


def build_analysis(sources: ProfileSources) -> dict[str, Any]:
    return {
        "canonical_source": "sources/",
        "products": {
            product: _product_analysis(sources, product) for product in PRODUCTS
        },
        "invariants": {
            "manifest_order_is_contiguous": True,
            "terminal_is_unique_and_last_per_product": True,
            "ruleset_slugs_are_unique": True,
            "proxy_group_references_are_closed_per_product": True,
            "all_destination_ip_rules_use_no_resolve": True,
            "baseline": "sources/quality-baseline.yaml",
        },
        "security": {
            "contains_proxy_nodes": False,
            "contains_real_subscription_url": False,
            "contains_source_credentials": False,
        },
    }


def _write_readmes(output: Path, sources: ProfileSources) -> None:
    rules_base = sources.manifest["urls"]["rules_base"]
    profile = sources.manifest["profile"]
    raw_root = (
        f"https://raw.githubusercontent.com/{profile['repository']}/"
        f"{profile['branch']}/{profile['generated_root']}"
    )
    subconverter_config_url = f"{raw_root}/config/ekko-rules.ini"
    rulesets = len(sources.rule_segments_for(CORE_PRODUCT))
    segments = len(sources.segments_for(CORE_PRODUCT))
    groups = len(sources.proxy_groups_for(CORE_PRODUCT))
    lite_groups = len(sources.proxy_groups_for(LITE_PRODUCT))
    chinese = f"""# Ekko Rules

[English](README_EN.md)

面向 Subconverter 与 Mihomo 的标准分流规则产品，同一套规则发布为两个构建：完整版 {groups} 个策略组，精简版 {lite_groups} 个。本目录由仓库规范源确定性生成，不包含代理服务器、密码、UUID、密钥或真实订阅地址。

## 入口

- `config/ekko-rules.ini`：Subconverter 在线预设（完整版），不接管 Clash 基础配置。
- `config/ekko-rules-lite.ini`：同上，精简版。
- `Mihomo/reversed-template.yaml`：Mihomo 模板（完整版），使用前替换订阅地址占位符。
- `Mihomo/reversed-template-lite.yaml`：同上，精简版。
- `Ruleset/*.list` 与 `Providers/Ruleset/*.yaml`：两个入口依赖的同一套规则；已合并分段的旧名称仅保留合并前原始内容的 Raw URL 兼容副本，不进入活动模板或规则计数。
- `analysis.json` 与 `manifest.json`：质量统计及 SHA-256 文件清单，兼容副本同样纳入哈希闭集。

## 在线订阅转换

订阅转换由三个部分协作：转换前端提供输入界面并向后端提交请求；转换后端实际拉取真实订阅和 Ekko Rules 远程配置，因此后端运营方能够知道包含 token 的完整订阅地址；Ekko Rules 只提供公开规则、顺序、策略组和映射，不接收或保存用户订阅。仅自托管前端但继续调用公共后端，不能隐藏订阅地址；需要保护它时，应使用可信或自托管的转换后端。

打开支持自定义远程配置的 Subconverter 前端：推荐 `https://sub.v1.mk/`，它支持 AnyTLS 等较新协议；`https://acl4ssr-sub.github.io/` 是常用备选，但协议支持较旧，可能无法转换 AnyTLS 等较新协议。订阅链接填写自己的节点订阅，生成类型选择 `Clash`，远程配置填写：

```text
{subconverter_config_url}
```

粘贴完整地址后，下拉列表会出现相同的完整 URL；必须点击该 URL 候选项完成选择，不能只粘贴或只按 Enter。成功后输入框会变回只读状态并完整显示该 URL。确认不再显示“默认”后再生成订阅链接。不要只看输入框是否有空格：部分前端会在提交时自动插入前导空格，必须检查最终生成地址是 `config=https%3A...` 而不是 `config=%20https%3A...`。若出现 `%20`，请删除远程配置、重新粘贴并点击完整 URL 候选，再生成并复查，直到 `%20` 消失；否则转换器可能读取失败并回退到网站默认预设。转换后端必须获得完整订阅地址才能拉取节点并完成转换，因此不要把它当作匿名中转。

Ruleset 地址前缀：`{rules_base}`。

## 重点分流

- `🛑 广告拦截` 使用固定版本锚定域名规则并默认 `REJECT`，仍可手动改为节点或 `DIRECT`；
- OpenAI、Claude 独立，Gemini、Grok、Microsoft AI、Cursor、Figma 及 Kimi、Z.ai、Qwen、MiniMax 国际站等归入海外 AI；DeepSeek、小红书和国产 AI 大陆站进入默认直连的国内网站；
- `📦 AI 下载` 在两版中均默认跟随 `♻️ 手动切换`，可为 ComfyUI 环境包、PyTorch 安装包、Hugging Face 和 Civitai 的专用文件主机单独选节点。三个 AI 平台的主站和 API 仍走 `🧲 海外 AI`。
- YouTube、Netflix、Disney+、Apple TV+、HBO GO/MAX、Prime Video、DAZN 等重点流媒体单独处理；HBO GO 与 Max 共用一组，DAZN 保持独立；
- 美国长尾统一归入 `🎬 美国流媒体`，港澳台、B站港澳台、东南亚、日本、韩国、`🎬 爱奇艺国际` 和国内流媒体分别处理；
- 游戏平台与游戏下载分开；社交、聊天、Discord 和邮件分别处理；
- `🖥️ 远程串流流量` 默认 `DIRECT`，承载数据面——Tailscale 的 DERP 中继与控制面、ZeroTier 根服务器、Parsec 与 RustDesk 会话端点、NetBird 信令与中继、Moonlight、Sunshine、TeamViewer、AnyDesk、Chrome 远程桌面、Steam Link 和 Microsoft RDP，防止远程访问大流量绕行代理；
- `🖥️ 远程串流后台` 默认 `♻️ 手动切换`，只收各家管理后台与官网。分开是因为同一个厂商后缀盖着两件事：控制台在大陆直连打不开，而同后缀下的中继却承载串流负载；
- `🧑‍💻 开发服务` 第一项为 `♻️ 手动切换`，覆盖主流开发官网、API、包仓库和下载链路；用户可临时改为 `DIRECT`；
- `🎨 Adobe` 第一项为 `♻️ 手动切换`，可为 Creative Cloud、Acrobat、Behance 等单独固定兼容节点，也可切到 `REJECT` 阻断 Adobe 联网；精简版归入 `🚀 国外服务`；
- `☁️ 国内云服务` 默认 `DIRECT`，覆盖国内云官网、控制台、API、对象存储和 CDN；`☁️ 海外云服务` 默认 `♻️ 手动切换`，覆盖全球 AWS、Azure、Google Cloud、Cloudflare、DigitalOcean、Vultr、Linode/Akamai、Oracle Cloud 及国内厂商海外区域端点；广告和具体业务规则仍优先；
- `🛒 海外购物` 默认 `♻️ 手动切换`，覆盖各区域亚马逊、eBay、Etsy、日本店铺与转运代购及地区电商——这类站点的店面内容与人机验证取决于出口 IP，独立成组便于单独挑节点；
- `💳 金融服务` 默认 `♻️ 手动切换`，覆盖支付汇款、虚拟卡、接码与虚拟号码，以及海外银行与券商——金融账号按“在哪里用”被核对，需要一个能单独钉死的出口；国内银行仍在默认直连的 `🌏 国内网站`；
- `🪪 身份与资格验证` 默认 `♻️ 手动切换`，覆盖 SheerID、UNiDAYS、Student Beans、ID.me、Persona、Veriff 和 Sumsub 的验证链路。Claude 自有的 `portal.anthropic.com` 随 Claude 主站分流。精简版将第三方验证链路归入 `🚀 国外服务`。
- 音乐、云盘、Microsoft、Apple、Google 和国内网站均有对应分组；`🔞 NSFW` 默认 `REJECT`，仍可手动改为节点或 `DIRECT`；
- 未命中规则的流量交给 `🐟 漏网之鱼`。

`🛑 广告拦截` 与 `🔞 NSFW` 默认选择 `REJECT`；所有策略组均可自行切换，不启用自动测速。若拦截影响个别应用功能，可临时把广告组改为 `DIRECT` 或其他策略。

## 中国大陆域名、IP 与 DNS

末尾路由顺序固定为：

```text
全部具体业务规则
→ 五个非微软 late-recovery ruleset
→ 海外云服务 → 国内云服务
→ 微软服务及其 late-recovery → Google
→ 海外购物
→ 身份与资格验证
→ 大陆宽域根域
→ GEOIP,CN,DIRECT,no-resolve
→ MATCH,🐟 漏网之鱼
```

大陆域名规则使用经评审的 `DOMAIN` 与 `DOMAIN-SUFFIX`。末尾的大陆宽域根域段在九条既有根域之后增加 `.cn` 兜底，覆盖未被具体规则分类的 `.cn` 及 `.com.cn` 等域名，进入默认 `DIRECT` 的 `🌏 国内网站`。已有代理、广告拦截和具体业务分类均先匹配；不增加其他公共后缀、`GEOSITE`、关键词或正则规则。`.cn` 直连是路由默认策略，不代表所有站点均托管于大陆。

末尾 GEOIP 继续补充中国大陆目标 IP。`no-resolve` 阻止该匹配器主动解析域名；客户端已有目标 IP 时仍可匹配。所有目标 IP 规则均保留 `no-resolve`，未命中的流量进入 `🐟 漏网之鱼`。

两个构建共用 {rulesets} 个 ruleset 与 {segments} 个区段，只有策略组数量不同：完整版 {groups} 个，精简版 {lite_groups} 个。精简版不删除任何规则，只是把分段改指到合并后的策略组，每一段的最终动作与完整版一致；代价是不能按服务分别挑节点。不提供自动测速、Full、local 或 Extended 变体。
"""
    english = f"""# Ekko Rules

[中文](README.md)

A standard routing-rules product for Subconverter and Mihomo, published as two builds of the same rules: {groups} policy groups in the full build, {lite_groups} in the lite one. This directory is generated deterministically from canonical repository sources and contains no proxy nodes, passwords, UUIDs, keys, or real subscription URLs.

## Entry points

- `config/ekko-rules.ini`: Online Subconverter preset (full build) without a Clash base override.
- `config/ekko-rules-lite.ini`: The same, lite build.
- `Mihomo/reversed-template.yaml`: Mihomo template (full build); replace the subscription URL placeholder before use.
- `Mihomo/reversed-template-lite.yaml`: The same, lite build.
- `Ruleset/*.list` and `Providers/Ruleset/*.yaml`: The shared rules consumed by both entry points; retired names of consolidated segments preserve their original pre-merge contents only as Raw-URL compatibility copies and do not enter active templates or rule counts.
- `analysis.json` and `manifest.json`: Quality metrics and the closed SHA-256 inventory, including the compatibility copies.

## Online subscription conversion

Subscription conversion combines three parts: the frontend collects inputs and submits a request; the backend fetches the real subscription and the Ekko Rules remote configuration, so its operator can know the complete token-bearing subscription URL; Ekko Rules provides only public rules, order, policy groups, and mappings and never receives or stores the user subscription. Self-hosting only the frontend while still calling a public backend does not hide that URL; protecting it requires a trusted or self-hosted conversion backend.

Open a Subconverter frontend that accepts custom remote configurations. `https://sub.v1.mk/` is recommended because it supports newer protocols such as AnyTLS. `https://acl4ssr-sub.github.io/` is a popular alternative with older protocol support and may not convert AnyTLS or other newer protocols. Supply your own node subscription, choose `Clash` as the target, and enter:

```text
{subconverter_config_url}
```

After pasting the complete URL, click the identical full-URL candidate shown in the dropdown; pasting it or pressing Enter alone is not sufficient. A successful selection returns the field to read-only mode while displaying the full URL. Confirm that it no longer says "Default" before generating the subscription. Do not rely only on the visible input: some frontends insert a leading space during submission, so inspect the final generated URL and require `config=https%3A...`, not `config=%20https%3A...`. If `%20` appears, delete the remote configuration, paste it again, click the complete URL candidate, regenerate, and recheck until `%20` is gone; otherwise the converter may fail to load Ekko Rules and fall back to its default preset. The backend needs the complete subscription URL to fetch nodes and perform the conversion, so it is not an anonymous relay.

Ruleset URL prefix: `{rules_base}`.

## Key routing groups

- `🛑 广告拦截` uses pinned anchored domain rules and defaults to `REJECT`, while remaining manually switchable to a node or `DIRECT`;
- OpenAI and Claude are independent; Gemini, Grok, Microsoft AI, Cursor, Figma, and international Kimi, Z.ai, Qwen, and MiniMax sites use Overseas AI; DeepSeek, Xiaohongshu, and mainland Chinese AI sites use the default-direct mainland group;
- Both builds offer `📦 AI 下载` for ComfyUI environments, PyTorch packages, and dedicated Hugging Face and Civitai file hosts. It follows `♻️ 手动切换` by default. Comfy, Hugging Face, and Civitai sites and APIs use `🧲 海外 AI`.
- YouTube, Netflix, Disney+, Apple TV+, HBO GO/MAX, Prime Video, and DAZN are handled separately; HBO GO and Max share one group, while DAZN remains independent;
- US long-tail services use `🎬 美国流媒体`; HMT, Bilibili HMT, Southeast Asia, Japan, Korea, `🎬 爱奇艺国际`, and mainland media are handled separately;
- game platforms are separate from game downloads; social, messaging, Discord, and email are separated;
- `🖥️ 远程串流流量` defaults to `DIRECT` and carries the data plane — Tailscale DERP relays and control plane, ZeroTier root servers, Parsec and RustDesk session endpoints, NetBird signalling and relay, Moonlight, Sunshine, TeamViewer, AnyDesk, Chrome Remote Desktop, Steam Link, and Microsoft RDP — so high-volume remote access does not traverse a proxy unnecessarily;
- `🖥️ 远程串流后台` defaults to `♻️ 手动切换` and holds only the vendors' admin consoles and websites. They are separate because one vendor suffix covers two jobs: the console cannot be reached on a direct path from the mainland, while the relays beneath it carry the streaming payload;
- `🧑‍💻 开发服务` lists `♻️ 手动切换` first and covers mainstream developer sites, APIs, registries, and downloads; it can be switched temporarily to `DIRECT`;
- `🎨 Adobe` lists `♻️ 手动切换` first so Creative Cloud, Acrobat, Behance, and related services can be pinned to a compatible exit, or switched to `REJECT` to block Adobe traffic; the lite build folds it into `🚀 国外服务`;
- `☁️ 国内云服务` defaults to `DIRECT` for domestic cloud websites, consoles, APIs, object storage, and CDNs; `☁️ 海外云服务` defaults to `♻️ 手动切换` for global AWS, Azure, Google Cloud, Cloudflare, DigitalOcean, Vultr, Linode/Akamai, Oracle Cloud, and overseas regional endpoints from mainland cloud vendors; advertising and concrete business rules remain earlier;
- `🛒 海外购物` defaults to `♻️ 手动切换` and covers the regional Amazon storefronts, eBay, Etsy, Japanese shops, cross-border forwarding services, and regional retailers — what these sites show and whether they challenge you depends on which exit reaches them, so a separate group lets you pick a node for shopping alone;
- `💳 金融服务` defaults to `♻️ 手动切换` and covers payments and remittance, virtual cards, SMS receipt and virtual numbers, and overseas banks and brokers — a financial account is checked against where it is used, so it needs an exit it can keep; mainland banks stay on the default-direct `🌏 国内网站`;
- `🪪 身份与资格验证` defaults to `♻️ 手动切换` for verification traffic from SheerID, UNiDAYS, Student Beans, ID.me, Persona, Veriff, and Sumsub. Claude's own `portal.anthropic.com` follows the Claude policy. The lite build routes the third-party verification traffic through `🚀 国外服务`.
- music, cloud storage, Microsoft, Apple, Google, and mainland Chinese sites have dedicated groups; `🔞 NSFW` defaults to `REJECT` while remaining manually switchable to a node or `DIRECT`;
- unmatched traffic reaches `🐟 漏网之鱼`.

All {groups} policy groups remain manually switchable and automatic latency testing is disabled; `🛑 广告拦截` and `🔞 NSFW` default to `REJECT`. If blocking affects an app feature, temporarily switch the advertising group to `DIRECT` or another policy.

## Mainland domains, IPs, and DNS

The terminal routing order is fixed as:

```text
all concrete business rules
→ five non-Microsoft late-recovery rulesets
→ overseas cloud → domestic cloud
→ Microsoft and its late recovery → Google
→ overseas shopping
→ identity and eligibility verification
→ broad mainland roots
→ GEOIP,CN,DIRECT,no-resolve
→ MATCH,🐟 漏网之鱼
```

The mainland domain layer uses reviewed `DOMAIN` and `DOMAIN-SUFFIX` rules. The broad mainland roots segment ends with a `.cn` fallback after its nine existing roots, sending otherwise-unclassified `.cn` names, including `.com.cn`, to the default-DIRECT `🌏 国内网站` group. Explicit proxy, advertising and service policies match first. No other public suffix, `GEOSITE`, keyword or regular-expression rule is added. This is a routing default, not a claim that every `.cn` site is mainland-hosted.

The terminal GEOIP rule supplements this with mainland destination-IP classification. `no-resolve` prevents the matcher from initiating DNS resolution but still allows it to evaluate an already-known destination IP. Every destination-IP rule retains `no-resolve`; unmatched traffic reaches `🐟 漏网之鱼`.

Both builds share {rulesets} rulesets and {segments} segments and differ only in the number of proxy groups: {groups} in the full build, {lite_groups} in the lite one. The lite build removes no rules; it retargets segments onto the merged groups, so every segment ends in the same action as it does in the full build. What it costs is the ability to pick a node per service. No automatic-latency, Full, local, or Extended variant is published.
"""
    write_text(output / "README.md", chinese)
    write_text(output / "README_EN.md", english)


def expected_generated_files(sources: ProfileSources) -> set[str]:
    files = {
        *(f"config/{name}" for name in PRODUCT_CONFIG_NAMES.values()),
        *(f"Mihomo/{name}" for name in PRODUCT_TEMPLATE_NAMES.values()),
        "analysis.json",
        "README.md",
        "README_EN.md",
        "manifest.json",
    }
    for slug in [
        *(segment.slug for segment in sources.rule_segments),
        *(
            alias
            for alias, metadata in GENERATED_RULESET_ALIASES.items()
            if metadata.canonical in sources.rules
        ),
    ]:
        files.add(f"Ruleset/{slug}.list")
        files.add(f"Providers/Ruleset/{slug}.yaml")
    return files


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_generated_manifest(output: Path, sources: ProfileSources) -> None:
    expected = expected_generated_files(sources) - {"manifest.json"}
    actual = {
        path.relative_to(output).as_posix()
        for path in output.rglob("*")
        if path.is_file()
    }
    require(actual == expected, "Rendered files do not match the expected product set")
    expected_directories = {
        "Mihomo",
        "Providers",
        "Providers/Ruleset",
        "Ruleset",
        "config",
    }
    actual_directories = {
        path.relative_to(output).as_posix()
        for path in output.rglob("*")
        if path.is_dir()
    }
    require(
        actual_directories == expected_directories,
        "Rendered directories do not match the expected product set",
    )
    manifest = {
        "schema_version": 1,
        "profile": sources.manifest["profile"]["id"],
        "hash_algorithm": "sha256",
        "self": "manifest.json",
        "self_hash_included": False,
        "files": {
            relative: file_sha256(output / relative)
            for relative in sorted(expected)
        },
    }
    write_text(output / "manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))


def validate_generated_manifest(output: Path, sources: ProfileSources) -> None:
    require_no_symlinks(output, context="Generated products")
    path = output / "manifest.json"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ProfileError(f"Cannot read generated manifest: {exc}") from exc
    manifest = parse_json_document(text, context=str(path))
    require(
        manifest.get("schema_version") == 1
        and manifest.get("hash_algorithm") == "sha256"
        and manifest.get("self") == "manifest.json"
        and manifest.get("self_hash_included") is False,
        "Invalid generated manifest header",
    )
    expected_files = expected_generated_files(sources)
    actual_files = {
        path.relative_to(output).as_posix()
        for path in output.rglob("*")
        if path.is_file()
    }
    require(actual_files == expected_files, "Generated file set is not closed")
    require(
        directory_snapshot(output)
        == {"Mihomo", "Providers", "Providers/Ruleset", "Ruleset", "config"},
        "Generated directory set is not closed",
    )
    hashes = manifest.get("files")
    require(isinstance(hashes, dict), "Generated manifest files must be a mapping")
    require(set(hashes) == expected_files - {"manifest.json"}, "Generated hash set is not closed")
    for relative, expected_hash in hashes.items():
        require(
            isinstance(expected_hash, str)
            and file_sha256(output / relative) == expected_hash,
            f"Generated file hash mismatch: {relative}",
        )


def render_profile(sources: ProfileSources, output: Path) -> None:
    require(not output.exists(), f"Render destination already exists: {output}")
    output.mkdir(parents=True)
    _write_rulesets(output, sources)
    _write_subconverter(output, sources)
    _write_mihomo(output, sources)
    write_text(
        output / "analysis.json",
        json.dumps(build_analysis(sources), ensure_ascii=False, indent=2),
    )
    _write_readmes(output, sources)
    write_generated_manifest(output, sources)
    validate_generated_manifest(output, sources)


def tree_snapshot(root: Path) -> dict[str, bytes]:
    if not root.is_dir():
        return {}
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def directory_snapshot(root: Path) -> set[str]:
    if not root.is_dir():
        return set()
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_dir()
    }


def compare_trees(expected: Path, actual: Path) -> TreeDiff:
    expected_files = tree_snapshot(expected)
    actual_files = tree_snapshot(actual)
    expected_names = set(expected_files)
    actual_names = set(actual_files)
    expected_directories = directory_snapshot(expected)
    actual_directories = directory_snapshot(actual)
    return TreeDiff(
        missing=tuple(sorted(expected_names - actual_names)),
        extra=tuple(sorted(actual_names - expected_names)),
        changed=tuple(
            sorted(
                name
                for name in expected_names & actual_names
                if expected_files[name] != actual_files[name]
            )
        ),
        missing_directories=tuple(sorted(expected_directories - actual_directories)),
        extra_directories=tuple(sorted(actual_directories - expected_directories)),
    )


def destination_ip_rule_count(rules: Iterable[tuple[str, ...]]) -> int:
    return sum(
        1
        for entries in rules
        for entry in entries
        if entry.split(",", 1)[0] in DESTINATION_IP_RULE_TYPES
    )


def rule_covers(earlier: str, later: str) -> bool:
    earlier_type, earlier_value, _ = parse_rule(
        earlier, context="coverage analysis"
    )
    later_type, later_value, _ = parse_rule(later, context="coverage analysis")
    earlier_value_normalized = earlier_value.rstrip(".").lower()
    later_value_normalized = later_value.rstrip(".").lower()

    if earlier_type == "DOMAIN":
        return later_type == "DOMAIN" and earlier_value_normalized == later_value_normalized
    if earlier_type == "DOMAIN-SUFFIX":
        if later_type not in {"DOMAIN", "DOMAIN-SUFFIX"}:
            return False
        return later_value_normalized == earlier_value_normalized or later_value_normalized.endswith(
            f".{earlier_value_normalized}"
        )
    if earlier_type == "DOMAIN-KEYWORD":
        if later_type not in {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"}:
            return False
        return earlier_value_normalized in later_value_normalized
    if earlier_type in {"IP-CIDR", "IP-CIDR6"}:
        if later_type != earlier_type:
            return False
        try:
            earlier_network = ip_network(earlier_value, strict=False)
            later_network = ip_network(later_value, strict=False)
        except ValueError:
            return False
        return (
            isinstance(later_network, IPv4Network)
            and isinstance(earlier_network, IPv4Network)
            and later_network.subnet_of(earlier_network)
        ) or (
            isinstance(later_network, IPv6Network)
            and isinstance(earlier_network, IPv6Network)
            and later_network.subnet_of(earlier_network)
        )
    if earlier_type == "IP-SUFFIX":
        return later_type == "IP-SUFFIX" and later_value.endswith(earlier_value)
    return earlier_type == later_type and earlier_value.casefold() == later_value.casefold()


def _new_coverage_index() -> dict[str, Any]:
    return {
        "exact": set(),
        "domain_suffixes": set(),
        "domain_keywords": set(),
        "ipv4_networks": [],
        "ipv6_networks": [],
        "ip_suffixes": set(),
    }


def _is_broadly_covered(entry: str, index: dict[str, Any]) -> bool:
    rule_type, value, _ = parse_rule(entry, context="coverage analysis")
    normalized_value = value.rstrip(".").lower()
    if rule_type in {"DOMAIN", "DOMAIN-SUFFIX"}:
        labels = normalized_value.split(".")
        candidate_suffixes = {".".join(labels[offset:]) for offset in range(len(labels))}
        if rule_type == "DOMAIN-SUFFIX":
            candidate_suffixes.discard(normalized_value)
        if candidate_suffixes & index["domain_suffixes"]:
            return True
        return any(keyword in normalized_value for keyword in index["domain_keywords"])
    if rule_type == "DOMAIN-KEYWORD":
        return any(
            keyword != normalized_value and keyword in normalized_value
            for keyword in index["domain_keywords"]
        )
    if rule_type in {"IP-CIDR", "IP-CIDR6"}:
        try:
            network = ip_network(value, strict=False)
        except ValueError:
            return False
        networks = (
            index["ipv4_networks"]
            if isinstance(network, IPv4Network)
            else index["ipv6_networks"]
        )
        return any(
            network != earlier and network.subnet_of(earlier)
            for earlier in networks
        )
    if rule_type == "IP-SUFFIX":
        return any(
            suffix != value and value.endswith(suffix)
            for suffix in index["ip_suffixes"]
        )
    return False


def _add_to_coverage_index(entry: str, index: dict[str, Any]) -> None:
    rule_type, value, _ = parse_rule(entry, context="coverage analysis")
    index["exact"].add(entry)
    normalized_value = value.rstrip(".").lower()
    if rule_type == "DOMAIN-SUFFIX":
        index["domain_suffixes"].add(normalized_value)
    elif rule_type == "DOMAIN-KEYWORD":
        index["domain_keywords"].add(normalized_value)
    elif rule_type in {"IP-CIDR", "IP-CIDR6"}:
        try:
            network = ip_network(value, strict=False)
        except ValueError:
            return
        key = "ipv4_networks" if isinstance(network, IPv4Network) else "ipv6_networks"
        index[key].append(network)
    elif rule_type == "IP-SUFFIX":
        index["ip_suffixes"].add(value)


def _is_covered(entry: str, index: dict[str, Any]) -> bool:
    return entry in index["exact"] or _is_broadly_covered(entry, index)


def select_late_recovery(
    historical_rules: Iterable[HistoricalRule],
    *,
    direct_default_targets: AbstractSet[str],
    current_rules: Iterable[str],
) -> RecoverySelection:
    current_index = _new_coverage_index()
    for entry in current_rules:
        _add_to_coverage_index(entry, current_index)

    historical_index = _new_coverage_index()
    historical_direct_default: list[HistoricalRule] = []
    explicitly_covered: list[HistoricalRule] = []
    raw_residual: list[HistoricalRule] = []
    historical_shadowed: list[HistoricalRule] = []
    selected: list[HistoricalRule] = []
    proxy_residual: list[HistoricalRule] = []

    for item in historical_rules:
        current_covered = _is_covered(item.rule, current_index)
        historically_covered = _is_covered(item.rule, historical_index)
        if item.target in direct_default_targets:
            historical_direct_default.append(item)
            if current_covered:
                explicitly_covered.append(item)
            else:
                raw_residual.append(item)
                if historically_covered:
                    historical_shadowed.append(item)
                else:
                    selected.append(item)
        elif not current_covered and not historically_covered:
            proxy_residual.append(item)
        _add_to_coverage_index(item.rule, historical_index)

    security_excluded = [
        item
        for item in selected
        if parse_rule(item.rule, context="recovery security filter")[0]
        == "DOMAIN-KEYWORD"
    ]
    emitted = [item for item in selected if item not in security_excluded]
    security_replacements: list[HistoricalRule] = []
    if any(item.rule == "DOMAIN-KEYWORD,roblox" for item in security_excluded):
        roblox_owner = next(
            item for item in security_excluded if item.rule == "DOMAIN-KEYWORD,roblox"
        )
        security_replacements.extend(
            HistoricalRule(roblox_owner.slug, roblox_owner.target, rule)
            for rule in (
                "DOMAIN-SUFFIX,roblox.com",
                "DOMAIN-SUFFIX,rbxcdn.com",
            )
        )
    emitted.extend(security_replacements)

    recovery_index = _new_coverage_index()
    for item in emitted:
        _add_to_coverage_index(item.rule, recovery_index)
    proxy_capture_violations = [
        item for item in proxy_residual if _is_covered(item.rule, recovery_index)
    ]

    return RecoverySelection(
        historical_direct_default=tuple(historical_direct_default),
        explicitly_covered=tuple(explicitly_covered),
        raw_residual=tuple(raw_residual),
        historical_shadowed=tuple(historical_shadowed),
        selected=tuple(selected),
        security_excluded=tuple(security_excluded),
        security_replacements=tuple(security_replacements),
        emitted=tuple(emitted),
        proxy_residual=tuple(proxy_residual),
        proxy_capture_violations=tuple(proxy_capture_violations),
    )


def coverage_metrics(
    sources: ProfileSources, *, product: str = CORE_PRODUCT
) -> dict[str, Any]:
    totals = {
        "global_exact": 0,
        "global_broad": 0,
        "global_overlap": 0,
        "global_union": 0,
        "same_exact": 0,
        "same_broad": 0,
        "same_overlap": 0,
        "same_union": 0,
        "cross_only": 0,
    }
    global_index = _new_coverage_index()
    for segment in sources.rule_segments_for(product):
        same_index = _new_coverage_index()
        for entry in sources.rules[segment.slug]:
            exact_any = entry in global_index["exact"]
            broad_any = _is_broadly_covered(entry, global_index)
            same_exact_any = entry in same_index["exact"]
            same_broad_any = _is_broadly_covered(entry, same_index)
            globally_unreachable = exact_any or broad_any
            same_unreachable = same_exact_any or same_broad_any

            totals["global_exact"] += int(exact_any)
            totals["global_broad"] += int(broad_any)
            totals["global_overlap"] += int(exact_any and broad_any)
            totals["global_union"] += int(globally_unreachable)
            totals["same_exact"] += int(same_exact_any)
            totals["same_broad"] += int(same_broad_any)
            totals["same_overlap"] += int(same_exact_any and same_broad_any)
            totals["same_union"] += int(same_unreachable)
            totals["cross_only"] += int(globally_unreachable and not same_unreachable)

            _add_to_coverage_index(entry, global_index)
            _add_to_coverage_index(entry, same_index)

    return {
        "global": {
            "exact_occurrences": totals["global_exact"],
            "broad_coverage_occurrences": totals["global_broad"],
            "overlap_between_categories": totals["global_overlap"],
            "union": totals["global_union"],
        },
        "within_same_segment": {
            "exact_occurrences": totals["same_exact"],
            "broad_coverage_occurrences": totals["same_broad"],
            "overlap_between_categories": totals["same_overlap"],
            "union": totals["same_union"],
        },
        "cross_segment_only": {"union": totals["cross_only"]},
    }


def rule_matches(
    entry: str,
    *,
    domain: str | None = None,
    ip: str | None = None,
    process_name: str | None = None,
) -> bool:
    rule_type, value, _ = parse_rule(entry, context="first-match evaluation")
    normalized_domain = domain.rstrip(".").lower() if domain else None
    normalized_value = value.rstrip(".").lower()
    if rule_type == "DOMAIN":
        return normalized_domain == normalized_value
    if rule_type == "DOMAIN-SUFFIX":
        return normalized_domain is not None and (
            normalized_domain == normalized_value
            or normalized_domain.endswith(f".{normalized_value}")
        )
    if rule_type == "DOMAIN-KEYWORD":
        return normalized_domain is not None and normalized_value in normalized_domain
    if rule_type in {"IP-CIDR", "IP-CIDR6"}:
        if ip is None:
            return False
        try:
            return ip_network(f"{ip}/32" if ":" not in ip else f"{ip}/128").network_address in ip_network(
                value, strict=False
            )
        except ValueError:
            return False
    if rule_type == "IP-SUFFIX":
        return ip is not None and ip.endswith(value)
    if rule_type == "PROCESS-NAME":
        return process_name is not None and process_name.casefold() == value.casefold()
    if rule_type in {"IP-ASN", "GEOIP"}:
        return False
    raise ProfileError(f"First-match evaluation does not support {rule_type}")


def first_match(
    sources: ProfileSources,
    *,
    product: str = CORE_PRODUCT,
    domain: str | None = None,
    ip: str | None = None,
    process_name: str | None = None,
) -> dict[str, str]:
    # Same rule as the analysis: an answer about a product names that
    # product's policy, not the full build's.
    for segment in sources.segments_for(product):
        if segment.kind == "terminal":
            return {
                "slug": segment.slug,
                "target": segment.target_for(product),
                "rule": "MATCH",
            }
        for entry in sources.rules[segment.slug]:
            if rule_matches(
                entry,
                domain=domain,
                ip=ip,
                process_name=process_name,
            ):
                return {
                    "slug": segment.slug,
                    "target": segment.target_for(product),
                    "rule": entry,
                }
    raise ProfileError("Canonical profile has no terminal match")
