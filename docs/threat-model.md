# Threat model

This document has two parts:

- **Part A** covers threats **to the user** that Aegis defends against, and
  how far each defense reaches.
- **Part B** covers threats **to Aegis itself**: attackers trying to
  bypass, disable, or abuse the security app.

This model is a draft. Review it at every milestone and whenever a
permission or data flow changes ("B4. Review triggers").

Coverage levels:

- **Strong:** reliable within platform limits.
- **Partial:** helps, but has known bypasses.
- **Advisory:** informs the user without enforcing anything.
- **None:** out of scope, stated so the UI doesn't imply otherwise.

## Part A: Threats to the user

### A1. Adversaries

| Adversary | Capability | Typical goal |
| :- | :- | :- |
| Commodity malware operator | Distributes trojanized APKs through sideloading, third-party stores, and occasionally Play | Banking fraud, SMS fraud, ad fraud, credential theft |
| Stalkerware operator (often an intimate partner) | **Physical access** to the device, knows the PIN, installs a monitoring app | Location, messages, call logs, covert surveillance |
| Scammer using generative AI | LLM-written personalized messages, cloned voices, deepfake media, fake AI apps | Payment fraud, account takeover |
| Prompt-injection attacker | Plants instructions in web pages, messages, notifications, or QR codes that AI agents will read | Hijack an assistant into leaking data or taking actions |
| Data-harvesting app or SDK | Holds granted permissions and sends data to AI or analytics services | Profiling, training data, resale |
| AI crawler or agent operator | Automated fetching from published network ranges | Content collection for training or answers |
| Network attacker | Rogue or open Wi-Fi, malicious captive portal, user-installed CA certificate | Interception, phishing |

### A2. Classic threats

| Threat | Aegis controls | Coverage | Residual gaps |
| :- | :- | :- | :- |
| Malicious app installed (trojan, spyware, dropper) | Install and update scan, IOC, heuristics, DEX features, ML (`docs/features/malware-detection.md`) | Strong for known families; Partial for novel ones | Detection happens **after** install, because third-party apps cannot intercept an install. Droppers fetching payloads at runtime are caught only when the payload becomes an installed APK or a scannable file. |
| Stalkerware | IOC set, privileged-component audit, safety flow | Strong for indexed apps; Partial otherwise | A determined abuser with physical access can uninstall Aegis. Removing stalkerware may alert the abuser, so the safety flow warns first. |
| PUA, adware, fleeceware | PUA rules, permission audit | Partial | Subscription fraud happens inside Play billing, which Aegis cannot see. |
| Malicious APK file in Downloads | File scan (All files access) or a single-file scan | Strong when the permission is granted; Advisory without it | On Android 11+, the Download folder cannot be granted through a SAF tree, so automatic scanning needs All files access. |
| Phishing or malware domains | Shield DNS filter (`docs/features/network-protection.md`) | Partial | Bypassed by apps that use DoH or DoT directly, hardcoded IPs, or Private DNS in strict mode (detected and explained). It cannot see URL paths on HTTPS. |
| Malicious link in a message or QR code | Link checker, QR checker, scam detector | Partial | Only covers links that pass through Aegis (shared, scanned, or seen in a notification). |
| Unsafe network | Wi-Fi security type, captive portal, user-CA detection | Advisory | No ARP or DNS spoofing detection without root. |
| Device misconfiguration | Posture audit (`docs/features/device-security-audit.md`) | Advisory | Aegis can only recommend changes; it cannot change settings. |

### A3. AI-specific threats

