# 04 — Quality: testing, checks, CI

How we know Aegis works, and keeps working: the test layers, the build
checks every change must pass, how malware samples are handled, the
detection-quality gates, the devices we test on, and CI.

Status: the build checks, the JVM unit tests and the instrumented tests exist.
On 2026-11-01 the full local gate set passed, and instrumented tests passed on
an API 37 emulator; they weren't run on API 29 locally. CI on GitHub passes,
including API 29 and API 37 (see "CI (GitHub Actions)"). Fuzzing, Robolectric,
pipeline, benchmark and detection-quality runs start with the code they test;
each row below says when. No Rust code exists yet: the Rust test layers and
checks below are planned for P0.10, which starts only when a workload's
admission evidence selects Rust (ADR-0008, *Proposed*;
`docs/06-native-code.md`, "Admission criteria").

## Test layers

| Layer | Tools | Scope | Runs | Today |
| :- | :- | :- | :- | :- |
| Unit (JVM) | JUnit, MockK, Turbine, kotlinx-coroutines-test | Engine modules (`engine:*`, `shield:dns`, `ai:guard`, `intel:client` logic), ViewModels | Every PR | In use in the Phase 0 modules; passed locally on 2026-11-01 |
| Robolectric | Robolectric | Android-adapter code paths that don't need real system services | Every PR | Planned: joins with the first Android adapter that needs it |
| Fuzz | Jazzer (JVM fuzzing) | DNS parser, binary-XML parser, DEX parser, ZIP walker, bundle manifest parser, QR payload parser, hidden-text scanner; with Rust-backed parsing (ADR-0008), the JNI adapter's result decoder inside `:parser` and the main process's validation of results from `:parser` | Short run every PR; long run nightly | Planned: Jazzer is wired into `aegis.jvm.engine` with the first parser (Phase 1) |
| Unit (Rust, host) | `cargo test` | Rust core crates (`native/crates/*`), run on the host | Every PR | Planned: starts with P0.10 (ADR-0008) |
| Fuzz (Rust) | cargo-fuzz targets in `native/fuzz/` (dated nightly); a stable `cargo test` smoke target per core crate; Miri | Every Rust parser crate; Miri on the core crates | Stable-toolchain smoke run every PR (corpus replay and a time-boxed property test through the crate's fuzz entry function); a pinned, dated nightly with sanitizers, plus Miri, on a schedule | Planned: starts with P0.10 (ADR-0008) |
| Differential (Kotlin and Rust) | AndroidX Test, through the Kotlin entry point | A Rust-backed workload against its Kotlin reference implementation: identical features and verdicts on the fixture and benign corpora (ADR-0005) | Every PR on the x86_64 emulator; an arm64 device in the device-matrix runs | Planned: with the first admitted workload (`docs/06-native-code.md`, "Admission criteria", A6) |
| Instrumented | AndroidX Test, Compose UI test, UI Automator | VpnService, PackageManager flows, notification listener, permission flows, uninstall prompts | Every PR on an emulator; device matrix nightly or per release | In use in the Phase 0 modules. Passed locally on an API 37 emulator on 2026-11-01, not run on API 29 locally. CI runs API 29 and 37 (`ci.yml`), and both passed on 2026-11-08 (see "CI (GitHub Actions)") |
| Macrobenchmark | Jetpack Macrobenchmark, baseline profiles; Jetpack Microbenchmark for a native kernel | Cold start, scan throughput, dashboard jank; the Kotlin-against-Rust measurements behind a Rust admission, JNI cost included (ADR-0008, A3) | Per release; per admission | Not started; the baseline profile is planned for Phase 7 |
| Battery and network | Battery Historian, `dumpsys batterystats`, packet captures on the test host | Shield cost, wake locks | Per milestone | Not started (the Shield is Phase 3) |
| Pipeline | JUnit on `tools/intel-pipeline` | Source adapters (golden files), validators, signing, and churn gates | Every PR | Planned: starts with the pipeline in Phase 2 |
| Security | MobSF static scan, OWASP MASTG test cases, manual tamper testing (repackaging, hooking) | Aegis itself, including its native libraries once they exist: MobSF findings typical of Rust `.so` files are recorded with a rationale (P7.1) | Per milestone; a full pass before M4 | Not started |

**Coverage targets:** ≥ 80% line coverage in engine modules
(NFR-MAINT-01), and in the Rust core crates once they exist, measured with
cargo-llvm-cov because Kover doesn't see Rust (planned, P0.10). Coverage
isn't gated for UI modules, which instead must have screenshot or semantic
tests for every state.

### Writing tests

The full rules are in `.claude/rules/tests-and-fixtures.md`, which loads
for agents on any test path.

- **Deterministic.** Inject the clock and dispatchers, use `runTest` and
  Turbine for flows, and avoid real network calls, real sleeps, and
  order-dependent state.
- **Fakes first.** Prefer fakes for engine collaborators. Use MockK at
  Android boundaries only.
- **One behavior per test.** JVM tests (`src/test`) use backtick sentence
  names, such as `` `rejects zip with compression ratio above limit` ``.
  Instrumented tests (`src/androidTest`) can't, because DEX allows spaces
  in names only from API 30 and minSdk is 29. Use camelCase sentence names
  there, such as `launchShowsAppNameAndHonestStatus`
  (`docs/03-platforms.md`, "Behavior by API level").
- **Parsers** need malformed-input cases plus a Jazzer fuzz target, and a
  regression fixture for every bug the fuzzer finds.
- **Rust (planned, P0.10).** Core crates have host unit tests
  (`cargo test`), which also run on a 32-bit host target (see "Planned
  Rust checks"). Every Rust parser gets a cargo-fuzz target in
  `native/fuzz/`, with a committed corpus of benign inputs and a
  regression input for every bug the fuzzer finds. The target calls the
  crate's fuzz entry, an ordinary function, which a stable `cargo test`
  target also runs on every PR: it replays the corpus and runs a
  time-boxed property test. A Rust-backed parser is fuzzed on both sides
  of the boundary: its Rust target, plus Jazzer harnesses for the
  adapter's decoder inside `:parser`, which also gets malformed-encoding
  tests, and for the main process's validation of `:parser` results.
  Tests through the Kotlin entry point check that malformed input returns
  `ParseResult.Rejected(reason)`, and that a panic becomes a status code,
  not a crash, and then gets the same single Kotlin re-run as a `:parser`
  death. A workload moved to Rust keeps its Kotlin reference, which also
  ships in release builds as the fallback when native code fails (see
  "Feature test plans"), and gets differential tests against it
  (`docs/06-native-code.md`, "JNI bridge" and "Admission criteria").
- **Instrumented tests** that touch the VPN, the notification listener, or
  package install use the debug-only bundle and fixture apps, and never
  third-party endpoints.
- **No privacy leaks.** Assertions for the scam detector and the Shield
  verify that no message text or query log is persisted (inspect the DB in
  tests).

## Build checks

Every one of these runs in CI on every PR (see "CI (GitHub Actions)") and
can run locally.

| Check | Command | What it enforces | Configured in |
| :- | :- | :- | :- |
| Module graph | `./gradlew checkModuleGraph` | The module dependency rules in `docs/01-architecture.md` ("Dependency rules"), transitive dependencies included. It reads declared dependencies in every configuration and resolves each module's production compile and runtime classpaths (every variant, never test classpaths); each module also gets a `checkResolvedGraph` task | `aegis.root`; `build-logic/…/ModuleGraph.kt`, with unit tests |
| Source rules | `./gradlew checkSourceRules` | In production sources only: no direct logging (`AGENTS.md` rule 8), no hard-coded `Dispatchers.IO`/`Default`/`Main`/`Unconfined`, no `GlobalScope`, no `runBlocking`, no `!!` in engine code. It's a pattern scan over code with comments and strings removed, so it needs no type resolution; indirect routes such as reflection still need review | `aegis.root`; `build-logic/…/SourceRules.kt` |
| Build-logic tests | `./gradlew :build-logic:convention:test` | Unit tests for the two checks above | `build-logic/convention` |
| Android Lint | `./gradlew lint` | Fails on errors. The convention plugin promotes the TLS, Network Security Config (user CAs, insecure base config), exported-component, WebView, dynamic-code-loading, and world-readable-file checks to errors | The Android convention plugins (`AndroidConventions.kt`) |
| detekt | `./gradlew detekt` | Complexity and code smells; it also bans the `android.util.Log` import. CI's plain `detekt` has no type resolution, so rules that need it don't run: under AGP 9, detekt 1.23 has no Android variant tasks. `checkSourceRules` covers the critical ones | `config/detekt/detekt.yml`; `QualityConventions.kt` |
| ktlint | `./gradlew ktlintCheck` (`./gradlew ktlintFormat` fixes formatting) | ktlint's `ktlint_official` code style, a stricter superset of the Kotlin coding conventions | `.editorconfig`; `QualityConventions.kt` |
| Coverage | `./gradlew koverVerify` | ≥ 80% line coverage on `aegis.jvm.engine` modules (NFR-MAINT-01) | `aegis.jvm.engine` |
| License allowlist | `./gradlew licensee` | Shipped dependencies are Apache-2.0, MIT, BSD-2-Clause, or BSD-3-Clause, plus one pinned exception for `net.zetetic:sqlcipher-android` (`docs/02-dependency-policy.md`, "License allowlist") | `QualityConventions.kt` |
| Dependency verification | Every Gradle run | Strict SHA-256 verification against `gradle/verification-metadata.xml` (NFR-SEC-07). Regenerate it after any dependency change and review the diff (`docs/02-dependency-policy.md`, "Dependency verification") | `gradle/verification-metadata.xml` |
| Hook self-tests | `python3 .claude/hooks/test_hooks.py` | The Claude Code hooks (`CLAUDE.md`, "Claude Code specifics") | `.claude/hooks/` |

Run them all locally (these match the CI gates):

```bash
./gradlew checkModuleGraph checkSourceRules   # module rules + source rules
./gradlew :build-logic:convention:test         # tests for those checks
./gradlew assembleDebug assembleRelease
./gradlew test koverVerify            # unit tests + the ≥ 80% engine coverage gate
./gradlew lint detekt ktlintCheck
./gradlew licensee                    # dependency license allowlist
./gradlew :<module>:test              # one module
./gradlew connectedDebugAndroidTest   # needs an emulator or device
python3 .claude/hooks/test_hooks.py   # Claude Code hook self-tests
```

The toolchain these need (JDK 21 for the daemon, the API 37 SDK platform)
is in `docs/03-platforms.md` ("Toolchain").

- **Every module plugin applies detekt, ktlint, and licensee.** These gates
  are not configurable per module: never add baselines, suppressions, or
  `ignoreFailures` in `QualityConventions.kt`.
- **Don't weaken gates.** Never add `-x test`,
  `lint { abortOnError = false }`, detekt baselines, or `@Suppress` to get
  a change through, and never disable dependency verification or the
  license check to get a build green, without the user's explicit approval
  (`.claude/rules/build-and-dependencies.md`). The same holds for the
  planned Rust checks: no `#[allow]` or `#![allow]` of a denied lint, no
  new cargo-deny exception or cargo-vet exemption without the owner's
  approval, no cargo-deny `ignore` without a reason, no dropped `--locked`,
  and no `cargo update` without review (`.claude/rules/rust-native.md`).
  The one documented exception: each `build.rs` carries a file-level
  `#![allow(clippy::print_stdout)]` with a comment saying why, because
  `println!` is Cargo's only channel for `cargo:` instructions.
- **Coverage outside the pure modules is open.** `aegis.jvm.engine` gives
  the six pure modules explicit API mode and the Kover gate.
  `engine:scanner`, `engine:ml`, `intel:client`, and a non-pure `ai:guard`
  would get neither. Open decision #8 (`docs/00-overview.md`, "Open
  decisions") chooses between an engine convention plugin for those
  modules and narrowing NFR-MAINT-01 to the pure modules, before the first
  of them is created. It also covers the Kotlin side of a Rust bridge,
  which lives in the Android adapter module that hosts the process
  (`docs/06-native-code.md`, "Layout"). Rust core crates have their own
  planned gate (cargo-llvm-cov, see "Planned Rust checks").
- **detekt follow-up:** move to detekt 2.x once it is stable, then re-check
  the JDK 21 constraint (ADR-0007).

### Planned Rust checks

None of these runs yet. They start with P0.10 (`docs/roadmap.md`), which
waits on spike S8 and starts only when a workload's admission evidence
selects Rust (ADR-0008, *Proposed*). Once `native/` exists, they run in CI
on every PR, except the dated-nightly fuzz and Miri runs, which run on a
schedule. `docs/06-native-code.md` ("Gates") has the same list. Every cargo
command runs with `--locked` (`docs/02-dependency-policy.md`, "Rust
crates"), and the scheduled fuzz run also runs offline (the "Fuzz and Miri"
row).

| Check | Command | What it enforces | Configured in |
| :- | :- | :- | :- |
| Format | `cargo fmt --all --check` | rustfmt style, `style_edition = "2024"` | `native/rustfmt.toml` |
| Lints | `cargo clippy --locked --workspace --all-targets -- -D warnings` | `unsafe_code = "forbid"` outside the bridge crates; the denied clippy lints (`unwrap_used`, `expect_used`, `panic`, `todo`, `unimplemented`, `dbg_macro`, `print_stdout`, `print_stderr`, `mem_forget`; also `indexing_slicing` and `arithmetic_side_effects` in parser crates, and `as_conversions` in parser and bridge crates); the bridge crates' `unsafe` lints; disallowed methods and types (`docs/06-native-code.md`, "Safety rules"). The Rust counterpart of `checkSourceRules` | `[workspace.lints]` in `native/Cargo.toml`, the bridge crates' own lint tables, `native/clippy.toml` |
| Host tests | `cargo test --locked --workspace` | The core crates' unit tests, on the host | `native/Cargo.toml` |
| 32-bit host tests | `cargo test --locked --workspace --exclude <each bridge crate> --target i686-unknown-linux-gnu` | The core crates' tests with a 32-bit `usize`, as on armeabi-v7a, which no device class in the matrix runs ("Device matrix") | `native/rust-toolchain.toml`, whose targets include `i686-unknown-linux-gnu` (added by P0.10); the CI command line, on a runner with a 32-bit libc and linker installed (for example `gcc-multilib`). Optional locally (`CONTRIBUTING.md`) |
| Coverage | `cargo llvm-cov --locked --workspace --exclude <each bridge crate> --fail-under-lines 80` | ≥ 80% line coverage for the core crates (NFR-MAINT-01). Bridge crates run only through JNI, so the instrumented and differential tests cover them | The CI command line |
| Licenses, bans, advisories, sources | `cargo deny --locked check`, plus a `cargo tree` check that no crate with a license exception is linked into a shipped `.so` | Crates linked into a shipped `.so` use the existing allowlist; build-only crates (proc-macros, build-dependencies) may also use Unicode-3.0, through per-crate exceptions (the owner's decision of 2026-11-11). RustSec advisories and yanked crates are denied. Network, HTTP, TLS, crypto, hashing, memory-mapping, code-loading and telemetry crates are banned. crates.io is the only source. cargo-deny can't see the Rust standard library or the NDK's LLVM runtime linked into a `.so`: they are a documented toolchain exception (decided by the owner on 2026-11-11), re-checked by hand on every Rust or NDK bump (`docs/02-dependency-policy.md`, "License allowlist") | `native/deny.toml`; `native/fuzz/deny.toml` for the fuzz workspace |
| Audits | `cargo vet --locked` | Audits imported from Google, Mozilla and the Bytecode Alliance: `safe-to-deploy` for crates in a shipped `.so`, `safe-to-run` for build and dev crates. New exemptions need the owner's approval | `native/supply-chain/`; the fuzz workspace's own configuration |
| Fuzz smoke (stable) | `cargo test --locked --workspace`: in each core crate, a test target that replays every committed corpus file and runs a time-boxed property test (for example proptest; P0.10 chooses the crate) through the crate's fuzz entry function | No corpus input, and nothing found in the short pass, crashes the entry function. Every PR | The core crates' tests in the `native/` workspace (stable toolchain); the corpora in `native/fuzz/` |
| Fuzz and Miri (dated nightly) | `cargo +nightly-YYYY-MM-DD fetch --locked --manifest-path fuzz/Cargo.toml`, then `cargo +nightly-YYYY-MM-DD fuzz run <target>` with sanitizers and `CARGO_NET_OFFLINE=true` (P0.10 confirms the flags); `cargo +nightly-YYYY-MM-DD miri test --locked` on the core crates | Longer fuzzing, and Miri's undefined-behavior checks on the core crates. On a schedule; the dated nightly never builds anything that ships (ADR-0008). The fuzz run is offline, so nothing new resolves even if cargo-fuzz doesn't pass `--locked` through | `native/fuzz/rust-toolchain.toml` (the fuzz targets' dated nightly); the CI command line (Miri) |
| Native packaging | An ELF check of every packaged `.so`; `zipalign -c -P 16 -v 4` on the APK | Every packaged `.so`: 16 KB LOAD alignment; the RELRO rule (no `GNU_RELRO`, a 16 KB-aligned RELRO end, or RELRO filling the rest of its LOAD segment); a build ID. Aegis's own libraries only: a SONAME, and no exported dynamic symbol except `JNI_OnLoad`. Those two checks skip third-party libraries: DataStore's `libdatastore_shared_counter.so` has no SONAME, and SQLCipher's `libsqlcipher.so` exports about 488 symbols. The three third-party libraries that ship today (those two and `libandroidx.graphics.path.so`) pass the every-`.so` checks on all four ABIs they ship (checked with readelf on the release APK on 2026-11-11) | CI (planned) |
| Device | `./gradlew connectedDebugAndroidTest` | The instrumented smoke tests on API 29 and API 37 emulators, plus a 16 KB page-size emulator image (API 35 or later) | `ci.yml` (planned matrix entry) |
| CodeQL | `rust` (build mode `none`) in `codeql.yml` | CodeQL's Rust queries. Rust support has been GA since CodeQL CLI 2.23.3 (2025-10-14) | `codeql.yml` (planned) |
| Kotlin boundary | Jazzer harnesses on the adapter's decoder inside `:parser` and on the main process's validation of `:parser` results; malformed-encoding tests for the decoder; the differential tests | The main process rejects a bad result from `:parser` (counts, lengths, enum ranges, evidence over 256 Unicode scalar values or 1,024 UTF-8 bytes) before using it; the decoder returns `ParseResult.Rejected` on a bad encoding; Rust and Kotlin agree (`docs/06-native-code.md`, "Admission criteria", A6) | The adapter module that hosts the decoder and the main-process module that validates `:parser` results, both of which need Jazzer wired in (planned only for `aegis.jvm.engine` modules) |

Once `native/` exists, run the cargo checks from `native/`:

```bash
cargo fmt --all --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace
cargo test --locked --workspace --exclude <each bridge crate> --target i686-unknown-linux-gnu
cargo llvm-cov --locked --workspace --exclude <each bridge crate> --fail-under-lines 80
cargo deny --locked check
cargo deny --locked --manifest-path fuzz/Cargo.toml check
cargo vet --locked
cargo vet --locked --manifest-path fuzz/Cargo.toml
```

- **The 32-bit host tests are optional locally.** They need a 32-bit libc
  and linker (for example `gcc-multilib`), which CI installs
  (`CONTRIBUTING.md`). Report them as *not run* when skipped.
- **The fuzz workspace** (`native/fuzz/`) has its own `Cargo.lock`,
  `deny.toml` and cargo-vet configuration, so cargo-deny and cargo-vet
  also check it, with `--manifest-path fuzz/Cargo.toml`. Its `deny.toml`
  also allows NCSA for fuzz-only crates. `libfuzzer-sys`, licensed
  `(MIT OR Apache-2.0) AND NCSA`, whose `build.rs` compiles libFuzzer's
  C++ sources, is allowed in `native/fuzz/` only and is never linked into
  a shipped `.so` (decided by the owner on 2026-11-11).
- **Host tools** (cargo-deny, cargo-vet, cargo-llvm-cov, cargo-fuzz) are
  installed with `cargo install --locked <tool>@<exact version>`, never
  with `curl … | sh` (`docs/06-native-code.md`, "Toolchain and build").
- **Memory on the owner's machine:** the planned `aegis.android.rust`
  task caps Cargo's jobs (`CARGO_BUILD_JOBS`) and builds one ABI at a
  time, so a native build fits beside Gradle and the emulator on a 15 GB
  machine. Cap `CARGO_BUILD_JOBS` for manual cargo runs too.
- **HWASan** runs need a debuggable variant, an arm64 Android 14+ device,
  and a nightly Rust toolchain (`-Zsanitizer=hwaddress`), which the
  dated-nightly exception (fuzz and Miri only) doesn't cover. The hooks
  block `debuggable` in production manifests, so a sanitizer variant
  needs the owner's approval and an extension of that exception (see "Not
  in CI yet").

## Malware sample handling

- **Live malware is never committed to this repository**, not in tests,
  fixtures, or LFS, and never in its history (`AGENTS.md` rule 12). Never
  download samples into this working tree. No real malware APKs, DEX
  files, or password-protected sample archives.
- **Repository fixtures are benign APKs built from source.** They live
  under `testing/fixtures/`, which doesn't exist yet. They *emulate* risky
  profiles: they request the banking-trojan permission set, declare
  accessibility or admin components, embed a dummy DEX in assets, and so
  on. They do nothing harmful.
  - They are signed with a test key clearly named as a test key: its alias
    and file name contain `test`.
  - Fixture APKs need their own convention plugin, with their own
    application IDs and a test-named key; `aegis.android.application` is
    only for `:app`.
  - Their manifests deliberately declare risky permissions and components.
    Never copy a fixture manifest into a production module
    (`.claude/rules/android-manifest-and-permissions.md`).
- **Real-sample evaluation runs in an isolated lab environment** outside
  this repo: an air-gapped or network-isolated emulator, or dedicated
  devices on a quarantined network. Samples are stored encrypted and
  accessed under each source's terms (`docs/data-sources.md`). Only
  aggregate metrics come back into the repo.
- **The AMTSO feature-settings checks** for Android are the end-to-end
  smoke test for detection features, after checking their participation
  terms.
- **Never upload samples from user devices.** Aegis has no sample-upload
  feature in 1.0.
- **Detection-quality gates run from feature dumps,** never from APK
  binaries checked into the repo.
- **Fuzz corpora hold only benign inputs.** That includes the planned
  Rust corpora in `native/fuzz/`, which are committed once they exist.
  `native/fuzz/artifacts/` is ignored: a crash input enters the repo only
  as a deliberate regression input.
- The `pre_tool_guard.py` hook blocks malware downloads for agents
  (`CLAUDE.md`, "Claude Code specifics").

## Detection quality

| Metric | Definition | 1.0 gate |
| :- | :- | :- |
| **Benign FP (Malicious)** | Benign corpus apps receiving a *Malicious* verdict | **0** |
| **Benign FP (Suspicious)** | Benign corpus apps receiving *Suspicious* | ≤ 0.5% |
| **Known-family TPR** | Lab malware set (families with IOCs) detected as *Malicious* or *Stalkerware* | ≥ 98% |
| **Novel-variant TPR** | Held-out recent samples not in the IOC set, detected as *Suspicious* or worse | Tracked and reported per release; target set after the first baseline |
| **Stalkerware coverage** | Stalkerware-indicators samples detected | ≥ 95% of samples whose IOCs ship in the bundle |
| **Unscannable rate** | Benign corpus apps hitting parser limits | ≤ 0.2% |

**Benign corpus:** the most-installed apps from major categories,
installed on lab devices (their metadata and features extracted on the
device, with no APK redistribution), plus system apps from at least three
OEM images. Refresh it every quarter.

Every change to rules, the model, or IOCs runs the corpus in CI against
the pipeline's feature dumps. A release is blocked when it regresses a
gate. None of this runs yet: the scanner (Phase 1), the pipeline (Phase 2)
and the classifier (Phase 6) don't exist.

How the gates are used elsewhere:

- Heuristic rule thresholds are tuned against the benign corpus, and the
  ML threshold is the one that reaches a false-positive rate of 0.1% or
  lower on it, with the TPR at that threshold reported
  (`docs/features/malware-detection.md`, "Detection pipeline").
- ML alone yields at most *Suspicious* (`AGENTS.md` rule 4;
  `docs/features/malware-detection.md`, "Verdict aggregation").
- `detection-quality-reviewer` reviews rule, model, IOC, and verdict
  changes, including these corpus gates (see "Review checklist").
- A Rust-backed feature extractor (planned, ADR-0008) replaces its Kotlin
  reference only when both produce identical features and verdicts on the
  fixture and benign corpora, on the x86_64 emulator and an arm64 device
  (`docs/06-native-code.md`, "Admission criteria", A6).

### Adversarial evaluation

Before each model release, in the lab:

- **Obfuscation and repackaging variants** of known samples: renamed
  packages, re-signed APKs, string encryption, packers.
- **LLM-assisted mutation:** variants of known samples rewritten with an
  LLM to preserve behavior while changing code shape. This tests reliance
  on brittle features.
- **Feature-space attacks:** adding benign permissions and components to
  shift the score.
- **Report the TPR under each transformation.** A model ships only if it
  is no worse than the current model on every transformation.

## Feature test plans

| Feature | Key tests |
| :- | :- |
| Shield | 24-hour soak per matrix device. Category NXDOMAIN tests. TCP DNS fallback. Fail-open fault injection. Coexistence states: other VPN, Private DNS strict, Always-on. Process-death recovery. |
| AI Crawler Shield | A debug bundle with a test-only prefix and a fast-failure assertion. Route-cap degradation. Overrides. The S3 inbound procedure (`docs/features/ai-crawler-shield.md`, "Inbound traffic: spike S3"). The copy checklist. |
| Scanner | Fixture verdict matrix. Zip-bomb and malformed DEX corpus. Install-to-verdict latency. Trust pinning after a certificate change. Once parsing is Rust-backed (ADR-0008): when `:parser` dies during a native call, or `libaegis_parser.so` fails to load, the file is re-run once with the Kotlin reference in a fresh `:parser`, and the main process doesn't crash. A caught Rust panic (`:parser` survives, and the bridge returns a status code) gets the same single re-run, and maps to a `RejectReason` only if the re-run also fails. Only a load failure, after which every file takes the Kotlin path, shows degraded protection on the dashboard, and it is logged once as an event code; a one-off `:parser` death whose Kotlin re-run succeeds isn't degraded protection. A native failure adds no signal of its own: if the Kotlin re-run also fails, the file is *Unscannable* and the existing verdict rules apply unchanged, including the rule that makes an *Unscannable* sideloaded app *Suspicious*. A planned instrumented test (in the first Rust-backed task) kills `:parser` during a native call and forces a library load failure, then checks the single Kotlin re-run, the logged event code, and the degraded status. |
| Intel client | Tampered signature, wrong key ID, rollback attempt, expired bundle, partial download, power loss during swap (instrumented with process kill). |
| AI-1 impersonation | Lookalike fixtures. Official package signed with a test key. Confusable-character folding cases. |
| AI-3 agent guard | Enable a fixture accessibility service and notification listener, then assert the alert. Assert suppression for `isAccessibilityTool` apps. |
| AI-4 scam detector | A labeled message corpus covering scam and benign messages, multilingual later. Precision and recall per release. Verify that no text is persisted (DB inspection test). |
| AI-5 hidden text | Unicode tag, zero-width, and bidi fixtures, and a fuzzed text input. |
| Stalkerware flow | Notification copy assertions. The uninstall action is reachable only through the safety screen. |

Each feature spec's acceptance criteria (`docs/features/*.md`) say what
these tests must show.

## Device matrix

| Device class | Examples | OS |
| :- | :- | :- |
| Reference mid-range (performance budgets) | A recent mid-range Pixel or Samsung A-series | Android 16 or 17 |
| Low-end | 3–4 GB RAM device | Android 13+ |
| Aggressive OEM battery management | Xiaomi (HyperOS), Samsung (One UI) | Latest available |
| Emulators | API 29, 31, 34, 36, 37 (x86_64); a 16 KB page-size image, API 35 or later (planned with P0.10) | — |
| Network variants | Wi-Fi IPv4 only, Wi-Fi dual stack, carrier IPv6-only with 464XLAT, captive portal (lab) | — |

- The performance budgets in `docs/requirements.md` ("Non-functional
  requirements") are targets measured on the reference mid-range device.
  So is the admission evidence for Rust, with a non-debuggable R8 build
  (`docs/06-native-code.md`, "Admission criteria").
- CI runs only the API 29 and API 37 emulators, and both passed on `main`
  on 2026-11-08 (see "CI (GitHub Actions)"). The other emulator levels and
  the physical devices are for the nightly or per-release device-matrix
  runs, which don't exist yet.
- **Native code per ABI:** the x86_64 emulators run only x86_64 native
  libraries, so arm64-v8a native code needs a physical device; the
  planned Kotlin and Rust differential tests run on both. No device class
  in the matrix runs armeabi-v7a, although NFR-COMP-02 lists that ABI, so
  the planned 32-bit host tests cover the core crates' 32-bit `usize`
  ("Planned Rust checks").
- Spike S3 runs on Pixel, Samsung, and Xiaomi with Android 13, 15, and 17
  (`docs/03-platforms.md`, "OEM behavior").

## CI (GitHub Actions)

**Status: green on GitHub.** CI on `main` passed on 2026-11-08, all four
jobs, and CodeQL passes. The first runs failed dependency verification,
because the metadata was written from a warm Gradle cache; it was
regenerated from an empty Gradle home (`docs/02-dependency-policy.md`,
"Dependency verification"). That meets M0's "clean CI run on `main`"
(`docs/roadmap.md`, P0.3).

These gates run on every PR. The owner makes them required checks on
`main` in branch protection; that isn't on yet (checked 2026-11-11). Items
4, 6 and 12 start once their first code lands.

1. `./gradlew assembleDebug assembleRelease`. The release build uses a
   throwaway CI key and is never published.
2. `./gradlew test koverVerify`: unit tests, plus the ≥ 80% line-coverage
   gate on engine modules. Robolectric tests join with the first Android
   adapter that needs them.
3. `./gradlew lint detekt ktlintCheck` (see "Build checks").
4. Short fuzz runs (Jazzer, time-boxed). *Planned: starts with the first
   parser.*
5. Instrumented smoke tests on emulators: API 29 and API 37.
6. `tools/intel-pipeline` tests. *Planned: start with the pipeline in
   Phase 2.*
7. Gradle **dependency verification** (`gradle/verification-metadata.xml`),
   which applies to every Gradle run.
8. **License allowlist** check for dependencies: `./gradlew licensee`
   (Cash App's licensee, with the allowlist in `QualityConventions.kt`).
9. CodeQL analysis for Java and Kotlin. *Rust (`rust`, build mode `none`)
   joins with P0.10.*
10. `./gradlew checkModuleGraph checkSourceRules`: module dependency rules,
    including transitive dependencies, plus the source rules for logging,
    dispatchers, `GlobalScope`, `runBlocking`, and engine `!!`.
11. `./gradlew :build-logic:convention:test` (tests for those checks) and
    `python3 .claude/hooks/test_hooks.py`.
12. The Rust checks (see "Planned Rust checks"): the cargo gates, the
    stable fuzz smoke run, the native packaging checks, and the 16 KB
    page-size emulator image. *Planned: start with P0.10.*

### `ci.yml`

On every push to `main` and every pull request. Top-level permissions are
`contents: read`. Runs share a concurrency group per ref, and a newer push
to a pull request cancels its older run. The workflow uses no secrets.

- **`build`** ("Build, unit tests, and static checks"; `ubuntu-latest`,
  45 min):
  1. Check out with `persist-credentials: false`.
  2. Install Temurin JDK 21 (`actions/setup-java`).
  3. Set up Gradle (`gradle/actions/setup-gradle`), which also validates
     `gradle-wrapper.jar` against Gradle's published checksums.
  4. Create a throwaway release signing key: a PKCS12 keystore in
     `$RUNNER_TEMP` with a random, masked password, valid for one day,
     exported as the `AEGIS_SIGNING_*` variables. The release build must
     be signed to install, but this key is generated per run and never
     published (`docs/05-release.md`, "Signing and secrets").
  5. `./gradlew checkModuleGraph checkSourceRules`.
  6. `./gradlew :build-logic:convention:test`.
  7. `./gradlew assembleDebug assembleRelease`.
  8. `./gradlew test koverVerify`.
  9. `./gradlew lint detekt ktlintCheck`.
  10. `./gradlew licensee`.
  11. Always upload `**/build/reports/` as the `reports` artifact, kept 14
      days.
- **`hooks`** ("Claude Code hook self-tests"; `ubuntu-latest`, 5 min):
  check out, then `python3 .claude/hooks/test_hooks.py`.
- **`instrumented`** ("Instrumented smoke tests (API N)"; `ubuntu-latest`,
  60 min), a matrix over API `29` (minSdk) and `37.0` (compileSdk; API 37
  images are published as `android-37.0`), with `fail-fast: false`:
  1. Check out, install JDK 21, and set up Gradle as above.
  2. Enable KVM.
  3. Run `./gradlew connectedDebugAndroidTest` in an emulator
     (`reactivecircus/android-emulator-runner`; `google_apis`, `x86_64`,
     animations disabled).
  4. Always upload `**/build/reports/androidTests/` as
     `instrumented-reports-api-<level>`, kept 14 days.

### `codeql.yml`

CodeQL analysis for Java and Kotlin, on every push to `main`, every pull
request, and weekly (Mondays at 04:23 UTC). Top-level permissions are
`contents: read`; the analysis job adds `security-events: write`.

- Gradle's cache is read-only here.
- CodeQL has to watch the compiler run, so the build runs with
  `--no-daemon --no-build-cache --no-configuration-cache` and
  `-Pkotlin.compiler.execution.strategy=in-process`.
- It builds `assembleDebug classes`: `classes` compiles the pure JVM
  modules that `:app` doesn't depend on.
- CodeQL runs only in CI, never locally.
- Once `native/` exists (P0.10), `assembleDebug` also builds the Rust
  libraries. This job, like every job that assembles the app, then
  installs the pinned Rust toolchain, its Android targets and the NDK.

### Workflow hardening

- **Pin third-party actions by commit SHA**, with the version in a
  comment.
- **Set the default `GITHUB_TOKEN` permissions to read-only.**
- **Never expose secrets to workflows triggered by forks.** Fork PRs never
  get any. The intel online signing key is used only in the protected
  release environment (ADR-0006).
- **Check out without persisting credentials** (`persist-credentials:
  false`).
- **Install Rust tools pinned** (planned, P0.10): a SHA-pinned action that
  verifies checksums, or `cargo install --locked <tool>@<exact version>`.
  Never `curl … | sh`.

### Not in CI yet

- Robolectric tests, with the first Android adapter that needs them.
- Short fuzz runs, with the first parser. The long nightly fuzz run and the
  nightly device-matrix run need a nightly workflow, which doesn't exist
  yet.
- Pipeline tests, with `tools/intel-pipeline`.
- The detection-quality corpus run, with the scanner and the pipeline.
- The Rust jobs, with P0.10 (see "Planned Rust checks"):
  - a cargo job on every PR: `cargo fmt`, `cargo clippy`, `cargo test`
    (also on a 32-bit host target, with a 32-bit libc and linker such as
    `gcc-multilib` installed), `cargo llvm-cov`, `cargo deny` and
    `cargo vet` (on both workspaces, plus the license-exception check),
    and the stable fuzz smoke run;
  - the native packaging checks on every packaged `.so`, and
    `zipalign -c -P 16 -v 4` on the APK;
  - the instrumented smoke tests on a 16 KB page-size emulator image
    (API 35 or later), next to API 29 and API 37;
  - `rust` (build mode `none`) in `codeql.yml`;
  - the pinned Rust toolchain, its targets and the NDK in every job that
    assembles the app, CodeQL's `java-kotlin` build included.
- The scheduled Rust fuzz runs with sanitizers, and Miri on the core
  crates, on a pinned, dated nightly toolchain that never builds anything
  that ships (ADR-0008). Like the long Jazzer run, they need a scheduled
  workflow.
- HWASan runs. They need a debuggable variant, an arm64 Android 14+
  device and a nightly Rust toolchain. The hooks block `debuggable` in
  production manifests, and the dated-nightly exception covers only fuzz
  and Miri, so a sanitizer variant needs the owner's approval and an
  extension of that exception (`docs/roadmap.md`, "Backlog").

Dependabot (`.github/dependabot.yml`) opens update PRs. They fail until
someone regenerates the verification metadata in the same PR, which is
intended (ADR-0007; `docs/02-dependency-policy.md`, "Dependency
verification"). P0.10 adds the `cargo` (directories `/native` and
`/native/fuzz`) and `rust-toolchain` ecosystems, each with a cooldown
(`docs/02-dependency-policy.md`, "Updates").

## Review checklist

Use this before finishing any change. Agents run it as `/pre-pr-check`.
It never commits: changes stay uncommitted for the user to review.

**Gates:**

- [ ] Did every gate the build defines run, with its actual result
      recorded? A gate the build doesn't define yet is marked *not
      available yet*, and no pass is reported that wasn't seen.
- [ ] Did the module-specific tests for the touched modules run
      (`./gradlew :<module>:test`)?
- [ ] Instrumented tests (`connectedDebugAndroidTest`): run if a device or
      emulator is attached (`adb devices`), otherwise listed as *not run*?
      CI is configured to run them on API 29 and API 37 emulators.
- [ ] CodeQL listed as *not run locally*? Jazzer fuzz runs (CI item 4),
      `tools/intel-pipeline` tests (CI item 6), and the Rust checks (CI
      item 12) listed as *not available yet* until the build defines them?
- [ ] If anything under `native/` changed (once P0.10 creates it): did the
      cargo gates in "Planned Rust checks" run from `native/`, with
      `--locked`, and did `./gradlew assembleDebug assembleRelease`
      rebuild the libraries? The scheduled nightly fuzz and Miri runs
      listed as *CI only*, and the 32-bit host tests as *not run* if
      skipped locally?
- [ ] If a crate changed: does the `native/Cargo.lock` (or
      `native/fuzz/Cargo.lock`) diff add only the expected crates, with
      exact `=x.y.z` pins in `[workspace.dependencies]`, and did
      `cargo deny --locked check` and `cargo vet --locked` pass for that
      workspace (`docs/02-dependency-policy.md`, "Rust crates")? Does a
      new `build.rs` or proc-macro have a review, and one that compiles C
      or C++ the owner's approval?
- [ ] If the Rust toolchain or the NDK pin changed: were the toolchain's
      `COPYRIGHT-library` file and the NDK's notices re-checked by hand,
      since cargo-deny can't see the standard library or the NDK's LLVM
      runtime (`docs/02-dependency-policy.md`, "License allowlist")?
- [ ] If a dependency or plugin changed: was
      `gradle/verification-metadata.xml` regenerated, and does its diff add
      only the expected components? Were the test-platform artifacts
      recorded by running `connectedDebugAndroidTest` with a device
      attached?
- [ ] If AGP changed: were the `osx` and `windows` `aapt2` jars for the new
      version added by hand, with hashes checked against Google Maven? A
      Linux run records only the `linux` jar, so CI stays green while
      macOS and Windows builds fail verification.

**Docs in sync:**

- [ ] Does every behavior change map to a requirement or spike ID, and
      does the spec reflect it?
- [ ] Does a new or changed permission or exported component appear in
      `docs/permissions-and-policy.md` (`/add-permission`)?
- [ ] Does a new stored, retained, or transmitted data item appear in
      `docs/privacy.md`?
- [ ] Are the `docs/threat-model.md` "B4. Review triggers" handled: a new
      parser, network destination, data source, exported component,
      permission, or verdict-precedence change? For Rust: a new `unsafe`
      block, function, impl or trait, a new JNI bridge entry point, a new
      crate, a new `build.rs` or proc-macro, Rust outside `:parser`, or
      any change to `rust-toolchain.toml`, `.cargo/config.toml`,
      `deny.toml` or `supply-chain/**`?
- [ ] For a workload moved to Rust: is the admission evidence (A1–A6,
      measured on the reference mid-range device, JNI cost included)
      recorded in the roadmap task's `Note:` lines and the PR description
      (`docs/06-native-code.md`, "Admission criteria")? Does Rust in the
      main process or in `:shield` have its own ADR?
- [ ] Does a new external data source appear in `docs/data-sources.md`
      with verified terms?
- [ ] Do significant decisions have an ADR in `docs/decisions.md`
      (`/record-decision`)?
- [ ] Do user-facing strings follow `.claude/rules/ui-and-copy.md`, and
      does AI Crawler Shield copy pass its copy review checklist
      (FR-ACS-08)?

**Review agents** (delegate by what changed; fix each finding, or explain
why it doesn't apply):

- [ ] `security-reviewer`: always, for code changes in `engine/`,
      `shield/`, `intel/`, `core/security/`, `ai/guard/`, `native/`,
      manifests, or IPC. For Rust it checks `unsafe` and the FFI boundary:
      `unsafe` only in bridge crates, a `// SAFETY:` comment on every
      block, `catch_unwind` at every JNI entry, sizes checked before
      allocating, and no input data in panic text
      (`docs/06-native-code.md`, "Safety rules" and "JNI bridge").
- [ ] `policy-privacy-reviewer`: manifests, permissions, data flows,
      strings, or `docs/data-sources.md`; for native code, logging and
      panic text, 16 KB page support, the executable-code policy, and the
      notices for Rust crates, the Rust standard library and the NDK's
      LLVM runtime.
- [ ] `detection-quality-reviewer`: rules, IOCs, models, verdict logic, or
      intel pipeline output; and Kotlin and Rust parity and determinism
      for a Rust-backed workload that affects detection.

**Report** (nothing committed, staged, or pushed):

- [ ] A summary of the changes and the files affected.
- [ ] The validation performed, with results.
- [ ] The checks not run, and why.
- [ ] Assumptions, open issues, and residual risks.
- [ ] A suggested Conventional Commit message (`type(scope): summary`, with
      a short body that references the requirement IDs).

The definition of done for a roadmap task is in `AGENTS.md` ("Definition
of done for a roadmap task").
