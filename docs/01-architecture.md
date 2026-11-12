# 01 — Architecture

How Aegis is put together: its processes, modules, components, key flows,
data model, background work and stack. The design is proposed, and the
Phase 0 spikes validate it (`docs/roadmap.md`).

Only the Phase 0 foundation is built: the modules `app`, `core:common`,
`core:model`, `core:ui`, `core:data`, `core:security`, and `testing:common`,
the build checks in "Module layout", and the encryption in "Data model".
Everything else in this document is planned. A module that exists may still
hold only part of what this document gives it.

Related: `docs/00-overview.md`, `docs/requirements.md`,
`docs/threat-model.md`, `docs/decisions.md`, `docs/06-native-code.md`.
`diagrams/c4-architecture.md` draws the system, its processes, components
and modules as C4 views, and `diagrams/scan-sequence.md`,
`diagrams/dns-lookup-sequence.md` and `diagrams/intel-update-sequence.md`
follow the key flows step by step.

## Principles

1. **On-device first.** Verdicts are computed locally. By default the only
   network traffic is the download of signed threat-intelligence updates
   (ADR-0001).
2. **No TLS interception.** Aegis never installs a CA certificate and never
   decrypts traffic (ADR-0002).
3. **Honest claims.** The UI states only protections that have been
   verified on real devices. Platform limits are explained to the user, not
   hidden.
4. **Least privilege.** Every permission maps to a feature, is requested
   only when that feature is enabled, and comes with a working fallback
   (`docs/permissions-and-policy.md`).
5. **Deterministic verdicts.** LLMs can help explain a result but never
   decide one (ADR-0005).

