# Aegis

Aegis is a planned security app for Android and iOS phones, written in Dart with Flutter and in
Rust. It protects you against traditional threats, such as malware, stalkerware, phishing, and
scams, and against AI-era threats, such as fake AI-assistant apps and prompt injection hidden in
text. Every verdict is made on your phone: your files, apps, and reports never leave it.

What it will do:

- **Malware scans (Android):** a light scan of common hiding spots every night from 01:00 local
  time, a full scan of every installed app and all shared storage every Monday from 01:00 in its
  place, and either scan whenever you run it by hand.
- **Reports:** every scan files a report under its year and month, so you can look back through
  old ones; a filter separates light scans from full scans, and any report can be exported as CSV
  or PDF and shared.
- **Device audit:** checks your phone's security settings and links to each fix.
- **Network Shield:** blocks known malicious, phishing, and scam domains for every app, at the DNS
  level, without decrypting anything.
- **Scam and phishing checks:** a link and QR checker; scam alerts from notifications on Android,
  and filtering of scam texts from unknown senders on iOS.
- **AI threat checks:** fake AI-assistant apps, AI apps that can read your screen or
  notifications, and prompt injection or hidden text.

Every feature that can affect other apps has its own toggle, off until you turn it on, with a
short description of what it does and its risks. On iOS, Apple's rules and the iOS sandbox don't
let an app scan for malware, so the iOS app offers the other protections and doesn't claim to
scan (ADR-0002 in [`docs/decisions.md`](docs/decisions.md)).

The design follows a few rules: verdicts are made on the phone by fixed rules, never by a language
model; the only network traffic is signed signature updates and the Network Shield's DNS lookups;
and Aegis removes nothing without your confirmation. The look comes from
[jabbott.dev](https://jabbott.dev/): dark by default, with a light option.

## Status

**M0 (the plan) is in progress.** The plan, decisions, and design documents are written (M0.1).
The owner approved the drafts of the license and privacy policy (M0.2). No app code exists yet:
M1.1 creates the Flutter project. The earlier Kotlin app was removed for this new start on
2026-12-01; its history is before commit `6dc14ac`.
[`docs/roadmap.md`](docs/roadmap.md) lists every milestone and task.

| Milestone | What works at its end |
| :- | :- |
| M0 | The plan, the legal drafts, the Developer Device Platform phones, and the answers on scheduling and threat feeds |
| M1 | An app shell on Android and iOS that calls Rust, built and tested in CI |
| M2 | Manual scans on Android, with reports by year and month, and export |
| M3 | Nightly and Monday scans, with signature updates |
| M4 | The Device audit on both platforms, and the iOS nightly device check |
| M5 | The Network Shield on both platforms |
| M6 | Scam and phishing checks |
| M7 | AI threat checks |
| M8 | Settings, the rating prompt, sharing, and the legal documents |
| M9 | Aegis 1.0 on Google Play and the App Store |

## Building

There's nothing to build yet. Once M1.1 and M1.2 exist, you'll need:

| Tool | Version |
| :- | :- |
| Flutter | 3.50.1, with Dart 3.14.0 (ADR-0012) |
| Rust | 1.100.0, pinned in `rust/rust-toolchain.toml`, with the Android and iOS targets |
| Android SDK and NDK | Platform 37, and the NDK that Flutter 3.50.1 uses |
| Xcode | The version M1.3 pins, on macOS; CI builds iOS on GitHub's macOS runners |

[`CONTRIBUTING.md`](CONTRIBUTING.md) has the setup and the commands.

## Documentation

| Document | Covers |
| :- | :- |
| [`docs/00-overview.md`](docs/00-overview.md) | Purpose, goals, non-goals, budgets, assumptions, scope, and risks |
| [`docs/01-architecture.md`](docs/01-architecture.md) | Principles, layers, screens, source layout, control flow, threads, and configuration |
| [`docs/02-dependency-policy.md`](docs/02-dependency-policy.md) | The rule for third-party code, and the register of decisions |
| [`docs/03-platforms.md`](docs/03-platforms.md) | What Android and iOS each allow, and what Aegis does on each |
| [`docs/04-quality.md`](docs/04-quality.md) | Test layers, detection quality, malware-sample handling, the device matrix, and CI |
| [`docs/05-release.md`](docs/05-release.md) | Build profiles, versions, signing, signature-bundle releases, and the release checklist |
| [`docs/threat-model.md`](docs/threat-model.md) | What Aegis protects, from whom, and the risks that remain |
| [`docs/permissions.md`](docs/permissions.md) | Every permission and toggle, with what it does, its risks, and its fallback |
| [`docs/decisions.md`](docs/decisions.md) | The decision records |
| [`docs/roadmap.md`](docs/roadmap.md) | Every milestone and task, and the backlog |
| [`docs/specs/`](docs/specs/) | How each part works: the Rust crates, the Flutter app, and the Android and iOS code |

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Coding agents read [`AGENTS.md`](AGENTS.md). Report
security issues privately, as [`SECURITY.md`](SECURITY.md) describes.

## License

Aegis will be a paid app under a license agreement adapted from Denarii Dolor's (ADR-0008).
[`LICENSE`](LICENSE) and [`PRIVACY.md`](PRIVACY.md) are drafts, and the license grants nothing
until M8.3 finalizes it for the first release.
