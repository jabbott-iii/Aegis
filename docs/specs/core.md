# Subsystem: `core`

`aegis-core` (`rust/crates/core`) will hold the types that every other crate shares: verdicts,
findings, scan kinds, the report model, and the rules that decide when a scheduled scan is due and
which kind it is. It will guarantee three things: a finding from a heuristic is never *Malicious*,
the same inputs always give the same verdicts and the same schedule, and no input makes it panic.
It will depend on the standard library alone, and it will read no clock and no time zone. Callers
will pass moments as epoch milliseconds and the local calendar facts they need. ADR-0015 (verdicts
are deterministic: rules decide, never a language model or a score alone) and ADR-0003 (a light
scan every night and a full scan on Mondays, from 01:00 local time) shaped it. Nothing here is
built yet: M2.1 builds the types, and M3.1 builds the schedule rules.

## Why this design

Every detection crate (`scan`, `apk`, `content`, `audit`, and `shield`) produces findings, and
the `store`, the bridge, and the screens all read them. If each crate had its own result type,
the report would need a converter for each, and the rule that caps heuristics at *Suspicious*
would have to be repeated in each. Putting the types in one crate with no dependencies gives the
cap one home, and lets every layer above use the same values.

The schedule rules live here, not in Kotlin or Swift, so they are written and tested once, on the
host, without a device (ADR-0010: Rust owns detection and data; Dart owns the screens; Kotlin and
Swift own the OS). Rust can't know the phone's time zone without reading it, and reading it would
make the rules depend on the machine that runs the tests. So the platform code computes each local
01:00 moment and its weekday, and the rules work on those values only.

What this trades away: callers must compute local calendar facts correctly, and Rust can't check
that a moment they pass really is 01:00 in the phone's zone.

## Verdicts and findings

A *verdict* says how much a thing deserves the user's attention. A *finding* is one rule's
conclusion about one thing, with the evidence for it.

```rust
pub enum Verdict {
    Clean,      // no rule found anything
    Suspicious, // worth the user's attention; not proven harmful
    Malicious,  // matches something known to be harmful
}

pub enum RuleKind {
    Signature, // an exact match against the signature bundle, such as a file hash
    Indicator, // an indicator of compromise from the bundle, such as a certificate digest
    Heuristic, // a pattern in the code or the content, such as dynamic code loading
    Check,     // a fact about the device, such as "no screen lock"
}

pub enum Category {
    Malware,
    Stalkerware,
    Phishing,
    Scam,
    RiskyPermission,
    DeviceSetting,
    AiThreat,
    HiddenText,
}

pub struct RuleId(/* a stable name, such as "intel.file-hash" or "apk.dynamic-code" */);

pub enum Subject {
    App { package: String, version_code: i64 },
    File { path: String },
    Domain { name: String },
    Link { url: String },
    Message,
    Device,
}

pub enum Evidence {
    Sha256([u8; 32]),
    CertificateDigest([u8; 32]),
    PackageName(String),
    Permission(String),
    BundleEntry { section: u16, index: u32 },
    Detail { code: &'static str, value: String },
}

pub struct Finding { /* rule, kind, verdict, category, subject, evidence */ }

impl Finding {
    pub fn new(
        rule: RuleId,
        kind: RuleKind,
        verdict: Verdict,
        category: Category,
        subject: Subject,
        evidence: Vec<Evidence>,
    ) -> Result<Finding, CoreError>;
}
```

- `Finding::new` will refuse `Verdict::Malicious` unless the rule's kind is `Signature` or
  `Indicator`, and it will refuse `Verdict::Clean`, because a rule that finds nothing makes no
  finding. This is where ADR-0015's cap lives: a heuristic or a device check can raise a thing to
  *Suspicious* at most.
- A thing's verdict will be the highest verdict among its findings, in the order *Clean* <
  *Suspicious* < *Malicious*, and *Clean* when it has none.
- `RuleId` values will be stable: the screens map each to translated text (`docs/specs/app.md`),
  and the signature bundle can turn a heuristic rule off by its ID
  (`docs/specs/intel.md`, "The bundle format").
- `Evidence` will carry values, never sentences. Rust returns codes, and Dart writes the text
  users read.
- Findings will sort by subject, then by rule ID, so a report lists them in the same order however
  the scan's threads finished.

## Scan kinds

