# 03 — Platforms

Aegis is one Flutter app for Android and iOS, with its detection in Rust (ADR-0001: start over in
Flutter and Rust, for Android and iOS). The two platforms let an app do different things, so
the same app offers different protections on each. This document says what each platform allows,
what Aegis does with it, the order work moves through the platforms, and what is tested on every
one.

## Supported targets

ADR-0012 (Flutter 3.50.1 and Rust 1.100.0; Android 11 and iOS 15 or later; ID
`dev.jabbott.aegis`) sets the versions:

| Platform | Versions | Set in | Record |
| :- | :- | :- | :- |
| Android | minSdk 30 (Android 11), targetSdk 36, compileSdk 37 | `android/app/build.gradle.kts`, from M1.1 | ADR-0012 |
| iOS | iOS 15 and later | The Xcode project, from M1.1 | ADR-0012 |

The same record fixes the application ID and bundle identifier, `dev.jabbott.aegis`, which never
changes after the first store upload.

Phones and tablets run the same app. Aegis doesn't target the web, desktop operating systems,
watches, or TVs.

## Toolchains

| Tool | Version | Pinned in |
| :- | :- | :- |
| Flutter | 3.50.1, with Dart 3.14.0 | `pubspec.yaml` (M1.1); the **Toolchain** in `.claude/rules/flutter.md` |
| Rust | 1.100.0, edition 2024 | `rust/rust-toolchain.toml` (M1.2); the **Toolchain** in `.claude/rules/rust.md` |
| Rust targets | `aarch64-linux-android`, `armv7-linux-androideabi`, `x86_64-linux-android`, `aarch64-apple-ios`, `aarch64-apple-ios-sim` | `rust/rust-toolchain.toml` (M1.2) |
| Android NDK | 28.2.13676358, Flutter 3.50's default | The Android SDK on each machine; M1.1 confirms the version the build uses |
| Kotlin, Android Gradle plugin, Gradle | What Flutter 3.50.1's template gives | `android/settings.gradle.kts` and the Gradle wrapper (M1.1) |
| Xcode | The version on GitHub's macOS runner | The CI workflow (M1.3) |

The owner's machine runs Linux. It has Flutter 3.50.1, the Rust toolchain, and the NDK, and no
Xcode, so every iOS build runs on macOS CI (ADR-0005: ship Android and iOS together, building iOS
on macOS CI).

## Order of work

Every milestone builds and tests both platforms (ADR-0005). Within a milestone, work moves
through these environments in order, as the **Environments** in
`.claude/rules/roadmap-and-docs.md` say:

1. The Linux host: Rust and Dart unit tests.
2. The Android emulator, on API 30 and API 37: Android builds and `integration_test/`.
3. macOS CI: iOS builds and `integration_test/` on the iOS Simulator (from M1.3).
4. The physical phones in Google Cloud's Developer Device Platform that M0.3 picks, with tests
   run from CI: the Android phone first, then the iPhone (ADR-0027: budgets and real-device checks
   use documentation, emulators, and Developer Device Platform).
5. Google Play's testing tracks and TestFlight (`docs/05-release.md`).

A session on the owner's machine has the first two. A check that needs a later environment stays
open under its task in a `⏳ needs <environment>` line.

## What each platform allows

### Android

**Storage.** Since Android 11, an app sees only its own files and the media it is shown, unless
it holds `MANAGE_EXTERNAL_STORAGE`, shown to users as "All files access". Google Play permits that
permission for anti-virus apps whose core function needs it, after the developer files a
declaration form. ADR-0018 (Aegis asks for "All files access" and the full app list) makes Aegis
request it.

- With it, Aegis can read every file in shared storage, `/storage/emulated/0` and any SD card,
  through ordinary file paths, which Rust opens directly (`docs/specs/scan.md`).
- Even with it, `Android/data/`, `Android/obb/`, and every app's private storage stay out of
  reach. Reading them is a non-goal (ADR-0018).
- An installed app's APK files are readable through its package information, whatever the
  storage permission, so the full app list is always scannable.
- Without the permission, scans cover the installed apps only, and each report lists what was
  skipped (ADR-0018). M2.5 builds the request flow.

**The app list.** Since Android 11, an app sees only some other apps unless it declares
`QUERY_ALL_PACKAGES`. Google Play reviews that declaration and permits it for apps whose core
function needs to see every app. Aegis declares it (ADR-0018), and M9.2 files the declaration.

**Background work.**

- Doze mode and App Standby defer background work, so a job set for 01:00 runs in a window that
  opens then, when Android allows (ADR-0003: a light scan every night and a full scan on Mondays,
  from 01:00 local time).
- Since Android 14, the exact-alarm permission (`SCHEDULE_EXACT_ALARM`) is denied by default for
  new installs, and Google Play reserves `USE_EXACT_ALARM` mostly for alarm, timer, and calendar
  apps. Aegis uses neither; ADR-0021 (scheduling uses WorkManager on Android and BGTaskScheduler
  on iOS) schedules through WorkManager.
- A scan long enough to outlast the app's time in the foreground runs in a foreground service,
  which shows a notification while it runs. Android 14 requires each foreground service to
  declare a type, and Android 15 limits how long some types may run each day. The spike in M0.4
  chooses the type, measures whether a full scan fits its limits, and records how far after 01:00
  scans start.
- WorkManager keeps scheduled work across reboots and time-zone changes; M3.2 checks both.

