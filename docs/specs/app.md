# Subsystem: `app`

The Flutter app, the `aegis` package at the repository root, will draw every screen on Android and
iOS, hold each screen's state, and call Rust and the platform code. It will guarantee five
things:

- Every verdict it shows comes from Rust.
- Every action on a finding waits for the user.
- Every feature that can affect other apps has a toggle that states what the feature does and
  its risks.
- Every report is filed under a year and a month, can be filtered, and can be exported.
- The iOS app never claims to scan for malware.

Six records shaped it:

- ADR-0010: Rust owns detection and data, Dart owns the screens, and Kotlin and Swift own the OS.
- ADR-0002: iOS makes no malware-scanning claim, and Android does the scans.
- ADR-0004: every feature that can affect other apps gets a toggle with a description and its
  risks, starting off.
- ADR-0006: the look comes from jabbott.dev, dark by default, with a light option.
- ADR-0022: one rating request, through each store's review API.
- ADR-0023: `ChangeNotifier` view models and Flutter's `Navigator`, with no packages.

M1.1 creates the app, M1.4 its theme and shell, and later tasks fill in each screen.

## Why this design

Aegis runs on two platforms that allow very different things. One Flutter app gives them one set
of screens, and the differences become a short list of places where iOS shows less (ADR-0002).
The screens decide nothing about threats. They ask Rust through the bridge
(`docs/specs/bridge.md`, "The API") and the OS through method channels (`docs/specs/android.md`,
`docs/specs/ios.md`), so detection is written and tested once.

State lives in `ChangeNotifier` view models, and screens are pushed with Flutter's `Navigator`,
so no state or routing package needs approval (ADR-0007: ask before each third-party package).
The cost is some wiring by hand: each route widget creates and disposes its view model, and
services reach it through its constructor from one app scope created at startup.

The design gives up two things:

- Screens can't show anything Rust didn't compute. A rule the owner wants must be added in Rust
  first.
- Every iOS difference needs its own test, because one code base serves both platforms.

## Source layout

The app will follow the **Packages and layout** in `.claude/rules/flutter.md`:

| Path | Holds | Task |
| :- | :- | :- |
| `lib/app/` | Startup, the app scope, the theme (`theme.dart`), and the routes | M1.1, M1.4 |
| `lib/features/<feature>/ui/` | The screens of `home`, `scan`, `reports`, `protection`, `settings`, and `onboarding` | M1.4 onward |
| `lib/features/<feature>/state/` | Each screen's view model and its immutable state | M1.4 onward |
| `lib/platform/` | Hand-written interfaces over the bridge and the method channels | M1.2 onward |
| `lib/platform/rust/` | The bridge's generated bindings, never edited by hand (ADR-0009) | M1.2 |
| `lib/l10n/` | The ARB files and the generated `AppLocalizations` | M1.5 |

A view model will take its services as interfaces, so tests pass fakes:

```dart
class ScanViewModel extends ChangeNotifier {
  ScanViewModel({required ScanService scans, required Clock clock});

  ScanState get state; // immutable; replaced on every change
  Future<void> start(ScanKind kind);
  Future<void> cancel();
}
```

The names in this sketch are a plan; M2.8 settles them.

## Screens

The root will show onboarding until the user finishes it, then a shell with five destinations in
a bottom navigation bar. Detail screens are pushed with `Navigator` as widget classes that take
IDs as constructor arguments.

| Destination | Android | iOS | Task |
| :- | :- | :- | :- |
| Onboarding | What Aegis does; "All files access" and notifications, each asked for with its reason and fallback; the toggles offered, each off | What Aegis does on iOS and what iOS doesn't allow (ADR-0002); notifications; the toggles offered, each off | M1.4, then each feature's task |
| Home | The last scan, the next scheduled scan ("about 01:00", ADR-0003), the signature bundle's date, and each protection's state | The last device check, the next one, the bundle's date, and each protection's state | M1.4, M3.4 |
| Scan (Checks on iOS) | Run a light or full scan by hand, follow its progress, cancel it, and act on its findings | Run a device check by hand; open the link and QR checker | M2.8, M4.4, M6.3 |
| Reports | Years, then months, then reports, with a light or full filter | Years, then months, then device checks, with no filter | M2.9 |
| Protection | Device audit, Network Shield, Scam and phishing checks, and AI threat checks | The same four, with what iOS allows of each | M4.4, M5.5, M6.3, M7.4 |
| Settings | Theme, toggles, notifications, **Rate**, **Share**, and the legal documents | The same | M8.1, M8.2, M8.3 |

### The Scan screen

The Scan screen (M2.8, Android only) will:

- start a light or a full scan by hand. A manual scan doesn't move the schedule (ADR-0003, the
  light scan every night and the full scan on Mondays, from 01:00 local time).
- show live progress from the bridge's stream (`docs/specs/bridge.md`, "Progress streams"):
  the area being scanned, the count of files and apps checked, and the findings so far.
- cancel a running scan. The report is still filed, with the outcome "cancelled".
- refuse to start a second scan while one runs, and say why.
- list each finding with its verdict, what it was found in, and the rule that found it
  (`docs/specs/core.md`, "The report model").

