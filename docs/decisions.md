# Decision log

Each record explains one significant or hard-to-reverse decision: why it was made, what it costs,
and what would change it. Records are appended with the next number and never renumbered. A
record is `Accepted` only when the owner made or approved the decision; until then it is
`Proposed`. This log starts again at ADR-0001 after the new start on 2026-12-01; the earlier
Kotlin app's log is in the history before commit `6dc14ac`.

## ADR-0001 — Start over in Flutter and Rust, for Android and iOS

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** Until 2026-12-01, Aegis was a planned Kotlin app for Android only. It had a Gradle
  build, foundation modules, and eight proposed records, and no protection yet. On 2026-12-01 the
  owner removed that code and its documents for a new start (commit `6dc14ac`) and described the
  new app: an antivirus and anti-malware app for Android and iOS, written in Dart with Flutter and
  in Rust. Denarii Dolor, the owner's other app, already pairs Flutter 3.50.1 with Rust through
  `flutter_rust_bridge`.
- **Decision** (the owner chose this on 2026-12-01): build Aegis as one Flutter app for Android
  and iOS. Detection and stored data live in Rust, and the operating-system work in Kotlin and
  Swift (ADR-0010). The decision log starts again at ADR-0001.
- **Consequences:**
  - Good: one interface for both platforms; Rust's memory safety for every parser of hostile
    input; the same stack and tools as Denarii Dolor.
  - Bad: nothing from the Kotlin build carries over, and the app spans four languages. iOS needs
    macOS to build (ADR-0005).
  - Follow-up: M1.1 creates the Flutter project, and M1.2 the Rust workspace.
- **Alternatives considered:** keeping the Kotlin app and writing a separate iOS app, which means
  two code bases for every feature; Kotlin Multiplatform with Compose Multiplatform, which the
  owner didn't choose.
- **Revisit when:** Flutter or `flutter_rust_bridge` stops supporting the current Android or iOS
  release.

## ADR-0002 — iOS makes no malware-scanning claim; Android does the scans

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** The iOS sandbox lets an app read only its own container and the files the user
  picks, so no iOS app can scan the file system or other apps. Apple's App Review Guidelines
  (2.3.1, checked 2026-12-01) name "iOS-based virus and malware scanners" as misleading marketing,
  which is grounds for removal from the App Store and from the Apple Developer Program. Google
  Play allows anti-virus apps the "All files access" permission (ADR-0018).
- **Decision** (the owner chose the first of three options on 2026-12-01): malware scans run only
  on Android. The iOS app offers the protections iOS allows: the device audit, the Network
  Shield, the scam and phishing checks, and the AI threat checks. Its store listing, screens, and
  review notes never say that it scans for viruses or malware. Its nightly job refreshes the
  blocklists and runs the device checks again (M4.5).
- **Consequences:**
  - Good: the iOS app does only what iOS lets it do, and the owner's developer account isn't put
    at risk.
  - Bad: the two apps differ. On iOS the Scan destination becomes Checks, and Reports has no
    light or full filter (`docs/specs/app.md`). The store listings must explain the difference.
  - Follow-up: the app shell in M1.4, and the review notes in M9.3.
- **Alternatives considered:** shipping Android only for now, which the owner didn't choose;
  scanning files the user picks on iOS, which would likely be rejected under 2.3.1.
- **Revisit when:** Apple's guideline 2.3.1 stops naming malware scanners, or iOS gives apps an
  API for scanning files.

## ADR-0003 — A light scan every night and a full scan on Mondays, from 01:00 local time

- **Status:** Accepted; ADR-0027 leaves open where the seven nights on a real phone run, because
  Developer Device Platform's test runs last at most 3 h
- **Date:** 2026-12-01
- **Context:** The owner asked for a light scan of common hiding spots every night at 01:00 local
  time, and a full scan once a week, on "Monday nights at 01:00", in place of that night's light
  scan, with both scans available to run by hand. Asked on 2026-12-01 which moment that is, the
  owner chose Monday 01:00. Neither platform promises to start work at an exact time: Android's
  Doze mode defers background work, and exact alarms need a permission that Google Play reserves
  mostly for alarm and calendar apps. iOS runs background tasks when it chooses (ADR-0002).
- **Decision** (the owner chose Monday 01:00, and a start at or soon after 01:00, on 2026-12-01):
  - On Android, a scheduled scan falls due at 01:00 local time every day: a full scan on
    Mondays, and a light scan on the other six days. It starts at or soon after that moment,
    when Android lets it run.
  - A scan that starts more than an hour after its due time is marked late in its report; the
    threshold lives in `docs/specs/core.md`, "The schedule rules".
  - A missed night isn't run twice: when the next due time comes, only the newer scan runs. A
    missed full scan, though, replaces the next light scan, so the weekly full scan is never
    skipped.
  - Either scan can be run by hand at any time, and doing so doesn't move the schedule.
  - On iOS, the nightly job is the device check (ADR-0002), asked for no earlier than 01:00.
