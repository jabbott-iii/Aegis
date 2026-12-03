# Subsystem: `android`

The Kotlin code in Flutter's Android host app, in
`android/app/src/main/kotlin/dev/jabbott/aegis/`, will do what only the Android runtime can do. It
lists the installed apps, opens shared storage to scans, keeps a scan running in a foreground
service, schedules the nightly scans, and runs the Network Shield's `VpnService`. It also listens
to notifications for scam alerts, collects device facts, and handles the review prompt, the
share sheet, and PDF drawing. It will guarantee three things:

- Kotlin decides no verdict.
- Nothing is uninstalled or deleted without the user's confirmation.
- When the Network Shield stops, the phone's DNS keeps working.

These records shaped it:

- ADR-0010: Rust owns detection and data, Dart owns the screens, and Kotlin and Swift own the OS.
- ADR-0018: on Android, Aegis asks for "All files access" and the full app list.
- ADR-0021: scheduling uses WorkManager on Android.
- ADR-0003: a light scan every night and a full scan on Mondays, from 01:00 local time.
- ADR-0016: the Network Shield blocks at DNS only, with no certificate and no decryption.
- ADR-0017: Aegis uses no accessibility service.
- ADR-0024: Aegis removes nothing without the user's confirmation.
- ADR-0026: Aegis keeps its data out of cloud backups and device-to-device transfers.

The app ID is `dev.jabbott.aegis`, with minSdk 30, targetSdk 36, and compileSdk 37 (ADR-0012).

## Why this design

Most of Android's protection-related APIs exist only in Kotlin or Java: the package manager,
storage permissions, foreground services, WorkManager, `VpnService`, and notification listeners.
Kotlin therefore stays a thin layer that calls those APIs and hands their results on, as bytes,
strings, and plain records. Rust parses and judges everything (ADR-0010), so the hostile input a
scanner reads never meets Kotlin code.

The layer follows `.claude/rules/kotlin.md` and `android.md`:

- no coroutines, which would need `kotlinx-coroutines`;
- no dependency-injection library;
- no logging in shipped code;
- no Kotlin unit tests: Kotlin is tested through Dart's `integration_test/` on the API 30 and
  API 37 emulators.

The cost: every feature crosses a method channel, the channel code is tested only on an emulator,
and some flows need a person, such as granting "All files access".

## Method channels

Dart will reach Kotlin through method channels named `dev.jabbott.aegis/<area>`, one per section
below. Each task settles its channel's methods. Every method returns plain values or a stable
error code, which Dart maps to text. No exception text crosses the channel (the **Errors** in
`.claude/rules/kotlin.md`).

The open question is how background work reaches Rust. The spike in M0.4 decides between two
ways for the scan service and the nightly job:

- **A Flutter engine that the service keeps running.** The scan then calls Rust through the
  bridge, as it does in the foreground.
- **A Java Native Interface (JNI) entry point into Rust,** called by Kotlin directly. This needs
  a decision record of its own, because `.claude/rules/rust.md` forbids `unsafe` outside the
  bridge's generated code.

## The app list

The app list (M2.5) will read every installed app through `PackageManager.getInstalledPackages`.
Aegis declares `QUERY_ALL_PACKAGES`, which Google Play reviews (ADR-0018). For each app, Kotlin
passes on:

- the package name, version code and version name, and label;
- the installer package, from `getInstallSourceInfo`;
- the first-install and last-update times;
- the paths of the app's APKs, `sourceDir` and `splitSourceDirs`, which the scan reads
  (`docs/specs/scan.md`);
- the requested and granted permissions;
- whether it's a system app.

The light scan checks only the apps installed or updated since the last scan
(`docs/specs/scan.md`, "The light scan's hiding spots"); the full scan checks them all.

## Storage access

Since Android 11, an app sees other apps' files in shared storage only with
`MANAGE_EXTERNAL_STORAGE`, which Android calls "All files access" (ADR-0018). The flow (M2.5):

1. Kotlin checks `Environment.isExternalStorageManager()`.
2. If access is missing, Dart explains why Aegis needs it and what happens without it. Only then
   does Kotlin open `Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION` for Aegis's
   package.
3. When the user returns, Kotlin reads the state again. It reads it again every time the app
   resumes, because the user can take access away at any time.

With access, Kotlin passes the scan the root paths of every mounted volume from
`StorageManager.getStorageVolumes()`, and Rust walks them with `std::fs`. Without it, scans
cover the installed apps only, and each report lists shared storage as skipped.

