# Security Policy

Aegis is a security app, so a vulnerability in it can harm every phone that runs it. Reports of
vulnerabilities are welcome, and this page says how to send one privately.

## Supported versions

Aegis has no release yet. Until the first release, only the `main` branch gets security fixes.

| Version | Gets security fixes |
| :- | :- |
| `main` | Yes |
| Releases | None yet |

## Report a vulnerability

Report a vulnerability privately, through GitHub's private vulnerability reporting:

1. Open the repository's **Security and quality** tab, and select **Report a vulnerability**. The
   form is also at <https://github.com/jabbott-iii/Aegis/security/advisories/new>.
2. Fill in the form. Only you and the maintainers can see it.

Never report a vulnerability in a public issue, discussion, or pull request: the details would be
public before a fix exists.

Include:

- the commit or version you tested;
- the platform (Android or iOS), the device, and its OS version;
- the steps or the proof of concept that shows the problem;
- its impact: what an attacker gains, and what they need first;
- how to reach you, if not through the form.

Please:

- test only on your own devices, accounts, and data, never on someone else's;
- never send or attach a live malware sample. Describe it by its SHA-256 hash instead.

## What happens next

The maintainers keep you informed while they look into the report and fix it, and credit you for
the finding if you want to be credited. This policy sets no response deadlines.

## Scope

In scope:

- The Aegis app on Android and iOS: its Dart, Rust, Kotlin, and Swift code in this repository.
- The signature-bundle format, its signature check, and the client that downloads bundles
  (ADR-0014: bundles are signed with Ed25519 and verified before they are parsed).
- The workflows in `.github/` that build and check Aegis.
- Any way to defeat a documented protection, such as a crafted file, APK, or DNS packet that
  crashes a parser or slips past a rule because of a bug.
- Any way to make Aegis send data off the phone beyond signature downloads and the Network
  Shield's forwarded DNS lookups (ADR-0013: verdicts are made on the phone, and only those two
  leave it).

Out of scope:

- The limits listed in "Residual risks" in [`docs/threat-model.md`](docs/threat-model.md), such
  as apps that use their own encrypted DNS and so bypass the Network Shield.
- Vulnerabilities in Android, iOS, other apps, or the packages Aegis depends on. Report those to
  their vendors or projects, under their own policies.
- A malware sample that Aegis doesn't detect. That is a missed detection, not a vulnerability:
  open an ordinary issue with the sample's SHA-256 hash and what it does, and attach no sample.

## How Aegis defends itself

[`docs/threat-model.md`](docs/threat-model.md) lists what Aegis protects, the attackers it
expects, and the control for each threat. The rules that every change follows are in "Rules that
never bend" in [`AGENTS.md`](AGENTS.md), among them:

- Verdicts are made on the phone, in Rust, by fixed rules (ADR-0010: Rust owns detection and data;
  ADR-0015: no language model or score alone decides a verdict).
- Every parser of untrusted input is Rust with no `unsafe` code, has size, depth, and time limits
  in its spec, and has a fuzz target (a test that feeds it a large number of generated inputs).
- Signature bundles are verified before they are parsed, and no private key is ever kept in the
  repository (ADR-0014).
- The Network Shield works at DNS only and never installs a certificate or decrypts traffic
  (ADR-0016).
- Every third-party package needs the owner's approval and is pinned to an exact version
  (ADR-0007: ask before each third-party package, and keep a register).
