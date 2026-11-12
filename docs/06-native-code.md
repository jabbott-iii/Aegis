# 06 — Native code (Rust)

When Aegis may use native code, and how: the criteria a workload must meet
before it moves to Rust, where Rust lives in the repository, how it talks
to Kotlin, the safety rules, the toolchain and build, the supply chain, the
gates, and the threats it adds. Kotlin stays the default. This file is the
canonical spec for native code; ADR-0008 records the decision, and other
docs point here.

Related: `docs/decisions.md` (ADR-0008), `docs/01-architecture.md`,
`docs/02-dependency-policy.md` ("Rust crates"), `docs/03-platforms.md`
("Toolchain"), `docs/04-quality.md`, `docs/threat-model.md`,
`docs/subsystems/engine-apk.md`, `docs/roadmap.md` (S4, S8, P0.10).

## Status

**Planned: nothing in this file is built.** There is no `native/`
directory, no Cargo file, no `aegis.android.rust` plugin, and no Rust job
in CI. Aegis's only native code today is third-party, and it arrives
inside Gradle artifacts under the Gradle rules: SQLCipher's
`libsqlcipher.so` (4.20.0; `docs/02-dependency-policy.md`, "The SQLCipher
exception"), DataStore's `libdatastore_shared_counter.so`
(`androidx.datastore:datastore-core-android` 1.3.0) and Compose's
`libandroidx.graphics.path.so` (`androidx.graphics:graphics-path` 1.0.1).
Each ships for arm64-v8a, armeabi-v7a, x86 and x86_64 (listed from the
release APK on 2026-11-11). This file covers first-party native code, and
some of the packaging checks in "Gates" cover every packaged `.so`.

- **ADR-0008 is `Proposed`.** Spike S8 validates the build integration, and
  S4's Rust arm validates the performance case (`docs/roadmap.md`,
  "Technical spikes"). Only the owner accepts an ADR.
- **Six owner decisions are part of it** (decided by the owner on
  2026-11-11): measured admission with one ADR ("When Rust is allowed");
  Unicode-3.0 for build-only crates, the toolchain license exception, and
  `libfuzzer-sys` for the fuzz workspace only ("Supply chain"); a dated
  nightly toolchain for CI fuzzing and Miri only ("Gates"); and the Kotlin
  fallback when native code fails ("Safety rules").
- **The scaffold waits for a workload.** P0.10 builds `native/`, the
  convention plugin and the gates, but it starts only when a task's
  admission evidence selects Rust, and that task then depends on P0.10.
  `/next-task` skips P0.10 until then.
- **NFR-SEC-08** states the core rules as a requirement
  (`docs/requirements.md`, "Non-functional requirements"). While ADR-0008
  is `Proposed`, none of this is a numbered rule in `AGENTS.md`
  ("Non-negotiable rules"). When the owner accepts it, they may promote
  parts of it to one.
- **Versions** named here were checked on 2026-11-11. P0.10 re-checks them
  before it pins anything.

## When Rust is allowed

Kotlin stays the default. Android's NDK guide says most apps don't need
the NDK, and that it helps with computationally heavy work and with
reusing existing native libraries. Android's memory-debugging guidance
recommends Rust where native code must be memory-safe, and notes that the
NDK team may not support Rust-specific problems. Much of Aegis's heavy work already runs in native
platform code (A2 below). So Rust is an exception a workload earns with
measurements, and Aegis writes no first-party C or C++.

### Admission criteria

A workload moves to Rust only when **all** of A1–A6 hold. The evidence
goes in the roadmap task's `Note:` lines and in the PR description. There
is no new ADR per workload (decided by the owner on 2026-11-11), except
for Rust in the main process or in `:shield` (A5).

