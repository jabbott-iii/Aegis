# Subsystem: `bridge`

`aegis-bridge` (`rust/crates/bridge`) will be the only Rust API that Dart calls. It will expose the
other crates' operations as plain functions and streams whose types the bridge's code generator can
translate, hold the state that outlives one call (the open store, the installed signature bundle,
and the running scan), and turn every crate's error into one code that Dart maps to text. It decides
nothing itself, as ADR-0010 (Rust owns detection and data; Dart owns the screens) intends: every
rule lives in the crate whose spec describes it. ADR-0011 (Dart calls Rust through
`flutter_rust_bridge` 2.13.0, built by the native-assets hook) and ADR-0009 (commit generated code,
and check in CI that it is current) shaped it. `flutter_rust_bridge` isn't approved yet: M1.2 asks
for its register entries, as ADR-0007 (ask before each third-party package) requires. Nothing is
built yet: M1.2 creates the crate with one call, and each later task adds the functions its spec
needs.

## Why this design

Dart can't call Rust functions directly; something has to translate Dart's objects into Rust's
types and back, and run the call on a thread that doesn't freeze the screen. `flutter_rust_bridge`
generates that translation from the Rust function signatures in this crate: Dart bindings in
`lib/platform/rust/` and Rust glue in `src/frb_generated.rs`, both committed.

Keeping every Dart-facing function in one crate has three benefits:

- **One place to review.** A change to what Dart can call is a change to this crate, with its
  regenerated bindings in the same diff.
- **One place for `unsafe` code.** The generated glue is the only `unsafe` code in the workspace,
  and every other crate forbids it (`.claude/rules/rust.md`, **Unsafe policy**).
- **Crates that don't know about Dart.** `aegis-scan` or `aegis-store` can be tested on the host
  with no bridge at all.

What it trades away: each feature adds a thin function here that only forwards to another crate,
and every type that crosses must be one the generator supports, so some types are mirrored here
in simpler form.

## The API

Rust reads no clock and no time zone, so every call that needs a time takes it as milliseconds
since the Unix epoch, and every call that files by date takes the local date Dart computed.

```rust
// Startup (M1.2, M2.7)
pub fn version() -> String;                                  // M1.2's first call from Dart
pub fn init(data_dir: String) -> Result<BundleInfo, AegisError>; // opens the store and the bundle

// Scans (M2.3 to M2.8)
pub fn start_scan(request: ScanRequest, events: StreamSink<ScanEvent>)
    -> Result<ReportId, AegisError>;
pub fn cancel_scan(report: ReportId) -> Result<(), AegisError>;
pub fn record_action(finding: FindingId, action: Action, at_ms: i64) -> Result<(), AegisError>;

pub struct ScanRequest {
    pub kind: ScanKind,                  // Light or Full (docs/specs/core.md, "Scan kinds")
    pub trigger: Trigger,                // Scheduled or Manual
    pub due_at_ms: Option<i64>,          // the scheduled due time, for the late flag
    pub now_ms: i64,
    pub local_date: LocalDate,           // where the report is filed
    pub roots: Vec<String>,              // storage folders the platform code allows
    pub apps: Vec<InstalledApp>,         // from the platform's app list (M2.5)
    pub media_apks: Vec<String>,         // APK files the media index lists (M2.5)
}

// Reports (M2.7, M2.9, M2.10)
pub fn report_years(filter: KindFilter) -> Result<Vec<i32>, AegisError>;
pub fn report_months(year: i32, filter: KindFilter) -> Result<Vec<MonthSummary>, AegisError>;
pub fn reports_in_month(year: i32, month: u8, filter: KindFilter)
    -> Result<Vec<ReportSummary>, AegisError>;
pub fn report(id: ReportId) -> Result<Report, AegisError>;
pub fn delete_reports(selection: Selection) -> Result<(), AegisError>;
pub fn export_csv(selection: Selection, path: String) -> Result<ExportInfo, AegisError>;

// Schedule (M3.1)
pub fn next_due(input: ScheduleInput) -> Result<NextDue, AegisError>;

// Signatures (M2.2, M3.3)
pub fn bundle_info() -> Result<BundleInfo, AegisError>;
pub fn install_bundle(bytes: Vec<u8>) -> Result<BundleInfo, AegisError>; // verified before use

// Device audit (M4.1, M4.5, M7.2)
pub fn run_device_audit(facts: DeviceFacts, run: RunInfo) -> Result<AuditOutcome, AegisError>;

// Scam and phishing checks, and AI threat checks (M6.1 to M6.3, M7.3)
pub fn check_link(text: String) -> Result<LinkCheck, AegisError>;
pub fn check_qr_text(text: String) -> Result<QrPayload, AegisError>;
pub fn check_message(message: MessageInput) -> Result<MessageCheck, AegisError>;
pub fn check_text(text: String) -> Result<Vec<Finding>, AegisError>; // hidden text and injection

// Settings and keep lists (M2.7, M5.5, M8.1, M8.2)
pub fn settings() -> Result<Settings, AegisError>;
pub fn set_setting(setting: Setting) -> Result<(), AegisError>;
pub fn keep(item: KeepItem) -> Result<(), AegisError>;
pub fn unkeep(item: KeepItem) -> Result<(), AegisError>;

// Network Shield (M5.5)
pub fn shield_events(since_ms: i64) -> Result<Vec<ShieldEvent>, AegisError>; // blocked-domain log
```

