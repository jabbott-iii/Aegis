# 02 — Dependency policy

Aegis is a security app, so every piece of third-party code it ships or builds with is part of its
attack surface: a compromised package could hide malware from every scan, or send a user's data
away. The rule is ADR-0007 (ask before each third-party package, and keep a register): nothing is
added without the owner's approval, and every decision, approved or refused, is recorded below.

## What counts as a dependency

Each of these needs the owner's approval before it's added, and a row in the register:

- pub packages, including dev dependencies;
- Rust crates, including build and dev dependencies, and crates that a crate pulls in with a new
  feature turned on;
- Gradle libraries and plugins, and Swift packages;
- fonts, images, and data that Aegis didn't make, such as threat-intelligence feeds;
- GitHub Actions and other tools that CI runs, such as cargo-fuzz;
- code copied from elsewhere, even a single function.

The platform itself isn't a dependency under this rule: the Flutter and Dart SDKs, the Rust
toolchain from rustup, the Android SDK and NDK, and Xcode. ADR-0012 pins their versions, and
changing one is still the owner's decision.

## Never allowed

- Analytics, crash-reporting, advertising, or attribution code (ADR-0013: verdicts are made on the
  phone, and only signature updates and Shield DNS leave it).
- Any package that opens a network connection, except where a task's approved design says so.
- A plugin that supports only one of Android and iOS (`flutter.md`, **Dependency policy**).
- A mocking package: tests use hand-written fakes.

## The questions an approval answers

When a task needs a package, its `Decide first` line names it, and the request to the owner
answers:

1. What it's for, and why the platform's own API or a small amount of Aegis's own code won't do.
2. Its license, and whether that license allows a paid app (ADR-0008: the license and privacy
   policy follow Denarii Dolor's).
3. Who publishes it, how actively it's maintained, and its history of security advisories.
4. What else it brings in: every transitive dependency, by name and version.
5. What it can reach at run time: the network, files, permissions, or native code.
6. Its size in the app's download.

## The process

1. The task stops at its `Decide first` line and asks the owner, with the answers above.
2. The owner approves or refuses. Either way, the register gets a row with the date and the task.
3. An approved package is added at an exact version, and the lock file is committed in the same
   change: `pubspec.lock` for pub packages and `rust/Cargo.lock` for crates.
4. Each upgrade is a change of its own, with its changelog and its new transitive dependencies
   reviewed, and the row updated.

## Register of build-or-buy decisions

"Open" means the named task asks the owner. "Build" means Aegis writes its own code, as the cited
record proposes. Each task records the license it checked.

| Need | Candidate | Status | Decided in |
| :- | :- | :- | :- |
| Material widgets, which Flutter 3.50 moved out of the SDK | `material_ui` | Open | M1.1 |
| Dart lints | `flutter_lints` (dev) | Open | M1.1 |
| Calling Rust from Dart (ADR-0011) | `flutter_rust_bridge` and `flutter_rust_bridge_hooks` 2.13.0, the `flutter_rust_bridge` crate, and its code generator | Open | M1.2 |
| Code scanning of the workflows | `actions/checkout` v7.0.1 and `github/codeql-action` v4.39.5, both MIT-licensed by GitHub, each pinned to a commit | Approved 2026-12-01 | M1.3, early, with `/set-up-github` |
| Other CI actions | GitHub's cache action, and any other action CI needs, each pinned to a commit | Open | M1.3 |
| Rust coverage | rustup's `llvm-tools` component | Open | M1.3 |
| Physical phones for budgets and device checks (ADR-0027) | Google Cloud's Developer Device Platform, a paid service | Approved 2026-12-02, the owner's choice. On 2026-12-04 the owner chose a new Google Cloud project for Aegis, with a budget alert at $50 a month; the price is in `docs/04-quality.md`, "Device matrix" | M0.3 |
| Running tests on Developer Device Platform from CI (ADR-0027) | The Google Cloud CLI, and the actions that sign CI in to Google Cloud and install the CLI, each pinned to a commit | Open | M1.6 |
| Fonts (ADR-0006) | Saira and JetBrains Mono | Open | M1.4 |
| Localization | `flutter_localizations` from the SDK, and `intl` | Open | M1.5 |
| Ed25519 signatures (ADR-0014) | `ed25519-dalek` | Open | M2.2 |
| SHA-256 hashing | `sha2` | Open | M2.3 |
| Reading ZIP archives and APKs | the `zip` crate, or a reader of Aegis's own with a Deflate decoder crate | Open | M2.4 |
| Fuzzing | cargo-fuzz, which needs a pinned nightly toolchain | Open | M2.4 |
| SQLite (ADR-0019) | `rusqlite` with SQLite bundled | Open | M2.7 |
| PDF export (ADR-0020) | Android's `PdfDocument` and iOS's `UIGraphicsPDFRenderer` | Build | M2.10 |
| The share sheet and store links (ADR-0022) | Aegis's own platform channels | Build | M2.10, M8.2 |
| Sharing exported files on Android | AndroidX's `FileProvider`, or a provider of Aegis's own | Open | M2.10 |
| State management and navigation (ADR-0023) | `ChangeNotifier` and Flutter's `Navigator` | Build | M1.4 |
| Threat-intelligence feeds (ADR-0013) | abuse.ch's feeds and others the spike finds | Open | M0.5 |
| Android scheduling (ADR-0021) | AndroidX WorkManager, and its test library | Open | M3.2 |
| Internationalized domain names and lookalike characters | the `idna` crate and a confusables table, or code of Aegis's own | Open | M6.1 |
| Matching many phrases in one pass | the `aho-corasick` crate, or code of Aegis's own | Open | M6.2 |
| QR decoding | the platform's scanner, or a decoder in Rust | Open | M6.3 |
| The review prompt on Android (ADR-0022) | Google Play's In-App Review library | Open | M8.2 |
| Reading a phone's power use for the battery budgets (`docs/04-quality.md`, "Performance budgets") | AndroidX Macrobenchmark's `PowerMetric` | Open | M9.4 |
| Mutation testing | none chosen | Open | no task yet; see the roadmap's backlog |