Even with access, `Android/data/`, `Android/obb/`, and other apps' private storage stay out of
reach. Reading them is a non-goal (ADR-0018).

### Package files

For the light scan, Kotlin also queries `MediaStore.Files` for package files anywhere in shared
storage:

- files whose MIME type is `application/vnd.android.package-archive`;
- files whose names end in `.apk`, `.apks`, `.xapk`, or `.apkm`, since their MIME type may be
  unset.

The media store skips folders that hold a `.nomedia` file, so the light scan also walks its
hiding spots directly (`docs/specs/scan.md`, "The light scan's hiding spots").

## The scan service

A scan will run in a foreground service (M2.6), so Android doesn't stop it when the user leaves
the app or the screen turns off.

- **Service type:** Android 14 and later require a foreground-service type, and Android 15 caps
  how long a `dataSync` service may run each day. The spike in M0.4 chooses between `dataSync`
  and `specialUse`, which needs a Google Play declaration, and records the limits it measured.
  It also checks whether a long scan with the screen off needs a partial wake lock, which would
  add the `WAKE_LOCK` permission.
- **Notification:** while the service runs, it shows an ongoing notification with the scan's
  progress and a **Cancel** action. Updates are rate-limited, at a rate M2.6 sets.
- **Progress:** progress comes from Rust's progress callbacks (`docs/specs/bridge.md`, "Progress
  streams").
- **Cancel:** **Cancel**, in the notification or on the Scan screen, sets the scan's cancel flag.
  The scan stops between files and files its report as canceled.
- **One at a time:** a request to start a scan while one is running gets the error code `busy`.
- **Starting from the background:** Android limits starting a foreground service from the
  background. The nightly job uses WorkManager's own way to run as a foreground service, and
  M0.4 confirms that it works on Android 11 to 17.

## Nightly scheduling

Scheduled scans (M3.2) will follow ADR-0003 and ADR-0021:

1. **Compute the next due time.** Kotlin finds the next 01:00 in the device's time zone with
   `java.time` (`ZonedDateTime` and `ZoneId.systemDefault()`), and whether it falls on a Monday.
   It passes both to Rust's schedule rules (`docs/specs/core.md`, "The schedule rules"). Rust
   decides the scan's kind, whether a missed full scan is owed, and later, whether the run was
   late.
2. **Enqueue the job.** Kotlin enqueues a `OneTimeWorkRequest` under the unique name
   `nightly-scan`, with the `REPLACE` policy, an initial delay until the due time, and the
   constraint `setRequiresBatteryNotLow(true)`. Only one job is ever pending. Periodic work
   isn't used, because its start time drifts.
3. **Run.** When the job runs, it updates the signature bundle first if the phone is online
   (M3.3). It then scans with whatever bundle is installed, and the report records its due time,
   its start time, and that the schedule started it.
4. **Enqueue the next.** After every run, canceled or not, the job enqueues the next one.

WorkManager keeps the job across reboots on its own. A change of time zone or of the clock would
leave the delay pointing at the wrong local time, so a broadcast receiver for
`ACTION_TIMEZONE_CHANGED` and `ACTION_TIME_CHANGED` enqueues the job again. The receiver is
declared with `android:exported="false"`, and M3.2 confirms that Android delivers these system
broadcasts to it. The app also enqueues the job again each time it starts.

Doze runs background work only in its maintenance windows, so a scan can start after 01:00. The
spike in M0.4 measures how late, and the report marks a late run.

When a scheduled scan finds something, Kotlin posts a notification (M3.4), which needs the
`POST_NOTIFICATIONS` permission on Android 13 and later. The text is neutral for stalkerware
(ADR-0024).

## The VPN service

The Network Shield (M5.3, after the spike in M5.1) will run in `ShieldVpnService`, a `VpnService`
protected by `BIND_VPN_SERVICE`.

1. **Turning it on:** the user turns on the Network Shield's toggle (`docs/specs/app.md`,
   "Toggles"). Kotlin calls `VpnService.prepare`, which shows Android's VPN consent dialog the
   first time. If the user declines, the toggle returns to off.
2. **DNS-only routing:** the `VpnService.Builder` sets one private address inside the tunnel's
   range as the DNS server, and routes only that address into the tunnel. Other traffic never
   enters it (ADR-0016).
3. **The packet loop:** Kotlin hands the tunnel's file descriptor to Rust, which reads each DNS
   query and decides it (`docs/specs/shield.md`). It answers blocked names itself, and forwards
   the rest through a socket that `VpnService.protect` keeps out of the tunnel. M5.1 decides
   which resolver receives forwarded queries, starting from the network's own DNS servers in
   `LinkProperties`.
