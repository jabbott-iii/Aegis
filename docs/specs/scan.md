# Subsystem: `scan`

`aegis-scan` (`rust/crates/scan`) will run Android's light and full scans. It will walk the
storage it is given, sniff each file's type, hash it, match it against the signature bundle, and
pass APKs to `aegis-apk` and documents to `aegis-content`. It will guarantee that a scan only
reads, never follows a symbolic link, stays inside its limits, accounts for every file it sees as
checked or skipped, and gives the same findings in the same order however many threads it uses.
ADR-0002 (iOS makes no malware-scanning claim; Android does the scans), ADR-0018 (on Android,
Aegis asks for "All files access" and the full app list), and ADR-0024 (Aegis removes nothing
without the user's confirmation) shaped it. Nothing here is built yet: M2.3 builds the walker,
hashing, and matching, and M7.3 adds the hand-off to `content` for hidden text.

## Why this design

A scanner reads input that an attacker may have written: file names, folder trees, and file
contents. Doing that work in Rust keeps a malformed file from corrupting memory, and doing it in
one crate means the light scan and the full scan share every check (ADR-0010: Rust owns detection
and data; Dart owns the screens; Kotlin and Swift own the OS).

The crate doesn't ask Android what to scan. Kotlin collects the installed apps, the storage roots,
and the media store's list of package files, and passes them in as plain values (M2.5). The scan
then reads files by path with the standard library, which "All files access" allows. Keeping
Android out of this crate lets its tests build folder trees on the host and scan them without an
emulator.

What it trades away: the crate can't reach anything Kotlin doesn't pass in, and Kotlin must pass
the right roots. It also can't tell a file that changes during the scan from one that didn't; a
file is checked as it was when the scan read it.

## Scan targets

```rust
pub struct ScanPlan {
    pub kind: ScanKind,                   // Light or Full (`docs/specs/core.md`)
    pub apps: Vec<AppTarget>,
    pub roots: Vec<PathBuf>,              // shared-storage volumes, such as /storage/emulated/0
    pub media_packages: Vec<PathBuf>,     // package files the media store lists
    pub since: Option<EpochMillis>,       // start of the last completed scan, for the light scan
    pub limits: Limits,
    pub workers: NonZeroU8,
}

pub struct AppTarget {
    pub package: String,
    pub version_code: i64,
    pub label: String,
    pub apk_paths: Vec<PathBuf>,          // the base APK and any split APKs
    pub cert_digests: Vec<[u8; 32]>,      // SHA-256 of the signing certificates Android verified
    pub installer: Option<String>,
    pub first_install: EpochMillis,
    pub last_update: EpochMillis,
    pub system: bool,
}
```

- **Installed apps.** Kotlin will read every installed package through the package manager
  (M2.5), with the paths of its APKs and the digests of its signing certificates. Android has
  already verified those signatures at install, so `aegis-apk` uses these digests for installed
  apps instead of parsing the APK's signing block (`docs/specs/apk.md`, "The signing
  certificate").
- **Storage roots.** Kotlin will pass the primary shared-storage volume and any removable volume,
  such as an SD card, by their canonical paths, so no root is reached twice through a link.
- **Package files.** Kotlin will pass the media store's list of files with the APK, XAPK, APKM,
  and APKS extensions or package MIME types, so a light scan finds them without walking every
  folder.
- **iOS.** iOS never runs a scan (ADR-0002), so this crate is never called there.

A full scan checks every app in `apps`, system apps included, and walks every root completely. A
light scan checks the parts the next section lists.

## The light scan's hiding spots

The light scan targets the places where downloaded and side-loaded threats most often land. This
list is proposed, and M2.3 tunes it with the owner on the Developer Device Platform Android phone
that M0.3 picks, through Android Device Streaming (ADR-0027):

| Target | Why |
| :- | :- |
| `Download/` under each root | Browsers and messaging apps save downloads here. |
| `Documents/` under each root | Many apps save received files here. |
| `Android/media/` under each root | Messaging apps keep received media and files here. |
| `Bluetooth/` under each root | Files received over Bluetooth land here. |
| Hidden folders at the top of each root | Names that start with `.` are hidden from most file browsers. |
| Every file in `media_packages` | Package files anywhere in storage, found through the media store. |
| Apps installed or updated after `since` | New code is where new threats arrive. |

When `since` is `None`, because no scan has completed yet, the light scan checks every app, as
the full scan does.

Some folders stay out of reach of every scan: `Android/data/`, `Android/obb/`, and each app's
private storage, which Android doesn't let other apps read (ADR-0018). The walker records a
refused folder as skipped with `SkipReason::NoAccess`, and a hiding spot the OS refuses appears
in the report's `unreachable` list (`docs/specs/core.md`, "The report model").

## Walking storage

M2.3 builds the walker in four steps for each entry:

1. **Look without following.** Read the entry's metadata with `symlink_metadata`. A symbolic
   link is skipped with `SkipReason::Symlink` and never followed, so a link can't lead the scan
   outside its roots or into a loop.
2. **Check the limits.** An entry deeper than the depth limit, a file larger than the size limit,
   or any entry after the scan's file-count limit is skipped with its reason (see "Limits").
3. **Sniff the type.** Read the first bytes and decide the type from them, not from the name:
   ZIP (`PK\x03\x04`), DEX (`dex\n`), ELF executables (`\x7fELF`), PDF (`%PDF`), and the document
   types `docs/specs/content.md` lists in "Hidden text and prompt injection". A ZIP whose entries
   include `AndroidManifest.xml` is an APK; a ZIP whose entries are APKs is a package bundle, such
   as XAPK or APKM.
4. **Hash and dispatch.** Stream every file within the size limit through SHA-256, and match the
   hash (see "Matching"). Then hand APKs and package bundles to `aegis-apk`, and documents to
   `aegis-content` (M7.3).

- Every file is opened read-only. The crate has no function that writes, renames, or deletes a
  file; acting on a finding happens elsewhere, after the user confirms (ADR-0024).
- SHA-256 will come from a crate such as `sha2`, which isn't approved yet. M2.3 asks for it in the
  register in `docs/02-dependency-policy.md` (ADR-0007: ask before each third-party package, and
  keep a register).
- The walk will visit each folder's entries in byte order of their names, so two scans of the
  same tree visit files in the same order.

## Matching

Each check produces findings (`docs/specs/core.md`, "Verdicts and findings"), using lookups in
the installed signature bundle (`docs/specs/intel.md`, "The bundle format"):

| Check | What it matches | Rule kind | Verdict |
| :- | :- | :- | :- |
| File hash | A file's SHA-256 against the bundle's file hashes | Signature | The bundle entry's verdict |
| App package | An app's package name against the bundle's package names | Indicator | The bundle entry's verdict |
| App certificate | An app's certificate digests against the bundle's digests | Indicator | The bundle entry's verdict |
| APK contents | The manifest and DEX heuristics in `docs/specs/apk.md` | Heuristic | *Suspicious* at most |
| Document text | Hidden text and prompt injection in `docs/specs/content.md` | Heuristic | *Suspicious* at most |

- A bundle entry carries its own verdict and category, so the bundle can mark a known stalkerware
  app *Malicious* and a potentially unwanted app *Suspicious* (`docs/specs/intel.md`).
- A heuristic never yields *Malicious*, because `Finding::new` refuses it (ADR-0015: verdicts are
  deterministic: rules decide, never a language model or a score alone).
- An app is checked through its APK files too: their hashes, and for a full scan, their manifests
  and DEX code. An app whose APK is larger than the size limit still gets its package and
  certificate checks, and its skipped hash is counted with `SkipReason::TooLarge`.
- A heuristic rule that the bundle turns off by its rule ID makes no finding
  (`docs/specs/intel.md`, "The bundle format").

## Limits

Every limit exists so that a hostile folder tree or file can't make a scan run without end or use
unbounded memory. The values aren't chosen yet: M2.3 sets each from measurements on the Android
emulator, against the budgets in `docs/00-overview.md` ("Budgets"), and records them here. M2.6
checks them on the Developer Device Platform Android phone that M0.3 picks (ADR-0027).

| Limit | What it bounds | When it's hit |
| :- | :- | :- |
| `max_depth` | Folder depth below a root | Deeper entries are skipped with `TooDeep`. |
| `max_entries_per_dir` | Entries read from one folder | The rest of that folder is skipped with `LimitReached`. |
| `max_files` | Files checked in one scan | Every later file is skipped with `LimitReached`. |
| `max_file_bytes` | Size of a file that is hashed | Larger files are skipped with `TooLarge`. |
| `max_path_bytes` | Length of a path | Longer paths are skipped with `Malformed`. |
| `queue_len` | Files waiting for a worker | The walker waits until a worker frees a place. |

`aegis-apk` and `aegis-content` have limits of their own, in their specs. A file that one of them
refuses is counted as skipped with `SkipReason::Malformed`, and its hash is still matched.

## Progress and canceling

```rust
pub struct Progress {
    pub phase: Phase,      // Apps or Files
    pub apps_done: u32,
    pub apps_total: u32,
    pub files_done: u64,   // files checked or skipped so far
    pub bytes_done: u64,
}

pub struct ScanResult {
    pub outcome: Outcome,  // Completed or Cancelled
    pub findings: Vec<Finding>,
    pub checked: Checked,
    pub skipped: Vec<(SkipReason, u64)>,
    pub unreachable: Vec<String>,
}

pub fn run(
    plan: &ScanPlan,
    bundle: &Bundle,
    cancel: &AtomicBool,
    progress: &mut dyn FnMut(Progress),
) -> Result<ScanResult, ScanError>;
```

- **Threads.** `run` starts one walker thread and `plan.workers` worker threads, which take files
  from a bounded queue. The caller chooses the count (`docs/specs/android.md`, "The scan
  service"), so a scheduled scan can use fewer threads than one the user is watching.
- **Progress.** `run` calls `progress` after every 256 files and after every app, counting work
  instead of reading a clock, so the calls don't depend on the device's speed. Progress carries
  counts only, never a file name.
- **Canceling.** Workers read `cancel` before each file and between the chunks of a large file.
  Once it is set, `run` stops the threads, keeps the findings made so far, and returns
  `Outcome::Cancelled`.
- **Order.** `run` sorts the findings before it returns, so the result doesn't depend on which
  worker finished first.
- **Interrupted scans.** When the process ends mid-scan, `run` never returns, so this crate writes
  no report. The caller records an `Outcome::Interrupted` report instead (`docs/specs/store.md`).
- The bridge turns `progress` into a stream that Dart listens to (`docs/specs/bridge.md`), and
  the caller builds the `Report` from `ScanResult` with the times it knows
  (`docs/specs/core.md`, "The report model").

## Invariants

1. A scan never writes, renames, or deletes a file.
2. A scan never follows a symbolic link, and never reads a path outside `roots`, `apps`, and
   `media_packages`.
3. Every entry the walker sees is either checked or counted once as skipped, with one reason.
4. No limit in "Limits" is ever exceeded.
5. The same plan, files, and bundle give the same findings in the same order for any number of
   workers.
6. A light scan reads only its hiding spots, `media_packages`, and the apps it selects by `since`.
7. A heuristic finding is never *Malicious*.
8. After `cancel` is set, no worker starts another file.
9. No folder tree and no file content makes `run` panic.

## Tests

- **Walking** (M2.3): `rust/crates/scan/tests/walk.rs` builds folder trees in a temporary folder
  with a helper of the crate's own, with symbolic links that point outside the root and in loops,
  deep nesting, oversized and unreadable files, and long names. It checks invariants 2 to 4 and
  that every refusal gets its reason.
- **Read-only** (M2.3): the same file checks that every file's size, modification time, and
  contents are unchanged after a scan (invariant 1).
- **Light scan** (M2.3): `rust/crates/scan/tests/light.rs` places files inside and outside each
  hiding spot, and apps updated before and after `since`, and checks that only the expected ones
  are read (invariant 6).
- **Matching** (M2.3): `rust/crates/scan/tests/matching.rs` scans the EICAR test file, the
  industry's harmless test string for antivirus software, and checks for one *Malicious* finding.
  The test writes the string at run time from pieces, so the repository holds no file that other
  antivirus tools would flag. It also scans a benign test APK built from source, with a bundle
  built in the test (`docs/specs/intel.md`, "Tests").
- **Determinism** (M2.3): `rust/crates/scan/tests/determinism.rs` scans the same tree with one
  worker and with eight, and compares the results byte for byte (invariant 5).
- **Canceling** (M2.3): a test sets `cancel` from the `progress` callback and checks invariant
  8 and the `Cancelled` outcome.
- **Hostile input** (M2.3, M2.4): the tests above feed names with invalid UTF-8, empty files, and
  files that claim one type and hold another (invariant 9). The fuzz targets that `aegis-apk`
  adds in M2.4 cover the parsers a scan hands files to.
- **On a device** (M2.6): an integration test in `integration_test/` creates a fixture folder on
  the API 30 and API 37 emulators, scans only that folder, and checks the report. It never scans
  the tester's own files.
