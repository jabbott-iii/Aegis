# Subsystem: `ios`

The Swift code in Flutter's `Runner` app (`ios/Runner/`) and two app extensions,
`ios/ShieldTunnel/` and `ios/MessageFilter/`, will do what only iOS can do. That covers the
nightly device check, the Network Shield's packet tunnel, SMS filtering, device facts, the review
prompt, the share sheet, and PDF drawing. It will guarantee four things:

- The iOS app never claims to scan for viruses or malware.
- Swift decides no verdict.
- The extensions send nothing off the phone except the DNS lookups the Network Shield forwards.
- When the Network Shield fails, the phone's DNS keeps working.

These records shaped it:

- ADR-0002: iOS makes no malware-scanning claim, and Android does the scans.
- ADR-0010: Rust owns detection and data, Dart owns the screens, and Kotlin and Swift own the OS.
- ADR-0013: verdicts are made on the phone, and only signature updates and Shield DNS leave it.
- ADR-0016: the Network Shield blocks at DNS only, with no certificate and no decryption.
- ADR-0021: scheduling uses BGTaskScheduler on iOS.
- ADR-0005: Android and iOS ship together, and iOS builds run on macOS CI.
- ADR-0026: Aegis keeps its data out of cloud backups and device-to-device transfers.

The bundle identifier is `dev.jabbott.aegis`, for iOS 15 and later (ADR-0012).

## Why this design

iOS gives an app far less reach than Android does, so the iOS side is small, and much of this spec
is about what it can't do. Swift calls only the APIs that Flutter can't reach and hands their
results to Rust. Rust judges them, as on Android (ADR-0010).

The extensions run as separate processes, with tight memory limits and no Flutter engine. They
therefore can't use the bridge, which serves Dart (ADR-0011: Dart calls Rust through
`flutter_rust_bridge`). Swift in an extension must call Rust through a C interface of
`extern "C"` functions. That interface is `unsafe` code, which `.claude/rules/rust.md` allows only
with a decision record of its own. The spike in M5.1 proposes that record for both extensions.

The same question arises for the nightly device check in the main app, which iOS may start while
no Flutter engine is running. M4.5 decides between starting a Flutter engine in the background
and the C interface. It uses the answers from M0.4, on Android, and from M5.1.

The design gives up two things:

- The iOS app protects less than the Android app, and says so (ADR-0002).
- Every check that needs an iPhone runs on the Developer Device Platform iPhone that M0.3 picks,
  because this repository's Linux machine has no Xcode, and macOS CI has only the Simulator
  (ADR-0005; ADR-0027: budgets and real-device checks use documentation, emulators, and Developer
  Device Platform). A check that can't run there waits on a real iPhone that the owner chooses.

## What iOS allows

| Aegis wants to | What iOS allows | What Aegis does |
| :- | :- | :- |
| Scan the file system and other apps | Nothing outside the app's own container and files the user picks; App Review Guideline 2.3.1 bans marketing an iOS app as a virus or malware scanner | No malware scans on iOS (ADR-0002) |
| List installed apps | No API for it | No app checks on iOS; AI threat checks there cover links and text (M7.4) |
| Run at 01:00 | `BGTaskScheduler` runs a task no earlier than a requested date, at a time iOS chooses, and not at all when Background App Refresh is off for the app | A device check requested for no earlier than 01:00, with late runs marked (ADR-0003) |
| Filter every app's DNS lookups | A packet-tunnel provider in a Network Extension, one VPN at a time | The `ShieldTunnel` extension, DNS only (ADR-0016) |
| Check text messages | A message filter extension sees SMS and MMS from senders not in the user's contacts | The `MessageFilter` extension (M6.5) |
| Read device settings | Whether a passcode is set, through LocalAuthentication, and the iOS version | The facts in "Device facts" (M4.3) |

## Method channels

Dart will reach Swift through method channels named `dev.jabbott.aegis/<area>`, as on Android, so
`lib/platform/` serves both platforms through one interface per area. Every method returns plain
values or a stable error code, which Dart maps to text.

## The nightly device check

On iOS, the nightly job is a device check (M4.5), following ADR-0003 and ADR-0021:

1. **Registration:** `Info.plist` lists the task identifier `dev.jabbott.aegis.device-check` under
   `BGTaskSchedulerPermittedIdentifiers`, and the app registers its handler at launch.
2. **The request:** Swift computes the next 01:00 in the phone's time zone with `Calendar.current`
   and submits a `BGProcessingTaskRequest` with that moment as `earliestBeginDate`. It passes the
   due time to Rust's schedule rules (`docs/specs/core.md`, "The schedule rules"). Only one
   request is pending at a time.
3. **The run:** when iOS runs the task, it refreshes the signature bundle if the phone is online
   (M3.3), collects the device facts, and asks Rust's audit rules for findings. It then files a
   device-check report with its due and start times, so Rust can mark it late, and submits the
   next request.
