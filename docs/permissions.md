# Permissions and toggles

This document lists every permission, capability, entitlement, and exported component that Aegis
will ask for, and every toggle that turns on a feature that can affect other apps. For each it
says what it does, when Aegis asks, what the user sees, its risks, what Aegis does without it, and
the store declaration it needs. A change to any of them updates this document in the same change
(`docs/04-quality.md`, "Review checklists"), and `PRIVACY.md` when it changes what Aegis reads,
stores, or sends.

Every permission is asked for where the feature that needs it is first used, never all at once at
startup. The task that adds each one finalizes its row.

## Android

| Permission or component | What it does | When Aegis asks, and what the user sees | Risks | Without it | Store declaration | Task |
| :- | :- | :- | :- | :- | :- | :- |
| `MANAGE_EXTERNAL_STORAGE` ("All files access") | Lets scans read every file in shared storage (ADR-0018: Aegis asks for "All files access" and the full app list) | Before the first scan, Aegis explains why, then opens the system's "All files access" page, where the user turns it on | Aegis can read every file in shared storage; a bug that leaked files would expose them (ADR-0013: verdicts are made on the phone; only signature updates and Shield DNS leave it) | Scans cover the installed apps only, and each report lists what was skipped | Google Play's permission declaration form for "All files access", as an anti-virus app | M2.5, M9.2 |
| `QUERY_ALL_PACKAGES` | Lets Aegis list every installed app, to scan each one's APK and audit its access | Granted at install; the user sees nothing | Aegis knows every app on the phone, which it keeps on the phone (ADR-0013) | Not applicable: Aegis can't scan apps it can't see, so it doesn't ship without it | Google Play's declaration for `QUERY_ALL_PACKAGES` | M2.5, M9.2 |
| `INTERNET` | Downloads signature bundles, and lets the Network Shield forward DNS lookups | Granted at install | A network connection exists; Aegis sends nothing but bundle requests and forwarded DNS (ADR-0013) | No signature updates; scans use the bundle shipped in the app (M2.2) | Data safety form | M3.3, M9.2 |
| `FOREGROUND_SERVICE` and the type permission that M0.4 chooses | Keeps a scan running after the user leaves the app | Granted at install; while a scan runs, a notification shows its progress | Android shows a persistent notification during scans; some types have daily time limits (`docs/03-platforms.md`, "Android") | Scans stop when Android closes the app | Google Play's foreground-service declaration, with the type and a video if Play asks | M0.4, M2.6, M9.2 |
| `POST_NOTIFICATIONS` | Shows scan progress and findings from nightly scans | When the user first turns on nightly scans or starts a scan, through the system prompt | None beyond notifications on the lock screen, whose wording stays neutral for stalkerware (ADR-0024) | Scans still run; findings appear only in the app | None | M2.6, M3.4 |
| `REQUEST_DELETE_PACKAGES` | Lets Aegis open the system's uninstall prompt for an app the user chose to remove | Granted at install; the system prompt asks the user to confirm each removal | None: the system confirms every removal (ADR-0024: Aegis removes nothing without the user's confirmation) | The user removes the app from Android's settings, and Aegis links there | None | M2.8 |
| The Network Shield's `VpnService`, protected by `BIND_VPN_SERVICE` | Routes DNS lookups through the Shield (ADR-0016: the Network Shield blocks at DNS only) | When the user turns on the Network Shield toggle, the system asks to allow a VPN connection | See "Toggles", "Network Shield" | No Network Shield | Google Play's VPN service declaration | M5.3, M9.2 |
| The scam-alert notification listener, protected by `BIND_NOTIFICATION_LISTENER_SERVICE` | Reads incoming notifications' text to spot scams | When the user turns on the Scam alerts toggle, Aegis opens the system's notification-access page | See "Toggles", "Scam alerts from notifications" | No scam alerts; the link checker still works | Data safety form | M6.4, M9.2 |
| What WorkManager merges in | Schedules nightly scans (ADR-0021: scheduling uses WorkManager on Android and BGTaskScheduler on iOS) | Granted at install | M3.2 lists each permission and component the library adds | Not applicable | M3.2 decides | M3.2 |

