# Provenance

## Current canonical product

The sanitized `sources/` tree is the sole normal-generation input. Generation is offline and does not fetch upstream projects, Git history, DNS, or an MMDB. The current manifest defines two builds of one product over the same corpus: 58 rule files, 59 ordered segments including FINAL, and 10,311 rules including FINAL, with 46 proxy groups in the full build and 11 in the lite build. The lite build changes only the policy a segment targets, never the rules or their order, and `LiteProductTests` holds the two to the same effective action on every segment. Subconverter and Mihomo consume the same ordered corpus through one entry point per build.

The product contains 207 destination-IP matchers, all with `no-resolve`. It publishes no automatic-latency group, proxy-provider health probe, Full/local preset, Extended variant, or repository-owned Clash base configuration.

## How the current product differs from reconstruction history

The expanded source profile used for initial reconstruction was evidence for recovering order and broad behavior, not a permanent product specification. Current Ekko Rules has since been materially changed through:

- removal of `global-web`, `academic`, `yahoo`, community overrides, streaming legacy, optional products, broad shared-cloud ranges, unsafe keywords, stale domains, and invalid CIDRs;
- independent AI, development, entertainment, gaming, domestic/overseas cloud, NSFW, advertising, mainland-domain, and fallback group design;
- rebuilt Apple, Google, Microsoft, Netflix, media, gaming, China, and other service corpora;
- merged, renamed, reordered, and default-adjusted policy groups;
- new anchored rules for current services such as overseas AI, Node.js/npm, US media, and user-confirmed NSFW services;
- removal of the private `huaikhwang.central-world.org` provider override and 11 high-confidence local, personal, scripting, mirror, or unofficial-content recovery entries.

Accordingly, the historical expanded profile should not be described as the current product's complete rule source. Current publication is the committed and reviewed canonical tree, constrained by tests, ledgers, and generation gates.

## Current rule accounting

The 10,310 file rules are partitioned by evidence boundary. Each figure is the
sum of the segments in that boundary, taken from the canonical tree rather than
carried forward, because the previous revision of this table had drifted: it
partitioned 10,027 rules and split the mainland and remainder categories 369
rules apart from what the sources actually held.

