# Architecture decision records

Each ADR records one significant decision: its context, the decision
itself, its consequences, and the alternatives that were considered. New
ADRs are appended at the end using the template below; `/record-decision`
does this for you. Never edit an accepted ADR's decision. Supersede it with
a new ADR and set the old one's status to `Superseded by ADR-NNNN`.

A status is one of `Proposed`, `Accepted`, `Superseded by ADR-NNNN`, or
`Rejected`. An ADR is `Accepted` only when the owner made or approved the
decision. Every ADR below starts as `Proposed`. The owner marks it
`Accepted`, revises it, or rejects it after the Phase 0 spikes. A
`Proposed` ADR that the owner revises is edited in place and keeps its
number, with a dated note saying what changed (decided by the owner on
2026-11-11).

```markdown
## ADR-NNNN — <title>

- **Status:** Proposed | Accepted | Rejected | Superseded by ADR-NNNN
- **Date:** YYYY-MM-DD
- **Related:** <requirement IDs, specs>
- **Context:** <the forces at play; constraints such as platform, policy, privacy, cost>
- **Decision:** <what we will do, stated plainly>
- **Consequences:** <what becomes easier or harder, risks accepted, follow-up work>
- **Alternatives considered:** <each option — why it was not chosen>
```

Status: all eight ADRs are `Proposed`. The owner chose the application ID
`io.github.jabbottiii.aegis` and minSdk 29 on 2026-11-01 (ADR-0007), and
settled six questions in ADR-0008 on 2026-11-11, but has accepted
neither ADR. Keep this index in step with the records below.

| ADR | Title | Status |
| :- | :- | :- |
| ADR-0001 | Offline-first, on-device verdicts | Proposed |
| ADR-0002 | No TLS interception | Proposed |
| ADR-0003 | Local VPN with split routing for network protection | Proposed (validate in S1–S3) |
| ADR-0004 | Do not use AccessibilityService | Proposed |
| ADR-0005 | LLMs excluded from the verdict path | Proposed |
| ADR-0006 | Signed, versioned threat-intel bundles with delegated signing | Proposed |
| ADR-0007 | Platform and build baseline (application ID, SDK levels, toolchain) | Proposed |
| ADR-0008 | Rust for measured, resource-intensive native code | Proposed (validate in S4 and S8) |

---

## ADR-0001 — Offline-first, on-device verdicts

- **Status:** Proposed
- **Date:** 2026-10-31
- **Related:** NFR-PRIV-01, FR-INTEL-04, `docs/privacy.md`
- **Context:**
  - Most commercial mobile antivirus products send app hashes, URLs, or
    samples to cloud services to get verdicts.
  - Cloud lookups improve detection of new threats, but they leak which
    apps and sites a user has, and they need a backend, API keys, and an
    ongoing operating cost.
  - Aegis is a privacy-focused project with no backend today.
  - Some useful cloud APIs also have restrictive terms. For example, Google
    Safe Browsing is limited to non-commercial use.
- **Decision:**
  - All verdicts are computed **on the device** from a signed intel bundle
    that is downloaded from static hosting.
  - A baseline bundle ships in the APK.
  - Cloud lookups (URL reputation, Play Integrity, hash reputation) are
    **optional, opt-in P2 features**, and each requires a backend proxy
    plus its own privacy review.
- **Consequences:**
  - **Easier:** strong privacy claims, no server to run, protection that
    works offline, and a simple Data safety form.
  - **Harder:** brand-new threats are caught only once the bundle updates
    or a heuristic or the ML model flags them. APK size and memory budgets
    have to accommodate the blocklists and models.
  - **Accepted risk:** a lower zero-day detection rate than cloud-backed
    competitors. Mitigated by daily bundles plus heuristics and ML.
- **Alternatives considered:**
  - **A cloud verdict service:** better freshness, but needs a backend and
    leaks data. Deferred.
  - **Hash-prefix lookups** (k-anonymity, in the style of Safe Browsing): a
    good privacy compromise for a future P2 feature, but it still needs a
    backend.

## ADR-0002 — No TLS interception

- **Status:** Proposed
- **Date:** 2026-10-31
- **Related:** FR-NET-01, FR-ACS-*, `docs/threat-model.md`
- **Context:**
  - Inspecting full URLs, HTTP user agents (to identify AI crawlers, for
    example), or page content over HTTPS would require Aegis to
    man-in-the-middle TLS. That means installing a user CA certificate and
    terminating connections.
  - Apps targeting API 24+ don't trust user CAs by default, so this would
    break many apps anyway.
  - It would also make Aegis a high-value attack target, and conflict with
    the "don't weaken encryption" principle.
  - It would weaken the user's security posture. The network checks warn
    users about exactly this setup (`docs/features/network-protection.md`,
    "Link checker, QR checker, and network checks").