- **A1 — A real budget problem.** The workload is tied to a named budget
  or pass criterion: FR-SCAN-02, NFR-PERF-01, NFR-PERF-02, NFR-PERF-04, or
  a spike's pass criteria such as S4's (`docs/00-overview.md`, "Performance
  budgets"). Profiling on the reference mid-range device
  (`docs/04-quality.md`, "Device matrix"), with a non-debuggable R8 build,
  shows that the optimized Kotlin version misses the budget, or uses at
  least 20% of it on the critical path.
- **A2 — Platform and Kotlin options used up.** The hot part isn't already
  native platform code:
  - `MessageDigest` (Conscrypt, on BoringSSL) for hashing
  - `java.util.zip.Inflater` (zlib) for decompression
  - `ImageDecoder` or `BitmapFactory` for decoding
  - `android.icu` for Unicode
  - LiteRT for ML

  An optimized Kotlin version was measured first: primitive arrays, no
  allocation per item, and bounded, reusable buffers.
- **A3 — A fair, measured win.** A Rust prototype is measured on the
  reference device against the optimized Kotlin version, on the same
  corpus, through the same Kotlin entry point, so JNI marshalling and
  copies count. Jetpack Microbenchmark measures the kernel, and
  Macrobenchmark the end-to-end path.
  - **Proposed thresholds** (the owner confirms them when accepting
    ADR-0008): at least 1.5× faster, or at least 25% lower peak memory,
    end to end.
  - Native allocations count. Measure peak memory including native
    allocations, with the same metric for both implementations (for
    example PSS from `dumpsys meminfo`, or memcg anonymous memory plus
    swap), not the Java heap alone: Android's memory limits act on a
    process's native and Java memory together. NFR-PERF-04 defines no
    metric yet: S4 proposes one, and the owner confirms it ("Open
    questions").
- **A4 — The interface shape** in "JNI bridge": coarse calls, file
  descriptor or byte input, one versioned result encoding, no callbacks.
- **A5 — Placement.** Rust that touches hostile input (APK, ZIP, DEX,
  binary XML, ELF, media) runs only in `:parser`. Rust in the main process
  or in `:shield` needs its own ADR, plus proof that a native crash can't
  break fail-open (FR-NET-09, `AGENTS.md` rule 9). A native crash in the
  main process is an app crash, and in `:shield` it is a Shield outage.
- **A6 — Verification parity.**
  - Differential tests show that the Rust and Kotlin implementations
    produce identical features and verdicts on the fixture and benign
    corpora (ADR-0005's determinism).
  - Fuzz harnesses exist on both sides of the boundary: cargo-fuzz targets
    for the Rust parser, and Jazzer harnesses for the JNI adapter's decoder
    and for the main process's validation of `:parser` results ("Gates").
  - `security-reviewer` has reviewed it, and so has
    `detection-quality-reviewer` for anything that affects detection.

### Candidate workloads

The expected outcome for each workload Aegis plans. These are expectations,
not decisions: A1–A6 decide each one from measurements.

| Workload | Roadmap | Expected outcome |
| :- | :- | :- |
| DEX string, type and method tables; binary XML manifest; ELF headers and symbols | P6.1 (`engine:apk`, `:parser`) | The main candidate. S4 measures a Rust arm next to dexlib2 and a custom Kotlin parser |
| ZIP structure walk (entry counts, ratios, nested entries) | P1.14 | Kotlin first (inflate is zlib already). Rust only if S4 and A1–A6 show it |
| SHA-256 of APKs and files | P1.4 | Stays Kotlin: `MessageDigest` is already native (Conscrypt/BoringSSL) |
| DNS parsing, domain matching, answer synthesis | P3.2, P3.4 | Stays Kotlin. Rust in `:shield` needs its own ADR and S1 numbers showing matching, not network I/O, dominates NFR-PERF-02 |
| Crawler route set, RST/ICMP synthesis | P4.2 | Stays Kotlin |
| Launcher-icon perceptual hashes | P5.1 | Stays Kotlin: decode through the platform at a small target size, then a small DCT |
| Hidden-text and confusable scanning | P5.5 | Stays Kotlin. `android.icu` (`UnicodeSet`, `Normalizer2`, `IDNA`) covers hidden-character and normalization checks. `android.icu.text` has no `SpoofChecker` (checked 2026-11-11), so confusable folding uses Unicode's confusables data in Kotlin. If `ai:guard` ends up pure JVM (still open), these checks can't call `android.icu` |
| ML inference | P6.4 | LiteRT, already native |

## Layout

One Cargo workspace at the repository root, `native/`. It isn't a Gradle
module: the Android build calls Cargo through a convention plugin
("Toolchain and build").

```text
native/
├── Cargo.toml            # workspace: members, [workspace.dependencies] (exact "=x.y.z" pins), [workspace.lints], profiles
├── Cargo.lock            # committed; every cargo command that resolves dependencies runs with --locked
├── rust-toolchain.toml   # exact stable channel, components, Android targets, the i686 host target for 32-bit tests
├── deny.toml             # cargo-deny: licenses, bans, advisories, sources
├── rustfmt.toml          # style_edition = "2024"
├── clippy.toml           # disallowed methods and types
├── .cargo/config.toml    # linker and rustflags per Android target, path remapping
├── supply-chain/         # cargo-vet audits, imports, config
├── crates/<name>/        # pure-Rust core crates (unsafe forbidden), e.g. crates/apk serves engine:apk
├── jni/<process>/        # cdylib bridge crates, one per shipped .so, e.g. jni/parser → libaegis_parser.so
└── fuzz/                 # cargo-fuzz targets; its own workspace root: own [workspace.dependencies], Cargo.lock, deny.toml and dated-nightly rust-toolchain.toml
```

- **Core crates** (`native/crates/<name>`) mirror the Gradle module they
  serve: `native/crates/apk` serves `engine:apk`. They forbid `unsafe`,
  don't depend on `jni`, and do no I/O of their own: input arrives as byte
  slices or through a `read_at`-style trait. They are tested and fuzzed on
  the host. Each exposes its fuzz entry as an ordinary function, which the
  cargo-fuzz targets and the stable smoke test both call ("Gates").
- **Bridge crates** (`native/jni/<process>`) are `cdylib`s, one per
  process that loads native code. `native/jni/parser` builds
  `libaegis_parser.so`, which only `:parser` loads. Only bridge crates may
  use `unsafe` and the `jni` crate. A bridge stays thin: argument checks,
  `catch_unwind`, calls into core crates, and result encoding.
- **The fuzz workspace** (`native/fuzz/`) is its own workspace root, with
  its own `[workspace.dependencies]` (exact pins), its own `Cargo.lock`,
  its own `deny.toml` and cargo-vet configuration, and its own
  dated-nightly `rust-toolchain.toml`. Its members still use
  `{ workspace = true }`, and the supply-chain gates cover it too
  ("Supply chain", "Gates").
- **The Kotlin side.**
  - The Kotlin interface stays in the pure Kotlin/JVM module, for example
    `engine:apk`. That module never declares `external fun` and never
    calls `System.loadLibrary`, so it stays pure and JVM-testable.
  - The JNI-backed implementation lives in the Android adapter module that
    hosts the process: the `external fun` declarations, the
    `System.loadLibrary` call, and the decoder for the result encoding.
    For `:parser`, that is the module that declares the parser service
    (P1.14 decides which).
  - The Kotlin implementation stays as the reference. JVM unit tests, the
    fakes in `testing:common`, and the differential tests use it. JVM unit
    tests never load the library; the JNI-backed implementation runs in
    instrumented tests. The reference also ships in release builds, as the
    fallback when native code fails (the **Kotlin fallback** rule in
    "Safety rules").
- **The six pure modules stay pure.** `checkModuleGraph`'s list of pure
  modules doesn't change (`docs/01-architecture.md`, "Dependency rules").
  A later `checkSourceRules` extension, in P0.10, may restrict
  `external fun` and `System.loadLibrary` to the adapter files.
- **No first-party C or C++.** A third-party crate that compiles C or C++
  through its `build.rs` needs the owner's approval. The one approved so
  far is `libfuzzer-sys`, for the fuzz workspace only ("Supply chain").
- **Ignored and committed files.** Build output (`native/target/`,
  `native/fuzz/target/`) and fuzz crash artifacts
  (`native/fuzz/artifacts/`) are gitignored. Fuzz corpora are committed
  once they exist, and hold benign inputs only (`AGENTS.md` rule 12).

## JNI bridge

- **Hand-written JNI** through the `jni` crate, pinned exactly in
  `[workspace.dependencies]`. S8 chooses the version.
  - Native methods are registered in `JNI_OnLoad` with `RegisterNatives`.
  - `JNI_OnLoad` is the only exported symbol. A Rust `cdylib` exports only
    the items it marks `#[unsafe(no_mangle)]`, so no linker version script
    is needed, and CI checks the exported dynamic symbols of each of
    Aegis's own libraries ("Gates"). The `unsafe_code` lint counts
    `#[unsafe(no_mangle)]`, so the export can only live in a bridge crate.
- **Not used:** UniFFI and JNA (ADR-0008, "Alternatives considered"), and
  `@FastNative` and `@CriticalNative`. The two annotations are public API
  only from Android 14 (API 34), while Aegis supports API 29, and the GC
  can't suspend a thread inside such a call, so they don't suit
  long-running parsing.
- **Coarse calls.** One synchronous call per job: per file, or per batch.
  - No Rust-to-Java callbacks, no Java objects built per finding, and no
    Rust threads attached to the JVM.
  - Parallelism stays on the Kotlin side. P6.1 allows at most two
    concurrent analyses, and one under thermal throttling or battery
    saver. Rust starts no thread pool of its own.
- **Input.**
  - File content arrives as a file descriptor from a
    `ParcelFileDescriptor`. Kotlin keeps ownership (`pfd.use { … }`), and
    Rust borrows it for the call (`BorrowedFd`). The
    `ParcelFileDescriptor` still owns the descriptor, so Rust never closes
    it.
  - Kotlin never closes, detaches or reuses the `ParcelFileDescriptor`
    while a native call runs, and cancels only through the cancel handle
    below. A descriptor closed mid-call could be reused by the other
    concurrent analysis, and Rust would then read the wrong file.
  - The bridge rejects a negative descriptor, and one that `fstat` doesn't
    report as a regular file, with a status code. Kotlin passes only
    regular files: shared content is copied into the sandbox first.
  - Rust reads with `read_exact_at` (`pread`) into buffers bounded by the
    parser limits (`docs/subsystems/engine-apk.md`, "Limits"), checked
    before allocating.
  - **No `mmap` of a passed file descriptor.** A file truncated underneath
    a mapping raises `SIGBUS` on access.
  - Small inputs arrive as `byte[]` regions, copied with
    `GetByteArrayRegion`, never pinned or held in a critical section.
  - Text crosses as UTF-8 bytes, never as JNI's modified UTF-8 strings
    (CheckJNI aborts the VM on invalid modified UTF-8). Kotlin encodes it
    strictly, with a `CharsetEncoder` set to `CodingErrorAction.REPORT`:
    `String.toByteArray(Charsets.UTF_8)` silently turns a lone surrogate
    into `?`.
- **Limits and cancellation.**
  - Every call takes a limits struct (sizes, counts, depth), a time budget
    and a cancel handle that Kotlin sets from its cancellation path. Rust
    checks the deadline and the handle in every loop.
  - The budget crosses as the remaining nanoseconds (a `jlong`, rejected
    if negative), and Rust computes its own monotonic deadline from it
    (`Instant::now()` plus the budget).
  - The cancel handle is a direct `ByteBuffer` of at least 4 bytes that
    Kotlin allocates and keeps reachable for the whole call. After one
    `GetDirectBufferAddress`, the bridge checks its capacity and 4-byte
    alignment, then only reads it, with an atomic load
    (`AtomicU32::from_ptr(…).load(Acquire)`). No Java field or method is
    looked up by name, and no raw pointer crosses as a `jlong`.
  - Coroutine cancellation and `Thread.interrupt` never reach native code
    on their own, which is why the cancel handle exists. An instrumented
    test cancels a parse midway and checks the status code.
  - Native calls run on an injected dispatcher, for example a
    `limitedParallelism` view, never a hard-coded one.
- **Output.** One `byte[]` in a compact, versioned, length-prefixed
  encoding, with a documented schema and limits: counts, lengths, enum
  ranges, and evidence strings capped at 256 Unicode scalar values (at
  most 1,024 UTF-8 bytes), truncated on a scalar boundary, as in
  `docs/subsystems/engine-apk.md` ("Output"). The Rust encoder, the
  adapter's decoder and the main-process validation use that one
  definition.
  - The Rust bridge returns the `byte[]` to the Kotlin JNI adapter inside
    `:parser`, in the same process. The adapter decodes it, with its own
    limits and strict UTF-8 (`CodingErrorAction.REPORT`), into the
    existing plain feature structs, and returns `ParseResult.Rejected` on
    a bad encoding. Only those plain structs cross AIDL, never raw bytes
    or file paths. The decoder has a Jazzer harness, as well as
    malformed-encoding tests.
  - The main process validates every AIDL result from `:parser` with
    limits (counts, lengths, enum ranges, evidence within the cap above)
    before using it. That validation is the parser at the `:parser`
    boundary, and it has a Jazzer harness. A compromised `:parser`
    controls everything it returns either way (`docs/threat-model.md`;
    "Threats and review triggers" below).
  - DEX strings are MUTF-8: they may hold lone surrogates, which UTF-8
    can't carry, and they encode NUL as `C0 80`, which strict UTF-8
    rejects. Both implementations decode them with one documented
    algorithm (P6.1 defines it, for example U+FFFD plus a count of
    malformed strings), so the differential tests compare like with like.
    The differential corpus and both fuzz seed corpora include lone
    surrogates, `C0 80`, 4-byte sequences and strings at the cap.
- **Errors.** Rust returns typed status codes, including one for a caught
  panic, and Kotlin maps each to `ParseResult.Rejected(reason)`
  (`docs/subsystems/core-common-and-model.md`, "Parse results"), except
  the caught-panic code. After a caught panic `:parser` survives, and the
  file gets the same one-time Kotlin re-run as a crash; the code maps to
  a `RejectReason` only if that re-run also fails (the **Kotlin fallback**
  rule in "Safety rules"). Status codes and fixed messages only, never a
  panic payload. If a JNI call leaves a Java exception pending, the bridge
  makes no further JNI calls and returns.

## Safety rules

- **`unsafe` only in bridge crates.**
  - `unsafe_code = "forbid"` in `[workspace.lints.rust]`, inherited by
    every core crate.
  - A crate either inherits the workspace lints whole or sets its own, so
    bridge crates set their own lint table: `unsafe` allowed, with
    `unsafe_op_in_unsafe_fn`, `clippy::undocumented_unsafe_blocks`,
    `clippy::multiple_unsafe_ops_per_block` and
    `clippy::missing_safety_doc` denied.
  - Every `unsafe` block has a `// SAFETY:` comment.
- **Clippy.** Denied everywhere: `unwrap_used`, `expect_used`, `panic`,
  `todo`, `unimplemented`, `dbg_macro`, `print_stdout`, `print_stderr`,
  and `mem_forget`. Parser crates also deny `indexing_slicing` and
  `arithmetic_side_effects`. All of these are clippy restriction lints,
  which are allowed by default, so the lint tables deny them explicitly.
  `cargo clippy -- -D warnings` is the gate.
  - The one documented exception: each `build.rs` carries a file-level
    `#![allow(clippy::print_stdout)]` with a comment saying why. A build
    script prints its `cargo:` instructions with `println!`, Cargo's only
    channel for them, so this isn't a suppression to get a change
    through. Build scripts run on the build machine, never on the device.
- **Panics.** `panic = "unwind"` in every profile, and every JNI entry
  point wraps its body in `catch_unwind`, mapping a panic to a status
  code.
  - Since Rust 1.81, a panic that unwinds out of an `extern "C"` or
    `extern "system"` function aborts the process, and JNI functions are
    `extern "system"`.
  - `catch_unwind` does nothing under `panic = "abort"`, and one `.so`
    can't mix strategies.
  - If the bridge uses `jni`'s `native_method!`, it sets a custom
    `ErrorPolicy` that returns the status code and never throws or logs.
    The built-in `ThrowRuntimeExAndDefault` (the default, which throws a
    `RuntimeException`) and `LogErrorAndDefault` aren't used.
  - `JNI_OnLoad` installs a silent panic hook
    (`std::panic::set_hook(Box::new(|_| {}))`), so a caught panic writes
    nothing to stderr.
- **No input data in `panic!`, `assert!`, `expect` or `unwrap`
  messages** (`AGENTS.md` rule 8, `docs/privacy.md`, "Logging"). Under
  `panic = "abort"`, Rust's Android runtime passes the panic message to
  `android_set_abort_message`, so it lands in the tombstone, and a panic
  hook can't scrub it. Aegis uses `panic = "unwind"`, which avoids that
  path, but the rule stays preventive: a profile change, or a payload
  that something formats or logs, could still expose the text.
- **What `catch_unwind` can't catch.** An allocation failure (std aborts)
  and a stack overflow (a signal) kill the process. So:
  - check sizes before allocating, and use `try_reserve` for buffers whose
    size comes from the input
  - parse iteratively, or with explicit depth limits sized against the
    calling thread's stack
  - run hostile input only in `:parser`, where a crash is contained and
    the scanner falls back to Kotlin (**Kotlin fallback** below)
- **Kotlin fallback** (decided by the owner on 2026-11-11). When `:parser`
  dies during a native call, or `libaegis_parser.so` fails to load
  (`UnsatisfiedLinkError`, a missing ABI, a `dlopen` failure), the scanner
  re-runs that file once with the Kotlin reference implementation in a fresh
  `:parser`. A caught panic, where `:parser` survives and the bridge returns
  its status code, gets the same one-time Kotlin re-run, also in a fresh
  `:parser`, since the panic may have left native state half-updated ("JNI
  bridge", **Errors**).
  - So the Kotlin reference ships in release builds, with the keep rules
    it needs ("Toolchain and build", **Packaging**).
  - A load failure is logged once, as an event code, through the
    `core:common` facade (`AGENTS.md` rule 8).
  - When the library fails to load, every file takes the Kotlin path, and
    the dashboard shows degraded protection, an honest status
    (`docs/subsystems/features.md`, "Degraded scanning"). A one-off
    `:parser` death whose Kotlin re-run succeeds isn't degraded
    protection.
  - A native crash, or a caught panic, adds no signal of its own. If the
    Kotlin re-run also fails, the file is *Unscannable*, and the existing
    verdict rules apply unchanged, including the rule that makes an
    *Unscannable* sideloaded app *Suspicious*
    (`docs/features/malware-detection.md`, "Verdict aggregation").
  - An instrumented test in the first Rust-backed task (P0.10 has no
    scanner or Kotlin reference to test it with)
    kills `:parser` during a native call and forces a library load
    failure, then checks the single Kotlin re-run, the logged event code
    and the degraded status.
- **Integer overflow.** `overflow-checks = true` in the release profile.
- **Integer conversions.** `overflow-checks` and `arithmetic_side_effects`
  don't catch `as` casts, and `usize` is 32 bits on armeabi-v7a.
  - Lengths, offsets and descriptors from Java (`jint`, `jlong`) and from
    the input convert with `usize::try_from` or `u32::try_from`, never
    `as`. A negative or out-of-range value returns a status code.
  - Parser and bridge crates deny `clippy::as_conversions`, and the core
    crates' host tests also run on a 32-bit target ("Gates").
- **Determinism (ADR-0005).**
  - No `HashMap` iteration order reaches output: use `BTreeMap`, or sort.
  - No floating point in verdict thresholds unless it is proven
    bit-identical across the three ABIs.
  - Differential tests run on the x86_64 emulator and an arm64 device.
- **No `target-cpu=native`,** and no target features that raise the ABI
  baseline. CPU extensions are used only through runtime detection.
- **No network I/O** (`AGENTS.md` rule 7): no sockets, HTTP, TLS, crypto,
  hashing or telemetry crates, which cargo-deny bans. Hashing stays in
  Kotlin (`MessageDigest`), and only `core:security` touches the Keystore
  and Tink.
- **No logging.** Rust never logs, and prints only the `cargo:`
  instructions of a `build.rs` (**Clippy** above).
  - Aegis's own crates never call `log` or `tracing` macros, and nothing
    installs a logger (no `android_logger`), so a dependency's `log` calls
    do nothing. `log` itself isn't banned: `jni` 0.22 depends on it.
  - Rust returns event codes and counts in its result, and Kotlin logs
    them through the `core:common` facade (`AGENTS.md` rule 8).
- **Loading.**
  - Only `System.loadLibrary` of Aegis's own library, packaged in Aegis's
    APK. Never `System.load` from a path, and never a downloaded library.
  - The `:parser` loader checks `android.os.Process.isIsolated()` (API 28
    and later) before `System.loadLibrary("aegis_parser")`, and refuses
    otherwise. An instrumented test checks that the main process can't
    load it.
  - Intel bundles carry data only, never native code, WASM or other
    executables (ADR-0006's data-only bundles). Play's Device and Network
    Abuse policy separately forbids downloading executable code, such as
    dex, JAR or `.so` files, from outside Play. It exempts code run in a
    virtual machine or an interpreter, so the WASM and script ban is
    Aegis's own rule.
  - Rust doesn't read intel bundle files. That would need its own
    decision.
- **Hardening that is real on stable Rust:** memory safety outside
  `unsafe`, and `:parser` isolation.
  - The platform adds Scudo, bionic's allocator from Android 11 except on
    low-memory devices, which still use jemalloc. Scudo aborts the process
    when it detects heap corruption.
  - GWP-ASan detects rather than mitigates: its sampling rate is too low
    to be a mitigation. Aegis sets no `android:gwpAsanMode` (a backlog
    item for `:parser`), so GWP-ASan is off for Aegis before Android 14,
    and from Android 14 it runs in recoverable mode on about 1% of
    launches (`docs/03-platforms.md`, "Limits Android sets").
  - Don't claim PAC/BTI or CFI for Rust libraries: on stable Rust, branch
    protection is an unstable `-Z` flag.

## Toolchain and build

All of this is planned for P0.10; `docs/03-platforms.md` ("Toolchain")
lists the pins once they exist.

- **Rust toolchain.** `native/rust-toolchain.toml` sets an exact stable
  channel, `profile = "minimal"`, the components `rustfmt` and `clippy`,
  and the targets `aarch64-linux-android`, `armv7-linux-androideabi` and
  `x86_64-linux-android`, plus `i686-unknown-linux-gnu` for the 32-bit
  host tests ("Gates").
  - On 2026-11-11 the current stable is **1.99.1**, and 1.100.0 is
    expected about 2026-11-12. P0.10 picks the pin. Bumps are deliberate,
    and reviewed like a dependency bump.
  - Edition **2024**, and `rust-version` matches the pin.
  - Two settings wait for the pin to reach a version: the publish-age
    cooldown from 1.100 ("Supply chain"; **verify** against the 1.100
    release notes, since the evidence so far is the beta Cargo book), and
    `trim-paths = "object"` from 1.101 ("Reproducibility" below).
- **ABIs.** Every Rust library is built for all three NFR-COMP-02 ABIs:
  arm64-v8a, armeabi-v7a and x86_64. Play installs the app on any device
  whose ABI it ships, and a missing `.so` would fail at
  `System.loadLibrary`.
- **NDK.** Pinned exactly in `gradle/libs.versions.toml` and read only by
  the convention plugins: `aegis.android.application` sets AGP's
  `ndkVersion` for `app`, and `aegis.android.rust` uses the same NDK for
  the Cargo build.
  - **Proposed:** r30 LTS, `30.0.16248370`. Rust supports the most recent
    LTS NDK. S8 confirms the choice.
  - AGP 9.5 uses 28.2.13676358 when no version is set. Aegis sets no NDK
    version today.
- **Build integration:** an in-repo convention plugin,
  `aegis.android.rust` (planned, in `build-logic/`).
  - A typed task class (`@Inject ExecOperations`) with Provider inputs
    (the Cargo manifests, `Cargo.lock`, `rust-toolchain.toml`,
    `.cargo/config.toml`, the sources) and a `DirectoryProperty` output,
    compatible with the configuration cache.
  - It runs `cargo build --locked --release --target <triple>`, with the
    pinned NDK's clang as the linker (`--target=<clang triple>29`, for
    minSdk 29). The clang triple is the Rust triple, except for
    armeabi-v7a: Rust's `armv7-linux-androideabi` is clang's
    `armv7a-linux-androideabi`. It takes the NDK from
    `androidComponents.sdkComponents.ndkDirectory`.
  - It runs Cargo with `RUSTUP_AUTO_INSTALL=0`, and fails with a message
    naming the pinned toolchain if it isn't installed. rustup 1.28.1 and
    later otherwise install a missing toolchain that `rust-toolchain.toml`
    names when cargo runs; this way a Gradle build never downloads a
    toolchain. S8 verifies this.
  - It wires the output with
    `variant.sources.jniLibs?.addGeneratedSourceDirectory(...)`.
  - It caps Cargo jobs (`CARGO_BUILD_JOBS`) and builds the ABIs one at a
    time, so the owner's 15 GB machine doesn't run out of memory beside
    Gradle and the emulator. Cargo otherwise runs one job per CPU,
    whatever Gradle's worker limit is.
  - No third-party Rust Gradle plugin (ADR-0008, "Alternatives
    considered").
- **Fallback: cargo-ndk.** cargo-ndk 4.1.2 (Apache-2.0 OR MIT), only if S8
  finds plain Cargo impractical. It's installed with
  `cargo install --locked cargo-ndk@4.1.2` and called with `-P 29` and an
  explicit `ANDROID_NDK_HOME`: by default it targets API 21 and picks the
  highest-versioned NDK it finds.
- **Working directory.** Cargo reads `.cargo/config.toml` from the
  directory it runs in and every directory above it, and rustup picks
  `rust-toolchain.toml` the same way, never from the manifest's
  directory. So every cargo command runs from `native/` (the Gradle task
  sets it as the working directory), never from the repository root with
  `--manifest-path native/Cargo.toml`, which would skip
  `native/.cargo/config.toml` and its linker flags. Commands on the fuzz
  workspace run from `native/` with `--manifest-path fuzz/Cargo.toml`,
  and name the dated nightly explicitly when they compile
  (`cargo +nightly-YYYY-MM-DD …`).
- **Linker arguments.** `-Wl,--build-id=sha1` and
  `-Wl,-soname,lib<name>.so`, from the bridge crate's `build.rs`
  (`cargo:rustc-cdylib-link-arg`). Rust gives a `cdylib` no SONAME. The
  NDK's build-system guide requires `-Wl,-soname`, and without one bionic
  falls back to the file name.
  - NDK r28 and later link 64-bit libraries with 16 KB page alignment by
    default: clang's default covers arm64 and x86_64, and 32-bit ARM keeps
    4096. So for `armv7-linux-androideabi`, `native/.cargo/config.toml`
    also passes `-C link-arg=-Wl,-z,max-page-size=16384` and
    `-C link-arg=-Wl,-z,common-page-size=16384`.
  - CI verifies the alignment of every ABI rather than trusting it, and
    S8 checks all three.
- **Release profile.** Debug and test builds use a cheaper profile.

  ```toml
  [profile.release]
  opt-level = 3
  lto = "thin"                # or "fat": S8 chooses by size and build cost
  codegen-units = 1
  debug = "line-tables-only"
  strip = "none"              # AGP strips and extracts native debug symbols
  panic = "unwind"
  overflow-checks = true
  ```

- **Reproducibility.** Paths are remapped with `--remap-path-prefix` (the
  workspace, `CARGO_HOME`, `RUSTUP_HOME`), so panic locations and debug
  info carry no home directory. The release profile adds
  `trim-paths = "object"` once the pin is 1.101 or later. S8 checks that
  two clean builds give identical `.so` files.
- **Packaging (`app`).** The `aegis.android.application` convention plugin
  sets `app`'s NDK settings, and `app`'s build file never does
  (`docs/01-architecture.md`, "Convention plugins").
  - Leave `packaging.jniLibs.useLegacyPackaging` unset, so libraries are
    stored uncompressed and page-aligned at minSdk 29, and never set
    `android:extractNativeLibs`.
  - `ndk.abiFilters` lists exactly the NFR-COMP-02 ABIs. That also stops
    the x86 copies of all three third-party libraries from shipping
    ("Status").
  - `release { ndk.debugSymbolLevel = SYMBOL_TABLE }` puts
    `native-debug-symbols.zip` in the AAB for Play.
  - AGP's default rules (`proguard-android-optimize.txt`:
    `-keepclasseswithmembernames … native <methods>`) keep the names of
    native methods and their classes. They don't stop R8 from removing a
    native method that Kotlin never calls, and `RegisterNatives` in
    `JNI_OnLoad` then fails, so the library doesn't load. P0.10 adds a
    keep rule (or a Jetpack `@Keep`) for the JNI-backed class and all its
    native methods. Rust never calls into Java, so nothing else on the
    native side needs keeping (`docs/05-release.md`, "Build types and
    R8").
  - The Kotlin reference implementation ships in release builds too, as
    the fallback (the **Kotlin fallback** rule in "Safety rules"), so R8
    must keep it as well. P0.10 adds any keep rules it needs.
- **Size.** Each ABI's `.so` counts toward NFR-SIZE-01 (≤ 30 MB per ABI
  split). S8 measures it.
- **Host tools** (cargo-deny, cargo-vet, cargo-llvm-cov, cargo-fuzz, a
  notices generator) install with
  `cargo install --locked <tool>@<exact version>`, or in CI with a
  SHA-pinned action that verifies checksums. Never `curl … | sh`, and
  never from inside the Gradle build.
  - A Docker action that downloads its tool without checking a checksum
    doesn't qualify. EmbarkStudios/cargo-deny-action v2.1.1 is one.
  - Newest releases on 2026-11-11, for P0.10 to pin: cargo-deny 0.20.2,
    cargo-vet 0.10.3, cargo-llvm-cov 0.9.1, cargo-fuzz 0.13.2.
- **Developers install rustup themselves,** then install the pinned
  toolchain with `rustup toolchain install` (no argument) in `native/`
  before building (`CONTRIBUTING.md`). `rust-toolchain.toml` then selects
  it; the Gradle build never installs it ("Build integration" above).
- **CI provisioning.** Once `native/` exists, every CI job that assembles
  the app, including CodeQL's `java-kotlin` build, installs the pinned
  toolchain, its targets and the NDK.
- **Play policy** (`docs/03-platforms.md`, "Play policy constraints";
  `docs/permissions-and-policy.md`).
  - Play requires apps targeting API 35 or higher to support 16 KB page
    sizes on 64-bit devices. Aegis targets API 37, and it already ships
    third-party native code ("Status"). Android's page-size guide, checked
    on 2026-11-11, says updates that don't comply can't be released from
    2027-02-01; confirm the date in Play Console.
  - Native code ships only inside the APK or AAB (the **Loading** rule in
    "Safety rules").
  - Native code adds no permission and no exported component.

## Supply chain

A summary. The full rules are in `docs/02-dependency-policy.md` ("Rust
crates"). Gradle's dependency verification and licensee see only
Gradle-resolved artifacts, so Cargo needs its own counterparts
(NFR-SEC-07).

- **Pinned and verified.** The committed `native/Cargo.lock` is Cargo's
  counterpart of `gradle/verification-metadata.xml`: it pins every crate's
  checksum. Every cargo command that resolves dependencies, in CI and in
  the Gradle task, runs with `--locked` (or `cargo fetch --locked`, then
  `--frozen`, or offline for `cargo fuzz run`: "Gates"). Review a
  `Cargo.lock` diff like a verification-metadata diff.
- **One place for versions.** `[workspace.dependencies]` in
  `native/Cargo.toml`, with exact `=x.y.z` versions, is the counterpart of
  the version catalog. Member crates write `{ workspace = true }`, never
  their own version, git or path source.
- **Sources:** crates.io only. `deny.toml`'s `[sources]` denies unknown
  registries and git sources (cargo-deny only warns by default).
- **Licenses** (cargo-deny's `[licenses]`).
  - Crates linked into a shipped `.so` use exactly the existing allowlist,
    `ALLOWED_SPDX`: Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause.
  - Build-time-only crates (proc-macros and build-dependencies) may also
    use Unicode-3.0 (decided by the owner on 2026-11-11). For example,
    `unicode-ident`, which `jni` pulls in through `proc-macro2`, is
    `(MIT OR Apache-2.0) AND Unicode-3.0`.
  - cargo-deny can't tell a build-only crate from a linked one: its
    `allow` list applies to the whole graph, and proc-macro crates are
    ordinary dependencies in Cargo's graph. So `allow` stays exactly
    `ALLOWED_SPDX`, and each build-only crate that needs Unicode-3.0
    (today `unicode-ident`) gets a per-crate `[[licenses.exceptions]]`
    entry under the owner's 2026-11-11 decision.
  - A CI check confirms that no excepted crate is linked into a shipped
    `.so`: for each Android target,
    `cargo tree --locked -e normal,no-proc-macro -i <crate>` with
    `--target <triple>` finds nothing. P0.10 adds the exceptions and the
    check.
  - **The toolchain exception** (decided by the owner on 2026-11-11). Two
    parts of every Aegis `.so` aren't in the graph cargo-deny checks: the
    Rust standard library, whose Unicode tables are Unicode-3.0 (per the
    toolchain's `COPYRIGHT-library` file), and the NDK's LLVM runtime that
    is statically linked in (libunwind and the compiler-rt builtins,
    Apache-2.0 WITH LLVM-exception). They are a documented exception,
    re-checked by hand on every Rust or NDK bump against the toolchain's
    `COPYRIGHT-library` file and the NDK's notices, and their notices go
    in the open-source licenses screen (P7.4). The build-only Unicode-3.0
    decision for crates stays as it is.
  - Any other exception needs the owner's approval, per crate, like
    SQLCipher's.
- **Advisories:** RustSec. Yanked crates are denied, and every ignore
  needs a reason.
- **Bans:** network, HTTP and TLS crates; crypto and hashing crates;
  memory-mapping and code-loading crates; and telemetry crates. The planned
  list is in `docs/02-dependency-policy.md` ("cargo-deny"). Crates that
  `jni` depends on, such as `log`, are never banned.
- **Audits:** cargo-vet in `native/supply-chain/`. It imports audits from
  Google, Mozilla and the Bytecode Alliance; crates in the shipped `.so`
  need `safe-to-deploy`, and build and dev crates `safe-to-run`. CI runs
  `cargo vet --locked`, and a new exemption needs the owner's approval.
- **Build-time code.** `build.rs` scripts and proc-macros run on the build
  machine. A new one is reviewed, and one that compiles C or C++ needs the
  owner's approval.
  - **`libfuzzer-sys`** (approved by the owner on 2026-11-11, for fuzzing
    only). cargo-fuzz targets depend on it, and its `build.rs` compiles
    libFuzzer's C++ sources. Its crates.io license is
    `(MIT OR Apache-2.0) AND NCSA` (0.4.13, checked 2026-11-11). It is
    allowed only in `native/fuzz/` and is never linked into a shipped
    `.so`. `native/fuzz/deny.toml` allows NCSA for fuzz-only crates, and
    cargo-deny and cargo-vet check `native/fuzz/` with its own
    configuration ("Gates"). P0.10 re-checks these facts.
- **No configuration overrides** (approved by the owner on 2026-11-11, and
  widened on 2026-11-12). These can swap in other code or other programs,
  and some take effect even during `cargo tree` and `cargo metadata`. In
  `native/` and in spike code under `spikes/`, no Cargo manifest or
  `.cargo/config.toml` uses:
  - `[patch]`, `[replace]`, `[source]` replacement or `paths` overrides
  - `[build] rustc`, `rustdoc`, `rustc-wrapper` or
    `rustc-workspace-wrapper`
  - `[target.<triple>] runner`, or `[env]`
  - registry credential providers: `[registry] global-credential-providers`
    or `[credential-alias]`
  - a top-level `include`

  No `rust-toolchain.toml` has a `path` key either, and
  `[target.<triple>] linker` stays allowed, since the Android targets need
  it.
- **Updates.** Dependabot's `cargo` (directories `/native` and
  `/native/fuzz`) and `rust-toolchain` ecosystems, with a cooldown, added
  in P0.10, not before: the directories don't exist yet. Once the pin is
  1.100 or later,
  `.cargo/config.toml` sets `[registry] global-min-publish-age = "7 days"`.
- **Open-source notices.** licensee's `artifacts.json` covers only Gradle
  artifacts. Crates linked into a `.so` need a Cargo-side notices
  generator (for example cargo-about, whose license is checked before
  use). It doesn't see the Rust standard library or the NDK's LLVM
  runtime, whose notices come from the toolchain's `COPYRIGHT-library`
  file and the NDK's notices (the toolchain exception above). All of them
  are merged into the same licenses screen (P7.4).

## Gates

**None runs yet: they start with P0.10.** Once `native/` exists, they run
on every PR, except where the table says otherwise. Run the cargo commands
from `native/`. `docs/04-quality.md` ("Build checks", "CI (GitHub
Actions)") lists them with the Kotlin gates.

| Gate | Command |
| :- | :- |
| Format | `cargo fmt --all --check` |
| Lints | `cargo clippy --locked --workspace --all-targets -- -D warnings` |
| Host tests | `cargo test --locked --workspace` |
| 32-bit host tests | `cargo test --locked --workspace --exclude <each bridge crate> --target i686-unknown-linux-gnu`: the core crates with a 32-bit `usize`, as on armeabi-v7a, which no device class in the matrix runs (`docs/04-quality.md`, "Device matrix"). CI installs a 32-bit libc and linker (for example `gcc-multilib`); locally the test is optional (`CONTRIBUTING.md`) |
| Coverage | `cargo llvm-cov --locked --workspace --exclude <each bridge crate> --fail-under-lines 80` (NFR-MAINT-01 for core crates; bridge crates run only through JNI) |
| Licenses, bans, advisories, sources | `cargo deny --locked check`, plus the license-exception check in "Supply chain" |
| Audits | `cargo vet --locked` |
| Fuzz smoke (stable) | a `cargo test` target in each core crate replays every committed corpus file and runs a time-boxed property test (for example proptest) through the crate's fuzz entry function, per PR; P0.10 chooses the property-test crate |
| Fuzz and Miri (dated nightly) | `cargo +nightly-YYYY-MM-DD fetch --locked --manifest-path fuzz/Cargo.toml`, then `CARGO_NET_OFFLINE=true cargo +nightly-YYYY-MM-DD fuzz run <target>` with sanitizers ("The fuzz workspace" below), and `cargo +nightly-YYYY-MM-DD miri test --locked` on core crates, on a schedule |
| Native packaging | every packaged `.so`: 16 KB LOAD alignment, the RELRO rule and a build ID; for Aegis's own libraries also a SONAME and only `JNI_OnLoad` exported; `zipalign -c -P 16 -v 4` on the APK |
| Device | the instrumented smoke tests on API 29 and API 37 emulators, plus a 16 KB page-size emulator image (API 35 or later) |
| CodeQL | add `rust` (build mode `none`) to `codeql.yml`; CodeQL's Rust support has been GA since CLI 2.23.3 (2025-10-14) |
| Kotlin boundary | Jazzer harnesses for the adapter's decoder and for the main-process validation of `:parser` results; malformed-encoding tests for the decoder; differential tests (A6) |

- **The dated nightly** (decided by the owner on 2026-11-11). A pinned,
  dated nightly toolchain runs only the fuzz and Miri jobs, never a build
  that ships. cargo-fuzz and Miri need nightly, and `native/fuzz/` has its
  own `rust-toolchain.toml` for it. This is an exception to ADR-0007's
  rule that tools stay on stable releases, recorded in ADR-0008. The
  stable smoke test runs on every PR, and the nightly runs longer on a
  schedule, which needs a scheduled workflow that doesn't exist yet
  (`docs/04-quality.md`, "Not in CI yet").
- **The fuzz workspace** has its own `Cargo.lock`, `deny.toml` and
  cargo-vet configuration, so the supply-chain gates also run on it:
  `cargo deny --locked --manifest-path fuzz/Cargo.toml check` and
  `cargo vet --locked --manifest-path fuzz/Cargo.toml`. The scheduled fuzz
  job runs `cargo fetch --locked` on it, then `cargo fuzz run` with
  `CARGO_NET_OFFLINE=true`, so nothing new resolves even if cargo-fuzz
  doesn't pass `--locked` through to Cargo. P0.10 confirms the flags.
- **Miri runs on core crates only.** It can't run code that calls through
  FFI, so the bridge crates are covered by the instrumented and
  differential tests.
- **The RELRO rule** passes when a library has no `GNU_RELRO` segment, when
  its RELRO end is 16 KB-aligned, or when RELRO fills the rest of its LOAD
  segment.
- **Today's third-party libraries** pass the checks that apply to every
  `.so`. On all four ABIs they ship, every LOAD segment of SQLCipher's,
  DataStore's and Compose's libraries is 16 KB-aligned, each passes the
  RELRO rule, and each has a GNU build ID (checked with readelf on
  2026-11-11). DataStore's library has no SONAME, and SQLCipher's exports
  about 488 dynamic symbols, so those two checks cover only Aegis's own
  libraries.
- **What the Kotlin gates don't see.** Kover and licensee don't see Rust,
  so cargo-llvm-cov and cargo-deny stand in. The decoder lives in an
  Android adapter module, which the Kover gate doesn't cover today (open
  decision #8, `docs/00-overview.md`, "Open decisions").
- **HWASan** runs need a debuggable variant, an arm64 device on Android 14
  or later, and a nightly Rust toolchain (`-Zsanitizer=hwaddress`, with
  `-Zbuild-std` recommended), which the dated-nightly exception (fuzz and
  Miri only) doesn't cover. So they aren't in CI yet. The hooks block
  `debuggable` in production manifests, so a sanitizer variant (a backlog
  item in `docs/roadmap.md`) needs the owner's approval, and so does
  extending the nightly exception to it.
- **Never weaken a gate** (`docs/02-dependency-policy.md`, "The rule"): no
  `#[allow]` of a denied lint without the owner's approval (the `build.rs`
  `print_stdout` allowance in "Safety rules" is the one documented
  exception), no skipped check, and no `cargo update` without review.

## Threats and review triggers

A summary; `docs/threat-model.md` has the rows ("B3. Threats and
mitigations") and the triggers ("B4. Review triggers").

- **Memory safety inside `:parser`.** Native code brings back a
  memory-safety surface: the bridge crates' `unsafe` and the dependencies,
  including any C a `build.rs` compiles. It runs only in `:parser`, which
  has no permissions, no network access and no file-system access. Scudo
  (Android 11 and later, except on low-memory devices) aborts on heap
  corruption it detects. GWP-ASan only detects: from Android 14 it samples
  about 1% of launches in recoverable mode. A crash there is contained:
  the scanner re-runs the file once with the Kotlin reference, and the
  existing *Unscannable* rule applies only if that fails too (the
  **Kotlin fallback** rule in "Safety rules"; `docs/threat-model.md`, "B2.
  Trust boundaries").
- **Results from `:parser`.** The main process's validation of the AIDL
  results from `:parser` reads data that a compromised `:parser` controls,
  so it is the parser at the `:parser` boundary, with its own limits and a
  Jazzer harness. The JNI adapter's decoder runs inside `:parser`, so it
  catches bad encodings from a buggy Rust parser, not from a compromised
  one ("JNI bridge").
- **Build-time code execution.** `build.rs` scripts and proc-macros run
  with the developer's or CI's privileges, and Cargo doesn't sandbox them.
  On 2026-08-20 the Rust Security Response Team confirmed that the
  `proc-macro1` crate's build script downloaded a malicious payload, and
  three crates were briefly republished to depend on it. Committed
  `Cargo.lock`, `--locked`, cargo-vet audits, the publish-age cooldown and
  review of every new build script or proc-macro reduce this. CodeQL's
  Rust analysis (build mode `none`) also runs build scripts and compiles
  macro code, so the same code runs in that CI job. Cargo and rustup
  configuration can swap in other code or programs too, which is why the
  overrides in "Supply chain" are forbidden.
- **Rust outside `:parser`.** In the main process a native crash is an app
  crash; in `:shield` it is a Shield outage that has to fail open
  (FR-NET-09). Each needs its own ADR (A5).
- **Executable code.** A downloaded native library would break Play
  policy, and executable content in a bundle would bypass ADR-0006's
  signed-data model. Libraries load only from the APK ("Safety rules").
- **Panic text.** Input-derived text in a panic message can reach
  tombstones under `panic = "abort"`, so it is never formatted into one
  (`docs/privacy.md`, "Logging").

Each of these is a review trigger: update `docs/threat-model.md` and ask
`security-reviewer` for a review when one of them happens:

- a new `unsafe` block, function, impl or trait
- a new bridge entry point
- a new crate
- a new `build.rs` or proc-macro
- any change to a `rust-toolchain.toml`, `.cargo/config.toml`,
  `deny.toml` or `supply-chain/**` file
- Rust outside `:parser`

A new or changed result encoding is a new parser, which
`docs/threat-model.md` ("B4. Review triggers") already lists.

## Open questions

S8 and S4 answer most of these (`docs/roadmap.md`, "Technical spikes"):

- **The NDK pin** (S8): r30 LTS against AGP 9.5's default, 28.2.13676358.
- **The `jni` version** (S8). On 2026-11-11 the newest release is 0.22.4;
  0.22.0 and 0.22.1 are yanked.
- **The LTO mode** (S8): thin or fat, by size and build cost.
- **The `.so` size per ABI** (S8), against NFR-SIZE-01.
- **The JNI call overhead** (S8), the cost one coarse call adds.
- **`CARGO_BUILD_JOBS`** (S8): a value that fits the owner's 15 GB machine
  beside Gradle and the emulator.
- **The `:parser` host module** (P1.14): which module declares the parser
  service, and so holds the `external fun` declarations and the decoder.
  If P0.10 comes first, it packages the hello-JNI library in `app` and
  loads it from an isolated service declared only in `app`'s androidTest
  manifest. The first Rust-backed task moves the library to `:parser`'s
  host module.
- **The A3 thresholds:** at least 1.5× faster or 25% lower peak memory
  are proposed. The owner confirms them when accepting ADR-0008, with S4's
  Rust arm as data.
- **The peak-memory metric** (S4): NFR-PERF-04 names none. S4 proposes
  one, native allocations included (for example PSS from
  `dumpsys meminfo`, or memcg anonymous memory plus swap), including
  whether it sums the main process and `:parser`, and the owner confirms
  it.