| Component | Rules | Provenance treatment |
|---|---:|---|
| Current late recovery | 2,683 | Frozen historical recovery emission minus 11 explicit public-product exclusions and the reassignments recorded in the exclusion ledger |
| Mainland direct curation and fallback policy | 4,349 | 4,283 observation-derived rules, 26 reviewed service suffixes, 39 exact hosts and one owner-approved .cn routing fallback |
| Observation-derived advertising curation | 590 | Derived from this repository's own traffic observation and publisher ads.txt declarations, each entry reviewed per host and verified to run live delivery infrastructure |
| Overseas shopping curation | 76 | Reviewed per host: overseas retail and cross-border forwarding roots whose storefront, availability or bot challenge depends on which exit reaches them |
| Finance and account registration curation | 44 | Reviewed per host: payments, virtual cards, SMS receipt and overseas banks and brokers, each resolved before admission and each geo-sensitive enough that the exit is part of the account |
| Identity and eligibility verification curation | 19 | Provider documentation and public verification flows identify the dedicated endpoints. [Service review](CHANGES.md#er-093--add-an-identity-and-eligibility-verification-policy) |
| Specialized, private/local, and service corpus | 2,549 | Current canonical curation; combines reconstructed factual indicators with subsequent independent rebuilding and additions |

No component of the current product derives from a third-party rule list. ER-047 retired the two pinned `v2fly/domain-list-community` imports that once carried 2,331 rules, and with them the `Copyright (c) 2018-2019 V2Ray` attribution they required.

The final 2,549-rule category is not a claim of wholly original authorship or a single upstream. Original per-rule source boundaries were not recoverable. It identifies rules whose current inclusion, order, target, and maintenance are governed directly by this repository rather than the frozen recovery selection or one of the observation-derived pipelines.

## Direct canonical inputs

### Repository-maintained rules and policy

ER-098 places 12 dedicated file delivery rules in `ai-download` before the AI and cloud suffixes. The two additional platform suffixes in `google-ai` cover Comfy and Civitai. The [source review and redirect observations](CHANGES.md#er-098--separate-ai-downloads) identify the official download metadata, PyTorch index and Civitai bucket used to select these hosts. All 14 rules count toward the specialized service corpus.

ER-095 adds the exact mainland Petit Planet download host to `game-download` based on the owner's connection trace and a public DNS lookup. [Observation and routing decision](CHANGES.md#er-095--route-petit-planet-downloads)

ER-091 adds seven Claude service suffixes to the existing `claude` segment. The review used public DNS, HTTPS responses, and evidence of the MCP Apps sandbox origin in Claude clients. [Issue #166](https://github.com/ZaunEkko/ekko-rules/issues/166) · [Observations and routing decision](CHANGES.md#er-091--route-claude-service-domains-with-the-main-site)

ER-086 replaces the ER-085 `bytes.tcdnos.com` download suffix with the owner-approved `DOMAIN-SUFFIX,tcdnos.com` policy. The user reported a second Delta Force host, `df-repo.yz.tcdnos.com`, and accepted that the whole suffix, including any non-game software downloads, follows the existing DIRECT-first download selector in both products. Live AliDNS DoH resolves the `yz` host through Unicom CDN; the earlier `bytes` hosts use Volcengine. The broader policy is an explicit routing choice rather than a claim of exclusive gaming use. Its approval, DNS snapshot and first-match audit are recorded in `docs/evidence/tcdnos-root-download-policy-2026-10-17.json`; the earlier bytes-only evidence remains historical. No third-party rule list is imported, and the one-for-one replacement preserves all rule counts and overlap metrics.

ER-084 adds five individually reviewed exact PlayStation download and title-update hosts for PS3, PS4 and PS5. The user's gateway screenshot establishes the PS5 `gst.prod` misclassification; public download-tool documentation and source code establish the reviewed hosts' roles. Pinned tool references and the preserved web-resource boundary are recorded in `docs/evidence/playstation-download-hosts-2026-10-17.json`. Public lists are corroborating evidence only, not mechanically imported rulesets. Direct download reachability and performance remain subject to client validation.

Most current rules, targets, group structure, ordering, and filters are maintained directly by Ekko Rules. Factual indicators may overlap other public corpora without proving direct copying. Product decisions—including group boundaries, rule placement, first-match priority, default `REJECT` behavior, and removals—are local work. The one-rule `author-domain` segment is an explicit user-requested authorship-display exception: `zaunekko.com` is the first rule globally and maps to the default-direct mainland group; they are not presented as an upstream import or general service corpus. ER-021's two exact Steam mainland download hosts and five anchored Ele.me/Alibaba mainland service roots, ER-022's reviewed mainland app, game-platform, and game-voice expansion, and ER-023's region-aware cloud corpus are repository-maintained curation rather than additional mechanical upstream imports. ER-023 uses current official endpoint documentation and community categorization as review evidence, but normal generation consumes only committed canonical rules and performs no upstream fetch.

Six late-recovery rulesets derive from frozen Phase 2 repository evidence. They restore historical DIRECT-default behavior after the Phase 3 reduction, but do not reassert current vendor ownership. `tests/fixtures/public-rule-exclusions.json` further removes non-general entries from the public product while immutable Phase 2/3 fixtures and `phase-3-recovery-ledger.json` remain unchanged as historical evidence.

The repository-maintained `adobe` segment contains 35 anchored Adobe product, identity, asset, font, and creative-community roots. The full build gives them an independent `🎨 Adobe` selector that defaults to `♻️ 手动切换`, also offers `DIRECT`, and exposes all subscription nodes so an exit known to work with Adobe can be pinned without changing unrelated traffic. The lite build folds the same rules into `🚀 国外服务`. The mixed-use `adobedtm.com` root remains owned by the earlier Disney+ segment, so the new Adobe boundary does not steal that established route.

ER-073 adds 19 reviewed product roots for overseas AI generation to the existing `google-ai` segment, which already targets `🧲 海外 AI` in both products. Official sites establish the music/voice, video/avatar, image/design, and 3D categories; the source ledger records the product URLs. This is classification of those first-party roots and their subdomains, not a claim that shared cloud/CDN domains are dedicated to those products. Mainland generation platforms stay under their earlier domestic policy, and no broad `.ai` or generic media suffix is added.

### Mainland direct curation and fallback policy

ER-100 adds two mainland service suffixes and one exact image host to `china-web`. [Pizza Hut China app routing and DNS observations](evidence/pizzahut-mainland-2026-12-30.json) document the ordering requests and existing location coverage.

ER-099 adds 18 service suffixes and 34 exact hosts to `china-web`. The [paired HTTPS observations](evidence/mainland-proxy-failures-2026-12-28.json) record which mainland sites failed through the tested proxy and responded at a mainland address. The sample IPs are evidence only. The rules match hostnames.

ER-097 adds three service suffixes and four exact hosts to `china-web`. The Zhihu video suffix and the Kuro download host count toward the specialized corpus. [Issue #181 evidence and routing decisions](CHANGES.md#er-097--route-mainland-service-and-download-hosts)

ER-092 adds Manjuu's `manjuu.com` suffix to the mainland website policy. The official Azur Promilia mainland site and platform CDN are under this suffix. [Service review](evidence/manjuu-mainland-game-service-2026-11-26.json)

ER-090 adds the dedicated `fybgame.top` suffix for OnlineER under the existing default-DIRECT mainland website policy after the owner accepted Issue #163. The apex and `www` serve the same ER-diagram platform. `docs/evidence/onlineer-mainland-service-2026-11-04.json` records the official-site observations, DNS delivery chain and first-match audit. Shared `dnsv1.com` and `tdnsv8.com` infrastructure is excluded. This is a reviewed service-routing choice, not a claim of mainland-only hosting or measured client performance.

`sources/rules/china-web.list` and `sources/rules/china-direct-curated.list` carry 4,349 rules. These include 4,283 observation-derived entries, 26 reviewed service suffixes, 39 exact hosts and the separately approved `.cn` fallback policy. `scripts/page_host_scan.py` reads the hostnames a mainland origin's markup and scripts reference, which supplies candidates but cannot decide them — a mainland page also references foreign fonts, libraries and advertising. `scripts/vendor_domain_discovery.py` reaches the backend and sub-brand domains no homepage links to, by querying Certificate Transparency for the names a vendor proved control of to a certificate authority.

ER-074 moves `DOMAIN-SUFFIX,steamserver.net` out of `game-platform-late-recovery` into `game-download`. Steam picks content servers from the public address it sees on the connection-manager (CM) link. The user's own Steam client logs show the proxied CM made Steam hand out Tokyo caches that the DIRECT download policy could not reach quickly; with the CM direct, Steam handed out mainland CDNs at full speed. The committed record is `docs/evidence/steam-cm-runtime-observation-2026-09-25.json`, and the move is recorded as a reassignment in the public-rule exclusion ledger, so the frozen recovery set shrinks rather than grows.

The 32 LanZou/Woozooo download roots added in ER-067 came from a user-observed fallback during an actual download and were admitted as anchored suffixes under the existing mainland-direct policy. The committed runtime-family record is `docs/evidence/lanzou-runtime-observation-2026-09-23.json`. Public lists were used only as review leads: unclear or unrelated candidate roots such as `baidupan.com`, `bakstotre.com`, `webgetstore.com`, and `wwentua.com` were not imported. Normal generation still consumes only the reviewed canonical files committed here.

The decision comes from a primary source wherever it can: APNIC publishes the registry's own delegation records, so the address ranges allocated to CN are authoritative rather than inferred, and `scripts/mainland_hosting_probe.py` admits a root when its A records fall inside them. The delegation file lists each allocation under its holder's economy, so an address outside it is looked up once more in APNIC's own registration data (RDAP) and counts when its most specific registered network is in CN. That is how Alibaba Cloud's mainland regions in `8.128.0.0/10` are recognised, while the GB and SG parts of the same block are not; each such address is named with its network under `rdap_cn` in the verdict file. Where that test cannot answer — a mainland service on a global CDN, or a root whose apex carries no address — admission falls back to per-host review recorded against the observation that found it.

`china-direct-curated` exists because ordering is semantics. Seven broad vendor roots plus two CDN roots must not run ahead of the cloud, media and AI segments that name specific hosts beneath them, so they sit in their own segment immediately before the GEOIP fallback, where the retired mainland import used to sit. ER-083 appends `DOMAIN-SUFFIX,cn` after those nine roots. The decision and the 49 proxy-selector / 23 advertising rules whose first matches must remain unchanged are frozen in `docs/evidence/cn-suffix-fallback-2026-10-16.json`. That record separately reviews SteamPY from its official homepage; neither addition is represented as an APNIC measurement. The `.cn` fallback is a routing-policy exception to the historical public-suffix exclusion, with all explicit service policies remaining earlier.

### Observation-derived advertising curation

`sources/rules/advertising-curated.list` is the first segment of the corpus this repository derived entirely from its own measurement. It consumes no upstream rule list. Candidates come from two first-party evidence sources committed under `docs/evidence/`: traffic captures of what observed pages actually requested, and IAB ads.txt files in which publishers themselves declare the advertising systems they authorise. Neither admits a rule alone. Traffic-observed hosts passed the per-host review recorded in `docs/evidence/admission-review-2026-09-19.json`: the host was observed third-party to a capture origin, review established it serves advertising, attribution or behavioural tracking, and review recorded why a `REJECT` cannot break first-party behaviour.

An ads.txt declaration names the company selling inventory, which is often not the domain that delivers advertising at runtime, so a declared root enters only after `scripts/ad_serving_probe.py` resolves conventional delivery hostnames beneath it and finds live infrastructure. Roots answering only on their apex are corporate websites and are excluded, as are publishers declaring themselves, mixed-business roots whose non-advertising functions a `REJECT` would break, and video and audio player platforms where blocking would remove content rather than advertising.

The segment is the whole advertising policy since ER-047 retired the pinned import; nothing sits between `private`, `remote-streaming` and it. It introduces no new first-match coverage: a curated suffix that would shadow an existing rule is narrowed to the observed hosts instead. Every published rule maps to a committed verdict — a per-host review, a root review, a publisher declaration made by two or more publishers, or a delivery-probe confirmation — and `AdvertisingAdmissionContractTests` asserts that mapping in both directions. Method, admission criteria, and the measured reasons this curation exists are in `docs/SELF-OWNED-REBUILD.md`.

Advertising precedes specialized service segments, so a small number of later telemetry and advertising matchers intentionally become unreachable; they are counted in the frozen first-match coverage figures in `sources/quality-baseline.yaml` rather than in a separate ledger, which ER-047 deleted along with the import it described. The independent `🛑 广告拦截` group defaults to `REJECT` but remains manually switchable.

### Domestic and overseas cloud routing

ER-023 adds repository-maintained `china-cloud` and `overseas-cloud` rulesets. Advertising, AI, development, gaming, media, cloud-storage, Apple, and concrete late-recovery service endpoints remain earlier. International Alibaba OSS, Tencent COS, Huawei Cloud, UCloud US3, Kingsoft KS3, and China Telecom OOS regional endpoints are listed before broad mainland vendor roots; AWS China, Azure China, and Cloudflare China use the default-DIRECT domestic cloud group. Global AWS, Azure, Google Cloud, Cloudflare, DigitalOcean, Vultr, Linode/Akamai, and Oracle Cloud infrastructure uses the manually selected overseas cloud group; the exact unified OCI Console host `cloud.oracle.com` is included without adding the broad `oracle.com` root. AWS's website and documentation under `aws.amazon.com`, canonical and regional `*.console.aws.amazon.com` hosts, sign-in flow, `api.aws` service endpoints, and Lambda Function URLs under `on.aws` use overseas cloud. BytePlus's exact console and API root represent Volcengine's international cloud without broadening to the whole consumer brand domain. Azure's current public cloud service-domain inventory—including API Management, Container Registry, IoT, containers, data and analytics, Kubernetes, machine learning, Storage, SQL, Service Bus, Redis, Search, SignalR, and Static Web Apps—uses documented infrastructure suffixes before the Microsoft aggregate; retired Azure services and Microsoft business-product roots remain excluded. Vultr Object Storage uses `vultrobjects.com`. Shared `googleapis.com` remains under the Google policy, while the official Google Cloud global API endpoint inventory plus Firebase Storage and Realtime Database management APIs are represented by exact `DOMAIN` rules; Firebase's documented `firebaseio.com` and regional `firebasedatabase.app` data endpoints, virtual-hosted Cloud Storage, and `rep.googleapis.com` regional endpoints stay in overseas cloud. The duplicate mainland `recaptcha.net` entry is removed so reCAPTCHA retains its Google policy. Huawei's international console is separated from its domestic root, and Baidu AI Cloud's primary portal and console use domestic cloud. Reviewed non-mainland Alibaba region suffixes cover both `SERVICE.REGION.aliyuncs.com` and `SERVICE-vpc.REGION.aliyuncs.com` APIs before the domestic `aliyuncs.com` catch-all; the explicit Alibaba OSS overseas acceleration suffix remains ahead as well. JD Cloud DNS, edge, load-balancing, and WAF roots, Qiniu's assigned test-delivery root, and the reviewed Cloudflare China network, insights, and storage-gateway roots use domestic cloud. Qiniu Kodo's documented Southeast Asia and North America S3 endpoint forms precede the domestic `qiniucs.com` fallback. Ordinary overseas infrastructure endpoints that would use the same default proxy selector through FINAL are not added only to improve classification completeness; region-sensitive AI, streaming, and similar services remain explicitly classified because their selected proxy geography affects behavior.

Generated-only `microsoft-ai`, `ai-developer`, `ai-platforms`, `xai`, `telegram`, `kktv`, `bahamut`, `onedrive`, `icloud`, `kakao-talk`, `hbo-max`, `spotify-2`, `qobuz`, and `apple-music` compatibility copies keep previously published Raw ruleset/provider URLs available with their original pre-merge matcher subsets and frozen list/provider hashes. They are derived deterministically from their consolidated canonical source, included in the generated SHA-256 manifest, and are not canonical segments, rule-count inputs, or active Subconverter/Mihomo references.

No cloud CIDR, ASN, `GEOSITE`, regular expression, or broad consumer-company root is added. The 19 intentional later-rule captures created by the cloud ownership layer are frozen in `tests/fixtures/cloud-routing-ledger.json`; concrete business rules such as Tencent GME, Epic downloads, GitHub S3, Google AI, YouTube, OpenAI Azure, and Bilibili's Kingsoft hosts remain ahead of the cloud layer.

## Immutable reconstruction and compatibility evidence

The one-time reconstruction was cross-checked against original Subconverter presets, Mihomo providers, rule order, and `.list` files before `sources/` became canonical. The Phase 2 before/after fixtures and migration ledger preserve that state without treating current generated products as source evidence.

Phase 3 evidence remains layered and immutable:

- `phase-3-after.json` preserves the 1,615-rule historical Extended reduction before compatibility recovery;
- `phase-3-migration-ledger.json` proves that reduction against frozen Phase 2 state;
- `phase-3-recovery-ledger.json` derives 2,737 first-effective DIRECT-default candidates from frozen Phase 2 history at `8dbf3e6f7c2aedfa0fd9c485f63d76c1ace31faf`;
- its security filter excludes seven historical `DOMAIN-KEYWORD` candidates and adds anchored `roblox.com` and `rbxcdn.com`, yielding 2,732 historical recovery emissions;
- `public-rule-exclusions.json` then removes 11 high-confidence non-general recovery entries from current publication without rewriting the historical ledger.

Recovery is compatibility evidence, not renewed evidence that each recovered domain or IP remains current, official, or exclusively owned by its mapped vendor.

## Limits of historical evidence

The original expanded profile did not preserve:

- one original repository and revision for every matcher;
- upstream file boundaries inside contiguous target segments;
- the converter's exact node-filter expressions;
- proxy node names, addresses, ports, passwords, keys, or subscription URL;
- provider-specific DNS, TUN, Hosts, or other client settings;
- proof that one aggregate upstream, rather than a common ancestor or independently compiled factual list, supplied every overlapping indicator.

For this reason, the reconstruction record does not claim one complete external source for the current corpus. Current direct imports are identified explicitly with pinned revisions, licenses, selection policies, and output hashes.

## License and attribution boundary

The repository as a whole is released under the [MIT License](../LICENSE). [`NOTICE.md`](../NOTICE.md) records current direct inputs, trademarks, and disclaimers. Company and product names remain trademarks or identifiers of their respective owners.