- **Decision:**
  - Aegis **never** installs a CA certificate, never terminates or decrypts
    TLS, and never inspects HTTP payloads.
  - Network protection works only on **DNS names** and **IP prefixes**.
- **Consequences:**
  - No URL-path blocking on HTTPS. Phishing protection works at the domain
    level, plus the link checker for shared URLs.
  - No user-agent-based crawler detection. The AI Crawler Shield relies on
    the operators' published IP ranges.
  - Aegis can honestly say "Aegis never reads your encrypted traffic".
- **Alternatives considered:**
  - **Opt-in TLS MITM:** rejected. It is a security regression, and
    supporting it is a substantial burden.
  - **SNI inspection through a full-tunnel VPN:** gives hostnames for TLS
    connections that bypass DNS (DoH apps), but needs a userspace TCP/IP
    stack and a full tunnel, with a large battery cost. Encrypted Client
    Hello removes the signal anyway. Revisit only if DoH bypass becomes the
    dominant gap.

## ADR-0003 — Local VPN with split routing for network protection

- **Status:** Proposed (validate with spikes S1, S2, S3)
- **Date:** 2026-10-31
- **Related:** FR-NET-*, FR-ACS-*, `docs/features/network-protection.md`,
  `docs/features/ai-crawler-shield.md`
- **Context:**
  - A non-root app's only device-wide network hook is `VpnService`. There
    are two common designs:
    1. **Full tunnel:** route all traffic into the TUN and forward it
       through a userspace TCP/IP stack. This gives full visibility of IP
       and port flows, but carries a large battery, latency, and complexity
       cost, along with a long bug tail (MTU, IPv6, QUIC, and so on).
    2. **Split routing:** route only selected destinations into the TUN.
       The DNS-only variant is a well-established technique for
       DNS-filtering apps.
  - Aegis needs (a) DNS filtering and (b) the ability to drop traffic to
    specific prefixes (AI crawler ranges). Neither requires seeing other
    traffic.
- **Decision:**
  - Use **split routing**. Only these destinations enter the TUN:
    - the virtual DNS resolver addresses (IPv4 and IPv6), and
    - the enabled blocked prefixes. Packets to these are answered with a
      synthesized TCP RST or ICMP unreachable, and dropped.
  - All other traffic bypasses the VPN.
  - Per-app bypass uses `addDisallowedApplication`.
  - Forwarded DNS goes upstream over DoH or DoT on protected sockets by
    default. The network's own resolver is used only when the user selects
    it, or as the fail-open fallback when the encrypted upstream is
    unreachable, and then with a visible alert (FR-NET-09, FR-NET-10). The
    owner added this exception on 2026-11-11, while the ADR was Proposed.
