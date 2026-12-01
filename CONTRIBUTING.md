# Contributing to Aegis

Aegis is built one roadmap task at a time. It's a security app, so a bug in it becomes a weakness
on every phone that runs it: every change comes with the tests that prove it, and claims only what
was actually run.

The project is at the start of M0: the plan is written, and no app code exists yet
([`README.md`](README.md), "Status"). Aegis is a paid app under a license adapted from Denarii
Dolor's (ADR-0008), which M0.2 drafts; outside contributions wait until the owner says otherwise.

## Contribution workflow

1. **Find the work** in [`docs/roadmap.md`](docs/roadmap.md): the first unblocked task, or the one
   the owner names.
2. **Read first:** the documents that "Read before working" in [`AGENTS.md`](AGENTS.md) lists for
   the area you'll touch, the task's spec sections, and the decision records it relies on.
3. **Settle the `Decide first` lines** with the owner, including every new package
   ([`docs/02-dependency-policy.md`](docs/02-dependency-policy.md)) and every `Proposed` record
   the task relies on.
4. **Write the tests first** for Rust logic, then make the smallest complete change that meets the
   task's `Accept` lines.
5. **Update the documents** in the same change (see "Documentation").
6. **Run the task's `Verify` commands and the checks** in "Commands", and say which you couldn't
   run, such as iOS or device checks.
7. **Open a pull request** with the task ID, as "Commits and pull requests" says.

## Ground rules

These summarize "Rules that never bend" in [`AGENTS.md`](AGENTS.md), which is authoritative:

- **Honest claims.** The iOS app never claims to scan for malware (ADR-0002).
- **Verdicts are made in Rust, by fixed rules** (ADR-0010, ADR-0015).
- **Nothing leaves the phone** except signature downloads and the Network Shield's DNS lookups
  (ADR-0013). No analytics, crash reporting, or ads.
- **No decryption and no accessibility service** (ADR-0016, ADR-0017).
- **Signature bundles are verified before they're parsed**, and no private key goes in the
  repository (ADR-0014).
- **Every feature that affects other apps has a toggle**, off by default, with its description and
  risks (ADR-0004).
- **Nothing is removed without the user's confirmation** (ADR-0024).
- **No live malware** in the repository, its history, LFS, or the working tree.

## Development setup

| You need | Notes |
| :- | :- |
| Flutter 3.50.1 | `pubspec.yaml` will pin it exactly (M1.1, ADR-0012) |
| Rust 1.100.0 | rustup installs it from `rust/rust-toolchain.toml` (M1.2), with the Android and iOS targets |
| Android SDK | Platform 37, and the NDK that Flutter 3.50.1 uses |
| An Android emulator | API 30 and API 37, for the integration tests; on a machine with 15 GB of memory, run one at a time |
| macOS with Xcode | Only for building iOS locally; CI builds and tests iOS on GitHub's macOS runners (M1.3, ADR-0005) |

## Commands

None of these runs until M1.1 and M1.2 create the app and the workspace. They are the **Check
commands** in `.claude/rules/flutter.md` and `.claude/rules/rust.md`:

| Command | What it does |
| :- | :- |
| `dart format --output=none --set-exit-if-changed .` | Dart formatting |
| `flutter analyze` | Dart analysis, with the lints in `analysis_options.yaml` |
| `flutter test` | Dart unit and widget tests |
| `flutter test integration_test -d <device>` | Whole flows on an emulator or the Simulator |
| `cargo fmt --all --check`, from `rust/` | Rust formatting |
| `cargo clippy --workspace --all-targets --locked -- -D warnings`, from `rust/` | Clippy, with every warning an error |
| `cargo test --workspace --locked`, from `rust/` | Rust tests |
| `RUSTDOCFLAGS="-D warnings" cargo doc --workspace --no-deps --locked`, from `rust/` | Rust docs |

CodeQL, GitHub's code scanner, checks the workflows in `.github/workflows/` on every push and pull
request to `main`. M1.3 adds CI, which runs the same checks, builds and tests iOS on macOS, checks
that generated code is current, and measures coverage with `tool/coverage.sh`. M1.3 also adds
Kotlin, Swift, and Rust to CodeQL ([`docs/04-quality.md`](docs/04-quality.md)).

## Documentation

Update the documents in the same change as the work:

| When a change… | Update |
| :- | :- |
| Changes behavior or design | Its spec in `docs/specs/` |
| Makes or changes a decision | A record in `docs/decisions.md`, and every document that states the decision |
| Finishes a roadmap task | The roadmap's box and notes, and the "Status" sections of `AGENTS.md` and `README.md` |
| Adds a package, crate, library, font, or CI action | The register in `docs/02-dependency-policy.md` |
| Adds or changes a permission, entitlement, or toggle | `docs/permissions.md`, `PRIVACY.md`, and `docs/threat-model.md` if a review trigger applies |
| Stores, keeps, or sends data differently | `PRIVACY.md` and `docs/threat-model.md` |
| Changes what a platform can do, or a toolchain | `docs/03-platforms.md` |
| Changes tests, CI, or the checks | `docs/04-quality.md`, this file's "Commands", and the checklist in `.github/pull_request_template.md` |
| Changes signing, versions, or bundle releases | `docs/05-release.md` |
| Adds a command, module, rule, or document | "Read before working" in `AGENTS.md` |
| Changes what a diagram shows | Redraw it with `/draw-diagrams` |

Tick a roadmap task only when its `Accept` lines are met and its `Verify` commands passed.

## Commits and pull requests

- **Commit messages** follow `.claude/rules/commits.md`: Conventional Commits with the task area as
  the scope, and the task ID at the end, such as `feat(scan): match file hashes against the bundle
  (M2.3)`. No attribution lines. Their text, like every document's, follows
  `.claude/rules/writing.md`.
- **Branches:** `feat/<area>-<short>`, `fix/<area>-<short>`, `docs/<short>`, and
  `spike/<task>-<short>`.
- **Pull requests** name the task, list the checks run with their results and the ones not run,
  and note any change to permissions, data, or claims in the app's text. The template in
  [`.github/pull_request_template.md`](.github/pull_request_template.md) asks for each of these.
- **Review:** [`.github/CODEOWNERS`](.github/CODEOWNERS) requests a review from the owner on every
  pull request.

## Coding agents

Agents follow [`AGENTS.md`](AGENTS.md); Claude Code also loads [`CLAUDE.md`](CLAUDE.md), the rules
in `.claude/rules/`, and the skills in `.claude/skills/`, and Codex finds the same skills in
`.agents/skills/`. Agents never commit, push, or tag: the owner reviews and commits their work.

## Report a problem

Open an issue with the [issue form](https://github.com/jabbott-iii/Aegis/issues/new/choose) for a
bug, a false positive, a missed detection, a proposal, or a question. Describe a missed sample by
its SHA-256 hash, and remove file names, domains, and anything else private from logs before you
paste them.

## Security issues

Don't open a public issue for a vulnerability. Follow [`SECURITY.md`](SECURITY.md), and never
attach a malware sample to an issue or a pull request.