| Threat | Aegis controls | Coverage | Residual gaps |
| :- | :- | :- | :- |
| **Fake or trojanized AI-assistant apps** | Official-app registry (package and certificate), lookalike label and icon detection | Strong for registered brands | New brands need a registry update. |
| **AI-written phishing and smishing** | Scam detector on notifications and shared text, with URL reputation. It detects *scam intent*, not AI authorship (rationale: `docs/features/ai-threat-defense.md`, "AI-4. Scam and smishing detection"). | Partial | Requires notification access (opt-in). Android 15+ hides OTP-bearing notification content from untrusted listeners, which is acceptable because Aegis does not need OTPs. End-to-end-encrypted apps that hide notification previews cannot be analyzed. |
| **Prompt injection against on-device assistants and agents** | Hidden-text and injection scanner for shared content, notifications, and QR payloads | Partial | Aegis cannot inspect what another app's agent reads in real time without an AccessibilityService, which it deliberately avoids (ADR-0004). |
| **Over-privileged AI agents** (screen readers, notification readers) | Agent guard alerts and the AI access audit | Strong for detecting the grant; Advisory for the decision | Aegis can't stop a granted capability. The user revokes it. |
| **AI data egress from apps** | AI egress monitor and per-app egress control (DNS) | Partial | Bypassed when apps proxy AI calls through their own backend, use DoH, or hardcode IPs. |
| **Deepfake images and video** | C2PA and IPTC provenance check on shared media | Advisory | Missing credentials prove nothing, and metadata is easily stripped. The UI never claims "real" or "fake". |
| **Voice-clone scam calls** | Safe-word helper and verification checklist | Advisory | Third-party apps cannot access call audio, so real-time detection is impossible. |
| **AI crawlers and agents** | AI Crawler Shield (`docs/features/ai-crawler-shield.md`) | Strong for outbound traffic to listed ranges; inbound gated on spike S3 | Unlisted operators, crawlers that use residential proxies, and user-agent-only identification are not covered. |
| **LLM-mutated or obfuscated malware** | Layered detection with features that are costly to remove, and adversarial evaluation | Partial | This is an arms race. Signature updates and model retraining are ongoing work. |

## Part B: Threats to Aegis (STRIDE)

### B1. Assets

- Integrity of the intel bundle
- Correctness of verdicts
- The Shield's availability (users' connectivity)
- The local data: installed-app inventory, findings, aggregated DNS
  counters, safe word
- User trust

### B2. Trust boundaries

```mermaid
flowchart LR
  subgraph untrusted["Untrusted"]
    apk["APKs / files / media"]
    net["Network peers & DNS answers"]
    msgs["Notification & shared text"]
    other["Other apps (intents, accessibility)"]
  end
  subgraph semi["Integrity-verified"]
    bundle["Intel bundle (signed)"]
  end
  subgraph trusted["Aegis trusted core"]
    core["Verdict logic · settings · keys"]
  end
  apk -->|isolatedProcess parse| core
  net -->|DNS parser, limits| core
  msgs -->|in-memory analysis only| core
  other -->|validated intents only| core
  bundle -->|Ed25519 verify first| core
```

- **The `:parser` boundary runs both ways.** `:parser` parses hostile
  input, so what it returns is untrusted too: an exploited parser controls
  its own output. Under ADR-0008 (*Proposed*; no Rust code exists yet),
  Aegis's own Rust code may parse in `:parser` (`libaegis_parser.so`). Its
  memory-safety surface, the `unsafe` code in the JNI bridge crate and the
  crates it depends on, stays on the untrusted side, where isolation
  contains it. The bridge returns one versioned byte encoding to the
  Kotlin JNI adapter inside `:parser`, which decodes it with its own
  limits into the plain feature structs and returns `ParseResult.Rejected`
  on a bad encoding. Only those structs cross AIDL. A compromised
  `:parser` controls everything it returns either way, so the main process
  validates every AIDL result from `:parser` with limits (counts, lengths,
  enum ranges, evidence of at most 256 Unicode scalar values, which is at
  most 1,024 UTF-8 bytes) before using it. That validation is the parser
  on the trusted side (B3).
- **Build time is a boundary too.** The diagram shows runtime boundaries
  only. Dependencies cross into Aegis at build time, and the planned Rust
  crates' `build.rs` scripts and proc-macros run code on the build machine
  (B3, the supply-chain rows).

### B3. Threats and mitigations

Rows that mention Rust describe planned controls: no Rust code exists yet,
and ADR-0008 is *Proposed* (`docs/06-native-code.md`, "Status").