The hard rules that follow from these are in `AGENTS.md` ("Non-negotiable
rules").

## System context

```mermaid
flowchart TB
  user([User])
  subgraph device["Android device"]
    aegis["Aegis app"]
    apps["Other installed apps"]
    os["Android OS<br/>PackageManager · VpnService · NotificationListener · Settings"]
  end
  subgraph cloud["Static hosting (no user data)"]
    bundles["Signed intel bundles<br/>(GitHub Releases / CDN)"]
  end
  upstream["Encrypted DNS upstream<br/>(DoH/DoT by default)"]
  ci["GitHub Actions<br/>intel-pipeline"]
  sources["Public sources<br/>(IOC feeds, crawler IP ranges)"]

  user <--> aegis
  aegis <--> os
  apps <--> os
  aegis -- "HTTPS GET (no identifiers)" --> bundles
  aegis -- "forwarded DNS queries" --> upstream
  sources --> ci --> bundles
```

**Key property:** no user data leaves the device. Aegis makes two kinds of
outbound connection:

1. It downloads signed bundles.
2. It forwards DNS queries that apps would have sent anyway. The forwarded
   queries go to an encrypted upstream by default. The network's own
   resolver is used only when the user selects it, or as the fail-open
   fallback with a visible alert (FR-NET-10; `docs/privacy.md`, "What
   leaves the device").

Both connections are planned: `intel:client` and the Shield aren't built
yet.

## Processes

Three processes keep untrusted input and long-running networking away from
the UI:

| Process | Contents | Why |
| :- | :- | :- |
| **main** | UI (Compose), scan orchestration, WorkManager workers, intel client, audit | Normal app lifecycle |
| **`:shield`** (planned) | `AegisVpnService`, DNS engine, route builder, event aggregation | The VPN survives UI crashes and stays small. The system binds it through `BIND_VPN_SERVICE`. |
| **`:parser`** (planned; `android:isolatedProcess="true"`) | APK/ZIP/DEX/manifest/media parsers, feature extraction | It handles hostile input with **no permissions**, no network access, and no file-system access. Input arrives as `ParcelFileDescriptor`s over AIDL. A crash or exploit there is contained. The main process validates everything it returns, with limits. |

Only the main process exists today, and it runs the Phase 0 app shell. The
scan orchestration, workers, intel client and audit it will hold are
planned.

The main process and `:shield` share configuration through DataStore and
keep separate Room database files. The `:shield` process writes only
aggregated counters, which the main process reads. Both processes
memory-map intel bundle parts read-only.

**Native code (planned, ADR-0008):** `:parser` is the only process that may
load Aegis's own Rust code, as `libaegis_parser.so`, and only for a parser
workload that passes the admission criteria (`docs/06-native-code.md`,
"Admission criteria"). The library reads its input from the file
descriptor it is passed and runs under the same isolation, so a native
crash stays in `:parser`. Rust in the main process or in `:shield` needs
its own ADR: a crash there is an app crash or a Shield outage, so that ADR
must show the Shield still fails open (FR-NET-09).

## Module layout

```text
Aegis/
├── app/                      # Application, nav graph, DI root, manifest merge point
├── build-logic/              # Convention plugins and checks ("Convention plugins", below)
├── core/
│   ├── common/               # Result types, dispatchers, PII-safe logging facade
│   ├── model/                # Domain models: AppRecord, Finding, Verdict, Severity, IntelVersion…
│   ├── data/                 # Room DBs (encrypted), DataStore, repositories
│   ├── security/             # Keystore, Tink wrappers, signature verification, integrity self-check
│   └── ui/                   # Design system: theme, status components, icons
├── engine/                   # planned
│   ├── apk/                  # planned: APK/ZIP/binary-XML/DEX parsing (runs in :parser)
│   ├── signatures/           # planned: Hash / package+cert / cert IOC matching
│   ├── heuristics/           # planned: Declarative rules engine (rules ship in intel bundle)
│   ├── ml/                   # planned: LiteRT model wrapper + feature vectors
│   └── scanner/              # planned: Scan orchestration, detector pipeline, verdict aggregation
├── intel/
│   └── client/               # planned: Bundle download, verification, rollback protection, atomic swap
├── shield/
│   ├── vpn/                  # planned: VpnService, TUN I/O, route builder, coexistence detection
│   └── dns/                  # planned: DNS wire parser, domain matcher, upstream (DoH/DoT), UID attribution
├── ai/
│   └── guard/                # planned: Impersonation, AI SDK fingerprints, agent guard, scam & injection detectors, C2PA
├── feature/                  # planned
│   ├── dashboard/  scan/  shield/  ai/  audit/  onboarding/  settings/
├── tools/
│   └── intel-pipeline/       # planned: JVM CLI run in CI: fetch → normalize → validate → compile → sign
├── testing/
│   ├── common/               # Fakes, test dispatchers, fixtures loader
│   └── fixtures/             # planned: Benign fixture APKs that emulate risky profiles (never real malware)
└── native/                   # planned (ADR-0008): Cargo workspace, not a Gradle module; built through aegis.android.rust
    ├── crates/<name>/        # planned: pure-Rust core crates (unsafe forbidden), e.g. crates/apk serves engine:apk
    ├── jni/<process>/        # planned: cdylib bridge crates, one per shipped .so, e.g. jni/parser → libaegis_parser.so
    └── fuzz/                 # planned: cargo-fuzz targets; a separate workspace with its own Cargo.lock and dated-nightly toolchain
```

The modules that exist so far are `app`, `core:common`, `core:data`,
`core:model`, `core:security`, `core:ui`, and `testing:common`, all from
Phase 0. The other modules are added with `/new-module` when their phase
starts.

`native/` is a planned Cargo workspace, not a Gradle module: the Android
build calls Cargo through a convention plugin. Task P0.10 creates it, but
only once a workload passes ADR-0008's admission criteria.
`docs/06-native-code.md` ("Layout") has its full layout.

### Dependency rules

The convention plugins and a module-graph check in CI enforce these rules:

- **Features stay apart.** `feature:*` → `core:*`, plus the engine and
  shield APIs it needs. Feature modules never depend on each other.
- **Pure Kotlin/JVM wherever possible.** `engine:*`, `shield:dns`, and
  `ai:guard` are pure Kotlin/JVM wherever possible (no Android framework),
  which keeps them fast to unit-test and fuzz. Android adapters live in
  `engine:scanner`, `shield:vpn`, and `app`.
- **One owner each for crypto and bundle networking.** Only
  `core:security` touches the Keystore and Tink. Only `intel:client`
  performs network I/O for bundles.
- **Rust only behind a Kotlin interface (planned, ADR-0008).** The pure
  module keeps the interface and the Kotlin reference implementation, and
  never declares `external fun` or calls `System.loadLibrary`, so the six
  pure modules stay pure. The JNI-backed implementation lives in the
  Android adapter module that hosts the process: for `:parser`, the module
  that declares the parser service, which P1.14 picks. Core crates
  (`native/crates/`) forbid `unsafe` and don't depend on `jni`; only bridge
  crates (`native/jni/`) may use either. No crate does network I/O, crypto
  or hashing, and Aegis's own crates never log. `checkModuleGraph` can't
  see Cargo, so cargo-deny and clippy will check the crates once P0.10
  adds them (`docs/06-native-code.md`, "Layout"). Nothing checks the
  Kotlin side yet, so code review enforces it: P0.10 may extend
  `checkSourceRules` to allow `external fun` and `System.loadLibrary` only
  in the adapter files.

`./gradlew checkModuleGraph`
(`build-logic/convention/src/main/kotlin/io/github/jabbottiii/aegis/buildlogic/ModuleGraph.kt`,
with unit tests) enforces the following. The root task checks what each
module declares, and depends on a `checkResolvedGraph` task in every
module, which checks that module's resolved classpaths.

- **The pure modules** are exactly the six that `AGENTS.md`
  ("Architecture rules") lists: `engine:apk`, `engine:signatures`,
  `engine:heuristics`, `shield:dns`, `core:model`, and `core:common`.
  Whether `ai:guard` can be pure is still open.
- **Android libraries** are the groups `androidx`, `com.android`,
  `com.google.android`, and `org.robolectric`, and every group under them.
- **What it reads:** the declared dependencies in every configuration, and
  each module's production compile and runtime classpaths, resolved for
  every variant (`compileClasspath`, `runtimeClasspath`, and each
  `…CompileClasspath` and `…RuntimeClasspath`). It never reads a test
  classpath, that is, one whose name contains "test". Because it resolves
  the classpaths, transitive dependencies count too.

It fails if:

- a pure module applies an Android plugin, or doesn't apply
  `aegis.jvm.engine`
- a pure module declares a dependency on an Android module in any
  configuration, declares an Android library outside its test
  configurations, or reaches either one on a production classpath
- a feature module declares or reaches another feature module
- a module reaches Tink (`com.google.crypto.tink`) at runtime without going
  through `core:security`, or sees Tink on its compile classpath at all,
  which means some module leaks it as `api`
- the same applies to OkHttp (`com.squareup.okhttp3`), with `intel:client`
  and `shield:dns` (the DoH upstream) as the allowed modules
- a module declares a file dependency in a dependency bucket:
  `implementation`, `api`, `compileOnly`, `runtimeOnly`, their test and
  variant forms, `ksp`, `kapt`, `annotationProcessor`, `lintChecks`,
  `lintPublish`, `detektPlugins`, or `coreLibraryDesugaring`. A file
  dependency would bypass the version catalog and dependency verification.
  AGP and Hilt add file dependencies to their own configurations, and the
  check leaves those alone.
- an Android module has no production classpath for its
  `checkResolvedGraph` task to check, which means the classpath names in
  `ModuleGraphRules.isCheckedClasspath` need an update

The Keystore rule and the "only `intel:client` does bundle network I/O"
rule are reviewed by hand.

### Convention plugins

The convention plugins in `build-logic/` are:

| Plugin | Applies to | Sets |
| :- | :- | :- |
| `aegis.android.application` | `app` only (it refuses any other module) | SDK levels, R8 and resource shrinking, release signing from `AEGIS_SIGNING_*` environment variables. A baseline profile is planned for Phase 7. Fixture APKs will need their own plugin. Planned with P0.10: the NDK pin (`ndkVersion`, from `gradle/libs.versions.toml`), `ndk.abiFilters` set to exactly the NFR-COMP-02 ABIs, and release native debug symbols (`ndk.debugSymbolLevel = SYMBOL_TABLE`); module build files never set them. |
| `aegis.android.library` | Android library modules | SDK levels, lint, test options, namespace from the Gradle path |
| `aegis.android.compose` | UI modules | Compose compiler, the Compose BOM, previews |
| `aegis.android.rust` (planned, P0.10) | Android modules that package a Rust bridge library | A typed task, compatible with the configuration cache, that runs `cargo build --locked --release --target <triple>` for each NFR-COMP-02 ABI, one ABI at a time with capped `CARGO_BUILD_JOBS`. It links with the pinned NDK's clang at API 29, takes the NDK from `androidComponents.sdkComponents.ndkDirectory`, and adds the output to the variant's `jniLibs`. It sets `RUSTUP_AUTO_INSTALL=0` and fails with a message naming the pinned toolchain if it isn't installed, so a Gradle build never downloads a toolchain (S8 verifies this). No third-party Rust Gradle plugin (ADR-0008). |
| `aegis.jvm.library` | Plain Kotlin/JVM modules (`testing:common`) | Kotlin JVM with `-Xjdk-release=17`, JUnit 5 |
| `aegis.jvm.engine` | Pure Kotlin engine and core modules | Everything in `aegis.jvm.library`, plus explicit API mode, `allWarningsAsErrors`, and the Kover ≥ 80% line-coverage gate. Jazzer gets wired in with the first parser (Phase 1). |
| `aegis.hilt` | Modules with DI | Hilt + KSP |
| `aegis.root` | The root project | `checkModuleGraph` (plus a `checkResolvedGraph` task in each module) and `checkSourceRules` |

Every module plugin also applies detekt (`config/detekt/detekt.yml`),
ktlint (`.editorconfig`), and the licensee allowlist (Apache-2.0, MIT,
BSD-2-Clause, BSD-3-Clause, plus one pinned exception, described in
`docs/02-dependency-policy.md`, "License allowlist"). The module build
files apply plugins and declare dependencies, and nothing else.

None of these tools sees Rust. rustfmt, clippy, cargo-deny and cargo-vet
will cover `native/` once P0.10 adds them (`docs/06-native-code.md`,
"Gates").

AGP 9 compiles Kotlin itself ("built-in Kotlin"), so Android modules don't
apply `org.jetbrains.kotlin.android`.

## Components

None of these components is built yet. The diagram groups them by process.

```mermaid
flowchart LR
  subgraph main["main process"]
    UI["feature:* UI<br/>(Compose + ViewModels)"]
    SO["ScanOrchestrator"]
    PIPE["DetectorPipeline"]
    AGG["VerdictAggregator"]
    AUD["AuditService"]
    GUARD["AI Guard detectors"]
    IC["IntelClient"]
    DB[("app.db<br/>(encrypted)")]
  end
  subgraph parser[":parser (isolated)"]
    PARSE["ApkAnalyzer<br/>manifest · DEX · native · archives"]
  end
  subgraph shield[":shield process"]
    VPN["AegisVpnService"]
    RB["RouteBuilder"]
    DNS["DnsEngine<br/>parser · matcher · upstream"]
    ATTR["UidAttributor"]
    SDB[("shield.db")]
  end
  INTEL[("Intel bundle<br/>(mmap, read-only)")]

  UI --> SO --> PIPE
  PIPE -- "PFD over AIDL" --> PARSE
  PIPE --> AGG --> DB
  PIPE --> GUARD
  UI --> AUD
  IC --> INTEL
  PIPE --> INTEL
  VPN --> RB
  VPN --> DNS --> ATTR
  DNS --> INTEL
  RB --> INTEL
  DNS --> SDB
  UI -. "reads counters" .-> SDB
```

| Component | Responsibility |
| :- | :- |
| `ScanOrchestrator` | Turns triggers (package change, schedule, user action, new file) into scan jobs. Deduplicates and caches by `(path, size, lastUpdateTime)`. |
| `DetectorPipeline` | Runs detectors in order of cost: IOC → metadata heuristics and AI impersonation → static features → AI SDK fingerprints → ML. A decisive result stops it early (`docs/features/malware-detection.md`, "Detection pipeline"). |
| `VerdictAggregator` | Applies the precedence rules that combine detector signals into one verdict, so that ML on its own can never produce *Malicious*. |
| `ApkAnalyzer` | Parses untrusted APKs inside the isolated process with size, entry, and time limits. Returns feature structs, never raw content. Its native features describe the scanned app's own native libraries. If S4 and ADR-0008 select Rust, it may be backed by `libaegis_parser.so`, behind the same interface and limits, with the Kotlin implementation as the fallback (planned). |
| `AuditService` | Runs the device posture and privacy checks (`docs/features/device-security-audit.md`). |
| `IntelClient` | Downloads bundles, verifies them, and swaps them in atomically (ADR-0006). |
| `AegisVpnService` | Builds the split-routed TUN, runs the packet loop, and handles revocation and coexistence (`docs/features/network-protection.md`). |
| `RouteBuilder` | Computes routes for the virtual DNS address and the enabled blocked prefixes, enforcing the route cap (`docs/features/ai-crawler-shield.md`, "Design"). |
| `DnsEngine` | Parses DNS messages, matches them against the category sets and per-app egress policy, then answers NXDOMAIN or forwards the query upstream. |
| `UidAttributor` | Maps a flow to an app UID with `getConnectionOwnerUid`, using a short-lived cache. |

## Key flows

These flows are planned. The diagrams in `diagrams/` follow each one in
more detail.

### New app installed

```mermaid
sequenceDiagram
  participant OS as PackageManager
  participant SO as ScanOrchestrator
  participant P as DetectorPipeline
  participant X as :parser (isolated)
  participant A as VerdictAggregator
  participant N as Notifications

  OS->>SO: change detected (getChangedPackages / runtime receiver)
  SO->>P: scan(package)
  P->>P: IOC match (hash, pkg+cert), metadata heuristics, AI impersonation
  Note over P: a decisive result stops here
  P->>X: analyze(PFD base.apk + splits)
  X-->>P: features (manifest, DEX refs, natives)
  P->>P: AI SDK fingerprints and ML score
  P->>A: signals
  A-->>SO: Verdict + evidence
  SO->>N: alert if severity ≥ threshold
```

### DNS lookup through the Shield

```mermaid
sequenceDiagram
  participant App
  participant TUN as TUN interface
  participant D as DnsEngine
  participant U as UidAttributor
  participant UP as Encrypted upstream

  App->>TUN: DNS query to virtual resolver
  TUN->>D: packet
  D->>U: owner of (src, dst, UDP)?
  U-->>D: uid
  D->>D: match categories and per-app AI egress policy
  alt blocked
    D-->>TUN: NXDOMAIN (short TTL)
  else allowed
    D->>UP: forward over protected socket (DoH/DoT)
    UP-->>D: answer
    D-->>TUN: answer
  end
```

### Intel update

1. A WorkManager job runs once a day, preferring unmetered networks. It
   fetches `manifest.json` and `manifest.sig` over HTTPS.
2. It verifies the Ed25519 signature against the pinned public keys (by
   key ID). Any failure aborts the update.
3. It checks `version > current`, `minAppVersion ≤ installed`, and that
   `validUntil` is in the future (an expired bundle is still accepted if it
   is newer than the installed one).
4. It downloads each part and checks the SHA-256 against the manifest, then
   writes to `intel/staging/`.
5. It swaps `intel/staging` and `intel/current` atomically, keeps
   `intel/previous` for rollback, and notifies the `:shield` process to
   reload.

## Data model

The main process's database is `app.db`:

| Entity | Key fields | Retention |
| :- | :- | :- |
| `AppRecord` | packageName, versionCode, certSha256[], installer, firstSeen, lastScannedAt, contentFingerprint | While installed |
| `Finding` | id, target (pkg or file URI), verdict, severity, detectorId, ruleId, evidence (JSON), status (open, resolved, trusted), createdAt | 90 days after resolution |
| `TrustRule` | packageName, certSha256, createdAt, reason | Until the user removes it |
| `ScanSession` | id, trigger, startedAt, finishedAt, counts | 90 days |
| `AuditResult` | checkId, state, observedAt | Latest only |
| `IntelState` | version, keyId, installedAt, validUntil, partHashes | Current and previous |
| `QuarantineItem` | id, originalName, sha256, encryptedPath, createdAt | Until deleted or restored |
| `ScamVerdict` | packageName, observedAt, verdict, ruleIds. Metadata only, never the message text | 30 days |
| `SafeWord` | the phrase, encrypted (AI-7) | Until the user deletes it |

`shield.db` (`:shield`) holds:

| Entity | Key fields | Retention |
| :- | :- | :- |
| `BlockCounter` | day, uid or packageName, category, operator, count. Aggregates only, never full query logs | 7 days (`docs/privacy.md`) |
| `AiEgressPolicy` | packageName, certSha256, mode (allow, block, ask) | Until changed |

`:shield` owns the AI egress policy, so DNS lookups, and an Always-on VPN
starting at boot, never wait on the main process. The UI reads and writes
the policy through a non-exported bound service in `:shield` (decided by
the owner on 2026-11-11).

`app.db`'s entities, migrations, and schema export arrive with the Phase 1
requirements that define them. Until then the factory is tested on a
test-only database.

### Encryption

Room is backed by SQLCipher. The database key is generated randomly,
wrapped by an Android Keystore AES-GCM key (with StrongBox where available)
using Tink, and stored in the app sandbox. `allowBackup="false"`, and
`dataExtractionRules` exclude every domain.

How Phase 0 built it:

- **Keys (`core:security`, `WrappedSecretStore`):**
  - Each database has its own 32-byte random secret, under
    `noBackupFilesDir/aegis-secrets/`.
  - Each is encrypted with one non-exportable Keystore AES-256-GCM key,
    through Tink's `AndroidKeystore` AEAD, with the secret's ID as
    associated data.
  - The key is created in StrongBox when the device has it, and otherwise
    in the default Keystore, which is the TEE on most devices. A new key
    must pass an encrypt/decrypt round trip, or it's deleted.
  - It needs no user authentication, because scheduled scans and the
    Shield open their databases while the screen is locked.
  - Creation runs under a file lock, because the main process and
    `:shield` can both start first.
  - The wrapping key is created only while no secret is stored. Before
    Android 12 the Keystore can report a key as missing when it's only
    failing, so a stored secret is the proof that the key exists. Without
    this rule, one transient error could replace the key and make every
    stored secret unreadable.
  - A secret file must be exactly 64 bytes in format 1. It's written to a
    temporary file, renamed into place, and the directory is synced. A
    secret is returned only after all three succeed.
- **Never deleted automatically.**
  - A secret that exists but can't be read is reported as `KEY_LOST` or
    `UNREADABLE`, never replaced. On Android 10 and 11, `KEY_LOST` can
    also mean a failing Keystore.
  - SQLCipher's default error handler deletes any database it can't open,
    and a wrong key looks like corruption. So `core:data`
    (`EncryptedDatabaseFactory`) installs a handler that keeps the file,
    and reports `Unreadable`.
  - What the app does then is open decision #9 (`docs/00-overview.md`,
    "Open decisions").
- **SQLCipher (`core:data`):**
  - The secret is passed as a raw key (`x'…'`), which skips SQLCipher's
    PBKDF2 passphrase step. The key is already random.
  - The factory opens one connection to check the key before Room sees the
    database, so callers get a typed result instead of an error on their
    first query. A key that was just created for a database file that
    already exists is reported as `Unreadable` without opening the file.
  - Callers can pass migrations, and nothing else. Destructive migration
    and prepackaged databases can delete or empty a database, so neither
    is ever set.
  - SQLCipher's Java logger and its `CloseGuard` leak reports go through
    the logging facade, as debug text that release builds drop.
  - Its native layer (forked from AOSP) also sends SQLite's own error log
    to logcat, and Java can't redirect that. Those lines can include an
    error code, the path of one of Aegis's database files, and the text of
    a failing SQL statement. So SQL never contains values: every value is
    a bound argument, which Room's generated queries already guarantee.
  - On an API 37 emulator, opening a database with the wrong key logged
    `E/SQLiteLog: (26) file is not a database in "SELECT COUNT(*) FROM sqlite_schema;"`
    and three `D/sqlcipher` codec lines that carry only a page number and
    error codes. No path or row data appeared. The binary's I/O-error and
    WAL-recovery messages can still include a database path, and those
    weren't triggered.
- **Settings:**
  - One multi-process Preferences DataStore at
    `files/datastore/settings.preferences_pb`, because `:shield` reads
    settings too.
  - Settings aren't encrypted, so they hold only choices: booleans,
    numbers, and enum names. Anything that identifies the user's apps,
    sites, or content goes in an encrypted database instead, for example
    package names, domains, URLs, or free text such as a custom DoH
    address.
  - A corrupt file is replaced with the shipped defaults plus a reset
    marker, and that's logged. The first feature that stores a
    protection's on/off state must check the marker and tell the user.

## Background execution

None of this work is scheduled yet: it arrives with the features it
serves.

| Work | Mechanism | Notes |
| :- | :- | :- |
| Shield | `VpnService`, system-bound, with a foreground notification | The FGS type is set in spike S1. `systemExempted` applies to VPN apps configured through *Settings › VPN* (Android 14 FGS rules). Use `specialUse` with a Play justification only if `systemExempted` is unavailable. |
| Package change detection | `getChangedPackages(seq)` on app start, every 15 min via WorkManager, and from a runtime-registered receiver while `:shield` is alive | Manifest-declared receivers for implicit package broadcasts are not dependable on API 26+. |
| Scheduled scan | Periodic WorkManager job (daily, battery not low, device idle preferred) | Resumable, with a per-app checkpoint |
| User-initiated full scan | Runs in the foreground with progress. If the user leaves, it continues as a WorkManager long-running worker. | The FGS type for the background continuation is decided in S4. `dataSync` does not describe this work, so the likely choice is `specialUse` with a Play justification. |
| Intel update | Periodic WorkManager job (daily) plus an expedited job for manual "Update now" | |
| Agent guard | Re-check on app resume, after a package change, and on a periodic job. Also an `AccessibilityManager` state listener while the process is alive. | |
| Boot | `RECEIVE_BOOT_COMPLETED` re-schedules work. The Shield returns through Always-on VPN if the user has enabled it. | |

Aegis does **not** request `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`. Play
restricts that permission. Instead, Aegis opens the system battery settings
with guidance for each OEM.

## Security architecture of Aegis itself

- **Untrusted input isolation:** parsing runs in `:parser` with hard limits
  (max entries, max uncompressed size, compression-ratio guard against zip
  bombs, and timeouts). The main process validates every AIDL result from
  `:parser` with limits (counts, lengths, enum ranges, and evidence capped
  at 256 Unicode scalar values, at most 1,024 UTF-8 bytes) before using
  it. A compromised `:parser` controls everything it returns, so that
  check is the parser at the `:parser` boundary, with a Jazzer harness.
- **Native code (planned; ADR-0008, NFR-SEC-08):**
  - Aegis's own native code is Rust only. Core crates forbid `unsafe`.
    Bridge crates may use it, with a `// SAFETY:` comment on every block.
  - Rust that parses hostile input runs only in `:parser`. Every JNI entry
    catches panics (`catch_unwind`, with `panic = "unwind"` in every
    profile) and returns a status code. Release builds keep overflow
    checks on.
  - Allocation failure and stack overflow can't be caught, so sizes are
    checked before allocating and parsing is iterative or depth-limited.
    Such a crash kills only the isolated process.
  - If `:parser` dies during a native call, or `libaegis_parser.so` fails
    to load, the scanner re-runs that file once with the Kotlin reference
    implementation in a fresh `:parser`, so the reference ships in release
    builds, with the keep rules it needs (decided by the owner on
    2026-11-11). A caught panic, where `:parser` survives and the bridge
    returns a status code, gets the same single re-run, and maps to a
    `RejectReason` only if the re-run also fails.
  - The dashboard shows degraded protection when the library fails to
    load, since every file then takes the Kotlin path. A one-off `:parser`
    death whose Kotlin re-run succeeds isn't degraded protection.
  - A native crash adds no signal of its own. If the Kotlin re-run also
    fails, the file is *Unscannable*, and the existing verdict rules apply
    unchanged, including the rule that makes an *Unscannable* sideloaded
    app *Suspicious*.
  - The Kotlin JNI adapter inside `:parser` decodes the library's
    versioned `byte[]` result, with its own limits, into the plain feature
    structs, and returns `ParseResult.Rejected` on a bad encoding. The
    decoder has its own Jazzer harness as well as malformed-encoding
    tests. Only those structs cross AIDL, never raw bytes or file paths.
  - Native code does no network I/O, crypto, hashing or logging. No input
    data goes into panic messages, which can reach the tombstone.
  - Libraries load only through `System.loadLibrary` from the APK, never
    `System.load` from a path and never a downloaded library. Intel
    bundles carry data only, never native code.
  - The hardening that is real on stable Rust is memory safety outside
    `unsafe`, and `:parser` isolation. The platform adds Scudo (Android 11
    and later, except on low-memory devices), and GWP-ASan detects rather
    than mitigates. Aegis doesn't claim PAC/BTI or CFI for its Rust
    libraries.
  - CI will check every packaged `.so`, including the three third-party
    libraries that ship today (SQLCipher's, DataStore's and Compose's), for
    16 KB LOAD alignment, the RELRO rule and a build ID. Aegis's own
    libraries must also have a SONAME and export only `JNI_OnLoad`:
    DataStore's library has no SONAME, and SQLCipher's exports about 488
    dynamic symbols (`docs/06-native-code.md`, "Gates").
- **Integrity of updates:** Ed25519 signatures with pinned public keys,
  monotonic versions, and expiry (ADR-0006).
- **Network:** the Network Security Config disables cleartext traffic and
  trusts only system CAs. Bundle hosts are fetched over HTTPS. Integrity
  comes from the signature rather than from the transport, so certificate
  pinning is not required.
- **Exported surface:**
  - Activities that accept share or VIEW intents validate MIME type and
    size and copy content into the sandbox before parsing.
  - The VPN and notification-listener services are protected by their
    system bind permissions.
  - Beyond those, release builds export only the launcher activity (which
    reads no intent data) and the library-merged `ProfileInstallReceiver`,
    which `android.permission.DUMP` guards.
  - Debug builds also export Compose's `PreviewActivity` and test host
    (`docs/permissions-and-policy.md`, "Exported components and merged
    manifest entries").
- **Self-protection:** a startup check verifies the signing certificate
  against the expected digest. Sensitive screens use `FLAG_SECURE` and
  `setAccessibilityDataSensitive` (API 34+). Aegis warns the user when an
  unknown accessibility service is enabled.
- **Secrets:** there are no API keys in the APK. Optional features that
  need keys (such as Web Risk) require a backend proxy (open decision #4,
  `docs/00-overview.md`, "Open decisions").

## Technology stack

The stack is proposed. Pin exact versions in `gradle/libs.versions.toml`;
the Phase 0 scaffold did. Use current stable releases, and avoid alphas in
`engine:*`. The Rust toolchain and crates, once they exist, are pinned in
`native/` instead: `rust-toolchain.toml`, `Cargo.toml` and `Cargo.lock`
(`docs/02-dependency-policy.md`, "Rust crates").

| Concern | Choice | Notes |
| :- | :- | :- |
| Build | Gradle (Kotlin DSL) with convention plugins in `build-logic/`, AGP 9 built-in Kotlin, KSP | Versions are pinned in `gradle/libs.versions.toml`, and dependency verification is strict |
| Language | Kotlin 2.x (K2), coroutines, Flow | Explicit API mode in engine modules |
| Native code (planned) | Rust, edition 2024, on an exact stable toolchain (`native/rust-toolchain.toml`) | Only for workloads admitted under ADR-0008 (`docs/06-native-code.md`, "Admission criteria"). P0.10 picks the pin. No first-party C or C++ |
| JNI (planned) | Hand-written JNI through the `jni` crate, with native methods registered in `JNI_OnLoad` | No UniFFI, JNA, `@FastNative` or `@CriticalNative`. S8 chooses the `jni` version |
| Native build (planned) | Cargo, called by the `aegis.android.rust` convention plugin, with the Android NDK pinned in `gradle/libs.versions.toml` | Proposed NDK: r30 LTS, `30.0.16248370`. AGP 9.5 uses `28.2.13676358` when no version is set, and Aegis sets none today. S8 confirms the pin (`docs/03-platforms.md`, "Toolchain") |
| UI | Jetpack Compose, Material 3, Navigation Compose | |
| DI | Hilt (KSP) | |
| Persistence | Room 3 (`androidx.room3`) + SQLCipher for Android (`SQLCipherDriver`), DataStore (multi-process Preferences) | Room 3 is driver-based, and SQLCipher ships a matching driver. The owner chose Room 3 over 2.8 on 2026-11-01. |
| Background | WorkManager | |
| Crypto | Google Tink (Ed25519 verify, AEAD), Android Keystore | |
| Networking | OkHttp (bundle downloads, DoH) | No other HTTP stacks |
| Serialization | kotlinx.serialization (JSON manifest, protobuf parts) | |
| APK/DEX parsing | dexlib2 (candidate) or a custom minimal parser, in Kotlin or, if admitted, in Rust | Decided in spike S4, which also measures a Rust arm against ADR-0008's admission criteria. Check dexlib2's license against the allowlist. |
| On-device ML | LiteRT (formerly TensorFlow Lite) | Models are delivered in signed bundles |
| QR | CameraX + ML Kit barcode scanning (bundled model) | A `foss` flavor would use ZXing (open decision #3, `docs/00-overview.md`, "Open decisions") |
| Provenance | `c2pa-android` (Kotlin wrapper over the C2PA C API, minSdk 28) | Size impact measured in spike S6 |
| Testing | JUnit, Turbine, MockK, Robolectric, Compose UI test, Macrobenchmark, Jazzer (fuzzing). Planned for Rust: `cargo test`, cargo-llvm-cov, cargo-fuzz, Miri, and differential tests against the Kotlin reference | See `docs/04-quality.md` and `docs/06-native-code.md` ("Gates") |
| Static analysis | Android Lint, detekt, ktlint, CodeQL (Java/Kotlin). Planned for Rust: rustfmt, clippy, cargo-deny, cargo-vet, CodeQL (`rust`) | See `docs/04-quality.md` ("CI (GitHub Actions)") |

## Extensibility points

- **Detectors** implement
  `Detector { suspend fun evaluate(target: ScanTarget, ctx: DetectionContext): List<Signal> }`,
  which lets the AI guard and future detectors plug in without changing
  the orchestrator.
- **Rules and models** are data in the intel bundle, versioned with
  `minEngineVersion`. A bundle carries data only, never native code, WASM
  or other executables (`docs/06-native-code.md`, "Safety rules").
- **Blocklist categories** are declared in the bundle manifest. The UI
  renders whatever categories the installed engine version supports.
