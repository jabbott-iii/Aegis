# Subsystem: `engine:apk` — APK, ZIP, binary XML and DEX parsing

Parses untrusted APKs and archives, and returns feature structs, never raw
content. It runs in the `:parser` process (`android:isolatedProcess="true"`),
which has no permissions, no network access and no file-system access.
Input arrives as `ParcelFileDescriptor`s over AIDL, so a crash or an exploit
there is contained (`AGENTS.md` rule 6, NFR-SEC-02). It's one of the six pure
Kotlin/JVM modules: no `android.*` or `androidx.*` imports, and it must
apply `aegis.jvm.engine`. Its behavior is specified in
`docs/features/malware-detection.md` ("Static features (`engine:apk`, in
`:parser`)"). Nothing is built yet. Spike S4 chooses the parser and gates
P1.14 and P6.1. Phase 1 builds the `:parser` process and the ZIP layer for
the file scans (`docs/roadmap.md`, P1.14), and Phase 6 builds the binary
manifest, DEX and native features (FR-DET-03, P6.1). No Rust exists. A
Rust implementation of the Phase 6 parsing is planned only if S4 and
ADR-0008 (*Proposed*) admit it ("Native implementation (Rust, planned)").

## Contents

| Module or component | Provides |
| :- | :- |
| `ApkAnalyzer` | Parses an untrusted APK (the base APK and its splits) inside `:parser`, with size, entry and time limits. Returns feature structs, never raw content (`docs/01-architecture.md`, "Components") |
| ZIP layer | Entry count, compression ratios, nested APK, DEX or JAR files in `assets/` or `res/raw`, and unusual entry names |
| Binary manifest | A full parse, including what the `PackageManager` view omits, such as `<queries>`, aliases and exported flags |
| DEX | The string table plus method and type references, with no full decompilation. Flags cover dynamic code loading, reflection density, `Runtime.exec`, accessibility gesture APIs, overlay window types, SMS APIs, crypto-mining strings and known packer stubs |
| Native | ELF headers and the imported and exported symbols of the scanned app's `.so` files, plus known native packer names |

The `:parser` process holds the APK, ZIP, DEX, manifest and media parsers
and the feature extraction. Media parsing for the synthetic-media check
runs there too (`ai-guard.md`).

## Output

- **A sparse feature vector plus human-readable evidence strings.** Evidence
  is bounded (at most 256 Unicode scalar values per string, and at most
  1,024 UTF-8 bytes, truncated on a scalar boundary) and never includes raw
  file content.
- **Plain structs over AIDL.** The parser returns plain feature structs,
  never raw bytes or file paths. The main process validates every result
  with limits (counts, lengths, enum ranges, evidence within the cap above)
  before using it, because a compromised `:parser` controls what it returns
  (`engine-scanner.md`, "Pipeline").
- **Who uses it:**
  - the ML classifier's features (`engine-detection.md`);
  - heuristic rules that need the static stage, such as H-DROP-01's
    embedded APK or DEX in assets (`engine-detection.md`);
  - the AI SDK fingerprints, which are DEX type prefixes and native library
    names detected in the static stage (AI-2, `ai-guard.md`).
- **A rejection becomes a verdict.** When a limit is exceeded, the parser
  returns `ParseResult.Rejected(reason)` (`core-common-and-model.md`), and
  the verdict is *Unscannable*: informational on its own, *Suspicious* if
  the app is also sideloaded (`docs/features/malware-detection.md`,
  "Verdict aggregation").

## Rules

From `.claude/rules/untrusted-input-parsers.md`, which applies to
`engine/apk/**`:

- **Hard limits, enforced before allocating.** Validate every length field
  against the remaining input before allocating or reading.
- **No unbounded recursion.** Every nested structure (archives in
  archives, DEX type chains) has a depth cap.
- **Reject, don't repair.** Anything malformed is `Rejected`. Never fall
  back to a lenient parse of hostile input.
- **Never execute or load analyzed content.** No `DexClassLoader` on
  scanned files.
