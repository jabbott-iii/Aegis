# 04 — Quality

A bug in a security app becomes a weakness on every phone that runs it, and a false positive can
cost a user their files. This document gives Aegis's test layers, how it measures detection, how
it handles malware samples, the devices it tests on, the automated checks, and the checklists for
review.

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
| Manual checks | What needs a person or real hardware: granting "All files access", a night of scheduled scans, the Shield beside another VPN, an iPhone's extensions | The reference phones (M0.3) | Written in each task's `Verify` |

A manual check is written as steps and an expected result in its task's `Verify` line, and the
task's notes record who ran it, on which phone, and when.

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
| Reference Android phone | Budgets, nightly scans, the Shield, manual checks | M0.3 |
| Reference iPhone | The extensions, nightly device checks, manual checks | M0.3 |

The owner's machine has 15 GB of memory; Gradle and an emulator together can run it out of
memory, so run one emulator at a time.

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
- **Performance budgets:** no test enforces the budgets in `docs/00-overview.md`, "Budgets", until
  M9.4 measures them on the reference phones.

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
