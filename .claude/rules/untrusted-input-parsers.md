---
paths:
  - "engine/apk/**"
  - "shield/dns/**"
  - "ai/guard/**"
  - "intel/client/**"
  - "app/src/main/**/share/**"
  - "native/crates/**"
  - "native/jni/**"
---

# Rules for untrusted input and parsers

Everything parsed here is attacker-controlled: APKs, ZIPs, binary XML, DEX,
ELF, DNS packets, QR payloads, shared text and media, and bundle manifests
before their signature is verified. See `docs/threat-model.md` B2 and B3.
Rust parsers under `native/` (planned, ADR-0008) follow the same rules, plus
the native ones below.

- **Hard limits, enforced before allocating.** Validate every length field
  against the remaining input before you allocate or read.
  - **ZIP:** at most 20k entries, at most 2 GB uncompressed in total,
    compression ratio of 100:1 or less, and a 30 s wall clock per APK.
  - **DNS:** names of 255 bytes or less, labels of 63 bytes or less, and a
    compression-pointer hop cap with loop detection.
- **No unbounded recursion.** Every nested structure (archives in archives,
  compression pointers, DEX type chains) needs a depth cap.
- **Reject, don't repair.** Return `ParseResult.Rejected(reason)` for
  anything malformed. Never fall back to a lenient parse of hostile input.
- **Isolation.** APK, DEX, archive, and media parsing runs in the `:parser`
  service (`android:isolatedProcess="true"`). The parser receives
  `ParcelFileDescriptor`s and returns plain feature structs over AIDL, never
  raw bytes or file paths.
  - Rust that parses hostile input runs only in `:parser` too
    (`docs/06-native-code.md`, "Admission criteria", A5).
- **Rust parsers** (planned; `docs/06-native-code.md`, "Safety rules" and
  "JNI bridge"):
  - **The same limits, enforced in Rust before allocating.** Parser crates
    deny clippy's `indexing_slicing` and `arithmetic_side_effects`, and
    parser and bridge crates deny `as_conversions`, so use `get`, checked
    arithmetic, and typed errors. Convert lengths, offsets, and
    descriptors from Java (`jint`, `jlong`) and from the input with
    `usize::try_from` or `u32::try_from`, never `as`, and return a status
    code for a negative or out-of-range value. Use `try_reserve` for
    buffers whose size comes from the input.
  - **Allocation failure and stack overflow abort the process,** and
    `catch_unwind` can't catch them. Parse iteratively, or with explicit
    depth limits sized against the thread's stack. That is why hostile
    input is parsed natively only in `:parser`, where a crash is
    contained. The scanner then re-runs the file once with the Kotlin
    reference implementation in a fresh `:parser`, and reports
    *Unscannable* only if that fails too (`.claude/rules/rust-native.md`).
  - **Input:** Rust borrows the file descriptor for the call and reads it
    with `read_exact_at` into bounded buffers. Never `mmap` a passed file
    descriptor. Text arrives as UTF-8 bytes, never as JNI's modified UTF-8
    strings.
  - **Every call takes limits, a time budget, and a cancel handle.** The
    budget crosses as the remaining nanoseconds, and Rust computes its own
    monotonic deadline from it. Check the deadline and the cancel handle
    in every loop.
  - **Errors are typed status codes,** which Kotlin maps to
    `ParseResult.Rejected(reason)`. A caught panic's status code first
    gets the same one-time Kotlin re-run as a crash, and maps to a
    `RejectReason` only if that fails too. No input data in panic,
    `assert!`, `expect`, or `unwrap` messages.
- **Results from `:parser` are hostile.** The Kotlin JNI adapter inside
  `:parser` decodes the Rust bridge's versioned `byte[]` with its own
  limits into the existing plain feature structs, returning
  `ParseResult.Rejected` on a bad encoding. Only those structs cross AIDL.
  - The main process validates every AIDL result from `:parser` with
    limits (counts, lengths, enum ranges, evidence capped at 256 Unicode
    scalar values, at most 1,024 UTF-8 bytes) before using it. That validation
    is the parser at the `:parser` boundary that `docs/threat-model.md`
    lists, and it has a Jazzer harness.
  - A compromised `:parser` controls everything it returns, which is why
    the main-process validation is the boundary.
- **Intel bundles:** verify the signature, then check part hashes, then
  parse. Nothing in a bundle is parsed until `core:security` has verified
  `manifest.sig` against the pinned keys and delegation record (ADR-0006).
- **Text inputs** (shared text, notifications, QR codes) are analyzed only
  in memory.
  - Never write them to disk, logs, or the database (NFR-PRIV-03).
  - Normalize Unicode for matching, but keep the original string for
    hidden-character detection.
- **Never execute or load analyzed content.**
  - No `DexClassLoader` on scanned files.
  - No `System.load` or `dlopen` of native libraries found in scanned
    files.
  - No `WebView` rendering of scanned URLs.
  - No network fetch of a URL being checked.
- **Every parser gets a Jazzer fuzz harness** in the same change, plus
  regression fixtures for every bug found (`docs/04-quality.md`, "Test
  layers").
  - A Rust parser also gets a cargo-fuzz target in `native/fuzz/`, so
    every side is fuzzed: the Rust parser by its target, and the Kotlin
    decoder and the main-process validation by their Jazzer harnesses.