- **Consequences:**
  - Good: the user knows when scans run, and a full scan happens every week.
  - Bad: screens must say "about 01:00", not "at 01:00". A phone that's off overnight scans at
    its next chance.
  - Follow-up: the spike in M0.4 measures the delay on Android; M3.1 writes the rules, and M3.2
    the scheduling.
- **Alternatives considered:** an exact 01:00 start behind an opt-in exact-alarm toggle, which
  Google Play may refuse; Tuesday 01:00, which the owner didn't choose.
- **Revisit when:** M0.4 or M3.2 measures starts more than an hour late on most nights on the
  reference phone, or Google Play allows exact alarms for security apps.

## ADR-0004 — A toggle, a description, and the risks for every feature that can affect other apps

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** The owner asked for a toggle for any setting that can interfere with other apps,
  with a short description of what the feature does when on and its risks. Several planned
  features reach other apps: the Network Shield takes the phone's only VPN slot and handles every
  app's DNS lookups; scam alerts on Android read other apps' notifications; and the iOS SMS
  filter sees messages from unknown senders.
- **Decision** (the owner's requirement on 2026-12-01; starting off was part of the blueprint the
  owner approved the same day): every feature that can change how other apps work, or that reads
  what other apps show, has its own toggle. Each toggle shows a short description of what the
  feature does when on, and its risks. Each starts off, and the user turns it on.
  `docs/permissions.md` lists every toggle with its text.
- **Consequences:**
  - Good: the user agrees to each effect knowingly, and the risks are stated where the choice is
    made.
  - Bad: the protections are off until the user turns them on, so onboarding offers them
    (`docs/specs/app.md`, "Toggles").
  - Follow-up: each feature's task builds its toggle (M5.5, M6.4), and M8.1 gathers them in
    Settings.
- **Alternatives considered:** turning features on by default, which surprises a user whose
  other VPN stops; one main switch for everything, which hides each feature's risks.
- **Revisit when:** a new feature can affect other apps (it gets a toggle under this record), or
  users write that they can't find a toggle.

## ADR-0005 — Ship Android and iOS together, building iOS on macOS CI

- **Status:** Accepted; ADR-0027 runs the checks that need an iPhone on Developer Device
  Platform, in place of an iPhone that M0.3 picks
- **Date:** 2026-12-01
- **Context:** iOS apps build only with Xcode on macOS. On 2026-12-01 the owner's machine runs
  Linux, and no Mac is available. GitHub Actions offers macOS runners with Xcode.
- **Decision** (the owner chose this on 2026-12-01): every milestone builds and tests both
  platforms. iOS builds and Simulator tests run on GitHub's macOS runners (M1.3), and 1.0 ships
  on Google Play and the App Store together (M9).
- **Consequences:**
  - Good: iOS never falls behind Android.
  - Bad: CI is slower, and macOS minutes cost more. Until there is a Mac, iOS problems are
    debugged through CI logs, and checks that need an iPhone wait in `⏳ needs` lines.
  - Follow-up: M1.3 builds the macOS jobs, and M0.3 picks an iPhone for device checks.
- **Alternatives considered:** Android first and iOS after, as Denarii Dolor plans.
- **Revisit when:** a month's macOS CI minutes exceed what the owner's GitHub plan includes, or
  the owner gets a Mac.

## ADR-0006 — The look comes from jabbott.dev: dark by default, with a light option

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** The owner asked for an interface inspired by jabbott.dev. Its style sheet
  (`assets/css/style.css` in the jabbott-iii.github.io repository) is dark only: a deep-space
  backdrop, translucent panels with hairline borders, teal accents (`#5ccbcb`, `#8fe5e5` on
  hover), amber (`#f2c200`), squared uppercase type in Saira, JetBrains Mono for code, and corners
  cut at 10 px.
- **Decision** (the owner chose a dark default with a light option on 2026-12-01): a Material 3
  theme built from those tokens, dark by default, with a light theme that keeps the accents.
  Settings offers dark, light, and "match the device". Text meets the contrast of the Web Content
  Accessibility Guidelines (WCAG) 2.2 at level AA in both themes. Saira and JetBrains Mono, both
  under the SIL Open Font License, are bundled once the register approves them (M1.4).
- **Consequences:**
  - Good: Aegis looks like the rest of the owner's work.
  - Bad: jabbott.dev's teal is too light for text on a light background, so the light theme needs
    a darker teal. Bundled fonts add to the download, and the backdrop's motion must stop when the
    device asks for reduced motion.
  - Follow-up: M1.4 builds the theme.
- **Alternatives considered:** dark only, like jabbott.dev, which some users read poorly;
  Material's default theme.
- **Revisit when:** jabbott.dev's palette changes, or a contrast check fails in either theme.