Each action on a finding waits for the user (ADR-0024: Aegis removes nothing without the user's
confirmation):

- **Uninstall** opens Android's own uninstall prompt (`docs/specs/android.md`, "Review, share,
  and PDF").
- **Delete file** asks for confirmation on a screen that names the file first.
- **Keep** records the choice in the report and does nothing else.

A stalkerware finding explains the safety risk of removing it before it offers **Uninstall**, and
its text stays neutral.

## The theme

The theme will be Material 3, built from jabbott.dev's style sheet (ADR-0006), in
`lib/app/theme.dart` (M1.4). Material is imported from `package:material_ui/material_ui.dart`,
because Flutter 3.50 deprecated `package:flutter/material.dart`.

| Token | Dark (from jabbott.dev) | Light |
| :- | :- | :- |
| Background | `#0b0c0d` | A light neutral that M1.4 picks |
| Raised surface | `#121517` | M1.4 picks |
| Panel | `rgba(16, 19, 21, 0.78)` with a hairline border of `rgba(255, 255, 255, 0.08)` | A light panel with a dark hairline, picked in M1.4 |
| Text, primary / secondary / muted | `#eef2f3` / `#b3bdc1` / `#7d898e` | Dark text that M1.4 picks |
| Accent | Teal `#5ccbcb`, `#8fe5e5` when pressed or hovered | A darker teal, picked in M1.4 to pass the contrast check |
| Warning | Amber `#f2c200` | M1.4 picks a shade that passes the contrast check |
| Clean result | Green `#3ddc97` | M1.4 picks |

- **Choice:** Settings offers dark, light, and "match the device". Dark is the default, and the
  choice is kept in the store (`docs/specs/store.md`, "Settings").
- **Shapes:** panels, buttons, and cards use Flutter's `BeveledRectangleBorder` to cut their
  corners by 10 px, as jabbott.dev does.
- **Type:** labels and headings are uppercase Saira with wide letter spacing. Counts, dates,
  hashes, and file sizes are JetBrains Mono. Both fonts use the SIL Open Font License and wait on
  approval in the register in `docs/02-dependency-policy.md`. Until then the theme falls back to
  the platform's own fonts (M1.4).
- **Backdrop:** a dark-theme backdrop of faint stars and a grid, painted with a `CustomPainter`.
  It drifts slowly, and stops still whenever `MediaQuery.disableAnimationsOf(context)` reports
  that the device asks for reduced motion.
- **Contrast:** text meets the contrast of the Web Content Accessibility Guidelines (WCAG) 2.2
  at level AA in both themes: 4.5:1 for body text, and 3:1 for large text and for the edges of
  controls.
- **Text size:** every screen stays usable at 200% font scale.

## Toggles

Every feature that can change how other apps work, or that reads what other apps show, will get
its own toggle (ADR-0004). `docs/permissions.md` lists each one with its exact text. The toggles
planned so far:

| Toggle | Platform | What it affects | Task |
| :- | :- | :- | :- |
| Network Shield | Android and iOS | Takes the phone's one VPN slot and handles every app's DNS lookups | M5.5 |
| Scam alerts from notifications | Android | Reads other apps' message notifications | M6.4 |
| SMS filtering | iOS | Sees SMS and MMS messages from unknown senders; turned on in iOS Settings, so this row explains how | M6.5 |

Each toggle row will have the same parts:

- the feature's name;
- **When on:** one or two sentences on what the feature does;
- **Risks:** one or two sentences on what could go wrong, such as another VPN app disconnecting;
- the switch, off on a new install.

The text comes from the ARB files (M1.5), which copy `docs/permissions.md`.

The switch shows the system's real state, not only the user's last choice. If the user takes
away notification access in Android's settings, or iOS disconnects the Network Shield for
another VPN, the toggle reads off the next time the screen shows. Turning a toggle on can open a
system prompt, such as Android's VPN consent dialog. If the user declines it, the switch returns
to off.

Settings (M8.1) will gather every toggle in one list. Each feature's own screen shows its toggle
too, built by that feature's task.

## Reports and export

