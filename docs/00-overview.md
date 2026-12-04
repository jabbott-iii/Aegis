# 00 — Overview

## Purpose

Aegis is a security app for Android and iOS phones. It protects ordinary phone users against
traditional threats, such as malware, stalkerware, phishing, and scams, and against AI-era threats,
such as fake AI-assistant apps, apps that pair AI with screen access, and prompt injection hidden
in text. Every verdict is made on the phone (ADR-0013: verdicts are made on the phone, and only
signature updates and Shield DNS leave it).

One rule shapes the rest: **honest claims**. Aegis states only what its platform lets it do and
what has been checked on a real device. On iOS that means no claim to scan for malware at all
(ADR-0002: iOS makes no malware-scanning claim; Android does the scans), and on both platforms it
means saying what each scan skipped and why.

## Goals

1. On Android, a full scan inspects every installed app and every file in shared storage that "All
   files access" reaches, and its report lists what it skipped and why (ADR-0018: Aegis asks for
   "All files access" and the full app list).
2. On Android, a light scan inspects the common hiding spots that `docs/specs/scan.md` lists, "The
   light scan's hiding spots", and finishes within its budget below.
3. On Android, a light scan falls due every night at 01:00 local time and a full scan every
   Monday at 01:00 in its place. Each starts at or soon after 01:00, a late start is marked in its
   report, and either scan can be run by hand at any time (ADR-0003: a light scan every night and a
   full scan on Mondays, from 01:00 local time).
4. Every scan and every device check files a report under its year and month, so the user can look
   back through old reports. On Android, a filter separates light scans from full scans.
