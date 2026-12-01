# 01 — Architecture

This document gives the shape of the whole app: its principles, its layers, where its source
lives, how control flows through it, its threads, and its configuration. Each part's own design is
in its spec in `docs/specs/`. Nothing here is built yet; the roadmap names the task that builds
each part.

## Principles

1. **Rust owns detection and data; Dart owns the screens; Kotlin and Swift own the operating
   system** (ADR-0010). No verdict is decided outside Rust, and no Android or iOS API is called
   outside Kotlin or Swift.
2. **Verdicts are made on the phone** (ADR-0013). The only network traffic is signature-bundle
   downloads and, while the Network Shield is on, the DNS lookups it forwards.
3. **Verdicts are deterministic** (ADR-0015). The same input and the same bundle always give the
   same verdict, and every finding names the rule that made it.
4. **Every parser of hostile input has limits and a fuzz target.** Files, APKs, bundles, DNS
   packets, links, and messages are all written by someone who may be an attacker.
5. **Rust reads no clock and no time zone.** Dart, Kotlin, or Swift passes the current time as
   epoch milliseconds and the local calendar facts a rule needs, such as the next 01:00 and its
   weekday, so the rules are testable on the host.
6. **Nothing affects other apps or the user's data without the user's say.** Such features sit
   behind toggles that start off (ADR-0004), and nothing is removed without confirmation
   (ADR-0024).

## Layers

The Rust workspace in `rust/` has one crate per part, each named `aegis-<folder>`. A crate may
depend only on the crates its row marks:

| Crate | `core` | `intel` | `apk` | `content` | `scan` | `audit` | `shield` | `store` |
| :- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| `core` | | | | | | | | |
| `intel` | ✓ | | | | | | | |
| `apk` | ✓ | ✓ | | | | | | |
| `content` | ✓ | ✓ | | | | | | |
| `scan` | ✓ | ✓ | ✓ | ✓ | | | | |
| `audit` | ✓ | ✓ | | | | | | |
| `shield` | ✓ | ✓ | | | | | | |
| `store` | ✓ | | | | | | | |
| `bridge` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

- `core` uses the standard library only. It holds the types every other crate shares: verdicts,
  findings, scan kinds, the report model, and the schedule rules (`docs/specs/core.md`).
- `intel` reads and verifies the signature bundle, which the detection crates match against
  (`docs/specs/intel.md`).
- `apk`, `content`, `scan`, `audit`, and `shield` detect: APKs, text and links, storage, device
  settings, and DNS lookups (their specs in `docs/specs/`).
- `store` keeps reports, history, and settings, and writes CSV (`docs/specs/store.md`). It depends
  only on `core`, so it never runs detection.
- `bridge` is the only crate Dart calls (ADR-0011: Dart calls Rust through `flutter_rust_bridge`
  2.13.0). Nothing depends on it.

Above Rust, the Flutter app in `lib/` calls the bridge through hand-written interfaces in
`lib/platform/`, and calls Kotlin and Swift through method channels in the same folder
(`docs/specs/app.md`). Kotlin and Swift may call Rust directly only where the spike in M0.4 or M5.1
decides they must, and each such entry point gets a decision record.

Reviewers check each `Cargo.toml` change against this table; an automated check is in the
roadmap's backlog.

## Screens

The app has five destinations (`docs/specs/app.md`, "Screens"):

| Destination | What it shows |
| :- | :- |
| Home | Protection status, the last scan or device check, the next scheduled one, and findings that need action |
| Scan (Checks on iOS) | Running a light or full scan by hand, with progress and cancel, on Android; running the device check by hand on iOS (ADR-0002) |
| Reports | Years, then months, then reports, with the light and full filter on Android, each report's findings, and export |
| Protection | The Device audit, the Network Shield, the Scam and phishing checks, and the AI threat checks, each with its toggle |
| Settings | The theme, every toggle with its description and risks, notifications, **Rate**, **Share**, and the legal documents |

## Source layout

| Path | Contents | Created by |
| :- | :- | :- |
| `pubspec.yaml`, `analysis_options.yaml` | The Flutter app package, `aegis`, and its lints | M1.1 |
| `lib/app/` | Startup, the theme, and the routes | M1.1, M1.4 |
| `lib/features/<feature>/` | `ui/` and `state/` for `home`, `scan`, `reports`, `protection`, `settings`, and `onboarding` | M1.4 onward |
| `lib/platform/` | Interfaces to the bridge and the method channels; the generated bindings in `lib/platform/rust/` | M1.2 |
| `lib/l10n/` | ARB files and the generated localizations | M1.5 |
| `test/`, `integration_test/` | Dart unit and widget tests; whole flows on an emulator or the Simulator | M1.1, M1.2 |
| `rust/` | The workspace: `Cargo.toml`, `Cargo.lock`, `rust-toolchain.toml`, `clippy.toml`, and `crates/<name>/` | M1.2 |
| `rust/fuzz/` | A fuzz target for each parser | M2.4 |
| `android/` | Flutter's Android host app; Kotlin in `app/src/main/kotlin/dev/jabbott/aegis/` | M1.1 |
| `ios/` | Flutter's `Runner` app; Swift in `Runner/`, and the `ShieldTunnel` and `MessageFilter` extensions | M1.1, M5.4, M6.5 |
| `assets/` | The fonts, if approved, and the seed signature bundle | M1.4, M2.2 |
| `tool/` | Scripts such as `coverage.sh` and the documents check | M1.3 |
| `docs/`, `diagrams/` | These documents, and the diagrams that `/draw-diagrams` draws | M0.1 for `docs/`; `diagrams/` when `/draw-diagrams` first runs, which no task schedules yet |