- Each function forwards to the crate its comment's task builds: `aegis-scan`
  (`docs/specs/scan.md`), `aegis-store` (`docs/specs/store.md`), `aegis-intel`
  (`docs/specs/intel.md`), `aegis-audit` (`docs/specs/audit.md`), `aegis-content`
  (`docs/specs/content.md`), and `aegis-core` (`docs/specs/core.md`, "The schedule rules").
- `run_device_audit` also files the device check's report when `RunInfo` says it is one, which is
  how the iOS nightly job (M4.5) records its result.
- The names and types above are the plan; each task settles its functions' exact signatures and
  updates this section in the same change.

**What doesn't go through the bridge:**

- **The Network Shield's packets.** The tunnel's packet loop runs in platform code, and on iOS in
  an extension with no Dart, so it reaches `aegis-shield` through the interface the spike in M5.1
  chooses (`docs/specs/shield.md`). Only the blocked-domain log comes through here.
- **The iOS MessageFilter extension** (M6.5), which also has no Dart and uses the same interface as
  the ShieldTunnel extension.
- **Scheduled scans with no screen open** may or may not come through here: the spike in M0.4
  decides whether a background Flutter engine runs Dart, which calls this API as the app does, or
  whether Kotlin calls Rust through a Java Native Interface (JNI) entry point. A JNI entry point
  would be new `unsafe` code and would need a decision record of its own (`.claude/rules/rust.md`,
  **Unsafe policy**).

## Progress streams

`start_scan` returns once the scan has started and its report is begun, and reports progress
through a stream that Dart listens to:

```rust
pub enum ScanEvent {
    Started { report: ReportId },
    Progress { checked: u64, skipped: u64, findings: u64, area: ScanArea },
    Finding(FindingSummary),
    Finished { report: ReportId, outcome: Outcome },
}
```

- `area` names what is being scanned, such as "installed apps" or "Downloads", never a file's full
  path, so the screen can show where the scan is without listing the user's files.
- `Progress` events are sent after a fixed number of items rather than after each one, so a fast
  scan doesn't flood Dart; M2.6 sets the number.
- Every stream ends with exactly one `Finished` event, whose outcome matches the saved report:
  `Completed`, `Cancelled` after `cancel_scan`, or `Interrupted` if the scan stopped on an error.
- If Dart stops listening, for example because the screen closed, the scan carries on and its
  report is still saved; only the events are lost.
- One scan runs at a time. A second `start_scan` returns `ScanAlreadyRunning`.

## Errors

Every crate's error becomes one `AegisError`, which carries only a code:

```rust
pub enum ErrorCode {
    NotInitialized,
    StoreNewerSchema, StoreCorrupt, StoreFull, StoreIo,
    BundleSignature, BundleExpired, BundleRollback, BundleFormat,
    ScanAlreadyRunning, ScanNotFound,
    InputTooLarge, InvalidArgument,
    Internal,
}
```

- Dart maps each code to a message in the app's ARB files (`docs/specs/app.md`), so users read
  text in their language and never a Rust error's `Display` text.
- Each crate error converts into exactly one code, through a `From` implementation in this crate,
  and the list grows with the crates.
- `flutter_rust_bridge` turns a panic into a Dart exception. The crates are written not to panic
  (`.claude/rules/rust.md`, **Lint configuration**); if one does, Dart treats the exception as
  `Internal`.
- A call made before `init` returns `NotInitialized`.

## Threading

`flutter_rust_bridge` runs each call on a pool of worker threads, so two calls can run at the same
time. The state that outlives a call (the store, the installed bundle, and the running scan's
handle) sits behind a lock in this crate, so calls take turns on it. A scan does its work on the
threads `aegis-scan` starts (`docs/specs/scan.md`, "Progress and canceling"), so `start_scan`
doesn't hold a bridge worker for the scan's length. Which of the bridge's optional features M1.2
turns on, such as its async runtime, is decided there.

## Invariants

1. The crate makes no decisions: every verdict, rule, and query comes from another crate.
2. `src/frb_generated.rs` is the only file with `unsafe` code, and its `mod` line carries the one
   `#[expect(…, reason = "…")]` that allows it.
3. Every crate error maps to exactly one `ErrorCode`, and no `Display` text crosses to Dart.
4. At most one scan runs at a time.
5. Every scan's stream ends with exactly one `Finished` event, whose outcome matches the saved
   report.
6. A call before `init` returns `NotInitialized` and never panics.
7. The committed bindings match this crate's API (ADR-0009).
8. The crate reads no clock and no time zone: every time comes in an argument.

## Tests

- **`tests/api.rs`** (from M1.2, growing with each task): calls the Rust functions directly, with a
  temporary store folder and a test bundle, and checks each one's result and error codes
  (invariants 3, 4, 5, 6, and 8).
- **`tests/errors.rs`** (from M2.2): one case for each crate error, checking the code it maps to
  (invariant 3).
- **`integration_test/bridge_test.dart`** (M1.2): Dart calls `version()` through the generated
  bindings on the Android emulator and the iOS Simulator; later tasks add their flows.
- **The generated-code check** in CI (M1.3) regenerates the bindings and fails on any difference
  (invariant 7).
- **Lints** (M1.2): this crate has its own `[lints]` table, a copy of the workspace's with
  `unsafe_code = "deny"` in place of `"forbid"`. It can't inherit the workspace lints, because no
  attribute can relax a `forbid` (rustc's error E0453), and Cargo rejects `workspace = true`
  beside a lint of the crate's own. The generated module carries the one `#[expect(unsafe_code,
  reason = "…")]` (invariant 2), and every other crate forbids `unsafe_code`
  (`.claude/rules/rust.md`, **Unsafe policy**).
- **Invariant 1** is a review check on every change to this crate.
