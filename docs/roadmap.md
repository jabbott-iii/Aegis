# Roadmap

## How to use this file

- Work from the top down. A task is unblocked when every task in its `Depends` line is ticked.
  `/next-task` picks the first unblocked task, or the one named.
- Tick a task only after its `Accept` results are met and its `Verify` commands ran and passed,
  as "Definition of done for a roadmap task" in `AGENTS.md` says.
- A milestone's exit criteria are checked by a person: the owner.
- Within each milestone, work moves through the environments in this order: the Linux host, the
  Android emulator (API 30 and API 37), macOS CI for iOS, the physical phones in Developer Device
  Platform (M0.3; ADR-0027: budgets and real-device checks use documentation, emulators, and
  Developer Device Platform), then Google Play's testing tracks and TestFlight. When a check
  needs an environment the session doesn't have, do the rest, leave the box unticked, and add
  `⏳ needs <environment>: <the check>`.
- `Decide first` lines are the owner's decisions, and every new package is one of them (ADR-0007:
  ask before each third-party package, and keep a register). A task that relies on a `Proposed`
  record starts by asking the owner to accept, change, or reject it. Record each answer in a dated
  `Note:` on the task.
- Add `Note:` lines under a task for what its work settled: versions pinned, numbers measured,
  conventions chosen, and anything left for a later task, by its ID.
- Task IDs never change and are never reused. `/phase-gates plan` can group the tasks into gated
  phases later.

## M0 — The plan, and the answers the build waits on

**Goal:** the documents for the new start, drafts of the license and privacy policy, the
Developer Device Platform phones and how each budget is checked, and the two spikes whose answers
the build depends on.

- [x] **M0.1 — docs: the rules, decisions, and documents for the new start**
  - Note: 2026-12-01: the owner imported Doctrina's skills; adopted the `writing`, `commits`,
    `roadmap-and-docs`, `flutter`, `rust`, `android`, `kotlin`, `swift`, and `testing` rules,
    filled in for Aegis; answered the questions recorded in ADR-0002 to ADR-0007; and approved the
    blueprint for these documents. ADR-0009 to ADR-0024 are drafts the owner hasn't accepted yet.
  - Note: 2026-12-01: `README.md` and `CONTRIBUTING.md` were rewritten for the new start.
    `SECURITY.md` and the templates in `.github/` still describe the Kotlin app; `/fix-doc-drift`
    and `/set-up-github` can update them.
  - Note: 2026-12-01: `/set-up-github` rewrote `SECURITY.md`, the issue form, and the pull
    request template for the new start, and added `.github/CODEOWNERS`, which names the owner for
    every path.
  - Depends: none
  - Do:
    - Write the core documents, `threat-model.md`, `permissions.md`, the decision log, a spec for
      each part, and this roadmap in `docs/`, as `.claude/rules/roadmap-and-docs.md` shapes them.
    - Write `AGENTS.md` and `CLAUDE.md`, and rewrite `README.md` and `CONTRIBUTING.md`.
  - Accept:
    - Every document that "Read before working" in `AGENTS.md` lists exists.
    - Every task and decision record that a document cites exists.
    - No adopted rule has a value that still reads `[FILL IN: …]`.
  - Verify: the check in step 6 of `.claude/skills/build-roadmap-and-docs/SKILL.md`, run over
    `docs/roadmap.md`, `docs/decisions.md`, every file in `docs/` and `docs/specs/`, `AGENTS.md`,
    `README.md`, and `CONTRIBUTING.md` (expect `Roadmap and decision records OK`);
    `grep -n '^- \*\*.*\[FILL IN' .claude/rules/*.md` (expect no output)

- [x] **M0.2 — legal: draft the license and privacy policy from Denarii Dolor's**
  - Note: 2026-12-01: the owner accepted ADR-0013, ADR-0016, ADR-0018, and ADR-0019, which the
    privacy policy describes. Drafting found three more changes the owner chose: ADR-0025 rewrites
    the license's "Your data" section and adds Apple's minimum terms for App Store copies, and
    ADR-0026 keeps Aegis's data out of cloud backups, which the policy and Section 5 now state.
    The **Accept** line's "the changes ADR-0008 lists" now covers ADR-0025's too.
  - Note: 2026-12-01: the sources are Denarii Dolor's `LICENSE` v1.0 (commit `a964f3a`) and its
    `PRIVACY.md` effective November 20, 2026 (commit `f0c1c64`), the newest version, which adds a
    "Rating, sharing and feedback" section. The website at jabbott.dev still shows the version
    effective October 4, 2026.
  - Note: 2026-12-01: the policy keeps Denarii Dolor's style: one paragraph per line, so a diff
    against it stays readable, and no comma before the "and" or "or" of a short list.
  - Note: 2026-12-01: the owner reviewed every change in `LICENSE` and `PRIVACY.md` from Denarii
    Dolor's texts and approved both drafts as written.
  - Depends: M0.1
  - Do:
    - Copy Denarii Dolor's `LICENSE` (version 1.0) to `LICENSE`, and change only what ADR-0008
      (the license and privacy policy follow Denarii Dolor's) lists: the product name, the App
      Store beside Google Play, and a section on the limits of detection in place of "Not
      financial advice".
    - Write `PRIVACY.md` from Denarii Dolor's policy, with sections on signature downloads
      (ADR-0013), the Network Shield's DNS forwarding (ADR-0016), what scans read and what reports
      keep (ADR-0018, ADR-0019), the permissions in `docs/permissions.md`, and deleting data.
    - Mark both as drafts until M8.3.
  - Accept:
    - A diff against Denarii Dolor's texts shows only the changes ADR-0008 lists.
    - The owner has reviewed each change.
  - Verify: `diff` of `LICENSE` against Denarii Dolor's `LICENSE` (expect only the listed
    sections to differ); the owner's review, recorded in a dated `Note:`

