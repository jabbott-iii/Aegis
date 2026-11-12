---
paths:
  - "native/**"
  - "spikes/**/*.rs"
  - "spikes/**/Cargo.toml"
  - "spikes/**/Cargo.lock"
  - "spikes/**/rust-toolchain.toml"
  - "spikes/**/.cargo/**"
---

# Rules for Rust native code

Rust is allowed only for measured, resource-intensive work (ADR-0008, still
*Proposed*). Nothing under `native/` exists yet. P0.10 creates the
workspace, the `aegis.android.rust` convention plugin, and the gates, and it
starts only when a workload is admitted. The full rules are in
`docs/06-native-code.md`, and the crate rules are in
`docs/02-dependency-policy.md` ("Rust crates").

This rule also loads for Rust and Cargo files under `spikes/`, such as S4's
Rust arm. The hooks check them as they check `native/`, and the ban on
config overrides (**Supply chain** below) covers both.

- **Admission first.** Kotlin stays the default. Before you write Rust for
  a workload, check that all of A1–A6 hold (`docs/06-native-code.md`,
  "Admission criteria") and that the evidence is in the roadmap task's
  `Note:` lines and the PR description. If any of them is missing, stop and
  report it.
  - **A1, a real budget problem:** on the reference mid-range device, with
    a non-debuggable R8 build, the optimized Kotlin version misses a named
    budget (FR-SCAN-02, NFR-PERF-01, NFR-PERF-02, NFR-PERF-04, or a spike's
    pass criteria) or uses at least 20% of it on the critical path.
  - **A2, platform and Kotlin options used up:** the hot part isn't already
    native platform code (`MessageDigest`, `java.util.zip.Inflater`,
    `ImageDecoder` or `BitmapFactory`, `android.icu`, LiteRT), and an
    optimized Kotlin version was measured first.
  - **A3, a fair, measured win:** Rust is measured against the optimized
    Kotlin version on the same corpus and through the same Kotlin entry
    point, so JNI cost counts. The proposed thresholds are at least 1.5×
    faster, or at least 25% lower peak memory, end to end. Peak memory
    counts native allocations and uses the same metric for both.
    NFR-PERF-04 doesn't define one yet: S4 proposes it, and the owner
    confirms it.
  - **A4** is the interface shape in "JNI bridge", **A5** is the placement
    below, and **A6** is verification parity: differential tests, fuzz
    harnesses on both sides of the boundary, and the reviews.
  - `docs/06-native-code.md` ("Candidate workloads") lists the expected
    outcome for each workload. Most of them stay Kotlin.
  - Don't start P0.10 on your own. `/next-task` skips it until a workload
    is admitted.
  - **S4's Rust arm** comes before admission, because it produces the A3
    evidence. It is a throwaway prototype in the spike's own code, built
    with plain Cargo (or cargo-ndk) outside Gradle, and it doesn't need S8
    or P0.10.
- **Placement.** Rust that touches hostile input (APK, ZIP, DEX, binary
  XML, ELF, media) runs only in `:parser`. Rust in the main process or in
  `:shield` needs its own ADR, plus proof that a native crash can't break
  fail-open (FR-NET-09, `AGENTS.md` rule 9).
