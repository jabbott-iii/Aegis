# 04 — Quality

A bug in a security app becomes a weakness on every phone that runs it, and a false positive can
cost a user their files. This document gives Aegis's test layers, how it measures detection, how
it handles malware samples, the devices it tests on, how it checks the performance budgets, the
automated checks, and the checklists for review.

`.claude/rules/testing.md` says how every test is written: never weakened to pass, exact and
deterministic, with coverage floors, fuzzing, and security tests. The **Test layout** and **Check
commands** in `.claude/rules/flutter.md`, `rust.md`, `android.md`, and `swift.md` say where tests
live and which commands run them. This document keeps only what is Aegis's own.

## Test layers

| Layer | What it checks | Where it runs | From |
| :- | :- | :- | :- |
| Rust unit tests | Each function's rules, beside the code | Linux host | M1.2 |
| Rust integration tests | Each crate's public API, with fixtures in its `tests/fixtures/` | Linux host | M2.1 |
| Fuzz targets | Every parser of untrusted input, in `rust/fuzz/` | Linux host, and a short run in CI | M2.4, M5.2 |
| Dart unit and widget tests | View models with hand-written fakes, and each screen's states | Linux host | M1.4 |
| `integration_test/` | Whole flows: Dart → bridge → Rust, and Dart → channel → Kotlin or Swift | Android emulator (API 30 and API 37), iOS Simulator on macOS CI | M1.2 |
| Developer Device Platform runs | `integration_test/` and the budgets' checks on physical phones | The Android phone and the iPhone that M0.3 picks, from CI (ADR-0027: budgets and real-device checks use documentation, emulators, and Developer Device Platform) | M1.6 |
| Manual checks | What needs a person: granting "All files access", following a fix, the Shield beside another VPN, and the checks that ADR-0027 leaves open, such as a week of scheduled scans or a text from an unknown number | The Developer Device Platform phones, or for an open check, the real phone the owner chooses | Written in each task's `Verify` |

A manual check is written as steps and an expected result in its task's `Verify` line, and the
task's notes record who ran it, on which phone, and when. On Android, a person runs it on the
Developer Device Platform phone through Android Device Streaming, which shows the remote phone's
screen and takes taps and typing. Streaming covers only Android, so on the iPhone a test performs
the steps and the person reviews its screenshots. A check that ADR-0027 leaves open runs on the
real phone the owner chooses when its task starts.

Rust code reads no clock and no time zone; tests pass the moments they need, so every schedule
and report test is deterministic (`docs/specs/core.md`, "The schedule rules").

## Detection quality

Detection is measured, not assumed. Every rule, signature source, and heuristic is checked against
two corpora:

- **The test corpus:** benign files built from source in this repository that a scan must flag.
  It holds the EICAR test file, which every scanner flags by agreement and which harms nothing,
  written by each test at run time from pieces so the repository holds no file that other
  antivirus tools would flag. It also holds test APKs that copy risky profiles: an app that asks
  for stalkerware's usual permissions, an app signed with a certificate listed in the test
  bundle, an app whose name imitates an AI assistant (M7.1), and documents with hidden text or
  prompt injection (M7.3). Each fixture lives in `tests/fixtures/` of the crate that reads it
  (the **Test layout** in `.claude/rules/rust.md`).
- **The clean corpus:** the hashes, package names, and signing certificates of popular clean apps
  and common file types, which a scan must not flag. It holds metadata only, never the apps
  themselves.

Every new rule or heuristic comes with at least one fixture that it flags and one that it doesn't.

| Metric | Measured as | Target |
| :- | :- | :- |
| Detection rate | Share of the test corpus flagged with the expected verdict | Open: the owner sets it in M9.4 |
| False-positive rate | Share of the clean corpus flagged at all | Open: the owner sets it in M9.4 |

ADR-0013 (verdicts are made on the phone; only signature updates and Shield DNS leave it) depends
on these numbers: a detection rate below its target is that record's trigger to revisit.

## Malware-sample handling

- Never put live malware in the repository, its history, Git LFS, or the working tree, and never
  download a sample onto a development machine or a test phone.
- Signatures come from threat-intelligence feeds as hashes and metadata only (M0.5,
  `docs/specs/intel.md`, "Sources").
- Test fixtures are benign and built from source. A fixture that copies a risky profile says so
  in a comment at its top.
- Never attach a sample to an issue or a pull request (`SECURITY.md`).

## Device matrix