## ADR-0007 — Ask before each third-party package, and keep a register

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** An antivirus app's supply chain is part of its attack surface: a compromised
  package could hide malware from every scan. Denarii Dolor asks before each package and records
  the answer. On 2026-12-01 the owner chose that policy over Doctrina's stricter
  `dependencies.md`.
- **Decision** (the owner chose this on 2026-12-01): no pub package, crate, Gradle library, Swift
  package, font, or CI action is added without the owner's approval. Each decision, approved or
  refused, is a row in the register in `docs/02-dependency-policy.md`, with its license and the
  task that asked for it. Versions are exact, and lock files are committed.
- **Consequences:**
  - Good: every piece of third-party code is a deliberate choice.
  - Bad: work waits on approvals, and some small things, such as the share sheet, become code of
    Aegis's own.
  - Follow-up: each task that needs a package starts with a `Decide first` line.
- **Alternatives considered:** Doctrina's `dependencies.md`, which allows third-party code only
  where it can't be avoided; adding packages freely.
- **Revisit when:** a milestone waits more than two weeks on a package decision.

## ADR-0008 — The license and privacy policy follow Denarii Dolor's

- **Status:** Accepted; ADR-0025 adds two changes to the license
- **Date:** 2026-12-01
- **Context:** The owner asked for a license and privacy policy effectively the same as Denarii
  Dolor's. Denarii Dolor's `LICENSE` is a perpetual end-user license agreement (version 1.0,
  effective 2026-10-04): a paid, non-transferable license for personal or internal business use.
  Its privacy policy (https://jabbott.dev/denarii-dolor/privacy-policy/) says the app has no
  account, server, ads, analytics, or internet access, and that exports go only where the user
  chooses. Aegis differs in four ways: it downloads signature updates (ADR-0013), its Network
  Shield forwards DNS lookups (ADR-0016), it reads files and the app list to scan them (ADR-0018),
  and it runs on iOS.
- **Decision** (the owner's requirement on 2026-12-01): Aegis's `LICENSE` and `PRIVACY.md` adapt
  Denarii Dolor's and change only what Aegis does differently: the product name, the App Store
  beside Google Play, a section on the limits of detection in place of "Not financial advice",
  and the policy's sections on network access, scanned data, and permissions. The owner reviews
  every change from Denarii Dolor's text.
- **Consequences:**
  - Good: one set of terms across the owner's apps.
  - Bad: Denarii Dolor's promise of no internet access can't carry over, so the policy must
    explain signature downloads and DNS forwarding. A paid license makes Aegis a paid app.
  - Follow-up: M0.2 drafts both; M8.3 ships them in the app; M9.2 and M9.3 match the store forms
    to the policy.
- **Alternatives considered:** an open-source license; a new privacy policy written from scratch.
- **Revisit when:** Denarii Dolor's license or policy changes, or Aegis adds a feature that sends
  data off the phone.

## ADR-0009 — Commit generated code, and check in CI that it is current

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** `flutter_rust_bridge_codegen` writes the bridge's Dart and Rust glue, and `flutter
  gen-l10n` writes the localization classes. Denarii Dolor commits both (its ADR-0012).
- **Decision:** commit the generated files and never edit them by hand. CI regenerates them and
  fails on any difference (M1.3). The analyzer and the formatter skip only the generated paths.
- **Consequences:**
  - Good: reviewers see what changed in the bridge, and a build needs no code generator.
  - Bad: diffs grow whenever a generator runs.
  - Follow-up: M1.2 and M1.5 commit the first output; M1.3 adds the check.
- **Alternatives considered:** generating at build time, which hides bridge changes from review
  and puts the generator in every build.
- **Revisit when:** a generator's output differs between Linux and macOS, so CI can't agree with
  itself.

## ADR-0010 — Rust owns detection and data; Dart owns the screens; Kotlin and Swift own the OS

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** A scanner reads hostile input by design: files, APKs, DNS packets, and messages
  that an attacker wrote. Rust parses it without memory-safety bugs, and one Rust implementation
  serves both platforms. Only Kotlin and Swift can call most Android and iOS APIs.
- **Decision:** Rust does all parsing, matching, verdicts, the schedule rules, report storage, and
  CSV. Dart draws the screens, holds view models, and orchestrates calls. Kotlin and Swift call
  only the operating system: the app list, storage access, scheduling, the VPN, notifications,
  the review prompt, the share sheet, and PDF drawing. No verdict is decided outside Rust.
- **Consequences:**
  - Good: detection is written and tested once, on the host, without a device.
  - Bad: every feature crosses the bridge, and many cross a platform channel as well.
  - Follow-up: `docs/01-architecture.md` gives the layers; M1.2 builds the bridge.
- **Alternatives considered:** detection in Dart, which is slower for hashing and parsing; per
  platform detection in Kotlin and Swift, which doubles the code.
- **Revisit when:** a measured hot path, such as the Shield's packet loop, spends most of its
  time crossing between languages.

## ADR-0011 — Dart calls Rust through `flutter_rust_bridge` 2.13.0, built by the native-assets hook

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** Denarii Dolor calls Rust through `flutter_rust_bridge` 2.13.0, with its
  native-assets build hook, on Flutter 3.50.1 (its ADR-0005 and ADR-0014). The bridge generates
  typed Dart bindings and supports streams, which a scan's progress needs.
- **Decision:** use `flutter_rust_bridge` and `flutter_rust_bridge_hooks` 2.13.0, pinned exactly
  together with the code generator. The bridge crate is `rust/crates/bridge`, and its bindings go
  in `lib/platform/rust/`. M1.2 decides which of the bridge's features to turn on.
- **Consequences:**
  - Good: a known-good setup from Denarii Dolor, and no hand-written unsafe glue.
  - Bad: three packages to approve and upgrade together, and generated code to review
    (ADR-0009).
  - Follow-up: M1.2 asks for the register entries and builds the bridge.
- **Alternatives considered:** hand-written `dart:ffi` over a C interface, which puts unsafe code
  in Aegis's own crates; platform channels to Kotlin and Swift that call Rust, which doubles every
  call.
- **Revisit when:** no release of `flutter_rust_bridge` supports the Flutter version that an
  upgrade needs.

## ADR-0012 — Flutter 3.50.1 and Rust 1.100.0; Android 11 and iOS 15 or later; `dev.jabbott.aegis`

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** On 2026-12-01 the owner's machine has Flutter 3.50.1 and a Rust 1.100.0 toolchain,
  the versions Denarii Dolor pins. Since 2026-08-31, Google Play has required new apps and
  updates to target Android 16 (API 36) or higher. "All files access" exists from Android 11 (API
  30); supporting Android 10 would need a second, legacy storage path. Denarii Dolor supports
  iOS 15 and later. The owner's domain is jabbott.dev, and an app ID can't change after the first
  store upload.
- **Decision:** pin Flutter 3.50.1 and Rust 1.100.0 exactly. On Android, minSdk 30, targetSdk 36,
  and compileSdk 37; on iOS, 15 and later. The application ID and bundle identifier are
  `dev.jabbott.aegis`.
- **Consequences:**
  - Good: one storage model on Android, and the same toolchain as Denarii Dolor.
  - Bad: phones on Android 10 or older can't install Aegis.
  - Follow-up: M1.1 sets the versions and the IDs.
- **Alternatives considered:** minSdk 26, like Denarii Dolor, which adds the legacy storage path;
  minSdk 29, the earlier Kotlin plan.
- **Revisit when:** Google Play raises the target API level it requires, or Flutter drops iOS 15.

## ADR-0013 — Verdicts are made on the phone; only signature updates and Shield DNS leave it

- **Status:** Accepted; ADR-0026 keeps Aegis's data out of cloud backups, which this record's
  promise needs
- **Date:** 2026-12-01
- **Context:** The privacy policy follows Denarii Dolor's (ADR-0008), which sends nothing. A
  scanner needs current signatures, and cloud lookups would send file hashes, app names, or
  domains off the phone.
- **Decision:**
  - No file, hash, app list, domain, or report leaves the phone.
  - The app downloads signature bundles with a plain HTTPS request that carries no account,
    device ID, or app list; M0.5 picks the host.
  - The Network Shield, while it's on, forwards the DNS lookups it doesn't block (ADR-0016).
  - Aegis has no analytics, crash reporting, or ads.
- **Consequences:**
  - Good: the user's files and habits stay on the phone, and the policy stays short.
  - Bad: detection is only as good as the last bundle; there are no cloud verdicts for new
    threats.
  - Follow-up: M0.5 picks sources and a host; M3.3 builds updates; M0.2 writes them into the
    policy.
- **Alternatives considered:** cloud hash lookups, as many antivirus apps make; downloading
  signatures through a store's in-app content service.
- **Revisit when:** the detection rate on the test corpus falls below its target in
  `docs/04-quality.md`.

## ADR-0014 — Signature bundles are signed with Ed25519 and verified before they are parsed

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** A forged bundle could mark malware as clean or flag every app, and whoever
  controls the download host could serve one. The earlier Kotlin plan used two tiers of Ed25519
  keys.
- **Decision:** a root key, kept offline, signs a signing key with an expiry date; the signing
  key signs each bundle. The app ships the root's public key, and before it parses anything it
  checks both signatures, the expiry, the format version, and that the bundle's sequence number
  is higher than the installed one's. No private key goes in the repository, CI logs, or any
  document.
- **Consequences:**
  - Good: a compromised host can't change verdicts, and the signing key can be replaced without
    an app update.
  - Bad: keys need offline storage, and a written rotation procedure (`docs/05-release.md`).
  - Follow-up: M2.2 builds the format and the checks; M0.5 decides where bundles are built and
    signed.
- **Alternatives considered:** relying on HTTPS alone; one key with no tiers, which needs an app
  update to replace.
- **Revisit when:** a signing key is lost or exposed.

## ADR-0015 — Verdicts are deterministic: rules decide, never a language model or a score alone

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** Aegis defends against AI-era threats, but its verdicts must be explainable,
  repeatable, and testable. A language model gives different answers to the same input, and an
  attacker's file can carry instructions that talk a model into calling it clean.
- **Decision:** every verdict comes from signatures, indicators of compromise, and fixed rules in
  Rust, so the same input with the same bundle always gets the same verdict. The app contains no
  language model. A future machine-learning score (in the roadmap's backlog) could raise a
  finding to *Suspicious*, never to *Malicious*.
- **Consequences:**
  - Good: every finding names the rule that made it, and tests can pin every verdict.
  - Bad: rules catch only what they describe.
  - Follow-up: `docs/specs/core.md`, "Verdicts and findings".
- **Alternatives considered:** an on-device language model to judge messages and files.
- **Revisit when:** the backlog's machine-learning item is scheduled.

## ADR-0016 — The Network Shield blocks at DNS only: no certificate, no decryption

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** Inspecting encrypted traffic needs a certificate authority installed on the phone,
  breaks apps that pin certificates, and makes Aegis a prize for attackers. Android ignores
  user-installed certificates for apps by default since Android 7.
- **Decision:** the Shield sees only the DNS lookups that the platform VPN API routes to it
  (`VpnService` on Android, a packet-tunnel extension on iOS). It answers blocked names with an
  address that leads nowhere and forwards the rest. It never installs a certificate and never
  reads other traffic. If it fails, lookups keep working, and the app shows an alert.
- **Consequences:**
  - Good: no decryption and no certificate risk, and other apps keep working when the Shield
    fails.
  - Bad: apps that use their own encrypted DNS bypass it, and the toggle's risks must say so.
  - Follow-up: the spike in M5.1; M5.2 to M5.5.
- **Alternatives considered:** a full VPN that inspects all traffic; changing the system's DNS
  settings, which neither platform allows ordinary apps to filter.
- **Revisit when:** either platform offers unsupervised apps a DNS-filtering API.

## ADR-0017 — Aegis uses no accessibility service

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** Google Play limits Android's accessibility API to tools that help people with
  disabilities, and malware abuses it to read screens. Aegis audits the apps that hold it (M4.2,
  M7.2).
- **Decision:** Aegis declares no accessibility service. Features that would need one use
  narrower access instead, such as notification access for scam alerts (M6.4).
- **Consequences:**
  - Good: Aegis holds none of the access it warns users about.
  - Bad: scam alerts see only notifications, not the text inside apps.
  - Follow-up: none.
- **Alternatives considered:** an accessibility service to read messages on screen.
- **Revisit when:** Google Play's policy allows security apps to use the accessibility API.

## ADR-0018 — On Android, Aegis asks for "All files access" and the full app list

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** Since Android 11, apps see only their own files unless they hold
  `MANAGE_EXTERNAL_STORAGE` ("All files access"). Google Play permits it for anti-virus apps,
  after a declaration form (checked 2026-12-01). Listing every installed app needs
  `QUERY_ALL_PACKAGES`, which Play also reviews. Even with both, `Android/data/`,
  `Android/obb/`, and other apps' private storage stay out of reach; an installed app's own APK
  is readable through its package information.
- **Decision:** request both permissions, each explained where it's first needed, with a
  fallback. Without "All files access", scans cover the installed apps only, and each report says
  what was skipped. Reading `Android/data/` and other apps' private storage is a non-goal.
- **Consequences:**
  - Good: the full scan covers everything an Android app can reach.
  - Bad: two Play declarations to file and keep true (M9.2), and a sensitive permission for
    users to grant.
  - Follow-up: M2.5 builds the request flow; `docs/permissions.md` holds the text.
- **Alternatives considered:** the Storage Access Framework's folder picker, which can't reach
  most of storage at once; the media store alone, which sees only media files.
- **Revisit when:** Google Play refuses either declaration, or Android changes what these
  permissions reach.

## ADR-0019 — Reports, history, and settings live in an SQLite database opened from Rust

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** Reports are filed by year and month, filtered by kind, and kept so the user can
  look back, which comes to over 400 a year. Denarii Dolor opens SQLite from Rust with `rusqlite`.
- **Decision:** one SQLite database in the app's private storage, opened by `aegis-store` through
  `rusqlite` with SQLite bundled. Aegis doesn't encrypt it; the operating system's file
  encryption does, and on iOS its protection class allows the nightly job to write while the
  phone is locked. The schema has a version, and every migration keeps every report. Reports stay
  until the user deletes them.
- **Consequences:**
  - Good: fast queries by month and kind, in one place both platforms share.
  - Bad: on a rooted phone, another app could read the paths and app names in reports.
  - Follow-up: M2.7 builds the store; `docs/threat-model.md` records the risk.
- **Alternatives considered:** SQLCipher, as Denarii Dolor uses, whose key handling adds a lot for
  data this sensitive; a JSON file per report, which can't be queried.
- **Revisit when:** a threat-model review finds that report contents need encryption, or users ask
  for a lock on the app.

## ADR-0020 — CSV is written in Rust; PDF is drawn by each platform's own PDF API

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** Users export a report, or a month of reports, as CSV or PDF. Writing PDF in Rust
  needs a crate or a writer of Aegis's own that embeds fonts. Android has `PdfDocument` and iOS
  has `UIGraphicsPDFRenderer`, and neither needs a package.
- **Decision:** `aegis-store` writes CSV, guarding cells that a spreadsheet would run as formulas.
  Dart lays out the PDF's content as a simple document of headings, paragraphs, and tables, and
  the platform code draws it with the operating system's API. Both go to the share sheet
  (ADR-0022).
- **Consequences:**
  - Good: no PDF package, and the system's fonts handle every script.
  - Bad: two renderers, in Kotlin and Swift, must produce the same layout.
  - Follow-up: M2.10.
- **Alternatives considered:** the `pdf` Dart package; a Rust PDF crate.
- **Revisit when:** users report that the two platforms' PDFs differ, or the register approves a
  PDF package.

## ADR-0021 — Scheduling uses WorkManager on Android and BGTaskScheduler on iOS

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** ADR-0003 sets when scans fall due. AndroidX WorkManager survives reboots and Doze
  and handles constraints, but it is a dependency; `JobScheduler` needs no dependency but more
  code. On iOS, `BGTaskScheduler` runs a task no earlier than a given date, at a time iOS
  chooses.
- **Decision:** on Android, a one-time WorkManager job, enqueued again after each run with a delay
  to the next 01:00, starts the scan service. Periodic work isn't used, because its start time
  drifts. The spike in M0.4 decides whether the job runs Dart in a background Flutter engine or
  calls Rust directly. On iOS, a `BGProcessingTaskRequest` asks for the device check no earlier
  than the next 01:00.
- **Consequences:**
  - Good: reboots, time-zone changes, and Doze are handled by the platform.
  - Bad: WorkManager needs approval in the register (M3.2), and on iOS the run time isn't Aegis's
    to set.
  - Follow-up: M0.4, M3.2, and M4.5.
- **Alternatives considered:** `JobScheduler` directly; exact alarms (ADR-0003).
- **Revisit when:** M0.4 finds WorkManager starting more than an hour late on most nights.

## ADR-0022 — A rating request once, through each store's review API; Rate and Share open the store

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** The owner asked for a rating prompt once after a week of use, and Settings buttons
  to rate the app and to share its store listing. Google Play's In-App Review API and Apple's
  StoreKit review request each decide for themselves whether to show anything, and Google advises
  against calling its API from a button.
- **Decision:**
  - The first time the app comes to the foreground at least 7 days after its first launch, with
    no scan running, Aegis asks the platform's review API once. It records that it asked,
    whether or not anything appeared, and never asks again.
  - The **Rate** button opens the app's page in the store where users can review it.
  - The **Share** button opens the system share sheet with a short message and the store
    listing's link.
  - The share sheet and the store links go through Aegis's own platform channels, with no
    package.
- **Consequences:**
  - Good: store-compliant prompts, and buttons that always work.
  - Bad: the stores may never show the prompt, and Google's review library needs approval in the
    register.
  - Follow-up: M8.2; the App Store link needs the app's ID from App Store Connect (M9.3).
- **Alternatives considered:** a prompt of Aegis's own that sends users to the store, which both
  stores discourage.
- **Revisit when:** a store changes its rules for review prompts.

## ADR-0023 — `ChangeNotifier` view models and Flutter's `Navigator`, with no packages

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** ADR-0007 asks before each package. Denarii Dolor uses `ChangeNotifier` view models
  and Flutter's `Navigator` with no packages (its ADR-0010 and ADR-0011).
- **Decision:** the same here: each screen's route widget creates and disposes a `ChangeNotifier`
  view model, services arrive through constructors from one app scope, and screens are pushed
  with `Navigator`.
- **Consequences:**
  - Good: no state or routing package to approve or upgrade.
  - Bad: some wiring by hand that a package would do.
  - Follow-up: M1.4.
- **Alternatives considered:** Provider, Riverpod, or Bloc; `go_router`.
- **Revisit when:** the app needs links from outside the app that open a particular screen.

## ADR-0024 — Aegis removes nothing without the user's confirmation

- **Status:** Proposed
- **Date:** 2026-12-01
- **Context:** Every scanner has false positives, and deleting a user's file or app by mistake
  loses their data. Android lets an app remove another only through the system's uninstall
  prompt. Removing stalkerware can alert the person who installed it.
- **Decision:** every action on a finding waits for the user: uninstalling through the system
  prompt, deleting a file, or keeping it. Aegis never deletes or quarantines anything on its own.
  A stalkerware finding explains the safety risk of removing it before it offers removal, and its
  notification uses neutral wording.
- **Consequences:**
  - Good: no data is lost to a false positive, and users at risk can plan before they act.
  - Bad: malware stays until the user acts on it.
  - Follow-up: M2.8.
- **Alternatives considered:** automatic quarantine, which Android doesn't offer for other apps.
- **Revisit when:** a platform offers apps a reversible quarantine.

## ADR-0025 — The license rewrites "Your data" and adds Apple's minimum terms for App Store copies

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** ADR-0008 (the license and privacy policy follow Denarii Dolor's) lists the changes
  Aegis's `LICENSE` makes to Denarii Dolor's: the product name, the App Store beside Google Play,
  and a section on the limits of detection. Drafting the license in M0.2 found two more that the
  list doesn't cover:
  - Denarii Dolor's Section 5, "Your data", says the app keeps what the user enters only on the
    device, in encrypted form, and transmits nothing. It also names a PIN, a security answer, and
    a wipe function. None of that holds for Aegis. Aegis downloads signature bundles and forwards
    DNS lookups while the Network Shield is on (ADR-0013), doesn't encrypt its own database
    (ADR-0019), and has no PIN.
  - Apple's "Instructions for Minimum Terms of Developer's End-User License Agreement" (checked
    2026-12-01) lists 10 terms that a custom license agreement must contain. Among them: the
    agreement is between the developer and the user, not Apple; Apple refunds the price when the
    app fails a warranty and has no other warranty duty; and Apple is a third-party beneficiary
    that can enforce the agreement. Denarii Dolor ships only on Google Play, and its license has
    none of them. Without a custom agreement, Apple's standard one applies to App Store copies.
- **Decision** (the owner chose the first of two options for each on 2026-12-01):
  - Section 5 keeps its shape but says what Aegis does: what it reads and keeps stays on the
    device, except the signature downloads and forwarded DNS lookups that the privacy policy
    describes; Aegis backs up nothing and keeps its data out of cloud backups (ADR-0026); and
    exported reports aren't encrypted.
  - A new last section applies only to copies obtained from Apple's App Store and states Apple's
    minimum terms, so one `LICENSE` covers both stores.
- **Consequences:**
  - Good: the license says nothing untrue about Aegis's data, and one agreement serves both
    stores, as ADR-0008 intends.
  - Bad: two more differences from Denarii Dolor's text for the owner to review. Apple's term
    "Developer Name and Address" needs a postal address, which the draft leaves as a placeholder.
  - Follow-up: M0.2 drafts both changes. M8.3 adds the address and the effective date. M9.3
    pastes the license into App Store Connect's license agreement field.
- **Alternatives considered:** removing Section 5 and leaving data to `PRIVACY.md` alone; leaving
  App Store Connect's license field empty, so Apple's standard agreement applies on the App Store
  and the two stores have different terms.
- **Revisit when:** Apple changes its minimum terms, or Denarii Dolor's license changes
  (ADR-0008).

## ADR-0026 — Aegis keeps its data out of cloud backups and device-to-device transfers

- **Status:** Accepted
- **Date:** 2026-12-01
- **Context:** ADR-0013 says no report leaves the phone, but both platforms copy app data off the
  phone by default:
  - Android's Auto Backup copies an app's data to the user's Google Drive, up to 25 MB, for every
    app that targets Android 6 or later and doesn't opt out. Device-to-device transfer copies it
    to a new phone. For apps that target Android 12 or later, `android:allowBackup="false"` stops
    the cloud backup but not the transfer, which `dataExtractionRules` controls.
  - iOS includes an app's container and its App Group containers in iCloud Backup and computer
    backups. It leaves out only the `Caches` and `tmp` folders and the files marked excluded with
    `isExcludedFromBackup`.

  Reports hold file paths, app names, and the Network Shield's blocked names (ADR-0019), so a
  backup would store them on Google's or Apple's servers. Denarii Dolor turns off backup and
  transfer for all of its data, and `.claude/rules/android.md` asks for the backup rules to be
  decided on purpose.
- **Decision** (the owner chose the first of two options on 2026-12-01):
  - Android: the manifest sets `android:allowBackup="false"`, which covers Android 11, and
    `android:dataExtractionRules` with rules that exclude every domain from both cloud backup and
    device transfer, which cover Android 12 and later.
  - iOS: the app marks the folders that hold its database, settings, and downloaded bundles, in
    its own container and in the App Group container, as excluded from backup.
- **Consequences:**
  - Good: reports, settings, and the Shield's log never reach Google's or Apple's servers through
    a backup, so ADR-0013 holds, and `PRIVACY.md` can say so.
  - Bad: a user who replaces or resets their phone loses their reports, keep lists, and settings,
    unless they exported the reports first. A phone restored from a backup starts with no report
    history.
  - Follow-up: M2.7 sets the Android manifest's rules and the iOS exclusion when it creates the
    database. M5.4 marks the App Group container's files. `docs/specs/android.md` and
    `docs/specs/ios.md` state the rule.
- **Alternatives considered:** allowing backups, so reports follow the user to a new phone, which
  stores them on Google's or Apple's servers against ADR-0013; an encrypted backup file that the
  user exports and restores, as Denarii Dolor has, which adds a file format and a passphrase flow.
- **Revisit when:** users ask to carry their reports to a new phone.

## ADR-0027 — Budgets and real-device checks use documentation, emulators, and Developer Device Platform

- **Status:** Accepted
- **Date:** 2026-12-02
- **Context:** The plan measured every budget, and ran every check that needs a real phone, on two
  reference phones that the owner would keep on hand (M0.3). On 2026-12-02 the owner asked whether
  documentation or emulators could replace them, and chose to use those wherever they can show the
  result, and a cloud service of physical phones for the rest. The service the owner named first,
  Firebase Test Lab, is deprecated: Google shuts it down on September 30, 2027, likely before
  Aegis 1.0, and replaces it with Google Cloud's Developer Device Platform
  (<https://firebase.google.com/docs/test-lab/migrate-faq>). As of 2026-12-02, Developer Device
  Platform:
  - is in preview, so Google may still change it;
  - runs an Android instrumentation test (a test that runs on the phone beside the app) for up to
    3 h, and an iOS XCTest run (Apple's test framework) for up to 1 h, on physical iPhones only
    (<https://docs.cloud.google.com/developer-device-platform/device-run/migrate/flag-command-translation>);
  - needs billing turned on, charges Firebase Test Lab's prices until April 30, 2027, and then
    charges by use or by device slot, at prices not yet published;
  - includes Android Device Streaming, which lets a person use a remote Android phone by hand.

  Its documentation doesn't say what it does to an iOS app's signature. Firebase Test Lab's does:
  it re-signs each app with its own certificate, can grant only two special entitlements (the
  permissions Apple signs into an app), Push and Personal VPN, and fails tests that rely on an app
  group (a folder an app shares with its extensions). Both of Aegis's iOS extensions need an app
  group, and the Network Shield needs the Network Extension entitlement. Neither service's
  documentation mentions SIM cards.
- **Decision** (the owner chose these on 2026-12-02):
  - Each budget and each check runs in the first environment that can show its result:
    documentation, such as a phone maker's published battery capacity or a store's reported
    download size; then the Linux host; then the Android emulator or the iOS Simulator; and only
    then a physical phone. `docs/04-quality.md`, "Performance budgets", says where each budget is
    checked.
  - Checks that need a physical phone run on Developer Device Platform from the start, not on
    Firebase Test Lab, on one Android phone and one iPhone that M0.3 picks from its catalog. Tests
    run there from CI (M1.6). On Android, a check that needs a person runs by hand through Android
    Device Streaming.
  - Checks that Developer Device Platform can't run stay open, each in a `⏳ needs a real phone`
    line on its task, and the owner decides where each one runs when its task starts. The known
    ones: seven nights of scheduled scans (M0.4, M3.2) and a week of iOS device checks (M4.5),
    which outlast any test run; a text from an unknown number (M6.5); turning an iPhone's passcode
    off and on (M4.3); scanning a printed QR code with a phone's camera (M6.3); and, unless M1.6
    finds that the iOS app keeps its entitlements and app group there, the running ShieldTunnel
    and MessageFilter extensions (M5.1, M5.4, M6.5).
- **Consequences:**
  - Good: there are no phones to buy or keep. CI catches a budget regression in the change that
    causes it, long before M9.4, and each run on a physical phone is repeatable and records its
    phone, OS version, and build.
  - Bad: Aegis needs a Google Cloud project with billing, whose price after April 30, 2027 isn't
    known yet. CI needs access to that project, and test builds (never a user's data) go to
    Google. A preview service may change its limits. Some checks have no environment yet, and
    under rule 1 (honest claims) Aegis can't claim what they cover until one of them runs.
  - Follow-up: M0.3 picks the phones and sets up the project; M1.6 runs `integration_test/` on
    both phones from CI and checks the iOS app's signature there; each task that builds a
    budget's part adds that budget's check (`docs/04-quality.md`, "Performance budgets"); M9.4
    measures every budget for 1.0.
- **Alternatives considered:** reference phones on hand, the earlier plan, which the owner chose
  to replace; Firebase Test Lab, which shuts down before 1.0, and whose 45-minute limit for a test
  on a physical phone equals the full scan's budget; documentation and emulators alone, which
  can't show battery use, a real phone's storage speed, or the memory limit iOS sets for
  extensions; other device farms, which the owner didn't choose.
- **Revisit when:** Developer Device Platform's price after April 30, 2027 exceeds the monthly
  limit the owner sets in M0.3, its catalog drops a phone that M0.3 picked, it leaves preview with
  different limits, or a check it can't run blocks a milestone's exit criteria.