- **Every parser gets a Jazzer fuzz harness** in the same change, plus
  regression fixtures for every bug found.

From `.claude/rules/kotlin-engine.md`: explicit API mode, no `!!` (which
`checkSourceRules` enforces under `engine/`), injected clock and
dispatchers, and cancellation checks at entry boundaries.

For Rust code (planned), `.claude/rules/rust-native.md` applies to
`native/**`, and the untrusted-input rules also cover `native/crates/**`
and `native/jni/**`. The same limits hold, and analyzed content is still
never executed or loaded. Clippy's denied lints stand in for the `!!` ban:
`unwrap_used`, `expect_used` and `panic` everywhere, plus `indexing_slicing`
and `arithmetic_side_effects` in parser crates. No input data goes into
panic, `assert!`, `expect` or `unwrap` messages, because on Android panic
text can reach the abort message and the tombstone (`AGENTS.md` rule 8;
`docs/06-native-code.md`, "Safety rules").

## Limits

| Limit | Value |
| :- | :- |
| ZIP entries | At most 20,000 |
| Uncompressed size | At most 2 GB in total |
| Compression ratio | At most 100:1 |
| Wall clock | 30 s per APK |
| Nesting depth | A cap on every nested structure; the value isn't set yet |
| Evidence string | At most 256 Unicode scalar values (at most 1,024 UTF-8 bytes) |
| Peak memory | At most 150 MB (spike S4's pass criterion, NFR-PERF-04) |

## Performance (spike S4)

- **The question:** APK and DEX analysis throughput with dexlib2 against a
  custom minimal parser, hashing speed, peak memory on APKs of 150 MB or
  more, and running inside an `isolatedProcess` service.
- **Pass criteria:** the p95 scan of a 100 MB APK takes at most 10 s on a
  mid-range device, and peak memory stays at or below 150 MB.
- **The budget it serves:** a verdict within 10 s of Aegis detecting a new
  or updated app (FR-SCAN-02: p95, 100 MB APK, mid-range device).
- **The dependency:** dexlib2 is the candidate. Its license must pass the
  allowlist (`docs/02-dependency-policy.md`, "License allowlist").
- **The Rust arm** (ADR-0008): a throwaway Rust prototype in the spike's
  own code, built with plain Cargo or cargo-ndk outside Gradle, so it
  doesn't need S8. It's measured next to dexlib2 and the custom Kotlin
  parser on the same corpus and through the same Kotlin entry point, so
  JNI marshalling and copies count. The proposed thresholds, which the
  owner confirms when accepting ADR-0008, are at least 1.5× faster or at
  least 25% lower peak memory, end to end (`docs/06-native-code.md`,
  "Admission criteria"). Native allocations count, so peak memory
  includes them and uses the same metric for every arm (for example PSS
  from `dumpsys meminfo`, or memcg anonymous memory plus swap), not the
  Java heap alone. NFR-PERF-04 defines no metric yet: S4 proposes one and
  the owner confirms it (`docs/06-native-code.md`, "Open questions"). S4
  also records which provider serves `MessageDigest` SHA-256, and the
  inflate throughput.

## Native implementation (Rust, planned)

Nothing here is built, and ADR-0008, which allows Rust, is *Proposed*. The
full rules are in `docs/06-native-code.md`; this section says what they
mean for `engine:apk`.

- **The candidate.** The DEX string, type and method tables, the binary
  XML manifest, and ELF headers and symbols are the main candidate for
  Rust (`docs/06-native-code.md`, "Candidate workloads"). S4's Rust arm
  decides (above). Rust is chosen only if the workload meets every
  admission criterion, and then P6.1 depends on P0.10. The ZIP walk
  (P1.14) is Kotlin first, because inflate is already native (zlib). The
  SHA-256 of contained APKs stays in Kotlin, through `MessageDigest`.
- **The interface and the Kotlin reference stay here.** `engine:apk` keeps
  its Kotlin interface and its Kotlin implementation, which stays the
  reference: JVM unit tests, the fakes in `testing:common` and the
  differential tests use it, and release builds ship it as the fallback
  ("Native failures fall back to Kotlin" below). This module never
  declares `external fun` and never calls `System.loadLibrary`, so it
  stays pure and JVM-testable, and
  `checkModuleGraph`'s list of pure modules doesn't change.
- **The native implementation lives with `:parser`.** The core crate
  `native/crates/apk` does the parsing: `unsafe` is forbidden, it doesn't
  depend on `jni`, and it does no I/O of its own (input arrives as byte
  slices or through a `read_at`-style trait). The bridge crate
  `native/jni/parser` builds `libaegis_parser.so`, which only `:parser`
  loads. It stays thin (argument checks, `catch_unwind`, calls into the
  core crate, the result encoding) and registers its native methods in
  `JNI_OnLoad`. The Kotlin side of the bridge (the `external fun`
  declarations, the `System.loadLibrary` call and the result decoder)
  lives in the Android adapter module that declares the parser service,
  which P1.14 chooses, and runs in `:parser` (`docs/06-native-code.md`,
  "Layout").
- **One coarse call per job.** One synchronous call per file, with no
  callbacks into Java, no Java objects built per finding, and no
  JVM-attached Rust threads. Parallelism stays on the Kotlin side, under
  the scanner's cap of two concurrent analyses (`engine-scanner.md`,
  "Performance"), and native calls run on an injected dispatcher.
