---
name: new-module
description: Use when adding a Gradle module listed in docs/01-architecture.md ("Module layout"), or proposing a new one. Creates it in the Aegis multi-module layout with the project's convention plugins and dependency rules. Rust code isn't a module; for Rust it places a crate in the planned native/ Cargo workspace instead (ADR-0008).
argument-hint: "<gradle path, e.g. :engine:signatures>"
arguments: [module]
---

# Create a module

Module: `$module`

The module layout is fixed (`docs/01-architecture.md`, "Module layout"),
and `checkModuleGraph` enforces its dependency rules. A module outside the
layout is an architecture change. Rust code isn't a Gradle module: it goes
in a crate in the `native/` Cargo workspace (step 6).

## 1. Check that it belongs

- Is `$module` listed in `docs/01-architecture.md` ("Module layout")? If
  it isn't, explain to the user why it's needed and get their agreement
  first. A new module is an architecture change.
- Decide its type from the dependency rules. The convention plugins are
  listed in `docs/01-architecture.md` ("Convention plugins").
  - **Pure Kotlin/JVM engine or core** (`aegis.jvm.engine`): exactly the
    modules in `ModuleGraphRules.PURE_MODULES`
    (`build-logic/convention/src/main/kotlin/io/github/jabbottiii/aegis/buildlogic/ModuleGraph.kt`).
    These are `engine:apk`, `engine:signatures`, `engine:heuristics`,
    `shield:dns`, `core:model`, and `core:common`.
    - `checkModuleGraph` fails if one of them doesn't apply
      `aegis.jvm.engine`, applies an Android plugin, or reaches an Android
      module or library on a production classpath.
    - Tests may use Android libraries (such as Robolectric), but a pure
      module can't declare a dependency on an Android module in any
      configuration, including tests.
    - Making another module pure (for example `ai:guard`, which is still
      open) is an architecture change. Get the user's agreement, then
      update these together: `PURE_MODULES`, `AGENTS.md` ("Architecture
      rules" and the "Module map" row), `docs/01-architecture.md`
      ("Module layout", including "Dependency rules"),
      `docs/02-dependency-policy.md` ("The rule"), the module's subsystem
      spec in `docs/subsystems/`, `PURE_MODULE_PREFIXES` in
      `.claude/hooks/post_edit_checks.py`, and
      `.claude/rules/kotlin-engine.md`.
  - **Plain Kotlin/JVM** (`aegis.jvm.library`): JVM modules that don't
    need the engine gates, such as `testing:common`.
  - **Android library** (`aegis.android.library`, plus
    `aegis.android.compose` for UI and `aegis.hilt` for DI): everything
    else.
  - **Engine modules outside the pure six** (`engine:scanner`,
    `engine:ml`, `intel:client`, or a non-pure `ai:guard`): neither
    `aegis.android.library` nor `aegis.jvm.library` adds explicit API mode
    or the Kover gate. How NFR-MAINT-01 is enforced for them is an open
    owner decision (`docs/00-overview.md`, "Open decisions" #8). Ask the
    user before you create one.
  - **Fixture APKs** (`testing/fixtures/*`): `aegis.android.application`
    refuses any module other than `:app`, so the first fixture needs its
    own convention plugin.
    - That plugin gives fixtures their own applicationIds, and signs them
      with a key whose alias and file name contain `test`
      (`docs/04-quality.md`, "Malware sample handling"). It never uses
      Aegis's applicationId or release signing.
    - Keystores are gitignored and must never be committed
      (`.claude/rules/build-and-dependencies.md`). So the plugin generates
      a throwaway `*-test` keystore under `build/` at build time, the way
      CI makes its throwaway release key. If you think a committed test
      keystore is needed, ask the user first.
    - In the same change, add the plugin class to `build-logic`, a
      `gradlePlugin { register(...) }` entry to
      `build-logic/convention/build.gradle.kts`, an alias to the
      `[plugins]` section of `gradle/libs.versions.toml`, and a row to the
      plugin table in `docs/01-architecture.md` ("Convention plugins").
  - **`tools:intel-pipeline`** (a JVM command-line tool run in CI,
    Phase 2): no convention plugin fits yet. `aegis.jvm.library` has no
    application entry point, and `checkSourceRules` would fail on a CLI's
    console output. Ask the user how to handle it, for example with an
    `aegis.jvm.cli` plugin and a source-rules exemption for that module.
    Add the plugin the same way as the fixture plugin.
  - **Rust code** (planned; ADR-0008 is *Proposed*): not a Gradle module,
    and not in `settings.gradle.kts`. Follow step 6 instead of steps 2 to
    5. If the Kotlin side also needs a new module, for example the
    adapter that hosts `:parser`, create that one with steps 2 to 5.
- A Gradle path segment with a hyphen (`intel-pipeline`) doesn't make a
  valid Kotlin package. Ask the user how to map it (for example
  `intelpipeline`) before you derive the package or namespace, because
  `aegisNamespace` copies the path as is.

## 2. Create it

- The directory comes from the Gradle path (`:engine:signatures` becomes
  `engine/signatures/`).
- The `build.gradle.kts` applies **only** convention plugins and declares
  dependencies through catalog aliases. It has no SDK levels, Kotlin
  options, or inline versions.
- The package comes from the Gradle path under the base package in
  `AGENTS.md` ("Conventions"): `:engine:signatures` becomes
  `io.github.jabbottiii.aegis.engine.signatures`.
- Source sets: `src/main/kotlin`, plus `src/test/kotlin`, plus
  `src/androidTest/kotlin` for Android modules that need device tests.
- `aegis.android.library` sets the namespace from the Gradle path, so
  don't set one in the module. A manifest is needed only if the module
  declares components or permissions. If it does, run `/add-permission`
  and re-check the merged release manifest.
- Add the module to `settings.gradle.kts`.
- Dependency verification is strict. If the module brings in a library
  the build doesn't already use:
  1. Regenerate `gradle/verification-metadata.xml`
     (`docs/02-dependency-policy.md`, "Dependency verification") and
     review its diff.
  2. Run `./gradlew licensee`.
  3. For an Android module, also re-check the merged release manifest for
     permissions or components the new library merges in, and run
     `/add-permission` for any that appear.

## 3. Wire the dependencies

- Depend only on what the dependency rules allow. `feature:*` modules
  never depend on each other.
- Expose a small public API, and keep the implementation `internal`.
  `aegis.jvm.engine` enforces explicit API mode. In other engine modules,
  follow what the owner decided for open decision #8
  (`docs/00-overview.md`, "Open decisions").

## 4. Verify

Run these and report the actual results:

```bash
./gradlew checkModuleGraph checkSourceRules
./gradlew $module:build
./gradlew $module:koverVerify   # aegis.jvm.engine modules only
./gradlew detekt ktlintCheck
```

- If you changed `build-logic`, also run
  `./gradlew :build-logic:convention:test`.
- If you changed `.claude/hooks/`, run `python3 .claude/hooks/test_hooks.py`.
- Finish with `/pre-pr-check`.

## 5. Update the docs

If the module is new or its responsibility changed, update
`docs/01-architecture.md` ("Module layout" and "Components") in the same
change, and the subsystem spec in `docs/subsystems/` that covers the
module (its "Contents" table). Also update every list of the modules that
exist so far, including:

- the "The modules that exist so far are …" sentence right after the tree
  in `docs/01-architecture.md` ("Module layout"), and the `planned`
  marker on the module's line in that tree. Reword the sentence rather
  than just appending, because later modules aren't from Phase 0.
- the status sentence in the intro of the module's subsystem spec in
  `docs/subsystems/` (for example "Nothing is built yet")
- for a `testing:fixtures` module, the "which doesn't exist yet" note in
  `docs/04-quality.md` ("Malware sample handling")
- the "only `core:model` and `core:common` exist so far" note in
  `.claude/rules/kotlin-engine.md`, if you created a pure module
- the **Status:** paragraph in `AGENTS.md`, and the module's row in its
  "Module map" (the Status column)
- `README.md` ("Status"), if it lists them

## 6. A Rust crate instead of a module

Nothing Rust is built yet. The `native/` workspace is planned
(`docs/06-native-code.md`, "Layout"): P0.10 creates it after spike S8.
`.claude/rules/rust-native.md` loads when you touch `native/**`.

1. **Check admission first.** Kotlin stays the default. Apart from
   P0.10's scaffold and its hello-JNI bridge, a workload moves to Rust
   only when all of A1–A6 hold (`docs/06-native-code.md`, "Admission
   criteria") and the evidence is in the roadmap task's `Note:` lines.
   If it isn't, stop and tell the user. If `native/` doesn't exist yet
   and the task isn't P0.10, stop too: the admitted task depends on
   P0.10, which creates the workspace.
2. **Pick the crate kind:**
   - **A core crate**, `native/crates/<name>`, mirrors the Gradle module
     it serves (`native/crates/apk` serves `engine:apk`). It inherits
     `[workspace.lints]`, so `unsafe` is forbidden. It doesn't depend on
     `jni` and does no I/O of its own: input arrives as byte slices or a
     `read_at`-style trait.
   - **A bridge crate**, `native/jni/<process>`, is a `cdylib`, one per
     process that loads native code: `native/jni/parser` builds
     `libaegis_parser.so`, which only `:parser` loads. Only bridge crates
     use `unsafe` and the `jni` crate. A bridge stays thin: argument
     checks, `catch_unwind`, calls into core crates, result encoding. A
     bridge for the main process or `:shield` needs its own ADR first.
   - No first-party C or C++. A third-party crate that compiles C or C++
     through `build.rs` needs the owner's approval. `libfuzzer-sys` has
     it, for `native/fuzz/` only, and is never linked into a shipped
     `.so` (approved by the owner on 2026-11-11).
3. **Create it.**
   - Add it to `members` in `native/Cargo.toml`. Its own `Cargo.toml`
     writes every dependency as `{ workspace = true }`, never with its
     own version, `git` or `path` source. The exact `=x.y.z` pins live in
     `[workspace.dependencies]` (`docs/02-dependency-policy.md`, "Rust
     crates").
   - A core crate sets `[lints] workspace = true`. A bridge crate sets the
     bridge lint table (`docs/06-native-code.md`, "Safety rules").
   - Every parser entry point is an ordinary function in the core crate.
     A cargo-fuzz target in `native/fuzz/` calls it, and so does a stable
     `cargo test` that replays every committed corpus file and runs a
     time-boxed property test (`docs/06-native-code.md`, "Gates").
     `native/fuzz/` is its own workspace root, with its own exact pins,
     `Cargo.lock` and `deny.toml` (which allows NCSA for fuzz-only
     crates such as `libfuzzer-sys`); its members still write
     `{ workspace = true }`.
   - A crate new to `native/Cargo.lock` follows
     `docs/02-dependency-policy.md` ("Rust crates"): review the
     `Cargo.lock` diff like a verification-metadata diff.
   - Never add `[patch]`, `[replace]`, `[source]` replacement, `paths`
     overrides, `[build] rustc`, `rustc-wrapper`,
     `rustc-workspace-wrapper` or `rustdoc`, `[target.<triple>] runner`,
     `[env]`, or a registry credential provider
     (`[registry] global-credential-providers`, `[credential-alias]`) to
     a Cargo manifest or `.cargo/config.toml`, a top-level `include` to
     Cargo configuration, or a `path` key to `rust-toolchain.toml`
     (`docs/02-dependency-policy.md`, "Configuration overrides"). These
     can swap a crate's source or run code, some even during `cargo tree`
     and `cargo metadata`. `[target.<triple>] linker` stays allowed: the
     Android targets need it.
4. **Wire the Kotlin side** (`docs/06-native-code.md`, "Layout"):
   - The pure module keeps the interface and the Kotlin reference
     implementation. It never declares `external fun` or calls
     `System.loadLibrary`, and `PURE_MODULES` doesn't change.
   - The JNI-backed implementation (the `external fun` declarations, the
     `System.loadLibrary` call, and the result decoder) goes in the
     Android adapter module that hosts the process. For `:parser`, P1.14
     decides which module that is. If P1.14 hasn't created it yet,
     P0.10's hello-JNI library is packaged in `app` and loaded from an
     isolated service declared only in `app`'s androidTest manifest; the
     first Rust-backed task moves it to `:parser`'s host module.
   - The decoder runs inside `:parser` and turns the result encoding into
     the plain feature structs; only those structs cross AIDL. It gets a
     Jazzer harness and malformed-encoding tests. The main process
     validates every AIDL result from `:parser` with limits and its own
     Jazzer harness.
   - The Kotlin reference implementation ships in release builds too, as
     the fallback: if the library fails to load, or `:parser` dies during
     a native call, the scanner re-runs that file once with the Kotlin
     reference in a fresh `:parser` (decided by the owner on 2026-11-11;
     `docs/06-native-code.md`, "Safety rules"). A caught Rust panic, where
     `:parser` survives and the bridge returns a status code, gets the
     same single re-run, and maps to a `RejectReason` only if the re-run
     also fails.
   - R8 needs a keep rule (or a Jetpack `@Keep`) for the JNI-backed class
     and all its native methods. Otherwise R8 can remove a native method
     that Kotlin never calls, `RegisterNatives` fails, and the library
     doesn't load (`docs/06-native-code.md`, "Toolchain and build").
   - The `.so` reaches the APK through the planned `aegis.android.rust`
     convention plugin (`docs/06-native-code.md`, "Toolchain and build"),
     never through a third-party Rust Gradle plugin. The NDK pin,
     `ndk.abiFilters` and `ndk.debugSymbolLevel` are set by convention
     plugins, never in a module's build file.
   - Fakes go in `testing:common`. Differential tests show that the Rust
     and Kotlin implementations give identical features and verdicts
     (A6).
5. **Verify** with the cargo gates (`docs/06-native-code.md`, "Gates"),
   which start with P0.10. Run them from `native/`, so that
   `rust-toolchain.toml` selects the pinned toolchain. Start with
   `cargo test --locked -p <name>`, then run the rest and report each
   actual result. A gate the workspace doesn't define yet is *not
   available yet*.

   ```bash
   cargo fmt --all --check
   cargo clippy --locked --workspace --all-targets -- -D warnings
   cargo test --locked --workspace
   cargo test --locked --workspace --exclude <each bridge crate> --target i686-unknown-linux-gnu
   cargo llvm-cov --locked --workspace --exclude <each bridge crate> --fail-under-lines 80
   cargo deny --locked check
   cargo vet --locked
   cargo deny --locked --manifest-path fuzz/Cargo.toml check
   cargo vet --locked --manifest-path fuzz/Cargo.toml
   ```

   The 32-bit run needs a 32-bit libc and linker (for example
   `gcc-multilib`), which CI installs. Locally it's optional: without
   them, report it as *not run* and say why. The last two check the fuzz
   workspace with its own configuration. Then run
   `./gradlew checkModuleGraph checkSourceRules` and
   `./gradlew assembleDebug assembleRelease` for the Kotlin side, and
   finish with `/pre-pr-check`.
6. **Update the docs:** `docs/06-native-code.md` ("Layout", and
   "Candidate workloads" if a workload's outcome changed), the subsystem
   spec of the module the crate serves, `docs/threat-model.md` ("B4.
   Review triggers": a new crate, a new bridge entry point, new `unsafe`,
   a new `build.rs` or proc-macro, or a change to `rust-toolchain.toml`,
   `.cargo/config.toml`, `deny.toml` or `supply-chain/**`), and the
   Status column of the
   `native/` row in the `AGENTS.md` "Module map".

Don't commit.
