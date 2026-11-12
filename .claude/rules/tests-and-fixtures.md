---
paths:
  - "**/src/test/**"
  - "**/src/androidTest/**"
  - "**/src/jvmTest/**"
  - "testing/**"
  - "native/**/tests/**"
  - "native/fuzz/**"
---

# Rules for tests and fixtures

Test layers, gates, and malware-sample handling are in `docs/04-quality.md`.
Tests and fixtures are benign, deterministic, and never leak private data.
Rust tests and fuzz targets under `native/` (planned, ADR-0008) follow the
same rules.

- **No live malware, ever.** No real malware APKs, DEX files, or
  password-protected sample archives in the repo, its history, or LFS.
  Real-sample evaluation happens in the isolated lab, and only aggregate
  metrics come back into the repo (`docs/04-quality.md`, "Malware sample
  handling").
  - This covers fuzz corpora. Corpora under `native/fuzz/` hold benign
    inputs only, and are committed once they exist. Crash artifacts
    (`native/fuzz/artifacts/`) are never committed; a minimized crash
    input becomes a regression test instead.
- **Fixtures are benign and built from source.**
  - `testing/fixtures/` apps *emulate* risky profiles (permissions,
    components, embedded dummy DEX) and do nothing harmful.
  - They are signed with a key whose alias and file name contain `test`.
- **Deterministic tests.** Inject the clock and dispatchers, use `runTest`
  and Turbine for flows, and avoid real network calls, real sleeps, and
  order-dependent state.
- **Prefer fakes** for engine collaborators. Use MockK at Android
  boundaries only.
- **Naming:** one behavior per test.
  - JVM unit tests (`src/test`) use backtick sentence names, such as
    `` `rejects zip with compression ratio above limit` ``.
  - Instrumented tests (`src/androidTest`) can't, because DEX allows spaces
    in names only from API 30 and minSdk is 29. Use camelCase sentence
    names there, such as `launchShowsAppNameAndHonestStatus`.
- **Parser tests** need malformed-input cases plus a Jazzer fuzz target,
  and a regression fixture for every bug the fuzzer finds.
  - A Rust parser crate needs the same: malformed-input cases, a
    cargo-fuzz target in `native/fuzz/`, and a regression test for every
    bug the fuzzer finds.
- **Rust tests** (planned; `docs/06-native-code.md`, "Gates"):
  - Unit tests live in `#[cfg(test)]` modules or in the crate's `tests/`
    directory, and run on the host (`cargo test --locked --workspace`).
  - The same determinism applies: no real clock, network, or sleeps. Pass
    time budgets and limits in explicitly, and never assert on `HashMap`
    iteration order.
  - Test names are snake_case sentences, such as
    `rejects_zip_with_compression_ratio_above_limit`.
  - Core crates need at least 80% line coverage (`cargo llvm-cov`,
    NFR-MAINT-01).
  - **Fuzzing cadence:** each core crate exposes its fuzz entry as an
    ordinary function, and the cargo-fuzz targets in `native/fuzz/` call
    it. On stable, a `cargo test` target in the crate replays every
    committed corpus file and runs a time-boxed property test (for
    example proptest) through the same function, so the PR smoke run is
    part of `cargo test --locked --workspace`. P0.10 chooses the
    property-test crate. On a schedule, the dated nightly in
    `native/fuzz/rust-toolchain.toml` runs the fuzz targets longer with
    sanitizers, plus Miri on the core crates. The nightly never builds
    anything that ships.
- **Kotlin tests around native code:**
  - JVM unit tests and the fakes in `testing:common` use the Kotlin
    reference implementation, never the JNI binding: an unloaded
    `external fun` throws `UnsatisfiedLinkError` on the JVM. The real
    binding runs only in instrumented tests.
  - **Differential tests** (`docs/06-native-code.md`, "Admission
    criteria", A6) show that the Rust and Kotlin implementations produce
    identical features and verdicts on the fixture and benign corpora.
    Compare ordered output byte for byte, and run them on the x86_64
    emulator and an arm64 device.
  - The Kotlin decoder of the result encoding (in `:parser`'s adapter)
    and the main process's validation of AIDL results from `:parser`
    each have a Jazzer harness.
  - **The fallback test** (planned: the first Rust-backed task)
    is an instrumented test. It kills `:parser` during a native call and
    forces a library load failure, then checks the single Kotlin re-run,
    the logged event code, and the degraded status, which only the load
    failure shows (`.claude/rules/rust-native.md`, **Safety rules**).
- **Instrumented tests** that touch the VPN, the notification listener, or
  package install use the debug-only bundle and fixture apps, and never
  third-party endpoints.
- **Detection-quality gates** (`docs/04-quality.md`, "Detection quality")
  run from feature dumps, never from APK binaries checked into the repo.
- **No privacy leaks.** Assertions for the scam detector and the Shield
  verify that no message text or query log is persisted (inspect the DB in
  tests).
