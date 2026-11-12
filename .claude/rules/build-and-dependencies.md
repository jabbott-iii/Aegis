---
paths:
  - "**/*.gradle.kts"
  - "gradle/**"
  - "build-logic/**"
  - ".github/workflows/**"
  - "native/Cargo.toml"
  - "native/**/Cargo.toml"
  - "native/Cargo.lock"
  - "native/**/Cargo.lock"
  - "native/rust-toolchain.toml"
  - "native/**/rust-toolchain.toml"
  - "native/deny.toml"
  - "native/**/deny.toml"
  - "native/.cargo/**"
  - "native/**/.cargo/**"
  - "native/supply-chain/**"
  - "native/**/supply-chain/**"
---

# Rules for builds, dependencies, and CI

These files decide what goes into the app and which gates it must pass. The
dependency policy is `docs/02-dependency-policy.md`, and the CI gates are in
`docs/04-quality.md` ("CI (GitHub Actions)").

The Rust workspace's manifests, lock file, toolchain pin, Cargo config, and
cargo-deny and cargo-vet files are covered too, and so are the fuzz
workspace's own (`native/fuzz/`). They are planned (ADR-0008, still
*Proposed*): nothing under `native/` exists yet. The crate policy is
`docs/02-dependency-policy.md` ("Rust crates"), and
`.claude/rules/rust-native.md` loads for every file under `native/`.

- **Version catalog only.** Every dependency and plugin is declared in
  `gradle/libs.versions.toml`. Never write inline
  `"group:artifact:version"` strings in module build files.
- **Convention plugins own the settings.** The plugins in `build-logic/` own
  the SDK levels, the Kotlin and Compose settings, lint, detekt, and test
  options. Module build files apply plugins and declare dependencies,
  nothing more.
  - The planned `aegis.android.rust` plugin will own the Cargo build: a
    typed task that works with the configuration cache, takes the pinned
    NDK from `androidComponents.sdkComponents.ndkDirectory`, and caps
    Cargo's jobs (`docs/06-native-code.md`, "Toolchain and build"). It
    sets `RUSTUP_AUTO_INSTALL=0` and fails with a message naming the
    pinned toolchain if it isn't installed, so a Gradle build never
    downloads a toolchain (S8 verifies this).
  - Never add a third-party Rust Gradle plugin.