5. The user can export any report, or a month of reports, as a CSV or PDF file and share it
   (ADR-0020: CSV is written in Rust; PDF is drawn by each platform's own PDF API).
6. Every feature that can affect other apps has a toggle, off until the user turns it on, with a
   short description of what it does when on and its risks (ADR-0004).
7. On both platforms, the Device audit, the Network Shield, the Scam and phishing checks, and the
   AI threat checks work within what `docs/03-platforms.md` says each platform allows.
8. The app asks for a rating once, the first time it opens at least 7 days after its first launch,
   and Settings has a **Rate** button and a **Share** button that shares the store listing
   (ADR-0022).
9. On iOS, a nightly device check refreshes the blocklists and runs the device checks again, and
   files its report like a scan's.
10. Aegis 1.0 ships on Google Play and the App Store together (ADR-0005: ship Android and iOS
    together, building iOS on macOS CI).

## Non-goals

- Scanning for malware on iOS, or saying that the iOS app does (ADR-0002).
- Intercepting or decrypting network traffic, or installing a certificate authority (ADR-0016:
  the Network Shield blocks at DNS only).
- Sending files, hashes, app lists, domains, or reports off the phone for a cloud verdict
  (ADR-0013).
- Letting a language model, or a machine-learning score alone, decide a verdict (ADR-0015:
  verdicts are deterministic).
- Using Android's accessibility API (ADR-0017: Aegis uses no accessibility service).
- Reading `Android/data/`, `Android/obb/`, or other apps' private storage (ADR-0018).
- Deleting, uninstalling, or quarantining anything without the user's confirmation (ADR-0024:
  Aegis removes nothing without the user's confirmation).

## Budgets

The owner approved these targets on 2026-12-01. On 2026-12-02 the owner chose how they are
checked (ADR-0027): with documentation and emulators wherever those can show the result, and
where only a real phone can, on physical phones in Google Cloud's Developer Device Platform, a
service that runs tests on phones in Google's data centers. On 2026-12-04 the owner picked those
phones in M0.3: a Google Pixel 8a and an iPhone SE (3rd generation) (`docs/04-quality.md`,
"Device matrix"). `docs/04-quality.md` ("Performance budgets") says how each budget is checked,
and M9.4 measures them all before 1.0.

| Budget | Target |
| :- | :- |
| Light scan time | ≤ 2 min on the Device Platform Android phone (M0.3) |
| Light scan battery | ≤ 0.5% of a full charge per scan on the Device Platform Android phone (M0.3) |
| Full scan time | ≤ 45 min for 100,000 files and 150 installed apps on the Device Platform Android phone (M0.3) |
| Full scan battery | ≤ 5% of a full charge per scan on the Device Platform Android phone (M0.3) |
| Scan memory | ≤ 150 MB peak for the whole app during a scan on the Device Platform Android phone (M0.3) |
| Network Shield extension memory on iOS | ≤ 40 MB peak, under iOS's limit for Network Extension processes, on the Device Platform iPhone (M0.3) |
| Network Shield lookup delay | ≤ 20 ms added at the 95th percentile on each Device Platform phone (M0.3) |
| Cold start | ≤ 1.5 s to the first frame on each Device Platform phone (M0.3) |
| Download size | ≤ 40 MB for each platform's store download, measured from the store's reported size |

## Assumptions

Revisit these if any turns out to be wrong.

- Aegis is a paid app, sold for a one-time fee, because its license follows Denarii Dolor's paid
  license (ADR-0008: the license and privacy policy follow Denarii Dolor's).
- Google Play approves "All files access" and `QUERY_ALL_PACKAGES` for Aegis as an anti-virus app
  (ADR-0018). M9.2 files the declarations.
- Apple approves the iOS app when its listing, screens, and review notes make no scanning claim
  (ADR-0002). M9.3 submits it.
- Threat-intelligence feeds exist whose licenses allow redistribution in a paid app, such as
  abuse.ch's feeds. The spike in M0.5 checks their terms.
- GitHub's macOS runners can build Aegis for iOS and run its Simulator tests (ADR-0005). M1.3
  confirms it.
- The owner has a Google Play developer account and an Apple Developer Program membership for
  publishing.
- Google Cloud's Developer Device Platform, in preview on 2026-12-02, offers a mid-range Android
  phone and an iPhone that Aegis's tests can run on, at a price the owner accepts after April 30,
  2027 (ADR-0027: budgets and real-device checks use documentation, emulators, and Developer
  Device Platform). M0.3 picked the phones, and M1.6 runs the first tests there.

## Scope estimate

Sizes are for one developer: **S** is a few days, **M** is one to two weeks, **L** is three to six
weeks, and **XL** is more than six weeks.

| Area | Size | Why |
| :- | :- | :- |
| App shell, theme, and CI on both platforms | M | Two toolchains, macOS CI, the bridge, and a custom theme |
| Scan engine (`scan`) | L | Walking storage safely, limits, hashing, matching, progress, and canceling |
| APK parsing (`apk`) | L | ZIP, binary XML, signing blocks, and DEX, all from hostile input, all fuzzed |
| Signatures and updates (`intel`) | M | Format, two-tier signatures, rollback refusal, and the spike on sources |
| Reports and export (`store`, Reports screen, PDF) | M | Filing by month, the filter, CSV, and two PDF renderers |
| Scheduling on both platforms | L | WorkManager, foreground services, iOS background tasks, and the spike on timing |
| Device audit | M | Different facts on each platform, and fixes that link to Settings |
| Network Shield | XL | DNS parsing, a VPN service, an iOS extension under a memory limit, and failing open |
| Scam and phishing checks | M | Link rules, message rules, a QR checker, a notification listener, and an SMS filter |
| AI threat checks | M | Rules over apps, access, and text, built on the parts above |
| Settings, rating, sharing, and legal | S | Toggles, store links, and adapting Denarii Dolor's documents |
| Release on both stores | M | Declarations, privacy forms, review notes, budgets, and a security review |

## Top risks and mitigations

| Risk | Mitigation |
| :- | :- |
| Apple rejects the iOS app, or acts against the developer account, under guideline 2.3.1 | No scanning claim anywhere on iOS (ADR-0002), and review notes that explain what the app does (M9.3) |
| Google Play refuses "All files access" or `QUERY_ALL_PACKAGES` | The declarations are drafted early (M2.5) and filed in M9.2; without "All files access", scans fall back to the installed apps (ADR-0018) |
| Android delays or stops scheduled scans | The spike in M0.4 measures it first; late starts are marked, and a missed full scan replaces the next light scan (ADR-0003) |
| False positives make users remove good apps or files | Nothing is removed without confirmation (ADR-0024), heuristics give only *Suspicious* (ADR-0015), and a false-positive corpus runs in CI (`docs/04-quality.md`) |
| A threat feed's license or terms change | The spike in M0.5 records each source's terms in `docs/specs/intel.md`, and a source can be dropped from the next bundle |
| The iOS Network Shield extension runs out of memory | The spike in M5.1 measures Rust in the extension before M5.4 builds it |
| Nightly scans drain the battery | Battery budgets above, and a scheduled scan that waits for the battery not to be low (ADR-0021) |
| Developer Device Platform changes in preview, costs too much, or can't run a check | Every budget also has a check in CI on the host or the emulator (`docs/04-quality.md`, "Performance budgets"); a check it can't run stays open on its task for the owner to place (ADR-0027) |
| The plan is too big for one developer | Milestones deliver in order of value: manual Android scans and reports first (M2), then the schedule (M3), then the other protections |