- [ ] **M0.3 — release: pick the Developer Device Platform phones and how each budget is checked**
  - Note: 2026-12-02: the owner's choice: check the budgets with documentation and emulators
    wherever those can show the result, and run every check that needs a real phone on Google
    Cloud's Developer Device Platform, in place of two reference phones on hand (ADR-0027). This
    task first picked those phones; the owner's choice rescoped it.
  - Note: 2026-12-04: the owner's choices: a Google Pixel 8a on Android 15 (`akita-35`) and an
    iPhone SE (3rd generation) on iOS 26.3 (`iphonese3-26-3`), now in the device matrix in
    `docs/04-quality.md` with the price; a new Google Cloud project for Aegis alone; and a budget
    alert at $50 a month. A budget alert sends email but doesn't stop spending.
  - Note: 2026-12-04: what Developer Device Platform's documentation said on December 3–4, 2026,
    about each open question:
    - iOS signing, entitlements, and app groups: it re-signs the app and its test bundle with a
      provisioning profile of its own (Apple's file that names the certificate, phones, and
      entitlements an app may use), so a build needs only a valid development certificate and
      profile, with no phones to register
      ([iOS XCTest](https://docs.cloud.google.com/developer-device-platform/device-run/ios)). It
      doesn't say which entitlements or app groups survive that, and its flags have no
      counterpart to Firebase Test Lab's `--test-special-entitlements`
      ([flag translation](https://docs.cloud.google.com/developer-device-platform/migrate/flag-command-translation)).
      M1.6 checks this on the iPhone, as ADR-0027 says.
    - SIM cards: not documented, by Developer Device Platform or by Firebase Test Lab.
    - Extra apps: an Android run installs at most 20 packages in all, through
      `--pre-target-apps` and `--post-target-apps`, and doesn't say whether the app under test
      counts; an iOS run installs at most 20 extra IPAs
      ([sessions reference](https://docs.cloud.google.com/developer-device-platform/reference/device-run/rest/v1alpha/projects.locations.sessions)).
    - Shell commands such as `appops`: not documented. A run grants every runtime permission by
      default, can capture `dumpsys` output and a bug report
      ([Android instrumentation](https://docs.cloud.google.com/developer-device-platform/device-run/android-instrument)),
      and a separate kind of run starts a native program or a `/system/bin/sh` script on the
      phone
      ([Android executable](https://docs.cloud.google.com/developer-device-platform/device-run/android-executable)).
      The catalog's example output shows a Pixel as a production (`user`) build, which doesn't
      allow `adb root`.
    - Also not documented: each phone's storage and memory, power rails, Macrobenchmark, and
      whether a phone stays on its charger
      ([device catalog](https://docs.cloud.google.com/developer-device-platform/device-catalog)).
    - iOS is still early: the overview says iOS support is coming soon, iOS runs use `gcloud
      alpha`, and the troubleshooting page makes no commitment to Flutter Driver, though
      `integration_test/` runs as a plain instrumentation test and XCTest
      ([overview](https://docs.cloud.google.com/developer-device-platform/overview),
      [troubleshooting](https://docs.cloud.google.com/developer-device-platform/troubleshooting)).
  - Note: 2026-12-04: ADR-0027's context, written on 2026-12-02, says the prices after April 30,
    2027 weren't published. They are now: $0.20 a minute on a physical phone, or $250 a month for
    a reserved device slot (`docs/04-quality.md`, "Device matrix").
  - ⏳ needs the owner's Google Cloud account: create the project for Aegis with billing turned
    on, enable the three APIs that the
    [quickstart](https://docs.cloud.google.com/developer-device-platform/quickstart) lists
    (`gcloud services enable devicerun.googleapis.com devicestreaming.googleapis.com
    testing.googleapis.com`), set the
    budget alert at $50 a month, and confirm that both exist in a dated `Note:`.
  - Depends: M0.1
  - Decide first: the Google Cloud project, with billing, and its monthly spending limit; which
    mid-range Android phone and which iPhone to pick from Developer Device Platform's catalog. A
    Google Pixel 6 or later lets the battery budgets read the phone's power use
    (`docs/04-quality.md`, "Performance budgets").
  - Do:
    - The owner creates the Google Cloud project with billing turned on, turns on Developer Device
      Platform, and sets a budget alert at the monthly limit.
    - Record each phone's model, OS version, and storage, and the price of a run, in the device
      matrix in `docs/04-quality.md`.
    - Record in a `Note:` what Developer Device Platform's documentation says about each open
      question in ADR-0027 and `docs/04-quality.md`: iOS signing, entitlements, and app groups;
      SIM cards; how many extra apps a test can install; and whether a test can run shell
      commands such as `appops`.
  - Accept:
    - The device matrix lists both phones and the price.
    - Each check in `docs/04-quality.md`, "Performance budgets", can run on the phones picked, or
      the owner has changed it.
  - Verify: read the device matrix and the `Note:` (expect both phones, the price, and an answer
    or "not documented" for each open question); the owner confirms that the project and its
    budget alert exist

- [ ] **M0.4 — android: spike: scheduled scans at 01:00**
  - ⏳ needs a real phone (ADR-0027): the 7 nights on a real Android phone. A Developer Device
    Platform run lasts at most 3 h, so the owner decides where they run when this task starts.
  - Depends: M0.1
  - Do:
    - In `spikes/scheduling/`, which the app never ships, schedule a WorkManager one-time job for
      01:00 and start a foreground service from it.
    - Measure how late the job starts over 7 nights on the API 30 and API 37 emulators with Doze
      forced (`adb shell dumpsys deviceidle force-idle`), and on a real Android phone.
    - Find which foreground-service type a scan as long as the full scan's budget may use on
      Android 14 to 17, and its time limits.
    - Compare the two ways a background scan can reach Rust, a Flutter engine kept in the service
      or a direct JNI call, by memory and start time.
  - Accept:
    - A dated `Note:` records each measurement, the chosen service type, and the chosen way to
      reach Rust.
    - ADR-0021 (scheduling uses WorkManager and BGTaskScheduler) reflects the result, or a new
      record replaces it, and the owner has accepted it.
  - Verify: the measurements in the `Note:` (expect one row per night and device); the owner's
    acceptance, recorded in a dated `Note:`

- [ ] **M0.5 — intel: spike: threat-intelligence sources, licenses, and hosting**
  - Depends: M0.1
  - Do:
    - List candidate feeds for file hashes, malicious domains and URLs, stalkerware indicators,
      and scam patterns, such as abuse.ch's MalwareBazaar, URLhaus, and ThreatFox.
    - Read each one's license and terms for redistribution in a paid app, and measure its size.
    - Decide where bundles are built and signed, with the root key offline (ADR-0014), and where
      they are hosted.
    - Record the results in `docs/specs/intel.md`, "Sources", and a row per source in the register
      in `docs/02-dependency-policy.md`.
  - Accept:
    - The owner approves or refuses each source in the register.
  - Verify: read the register (expect a dated row per source); read `docs/specs/intel.md`,
    "Sources" (expect each source's terms and size)

**Exit criteria (M0):** the owner has reviewed the legal drafts, has picked the Developer Device
Platform phones and set a spending limit, and has accepted the choices from both spikes.

---

## M1 — An app on Android and iOS that calls Rust, built and tested in CI

**Goal:** an installable app shell on both platforms, styled like jabbott.dev, that calls Rust,
with CI on Linux and macOS.

- [ ] **M1.1 — ui: create the Flutter project**
  - Note: 2026-12-01: the owner chose to write the root `.gitignore` ahead of this task, with
    `/set-up-github`. It covers every path in **Never commit** and the root patterns of Flutter
    3.50.1's app template. `flutter create` doesn't overwrite a file that exists, so this task
    checks that file against the template instead of writing it; the template still adds its own
    `android/.gitignore` and `ios/.gitignore`.
  - Depends: M0.1
  - Decide first: approve `material_ui` and `flutter_lints` in the register; accept ADR-0012
    (Flutter 3.50.1, Rust 1.100.0, Android 11 and iOS 15 or later, and `dev.jabbott.aegis`).
  - Do:
    - Run `flutter create --org dev.jabbott --project-name aegis --platforms android,ios .` at the
      repository root.
    - Set the versions and IDs that ADR-0012 gives, and the lints and `.editorconfig` that
      `flutter.md` and `kotlin.md` give.
    - Check that the root `.gitignore`, written ahead of this task, covers every path in **Never
      commit** in `commits.md` and the root patterns of the template.
    - Record in a `Note:` the Kotlin, Android Gradle plugin, and Gradle versions and the Swift
      language mode that the template sets.
  - Accept:
    - The app starts on the API 30 and API 37 emulators.
    - `flutter pub get` fails with any Flutter version other than 3.50.1.
  - Verify: `dart format --output=none --set-exit-if-changed .` (expect no output); `flutter
    analyze` (expect `No issues found!`); `flutter test` (expect all tests pass); `flutter build
    apk --debug` (expect a built APK)

- [ ] **M1.2 — bridge: the Rust workspace and the bridge, called from Dart on both platforms**
  - Depends: M1.1
  - Decide first: approve the bridge's packages, crate, and code generator in the register; accept
    ADR-0009, ADR-0010, and ADR-0011.
  - Do:
    - Create the workspace in `rust/` with the toolchain, lints, and targets that `rust.md` gives,
      and the `core` and `bridge` crates.
    - Add `flutter_rust_bridge.yaml` and the native-assets hook, and a first call that returns the
      core crate's version (`docs/specs/bridge.md`, "The API").
    - Commit the generated code (ADR-0009).
  - Accept:
    - The app shows the Rust core's version on the API 30 and API 37 emulators.
  - Verify: the Rust **Check commands** in `rust.md` (expect each to pass); `flutter test
    integration_test/bridge_test.dart -d <emulator>` on the API 30 and API 37 emulators (expect
    pass)

- [ ] **M1.3 — ci: CI on Linux and macOS, CodeQL, coverage, and the generated-code check**
  - Note: 2026-12-01: the owner chose to fix two files that failed on every run ahead of this
    task, with `/set-up-github`. `codeql.yml` now scans only the workflows (`actions`, with the
    `security-extended` queries), with `actions/checkout` v7.0.1 and `github/codeql-action`
    v4.39.5, both approved in the register; this task adds Kotlin, Swift, and Rust to its matrix.
    `dependabot.yml` lists only `github-actions`; this task adds pub, Cargo, and Gradle. `ci.yml`
    still calls `./gradlew` until this task replaces it.
  - Depends: M1.2
  - Decide first: approve the actions and rustup's `llvm-tools` in the register; which Xcode to
    pin.
  - Do:
    - Replace `.github/workflows/ci.yml`, which still calls `./gradlew`, with the jobs that **CI**
      in `testing.md` lists, each action pinned to a commit, and add Kotlin, Swift, and Rust to
      the matrix in `codeql.yml`.
    - Build iOS for the Simulator and run the integration tests there on GitHub's macOS runner
      (ADR-0005: ship Android and iOS together, building iOS on macOS CI).
    - Add `tool/coverage.sh` with floors from the first measurement, and `tool/check_docs.py`,
      which runs the documents check from M0.1 in CI.
    - Update `.github/dependabot.yml` for pub, Cargo, Gradle, and GitHub Actions.
  - Accept:
    - A pull request runs every job, and every job passes, including the iOS build and Simulator
      tests.
  - Verify: the pull request's workflow run on GitHub (expect every job green); `tool/coverage.sh`
    (expect every figure at or above its floor); `python3 tool/check_docs.py` (expect `Roadmap and
    decision records OK`)

- [ ] **M1.4 — ui: the jabbott.dev theme and the app shell**
  - Depends: M1.3
  - Decide first: approve Saira and JetBrains Mono in the register; the light theme's darker teal;
    accept ADR-0023 (`ChangeNotifier` view models and Flutter's `Navigator`).
  - Do:
    - Build the theme that `docs/specs/app.md`, "The theme", describes, dark by default, with the
      light option and "match the device" (ADR-0006).
    - Build the shell with the five destinations in `docs/specs/app.md`, "Screens", with Scan
      shown as Checks on iOS (ADR-0002). Hold the theme choice in memory until M2.7 stores it.
  - Accept:
    - Every text and background pair in both themes meets WCAG 2.2 AA contrast.
    - With reduced motion turned on, the backdrop doesn't move.
    - Each destination renders in both themes on Android and on the iOS Simulator.
  - Verify: `flutter test test/app/theme_test.dart` (expect pass, including the contrast checks);
    `flutter test` (expect all tests pass); CI's iOS job (expect green)

- [ ] **M1.5 — ui: English strings from ARB files**
  - Depends: M1.4
  - Decide first: approve `intl` and `flutter_localizations` in the register.
  - Do:
    - Add `l10n.yaml` and `lib/l10n/app_en.arb`, and move every string users see in the shell
      into it.
    - Commit the generated localizations (ADR-0009).
  - Accept:
    - Every string users see in `lib/features/` comes from `AppLocalizations`.
  - Verify: `flutter gen-l10n` then `git diff --exit-code lib/l10n/` (expect no difference);
    `flutter test` (expect all tests pass)

- [ ] **M1.6 — ci: integration tests on the Developer Device Platform phones**
  - Note: 2026-12-02: added for ADR-0027 (budgets and real-device checks use documentation,
    emulators, and Developer Device Platform), the owner's choice.
  - Note (from M0.3): 2026-12-04: the phones are `akita-35` and `iphonese3-26-3`. Google's
    [list of products that support identity federation](https://docs.cloud.google.com/iam/docs/federated-identity-supported-services)
    doesn't name Device Run, so whether CI can sign in through Workload Identity Federation
    isn't documented. From January 18, 2027, the account that submits a run needs
    `roles/storage.objectViewer` on its input buckets and `roles/storage.objectUser` on its
    output buckets
    ([share storage](https://docs.cloud.google.com/developer-device-platform/device-run/share-storage)).
    The catalog lists neither phone's storage, so record what each phone reports in the device
    matrix in `docs/04-quality.md`.
  - Depends: M0.3, M1.3
  - Decide first: approve the Google Cloud CLI and the actions that sign CI in to Google Cloud in
    the register; how CI signs in, preferring Workload Identity Federation (short-lived tokens
    that GitHub's own identity grants, so no key file exists) if Developer Device Platform
    accepts it; how often the job runs, given the price of each run; and the iOS development
    certificate and provisioning profile that a run on an iPhone needs, stored as CI secrets.
  - Do:
    - Add a CI job that builds the Android test APKs and the iOS test bundle, as the
      `integration_test` package's README gives them for Firebase Test Lab, and runs
      `integration_test/` on both phones that M0.3 picked, through `gcloud beta device-run
      sessions submit instrumentation` and `gcloud alpha device-run sessions submit xctest`.
    - Add the cold-start check that `docs/04-quality.md`, "Performance budgets", gives this task.
    - Check whether the iOS app keeps its app group and the Network Extension entitlement on the
      iPhone, and record the answer in a `Note:` for M5.1, M5.4, and M6.5 (ADR-0027).
  - Accept:
    - `bridge_test.dart` passes on both phones, and each run's results name the phone, its OS
      version, and the commit.
    - No key file or other secret appears in the repository or the logs.
  - Verify: the workflow's run on GitHub (expect the Developer Device Platform job green, with a
    run on each phone); `git grep -n private_key` (expect no output)

**Exit criteria (M1):** the owner installs the shell from CI's build on an Android emulator, sees
the iOS Simulator build's screenshots in both themes, and sees CI green on `main`, including the
runs on both Developer Device Platform phones.

---

## M2 — Manual scans on Android, with reports

**Goal:** on Android, the user runs a light or full scan by hand, follows it, acts on what it
finds, finds every report by year and month, and exports one as CSV or PDF.

- [ ] **M2.1 — core: verdicts, findings, scan kinds, and the report model**
  - Depends: M1.2
  - Do:
    - Build the types in `docs/specs/core.md`, "Verdicts and findings", "Scan kinds", and "The
      report model" (ADR-0015: verdicts are deterministic).
  - Accept:
    - Each invariant in `docs/specs/core.md`, "Invariants", has a test.
  - Verify: `cargo test -p aegis-core --locked`, from `rust/` (expect pass); the Rust **Check
    commands** (expect each to pass)

- [ ] **M2.2 — intel: the bundle format, its verification, and a bundle shipped in the app**
  - Depends: M0.5, M2.1
  - Note (from M0.2): 2026-12-01: the owner accepted ADR-0013; ADR-0014 stays `Proposed`.
  - Decide first: approve `ed25519-dalek` in the register; accept ADR-0013 and ADR-0014; where
    the root key is kept offline (`docs/05-release.md`).
  - Do:
    - Build the format and the checks in `docs/specs/intel.md`, "The bundle format" and
      "Verification".
    - Ship a seed bundle in `assets/`, signed as `docs/05-release.md` describes. Tests use test
      keys only.
  - Accept:
    - A bundle with a bad signature, an expired signing key, an older sequence number, or an
      unknown format version is refused before any section is read.
    - The seed bundle verifies with the root public key in the app.
  - Verify: `cargo test -p aegis-intel --locked`, from `rust/` (expect pass)

- [ ] **M2.3 — scan: walking storage with limits, hashing, and matching**
  - Depends: M2.2
  - Decide first: approve `sha2` in the register.
  - Do:
    - Build `docs/specs/scan.md`, "Walking storage", "Matching", "Limits", and "Progress and
      canceling", and the target list in "The light scan's hiding spots", tuning that list and
      recording why in a `Note:`.
    - Add the checks that `docs/04-quality.md`, "Performance budgets", gives this task.
  - Accept:
    - A full scan of a fixture tree finds the EICAR test file wherever it's put; a light scan
      finds it only in the hiding spots.
    - Symbolic-link loops, very deep trees, and very large files stay within the limits, and each
      skipped file is reported with its reason.
    - A canceled scan stops before it opens another file.
  - Verify: `cargo test -p aegis-scan --locked`, from `rust/` (expect pass)

- [ ] **M2.4 — apk: APK, manifest, and signing-certificate parsing, fuzzed**
  - Depends: M2.3
  - Decide first: approve the `zip` crate, or a reader of Aegis's own; approve cargo-fuzz and a
    pinned nightly toolchain in the register.
  - Do:
    - Build `docs/specs/apk.md`, "Reading an APK", "The manifest", "The signing certificate", "DEX
      heuristics", and "Limits", and have `scan` hand APKs to it.
    - Add fuzz targets in `rust/fuzz/` for the APK reader, the manifest parser, and the bundle
      parser from M2.2.
  - Accept:
    - Test APKs built from source in `tests/fixtures/` match on package name and on certificate
      digest.
    - ZIP bombs, overlapping entries, and entry names that leave the archive are refused within
      the limits.
    - Each fuzz target runs for 10 minutes with no crash.
  - Verify: `cargo test -p aegis-apk --locked`, from `rust/` (expect pass); `cargo fuzz run
    <target> -- -max_total_time=600` for each target, from `rust/` with the pinned nightly
    (expect no crash)

- [ ] **M2.5 — android: the installed-app list and the "All files access" flow**
  - Note (from M0.2): 2026-12-01: the owner accepted ADR-0018.
  - Depends: M1.4, M2.1
  - Decide first: accept ADR-0018 ("All files access" and the full app list).
  - Do:
    - Build `docs/specs/android.md`, "The app list" and "Storage access", and the onboarding step
      that asks for "All files access" (`docs/specs/app.md`, "Screens").
    - Draft the Google Play declarations for both permissions in `docs/permissions.md`.
  - Accept:
    - On the API 30 and API 37 emulators, granting and refusing "All files access" both work, and
      without it the app offers scans of the installed apps only.
    - The app list includes an app that the test installs.
  - Verify: `flutter test integration_test/app_list_test.dart -d <emulator>` on both emulators
    (expect pass); grant and then revoke the permission in Settings, and observe the app's
    screen change each time

- [ ] **M2.6 — android: the scan service, with progress and cancel**
  - Note (from M0.3): 2026-12-04: a Developer Device Platform run on Android installs at most 20
    packages in all, and its documentation doesn't say whether the app under test counts. At
    least 130 of the full scan's 150 installed apps must therefore already be on the Pixel 8a;
    record how many apps the phone holds during the run.
  - Depends: M0.4, M1.6, M2.4, M2.5
  - Do:
    - Build `docs/specs/android.md`, "The scan service", with the service type and the way to
      reach Rust that M0.4 chose, and the stream in `docs/specs/bridge.md`, "Progress streams".
    - Add the checks that `docs/04-quality.md`, "Performance budgets", gives this task.
  - Accept:
    - A full scan of a fixture folder keeps running with the app in the background, shows its
      progress in its notification, and stops when it's canceled from the notification or from
      the app.
  - Verify: `flutter test integration_test/scan_service_test.dart -d <emulator>` on the API 30 and
    API 37 emulators (expect pass); the Developer Device Platform job in CI (expect both scans'
    time and the scan's memory within their budgets on the Android phone)

- [ ] **M2.7 — store: the report database, filed by year and month**
  - Note (from M0.2): 2026-12-01: the owner accepted ADR-0019. ADR-0026 (Aegis keeps its data out
    of cloud backups and device-to-device transfers) applies when this task creates the database:
    set the Android manifest's backup rules, and mark the iOS folders excluded from backup, as
    `docs/specs/android.md` and `docs/specs/ios.md`, "Backups", describe.
  - Depends: M2.1
  - Decide first: approve `rusqlite` with SQLite bundled in the register; accept ADR-0019.
  - Do:
    - Build `docs/specs/store.md`, "The database", "Filing reports by year and month",
      "Settings", and "Migrations", and move the theme choice from memory into the store.
  - Accept:
    - Reports started in December 2026 and January 2027 appear under their own years and months.
    - Filtering by kind returns only reports of that kind.
    - A database with a newer schema than the app knows is refused, not overwritten.
  - Verify: `cargo test -p aegis-store --locked`, from `rust/` (expect pass)

- [ ] **M2.8 — ui: the Scan screen: run a light or full scan, follow it, act on findings**
  - Depends: M2.6, M2.7
  - Decide first: accept ADR-0024 (Aegis removes nothing without the user's confirmation).
  - Do:
    - Build the Scan screen in `docs/specs/app.md`, "Screens", with each finding's actions:
      uninstalling through the system prompt, deleting a file after confirmation, or keeping it.
  - Accept:
    - A full scan finds the EICAR test file and a test APK in a fixture folder, and nothing is
      removed until the user confirms.
    - A stalkerware finding explains the safety risk before it offers removal.
  - Verify: `flutter test test/features/scan/` (expect pass); `flutter test
    integration_test/scan_flow_test.dart -d <API 37 emulator>` (expect pass)

- [ ] **M2.9 — ui: the Reports screen: years, months, and the light/full filter**
  - Depends: M2.8
  - Do:
    - Build the Reports screen in `docs/specs/app.md`, "Screens" and "Reports and export".
  - Accept:
    - Reports appear under their years and then months, the filter shows light scans, full scans,
      or both, and late starts are marked.
    - A report shows its findings and what it skipped.
  - Verify: `flutter test test/features/reports/` (expect pass)

- [ ] **M2.10 — ui: export a report as CSV or PDF, and share it**
  - Depends: M2.9
  - Decide first: accept ADR-0020 (CSV in Rust, PDF through each platform's API) and ADR-0022;
    AndroidX's `FileProvider` or a provider of Aegis's own for sharing files, in the register.
  - Do:
    - Build `docs/specs/store.md`, "CSV export"; `docs/specs/app.md`, "Reports and export"; and the
      PDF and share sections of `docs/specs/android.md` and `docs/specs/ios.md`, "Review, share,
      and PDF". Build the iOS side now, with a test report, so both platforms match.
  - Accept:
    - A CSV opens in a spreadsheet with a cell that starts with `=` shown as text.
    - A PDF opens and lists the report's findings, on both platforms.
    - The share sheet opens with the file on both platforms.
  - Verify: `cargo test -p aegis-store --locked`, from `rust/` (expect pass); `flutter test
    integration_test/export_test.dart -d <API 37 emulator>` (expect pass); CI's iOS job (expect
    green)

**Exit criteria (M2):** on the Developer Device Platform Android phone, through Android Device
Streaming, the owner runs both scans by hand, sees the test files found, finds the reports by
month, filters them, and exports one in each format.

---

## M3 — Scans run on their own every night, with fresh signatures

**Goal:** on Android, a light scan every night and a full scan every Monday from 01:00 local time,
with signatures updated before each scheduled scan.

- [ ] **M3.1 — core: the schedule rules**
  - Depends: M2.1
  - Do:
    - Build `docs/specs/core.md`, "The schedule rules" (ADR-0003: a light scan every night and a
      full scan on Mondays, from 01:00 local time).
  - Accept:
    - Tests cover a Monday's full scan, the late threshold, a missed night, a missed full scan
      replacing the next light scan, a manual scan leaving the schedule alone, and nights where a
      daylight-saving change skips or repeats 01:00.
  - Verify: `cargo test -p aegis-core --locked`, from `rust/` (expect pass)

- [ ] **M3.2 — android: nightly scans through WorkManager**
  - ⏳ needs a real phone (ADR-0027): seven real nights on a real Android phone. A Developer
    Device Platform run lasts at most 3 h, so the owner decides where they run when this task
    starts.
  - Depends: M2.8, M3.1
  - Decide first: approve WorkManager and its test library in the register; accept ADR-0021 as
    M0.4 left it.
  - Do:
    - Build `docs/specs/android.md`, "Nightly scheduling".
  - Accept:
    - On an emulator whose clock and Doze state the test drives, a simulated week runs six light
      scans and one Monday full scan, each filed as scheduled, and late when started late.
    - After a reboot and after a time-zone change, the next due time is still the next local
      01:00.
  - Verify: `flutter test integration_test/schedule_test.dart -d <API 37 emulator>` (expect pass);
    seven real nights on a real Android phone (expect seven reports, Monday's full)

- [ ] **M3.3 — intel: signature updates**
  - Note (from M0.2): 2026-12-01: on iOS, mark the folder of downloaded bundles excluded from
    backup (ADR-0026: Aegis keeps its data out of cloud backups; `docs/specs/ios.md`, "Backups").
  - Depends: M3.2
  - Decide first: which side downloads, Dart or Kotlin, given M0.4's choice; the host from M0.5.
  - Do:
    - Build `docs/specs/intel.md`, "Updates", run before each scheduled scan and when the user asks.
  - Accept:
    - A newer bundle is installed in one step; a forged, older, or truncated one is refused, and
      the installed one is kept.
    - The update request carries no account, device ID, or app list (ADR-0013), as seen by a local
      test server.
  - Verify: `cargo test -p aegis-intel --locked`, from `rust/` (expect pass); `flutter test
    integration_test/update_test.dart -d <API 37 emulator>` against the local test server (expect
    pass)

- [ ] **M3.4 — ui: the schedule on Home and Scan, and finding notifications**
  - Depends: M3.3
  - Do:
    - Show the next scheduled scan and its kind on Home and Scan, as "about 01:00"
      (`docs/specs/app.md`, "Screens"), and post a notification when a scheduled scan finds
      something.
  - Accept:
    - Home shows the next due scan's kind and day.
    - A scheduled scan with findings posts a notification that opens its report.
  - Verify: `flutter test test/features/home/` (expect pass); `flutter test
    integration_test/schedule_test.dart -d <API 37 emulator>` (expect pass)

**Exit criteria (M3):** over one week on a real Android phone, wherever the owner placed M3.2's
check (ADR-0027), six light scans and one Monday full scan each file a report, late starts are
marked, and the signatures update.

---

## M4 — Device audit on Android and iOS

**Goal:** both platforms check the phone's security settings and link to each fix, and iOS runs
its nightly device check.

- [ ] **M4.1 — audit: the rules**
  - Depends: M2.2
  - Do:
    - Build `docs/specs/audit.md`, "The rules", over the facts in "Device facts".
  - Accept:
    - Each rule has a test with facts that trigger it and facts that don't.
  - Verify: `cargo test -p aegis-audit --locked`, from `rust/` (expect pass); `cargo tree -p
    aegis-audit -e normal --depth 1 --locked`, from `rust/` (expect `aegis-core` and `aegis-intel`
    as its only dependencies)

- [ ] **M4.2 — android: device facts**
  - Depends: M2.5, M4.1
  - Do:
    - Build `docs/specs/android.md`, "Device facts".
  - Accept:
    - Facts set on the emulator with `adb`, such as turning on developer options, appear in the
      audit's findings.
  - Verify: `flutter test integration_test/audit_test.dart -d <emulator>` on the API 30 and API 37
    emulators (expect pass)

- [ ] **M4.3 — ios: device facts**
  - ⏳ needs a real phone (ADR-0027): turning a real iPhone's passcode off and on, which no test
    can do. The owner decides where this runs when the task starts.
  - Depends: M4.1
  - Do:
    - Build `docs/specs/ios.md`, "Device facts".
  - Accept:
    - The Simulator's facts reach the audit, and the facts iOS doesn't expose are reported as
      unknown, not as safe.
  - Verify: CI's iOS Simulator job with `integration_test/audit_test.dart` (expect green); the
    Developer Device Platform job with the same test on the iPhone (expect green); on a real
    iPhone, turn the passcode off and on and observe the finding appear and clear

- [ ] **M4.4 — ui: the Device audit screen**
  - Depends: M4.2, M4.3
  - Do:
    - Build the Device audit screen in `docs/specs/app.md`, "Screens", with each fix opening the
      right Settings screen.
  - Accept:
    - Each finding names its fix, and the fix's button opens the matching Settings screen.
  - Verify: `flutter test test/features/protection/` (expect pass)

- [ ] **M4.5 — ios: the nightly device check**
  - ⏳ needs a real phone (ADR-0027): a week on a real iPhone. A Developer Device Platform run
    lasts at most 1 h on iOS, so the owner decides where it runs when this task starts.
  - Depends: M2.7, M3.3, M4.4
  - Decide first: how the background task reaches Rust, through a Flutter engine or a C
    interface; the choice gets a decision record of its own.
  - Do:
    - Build `docs/specs/ios.md`, "The nightly device check".
  - Accept:
    - Each run refreshes the bundle and files a device-check report under its year and month.
  - Verify: CI's iOS Simulator job, which calls the task's handler directly (expect green); a week
    on a real iPhone (expect a device-check report on most nights, each started after 01:00)

**Exit criteria (M4):** on both Developer Device Platform phones, the owner sees the audit's
findings and, on Android, follows a fix; on a real iPhone, the owner finds a week of device-check
reports (ADR-0027).

---

## M5 — Network Shield on Android and iOS

**Goal:** a toggle that blocks known malicious, phishing, and scam domains for every app at the DNS
level, on both platforms.

- [ ] **M5.1 — shield: spike: a DNS-only VPN on Android and Rust in an iOS packet tunnel**
  - ⏳ needs a real phone (ADR-0027), unless M1.6 found that the Developer Device Platform iPhone
    keeps the app's entitlement and app group: the extension's memory on a real iPhone.
  - Depends: M1.3, M1.6
  - Do:
    - In `spikes/shield/`, which the app never ships, route only DNS through Android's
      `VpnService`, and check how Android's Private DNS and apps with their own encrypted DNS
      behave. Check whether a test can accept Android's VPN consent dialog on the Developer
      Device Platform Android phone.
    - Build an iOS packet-tunnel extension that links a Rust static library, and measure its
      memory on the Simulator, and on the Developer Device Platform iPhone if M1.6 found that the
      app keeps its entitlement and app group there.
    - Choose how blocked names are answered and which resolver unblocked lookups go to.
    - Check whether the Simulator can run a packet-tunnel provider, and propose a decision record
      for how Swift in the extensions calls Rust, which can't go through the bridge.
  - Accept:
    - A dated `Note:` records each finding and choice, and ADR-0016 (the Shield blocks at DNS
      only) reflects them, or a new record replaces it, accepted by the owner.
    - The owner has accepted, changed, or rejected the record on calling Rust from Swift.
  - Verify: the measurements in the `Note:`; the owner's acceptance, recorded in a dated `Note:`

- [ ] **M5.2 — shield: DNS parsing and blocking, fuzzed**
  - Depends: M2.4, M5.1
  - Do:
    - Build `docs/specs/shield.md`, "DNS parsing", "Blocking decisions", "Failing open", and
      "Limits", with a fuzz target for the DNS parser.
    - Add the check that `docs/04-quality.md`, "Performance budgets", gives this task.
  - Accept:
    - Blocked names, their subdomains, and names on the user's allow list are decided as the spec
      says.
    - Malformed packets, such as compression loops, are refused within the limits, and the fuzz
      target runs for 10 minutes with no crash.
  - Verify: `cargo test -p aegis-shield --locked`, from `rust/` (expect pass); `cargo fuzz run
    shield_packet -- -max_total_time=600`, from `rust/` with the pinned nightly (expect no crash)

- [ ] **M5.3 — android: the Shield's VpnService**
  - Depends: M2.7, M5.2
  - Do:
    - Build `docs/specs/android.md`, "The VPN service".
  - Accept:
    - With a test bundle, a blocked test domain leads nowhere, and other lookups work.
    - When the Rust side fails, lookups keep working and the app shows an alert.
    - When another VPN app takes over, the app shows the Shield as off.
  - Verify: `flutter test integration_test/shield_test.dart -d <emulator>` on the API 30 and API 37
    emulators (expect pass); the Developer Device Platform job with the same test on the Android
    phone (expect pass, and the lookup delay within its budget)

- [ ] **M5.4 — ios: the ShieldTunnel extension**
  - Note (from M0.2): 2026-12-01: mark the App Group container's blocklist and log excluded from
    backup (ADR-0026: Aegis keeps its data out of cloud backups; `docs/specs/ios.md`, "Backups").
  - ⏳ needs a real phone (ADR-0027), unless M1.6 found that the Developer Device Platform iPhone
    keeps the app's entitlement and app group: the running extension on a real iPhone.
  - Depends: M5.2
  - Do:
    - Build `docs/specs/ios.md`, "The ShieldTunnel extension".
  - Accept:
    - CI builds the extension with the app.
    - On a real iPhone, a blocked test domain leads nowhere, other lookups work, and the extension
      stays under its memory budget.
  - Verify: CI's iOS job (expect green); on the Developer Device Platform iPhone if M1.6 found that
    the app keeps its entitlement and app group there, or else on a real iPhone, look up the test
    domain and read the extension's peak memory (expect blocked, and under the budget)

- [ ] **M5.5 — ui: the Shield toggle and its blocked-domain log**
  - Depends: M5.3, M5.4
  - Do:
    - Build the Network Shield's toggle and log in `docs/specs/app.md`, "Toggles" and "Screens",
      and finish its text in `docs/permissions.md` (ADR-0004).
  - Accept:
    - The toggle starts off, and turning it on shows what the Shield does and its risks before
      the system's VPN prompt.
    - The log lists each blocked domain with its time and, on Android, its app.
  - Verify: `flutter test test/features/protection/` (expect pass)

**Exit criteria (M5):** on the Developer Device Platform Android phone and on the iPhone that
M5.4's check ran on, the owner turns the Shield on, sees a test domain blocked and logged, and
turns it off again.

---

## M6 — Scam and phishing checks

**Goal:** the user checks a link or QR code, Android warns about scam messages in notifications,
and iOS files scam texts from unknown senders as junk.

- [ ] **M6.1 — content: link analysis**
  - Depends: M2.2
  - Decide first: the `idna` crate and a confusables table, or code of Aegis's own, in the
    register.
  - Do:
    - Build `docs/specs/content.md`, "Links".
  - Accept:
    - Lookalike domains, mixed scripts, shorteners, and links in the bundle get the verdicts the
      spec gives, and no link is fetched.
  - Verify: `cargo test -p aegis-content --locked`, from `rust/` (expect pass); `cargo tree -p
    aegis-content -e normal --depth 1 --locked`, from `rust/` (expect only `aegis-core`,
    `aegis-intel`, and the crates this task approves in the register)

- [ ] **M6.2 — content: scam-message rules**
  - Depends: M6.1
  - Decide first: the `aho-corasick` crate, or code of Aegis's own, in the register.
  - Do:
    - Build `docs/specs/content.md`, "Scam messages".
  - Accept:
    - Each rule has a message that triggers it and one that doesn't, and every finding names its
      rule.
  - Verify: `cargo test -p aegis-content --locked`, from `rust/` (expect pass)

- [ ] **M6.3 — ui: the link and QR checker**
  - ⏳ needs a real phone (ADR-0027): scanning a printed test QR code with a real phone's camera,
    which a phone in a data center can't point at anything. The owner decides where this runs
    when the task starts.
  - Depends: M1.4, M6.1
  - Decide first: how QR codes are decoded, the platform's scanner or a decoder in Rust, and
    whether that needs the camera permission (`docs/specs/content.md`, "QR codes").
  - Do:
    - Build the checker in `docs/specs/app.md`, "Screens".
  - Accept:
    - A pasted link and a scanned QR code each get a verdict that names its rule.
  - Verify: `flutter test test/features/protection/` (expect pass); scan a printed test QR code
    with a real phone's camera on each platform (expect the verdict the spec gives)

- [ ] **M6.4 — android: scam alerts from notifications**
  - Depends: M2.7, M6.2
  - Do:
    - Build `docs/specs/android.md`, "The notification listener", behind its toggle (ADR-0004).
  - Accept:
    - The toggle starts off; once it's on, a test notification with a scam pattern posts an alert.
    - No notification text is kept beyond the finding.
  - Verify: `flutter test integration_test/notification_test.dart -d <API 37 emulator>` (expect
    pass)

- [ ] **M6.5 — ios: the MessageFilter extension**
  - ⏳ needs a real phone (ADR-0027): a text from an unknown number on a real iPhone with a SIM,
    which no Developer Device Platform phone is documented to have. The owner decides where this
    runs when the task starts.
  - Depends: M6.2
  - Do:
    - Build `docs/specs/ios.md`, "The MessageFilter extension", and the in-app explanation of how
      to turn it on in iOS Settings.
  - Accept:
    - CI builds the extension, and `RunnerTests` covers its mapping from findings to iOS's junk
      categories.
    - On a real iPhone, a text from an unknown number with a scam pattern is filed as junk.
  - Verify: CI's iOS job (expect green); send the test text to a real iPhone (expect it under
    Junk)

**Exit criteria (M6):** on both Developer Device Platform phones, the owner checks a link; on a
real phone, a QR code; on Android, sees a scam alert; and on a real iPhone, sees a scam text filed
as junk (ADR-0027).

---

## M7 — AI threat checks

**Goal:** Aegis flags fake AI-assistant apps, AI apps that can read the screen or notifications,
and prompt injection or hidden text.

- [ ] **M7.1 — apk: fake AI-assistant apps**
  - Depends: M2.4
  - Do:
    - Build `docs/specs/apk.md`, "Fake AI-assistant apps".
  - Accept:
    - A test app named like a known AI assistant but signed with another certificate is flagged;
      the real one isn't.
  - Verify: `cargo test -p aegis-apk --locked`, from `rust/` (expect pass)

- [ ] **M7.2 — audit: AI apps that can read the screen or notifications**
  - Depends: M4.2
  - Do:
    - Build `docs/specs/audit.md`, "AI apps with screen access".
  - Accept:
    - A known AI app that holds notification access, in the test facts, gets the finding.
  - Verify: `cargo test -p aegis-audit --locked`, from `rust/` (expect pass)

- [ ] **M7.3 — content: prompt injection and hidden text**
  - Depends: M2.3, M6.1
  - Do:
    - Build `docs/specs/content.md`, "Hidden text and prompt injection", and have `scan` hand
      documents to it.
  - Accept:
    - Fixtures with zero-width or direction-control characters, or with instructions aimed at an
      AI assistant, get *Suspicious* findings, and plain documents don't.
  - Verify: `cargo test -p aegis-content --locked`, from `rust/` (expect pass); `cargo test -p
    aegis-scan --locked` (expect pass)

- [ ] **M7.4 — ui: the AI threat checks screen**
  - Depends: M7.1, M7.2, M7.3
  - Do:
    - Build the AI threat checks screen in `docs/specs/app.md`, "Screens", including pasted text
      on both platforms.
  - Accept:
    - Each kind of AI finding appears with its explanation, and the iOS screen offers only the
      checks iOS allows (ADR-0002).
  - Verify: `flutter test test/features/protection/` (expect pass)

**Exit criteria (M7):** on both Developer Device Platform phones, the owner sees each AI check
work with its test input.

---

## M8 — Settings, rating, sharing, and the legal documents

**Goal:** Settings gathers every toggle with its description and risks, the app asks for a rating
once, the user can rate and share it, and the legal documents are in the app.

- [ ] **M8.1 — ui: Settings, with every toggle's description and risks**
  - Depends: M5.5, M6.4, M6.5
  - Do:
    - Build Settings in `docs/specs/app.md`, "Screens" and "Toggles", from the toggles in
      `docs/permissions.md` (ADR-0004).
  - Accept:
    - Every toggle in `docs/permissions.md` appears in Settings with its description and risks,
      and starts off.
  - Verify: `flutter test test/features/settings/` (expect pass, including a test that compares
    Settings' toggles with the list)

- [ ] **M8.2 — ui: the rating prompt, and the Rate and Share buttons**
  - Note: 2026-12-01: the user's choice: App Store Connect assigns the App Store ID in M9.3, as
    `docs/specs/app.md` and `docs/specs/ios.md` say, so the iOS **Rate** and **Share** links wait
    for it, and M9.3 adds them. This task no longer asks for the ID.
  - Depends: M8.1
  - Decide first: approve Google Play's In-App Review library in the register; accept ADR-0022.
  - Do:
    - Build `docs/specs/app.md`, "The rating prompt" and "Sharing the store listing", and the
      review, rate, and share parts of `docs/specs/android.md` and `docs/specs/ios.md`.
  - Accept:
    - With a test clock, the prompt is asked for on the first foreground at least 7 days after the
      first launch, with no scan running, and never again.
    - On Android, **Rate** opens the store page, and **Share** opens the share sheet with the
      listing's link. On iOS, the app requests the review prompt, and both buttons wait for the
      App Store ID that M9.3 adds.
  - Verify: `flutter test test/features/settings/` (expect pass); tap both buttons on the
    Developer Device Platform Android phone through Android Device Streaming (expect the store
    page and the share sheet)

- [ ] **M8.3 — legal: the license, privacy policy, and notices in the app**
  - Note (from M0.2): 2026-12-01: the drafts leave these for this task: the postal address in
    `LICENSE` Section 15.8, which Apple's minimum terms require (ADR-0025); the effective date of
    both; the bundle host that M0.5 picks and the resolver that M5.1 picks, both of which
    `PRIVACY.md` should name; and whether M6.3 uses the camera. Check every statement in both
    against the built app on both platforms. Both drafts avoid the words "virus" and "malware",
    because the iOS widget test in `docs/specs/app.md`, "Tests", fails on them in any text the
    app shows.
  - Depends: M0.2, M8.2
  - Do:
    - Bring `LICENSE` and `PRIVACY.md` up to date with what the app does, remove their draft marks,
      write `THIRD_PARTY_NOTICES.md` from the register, and show all three in Settings.
  - Accept:
    - The owner approves the final texts, and every approved row in the register appears in the
      notices.
  - Verify: `flutter test test/features/settings/` (expect pass); the owner's approval, recorded
    in a dated `Note:`

**Exit criteria (M8):** the owner reviews Settings on both Developer Device Platform phones and
reads the legal documents in the app.

---

## M9 — Aegis 1.0 on Google Play and the App Store

**Goal:** Aegis 1.0, measured, reviewed, and published on both stores.

- [ ] **M9.1 — release: signing and the release pipeline**
  - Depends: M8.3
  - Decide first: the owner creates the Play upload key and the Apple certificates, and stores
    them as CI secrets (`docs/05-release.md`).
  - Do:
    - Build the release pipeline in `docs/05-release.md`: a signed app bundle and a signed iOS
      build, uploaded to Play's internal track and TestFlight.
  - Accept:
    - A tag builds both signed releases, and no key appears in the repository or the logs.
  - Verify: the release workflow's run on GitHub (expect both uploads to succeed)

- [ ] **M9.2 — release: Google Play's declarations and Data safety form**
  - Depends: M9.1
  - Do:
    - File the declarations that `docs/permissions.md` drafts, and fill in the Data safety form
      from `PRIVACY.md`.
  - Accept:
    - Google Play approves every declaration.
  - Verify: Play Console shows each declaration approved

- [ ] **M9.3 — release: App Store privacy details, review notes, and TestFlight**
  - Note: 2026-12-01: the user's choice: this task adds the App Store ID to the iOS **Rate** and
    **Share** links, which M8.2 leaves waiting for it.
  - Note (from M0.2): 2026-12-01: paste `LICENSE` into App Store Connect's license agreement
    field, so its App Store section applies instead of Apple's standard agreement (ADR-0025).
  - Depends: M9.1
  - Do:
    - Fill in the App Store privacy details from `PRIVACY.md`, and write review notes that explain
      what the iOS app does and doesn't do (ADR-0002).
    - Send a build to external TestFlight testers.
    - Put the App Store ID that App Store Connect assigns into the iOS **Rate** and **Share**
      links (`docs/specs/app.md`, "Sharing the store listing").
  - Accept:
    - TestFlight's beta review approves the build.
    - On the Developer Device Platform iPhone, **Rate** opens Aegis's App Store page, and
      **Share** opens the share sheet with the listing's link.
  - Verify: App Store Connect shows the build approved for external testing; a test on the
    Developer Device Platform iPhone taps both buttons (expect its screenshots to show the App
    Store page and the share sheet)

- [ ] **M9.4 — release: the budgets measured on the emulator and Device Platform phones**
  - Note: 2026-12-02: the owner's choice moved these measurements from reference phones on hand to
    the emulator, documentation, and Developer Device Platform (ADR-0027).
  - Depends: M0.3, M1.6, M9.1
  - Decide first: approve AndroidX Macrobenchmark in the register, if the battery budgets read
    power through its `PowerMetric` (`docs/04-quality.md`, "Performance budgets").
  - Do:
    - Measure each budget in `docs/00-overview.md` on the release candidate, where and how
      `docs/04-quality.md`, "Performance budgets", says, and the detection and false-positive
      rates in `docs/04-quality.md`, whose targets the owner sets here.
    - Run each check that ADR-0027 left open, where the owner placed it, or record it as an
      exception.
  - Accept:
    - Every budget is met, or the owner accepts a recorded exception.
  - Verify: the measurements in a dated `Note:`, with the phone, its OS version, the build, and
    the Developer Device Platform run for each

- [ ] **M9.5 — release: a security review against OWASP MASVS**
  - Depends: M9.1
  - Do:
    - Review the app against the OWASP Mobile Application Security Verification Standard, and the
      threats in `docs/threat-model.md`.
  - Accept:
    - Every finding is fixed, or the owner accepts it in a dated `Note:`.
  - Verify: the review's results in a dated `Note:`

- [ ] **M9.6 — release: store listings, and publishing 1.0**
  - Depends: M9.2, M9.3, M9.4, M9.5
  - Do:
    - Write both store listings, with the iOS listing making no scanning claim (ADR-0002), and
      release 1.0 on both stores.
  - Accept:
    - Aegis 1.0 is live on Google Play and the App Store.
  - Verify: open both store pages (expect version 1.0)

**Exit criteria (M9):** the owner installs Aegis 1.0 from both stores and confirms each listing.

---

## Backlog (each needs a trigger or a decision)

| Item | Trigger / reason |
| :- | :- |
| Language packs in nine languages, made with `/build-language-packs` | Aegis 1.0 ships on both stores |
| An on-device machine-learning score that can raise a finding to *Suspicious* (ADR-0015) | M9.4 measures malware in the corpus that signatures and rules miss |
| Deep DEX analysis beyond the heuristics in `docs/specs/apk.md` | The corpus shows malware that only bytecode analysis catches |
| An AI Crawler Shield that blocks AI crawlers' published address ranges, from the earlier plan | The owner asks for it after 1.0 |
| Safeguards against voice-clone scam calls | Android and iOS both let an app check a call's audio or caller |
| A media provenance check (C2PA) | The register approves a C2PA verifier |
| File checks on iOS | Apple's guideline 2.3.1 stops naming malware scanners (ADR-0002) |
| Exact 01:00 starts behind an opt-in toggle | Google Play allows exact alarms for security apps (ADR-0003) |
| Mutation testing | The owner approves a tool in the register |
| A check that each crate's dependencies match the layer table in `docs/01-architecture.md` | Review finds a crate that depends on one its row doesn't mark |
| A lock on the app, and encryption of the report database (ADR-0019) | Users ask for a lock, or a threat-model review finds reports need encryption |
| Layouts for tablets and foldables | Play Console reports installs on tablets |
