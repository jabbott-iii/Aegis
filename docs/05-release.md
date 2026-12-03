# 05 — Release

This document gives Aegis's build profiles, versions, signing, the release of signature bundles,
the release pipelines and store tracks, how crashes are reported, and the checklist before each
release. Nothing here runs until M9.1 builds the release pipeline; signature bundles start with
M2.2 and M3.3.

## Build profiles

| Profile | Built with | Used for |
| :- | :- | :- |
| Debug | `flutter run`, `flutter build apk --debug`, `flutter build ios --simulator --debug` | Development, `integration_test/`, and CI |
| Profile | `flutter build apk --profile`, `flutter build ios --profile` | Measuring the budgets on the emulator and the Device Platform phones (M9.4) |
| Release | `flutter build appbundle --release`, `flutter build ipa --release` | The stores, signed by the release workflow (M9.1) |

Every profile has the same permissions and features, and none logs a user's files, apps, or
domains (the **Logging** in `.claude/rules/rust.md`).

## Versions

- The app's version is `MAJOR.MINOR.PATCH+BUILD` in `pubspec.yaml`, which Flutter turns into
  Android's `versionName` and `versionCode` and iOS's `CFBundleShortVersionString` and
  `CFBundleVersion`.
- MAJOR changes when an update removes a protection or breaks a format users keep, such as the
  report database (`.claude/rules/commits.md`, **Breaking changes**). MINOR changes with each new
  protection or screen, and PATCH with each fix.
- BUILD rises with every upload to either store, and is the same on both for one release.
- 1.0.0 is the first release on both stores (M9.6). Until then the version stays `0.x`.
- The application ID and bundle identifier, `dev.jabbott.aegis`, never change after the first
  upload (ADR-0012: Flutter 3.50.1 and Rust 1.100.0; Android 11 and iOS 15 or later; ID
  `dev.jabbott.aegis`).

## Signing

- **Android:** M9.1 creates a new upload key for Aegis and enrolls the app in Play App Signing, so
  Google holds the key that signs what users install. The upload key and its password live in the
  CI's encrypted secrets and in the owner's offline backup, never in the repository.
- **iOS:** M9.1 sets up the distribution certificate and the provisioning profiles for the app and
  its two extensions (`ShieldTunnel` and `MessageFilter`), stored in the CI's encrypted secrets.
- No key, password, certificate, or profile goes in the repository, an issue, a log, or a document
  (`.claude/rules/commits.md`, **Never commit**).

## Signature-bundle releases

Signature bundles ship separately from the app, so detection can improve between app releases
(ADR-0013: verdicts are made on the phone; only signature updates and Shield DNS leave it).

- **Where they're built:** the spike in M0.5 decides where bundles are built from the feeds,
  where they're signed, and where they're hosted. A bundle shipped inside the app (M2.2) lets a
  fresh install scan before its first update.
- **Two tiers of keys:** ADR-0014 (signature bundles are signed with Ed25519 and verified before
  they are parsed) uses a root key, kept offline and never on a networked machine, that signs a
  signing key with an expiry date. The signing key signs each bundle. The app ships the root's
  public key.
- **Sequence numbers:** each bundle carries a sequence number higher than the last, and the app
  refuses any bundle whose number isn't higher than the one it has, so an old bundle can't be
  replayed (`docs/specs/intel.md`, "Verification").
- **Expiry:** the app refuses a bundle signed by an expired signing key. A new signing key is
  issued before the old one expires.
- **Rotating the signing key:** sign a new signing key with the root key, publish the next bundle
  with it, and keep the old key until its expiry passes. No app update is needed.
- **If the signing key is exposed:** stop publishing with it, issue a new signing key from the
  root, publish a bundle under the new key with a higher sequence number, and record what happened
  in a decision record. Bundles already signed by the exposed key stay valid until their expiry,
  so keep expiries short; M0.5 proposes the period.
- **If the root key is lost or exposed:** only an app update can ship a new root public key. Plan
  that update, and record the event in a decision record (ADR-0014's "Revisit when").

## Release pipelines

M9.1 builds a release workflow that runs from a version tag:

1. Run every CI job (`docs/04-quality.md`, "Automated checks and CI") on the tagged commit.
2. Build the signed Android app bundle on Linux, and the signed iOS archive on macOS.
3. Upload the app bundle to Google Play's internal testing track, and the iOS build to TestFlight.

Promoting a build to the next track is the owner's decision, made in Play Console and App Store
Connect.

| Store | Tracks, in order |
| :- | :- |
| Google Play | Internal testing → closed testing → production |
| App Store | TestFlight internal testers → TestFlight external testers (after beta review) → App Store |

## Crash reporting

Aegis includes no crash-reporting or analytics code (ADR-0013). The only crash reports come from
the stores themselves: Google Play's Android vitals and Apple's crash reports, each from users who
opted in to share diagnostics with Google or Apple. `PRIVACY.md` describes both (ADR-0008: the
license and privacy policy follow Denarii Dolor's).

## Release checklist

Before a build is promoted to production on either store:

- [ ] Every CI job passes on the tagged commit.
- [ ] The budgets in `docs/00-overview.md`, "Budgets", were measured for this release as
  `docs/04-quality.md` ("Performance budgets") says, on the emulator and the Device Platform
  phones (M9.4).
- [ ] The security review against OWASP's Mobile Application Security Verification Standard
  (MASVS) is done, and each finding is fixed or accepted by the owner in a dated `Note:` on M9.5.
- [ ] Google Play's permission declarations match the app: "All files access"
  (`MANAGE_EXTERNAL_STORAGE`), `QUERY_ALL_PACKAGES`, the foreground service type, and the VPN
  service (M9.2; `docs/permissions.md`).
- [ ] Google Play's Data safety form and the App Store's privacy details match `PRIVACY.md` (M9.2,
  M9.3).
- [ ] The App Store review notes describe each protection without any virus or malware scanning
  claim, as App Review Guideline 2.3.1 requires (ADR-0002: iOS makes no malware-scanning claim;
  M9.3).
- [ ] `PRIVACY.md` and `LICENSE` describe this release, and the copies in the app match them
  (ADR-0008; M8.3).
- [ ] The store listings claim only protections verified on a real phone (M9.6; ADR-0027).
- [ ] The current signature bundle verifies with the root public key in this build (M2.2).