- **Layout** (`docs/06-native-code.md`, "Layout"):
  - One Cargo workspace, `native/`, at the repository root. It isn't a
    Gradle module, and the Android build calls Cargo only through
    `aegis.android.rust`.
  - **Core crates** (`native/crates/<name>`) mirror the Gradle module they
    serve: `native/crates/apk` serves `engine:apk`. They forbid `unsafe`,
    don't depend on `jni`, and do no I/O of their own. Input arrives as
    byte slices or through a `read_at`-style trait.
  - **Bridge crates** (`native/jni/<process>`) are `cdylib`s, one per
    process that loads native code. `native/jni/parser` builds
    `libaegis_parser.so`, which only `:parser` loads. Only bridge crates
    may use `unsafe` and the `jni` crate. Keep them thin: argument checks,
    `catch_unwind`, calls into core crates, and result encoding.
  - **The Kotlin side:** the interface and the Kotlin reference
    implementation stay in the pure module. The `external fun`
    declarations, `System.loadLibrary`, and the result decoder live in the
    Android adapter module that hosts the process
    (`.claude/rules/kotlin-engine.md`).
    - The Kotlin reference ships in release builds too, with the keep
      rules it needs, because it is the fallback when native code fails
      (**Safety rules** below).
    - R8 needs a keep rule (or `@Keep`) for the JNI-backed class and all
      its native methods. Otherwise R8 can remove a native method that
      Kotlin never calls, `RegisterNatives` fails, and the library doesn't
      load.
  - **Before `:parser`'s host module exists** (P1.14 creates it), P0.10
    packages its hello-JNI library in `app` and loads it from an isolated
    service declared only in `app`'s androidTest manifest. The first
    Rust-backed task moves the library to `:parser`'s host module.
  - **No first-party C or C++.** A third-party crate that compiles C or
    C++ through `build.rs` needs the owner's approval. The owner approved
    `libfuzzer-sys`, whose `build.rs` compiles libFuzzer's C++ sources,
    for `native/fuzz/` only (2026-11-11). It is never linked into a
    shipped `.so`.
- **JNI bridge** (`docs/06-native-code.md`, "JNI bridge"):
  - Hand-written JNI through the `jni` crate. Register native methods in
    `JNI_OnLoad` with `RegisterNatives`. `JNI_OnLoad` is the only exported
    symbol. No UniFFI, no JNA, and no `@FastNative` or `@CriticalNative`.
  - **Coarse calls:** one synchronous call per job (per file or per
    batch). No Rust-to-Java callbacks, no Java objects built per finding,
    and no JVM-attached Rust threads. Parallelism stays on the Kotlin side.
  - **Input:** a file descriptor from a `ParcelFileDescriptor`. Kotlin
    keeps ownership (`pfd.use { … }`). Rust borrows it for the call
    (`BorrowedFd`) and reads with `read_exact_at` into buffers bounded by
    the parser limits, checked before allocating.
    - Never `mmap` a passed file descriptor: a file truncated underneath
      raises SIGBUS.
    - Reject a negative descriptor, and one that `fstat` doesn't report
      as a regular file, with a status code.
    - Small inputs arrive as `byte[]` regions.
    - Text crosses as UTF-8 bytes, never as JNI's modified UTF-8 strings.
  - **Limits and cancellation:** every call takes a limits struct (sizes,
    counts, depth), a time budget, and a cancel handle that Kotlin sets
    from its cancellation path. The budget crosses as the remaining
    nanoseconds (a `jlong`, rejected if negative), and Rust computes its
    own monotonic deadline from it. Check the deadline and the handle in
    every loop.
  - **Output:** one `byte[]` in a compact, versioned, length-prefixed
    encoding with a documented schema and limits (counts, lengths, enum
    ranges, and evidence strings capped at 256 Unicode scalar values, at
    most 1,024 UTF-8 bytes). A change to the encoding bumps its version
    and updates the Kotlin decoder in the same change.
    - The Kotlin adapter inside `:parser` decodes it into the existing
      plain feature structs, and only those structs cross AIDL.
    - The main process validates every AIDL result from `:parser` with
      limits (counts, lengths, enum ranges, evidence within the same cap)
      before using it, with its own Jazzer harness
      (`.claude/rules/untrusted-input-parsers.md`).
  - **Errors:** typed status codes, which Kotlin maps to
    `ParseResult.Rejected(reason)`. A caught panic's status code first
    gets the Kotlin re-run (**Safety rules** below). Return status codes
    and fixed messages only, never a panic payload.