4. **Per-app attribution:** for the blocked-domain log (M5.5), Kotlin maps each blocked query's
   source port to an app with `ConnectivityManager.getConnectionOwnerUid`, which Android allows
   the active VPN app to call.
5. **Failing open:** if the Rust loop stops or reports an error, the service closes the VPN, so
   the phone's DNS returns to normal, and posts a notification saying that the Network Shield
   stopped (`docs/specs/shield.md`, "Failing open"). It never leaves a tunnel that swallows
   queries.
6. **Another VPN:** Android runs one VPN at a time. When another VPN app takes over, Android
   calls `onRevoke`; the service stops, and the toggle reads off.

The spike in M5.1 also checks two things that the toggle's **Risks** text must cover:

- whether Android's "Private DNS" setting sends lookups around the Shield;
- what happens when the user sets Aegis as an always-on VPN that blocks connections without it,
  where closing the VPN would cut the network instead of failing open.

## The notification listener

Scam alerts (M6.4) will come from `ScamNotificationListener`, a `NotificationListenerService`
protected by `BIND_NOTIFICATION_LISTENER_SERVICE`. Aegis uses no accessibility service, so it
sees only what notifications show (ADR-0017).

- **Turning it on:** the component is disabled until the user turns on the scam alerts toggle.
  Turning the toggle on enables the component with `PackageManager.setComponentEnabledSetting`,
  then opens Android's notification-access settings page for it; the user grants access there.
  Turning the toggle off disables the component again, so Android stops sending it
  notifications.
- **What it reads:** for each posted notification that is a message (`CATEGORY_MESSAGE` or
  `MessagingStyle`), it reads the title and text and sends them to Rust's scam rules
  (`docs/specs/content.md`, "Scam messages"). M6.4 settles which notifications count as
  messages.
- **What it keeps:** nothing but findings. A finding records the app, the time, the rule, and the
  link or phrase that matched, never the whole message.
- **Alerts:** a match posts a notification that names the app the message came in, with neutral
  wording.

## Device facts

The Device audit (M4.2) will read facts that Android shows any app, and pass them to Rust's audit
rules (`docs/specs/audit.md`, "Device facts"). Kotlin judges none of them.

| Fact | Where Android gives it |
| :- | :- |
| A screen lock is set | `KeyguardManager.isDeviceSecure()` |
| Android version and security patch level | `Build.VERSION.SDK_INT`, `RELEASE`, and `SECURITY_PATCH` |
| Developer options and USB debugging | `Settings.Global.DEVELOPMENT_SETTINGS_ENABLED` and `ADB_ENABLED` |
| User-installed certificate authorities | Aliases that start with `user:` in the `AndroidCAStore` key store |
| Apps with accessibility access | `Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES` |
| Apps with notification access | The enabled notification listeners |
| Device admin apps | `DevicePolicyManager.getActiveAdmins()` |
| Risky permission grants | The granted permissions in the app list |

Where Android doesn't show a fact to an ordinary app, such as which apps may draw over others,
M4.2 records that, and the audit says that it couldn't check it. M7.2 uses the same facts to
find AI apps that can read the screen or notifications.

## Review, share, and PDF

- **Review prompt** (M8.2, ADR-0022): Google Play's In-App Review library, once the register in
  `docs/02-dependency-policy.md` approves it. Kotlin calls `requestReviewFlow` and then
  `launchReviewFlow` from `MainActivity`; the result never says whether a prompt appeared. If the
  register refuses the library, the **Rate** button is the only way to rate, and M8.2 records
  that.
- **Rate** (M8.2): an `ACTION_VIEW` intent for `market://details?id=dev.jabbott.aegis`, falling
  back to `https://play.google.com/store/apps/details?id=dev.jabbott.aegis` when no store app
  handles it.
- **Share** (M8.2, M2.10): an `ACTION_SEND` intent wrapped in `Intent.createChooser`, with text
  for the store listing and a file for an export. Files leave through a `FileProvider` that isn't
  exported and grants temporary read access. M2.10 decides, under the register, between AndroidX's
  `FileProvider`, which Flutter's embedding already brings in, and a provider of Aegis's own.
- **PDF** (M2.10, ADR-0020): `android.graphics.pdf.PdfDocument`. Dart sends a document of
  headings, paragraphs, and tables, and Kotlin lays out the text with `StaticLayout` on each
  page's `Canvas`. The page size and margins are set in M2.10 and match the iOS renderer. The
  file goes to the app's cache folder.