## Main control flow

### A scan run by hand (Android)

1. On the Scan screen, the user picks a light or full scan. The view model asks Kotlin, through a
   method channel, to start the scan service (`docs/specs/android.md`, "The scan service").
2. The service, a foreground service, gathers the targets: the installed apps with their APK paths
   and, with "All files access", the storage roots and the media store's list of package files.
3. The scan reaches Rust through the bridge. Whether the service keeps a Flutter engine for this,
   or calls Rust directly, is decided by the spike in M0.4.
4. `scan` walks the targets on its own worker threads, matches each file against the bundle, and
   hands APKs to `apk` and documents to `content`. Progress flows back through a stream to the
   service's notification and the Scan screen (`docs/specs/bridge.md`, "Progress streams").
5. When the scan ends, `store` files its report under the year and month of its local start date,
   which Dart or Kotlin passes in. The Scan screen shows the findings, and each action waits for
   the user (ADR-0024).

### A scheduled scan (Android)

1. After each run, Kotlin enqueues one WorkManager job with a delay to the next 01:00 local time
   (ADR-0021: scheduling uses WorkManager on Android and BGTaskScheduler on iOS).
2. When the job runs, the schedule rules in `core` decide which scan is due and whether it's late
   (`docs/specs/core.md`, "The schedule rules"), from the times Kotlin passes.
3. If a newer bundle is waiting, it's verified and installed first (M3.3). The scan then runs as in
   steps 2 to 5 above, and its report is marked scheduled, and late if it started late.

### The nightly device check (iOS)

1. Swift asks `BGTaskScheduler` to run the device check no earlier than the next 01:00.
2. When iOS runs it, the app refreshes the bundle, collects the device facts, lets `audit` evaluate
   them, and files a device-check report (`docs/specs/ios.md`, "The nightly device check").

### A DNS lookup through the Network Shield

1. While the Shield is on, the platform VPN routes only DNS traffic to Aegis (ADR-0016).
2. `shield` parses each query, checks the name against the bundle's domains and the user's allow
   list, and answers a blocked name itself or forwards the query.
3. On Android, Kotlin attributes the lookup to an app where it can. If anything fails, lookups are
   forwarded unfiltered, and the app shows an alert (`docs/specs/shield.md`, "Failing open").

### Exporting a report

1. On the Reports screen, the user picks a report or a month and a format.
2. For CSV, `store` writes the file. For PDF, Dart lays out the content and Kotlin or Swift draws
   it with the platform's PDF API (ADR-0020).
3. The platform's share sheet sends the file where the user chooses.

## Threading

- **Dart:** the UI runs on Flutter's main isolate. View models never block it: every bridge call is
  asynchronous.
- **Bridge:** `flutter_rust_bridge` runs each call on its own worker pool (`docs/specs/bridge.md`).
- **Scan:** `scan` starts its own worker threads, as many as its caller allows, and checks a shared
  cancel flag between files (`docs/specs/scan.md`, "Progress and canceling").
- **Store:** one SQLite connection behind a mutex, so writes take turns (`docs/specs/store.md`).
- **Android:** the scan service runs on a thread of its own, WorkManager's worker on its own
  thread, and the VPN service's packet loop on another. Kotlin uses no coroutines (`kotlin.md`).
- **iOS:** the `ShieldTunnel` and `MessageFilter` extensions are separate processes, each with
  its own copy of the Rust library.

## Configuration

- **Settings** (theme, toggles, notification choices, onboarding, the first-launch time, and the
  rating-prompt record) live in the `store` database (`docs/specs/store.md`, "Settings"), not in
  platform preferences, so both platforms share one model.
- **The signature bundle** lives in the app's private storage, beside a seed bundle shipped in the
  app (M2.2). On iOS, the extensions read the blocklists from the App Group container (M5.4).
- **Build profiles** (debug, profile, and release) are described in `docs/05-release.md`. No
  profile changes what Aegis detects.
- **Toolchains** are pinned: Flutter 3.50.1 and Rust 1.100.0 (ADR-0012), and Xcode by M1.3.
