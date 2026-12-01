# Subsystem: `store`

`aegis-store` (`rust/crates/store`) will keep everything Aegis remembers: every report with its
findings and skipped items, the settings and toggles, the keep lists, the schedule's state, and the
record of the rating prompt. It will also write reports as CSV files. It will guarantee that an
app update never loses a report, because every migration keeps every report; that reports are filed
under the local year and month that Dart passes, and stay there; that it deletes nothing unless the
user asks; and that it refuses a database newer than it knows rather than damage it. ADR-0019
(reports, history, and settings live in an SQLite database opened from Rust) and ADR-0020 (CSV is
written in Rust; PDF is drawn by each platform's own PDF API) shaped it. It will depend on
`aegis-core` and on `rusqlite` with SQLite bundled, which isn't approved yet: M2.7 asks for its
register entry, as ADR-0007 (ask before each third-party package) requires. Nothing is built yet:
M2.7 builds the database, M2.10 the CSV export, and later tasks add their settings.

## Why this design

A light scan runs six nights a week and a full scan on Mondays (ADR-0003), so a phone files more
than 400 reports a year, and the user browses them by year, month, and kind. A database answers
those questions with one query each, keeps a report and its findings consistent when the app stops
partway through a write, and lives in one file the operating system encrypts with the rest of the
app's data.

The store is in Rust so both platforms share one schema and one set of migrations, tested on the
host. It never reads the clock or the time zone: callers pass times as milliseconds since the Unix
epoch, and the local date of each report, so the store's results don't depend on where or when its
tests run.

What it trades away: Aegis doesn't encrypt the file itself, so on a rooted phone another app could
read the paths and app names in reports (`docs/threat-model.md`).

## The database

- **One file**, `aegis.sqlite`, in the app's private storage. Dart passes its folder at startup,
  as the platform code reports it (`docs/specs/app.md`). On iOS, the platform code gives the folder
  the protection class "complete until first user authentication", so the nightly device check can
  write while the phone is locked (ADR-0019).
- **One connection**, behind a `std::sync::Mutex`, so calls from the bridge's worker threads take
  turns (`docs/specs/bridge.md`).
- **One writing process.** Whether the iOS ShieldTunnel extension, which runs in a process of its
  own, writes its blocked-domain events into this file or into a file of its own that the app
  imports is decided in M5.4.

The schema, as of the first version (M2.7):

```text
reports        id, kind, trigger, due_at_ms, started_at_ms, finished_at_ms,
               local_year, local_month, local_day, late, outcome,
               bundle_sequence, items_checked, items_skipped
findings       id, report_id → reports, rule_id, verdict, category, subject, evidence,
               action, action_at_ms
skipped        id, report_id → reports, subject, reason
settings       key, value
keep_list      kind, subject, rule_id, added_at_ms
schedule_state key, value
```

- `kind`, `trigger`, `outcome`, `verdict`, and `category` hold the names of the types in
  `docs/specs/core.md`, "The report model" and "Verdicts and findings".
- Deleting a report deletes its findings and skipped items with it.
- The schema's version is SQLite's `PRAGMA user_version`.

A report is written in three steps, so a scan that dies partway leaves an honest record:

```rust
impl Store {
    pub fn open(folder: &Path) -> Result<Store, StoreError>;
    pub fn begin_report(&self, start: ReportStart) -> Result<ReportId, StoreError>;
    pub fn add_findings(&self, report: ReportId, findings: &[Finding]) -> Result<(), StoreError>;
    pub fn add_skipped(&self, report: ReportId, items: &[Skipped]) -> Result<(), StoreError>;
    pub fn finish_report(&self, report: ReportId, end: ReportEnd) -> Result<(), StoreError>;
    pub fn record_action(&self, finding: FindingId, action: Action, at_ms: i64)
        -> Result<(), StoreError>;
}
```

`begin_report` saves the report with the outcome `Interrupted`, and `finish_report` replaces it
with `Completed` or `Cancelled`. A report whose scan never finished therefore reads as
`Interrupted`. `record_action` notes what the user did with a finding: kept, uninstalled, or
deleted (ADR-0024: Aegis removes nothing without the user's confirmation).

## Filing reports by year and month

Each report is filed under the local date its scan started, which Dart computes in the phone's
time zone and passes in `ReportStart`. The store keeps that date as it was given: a report filed
under March stays under March, even if the user later moves to another time zone.

```rust
pub enum KindFilter { All, Light, Full, DeviceCheck }

impl Store {
    // Newest first.
    pub fn years(&self, filter: KindFilter) -> Result<Vec<i32>, StoreError>;
    // Each month with its counts of reports and findings.
    pub fn months(&self, year: i32, filter: KindFilter) -> Result<Vec<MonthSummary>, StoreError>;
    // Newest first.
    pub fn reports_in_month(&self, year: i32, month: u8, filter: KindFilter)
        -> Result<Vec<ReportSummary>, StoreError>;
    // With its findings and skipped items.
    pub fn report(&self, id: ReportId) -> Result<Report, StoreError>;
    pub fn delete_report(&self, id: ReportId) -> Result<(), StoreError>;
    pub fn delete_month(&self, year: i32, month: u8) -> Result<(), StoreError>;
    pub fn delete_year(&self, year: i32) -> Result<(), StoreError>;
}
```

- The filter separates light scans from full scans, as the owner asked. On iOS only device checks
  exist (ADR-0002: iOS makes no malware-scanning claim), so the Reports screen hides the filter
  there (`docs/specs/app.md`, "Reports and export").
- A year or month with no reports of the filtered kind doesn't appear.
- The delete calls run only after the user confirms on the Reports screen; nothing in the store
  deletes on its own, and there is no automatic retention limit.

## Settings

Settings are typed in Rust and stored as key and value rows:

```rust
pub enum Setting {
    Theme(Theme),                    // Dark, Light, or MatchDevice (ADR-0006)
    Toggle(ToggleId, bool),          // one per feature that can affect other apps (ADR-0004)
    OnboardingDone(bool),
    FirstLaunch(i64),                // milliseconds since the epoch
    RatingPromptAsked(i64),          // when the review API was called (ADR-0022)
    Notifications(NotificationPrefs),
}
```

- **Toggles start off.** A toggle that was never set reads `false`, as ADR-0004 (a toggle, a
  description, and the risks for every feature that can affect other apps) requires. Each feature's
  task adds its `ToggleId`: M5.5 for the Network Shield and M6.4 for scam alerts.
- **Written once.** `FirstLaunch` and `RatingPromptAsked` are written the first time and never
  changed, so the rating prompt in M8.2 is asked at most once.
- **Keep lists:** `keep_list` holds what the user chose to trust: domains for the link checks
  (`docs/specs/content.md`, "Links"), rule and app pairs for the Device audit
  (`docs/specs/audit.md`, "The rules"), and names for the Network Shield's allow list
  (`docs/specs/shield.md`, "Blocking decisions").
- **Schedule state:** `schedule_state` holds what the schedule rules need between runs, such as
  when the last full scan finished (`docs/specs/core.md`, "The schedule rules"), and the last Device
  audit's access snapshot (`docs/specs/audit.md`, "AI apps with screen access").

## CSV export

M2.10 writes one report, or a month of reports filtered by kind, as a comma-separated values (CSV)
file at a path Dart passes. The platform code then shares it (ADR-0020); PDF isn't drawn here.

```rust
pub enum Selection { Report(ReportId), Month { year: i32, month: u8, filter: KindFilter } }

impl Store {
    pub fn export_csv(&self, selection: &Selection, path: &Path) -> Result<ExportInfo, StoreError>;
}
```

- **Format:** RFC 4180: comma-separated fields, lines ending in CRLF, and a field in double quotes
  when it holds a comma, a quote, CR, or LF, with quotes inside it doubled. The file is UTF-8 with
  a byte order mark (BOM), so spreadsheet apps recognize non-ASCII names; M2.10 checks the files in
  the spreadsheet apps it tests.
- **Columns**, one row per finding, and one row with empty finding columns for a report without
  findings:

  ```text
  report_id, kind, trigger, local_date, started_utc, finished_utc, late, outcome,
  rule_id, verdict, category, subject, evidence, action
  ```

  Times are written in UTC in ISO 8601 (`2026-12-07T08:02:11Z`), which needs no time zone; the local
  date is the one the report is filed under. Column names stay in English as stable machine names.
- **Formula guard:** a spreadsheet runs a cell that starts with `=`, `+`, `-`, or `@` as a formula,
  and a file name in a finding could start with one on purpose. Every text cell that starts with
  one of those characters, a tab, or CR gets a leading `'`, so it shows as text.
- **File names:** `aegis-report-<id>.csv`, and `aegis-reports-<YYYY-MM>.csv` for a month, with
  `-light` or `-full` added when the filter is set.
- The file is written row by row, so a month with many findings never sits in memory at once.

## Migrations

- Migrations are numbered from 1 and listed in order in the crate. `open` reads
  `PRAGMA user_version` and applies the missing migrations in one transaction each, raising the
  version after each one.
- **Every migration keeps every report, finding, and skipped item.** A migration that changes a
  table copies its rows, and its test proves the counts and contents match.
- **A newer schema is refused.** If the file's version is higher than the newest migration the
  app knows, as after installing an older build over a newer one, `open` returns
  `StoreError::NewerSchema` and doesn't write to the file.
- A change to the schema is a breaking change under **Breaking changes** in
  `.claude/rules/commits.md`, and needs its decision record.

## Invariants

1. Every migration keeps every report, finding, and skipped item.
2. A file with a newer schema is refused and left byte for byte unchanged.
3. A report stays under the year and month passed when it began.
4. Nothing is deleted except by the delete calls, which the app makes only after the user
   confirms.
5. A report that was begun but never finished reads as `Interrupted`.
6. A toggle that was never set reads `false`.
7. `FirstLaunch` and `RatingPromptAsked` never change once written.
8. Every text cell of a CSV export that starts with a formula character is guarded, and an RFC 4180
   reader reads the file back to the same cells.
9. The store reads no clock and no time zone.

## Tests

- **Unit tests** beside the queries and the CSV writer, on an in-memory database.
- **`tests/reports.rs`** (M2.7): writing reports of each kind across months and years, the filter,
  the order, deleting a report, a month, and a year, and a report left `Interrupted` (invariants 3,
  4, and 5).
- **`tests/settings.rs`** (M2.7, with later tasks adding their keys): defaults, toggles that start
  off, and values written once (invariants 6 and 7).
- **`tests/migrations.rs`** (M2.7): `open` creates version 1 and refuses a file marked with a newer
  version, comparing the file's bytes before and after (invariant 2). Each later migration adds a
  fixture database from the version before it, `tests/fixtures/v<N>.sqlite`, made by a test helper
  when that version shipped, and checks that every row survives (invariant 1).
- **`tests/csv.rs`** (M2.10): quoting, line endings, the BOM, empty reports, and every formula
  character, read back with a small RFC 4180 reader in the test (invariant 8).
- **Invariant 9** is a review check: the crate calls no time or zone API, which `cargo clippy`'s
  `disallowed-methods` list in `rust/clippy.toml` can enforce from M2.7.
