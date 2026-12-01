# Aegis: guide for coding agents

Aegis is a security app for Android and iOS, written in Dart with Flutter and in Rust, with Kotlin
and Swift for the operating-system work (ADR-0001: start over in Flutter and Rust, for Android and
iOS). It protects phones against malware, stalkerware, phishing, scams, and AI-era threats, and
makes every verdict on the phone. On iOS it makes no malware-scanning claim (ADR-0002).
`docs/00-overview.md` gives the purpose, goals, and non-goals.

## Status

M0 is in progress: the plan is written (M0.1), drafts of the license and privacy policy wait for
the owner's review (M0.2), and no app code exists yet. The next tasks are M0.2's review, M0.3 to
M0.5, then M1.1, which creates the Flutter project. `docs/roadmap.md` has every task and
its state.

## Read before working

| Before you touch | Read |
| :- | :- |
| Anything | `docs/00-overview.md`, `docs/01-architecture.md`, and the task in `docs/roadmap.md` |
| A decision, or anything a record covers | `docs/decisions.md` |
| A package, crate, library, font, or CI action | `docs/02-dependency-policy.md` |
| Android or iOS behavior, or anything one platform can't do | `docs/03-platforms.md` |
| Tests, CI, fixtures, or detection quality | `docs/04-quality.md` and `.claude/rules/testing.md` |
| Builds, signing, versions, or signature-bundle releases | `docs/05-release.md` |
| Permissions, entitlements, toggles, or data that leaves the phone | `docs/permissions.md`, `docs/threat-model.md`, and `PRIVACY.md` (a draft until M8.3) |
| `rust/crates/<name>/` | `docs/specs/<name>.md`, for `core`, `scan`, `apk`, `intel`, `content`, `audit`, `shield`, `store`, and `bridge` |
| `lib/` | `docs/specs/app.md` and `docs/specs/bridge.md` |
| `android/` | `docs/specs/android.md` |
| `ios/` | `docs/specs/ios.md` |
| `docs/` or `diagrams/` | `.claude/rules/roadmap-and-docs.md` |

## Rules

The rules in `.claude/rules/` apply here, each filled in for Aegis. Claude Code loads them on its
own; any other agent reads every Markdown file there before starting work:

- `writing.md` and `commits.md` apply to every change.
- `roadmap-and-docs.md` applies to `docs/`, `AGENTS.md`, `CONTRIBUTING.md`, `README.md`, and
  `diagrams/`.
- `flutter.md`, `rust.md`, `android.md`, `kotlin.md`, `swift.md`, and `testing.md` apply to the
  files their `paths` front matter matches.

## Rules that never bend

Changing one of these needs a new decision record and the owner's explicit approval.

1. **Honest claims.** State only what the platform allows and what has been checked on a real
   device. On iOS, never say that Aegis scans for viruses or malware, in code, text, listings, or
   review notes (ADR-0002).
2. **Verdicts are made in Rust, by rules.** No verdict is decided in Dart, Kotlin, or Swift
   (ADR-0010), and no language model or score alone decides one (ADR-0015).
3. **Nothing leaves the phone** except signature-bundle downloads and, while the Network Shield
   is on, the DNS lookups it forwards (ADR-0013). No analytics, crash reporting, or ads.
4. **No decryption.** The Network Shield works at DNS only and never installs a certificate
   (ADR-0016). No accessibility service (ADR-0017).
5. **Bundles are verified before they're parsed** (ADR-0014). No private key in the repository,
   logs, or documents.
6. **Hostile input has limits and a fuzz target.** Every parser in Rust states its limits in its
   spec.
7. **Toggles for anything that affects other apps**, each off until the user turns it on, with
   its description and risks (ADR-0004).
8. **Nothing is removed without the user's confirmation** (ADR-0024).
9. **No live malware** in the repository, its history, LFS, or the working tree. Fixtures are
   benign and built from source, and tests write the EICAR test string at run time, so the
   repository holds no file that antivirus tools would flag.
10. **Ask before each third-party package** (ADR-0007), and record the answer in the register.

## Commands

No command runs yet: M1.1 creates the Flutter app and M1.2 the Rust workspace. From then on, the
checks are the **Check commands** in `.claude/rules/flutter.md` and `.claude/rules/rust.md`, and
the integration tests in the **Test layout** of `flutter.md`. iOS builds only on macOS CI (M1.3),
not on the owner's Linux machine.

## How to work here

- **Git is read-only for agents.** Don't stage, commit, amend, push, rebase, reset, or tag. Leave
  changes for the owner to review, and offer a commit message as `commits.md` describes.
- **Ask first** about anything ambiguous or hard to reverse, any `Decide first` line, any
  `Proposed` record a task relies on, and anything that would weaken a rule above.
- **If the code and a document disagree, stop and ask** which one is right.
- **Say what you ran.** Never claim a check passed unless you ran it and saw the result, and list
  what you couldn't run, such as iOS or device checks.
- **Skills:** `/next-task` works the roadmap one task at a time. `/build-roadmap-and-docs`,
  `/fix-doc-drift`, `/draw-diagrams`, `/phase-gates`, `/sweep-code`, `/security-sweep`,
  `/simplify-code`, `/set-up-github`, `/build-language-packs`, and `/build-course` are in
  `.claude/skills/`, and Codex finds the same skills in `.agents/skills/`.

## Definition of done for a roadmap task

1. Every `Accept` result of the task in `docs/roadmap.md` is met.
2. The task's `Verify` commands and the **Check commands** in `flutter.md` and `rust.md` ran and
   passed, and their real results are reported. Checks that need an environment the session
   lacks are left in a `⏳ needs` line, with the box unticked.
3. The box is ticked only after steps 1 and 2.
4. The documents the task changes are updated in the same change, as "Documentation" in
   `CONTRIBUTING.md` lists, including the spec, `docs/permissions.md`, `PRIVACY.md`, and a
   decision record where one changed.
5. The status in this file's "Status", `README.md`'s "Status", and the roadmap's ticks agree.
6. The final message lists the changes, the checks run with their results, the checks not run
   and why, open questions, and a commit message.