- **Safety rules** (`docs/06-native-code.md`, "Safety rules"):
  - **`unsafe`:** `unsafe_code = "forbid"` in `[workspace.lints.rust]`,
    inherited by every core crate. Bridge crates set their own lint table,
    with `unsafe` allowed and `unsafe_op_in_unsafe_fn`,
    `clippy::undocumented_unsafe_blocks`,
    `clippy::multiple_unsafe_ops_per_block`, and
    `clippy::missing_safety_doc` denied. Every `unsafe` block has a
    `// SAFETY:` comment, in the comment lines directly above it (or
    above the start of the statement it is part of, as clippy accepts),
    that says why its invariants hold.
  - **Clippy denies** `unwrap_used`, `expect_used`, `panic`, `todo`,
    `unimplemented`, `dbg_macro`, `print_stdout`, `print_stderr`, and
    `mem_forget` everywhere. Parser crates also deny `indexing_slicing` and
    `arithmetic_side_effects`, and parser and bridge crates deny
    `as_conversions`, so use `get`, checked arithmetic, `try_from`, and
    typed errors.
    - **The one exception:** a `build.rs` prints Cargo's instructions with
      `println!`, Cargo's only channel for them. Each `build.rs` carries a
      file-level `#![allow(clippy::print_stdout)]` with a comment saying
      why. That is a documented exception, not a suppression.
  - **Panics:** `panic = "unwind"` in every profile. Every JNI entry point
    wraps its body in `catch_unwind` and maps a panic to a status code.
    Since Rust 1.81, a panic that unwinds out of an `extern "C"` or
    `extern "system"` function aborts the process. One `.so` can't mix
    panic strategies.
    - `JNI_OnLoad` installs a silent panic hook
      (`std::panic::set_hook(Box::new(|_| {}))`), so a caught panic
      writes nothing to stderr.
    - A bridge that uses `jni`'s `native_method!` sets a custom
      `ErrorPolicy` that returns the status code and never throws or
      logs. It never uses the built-in `ThrowRuntimeExAndDefault` (the
      default) or `LogErrorAndDefault`.
  - **No input data in `panic!`, `assert!`, `expect`, or `unwrap`
    messages.** On Android, panic text can reach the abort message and the
    tombstone (`AGENTS.md` rule 8).
  - **What `catch_unwind` can't catch:** allocation failure (std aborts)
    and stack overflow (a signal) kill the process. Check sizes before
    allocating, use `try_reserve` for input-sized buffers, and parse
    iteratively or with explicit depth limits sized against the thread's
    stack.
  - **When native code fails** (decided by the owner on 2026-11-11): if
    `:parser` dies during a native call, or `libaegis_parser.so` fails to
    load (`UnsatisfiedLinkError`, a missing ABI, a `dlopen` failure), the
    scanner re-runs that file once with the Kotlin reference
    implementation in a fresh `:parser`.
    - **A caught panic** (`:parser` survives, and the bridge returns its
      status code) gets the same one-time Kotlin re-run. It maps to a
      `RejectReason` only if the re-run also fails.
    - A load failure is logged once, as an event code, through the
      `core:common` facade. Every file then takes the Kotlin path, and the
      dashboard shows degraded protection instead of a silent
      *Unscannable*. A one-off `:parser` death whose Kotlin re-run
      succeeds isn't degraded protection.
    - Verdict rules don't change. A native crash adds no signal of its
      own. If the Kotlin re-run also fails, the file is *Unscannable*, and
      the existing verdict rules apply unchanged, including the one that
      makes an *Unscannable* sideloaded app *Suspicious*
      (`docs/features/malware-detection.md`, "Verdict aggregation").
  - **`overflow-checks = true`** in the release profile.
  - **Integer conversions:** `overflow-checks` and
    `arithmetic_side_effects` don't catch `as` casts, and `usize` is 32
    bits on armeabi-v7a. Convert lengths, offsets, and descriptors from
    Java (`jint`, `jlong`) and from the input with `usize::try_from` or
    `u32::try_from`, never `as`, and return a status code for a negative
    or out-of-range value.
  - **Determinism (ADR-0005):** no `HashMap` iteration order reaches the
    output (use `BTreeMap`, or sort), and no floating point in verdict
    thresholds unless it is proven bit-identical across the three ABIs.
  - **No `target-cpu=native`,** and no target features that raise the ABI
    baseline. Use CPU extensions only through runtime detection.
  - **No network I/O** (`AGENTS.md` rule 7): no sockets, and no HTTP, TLS,
    crypto, hashing, or telemetry crates. Hashing stays in Kotlin
    (`MessageDigest`), and only `core:security` touches the Keystore and
    Tink.
  - **No logging.** Rust never prints or logs at run time: Aegis's own
    crates never call `log` or `tracing` macros, and nothing installs a
    logger (no `android_logger`). The `log` crate isn't banned, because the
    `jni` crate depends on it, and with no logger installed its calls do
    nothing. Rust returns event codes and counts in its result, and Kotlin
    logs them through the `core:common` facade.
  - **Loading:** only `System.loadLibrary` of a library packaged in the
    APK. Never `System.load` from a path, and never a downloaded library.
    The `:parser` loader checks `android.os.Process.isIsolated()` before
    `System.loadLibrary("aegis_parser")`, and refuses otherwise.
    Intel bundles carry data only (`.claude/rules/intel-pipeline.md`), and
    Rust doesn't read bundle files without its own decision.
  - **Honest hardening claims:** the real hardening is memory safety
    outside `unsafe`, and `:parser` isolation. The platform adds Scudo
    (Android 11+, except on low-memory devices, which still use jemalloc).
    GWP-ASan only detects, at a low sampling rate, so never present it as
    a mitigation. Don't claim PAC/BTI or CFI for Rust libraries: on stable
    Rust, branch protection is an unstable `-Z` flag
    (`docs/06-native-code.md`, "Safety rules").