- **Consequences:**
  - **Easier:** near-zero overhead for regular traffic, a small and
    auditable packet-handling surface (DNS parser plus RST and ICMP
    synthesis), and no userspace TCP stack.
  - **Harder:**
    - Aegis needs a minimal TCP responder for DNS-over-TCP fallback on the
      virtual resolver.
    - Route count limits must be measured (S2).
    - Behavior with lockdown mode and Private DNS must be characterized
      (S1).
  - **Not achievable:** per-app IP blocking other than by bypassing the VPN
    entirely, visibility of non-DNS flows, and, unless S3 shows otherwise,
    inbound filtering.
  - **Shared constraint:** Android allows one active VPN, so Aegis can't
    run alongside a commercial VPN (risk R4 in `docs/00-overview.md`, "Top
    risks and mitigations").
- **Alternatives considered:**
  - **Full tunnel** (for example, built on an existing tun2socks-style
    stack): more capability, but the cost and risk outweigh the benefit for
    Aegis's needs. Revisit if per-app IP firewalling becomes a requirement.
  - **Asking users to set Private DNS** to a filtering resolver: no VPN
    needed, but it can't be configured programmatically, has no per-app
    attribution, and can't block IP prefixes.
  - **A remote VPN server:** contradicts ADR-0001 and introduces a trusted
    third party.

## ADR-0004 — Do not use AccessibilityService

- **Status:** Proposed
- **Date:** 2026-10-31
- **Related:** FR-AI-03, FR-AI-05, `docs/permissions-and-policy.md`
- **Context:** An AccessibilityService could let Aegis read on-screen
  content, detect overlay attacks in real time, or scan what AI agents are
  reading. The costs:
  - Google Play restricts the Accessibility API for apps that aren't
    accessibility tools, and requires disclosure and review.
  - Android 17's Advanced Protection Mode blocks accessibility access for
    non-tool apps. The high-risk users who most need protection would lose
    the feature.
  - Accessibility is the capability banking trojans and stalkerware abuse
    most. Asking users to grant it to a security app teaches exactly the
    behavior Aegis warns them against (see
    `docs/features/ai-threat-defense.md`, "AI-3. Agent guard").
  - Holding it would make Aegis a far more attractive target.
- **Decision:**
  - Aegis does not declare or use an AccessibilityService.
  - It uses public, non-privileged APIs for visibility instead: the
    enabled-services lists, notification-listener access (opt-in), and
    package metadata.
- **Consequences:**
  - No real-time screen-content scanning, so prompt-injection scanning is
    limited to content that passes through Aegis.
  - No real-time overlay-attack detection. Aegis detects the
    *preconditions* instead: an app holding accessibility and overlay
    access.
  - A clean Play review path and a consistent security message.
- **Alternatives considered:** an opt-in accessibility mode. Rejected for
  1.0 for the reasons above. Revisit only with a specific, high-value use
  case and a review of the Play policy.

## ADR-0005 — LLMs excluded from the verdict path

- **Status:** Proposed
- **Date:** 2026-10-31
- **Related:** FR-AI-*, FR-DET-*, `docs/threat-model.md` ("B3. Threats and
  mitigations")
- **Context:**
  - It is tempting to use an LLM (on-device or cloud) to judge whether a
    message is a scam, a page is malicious, or text contains a prompt
    injection.
  - But the content Aegis analyzes is **attacker-controlled by
    definition**. An LLM that reads it can be prompt-injected into
    returning "safe".
  - LLM outputs are also non-deterministic, hard to test against fixed
    gates, and costly to run on the device.
- **Decision:**
  - Verdicts come only from **deterministic components**: IOC matching,
    declarative rules, and ML classifiers with fixed, versioned thresholds.
  - An LLM may be used **only** to produce user-facing explanations, and
    only under these constraints:
    1. Its input is limited to Aegis-generated structured evidence, such as
       rule IDs, field names, and categories. Raw untrusted content is
       never part of the input.
    2. Its output is display-only and never parsed for decisions or
       actions.
    3. A deterministic template is always available as the fallback.
- **Consequences:**
  - Verdicts are reproducible and testable against the detection gates
    (`docs/04-quality.md`, "Detection quality").
  - Aegis can't be talked out of a detection by the content it is
    scanning.
  - Explanations may be less fluent when no on-device model is available.
- **Alternatives considered:**
  - **An LLM as a secondary signal:** possible later as a *weak* signal
    that cannot reduce severity, only raise a finding to human review. Not
    in 1.0.
  - **Cloud LLM classification:** rejected. It is also a privacy issue
    under ADR-0001.

## ADR-0006 — Signed, versioned threat-intel bundles with delegated signing

- **Status:** Proposed
- **Date:** 2026-10-31
- **Related:** FR-INTEL-01 … 05, FR-DET-07, `docs/01-architecture.md`
  ("Key flows", "Intel update")
- **Context:**
  - The intel bundle controls what Aegis blocks and flags. Anyone who can
    forge a bundle can blind Aegis or make it block legitimate services, so
    its integrity has to be at least as strong as the app's own.
  - Bundles should update daily, ideally from automated CI, but a signing
    key held in CI is a high-value secret.
- **Decision:**
  - **Format:**
    - `manifest.json`: version (monotonic integer), createdAt, validUntil,
      minAppVersion, minEngineVersion, and a list of parts (name, SHA-256,
      size).
    - `manifest.sig`: an Ed25519 signature over the exact manifest bytes.
    - The parts themselves, in protobuf or binary formats.
    - The app verifies the signature **before** parsing anything else, then
      verifies each part's hash.
  - **Two-tier keys:** a small subset of the ideas in The Update Framework.
    - An **offline root key** (Ed25519, held on a hardware token by the
      maintainer). Its public key is **pinned in the app**, with two slots
      to allow rotation in a later app release.
    - The root signs a **delegation record** for an **online signing key**,
      valid for 90 days or less. The record contains the key ID, the public
      key, notBefore, notAfter, and the allowed bundle channels.
    - CI signs bundles with the online key inside a protected GitHub
      Actions environment that has required reviewers. Each bundle ships
      with the current delegation record.
    - The app checks two things: that the root signature over the
      delegation is valid and inside its time window, and that the online
      signature over the manifest is valid.
  - **Freshness and rollback:**
    - Reject `version ≤ installed`.
    - Accept bundles past `validUntil` only if they are newer than the
      installed one. Expired protection keeps running, with a warning in
      the UI.
  - **Swap:** write to staging, verify, then rename atomically. Keep
    `previous` for local rollback.
  - **Revocation:**
    - A compromised online key is limited by the delegation expiry. The
      root issues a new delegation, and the old key ID goes on a
      `revokedKeyIds` list inside the next root-signed delegation record.
    - A compromised root key requires an app update that rotates the pinned
      slot.
- **Consequences:**
  - Daily releases can be fully automated without the root key ever
    entering CI.
  - The bundle host (GitHub Releases or a CDN) is not trusted for
    integrity, only for availability. HTTPS is still used, for privacy and
    defense in depth.
  - Implementation is more complex than a single key, because Aegis has to
    handle delegation parsing, expiry, and revocation lists. All of that
    gets unit tests and fuzzing.
- **Alternatives considered:**
  - **A single key in CI:** simplest, but a CI compromise could forge
    bundles indefinitely.
  - **A single offline key with manual signing:** secure, but daily manual
    signing isn't sustainable for one maintainer.
  - **Full TUF or Sigstore:** a stronger, standard model, but heavier than
    a single-publisher bundle needs today. Revisit if Aegis ever adds more
    publishers or channels.

## ADR-0007 — Platform and build baseline

- **Status:** Proposed
- **Date:** 2026-11-01
- **Related:** NFR-COMP-01, NFR-SEC-07, `docs/00-overview.md` ("Open
  decisions" #5), `docs/permissions-and-policy.md` ("Target SDK and
  platform"), `CONTRIBUTING.md` ("Development setup"),
  `docs/03-platforms.md` ("Toolchain"), ADR-0008
- **Context:** The Phase 0 scaffold has to fix several values that are
  expensive or impossible to change later:
  - **Application ID:** once an app is uploaded to Google Play, its
    application ID can't change. A new ID means a new store listing. The
    owner doesn't currently own a domain for the project. The owner chose
    the ID and minSdk on 2026-11-01.
  - **minSdk:** open decision #5 (`docs/00-overview.md`, "Open decisions").
    API 29 is the lowest level where the active VPN app can call
    `ConnectivityManager.getConnectionOwnerUid` for per-app attribution
    (`docs/01-architecture.md`, "DNS lookup through the Shield";
    `docs/features/network-protection.md`). Raising minSdk to 31 removes
    Android 10 and 11 compatibility branches, such as reading the Wi-Fi
    security type, but drops those devices.
  - **targetSdk:** since Aug 31 2026, Play has required new apps and
    updates to target API 36 or higher (`docs/permissions-and-policy.md`,
    "Target SDK and platform"). Android 17 (API 37) has been stable since
    June 2026, and spikes S1 and S7 need to observe its behavior.
  - **Build toolchain:**
    - AGP 9 compiles Kotlin itself ("built-in Kotlin"), so the
      `org.jetbrains.kotlin.android` plugin is a deprecated path.
    - The latest stable detekt (1.23.8) runs an embedded Kotlin 2.0.21
      compiler. That compiler's IntelliJ `JavaVersion` parser rejects
      JDK 25 version strings, so detekt fails to start on JDK 25. detekt
      2.x is still alpha.
    - Android Studio bundles a JDK 21 (JBR).
    - D8 and R8 accept Java 17 bytecode, and engine modules ship inside the
      APK, so they mustn't use JDK APIs newer than the ones Android
      provides.
  - **Supply chain** (NFR-SEC-07, `docs/threat-model.md`, "B3. Threats and
    mitigations"): dependencies must be pinned and verified, and the build
    should download nothing that a person hasn't reviewed.
- **Decision:**
  1. The application ID and base package are
     **`io.github.jabbottiii.aegis`**. Module packages are
     `io.github.jabbottiii.aegis.<area>.<name>`. Android library namespaces
     come from the Gradle path, and `:app` uses the base package.
  2. **minSdk 29. compileSdk 37 and targetSdk 37**
     (`platforms;android-37.0`). Only the convention plugins read these
     values, from `gradle/libs.versions.toml`.
  3. The **Gradle daemon runs on JDK 21**, selected by
     `gradle/gradle-daemon-jvm.properties`. Gradle never downloads a JDK,
     so a JDK 21 must be installed where Gradle can find it. All modules
     compile to **Java 17 bytecode**, and pure JVM modules compile with
     `-Xjdk-release=17`, so they can use only the JDK 17 API.
  4. **AGP 9 with built-in Kotlin**, KSP for annotation processing, and
     convention plugins in `build-logic/`. Every version lives in
     `gradle/libs.versions.toml`. **Strict SHA-256 dependency
     verification** applies to every build, and repository content filters
     limit each repository to the groups it must serve. ADR-0008 makes one
     exception for Rust, if it is accepted: crate versions live in
     `native/Cargo.toml`, the Rust toolchain in `native/rust-toolchain.toml`,
     and the committed `native/Cargo.lock`, used with `--locked`, stands in
     for dependency verification. The NDK version stays in the catalog
     (ADR-0008, Decision item 7). The owner added this note on 2026-11-12,
     while both ADRs were Proposed.
  5. Versions are the latest stable releases at scaffold time. Tools stay
     on stable releases: no alpha toolchain until it is needed and
     reviewed. ADR-0008 makes one exception, if it is accepted: a pinned,
     dated nightly Rust toolchain runs only the CI fuzz and Miri jobs, never
     a build that ships (ADR-0008, Decision item 9). The owner added this
     note on 2026-11-12, while both ADRs were Proposed.
- **Consequences:**
  - Per-app VPN attribution is available on every supported device.
    Android 10 and 11 still need their compatibility branches, and CI runs
    instrumented tests on API 29 and API 37 emulators.
  - The application ID ties the listing to the owner's GitHub namespace.
    Moving to a product domain later means a new listing.
  - Targeting API 37 brings Android 17 behavior changes in now, while S1
    and S7 can still study them. Espresso is pinned to 3.7.0 because the
    version Compose pulls in (3.5) breaks on API 37. Each year's Play
    target deadline needs a follow-up.
  - Developers need a JDK 21 that Gradle can find: on `JAVA_HOME` or
    `PATH`, in an OS-standard location, or pointed at explicitly (Android
    Studio's JBR). Local builds and CI run the same JDK.
  - Under AGP 9, detekt 1.23 has no Android variant tasks, and CI's plain
    `detekt` has no type resolution. Rules that need type resolution don't
    run. `checkSourceRules` covers the critical ones: logging, dispatchers,
    `GlobalScope`, `runBlocking`, and engine `!!`. Follow-up: move to
    detekt 2.x once it is stable, then re-check the JDK 21 constraint.
  - Every dependency change regenerates `gradle/verification-metadata.xml`,
    and someone reviews the diff. Dependabot PRs fail until that happens,
    which is intended. The macOS and Windows `aapt2` hashes are added by
    hand for each AGP version.
- **Alternatives considered:**
  - **`app.aegissecurity` or another product-domain ID:** it reads better,
    but it implies owning the domain, so the owner didn't choose it.
  - **minSdk 31:** fewer compatibility branches, but it drops Android 10
    and 11. The owner didn't choose it.
  - **minSdk 26 to 28:** these lose `getConnectionOwnerUid` (API 29), so
    per-app attribution for the Shield would be impossible.
  - **targetSdk 36:** it meets today's Play minimum, but Android 17 is
    stable, and finding its behavior changes in Phase 0 is cheaper than
    finding them at launch.
  - **Daemon on JDK 25 with detekt 2.0 alpha:** rejected. It puts alpha
    tooling on the main quality gate.
  - **Gradle toolchain auto-provisioning (foojay resolver):** rejected for
    now. It adds a plugin and a JDK download at build time that nobody
    reviews.
  - **`org.jetbrains.kotlin.android` with `android.builtInKotlin=false`:**
    rejected. AGP 9 deprecates that path.

## ADR-0008 — Rust for measured, resource-intensive native code

- **Status:** Proposed (validate with spikes S4 and S8)
- **Date:** 2026-11-11
- **Related:** NFR-PERF-01, NFR-PERF-02, NFR-PERF-04, NFR-SIZE-01,
  NFR-COMP-02, NFR-SEC-02, NFR-SEC-07, NFR-SEC-08, NFR-MAINT-01,
  FR-SCAN-02, ADR-0002, ADR-0003, ADR-0005, ADR-0006, ADR-0007, spikes S4
  and S8 (`docs/roadmap.md`, "Technical spikes"),
  `docs/06-native-code.md`
- **Context:**
  - Kotlin on ART is the default, and much of Aegis's heavy work already
    runs in native platform code: SHA-256 through `MessageDigest`
    (Conscrypt, on BoringSSL), inflate through `java.util.zip.Inflater`
    (zlib), image decoding, and LiteRT.
  - Some workloads may still miss their budgets: FR-SCAN-02, S4's pass
    criteria (a p95 scan of a 100 MB APK in 10 s or less, peak memory
    150 MB or less), NFR-PERF-01 and NFR-PERF-04. The main candidate is
    DEX, binary XML and ELF parsing in `:parser` (P6.1). Nothing has been
    measured yet, and we found no current benchmark that compares Kotlin
    and native code for these parsers, so the case has to rest on Aegis's
    own measurements.
  - Android's NDK memory-debugging guide calls Java and Kotlin the
    officially supported memory-safe languages and Rust the best choice
    for memory-safe native code. C and C++ have no memory safety.
  - Every JNI crossing costs time, and Android's JNI tips rank minimizing
    marshalling first. A native win only counts when it is measured end to
    end, through the Kotlin entry point.
  - Native code brings risks Kotlin doesn't:
    - memory-safety bugs in `unsafe` code and in dependencies
    - aborts that `catch_unwind` can't catch: allocation failure and stack
      overflow
    - panic text that can reach the abort message and tombstones under
      `panic = "abort"` (`AGENTS.md` rule 8)
    - build-time code execution from `build.rs` scripts and proc-macros
    - a second supply chain that Gradle's dependency verification and
      licensee don't see
  - Where the code runs decides what a crash costs. In the main process a
    native crash is an app crash; in `:shield` it is a Shield outage that
    has to fail open (FR-NET-09, `AGENTS.md` rule 9). In `:parser`
    (NFR-SEC-02) it is contained, and the scanner can retry the file in a
    fresh `:parser`.
  - Platform and Play: Play requires apps targeting API 35 or higher to
    support 16 KB page sizes on 64-bit devices, and Aegis targets API 37.
    Play's Device and Network Abuse policy forbids downloading executable
    code from outside Play. NFR-COMP-02 fixes the ABIs.
  - Tooling: AGP 9 hides the old Android Gradle DSL types that Mozilla's
    Rust Gradle plugin builds on. UniFFI is MPL-2.0, outside the license
    allowlist. cargo-fuzz and Miri need a nightly compiler, while ADR-0007
    keeps tools on stable releases. Cargo's lock file, not Gradle, pins
    crates.
- **Decision:** the full rules are in `docs/06-native-code.md`; this is
  the checkable summary. Nothing is built until a workload is admitted:
  then P0.10 builds the scaffold.
  1. **Measured admission, one ADR** (decided by the owner on
     2026-11-11). Kotlin stays the default. A workload moves to Rust only
     when all of A1–A6 hold (`docs/06-native-code.md`, "Admission
     criteria"):
     - A1: a named budget or pass criterion that the optimized Kotlin
       version misses, or uses at least 20% of, measured on the reference
       mid-range device with a non-debuggable R8 build.
     - A2: the hot part isn't already native platform code, and an
       optimized Kotlin version was measured first.
     - A3: a Rust prototype wins on the same corpus through the same
       Kotlin entry point, JNI costs included. Proposed thresholds, which
       the owner confirms when accepting this ADR: at least 1.5× faster,
       or at least 25% lower peak memory, end to end.
     - A4: the bridge shape in item 4. A5: the placement in item 2.
     - A6: differential tests against the Kotlin implementation, fuzz
       harnesses on both sides of the boundary, and reviews by
       `security-reviewer` (and `detection-quality-reviewer` when it
       affects detection).

     The evidence goes in the roadmap task's `Note:` lines and the PR.
     There is no new ADR per workload.
  2. **Placement.** Rust that touches hostile input runs only in
     `:parser`. Rust in the main process or in `:shield` needs its own
     ADR, plus proof that a native crash can't break fail-open.
  3. **Layout** (`docs/06-native-code.md`, "Layout").
     - One Cargo workspace, `native/`, which isn't a Gradle module.
     - Core crates (`native/crates/<name>`) forbid `unsafe`, don't depend
       on `jni`, and do no I/O.
     - Bridge crates (`native/jni/<process>`) are `cdylib`s, one per
       process that loads native code (`native/jni/parser` builds
       `libaegis_parser.so`), and are the only crates that may use
       `unsafe` or `jni`.
     - The Kotlin interface and the Kotlin reference implementation stay
       in the pure module. `external fun`, `System.loadLibrary` and the
       result decoder live in the Android adapter module that hosts the
       process. The six pure modules stay pure.
     - No first-party C or C++. A crate that compiles C or C++ in its
       `build.rs` needs the owner's approval. The one approved so far is
       `libfuzzer-sys`, for fuzzing only (item 9).
  4. **JNI bridge** (`docs/06-native-code.md`, "JNI bridge").
     - Hand-written JNI with the `jni` crate. Natives are registered in
       `JNI_OnLoad`, the only exported symbol. No UniFFI, JNA,
       `@FastNative` or `@CriticalNative`.
     - One coarse, synchronous call per job. No callbacks into Java, and
       no Rust threads attached to the JVM.
     - Input is a borrowed file descriptor read with `pread` into bounded
       buffers, never `mmap`, or a `byte[]` region. Text crosses as UTF-8
       bytes.
     - Every call takes limits, a time budget (the remaining nanoseconds,
       from which Rust computes a monotonic deadline) and a cancel handle.
     - Output is one versioned, length-prefixed `byte[]`. The Kotlin JNI
       adapter decodes it with limits inside `:parser` into the existing
       plain feature structs, and only those structs cross AIDL. The main
       process validates every AIDL result from `:parser` with limits, and
       that validation is the parser at the `:parser` boundary. The decoder
       and the validation each have a Jazzer harness.
     - Errors are status codes that Kotlin maps to
       `ParseResult.Rejected(reason)`. A caught panic first gets the
       one-time Kotlin re-run of item 10.
  5. **Safety** (`docs/06-native-code.md`, "Safety rules").
     - `unsafe_code = "forbid"` outside bridge crates, and a `// SAFETY:`
       comment on every `unsafe` block.
     - Clippy denies `unwrap_used`, `expect_used`, `panic` and the other
       lints listed there, with `-D warnings` as the gate. The one
       documented exception: each `build.rs` allows `print_stdout`, because
       `println!` is Cargo's only channel for its `cargo:` instructions.
     - `panic = "unwind"` in every profile, and `catch_unwind` at every
       JNI entry point.
     - No input data in panic, `assert!`, `expect` or `unwrap` messages.
     - Size checks and `try_reserve` before allocating, bounded depth, and
       `overflow-checks = true`.
     - Deterministic output (ADR-0005): no `HashMap` order in results, and
       no floating point in verdict thresholds unless it is bit-identical
       across the ABIs.
     - No `target-cpu=native`. No network I/O, crypto, hashing or
       telemetry crates.
     - No logging: Rust returns event codes and counts, and Kotlin logs
       them through the `core:common` facade.
     - Libraries load only through `System.loadLibrary` from the APK.
       Intel bundles carry data only, never native code (ADR-0006), and
       Rust doesn't read them.
  6. **Toolchain and build** (`docs/06-native-code.md`, "Toolchain and
     build").
     - An exact stable Rust in `native/rust-toolchain.toml`, edition 2024;
       P0.10 picks the pin.
     - An exact NDK in `gradle/libs.versions.toml`, read only by the
       convention plugins. Proposed: r30 LTS, `30.0.16248370`; S8
       confirms it.
     - An in-repo convention plugin, `aegis.android.rust`, runs
       `cargo build --locked` with the pinned NDK, caps Cargo jobs, builds
       the ABIs one at a time, and feeds AGP's `jniLibs`. It turns off
       rustup's auto-install (`RUSTUP_AUTO_INSTALL=0`), so a Gradle build
       never downloads a toolchain. No third-party Rust Gradle plugin.
     - Every library is built for all three NFR-COMP-02 ABIs, with 16 KB
       page alignment (armeabi-v7a passes explicit page-size flags, since
       the NDK's 16 KB default covers only 64-bit ABIs), a build ID and a
       SONAME. AGP strips it, and the AAB carries its native debug
       symbols. A keep rule (or `@Keep`) stops R8 from removing the
       JNI-backed class's native methods.
     - Host tools install with `cargo install --locked <tool>@<version>`,
       or in CI through a SHA-pinned action that verifies checksums. Never
       `curl … | sh`, and never from inside the Gradle build.
     - Native code adds no permission and no exported component.
  7. **Supply chain** (NFR-SEC-07; `docs/02-dependency-policy.md`, "Rust
     crates").
     - An exception to ADR-0007's "every version lives in
       `gradle/libs.versions.toml`": Rust versions live in `native/`
       files, the toolchain in `native/rust-toolchain.toml`, and crates in
       `[workspace.dependencies]` with exact pins. The committed
       `native/Cargo.lock`, with `--locked` on every cargo command that
       resolves dependencies, is the counterpart of dependency
       verification. The NDK version stays in the catalog.
     - Crates come from crates.io only. cargo-deny enforces licenses,
       bans, advisories and sources, and cargo-vet records audits.
     - **Build-only Unicode-3.0** (decided by the owner on 2026-11-11):
       crates linked into a shipped `.so` use the existing allowlist
       (Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause). Build-time-only
       crates (proc-macros and build-dependencies) may also use
       Unicode-3.0. cargo-deny's `allow` stays exactly that allowlist, and
       each build-only crate that needs Unicode-3.0 gets a per-crate
       exception, with a CI check that no excepted crate is linked into a
       shipped `.so`: cargo-deny alone can't tell the two kinds apart.
     - **Toolchain exception** (decided by the owner on 2026-11-11): the
       Rust standard library (its Unicode tables are Unicode-3.0, per the
       toolchain's `COPYRIGHT-library` file) and the NDK's LLVM runtime
       that is statically linked into a `.so` (libunwind and the
       compiler-rt builtins, Apache-2.0 WITH LLVM-exception) are a
       documented exception that cargo-deny can't see. They are
       re-checked by hand on every Rust or NDK bump, and their notices go
       in the open-source licenses screen (P7.4).
  8. **Gates** (`docs/06-native-code.md`, "Gates"). From P0.10, every PR
     runs `cargo fmt`, `cargo clippy` with `-D warnings`, the host tests
     (the core crates also on a 32-bit target), at least 80% line coverage
     on core crates (cargo-llvm-cov), `cargo deny`, `cargo vet`, a stable
     fuzz smoke test, the native packaging checks, and CodeQL for Rust.
  9. **Dated nightly for CI fuzzing and Miri** (decided by the owner on
     2026-11-11). A pinned, dated nightly toolchain runs only the fuzz and
     Miri jobs, never a build that ships. A short stable fuzz smoke test
     runs on every PR, and the nightly runs longer on a schedule. This is
     an exception to ADR-0007's rule that tools stay on stable releases.
     `libfuzzer-sys` is approved for the fuzz workspace only (decided by
     the owner on 2026-11-11): its `build.rs` compiles libFuzzer's C++
     sources, it is never linked into a shipped `.so`, and
     `native/fuzz/deny.toml` allows its NCSA license for fuzz-only crates.
  10. **Kotlin fallback when native code fails** (decided by the owner on
      2026-11-11). When `:parser` dies during a native call, or
      `libaegis_parser.so` fails to load (`UnsatisfiedLinkError`, a missing
      ABI, a `dlopen` failure), the scanner re-runs that file once with the
      Kotlin reference implementation in a fresh `:parser`. A caught panic,
      where `:parser` survives and the bridge returns its status code, gets
      the same one-time re-run in a fresh `:parser`, and maps to a
      `RejectReason` only if that re-run also fails. So the Kotlin reference
      ships in release builds, with the keep rules it needs. A load failure is
      logged once, as an event code, through the `core:common` facade. When
      the library fails to load, every file takes the Kotlin path and the
      dashboard shows degraded protection; a one-off `:parser` death whose
      re-run succeeds isn't degraded protection. Verdict rules don't change: a
      native crash adds no signal of its own, and if the Kotlin re-run also
      fails, the file is *Unscannable* and the existing verdict rules apply,
      including the rule that makes an *Unscannable* sideloaded app
      *Suspicious*.
- **Consequences:**
  - **Easier:** a measured hot path that Kotlin can't bring within budget
    has a route, with memory safety outside the bridge crates. Native code
    that parses hostile input stays in the isolated process.
  - **Harder:**
    - Two languages and two toolchains, and more CI time: once `native/`
      exists, every CI job that assembles the app installs Rust and the
      NDK.
    - A native crash and memory-safety surface inside `:parser`, in the
      bridge crates and the dependencies.
    - Both implementations ship. The Kotlin reference stays in release
      builds as the fallback (item 10), so it is maintained, tested and
      kept by R8 alongside the Rust one.
    - A larger APK per ABI. Each `.so` counts toward NFR-SIZE-01, and S8
      measures it.
    - Build-time code execution from `build.rs` scripts and proc-macros,
      on developer machines and in CI.
    - Kover and licensee don't see Rust, so cargo-llvm-cov and cargo-deny
      stand in.
    - The owner's 15 GB machine needs capped Cargo jobs beside Gradle and
      the emulator.
  - **Accepted risk:** memory-safety bugs in bridge `unsafe` or in
    dependencies, contained by `:parser`'s isolation and reduced by
    fuzzing, Miri and review. No PAC/BTI or CFI hardening is claimed for Rust
    libraries on stable Rust.
  - **Follow-up:** S8 (build integration) and S4's Rust arm. P0.10 starts
    only when a task's admission evidence selects Rust. When the owner
    accepts this ADR, they may promote parts of it to a non-negotiable
    rule in `AGENTS.md`.
- **Alternatives considered:**
  - **Kotlin only** (the status quo): the simplest, with one toolchain,
    but no route for a hot path that misses its budget after the Kotlin
    version is optimized.
  - **C or C++ with CMake:** the NDK's usual path, but no memory safety
    for code that parses hostile input. Rejected.
  - **Rust with UniFFI:** generated bindings, but MPL-2.0 is off the
    allowlist. Its Kotlin bindings add JNA, which cost about 2–3 µs per
    call in one desktop benchmark (not measured on Android), and its JNI
    backend is experimental.
  - **A third-party Rust Gradle plugin:**
    - Mozilla's rust-android-gradle uses AGP APIs that AGP 9 hides.
    - MatrixDev's plugin can run `curl https://sh.rustup.rs | sh` inside
      the build.
    - Gobley is MPL-2.0.
  - **Rust everywhere by default:** rejected. Most heavy work is already
    native on Android: SHA-256 through Conscrypt and BoringSSL, inflate
    through zlib, image decoding, and LiteRT. The gain would be small and
    the risk real.