The Reports screen (M2.9) will read reports from the store (`docs/specs/store.md`, "Filing
reports by year and month"), in the shape `docs/specs/core.md` gives ("The report model"):

1. **Years,** newest first, each with its count of reports and findings.
2. **Months** of the chosen year, newest first, each with the same counts.
3. **Reports** of the chosen month, newest first. Each row shows the report's kind, whether it
   was scheduled or run by hand, its date and time, its count of findings, its outcome
   (completed, cancelled, or interrupted), and a **Late** marker when it started more than the
   allowed time after it was due (`docs/specs/core.md`, "The schedule rules").

The filter differs by platform:

- **Android:** a filter with **All**, **Light scans**, and **Full scans** applies to every level,
  so the counts match what the list shows.
- **iOS:** every report is a device check (ADR-0002), so there is no filter.

A report's detail screen will show:

- when it was due, when it started and finished, and how long it took;
- what it covered, and what it skipped and why, such as shared storage without "All files
  access" (ADR-0018: on Android, Aegis asks for "All files access" and the full app list);
- each finding with its verdict, its rule, and the user's action, if any.

Dart formats every date and time in the phone's locale and time zone; the store keeps moments as
numbers.

### Export

Export works on one report or on a whole month (M2.10), following ADR-0020: CSV is written in
Rust, and PDF is drawn by each platform's own PDF API.

1. The user picks CSV or PDF.
2. For CSV, the store writes the file (`docs/specs/store.md`, "CSV export").
3. For PDF, Dart builds a document of headings, paragraphs, and tables from the report, and the
   platform code draws it (`docs/specs/android.md` and `docs/specs/ios.md`, "Review, share, and
   PDF").
4. The file is written to the app's cache folder and handed to the system share sheet.
5. Copies left in the cache are deleted the next time the app starts.

The user can also delete a month or a year of reports, after a confirmation that says how many
reports it removes. Reports stay until the user deletes them (ADR-0019: reports, history, and
settings live in an SQLite database opened from Rust).

## The rating prompt

The app will ask for a rating once (ADR-0022, M8.2):

1. On its first launch, the app records the launch moment in the store's settings.
2. Each time the app comes to the foreground (`AppLifecycleState.resumed`), it checks three
   things: at least 7 days (7 × 24 hours) have passed since the first launch; no scan or device
   check is running; and it has never asked before.
3. When all three hold, the app records that it asked, and then calls the platform's review API
   through its channel. It records first so that a crash can't make it ask twice.
4. It never asks again, whatever the platform did. Google Play and the App Store each decide for
   themselves whether to show anything.

The prompt never appears during onboarding.

## Sharing the store listing

Settings will have two buttons (ADR-0022, M8.2):

- **Rate** opens Aegis's page in the store the user is on, where they can leave a review:
  - Android opens `market://details?id=dev.jabbott.aegis`, or the Google Play web page when no
    store app handles it.
  - iOS opens the App Store with `action=write-review`. That URL needs Aegis's App Store ID,
    which App Store Connect assigns (M9.3), so the iOS button waits for it.
- **Share** opens the system share sheet with a short message from the ARB files and the store
  listing's link for the platform the user is on. Google Play's is
  `https://play.google.com/store/apps/details?id=dev.jabbott.aegis`, and the App Store's waits on
  the same ID.

Both buttons go through Aegis's own method channels, with no package.

## Strings

Every string users see will come from the ARB files in `lib/l10n/` through `AppLocalizations`
(M1.5). The app is English only at 1.0, with language packs in the roadmap's backlog. Strings
that only iOS shows are written to avoid any claim of scanning for viruses or malware (ADR-0002).

## Invariants

1. No widget or view model decides a verdict: every finding shown comes from the bridge.
2. No action on a finding runs until the user confirms it at that moment, and uninstalling always
   goes through the platform's own prompt (ADR-0024).
3. Every toggle in `docs/permissions.md` appears in Settings, with non-empty **When on** and
   **Risks** text, and is off on a new install (ADR-0004).
4. The app calls the review API at most once per install, never less than 7 days after the first
   launch, and never while a scan or device check runs (ADR-0022).
5. On iOS, no text the app shows claims to scan for viruses or malware (ADR-0002).
6. Every string users see comes from the ARB files.
7. Both themes meet WCAG 2.2 AA contrast for text and for the edges of controls.
8. Every report appears under exactly one year and one month, and on Android, the light and full
   filters together show every scan report.
9. The backdrop doesn't move while the device asks for reduced motion.
10. No exported copy outlives the next start of the app.

## Tests

The tests will live where the **Test layout** in `.claude/rules/flutter.md` puts them: widget
and unit tests in `test/`, with hand-written fakes for the bridge and the channels, and whole
flows in `integration_test/`.

| Invariant | Test | Task |
| :- | :- | :- |
| 1 | Widget tests that drive each screen from a fake bridge and check that it shows the fake's findings and decides nothing | M2.8, M2.9 |
| 2 | Widget tests that tap each finding action and check that nothing reaches the fake channel before the confirmation | M2.8 |
| 3 | A widget test that builds Settings with every toggle and checks each one's text and its starting state | M8.1 |
| 4 | Unit tests of the prompt rule with a fake clock and a fake review channel: before 7 days, during a scan, after it asked, and after a crash between recording and calling | M8.2 |
| 5 | A widget test that renders every screen with `TargetPlatform.iOS` and fails on the words "virus", "malware", or "antivirus" | M1.4, extended by each iOS screen's task |
| 6 | A test that scans `lib/features/` for string literals passed to text widgets | M1.5 |
| 7 | A unit test that computes the contrast ratio of every text and control color pair in both themes | M1.4 |
| 8 | Widget tests of the Reports screen over fake reports spread across years and months, with each filter | M2.9 |
| 9 | A widget test that sets `disableAnimations` and checks that the backdrop's animation doesn't run | M1.4 |
| 10 | A unit test of the cache cleanup at startup, over a temporary folder | M2.10 |

A manual scan of a fixture folder runs end to end in `integration_test/` on the Android emulator
(M2.8), and a device check runs on the iOS Simulator in macOS CI (M4.4).