```rust
pub enum ScanKind {
    Light,       // Android: the hiding spots (`docs/specs/scan.md`)
    Full,        // Android: every installed app and all reachable shared storage
    DeviceCheck, // iOS: the nightly device check (ADR-0002)
}

pub enum Trigger {
    Scheduled { due: EpochMillis },
    Manual,
}

pub struct EpochMillis(pub i64);
```

- Android runs `Light` and `Full`, scheduled or by hand. iOS runs only `DeviceCheck`, because
  ADR-0002 (iOS makes no malware-scanning claim; Android does the scans) keeps malware scans off
  iOS.
- The Reports screen's filter (`docs/specs/app.md`) will separate `Light` from `Full`.

## The report model

A report records one scan or device check: what ran, when, how it ended, and what it found. The
`store` keeps reports and files each under a year and a month (`docs/specs/store.md`, "Filing
reports by year and month").

```rust
pub enum Outcome {
    Completed,
    Cancelled,   // the user stopped it
    Interrupted, // the process ended before the scan finished
}

pub struct YearMonth { pub year: i32, pub month: u8 } // 1..=12

pub enum SkipReason {
    NoAccess,     // the OS refused to open it
    Symlink,      // symbolic links are never followed
    TooLarge,
    TooDeep,
    LimitReached, // the scan's file-count limit was reached
    Unreadable,   // an I/O error while reading
    Malformed,    // a parser refused it, for example a damaged APK
}

pub struct Checked { pub apps: u32, pub files: u64, pub bytes: u64 }

pub struct Counts {
    pub apps: u32,
    pub files: u64,
    pub bytes: u64,
    pub suspicious: u32,
    pub malicious: u32,
    pub skipped: u64,
}

pub struct Report { /* fields below */ }

impl Report {
    pub fn new(
        kind: ScanKind,
        trigger: Trigger,
        started: EpochMillis,
        finished: EpochMillis,
        filed_under: YearMonth,
        outcome: Outcome,
        bundle_sequence: u64,
        findings: Vec<Finding>,
        checked: Checked,                    // apps, files, and bytes checked
        skipped: Vec<(SkipReason, u64)>,
        unreachable: Vec<String>,            // hiding spots the OS refused to open
    ) -> Result<Report, CoreError>;
    pub fn late(&self) -> bool;
    pub fn counts(&self) -> Counts;
}
```

- `filed_under` will be the local year and month of `started`. Rust reads no time zone, so the
  caller computes it, the way Denarii Dolor's Dart passes each month's bounds to Rust.
- `Report::new` will compute `late` from the trigger (see "The schedule rules"), and `counts` from
  the findings and the skipped entries, so a report's totals can't disagree with its contents.
- `Report::new` will refuse a report whose `finished` is before its `started`, or whose month is
  outside 1 to 12.
- `bundle_sequence` will name the signature bundle the scan used (`docs/specs/intel.md`), so a
  report can say how current its signatures were.
- Skipped files will be counted by reason, not listed one by one. The one list of paths is
  `unreachable`: the hiding spots the OS refused to open, so the user can see which folders were
  kept from Aegis (ADR-0018: on Android, Aegis asks for "All files access" and the full app list).

## The schedule rules

These rules decide, for Android's scheduled scans, which night's scan to run and whether it is a
light or a full scan. ADR-0003 set the policy; this section states it as rules a test can check.
M3.1 builds them, and ADR-0021 (scheduling uses WorkManager on Android and BGTaskScheduler on iOS)
covers how the platforms wake the app.

A *slot* is one local 01:00 moment. The platform code computes slots from the phone's zone and
passes them in: on a day when 01:00 falls in a daylight-saving gap, it passes the moment the gap
ends, and on a day when 01:00 happens twice, it passes the earlier one.

```rust
pub enum Weekday { Monday, Tuesday, Wednesday, Thursday, Friday, Saturday, Sunday }

pub struct Slot { pub due: EpochMillis, pub weekday: Weekday }

pub struct ScheduleState {
    pub last_handled_due: Option<EpochMillis>,
    pub full_owed: bool, // a Monday slot was reached and no scheduled full scan has completed since
}

pub struct PlannedScan { pub due: EpochMillis, pub kind: ScanKind }

pub const LATE_AFTER_MILLIS: i64 = 60 * 60 * 1000; // one hour

/// `missed` holds every slot due at or before `now` and after `state.last_handled_due`,
/// oldest first, at most the last eight.
pub fn plan(
    now: EpochMillis,
    missed: &[Slot],
    state: &ScheduleState,
) -> Result<Option<PlannedScan>, ScheduleError>;

pub fn after_scan(
    state: &ScheduleState,
    planned: &PlannedScan,
    missed: &[Slot],
    outcome: Outcome,
) -> ScheduleState;
```

The rules:

1. **One slot a day.** Every local day has one slot, at 01:00.
2. **One run for many missed slots.** When the app wakes, `plan` picks only the newest slot in
   `missed`. The older ones are dropped, so a phone that was off for three nights runs one scan,
   not three.
3. **Monday is full.** The planned scan is `Full` when any slot in `missed` falls on a Monday, or
   when `state.full_owed` is set. Otherwise it is `Light`.
4. **A missed full scan carries over.** `after_scan` sets `full_owed` when `missed` held a Monday
   slot, and clears it only when a `Full` scan completes with `Outcome::Completed`. A Monday scan
   that was cancelled or interrupted therefore makes the next night's scan full, and the next,
   until one completes.
5. **Late.** A scheduled scan is late when it starts more than `LATE_AFTER_MILLIS`, one hour,
   after its slot's `due` time. This is the threshold ADR-0003 points to.
6. **Manual scans don't count.** A manual scan never changes `ScheduleState`, so it neither moves
   the next scheduled scan nor settles a full scan that is owed. A user who runs a full scan by
   hand on Sunday still gets the scheduled full scan on Monday.
7. **The next slot.** After a run, `last_handled_due` becomes the planned slot's `due`, and the
   platform code schedules its job for the first slot after it.

`plan` will refuse `missed` with `ScheduleError` when it holds more than eight slots, when the
slots aren't in increasing order, when any slot is after `now` or at or before
`last_handled_due`, or when two neighboring slots are less than 22 hours or more than 26 hours
apart. A day with a daylight-saving change is 23 or 25 hours long, so neighbors on such days are
still accepted. Eight slots is enough because any seven days in a row include a Monday.

iOS uses only rule 7: its device check asks for no earlier than the next slot
(`docs/specs/ios.md`, "The nightly device check"). It has no light or full kinds, and a device
check that starts late is marked late by rule 5.

## Invariants

1. `Finding::new` never returns a *Malicious* finding for a `Heuristic` or `Check` rule
   (ADR-0015).
2. A thing's verdict is the highest of its findings' verdicts, and *Clean* when it has none.
3. A report's counts equal the tallies of its findings and its skipped entries.
4. The same inputs always give the same outputs: no function reads a clock, a time zone, a random
   number, or the environment.
5. `plan` returns at most one scan, for the newest slot in `missed`.
6. The planned kind is `Full` exactly when `missed` holds a Monday slot or `full_owed` is set.
7. `full_owed` is cleared only by a `Full` scan that completes.
8. A report is late exactly when its trigger is scheduled and it started more than one hour after
   its due time.
9. A manual scan never changes `ScheduleState`.
10. No input makes any function panic; invalid input returns `CoreError` or `ScheduleError`.

## Tests

- **Verdicts and findings** (M2.1): `rust/crates/core/tests/findings.rs` builds a finding for
  every `RuleKind` and `Verdict` pair, and checks that exactly the forbidden pairs are refused
  (invariant 1). It checks the verdict ordering and a thing's combined verdict (invariant 2), and
  that findings sort the same way whatever order they arrive in.
- **Reports** (M2.1): `rust/crates/core/tests/report.rs` checks that counts follow from findings
  and skipped entries (invariant 3), that invalid times and months are refused, and the late flag
  at 59, 60, and 61 minutes after the due time (invariant 8).
- **Schedule rules** (M3.1): `rust/crates/core/tests/schedule.rs` runs every weekday, with
  `full_owed` set and unset, against every `Outcome`, and checks invariants 5 to 7 and 9. It
  feeds a week in which Monday's scan is interrupted and checks that Tuesday's is full. It feeds
  daylight-saving weeks, with 23-hour and 25-hour days, and gaps of one to eight missed nights,
  and checks every refusal that `plan` lists.
- **Determinism** (M2.1, M3.1): each test file above runs its cases twice and compares the results
  (invariant 4).
- **No panics** (M2.1, M3.1): the tests feed boundary values, such as `i64::MIN` and `i64::MAX`
  moments and empty and overlong slot lists, and check that each returns an error, not a panic
  (invariant 10).
- Coverage of this crate counts toward the floors in `tool/coverage.sh`, which M1.3 adds.
