<!--
Read CONTRIBUTING.md before opening this pull request: the rules in AGENTS.md apply to every
change. Replace the comments below, and remove the sections that don't apply.
Never describe an undisclosed vulnerability here: report it privately, as SECURITY.md describes.
-->

## Roadmap task and linked issue

- Roadmap task: <!-- such as M2.3, or "none" -->
- Closes # <!-- or "none" -->

## What changed and why

<!-- The change, and the problem it solves. Keep the pull request to one task or issue. -->

## How it was checked

<!-- Tick only what you ran, and paste the output below. The Flutter checks need the app from
M1.1, the Rust checks need the workspace from M1.2, and tool/coverage.sh comes with M1.3. Say which
checks you couldn't run, and why: iOS builds and Simulator tests run only on macOS CI, for
example. -->

- [ ] `dart format --output=none --set-exit-if-changed .`
- [ ] `flutter analyze`
- [ ] `flutter test`
- [ ] `flutter test integration_test -d <device>`, on the API 30 and API 37 emulators
- [ ] `flutter build appbundle --debug`, for a change under `android/`
- [ ] From `rust/`: `cargo fmt --all --check`, `cargo clippy --workspace --all-targets --locked -- -D warnings`, `cargo test --workspace --locked`, and `RUSTDOCFLAGS="-D warnings" cargo doc --workspace --no-deps --locked`
- [ ] `tool/coverage.sh`, with every figure at or above its floor
- [ ] The task's `Verify` commands, each with the result it expects

**Tested on:** <!-- the emulator's API level, the Simulator, or the phone and its OS version -->

**Not run, and why:** <!-- or "none" -->

<details>
<summary>Command output</summary>

```text
paste output here
```

</details>

## Checklist

- [ ] **Changes that travel together:** the spec, the roadmap's box and notes, and the "Status" sections change with the code. A change to the bridge's API includes the regenerated Dart bindings, and a new package has its row in `docs/02-dependency-policy.md` and its lock file.
- [ ] **Permissions and privacy:** a new permission, entitlement, exported component, or toggle updates `docs/permissions.md` and `PRIVACY.md`. Nothing new leaves the phone (ADR-0013).
- [ ] **Honest claims:** text users see claims only what was verified on a real phone, and nothing on iOS mentions virus or malware scanning (ADR-0002).
- [ ] **Parsers:** a new or changed parser of untrusted input has limits in its spec, tests with hostile input, and a fuzz target.
- [ ] **Tests:** new behavior has tests, no test was weakened, and generated code is committed and current (ADR-0009).
- [ ] **No live malware, secrets, or signing material:** no samples, keys, keystores, `key.properties`, or tokens.
- [ ] **Threat model:** no review trigger in `docs/threat-model.md` applies, or that document is updated.
- [ ] If a coding agent wrote part of this change, I reviewed all of it.

## Breaking changes

<!-- A change to the signature-bundle format, the report database's schema, the minimum Android or
iOS version, or the app ID is breaking: name the decision record in docs/decisions.md that records
it. Write "None" otherwise. -->

## Screenshots

<!-- For a change to the UI: the dark and light themes, on Android and iOS, and at 200% font
scale. Remove this section otherwise. -->

## Left for later

<!-- Follow-up work, known limits, and anything a reviewer could miss. -->