- **Module dependency rules** (`docs/01-architecture.md`, "Dependency
  rules"):
  - `feature:*` modules never depend on each other.
  - Pure modules never depend on Android libraries.
  - Keep the module-graph check passing.
- **Forbidden dependencies** (NFR-PRIV-02): analytics, ads, attribution,
  and marketing SDKs, and any SDK that makes network calls Aegis doesn't
  control. Crash reporting would need a `docs/privacy.md` update and
  opt-in, so ask first.
- **Before adding a dependency,** prefer platform or AndroidX APIs. Then
  check four things:
  - a license on the allowlist
  - active maintenance
  - transitive size
  - any manifest permissions it merges in
- **Supply chain:** update `gradle/verification-metadata.xml` in the same
  change. Never disable dependency verification or the license check to get
  a build green.
- **Rust crates** (planned; `docs/02-dependency-policy.md`, "Rust
  crates"):
  - **`[workspace.dependencies]` is the catalog.** Declare every crate in
    `native/Cargo.toml` with an exact `=x.y.z` version. Member crates
    write `{ workspace = true }`, never their own version, `git`, or
    `path` source.
  - **`native/Cargo.lock` is the verification metadata.** Commit it,
    update it in the same change, and review its diff like a
    `gradle/verification-metadata.xml` diff. Every cargo command that
    resolves dependencies, in CI and in the Gradle task, runs with
    `--locked` (or `cargo fetch --locked`, then `--frozen`). `cargo fmt`
    takes no `--locked`.
  - **`native/fuzz/` is its own workspace root.** Its crates are pinned
    in the `[workspace.dependencies]` of `native/fuzz/Cargo.toml`, its
    members still write `{ workspace = true }`, and
    `native/fuzz/Cargo.lock` is committed and reviewed the same way.
    cargo-deny and cargo-vet check it with its own configuration. The
    scheduled fuzz job runs `cargo fetch --locked`, then `cargo fuzz run`
    with `CARGO_NET_OFFLINE=true`, so nothing new resolves even if
    cargo-fuzz doesn't pass `--locked` through (P0.10 confirms the
    flags).
  - **crates.io only.** `deny.toml` denies unknown registries and git
    sources.
  - **No config overrides** in `native/` or `spikes/`. A Cargo manifest
    or `.cargo/config.toml` has no `[patch]`, `[replace]`, `[source]`
    replacement, `paths` overrides, `[build] rustc`, `rustdoc`,
    `rustc-wrapper` or `rustc-workspace-wrapper`,
    `[target.<triple>] runner`, registry credential providers
    (`[registry] global-credential-providers`, `[credential-alias]`), or
    `[env]`. Cargo configuration has no top-level `include`, and
    `rust-toolchain.toml` has no `path` key
    (`.claude/rules/rust-native.md`). `[target.<triple>] linker` stays
    allowed, because the Android targets need it. Any change to
    `rust-toolchain.toml`, `.cargo/config.toml`, `deny.toml`, or
    `supply-chain/**` is a review trigger.
  - **Licenses:** crates linked into a shipped `.so` use the same
    allowlist. Build-time-only crates (proc-macros and
    build-dependencies) may also use Unicode-3.0, the owner's decision of
    2026-11-11. cargo-deny enforces both.
    - `native/fuzz/deny.toml` also allows NCSA for fuzz-only crates, such
      as `libfuzzer-sys`, which never reach a shipped `.so` (the owner's
      decision of 2026-11-11).
    - The Rust standard library and the NDK's LLVM runtime linked into a
      `.so` (libunwind and compiler-rt builtins) are a documented
      toolchain exception that cargo-deny can't see (the owner's decision
      of 2026-11-11; `docs/02-dependency-policy.md`, "License
      allowlist"). Their notices go on the open-source licenses screen
      (P7.4).
    - Any other exception needs the owner's approval, per crate, like
      SQLCipher's.
  - **Forbidden crates:** the categories above, plus network, HTTP and
    TLS, crypto and hashing, memory-mapping and code-loading, and
    telemetry crates (`deny.toml` `[bans]`). Never ban a crate that `jni`
    needs, such as `log`, `cesu8`, `combine`, or `thiserror`. A
    crash-reporting crate needs the same `docs/privacy.md` update and
    opt-in, so ask first.
  - **Before adding a crate,** check its license, maintenance, and
    transitive size. Each ABI's `.so` counts toward NFR-SIZE-01.
  - **Audits:** cargo-vet requires `safe-to-deploy` for crates in a
    shipped `.so` and `safe-to-run` for build and dev crates. A new
    exemption needs the owner's approval.
  - **Build-time code:** a new `build.rs` or proc-macro is reviewed. One
    that compiles C or C++ needs the owner's approval. The owner approved
    `libfuzzer-sys`, whose `build.rs` compiles libFuzzer's C++ sources,
    for `native/fuzz/` only (2026-11-11).
- **The Rust toolchain and the NDK are dependencies too.**
  - `native/rust-toolchain.toml` pins an exact stable channel, which
    P0.10 picks.
  - The NDK is pinned exactly in `gradle/libs.versions.toml` and read
    only by the convention plugins (AGP's `ndkVersion`). Aegis sets no NDK
    version today. The proposal is r30 LTS, `30.0.16248370`, and S8
    confirms it.
  - Bump either one deliberately, and review it like a dependency bump.
    Re-check the toolchain license exception by hand on every bump: the
    toolchain's `COPYRIGHT-library` file and the NDK's notices.
  - Host tools (cargo-deny, cargo-vet, cargo-llvm-cov, cargo-fuzz, a
    notices generator) install with
    `cargo install --locked <tool>@<exact version>`, or in CI through a
    SHA-pinned action that verifies checksums. Never `curl … | sh`, and
    never from inside the Gradle build.
  - Dependabot's `cargo` (directories `/native` and `/native/fuzz`) and
    `rust-toolchain` entries arrive with P0.10, not before.
- **Native packaging** (P0.10; `docs/06-native-code.md`, "Toolchain and
  build"). `aegis.android.application` sets these for `app`, never
  `app/build.gradle.kts`, and `aegis.android.rust` owns the Cargo build:
  - `ndk.abiFilters` lists exactly the NFR-COMP-02 ABIs: arm64-v8a,
    armeabi-v7a, and x86_64.
  - Leave `packaging.jniLibs.useLegacyPackaging` unset, and never set
    `android:extractNativeLibs`.
  - Release builds set `ndk.debugSymbolLevel = SYMBOL_TABLE`. Cargo never
    strips: AGP strips and extracts the debug symbols.
- **Signing:** release signing reads from environment or CI secrets only.
  - Never commit keystores, passwords, or key material.
  - `.gitignore` already excludes `*.jks`, `*.keystore`, and
    `local.properties`.
- **CI workflows:**
  - Pin third-party actions by commit SHA.
  - Default `permissions: read-all` (or narrower).
  - Never expose secrets to `pull_request` events from forks.
  - The intel online signing key is used only in the protected release
    environment (ADR-0006).
  - Once `native/` exists, every job that assembles the app, including
    CodeQL's `java-kotlin` build, installs the pinned Rust toolchain, its
    targets, and the NDK. The Rust gates and CodeQL's `rust` language
    (build mode `none`) are added in P0.10 (`docs/06-native-code.md`,
    "Gates"). The 32-bit host-test job also installs a 32-bit libc and
    linker (for example `gcc-multilib`) for `i686-unknown-linux-gnu`.
- **Don't weaken gates.** Never add `-x test`,
  `lint { abortOnError = false }`, detekt baselines, or `@Suppress` to get a
  change through without the user's explicit approval.
  - The same goes for Rust: no `#[allow]` of a denied lint (except the
    documented `#![allow(clippy::print_stdout)]` in a `build.rs`;
    `docs/06-native-code.md`, "Safety rules"), no new `deny.toml`
    exception or advisory ignore, no new cargo-vet exemption, no dropped
    `--locked` on a cargo command that resolves dependencies (`cargo fmt`
    takes none), and no `cargo update` without a reviewed `Cargo.lock`
    diff.