4. **Running out of time:** if iOS calls the task's expiration handler, the check stops, files its
   report as interrupted, and submits the next request.
5. **When it can't run:** if `UIApplication.backgroundRefreshStatus` shows that Background App
   Refresh is off for Aegis, the check can't run on its own. Home says so, and the user can still
   run it by hand.

M4.5 also measures, on a real iPhone over several nights, whether an app-refresh request would
start closer to 01:00 than a processing request. A Developer Device Platform run lasts at most
1 h, so the owner decides where this runs when M4.5 starts (ADR-0027).

## The ShieldTunnel extension

The Network Shield on iOS (M5.4, after the spike in M5.1) will run in `ShieldTunnel`, an
`NEPacketTunnelProvider` subclass with the Network Extensions capability for packet tunnels.

1. **Turning it on:** the user turns on the Network Shield's toggle (`docs/specs/app.md`,
   "Toggles"). The app saves a `NETunnelProviderManager` configuration, and iOS asks the user to
   allow adding a VPN configuration. If the user declines, the toggle returns to off.
2. **DNS-only routing:** the tunnel's `NEPacketTunnelNetworkSettings` set one private address as
   the DNS server, with `matchDomains` set to `[""]` so every lookup goes to it, and route only
   that address into the tunnel. Other traffic never enters it (ADR-0016).
3. **The packet loop:** the provider reads packets with `packetFlow.readPackets` and hands each
   DNS query to Rust (`docs/specs/shield.md`). It writes Rust's answers back with
   `packetFlow.writePackets`. Queries that aren't blocked go out through a connection the
   provider opens, which doesn't pass through its own tunnel. M5.1 decides which resolver
   receives them.
4. **The blocklist:** the main app writes the current bundle's domain list into the App Group
   container `group.dev.jabbott.aegis`, which the app shares with its extensions. The extension
   only reads it. Its format must fit the extension's memory, which iOS caps for Network
   Extension processes; the budget is in `docs/00-overview.md`, "Budgets".
5. **The log:** the extension adds each blocked lookup to a log in the App Group container, which
   the app reads for the blocked-domain log (M5.5). iOS doesn't tell a packet tunnel which app
   sent a lookup, so the iOS log has no app column.
6. **Failing open:** if Rust reports an error or the loop stops, the provider calls
   `cancelTunnelWithError`. iOS then removes the tunnel and DNS works as before
   (`docs/specs/shield.md`, "Failing open"). If the user allowed notifications, the extension
   posts a local one saying that the Network Shield stopped.
7. **Another VPN:** iOS runs one VPN at a time. When another VPN connects, the Shield
   disconnects, and the toggle reads off, from the configuration's `NEVPNStatus`.

M5.4 decides whether the Shield reconnects on its own after a restart through on-demand rules,
and the toggle's **Risks** text says what it chose. The spike in M5.1 confirms whether the
Simulator can run a packet-tunnel provider. If it can't, every check of the running tunnel needs
an iPhone: the Developer Device Platform iPhone if M1.6 finds that the app keeps its entitlement
and app group there, or else a real iPhone that the owner chooses (ADR-0027).

## The MessageFilter extension

SMS filtering on iOS (M6.5) will run in `MessageFilter`, an `ILMessageFilterExtension` with a
query handler.

1. **What iOS sends it:** for each SMS or MMS from a sender who isn't in the user's contacts, iOS
   gives the extension the sender and the message body.
2. **The decision:** the extension runs Rust's scam rules on the phone
   (`docs/specs/content.md`, "Scam messages"), and answers with an `ILMessageFilterAction`, such
   as junk or allow.
3. **No network:** the extension's `Info.plist` has no `ILMessageFilterExtensionNetworkURL`, so
   iOS never sends a message to a server on Aegis's behalf (ADR-0013).
4. **No record:** Apple documents that iOS keeps a message filter from writing to shared
   containers, so filtered messages leave no record in Aegis's reports. M6.5 confirms whether the
   extension can read the bundle's rules from the App Group container, or needs them built in.
5. **Turning it on:** the user chooses Aegis as the SMS filter in iOS Settings, under Messages.
   The app can't change that setting for them, so its SMS filtering row (`docs/specs/app.md`,
   "Toggles") gives the steps instead of a switch. M6.5 confirms whether the app can tell that
   the filter is on. If it can't, the row says that iOS Settings shows it.
6. **Time:** iOS expects a quick answer, so the rules must run within the time M6.5 measures on
   the Developer Device Platform iPhone, by calling the query handler from `RunnerTests`.

## Device facts

The Device audit on iOS (M4.3) will read what iOS shows an app, and pass it to Rust's audit rules
(`docs/specs/audit.md`, "Device facts"):

| Fact | Where iOS gives it |
| :- | :- |
| A passcode is set | `LAContext().canEvaluatePolicy(.deviceOwnerAuthentication, error:)` |
| Face ID or Touch ID is enrolled | The same call with `.deviceOwnerAuthenticationWithBiometrics` |
| The iOS version | `ProcessInfo.processInfo.operatingSystemVersion` |