- **Input.** A file descriptor from the `ParcelFileDescriptor`. Kotlin
  keeps ownership (`pfd.use { … }`), and Rust borrows it for the call and
  reads it with `read_exact_at` (pread) into buffers bounded by "Limits",
  checked before allocating. Passed descriptors are never memory-mapped,
  because a file truncated underneath raises SIGBUS. Small inputs arrive as
  `byte[]` regions, and text crosses as UTF-8 bytes, never as JNI's
  modified UTF-8 strings.
- **Limits and cancellation.** Every call takes a limits struct with the
  values in "Limits", a time budget, and a cancel handle that Kotlin sets
  from its cancellation path. The budget crosses as the remaining
  nanoseconds, and Rust computes its own monotonic deadline from it. Rust
  checks the deadline and the handle in every loop. Native allocations
  don't count toward the Java heap, so the struct also carries a native
  memory budget in bytes, derived from the peak-memory limit. The core
  crate counts every input-sized reservation against it before
  `try_reserve`, and returns a status code when the budget would be
  exceeded.
- **The result encoding.** One `byte[]` in a compact, versioned,
  length-prefixed encoding with a documented schema and limits: counts,
  lengths, enum ranges, and evidence strings within the cap in "Output".
  It also carries event codes and counts, which Kotlin logs through the
  `core:common` facade; Rust never logs (`docs/06-native-code.md`, "JNI
  bridge").
- **Its decoder is a parser too.** The Kotlin decoder runs in `:parser`,
  in the JNI adapter: it has its own limits, returns
  `ParseResult.Rejected` on a bad encoding, and has a Jazzer harness and
  malformed-encoding tests. It decodes into the same plain feature
  structs, and only those cross AIDL (`docs/06-native-code.md`, "JNI
  bridge"). The main process still validates every AIDL result with
  limits before using it ("Output"); that validation is the parser that
  `docs/threat-model.md` ("B2. Trust boundaries") lists at the `:parser`
  boundary.
- **Errors and crashes.** Rust returns typed status codes, never a panic
  payload, and Kotlin maps each rejection code to
  `ParseResult.Rejected(reason)` (`core-common-and-model.md`, "Parse
  results"). Every profile uses `panic = "unwind"`, and every JNI entry
  point wraps its body in `catch_unwind` and maps a panic to a status code
  (Rust aborts the process when a panic unwinds out of an
  `extern "system"` function). That code isn't a rejection: a caught panic
  gets the same Kotlin re-run as a crash (below). Allocation failure and
  stack overflow can't be caught and kill the process, so sizes are
  checked before allocating, input-sized buffers use `try_reserve`, and
  nested structures are parsed iteratively or with explicit depth limits
  sized against the thread's stack. In `:parser` such a crash is
  contained, and the scanner falls back to the Kotlin reference (below).
- **Native failures fall back to Kotlin** (decided by the owner on
  2026-11-11). When `:parser` dies during a native call, the bridge
  returns a caught panic's status code, or `libaegis_parser.so` fails to
  load (`UnsatisfiedLinkError`, a missing ABI, a `dlopen` failure), the
  scanner re-runs that file once with the Kotlin reference implementation
  in a fresh `:parser` (`docs/06-native-code.md`, "Safety rules"). So the
  Kotlin reference ships in release builds, with the keep rules it needs
  (`app.md`, "Planned").
  - A load failure is logged once, as an event code, through the
    `core:common` facade.
  - When the library fails to load, every file takes the Kotlin path, and
    the dashboard shows degraded protection, an honest status, instead of
    a silent *Unscannable* (`features.md`, "Degraded scanning"). A one-off
    `:parser` death whose Kotlin re-run succeeds isn't degraded
    protection.
  - Verdict rules don't change, and a native failure adds no signal of
    its own. If the Kotlin re-run also fails, the file is *Unscannable*
    and the existing rules apply unchanged ("Output"), including the one
    that makes an *Unscannable* sideloaded app *Suspicious*
    (`engine-scanner.md`, "Verdict aggregation"). Only then does a caught
    panic map to a `RejectReason`.
- **Determinism** (ADR-0005). No `HashMap` iteration order reaches the
  output (`BTreeMap` or sorting instead), and no floating point goes into a
  verdict threshold unless it's proven bit-identical across the three ABIs
  (NFR-COMP-02).

## Tests

- **Fuzzing** (Jazzer): the binary-XML parser, the DEX parser and the ZIP
  walker. A short run on every PR and a long run nightly
  (`docs/04-quality.md`, "Test layers").
- **Rust fuzzing** (planned, with a Rust implementation): the core crate
  exposes a fuzz entry for each of the same parsers as an ordinary
  function. `cargo-fuzz` targets in `native/fuzz/` call those functions
  with sanitizers, and Miri runs on the core crate, both on a pinned dated
  nightly on a schedule. On every PR, a stable `cargo test` target replays
  every committed corpus file and runs a time-boxed property test through
  the same functions (`docs/06-native-code.md`, "Gates"). The Kotlin
  decoder of the result encoding has a Jazzer harness and
  malformed-encoding tests, and the main process's validation of
  `:parser` results has a Jazzer harness, so both the JNI and the AIDL
  boundary are covered.
- **Differential tests** (planned, with a Rust implementation): the Rust
  and Kotlin implementations produce identical features and verdicts on
  the fixture and benign corpora (ADR-0005), on the x86_64 emulator and an
  arm64 device (`testing.md`, "Native code (planned)").
- **Malformed input:** the scanner's zip-bomb and malformed-DEX corpus. A
  fixture zip bomb produces *Unscannable* within 30 s, with no crash in the
  main process, whichever implementation runs.
- **Coverage:** at least 80% line coverage through `aegis.jvm.engine`'s
  Kover gate (NFR-MAINT-01). Kover doesn't see Rust, so the core crate's
  gate is `cargo llvm-cov` with at least 80% line coverage (planned).
- **Detection quality:** at most 0.2% of the benign corpus may hit parser
  limits (`docs/04-quality.md`, "Detection quality").

## Open questions

- **Parser choice:** dexlib2 or a custom minimal parser, decided in S4,
  which also decides whether a Rust implementation is admitted.
- **The module that hosts `:parser`,** and with it the Kotlin side of any
  JNI bridge, is chosen in P1.14.
- **The result encoding's schema** and the decoder's limits are written
  with the Rust implementation, if one is admitted.