| STRIDE | Threat | Mitigation | Verified by |
| :- | :- | :- | :- |
| **S**poofing | A forged intel bundle disables detection or blocks legitimate sites | Ed25519 signature with pinned keys, verified before parsing. Key IDs allow rotation. | Unit tests with tampered bundles, plus a CI test that uses an unsigned bundle |
| Spoofing | A repackaged Aegis APK is distributed with malware | Play App Signing, and a runtime self-check of the signing certificate with a warning screen | Instrumented test with a re-signed build |
| **T**ampering | A rollback to an old bundle that does not detect a new family | Monotonic version check. The previous bundle is kept only for local rollback. | Unit tests |
| Tampering | A malicious app sends crafted intents to Aegis's exported share activity | MIME and size limits, copy into the sandbox, parse in `:parser`, no implicit actions | Fuzzed intents, plus a MASTG platform test |
| Tampering | A malicious app starts the exported launcher activity, or broadcasts to the library-merged `ProfileInstallReceiver` | The launcher activity reads no intent data or extras. `ProfileInstallReceiver` requires `android.permission.DUMP`, which ordinary apps can't hold. Only the system, privileged system apps, and the adb shell have it. Debug builds also export Compose's `PreviewActivity` and the `ComponentActivity` test host, with no protection, so debug builds stay inside the team (`docs/permissions-and-policy.md`, "Exported components and merged manifest entries"). | Merged-manifest review on every dependency change |
| **R**epudiation | A user disputes that Aegis took an action | A local, append-only action log (alerts shown, user decisions). It is never uploaded. | Review |
| **I**nformation disclosure | The app inventory or DNS counters leak through backup, logs, or a world-readable file | `allowBackup=false`, exclusion rules, SQLCipher with a Keystore-wrapped key kept in no-backup storage, a PII-free logging facade, no external-storage writes | MASTG storage tests; `core:data` instrumented tests that the database file has no plaintext SQLite header and holds no row text in plaintext; and the `checkSourceRules` CI gate, which bans `Log.*`, `println`, and `System.out`/`err` outside the logging facade |
| Information disclosure | A screen-reading app captures Aegis screens, such as the safe word | `FLAG_SECURE` and `setAccessibilityDataSensitive` on sensitive screens | Instrumented test |
| Information disclosure | Aegis's planned Rust code leaks input data (package names, domains, file names, text) through logs, or through panic text, which on Android can reach the abort message and the tombstone | Aegis's Rust code in the app never prints or logs, and nothing installs a logger, so a dependency's `log` calls go nowhere. It returns event codes and counts, which Kotlin logs through the `core:common` facade. Panic, `assert!`, `expect` and `unwrap` messages carry no input data (`docs/privacy.md`, "Logging") | Planned: clippy denies `print_stdout`, `print_stderr`, `dbg_macro`, `panic`, `unwrap_used` and `expect_used`; code review of the remaining messages. `checkSourceRules` scans only Kotlin and Java. |
| **D**enial of service | A zip bomb or malformed DEX hangs or crashes the scanner | Isolated process, entry and size and ratio limits, timeouts, crash-tolerant orchestrator that records an *unscannable* finding | Jazzer fuzzing plus a corpus of malformed fixtures |
| Denial of service | Hostile input crashes Aegis's planned Rust parser code in `:parser`, or `libaegis_parser.so` fails to load, so that files go unscanned | Every JNI entry catches panics (`panic = "unwind"` and `catch_unwind`) and returns a status code. `catch_unwind` can't catch an allocation failure or a stack overflow, so sizes are checked before allocating, input-sized buffers use `try_reserve`, and parsing is iterative or has explicit depth limits. Hostile input is parsed natively only in `:parser`, where a crash kills only that process (`docs/06-native-code.md`, "Safety rules"). When `:parser` dies during a native call, or the library fails to load (`UnsatisfiedLinkError`, a missing ABI, a `dlopen` failure), the scanner re-runs that file once with the Kotlin reference implementation in a fresh `:parser`, so the Kotlin reference ships in release builds (decided by the owner on 2026-11-11). A caught panic, where `:parser` survives and the bridge returns a status code, gets the same one-time Kotlin re-run, and maps to a `RejectReason` only if that re-run also fails. A load failure is logged once, as an event code, and the dashboard shows degraded protection, because every file then takes the Kotlin path; a one-off `:parser` death whose Kotlin re-run succeeds isn't degraded protection. A native crash adds no signal of its own: if the Kotlin re-run also fails, the file is *Unscannable*, and the existing verdict rules apply unchanged, including the rule that makes an *Unscannable* sideloaded app *Suspicious* (`docs/subsystems/engine-scanner.md`, "Verdict aggregation") | Planned: Rust fuzz targets, differential tests on the malformed-fixture corpus, the zip-bomb acceptance test (no crash in the main process), and an instrumented test (in the first Rust-backed task) that kills `:parser` during a native call and forces a library load failure, then checks the single Kotlin re-run, the logged event code and the degraded status |
| Denial of service | The Keystore loses the database key, or `app.db` is corrupt, and the user's findings and trust decisions are lost without warning | A secret that can't be read is reported, never replaced, and the wrapping key is never recreated while a secret is stored, because the Keystore can report a failing key as missing. SQLCipher's default handler, which deletes any database it can't open, is replaced by one that keeps the file. The app gets a typed result. How it recovers is open decision #9 (`docs/00-overview.md`, "Open decisions"). | `core:security` unit and instrumented tests (lost key, no key replacement while a secret is stored, tampered file); `core:data` instrumented tests (a wrong key, a replaced key, and a plaintext file each leave the file byte for byte) |
| Denial of service | A Shield bug breaks device connectivity | Fail open with a persistent alert, a watchdog, and a kill switch in the notification | Chaos tests in S1 and the Phase 3 test plan |
| Denial of service | Malware kills Aegis or stops it from running | Limited by the platform. Aegis detects accessibility-based automation and alerts. Always-on VPN restarts the Shield. | Manual test |
| **E**levation of privilege | A parser exploit gains Aegis's permissions | `isolatedProcess` has no permissions. Features are returned as plain data structs. | Architecture review |
| Elevation of privilege | A crafted APK exploits a memory-safety bug in Aegis's planned Rust code in `:parser`: in a JNI bridge crate's `unsafe` code, or in a crate it depends on | Rust only, never first-party C or C++ (NFR-SEC-08, ADR-0008). Core crates forbid `unsafe`; only the thin JNI bridge crates may use it, and every block has a `// SAFETY:` comment. Isolation contains an exploit: hostile input is parsed natively only in `:parser`, which has no permissions, network or file-system access. The platform adds Scudo (Android 11+, except on low-memory devices) and, on Android 14+, sampled GWP-ASan detection; Aegis claims no PAC/BTI or CFI for its Rust libraries. Rust in the main process or in `:shield` needs its own ADR (`docs/06-native-code.md`, "Safety rules") | Planned: the rustc and clippy `unsafe` lints and cargo-vet audits. Core crates: Miri and sanitizer fuzzing on a dated nightly. Bridge crates: a security review of every `unsafe` block, plus instrumented and differential tests, with CheckJNI on by default on the emulator (`docs/06-native-code.md`, "Gates") |
| Elevation of privilege | An exploited `:parser` (Kotlin or Rust) returns crafted feature structs over AIDL to attack the main process | Only plain feature structs cross AIDL, never raw bytes or file paths. The main process validates every AIDL result from `:parser` with limits (counts, lengths, enum ranges, evidence strings of at most 256 Unicode scalar values, at most 1,024 UTF-8 bytes) before using it, and that validation is the parser at the `:parser` boundary. With the planned Rust parsers, the Kotlin JNI adapter inside `:parser` decodes the bridge's versioned, length-prefixed `byte[]` with its own limits into those structs and returns `ParseResult.Rejected` on a bad encoding; those limits are defense in depth (`docs/06-native-code.md`, "JNI bridge") | Planned: Jazzer harnesses for the main-process validation of `:parser` results and for the in-`:parser` decoder, malformed-encoding tests for the decoder, and differential tests against the Kotlin reference implementation (`docs/06-native-code.md`, "Gates") |
| Elevation of privilege | A prompt injection in analyzed content manipulates the verdict | No LLM in the verdict path (ADR-0005). Any optional explanation feature treats content strictly as data. | Design review, plus injection fixtures in tests |
| Adversarial ML | Evasion samples tuned against the on-device model | Ensemble precedence (ML alone yields at most *Suspicious*), no raw scores shown, signed model updates, adversarial evaluation | `docs/04-quality.md` ("Adversarial evaluation") |
| Supply chain | A compromised dependency or CI action | Gradle dependency verification, actions pinned by SHA, license allowlist, minimal permissions in the CI token, signing key kept out of CI | CI configuration review |
| Supply chain | A compromised Rust crate ships malicious code in a `.so`, or runs code on a developer machine or a CI runner at build time through its `build.rs` or a proc-macro | crates.io only; a committed `Cargo.lock`, with `--locked` on every cargo command; exact `=x.y.z` pins in `[workspace.dependencies]`; cargo-deny for sources, bans, advisories and licenses; cargo-vet audits (`safe-to-deploy` for crates in a shipped `.so`, `safe-to-run` for build and dev crates); a pinned Rust toolchain and NDK; host tools installed with `cargo install --locked` at exact versions, never by piping a download into a shell. Cargo doesn't sandbox build scripts, so every new `build.rs` or proc-macro is reviewed, and one that compiles C or C++ needs the owner's approval. The one approved so far is `libfuzzer-sys`, whose `build.rs` compiles libFuzzer's C++ sources, for the fuzz workspace (`native/fuzz/`) only, never linked into a shipped `.so` (approved by the owner on 2026-11-11). The fuzz workspace has its own `Cargo.lock`, and cargo-deny and cargo-vet check it with its own configuration. The fuzz job runs `cargo fetch --locked`, then `cargo fuzz run` with `CARGO_NET_OFFLINE=true`, so nothing new resolves even if cargo-fuzz doesn't pass `--locked` through (`docs/02-dependency-policy.md`, "Rust crates", "Build-time code") | Planned (P0.10): `cargo deny --locked check` and `cargo vet --locked` in CI, for `native/` and for `native/fuzz/`, plus review of every `Cargo.lock` diff |
| Supply chain | A change to Cargo or rustup configuration swaps a crate's source, or runs a program of its choice on a developer machine or a CI runner, even during the read-only `cargo tree` and `cargo metadata` queries, which still run `rustc` | In `native/` and `spikes/`, no Cargo manifest or `.cargo/config.toml` uses `[patch]`, `[replace]`, `[source]` replacement, `paths` overrides, `[build] rustc`, `rustdoc`, `rustc-wrapper` or `rustc-workspace-wrapper`, `[target.<triple>] runner`, registry credential providers (`[registry] global-credential-providers`, `[credential-alias]`), or `[env]`; no Cargo configuration has a top-level `include`; and no `rust-toolchain.toml` sets `path`. `[target.<triple>] linker` stays allowed, because the Android targets need it (`docs/02-dependency-policy.md`, "Configuration overrides"). Every change to a `rust-toolchain.toml`, `.cargo/config.toml`, `deny.toml` or `supply-chain/**` file is a review trigger (B4), and `security-reviewer` doesn't run cargo in a workspace whose toolchain file or Cargo config is new or changed | Planned: review of every change to those files, and a Claude Code post-edit hook warning on the forbidden keys, which is a guardrail, not a gate |

### B4. Review triggers

Update this document when any of the following changes:

- a new permission
- a new exported component
- a new outbound network destination
- a new data source
- a new parser
- a change to the `:parser` AIDL result types or their main-process
  validation
- a change to verdict precedence
- a new `unsafe` block, function, impl or trait in Rust code
- a new JNI bridge entry point
- a new Rust crate
- a new `build.rs` script or proc-macro
- Rust code that runs outside `:parser`
- any change to a `rust-toolchain.toml`, `.cargo/config.toml`, `deny.toml`
  or `supply-chain/**` file