| Device | Used for | Chosen in |
| :- | :- | :- |
| Android emulator, API 30 | The oldest supported Android, in `integration_test/` | M1.1 |
| Android emulator, API 37 | The newest Android, in `integration_test/` | M1.1 |
| iOS Simulator | iOS builds and `integration_test/` on macOS CI | M1.3 |
| Developer Device Platform Android phone: Google Pixel 8a on Android 15 (API 35), catalog ID `akita-35` | Budgets, device checks, and manual checks through Android Device Streaming | M0.3 |
| Developer Device Platform iPhone: iPhone SE (3rd generation) on iOS 26.3, catalog ID `iphonese3-26-3` | Device checks, the cold start, and the extensions if they run there (M1.6) | M0.3 |

The owner picked both phones on 2026-12-04 (M0.3). The Pixel 8a, with Google's Tensor G3 chip,
stands for a mid-range Android phone, and it also offers Android Device Streaming. The iPhone SE
(3rd generation), with Apple's A15 chip, is the slowest iPhone in the catalog, so the cold start
is checked on the hardest case. The
[device catalog](https://docs.cloud.google.com/developer-device-platform/device-catalog) lists
neither phone's storage. The Pixel 8a is sold with 128 or 256 GB, and the iPhone SE (3rd
generation) with 64, 128, or 256 GB; M1.6 records what each phone reports. The catalog's iPhones
run only iOS 18.3, 18.4, 26.3, and 26.5, so iOS 15 to 17 are checked only on the Simulator.

Developer Device Platform, in preview on 2026-12-02, runs a test for up to 3 h on an Android
phone and 1 h on an iPhone, so nothing that takes longer, such as a week of scheduled scans, can
run there (ADR-0027).