Rust compares the version with the latest one in the signature bundle (`docs/specs/intel.md`).
iOS shows apps no public setting for developer mode, VPN profiles, or installed configuration
profiles, so the audit says what it couldn't check. M4.3 decides whether any sign of a
jailbroken phone is reliable enough to report. Verdicts must be deterministic (ADR-0015: rules
decide, never a language model or a score alone).

## Review, share, and PDF

- **Review prompt** (M8.2, ADR-0022): StoreKit's review request. That's
  `AppStore.requestReview(in:)` on iOS 16 and later, and
  `SKStoreReviewController.requestReview(in:)` on iOS 15, for the active window scene. iOS shows
  the prompt at most three times in 365 days, and decides for itself whether to show it at all.
- **Rate** (M8.2): `UIApplication.shared.open` with
  `https://apps.apple.com/app/id<App Store ID>?action=write-review`. App Store Connect assigns the
  ID (M9.3).
- **Share** (M8.2, M2.10): a `UIActivityViewController` with the store listing's text and link,
  or an export's file URL. On iPad, its popover is anchored to the button that opened it.
- **PDF** (M2.10, ADR-0020: CSV is written in Rust, and PDF is drawn by each platform's own API):
  `UIGraphicsPDFRenderer` draws the document of headings, paragraphs, and tables that Dart
  sends, laying out text with attributed strings. The page size and margins match the Android
  renderer (M2.10). On iOS, exports are of device-check reports.

## Backups

Aegis's data never leaves the phone in a backup (ADR-0026). iOS includes an app's container and
its App Group containers in iCloud Backup and computer backups, except the `Caches` and `tmp`
folders and anything marked excluded. So Swift sets `URLResourceValues.isExcludedFromBackup` on
each folder that holds Aegis's data:

- the store's folder, with the database (M2.7);
- the folder of downloaded signature bundles (M3.3);
- the App Group container's blocklist and the `ShieldTunnel` log (M5.4).

Export copies go to the `Caches` folder, which iOS never backs up.

## Invariants

1. No screen, string, store listing, or review note of the iOS app claims to scan for viruses or
   malware.
2. Swift decides no verdict, and passes message text, packets, and facts to Rust without judging
   them.
3. At most one device-check request is pending, and its earliest start is the next 01:00 local
   time.
4. `ShieldTunnel` routes only its DNS address. When it fails, the tunnel is canceled, and lookups
   work.
5. `ShieldTunnel` stays within the memory budget in `docs/00-overview.md`.
6. `MessageFilter` declares no network URL, sends nothing anywhere, and stores no message.
7. Only the main app writes the blocklist in the App Group container. `ShieldTunnel` writes only
   its blocked-lookup log there, and `MessageFilter` writes nothing.
8. Every folder that holds Aegis's data is excluded from backup.

## Tests

Swift will be tested as the **Test layout** in `.claude/rules/swift.md` says: through Dart's
`integration_test/` on the iOS Simulator in macOS CI, with `RunnerTests` for the extensions, and
by manual checks on an iPhone where a task's `Verify` says so.

| Invariant or behavior | Test | Task |
| :- | :- | :- |
| 1 | The banned-word widget test in `docs/specs/app.md`, run with `TargetPlatform.iOS`, and a review of the store text and review notes | M1.4, M9.3 |
| 2 | Code review of each channel and extension, plus Rust's own tests of every rule Swift calls | M4.3, M5.4, M6.5 |
| 3 | A `RunnerTests` unit test of the next-01:00 computation across time zones and daylight saving changes. The Simulator can't run background tasks, so a real run is a manual check on an iPhone | M4.5 |
| 4 | `RunnerTests` of the tunnel settings the provider builds; a running tunnel that blocks a test domain and fails open is checked on an iPhone | M5.4 |
| 5 | The extension's memory measured on the Developer Device Platform iPhone if the extension runs there (M1.6), or else on a real iPhone that the owner chooses (ADR-0027) | M5.4, M9.4 |
| 6 | A check of the extension's `Info.plist` in CI, and `RunnerTests` of the query handler with fixture messages; a real SMS from an unknown number is a manual check | M6.5 |
| 7 | Code review, and a `RunnerTests` test that both extensions open the blocklist read-only and that `ShieldTunnel` writes only its log | M5.4, M6.5 |
| 8 | A `RunnerTests` test that reads back `isExcludedFromBackup` on each folder in "Backups" | M2.7, M3.3, M5.4 |
| Device facts | A `RunnerTests` test on the Simulator, where no passcode is set | M4.3 |
| PDF | A `RunnerTests` test that renders a fixture document and checks that the file starts with `%PDF-` and has the expected page count | M2.10 |
| Review, Rate, Share | A test on the Developer Device Platform iPhone that taps both buttons, whose screenshots the owner reviews, written in the task's `Verify` | M8.2, M9.3 |
