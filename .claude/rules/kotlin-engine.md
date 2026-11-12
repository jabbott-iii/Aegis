---
paths:
  - "engine/**/*.kt"
  - "shield/dns/**/*.kt"
  - "ai/guard/**/*.kt"
  - "intel/client/**/*.kt"
  - "core/model/**/*.kt"
  - "core/common/**/*.kt"
---

# Rules for engine and core Kotlin

These modules decide verdicts and parse hostile data, so they must be
deterministic, fast to test, and safe.

- **Pure Kotlin where specified.** `engine:apk`, `engine:signatures`,
  `engine:heuristics`, `shield:dns`, `core:model`, and `core:common` must
  not import `android.*` or `androidx.*`.
  - Put platform calls behind an interface whose adapter lives in
    `engine:scanner`, `shield:vpn`, or `app`.
  - These six must apply `aegis.jvm.engine` (only `core:model` and
    `core:common` exist so far).
  - The `checkModuleGraph` CI gate fails if one doesn't, if one applies an
    Android plugin, or if one reaches an Android module or library on a
    production classpath, even transitively.
  - Tests may use Android libraries (such as Robolectric), but a pure
    module can't declare a dependency on an Android module in any
    configuration, including tests.
  - Whether `ai:guard` can be pure is still open (`docs/01-architecture.md`,
    "Dependency rules").
- **Native code stays out of the pure modules** (ADR-0008, planned). When
  a workload is admitted for Rust (`docs/06-native-code.md`, "Layout"):
  - The pure module keeps the interface and the Kotlin reference
    implementation, which JVM unit tests, fakes in `testing:common`, and
    the differential tests use. It never declares `external fun` and never
    calls `System.loadLibrary`.
  - The Kotlin reference also ships in release builds, with the keep
    rules it needs. When `:parser` dies during a native call or the
    library fails to load, the scanner re-runs that file once with it in
    a fresh `:parser`, and a caught Rust panic gets the same one-time
    re-run (`.claude/rules/rust-native.md`).
  - The JNI-backed implementation (the `external fun` declarations, the
    `System.loadLibrary` call, and the result decoder) lives in the
    Android adapter module that hosts the process. For `:parser`, P1.14
    decides which module that is.
  - Native calls run on an injected dispatcher (for example a
    `limitedParallelism` view), one coarse call per job. Decode the result
    once into Kotlin types, and map status codes to
    `ParseResult.Rejected(reason)`. A caught panic's status code maps to
    a `RejectReason` only if the Kotlin re-run also fails.
  - For `:parser`, the adapter decodes the result inside `:parser`, and
    only the plain feature structs cross AIDL. The main process validates
    every AIDL result from `:parser` with limits before using it
    (`.claude/rules/untrusted-input-parsers.md`).
  - Coroutine cancellation doesn't stop native code, and neither does
    `runInterruptible`. Pass the remaining time budget (in nanoseconds)
    and a cancel handle into every call, and set the handle from the
    cancellation path.
  - The build doesn't check any of this yet. A later `checkSourceRules`
    extension (P0.10) may restrict `external fun` and `System.loadLibrary`
    to the adapter files; until then it is checked in review.
- **Explicit API mode.** Every public declaration needs an explicit
  visibility and return type. Keep the public surface small and prefer
  `internal`.
- **No `!!`,** no unchecked casts on untrusted data, and no `lateinit` for
  state that can be missing.
- **Inject time and concurrency.** Take a `Clock` or time-source parameter,
  and inject `AegisDispatchers` from `core:common` (or a
  `CoroutineDispatcher` taken from it).
  - Never call `System.currentTimeMillis()`, `Dispatchers.IO`, or
    `GlobalScope` directly.
  - Never use `runBlocking` in main sources.
- **What the build enforces today:**
  - **`checkSourceRules`:** this CI gate scans every module's non-test
    sources, except the `testing:*` helpers.
    - It fails on `!!` under `engine/`, `shield/`, `ai/`, `intel/`,
      `core/security/`, `core/common/`, and `core/model/`.
    - Everywhere it scans, it also fails on
      `Dispatchers.IO`/`Default`/`Main`/`Unconfined`, `GlobalScope`,
      `runBlocking`, and direct logging.
    - The app's `LogcatSink` may log, and its `DispatchersModule` may name
      `Dispatchers.*`. Nothing else is exempt.
  - **`aegis.jvm.engine`:** adds explicit API mode, `allWarningsAsErrors`,
    and the Kover ≥ 80% line-coverage gate, but only to the six pure
    modules. The other modules this rule covers (`engine:scanner`,
    `engine:ml`, `intel:client`, and `ai:guard` unless it becomes pure) get
    none of the three, whether they apply `aegis.android.library` or
    `aegis.jvm.library`.
  - **NFR-MAINT-01 for those other modules:** how to enforce it is an open
    owner decision (`docs/00-overview.md`, "Open decisions" #8). Ask the
    owner before you create the first of them, and follow this rule by hand
    until the build enforces it.
  - **Everything else in this rule is checked in review.** That includes
    unchecked casts, `lateinit`, the clock and `System.currentTimeMillis()`,
    cancellation, typed results, deterministic verdicts, evidence bounds,
    and memory budgets.
- **Cancellation.** Long loops (hashing, parsing, scanning) check
  `ensureActive()` or `isActive` at chunk or entry boundaries. Hashing
  streams 1 MiB chunks and never loads a whole APK into memory.
- **Typed results at module boundaries.**
  - Use sealed result types.
  - Exceptions are for programmer errors only.
  - Parsers return `ParseResult.Rejected(reason)` and never throw on
    malformed input.
- **Deterministic verdicts.** Detectors emit
  `Signal(detectorId, ruleId, strength, evidence)`.
  - Only `VerdictAggregator` maps signals to verdicts, using the precedence
    table in `docs/features/malware-detection.md` ("Verdict aggregation").
  - No randomness, and nothing that depends on the network.
- **Evidence is bounded and human-readable.** Keep evidence strings to 256
  Unicode scalar values or fewer (at most 1,024 UTF-8 bytes), and never
  include raw file, message, or page content.
- **Memory budgets** (NFR-PERF-04): 150 MB or less for scan peaks, and
  60 MB or less for the Shield at steady state. Prefer memory-mapped sorted
  hash arrays for large sets.
  - Native allocations count. Measure peak memory including native
    allocations, with the same metric for both implementations (for
    example PSS from `dumpsys meminfo`, or memcg anonymous memory plus
    swap), not the Java heap alone. NFR-PERF-04 doesn't define a metric
    yet: S4 proposes one and the owner confirms it.
- **Tests.**
  - Unit-test every public function.
  - Coverage must be at least 80% (NFR-MAINT-01). `./gradlew koverVerify`
    checks it for the `aegis.jvm.engine` modules only.
  - Use fakes over mocks for engine collaborators.
