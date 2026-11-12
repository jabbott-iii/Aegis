---
name: pre-pr-check
description: Use when finishing a task or before the user opens a pull request. Runs the Aegis definition-of-done check on the current uncommitted changes (build and test gates, doc sync, review agents) and ends with a completion summary and a suggested commit message, without committing.
---

# Check the changes before a pull request

## Current changes

!`git status --short`

!`git diff --stat HEAD`

This applies the definition of done (`AGENTS.md`, "Definition of done for
a roadmap task") to the changes above. It never commits, stages or
pushes.

## 1. Run the gates that exist

These match the CI gates in `.github/workflows/ci.yml` and `codeql.yml`
(`docs/04-quality.md`, "CI (GitHub Actions)"). Run each one that exists
in the build, and record its actual result. Mark a gate *not available
yet* if the build doesn't define it, and never report a pass you didn't
see.

1. `./gradlew checkModuleGraph checkSourceRules`: the module dependency
   rules (`docs/01-architecture.md`, "Dependency rules"). Also, in
   production sources only: no direct logging, hard-coded
   `Dispatchers.IO`/`Default`/`Main`/`Unconfined`, `GlobalScope`,
   `runBlocking`, or engine `!!`.
2. `./gradlew :build-logic:convention:test`: unit tests for those checks.
3. `./gradlew assembleDebug assembleRelease`
4. `./gradlew test koverVerify`: unit tests, plus the ≥ 80% line-coverage
   gate on `aegis.jvm.engine` modules.
5. `./gradlew lint detekt ktlintCheck`
6. `./gradlew licensee`: the dependency license allowlist.
7. Module-specific tests for the touched modules.
8. `python3 .claude/hooks/test_hooks.py`: the hook self-tests, which CI
   also runs.

**The Rust gates run only when `native/` exists** (`docs/06-native-code.md`,
"Gates"; they start with P0.10). Run them from `native/`, so that
`rust-toolchain.toml` selects the pinned toolchain, and record each
result:

```bash
cargo fmt --all --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace     # includes each core crate's stable fuzz smoke test
cargo test --locked --workspace --exclude <each bridge crate> --target i686-unknown-linux-gnu
cargo llvm-cov --locked --workspace --exclude <each bridge crate> --fail-under-lines 80
cargo deny --locked check           # licenses, bans, advisories, and sources
cargo vet --locked                  # the supply-chain audits
cargo deny --locked --manifest-path fuzz/Cargo.toml check
cargo vet --locked --manifest-path fuzz/Cargo.toml
```

- The 32-bit run tests the core crates with a 32-bit `usize`, as on
  armeabi-v7a. It and the ≥ 80% line-coverage gate for core crates
  (NFR-MAINT-01) leave out the bridge crates, which run only through JNI.
- The 32-bit run needs a 32-bit libc and linker (for example
  `gcc-multilib`), which CI installs. Locally it's optional: without
  them, list it as *not run* and say why.
- `cargo deny` also comes with the license-exception check
  (`docs/06-native-code.md`, "Supply chain").
- The last two commands check the fuzz workspace, `native/fuzz/`, with
  its own `deny.toml` and cargo-vet configuration.

If `native/` doesn't exist, report the Rust gates as *not applicable: no
`native/` workspace yet (P0.10)*, not as passed. If a cargo tool isn't
installed, list its gate as *not run* and say why. Installing one
(`cargo install --locked <tool>@<exact version>`) needs the user's OK.
Rust or a `Cargo.toml` outside `native/` (other than spike code in
`spikes/`) breaks the layout (`docs/06-native-code.md`, "Layout"): tell
the user.

Gates that don't run here:

- **CodeQL** (`codeql.yml`) runs only in CI. List it as *not run
  locally*.
- **Jazzer fuzz runs** and **`tools/intel-pipeline` tests** are planned.
  Mark them *not available yet* until the build defines them.
- **Instrumented tests** (`connectedDebugAndroidTest`) need a device or an
  emulator. Run them if one is attached (`adb devices`). Otherwise list
  them as *not run*. CI runs them on API 29 and API 37 emulators.
- **Rust fuzzing and Miri, the native packaging checks, and the 16 KB
  page-size emulator run** (`docs/06-native-code.md`, "Gates") are CI
  jobs that P0.10 adds. Mark them *not available yet* until then, and
  *not run locally* after.

**If a dependency or plugin changed,** remember that dependency
verification is strict:

- Confirm that `gradle/verification-metadata.xml` was regenerated
  (`docs/02-dependency-policy.md`, "Dependency verification"), and that
  its diff adds only the expected components.
- Gradle records only the artifacts it resolved. So also confirm that the
  test-platform artifacts were recorded, by running
  `connectedDebugAndroidTest` with a device attached.
- When AGP changes, confirm that the `osx` and `windows` `aapt2` jars for
  the new version were added by hand, with hashes checked against Google
  Maven. A Linux run records only the `linux` jar, so CI stays green while
  macOS and Windows builds fail verification.

**If a crate, the Rust toolchain, the NDK, or Cargo's configuration
changed** (`docs/02-dependency-policy.md`, "Rust crates"):

- Review the `native/Cargo.lock` diff, and that of
  `native/fuzz/Cargo.lock` (its own workspace), like a
  verification-metadata diff: it changes only the expected crates, all
  from crates.io.
- `[workspace.dependencies]` pins exact `=x.y.z` versions, and member
  crates write `{ workspace = true }`.
- In `native/` and `spikes/`, no Cargo manifest or `.cargo/config.toml`
  uses `[patch]`, `[replace]`, `[source]` replacement, `paths`
  overrides, `[build] rustc`, `rustc-wrapper`, `rustc-workspace-wrapper`
  or `rustdoc`, `[target.<triple>] runner`, `[env]`, or a registry
  credential provider (`[registry] global-credential-providers`,
  `[credential-alias]`); no Cargo configuration has a top-level
  `include`; and no `rust-toolchain.toml` has a `path` key
  ("Configuration overrides"). These can swap a crate's source or run
  code, some even during `cargo tree` and `cargo metadata`.
  `[target.<triple>] linker` stays allowed: the Android targets need it.
- `cargo deny --locked check` and `cargo vet --locked` pass, and so do
  their runs on `native/fuzz/`. A new license exception or cargo-vet
  exemption needs the owner's approval.
- A new `build.rs` or proc-macro was reviewed. One that compiles C or C++
  needs the owner's approval. `libfuzzer-sys` has it, for `native/fuzz/`
  only, and is never linked into a shipped `.so` (approved by the owner
  on 2026-11-11).
- A toolchain or NDK bump is deliberate and reviewed like a dependency
  bump. It also re-checks the toolchain license exception by hand: the
  Rust standard library's notices in the toolchain's `COPYRIGHT-library`
  file, and the NDK's notices for the LLVM runtime linked into each `.so`
  ("The toolchain exception").

## 2. Check that the docs are in sync

Check each item against the diff:

- [ ] Every behavior change maps to a requirement or spike ID, and the
      spec reflects it.
- [ ] A new or changed permission or exported component appears in
      `docs/permissions-and-policy.md`.
- [ ] A new stored, retained, or transmitted data item appears in
      `docs/privacy.md`.
- [ ] The review triggers in `docs/threat-model.md` ("B4. Review
      triggers") are handled: a new parser, network destination, data
      source, exported component, permission, or verdict-precedence
      change.
- [ ] For Rust, the same review triggers cover new `unsafe`, a new
      bridge entry point, a new crate, a new `build.rs` or proc-macro,
      Rust outside `:parser`, and any change to `rust-toolchain.toml`,
      `.cargo/config.toml`, `deny.toml` or `supply-chain/**`.
- [ ] Rust code comes with its admission evidence (A1–A6,
      `docs/06-native-code.md`, "Admission criteria") in the roadmap
      task's `Note:` lines and in the PR description.
- [ ] A new external data source appears in `docs/data-sources.md`, with
      verified terms.
- [ ] Significant decisions have an ADR in `docs/decisions.md`.
- [ ] User-facing strings follow `.claude/rules/ui-and-copy.md`.
- [ ] A roadmap task's box in `docs/roadmap.md` is ticked only if every
      acceptance criterion is met and its `Verify` commands passed in
      this session.

## 3. Get reviews

Delegate based on what changed:

- `security-reviewer`: always, for code changes in `engine/`, `shield/`,
  `intel/`, `core/security/`, `ai/guard/`, `native/`, manifests, or IPC,
  and for any Rust or JNI change: `.rs` files, Cargo manifests,
  `Cargo.lock`, `build.rs`, `rust-toolchain.toml`, `.cargo/config.toml`,
  `deny.toml`, `supply-chain/**`, `external fun`, or `System.loadLibrary`
- `policy-privacy-reviewer`: manifests, permissions, data flows, strings,
  or `docs/data-sources.md`; a new crate in a shipped `.so` (its license
  and open-source notices); and a Rust toolchain or NDK bump (the
  toolchain license exception)
- `detection-quality-reviewer`: rules, IOCs, models, verdict logic, or
  intel pipeline output, and Rust that affects detection: features,
  findings or verdicts (Kotlin and Rust parity, determinism)

Fix the findings, or explain why each one doesn't apply.

## 4. Report

**Don't commit, stage, or push.** Give the user:

1. A summary of the changes and the files affected.
2. The validation performed, with results.
3. The checks not run, and why.
4. Your assumptions, open issues, and residual risks.
5. A suggested Conventional Commit message: `type(scope): summary`, with a
   short body that references the requirement IDs.