Exported components: `MainActivity` (the launcher), the `VpnService`, and the notification
listener, each protected as the table says, and nothing else (the **Exported components** in
`.claude/rules/android.md`). M3.2 lists any component WorkManager adds, and whether it is
exported.

## iOS

| Capability or entitlement | What it does | When Aegis asks, and what the user sees | Risks | Without it | Store declaration | Task |
| :- | :- | :- | :- | :- | :- | :- |
| Background tasks (`BGTaskScheduler`, with its task identifiers in `Info.plist`) | Runs the nightly device check (ADR-0003: a light scan every night and a full scan on Mondays, from 01:00 local time) | Nothing to grant; the user can turn off Background App Refresh in iOS Settings | iOS decides when, and whether, the check runs | The device check runs only when the user opens the app | Described in the App Review notes | M4.5, M9.3 |
| Network Extension, packet tunnel (`ShieldTunnel`) | Routes DNS lookups through the Shield (ADR-0016) | When the user turns on the Network Shield toggle, iOS asks to add a VPN configuration | See "Toggles", "Network Shield" | No Network Shield | App Store privacy details, and the review notes | M5.4, M9.3 |
| SMS filter extension (`MessageFilter`) | Files messages from unknown senders that look like scams under junk | The user turns it on in iOS Settings, under Messages, "Unknown & Spam"; Aegis shows the steps | See "Toggles", "SMS filtering" | No SMS filtering; the link checker still works | App Store privacy details | M6.5, M9.3 |
| App Groups | Shares the blocklists and settings between the app and its extensions | Nothing to grant | None: the container is Aegis's own | The extensions can't read the blocklists | None | M5.4 |
| Camera (`NSCameraUsageDescription`), only if M6.3 reads QR codes with the camera | Reads a QR code for the link checker | The first time the user opens the QR checker, through the system prompt | The camera's picture stays on the phone and isn't saved | The user pastes the link instead | App Store privacy details | M6.3 |

Aegis on iOS gets no access to other apps' notifications, files, or list of installed apps,
because iOS offers none (`docs/03-platforms.md`, "iOS").

## Toggles

ADR-0004 (a toggle, a description, and the risks for every feature that can affect other apps)
gives each of these its own toggle, off until the user turns it on. The text below is a draft:
M5.5, M6.4, and M6.5 finalize each toggle's text with its feature, and M8.1 gathers them in
Settings. The final text lives in the app's ARB files (M1.5); this table keeps it in step.

| Toggle | Platform | When on (draft) | Risks (draft) |
| :- | :- | :- | :- |
| Network Shield | Android and iOS | Aegis checks the name of every site your apps look up, and blocks known malware, phishing, and scam sites before they load. It never sees what you send or receive. | Your phone runs one VPN at a time, so turning this on stops any other VPN, and turning that VPN on stops the Shield. Apps that use their own encrypted DNS aren't checked. If the Shield fails, sites still load, unchecked, and Aegis tells you. |
| Scam alerts from notifications | Android | Aegis reads the text of notifications as they arrive and warns you when one looks like a scam. Nothing leaves your phone. | Aegis can read every app's notifications, including private messages. Checking them uses a little battery. |
| SMS filtering | iOS | Messages from senders who aren't in your contacts are checked, and ones that look like scams go to the Junk list. You turn this on in Settings, under Messages, Unknown & Spam. | Aegis sees messages from unknown senders only. A real message can land in Junk, so check it now and then. |

## What Aegis never asks for

- **An accessibility service** (ADR-0017: Aegis uses no accessibility service).
- **Device administration,** which would let Aegis lock or wipe the phone.
- **A certificate authority installed on the phone,** which decrypting traffic would need
  (ADR-0016).
- **Permission to read SMS** on Android; scam alerts use notifications instead.
- **Location, contacts, the microphone, or the advertising ID.**
- **Exact alarms** (`SCHEDULE_EXACT_ALARM` or `USE_EXACT_ALARM`); scans start at or soon after
  01:00 instead (ADR-0003).
