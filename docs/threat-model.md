# Threat model

Aegis defends phones against malware, scams, and AI-era threats, and it is itself a target: it
reads every file it can reach, it decides what is safe, and on Android it can see every app's DNS
lookups. This document lists what Aegis protects, who attacks it, the threats and the controls
against them, the risks that remain, and the changes that call for a new review.

## Assets

| Asset | Why it matters |
| :- | :- |
| The user's files and app list | Aegis reads them to scan; leaking them would expose the user (ADR-0013: verdicts are made on the phone; only signature updates and Shield DNS leave it) |
| Report contents | File paths, app names, and findings, kept for years (ADR-0019: reports, history, and settings live in an SQLite database opened from Rust) |
| The signature bundle's integrity | A forged bundle could mark malware clean or flag every app |
| The bundle signing keys | Whoever holds them can publish any bundle (ADR-0014: signature bundles are signed with Ed25519 and verified before they are parsed) |
| The Network Shield's view of DNS | While it's on, it sees the name of every site every app looks up |
| The user's trust in a verdict | A wrong *Clean* leaves malware in place; a wrong *Malicious* can cost the user their data |

## Attackers

- **Malware on the phone,** which wants to stay hidden, stop scans, or make Aegis look broken.
- **A crafted file or APK,** made to crash a parser, exhaust memory or time, or trick a rule into
  a wrong verdict.
- **A compromised bundle host,** or someone between the phone and it, who serves a forged,
  outdated, or damaged bundle.
- **A network attacker** on the same Wi-Fi, who watches or changes traffic.
- **Someone with the phone in hand,** who reads reports or turns protections off.
- **A stalkerware installer,** often a partner or family member, who may notice when their app
  disappears or a warning appears.
- **A writer of AI-era scams,** who hides instructions in a document or message meant for an
  assistant, or imitates an AI app's name.

## Threats and controls

| Threat | Control | Task |
| :- | :- | :- |
| A forged or replayed signature bundle changes verdicts | Two tiers of Ed25519 keys, with every signature, the expiry, the format version, and a rising sequence number checked before any parsing (ADR-0014) | M2.2, M3.3 |
| A crafted file, APK, or DNS packet exploits a parser | Every parser is Rust with no `unsafe` (the **Unsafe policy** in `.claude/rules/rust.md`), with size, depth, and time limits in its spec, tests with hostile input, and a fuzz target | M2.3, M2.4, M5.2, M6.1, M7.3 |
| A crafted file exhausts memory or time and stops the scan | Limits on each file's size and on the work spent on it; a file over a limit is recorded as skipped, and the scan goes on (`docs/specs/scan.md`, "Limits") | M2.3 |
| Aegis leaks the user's files, apps, or browsing | Nothing but signature downloads and the Shield's forwarded DNS leaves the phone; no analytics, crash reporting, or ads (ADR-0013) | M3.3, M5.3, M5.4 |
| A cloud backup or a transfer to a new phone copies reports off the phone | Android's backup and device transfer are turned off, and iOS backups exclude every folder of Aegis's data (ADR-0026: Aegis keeps its data out of cloud backups and device-to-device transfers) | M2.7, M3.3, M5.4 |
| A network attacker reads or changes a bundle download | HTTPS, and the signature check, which a changed bundle fails (ADR-0014) | M3.3 |
| Decrypting traffic exposes the user and breaks apps | The Shield works at DNS only, with no certificate authority and no decryption; decrypting traffic is a non-goal (ADR-0016: the Network Shield blocks at DNS only) | M5.3, M5.4 |
| A Shield failure cuts the phone off the internet | The Shield fails open: lookups keep working unfiltered, and the app shows an alert (ADR-0016) | M5.3, M5.4 |
| A false positive deletes the user's file or app | Nothing is removed without the user's confirmation; uninstalling goes through the system prompt (ADR-0024: Aegis removes nothing without the user's confirmation) | M2.8 |
| Removing stalkerware alerts its installer and puts the user at risk | The finding explains the risk before offering removal, and its notification uses neutral wording (ADR-0024) | M2.8, M3.4 |
| Hidden instructions talk the scanner into a *Clean* verdict | No language model decides any verdict; rules do, and they treat text only as data (ADR-0015: verdicts are deterministic) | M7.3 |
| A fake AI-assistant app tricks the user into installing it | Name, icon, and signing-certificate checks against the bundle's list of real AI apps | M7.1 |
| An app with AI features reads the screen or notifications | The audit flags apps that hold screen-reading or notification access | M7.2 |
| Aegis holds the same powerful access it warns about | No accessibility service (ADR-0017: Aegis uses no accessibility service), no device admin, and each feature that affects other apps behind its own toggle (ADR-0004: a toggle, a description, and the risks for every feature that can affect other apps) | M5.5, M6.4, M8.1 |
| Malware stops the nightly scan | WorkManager keeps scheduled work across reboots; a missed scan runs at the next chance and is marked late, and Home shows the last scan's time (ADR-0003: a light scan every night and a full scan on Mondays, from 01:00 local time; ADR-0021: scheduling uses WorkManager and BGTaskScheduler) | M3.1, M3.2, M3.4 |
| Someone with the phone reads reports | The operating system's file encryption protects the database while the phone is off, and after a restart until the first unlock; after that, the phone's lock screen is the only barrier. Reports hold no file contents (ADR-0019) | M2.7 |
| A compromised dependency hides malware from scans | No package without the owner's approval and a register entry, exact versions, and committed lock files (ADR-0007: ask before each third-party package, and keep a register) | Every task that adds a package |

## Residual risks

These remain after the controls, and the owner has accepted or will decide them where noted:

- **Reports on a rooted phone.** Another app with root access can read the report database,
  including file paths and app names, because Aegis doesn't encrypt it itself (ADR-0019, a risk
  the owner accepted with that record on 2026-12-01).
- **Encrypted DNS.** Apps that use their own encrypted DNS bypass the Network Shield (ADR-0016);
  the toggle's risks say so (`docs/permissions.md`, "Toggles").
- **New threats between bundles.** Detection is only as current as the last bundle, with no cloud
  lookups (ADR-0013).
- **Unreachable storage.** Malware hidden in `Android/data/`, `Android/obb/`, or another app's
  private storage can't be scanned (ADR-0018: Aegis asks for "All files access" and the full app
  list), except through that app's own APK.
- **iOS.** Aegis can't scan an iPhone for malware (ADR-0002: iOS makes no malware-scanning
  claim), and iOS decides when, and whether, the nightly device check runs.
- **Rule limits.** Fixed rules catch only what they describe (ADR-0015).

## Review triggers

Review this document, and update it in the same change, when any of these happens:

- a new permission, entitlement, extension, or exported component (`docs/permissions.md`);
- a new flow of data off the phone, or a change to what the Shield forwards;
- a new parser of untrusted input, or a raised limit on an existing one;
- a change to the bundle format, its keys, or where bundles are built or hosted;
- a new place where reports or settings are stored or exported;
- a finding from the security review in M9.5, or a vulnerability reported through `SECURITY.md`.