- **Uninstall** (M2.8, ADR-0024): `PackageInstaller.uninstall`, which needs
  `REQUEST_DELETE_PACKAGES` and makes Android show its own confirmation. Kotlin starts it only
  after the user taps **Uninstall** on a finding.

## Backups

Aegis's data never leaves the phone in a backup (ADR-0026). Reports hold file paths, app names,
and the Shield's blocked names, and Android's Auto Backup would otherwise copy them to the user's
Google Drive. When M2.7 creates the database, the manifest gets two settings:

- `android:allowBackup="false"`, which stops cloud backup and device-to-device transfer on
  Android 11;
- `android:dataExtractionRules`, pointing to rules that exclude every domain from both
  `cloud-backup` and `device-transfer`. Android 12 and later read these rules for apps that target
  Android 12 or later, and there `allowBackup="false"` alone doesn't stop device transfer.

## Exported components

The app will export three components and nothing else:

- `MainActivity`, the launcher (M1.1);
- `ShieldVpnService`, behind `BIND_VPN_SERVICE` (M5.3);
- `ScamNotificationListener`, behind `BIND_NOTIFICATION_LISTENER_SERVICE` (M6.4).

`docs/permissions.md` lists each one, with every permission the manifest asks for.

## Invariants

1. Kotlin decides no verdict and parses no file, APK, packet, or message text; it hands them to
   Rust.
2. Nothing is uninstalled or deleted until the user confirms it, and uninstalling always shows
   Android's own prompt.
3. While a scan runs, its foreground notification with **Cancel** is showing, and at most one
   scan runs at a time.
4. At most one nightly job is pending. After any run, change of time zone or clock, or app start,
   its due time is the next 01:00 local time.
5. The Network Shield's tunnel routes only its DNS address. When the Shield stops or fails, the
   VPN closes, lookups work, and a notification says so.
6. While the scam alerts toggle is off, the notification listener is disabled and receives
   nothing. It never stores a whole message.
7. Shipped code makes no `Log` call.
8. Without "All files access", a scan still checks the installed apps, and its report lists what
   it skipped.
9. The manifest exports only the three components above.
10. The manifest turns off backup, and its data extraction rules exclude every domain from cloud
    backup and device transfer.

## Tests

Kotlin will be tested through Dart, as the **Test layout** in `.claude/rules/android.md` says:
`integration_test/` runs Dart → channel → Kotlin on the API 30 and API 37 emulators. A test scans
only a fixture folder it creates, never the tester's own files.

| Invariant or behavior | Test | Task |
| :- | :- | :- |
| The app list | An integration test that installs a benign test APK built from source and finds it, with its APK paths | M2.5 |
| 8 | An integration test without "All files access" that checks the report's skipped list; granting access is a manual check in the task's `Verify` | M2.5 |
| 1, 3 | An integration test that scans a fixture folder through the service, cancels a second run, and checks the reports' outcomes | M2.6 |
| 4 | Unit tests of the next-due-time computation in Rust (`docs/specs/core.md`), and an integration check of the pending job's delay; M3.2 decides how to read it, because WorkManager's test library needs approval in the register | M3.2 |
| 4, across real nights | Seven nights on a real Android phone: six light scans and a full scan on Monday, each started at or after 01:00. A Developer Device Platform run lasts at most 3 h, so the owner decides where this runs when M3.2 starts (ADR-0027) | M3.2 |
| 5 | An integration test that turns the Shield on and checks that a blocked test domain gets the blocked answer; then it stops the Rust loop through a test hook and checks that lookups still work and the notification appears. Accepting the VPN consent dialog is manual if the test can't do it | M5.3 |
| 6 | An integration test that posts a message notification with a fixture scam text and finds the finding, then turns the toggle off and checks that the component is disabled | M6.4 |
| Device facts | An integration test that changes settings with `adb shell settings put` on the emulator and checks the facts Kotlin reports | M4.2 |
| PDF | An integration test that renders a fixture document and checks that the file starts with `%PDF-` and has the expected page count | M2.10 |
| 2 | Widget tests in `docs/specs/app.md` cover the confirmation; the system prompt is a manual check | M2.8 |
| 7, 9 | A check of the release build's manifest and of the code for `android.util.Log` | M9.2 |
| 10 | A check of the merged manifest's backup settings and of the extraction rules file | M2.7, M9.2 |
| Review, Rate, Share | Manual checks on the emulator with Google Play installed, written in the task's `Verify` | M8.2 |