**The VPN.** `VpnService` lets one app at a time route the phone's traffic through it. Turning on
Aegis's Network Shield stops any other VPN app, and turning on another VPN stops the Shield. The
Shield routes only DNS lookups (ADR-0016: the Network Shield blocks at DNS only, with no
certificate and no decryption). The spike in M5.1 checks how Android's Private DNS setting and
apps with their own encrypted DNS interact with it.

**Notifications of other apps.** A notification listener, which the user grants in the system's
settings, sees the text of every app's notifications. Aegis's scam alerts use one, behind a toggle
(ADR-0004: a toggle, a description, and the risks for every feature that can affect other apps).
Aegis uses no accessibility service (ADR-0017: Aegis uses no accessibility service).

**Removing apps.** An app can ask the system to uninstall another app, and the system's prompt
asks the user to confirm (`REQUEST_DELETE_PACKAGES`). Aegis never removes anything on its own
(ADR-0024: Aegis removes nothing without the user's confirmation).

### iOS

**The sandbox.** An iOS app reads only its own container and the files the user picks in the
Files app. It can't list other apps, read their data, or walk the file system. No iOS app can
scan the phone for malware.

**App Review.** Apple's App Review Guidelines (2.3.1, checked 2026-12-01) name "iOS-based virus
and malware scanners" as misleading marketing, which is grounds for removal from the App Store
and from the Apple Developer Program. ADR-0002 (iOS makes no malware-scanning claim; Android does
the scans) keeps every malware-scanning claim out of the iOS app, its listing, and its review
notes. M9.3 writes the review notes.

**Background work.** `BGTaskScheduler` runs a task no earlier than the date the app asks for, at
a time iOS chooses, usually while the phone is idle and charging. Aegis asks for the nightly
device check no earlier than 01:00 (ADR-0003, ADR-0021), and M4.5 builds it. iOS may skip a night
entirely.

**The VPN.** A packet-tunnel extension (`NEPacketTunnelProvider`, from the Network Extension
framework) can route DNS lookups through Aegis, as the Shield does on Android. It runs in a
process of its own, which iOS ends when it uses more memory than iOS allows network extensions.
That limit isn't published for every iOS version; the spike in M5.1 measures how much memory the
Rust DNS engine needs in the extension, against the budget in `docs/00-overview.md`, "Budgets".
As on Android, one VPN runs at a time.

**Messages.** An SMS filter extension (`ILMessageFilterExtension`) sees messages from senders who
aren't in the user's contacts, and can file them under junk. The user turns it on in iOS
Settings, under Messages, "Unknown & Spam"; the app can't turn it on itself. M6.5 builds it.

**What iOS doesn't allow.** An app can't read other apps' notifications, list installed apps,
read which apps hold the camera or microphone, or remove another app. The device facts iOS gives
an app are listed in `docs/specs/ios.md`, "Device facts" (M4.3).

## Features on each platform

| Feature | Android | iOS | Record |
| :- | :- | :- | :- |
| Malware scans (light and full) | Yes: shared storage and every installed app | No | ADR-0002, ADR-0018 |
| Reports filed by year and month | Yes | Yes, for device checks | ADR-0019 (reports live in an SQLite database opened from Rust) |
| The light or full filter on Reports | Yes | No, because iOS has no scans | ADR-0002 |
| Nightly run at or after 01:00 | Light scan, or a full scan on Mondays | Device check | ADR-0003 |
| Run by hand | Light scan and full scan | Device check | ADR-0003 |
| Device audit | Yes: lock, patch level, developer options, risky grants, apps with special access | Yes, with the fewer facts iOS gives (M4.3) | — |
| Network Shield | Yes, through `VpnService` | Yes, through a packet-tunnel extension | ADR-0016 |
| Link and QR checker | Yes | Yes | — |
| Scam alerts | From notifications, behind a toggle | From the SMS filter, turned on in iOS Settings | ADR-0004 |
| Fake AI-assistant apps | Yes | No: iOS can't list apps | ADR-0002 |
| AI apps that can read the screen or notifications | Yes | No: iOS doesn't expose this | — |
| Prompt injection and hidden text | In scanned files, and in text the user checks | In text the user checks | ADR-0002 |
| Export a report as CSV or PDF, and share it | Yes | Yes | ADR-0020 (CSV written in Rust; PDF drawn by each platform's PDF API) |
| Rating prompt, Rate and Share buttons | Yes | Yes | ADR-0022 (one rating request through each store's review API; Rate and Share open the store) |

## Invariants tested on every platform

Each of these runs on the Android emulator and on the iOS Simulator in CI from the task named,
and on the Device Platform phones before 1.0 (M9.4):

- The app starts, shows its shell, and calls Rust (M1.2, M1.4).
- No feature that affects other apps is on until the user turns it on (ADR-0004; M5.5, M6.4, and
  M8.1).
- The same input and the same signature bundle give the same verdict on both platforms, because
  the verdict comes from the same Rust code (ADR-0015: verdicts are deterministic). The Rust
  tests run on the host; `integration_test/` checks one verdict through the bridge on each
  platform (M2.3).
- A signature bundle that fails its checks is refused on both platforms (ADR-0014: signature
  bundles are signed with Ed25519 and verified before they are parsed; M2.2).
- Reports are filed under the year and month they ran, in the phone's own time zone (M2.7).
- The iOS app shows no Scan destination and no light or full filter, and no screen mentions
  virus or malware scanning (ADR-0002; M1.4, M2.9).
- With the Network Shield on, a blocked name doesn't resolve, an allowed name does, and turning
  the Shield off restores normal lookups (M5.3, M5.4).