- **Toolchain and build** (`docs/06-native-code.md`, "Toolchain and
  build"):
  - `native/rust-toolchain.toml` pins an exact stable channel, with
    `profile = "minimal"`, `rustfmt` and `clippy`, and the targets
    `aarch64-linux-android`, `armv7-linux-androideabi`, and
    `x86_64-linux-android`, plus `i686-unknown-linux-gnu` for the 32-bit
    host tests (**Gates** below). P0.10 picks the pin. Bump it
    deliberately, and review the bump like a dependency bump.
  - Edition 2024, `rust-version` matches the pin, and `native/rustfmt.toml`
    sets `style_edition = "2024"`.
  - **All three ABIs** (NFR-COMP-02: arm64-v8a, armeabi-v7a, x86_64) for
    every Rust library. Play installs the app on any device whose ABI it
    ships, and a missing `.so` fails at `System.loadLibrary`.
  - **No third-party Rust Gradle plugin,** and never run rustup or install
    a tool from inside the Gradle build. The `aegis.android.rust` task sets
    `RUSTUP_AUTO_INSTALL=0`, so a missing toolchain fails the build with a
    message naming the pin instead of being downloaded (S8 verifies this).
  - **Release profile:** `opt-level = 3`, `lto` thin or fat (S8 chooses),
    `codegen-units = 1`, `debug = "line-tables-only"`, `strip = "none"`,
    `panic = "unwind"`, and `overflow-checks = true`. Don't strip in Cargo:
    AGP strips the libraries and extracts their native debug symbols.
  - **Linker arguments:** bridge crates pass `-Wl,--build-id=sha1` and
    `-Wl,-soname,lib<name>.so` from `build.rs`
    (`cargo:rustc-cdylib-link-arg`).
  - **Memory on the owner's machine:** cap Cargo's jobs
    (`CARGO_BUILD_JOBS`) and build one ABI at a time, so a native build
    doesn't run the 15 GB machine out of memory beside Gradle and the
    emulator.
- **Supply chain** (`docs/02-dependency-policy.md`, "Rust crates").
  `.claude/rules/build-and-dependencies.md` also loads for the Cargo
  manifests, the lock files, and the cargo-deny and cargo-vet files.
  - Declare every crate once, in `[workspace.dependencies]` in
    `native/Cargo.toml`, with an exact `=x.y.z` version. Member crates
    write `{ workspace = true }`, never their own version, `git`, or
    `path` source.
  - Commit `native/Cargo.lock`, and run every cargo command that resolves
    dependencies with `--locked` (or `cargo fetch --locked`, then
    `--frozen`). `cargo fmt` takes no `--locked`.
  - `native/fuzz/` is its own workspace root, with its own dated-nightly
    `rust-toolchain.toml`. Its crates are pinned in the
    `[workspace.dependencies]` of `native/fuzz/Cargo.toml`, its members
    still write `{ workspace = true }`, and `native/fuzz/Cargo.lock` is
    committed and reviewed the same way. cargo-deny and cargo-vet check
    it with its own configuration.
    - The scheduled fuzz job runs `cargo fetch --locked`, then
      `cargo fuzz run` with `CARGO_NET_OFFLINE=true`, so nothing new
      resolves even if cargo-fuzz doesn't pass `--locked` through. P0.10
      confirms the flags.
  - crates.io is the only source.
  - **No config overrides** in `native/` or `spikes/`. A Cargo manifest
    or `.cargo/config.toml` has no `[patch]`, `[replace]`, `[source]`
    replacement, `paths` overrides, `[build] rustc`, `rustdoc`,
    `rustc-wrapper` or `rustc-workspace-wrapper`,
    `[target.<triple>] runner`, registry credential providers
    (`[registry] global-credential-providers`, `[credential-alias]`), or
    `[env]`. Cargo configuration has no top-level `include`, and
    `rust-toolchain.toml` has no `path` key. They swap in other code or
    other programs, and some run code even during `cargo tree` and
    `cargo metadata`. `[target.<triple>] linker` stays allowed, because
    the Android targets need it. The repository root has no
    `.cargo/config.toml` and no `rust-toolchain.toml`: Cargo and rustup
    read those from parent directories, so a root file would reach every
    build.
  - **Banned crates** (`deny.toml` `[bans]`): network, HTTP and TLS;
    crypto and hashing; memory mapping and code loading (such as
    `memmap2` and `libloading`); and telemetry. Never ban a crate that
    `jni` needs, such as `log`, `cesu8`, `combine`, or `thiserror`.
  - **Licenses** (`docs/02-dependency-policy.md`, "License allowlist"):
    - Crates linked into a shipped `.so` use the license allowlist
      (Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause).
    - Build-time-only crates (proc-macros and build-dependencies) may
      also use Unicode-3.0, the owner's decision of 2026-11-11.
    - `native/fuzz/deny.toml` also allows NCSA for fuzz-only crates, such
      as `libfuzzer-sys` (`(MIT OR Apache-2.0) AND NCSA`), which never
      reach a shipped `.so` (the owner's decision of 2026-11-11).
    - The Rust standard library (its Unicode tables are Unicode-3.0) and
      the NDK's LLVM runtime linked into a `.so` (libunwind and
      compiler-rt builtins, Apache-2.0 WITH LLVM-exception) are a
      documented toolchain exception that cargo-deny can't see (the
      owner's decision of 2026-11-11). Re-check them by hand on every
      Rust or NDK bump, from the toolchain's `COPYRIGHT-library` file and
      the NDK's notices. Their notices go on the open-source licenses
      screen (P7.4).
    - Any other exception needs the owner's approval, per crate.
  - A new `build.rs` or proc-macro is reviewed, because it runs on the
    build machine.
  - Install host tools with
    `cargo install --locked <tool>@<exact version>`. Never pipe a download
    into a shell (`curl … | sh`).
- **Gates** (`docs/06-native-code.md`, "Gates"). None runs yet: they start
  with P0.10. Once `native/` exists, run them from `native/` before you
  finish, and report each command and its real result (`AGENTS.md`
  rule 14):
  - `cargo fmt --all --check`
  - `cargo clippy --locked --workspace --all-targets -- -D warnings`
  - `cargo test --locked --workspace`
  - `cargo test --locked --workspace --exclude <each bridge crate>
    --target i686-unknown-linux-gnu` (a 32-bit `usize`, as on
    armeabi-v7a). It needs a 32-bit libc and linker (for example
    `gcc-multilib`), which CI installs. Locally it is optional; if you
    skip it, report it as not run.
  - `cargo llvm-cov --locked --workspace --exclude <each bridge crate>
    --fail-under-lines 80` (bridge crates run only through JNI)
  - `cargo deny --locked check`, plus the license-exception check
    (`docs/02-dependency-policy.md`, "cargo-deny")
  - `cargo vet --locked`
  - for the fuzz workspace,
    `cargo deny --locked --manifest-path fuzz/Cargo.toml check` and
    `cargo vet --locked --manifest-path fuzz/Cargo.toml`

  The stable fuzz smoke test runs inside `cargo test`
  (`.claude/rules/tests-and-fixtures.md`). The native packaging checks,
  the device tests, and the scheduled dated-nightly fuzz and Miri jobs run
  in CI. If a gate doesn't exist yet, say so instead of guessing.
- **Never weaken a gate** without the owner's explicit approval:
  - no `#[allow]` of a denied lint (other than the documented
    `#![allow(clippy::print_stdout)]` in a `build.rs`), and no core crate
    that stops inheriting `[workspace.lints]`
  - no new `deny.toml` exception, ignore, or skip, and no new cargo-vet
    exemption
  - no dropping `--locked`, `-D warnings`, or `--fail-under-lines`, and no
    `--no-verify`-style skips
  - no `cargo update` without reviewing the `Cargo.lock` diff
- **Tests.** Every Rust parser exposes its fuzz entry as an ordinary
  function and gets a cargo-fuzz target in `native/fuzz/` that calls it,
  in the same change. Its Kotlin decoder and the main-process validation
  of the AIDL result each get a Jazzer harness, and an instrumented test
  covers the native failure handling in **Safety rules** above
  (`.claude/rules/tests-and-fixtures.md`).
- **Review.** Send every change under `native/` to `security-reviewer`,
  and anything that affects features, signals, or verdicts to
  `detection-quality-reviewer` as well. New `unsafe`, a new bridge entry
  point, a new crate, a new `build.rs` or proc-macro, Rust outside
  `:parser`, and any change to `rust-toolchain.toml`,
  `.cargo/config.toml`, `deny.toml`, or `supply-chain/**` are review
  triggers (`docs/06-native-code.md`, "Threats and review triggers").
- **Hooks.** For Rust and Cargo files under `native/` and `spikes/`, the
  post-edit hook warns about:
  - `unsafe` outside a bridge crate (any crate under a path component
    named `jni`)
  - an `unsafe` block or impl without a `SAFETY:` comment (in any case)
    in the comment lines directly above it, as clippy's
    `undocumented_unsafe_blocks` checks: the hook first walks up through
    the earlier lines of a statement that continues (lines that don't end
    in `;`, `{`, or `}`), then scans the comment lines above
  - printing and logging macros (a `build.rs`'s `println!("cargo:…")` is
    exempt)
  - a dependency with `git =` or without `workspace = true`
  - the config-override keys in **Supply chain** above

  The guard hook denies a `Cargo.toml` that adds a crate from the banned
  groups above, and asks before a crash-reporting crate (`sentry`). It
  also asks before `cargo deny init`, and before a cargo `build`,
  `check`, `test`, `clippy`, `run`, `bench`, `doc`, `llvm-cov`, `tree`,
  `metadata`, `fetch`, `fuzz`, `miri`, `deny`, `vet` (including
  `cargo vet fmt`), or `ndk` command that has neither `--locked` nor
  `--frozen`. Until P0.10 creates the clippy and cargo-deny settings, the
  hooks are the only automated check.