The price, from Google's
[product page](https://cloud.google.com/products/developer-device-platform#pricing) on
2026-12-04:

| Use of a physical phone | During the preview | From April 2027 |
| :- | :- | :- |
| A test run | $0.083 a minute | $0.20 a minute, or $250 a month for a reserved device slot |
| Android Device Streaming | $0.15 a minute | $0.20 a minute, or the same $250 slot, which covers both |

Runs are billed by the second, with a one-minute minimum. Ten minutes on one phone cost $0.83
during the preview and $2.00 from April 2027, and a slot pays for itself above 1,250 minutes a
month. The owner chose a budget alert at $50 a month for Aegis's Google Cloud project (M0.3). A
budget alert sends email but doesn't stop spending.

The owner's machine has 15 GB of memory; Gradle and an emulator together can run it out of
memory, so run one emulator at a time.

## Performance budgets

Each budget in `docs/00-overview.md`, "Budgets", is checked in the first environment that can
show its result (ADR-0027). The checks on the Linux host and the emulator run in CI on every
change and fail the job on a regression: a slower algorithm, a leak, or a bigger app. Their times
don't convert to a phone's, so they don't decide whether a budget is met. The checks on the
Developer Device Platform phones measure the budget itself, in the CI job that M1.6 adds, and
M9.4 measures every budget on the release candidate.

| Budget | In CI, on the host or the emulator | On a Developer Device Platform phone | From |
| :- | :- | :- | :- |
| Light and full scan time | Rust tests count the work a scan does over generated trees of 1,000 and 10,000 files: each file opened once and each byte hashed once, so work that grows faster than the file count fails | A timed light scan, and a timed full scan of 100,000 generated files with as many extra apps as a run can install, on the Android phone | M2.3, M2.6 |
| Light and full scan battery | None: the emulator has no battery | The energy a scan uses on the Android phone, read from its power rails by Macrobenchmark's `PowerMetric`, divided by the battery capacity the phone's maker publishes | M9.4 |
| Scan memory | Rust's peak heap during a scan, counted by a test allocator, and the whole app's peak on the API 37 emulator from `dumpsys meminfo` | The whole app's peak during a full scan, from `dumpsys meminfo`, on the Android phone | M2.3, M2.6 |
| Network Shield extension memory on iOS | Rust's heap at the expected blocklist size, on the host | The extension's peak on the iPhone, if the extension runs there (M1.6); otherwise open (ADR-0027) | M5.1, M5.4 |
| Network Shield lookup delay | A host benchmark of Rust's work for each packet, which fails above a limit that M5.2 sets | Lookups timed with the Shield on and off on the Android phone, and on the iPhone if the extension runs there | M5.2, M5.3, M5.4 |
| Cold start | The time to the first frame on the API 37 emulator, which fails when it grows | The time to the first frame on each phone | M1.6 |
| Download size | The size of the signed Android App Bundle and IPA, which fails when it grows | None: the size that Play Console and App Store Connect report is the measure | M9.1 |

`PowerMetric` reads the power rails (the phone's own sensors of current on each power supply)
that only the Google Pixel 6 and later phones expose, so M0.3 picked a Pixel. Google's
[Macrobenchmark documentation](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics)
names the Pixel 6, the Pixel 6 Pro, and newer phones, without saying whether that includes the
"a" models such as the Pixel 8a; `PowerMetric.deviceSupportsHighPrecisionTracking()` answers it
on the phone. A phone in a data center may stay on its charger, so a drop in its battery level
can't measure a scan. `PowerMetric` is experimental, and no documentation says whether it works
on Developer Device Platform. If it doesn't, or the Pixel 8a has no power rails, the battery
budgets stay open (ADR-0027).

## Automated checks and CI

M1.3 replaces `.github/workflows/ci.yml`, which still runs the earlier Kotlin app's Gradle build
and so fails on every run, with these jobs. They run on every push and pull request to `main`, as
the **CI** in `.claude/rules/testing.md` says:

| Job | Runs on | What it runs |
| :- | :- | :- |
| Rust checks | Linux | The **Check commands** in `.claude/rules/rust.md`, Rust coverage, and a short run of each fuzz target |
| Flutter checks | Linux | The **Check commands** in `.claude/rules/flutter.md`, Dart coverage, an Android debug build, and `integration_test/` on an Android emulator |
| iOS | macOS | `flutter build ios --simulator --debug`, `integration_test/` on the Simulator, and swift-format's lint |
| Generated code is current | Linux | Regenerates the bridge and the localizations, and fails on any difference (ADR-0009: commit generated code, and check in CI that it is current) |
| Documents | Linux | The consistency check from `/build-roadmap-and-docs`: task order and `Depends` lines in `docs/roadmap.md`, decision-record numbering and status, and that every cited task and record exists |
| CodeQL | Linux and macOS | Kotlin, Swift, Rust, and the workflows; CodeQL can't read Dart |

- **Coverage:** `tool/coverage.sh` (M1.3) measures Rust and Dart coverage and fails below the
  floors at its top, as the **Coverage command** and **Coverage floor** in
  `.claude/rules/testing.md` say.
- **Code scanning:** `.github/workflows/codeql.yml` runs CodeQL over the workflows, with its
  `security-extended` queries, on every push and pull request to `main` and every Monday. M1.3
  adds Kotlin, Swift, and Rust to it.
- **Dependencies:** `.github/dependabot.yml` has Dependabot open weekly update pull requests for
  the workflows' actions, and M1.3 adds pub, Cargo, and Gradle. Each update is reviewed like any
  new dependency (`docs/02-dependency-policy.md`).
- **Required checks:** making these jobs required before a merge is a repository setting only the
  owner can change.
- **Performance budgets:** each check in "Performance budgets" above fails its job, from the task
  that table names.

## Review checklists

Before a change is merged, its author and its reviewer check each item that applies:

- **Permissions and toggles:** a new or changed permission, entitlement, exported component, or
  toggle updates `docs/permissions.md` in the same change, with what it does, its risks, and its
  fallback (ADR-0004: a toggle, a description, and the risks for every feature that can affect
  other apps).
- **Privacy:** anything newly stored, kept longer, exported, or sent off the phone updates
  `PRIVACY.md` (ADR-0008: the license and privacy policy follow Denarii Dolor's), and the store
  forms are flagged for M9.2 and M9.3. Nothing new leaves the phone without a decision record
  (ADR-0013).
- **Honest claims:** text users see claims only what has been verified on a real phone. On iOS,
  no screen, notification, or listing text mentions virus or malware scanning (ADR-0002: iOS
  makes no malware-scanning claim).
- **Parsers:** a new or changed parser of untrusted input has limits in its spec, tests with
  hostile input, and a fuzz target (the **Untrusted input** in `.claude/rules/rust.md`).
- **Verdicts:** a new rule names itself in every finding it makes, and has a fixture it flags and
  one it doesn't (ADR-0015: verdicts are deterministic).
- **Removal:** no action on a finding runs without the user's confirmation (ADR-0024: Aegis
  removes nothing without the user's confirmation).
- **Threat model:** if one of the review triggers in `docs/threat-model.md` applies, that document
  is updated.
- **Documents:** the spec, the roadmap, and the **Status locations** change with the code, as
  "Documentation" in `CONTRIBUTING.md` lists.
