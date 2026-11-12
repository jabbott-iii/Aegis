# 02 — Dependency policy

Aegis builds on the Android platform, AndroidX and other open-source
libraries. Dependencies are allowed under the rule below. This file says
what the rule covers, what to check before adding a dependency, and how the
build enforces it. Rust crates for native code are planned (ADR-0008,
*Proposed*) and have their own section ("Rust crates"). Third-party data has
its own record in `docs/data-sources.md`.

## The rule

> **Every dependency is declared in the version catalog, pinned by
> dependency verification, under a license on the allowlist, and free of
> analytics, ads and attribution code** (NFR-SEC-07, NFR-PRIV-02). Prefer
> platform or AndroidX APIs to a new library.

**Rust crates follow the same rule through Cargo** (planned: nothing Rust
exists yet). `[workspace.dependencies]` in `native/Cargo.toml` stands in for
the version catalog, the committed `native/Cargo.lock` with `--locked`
builds for dependency verification, and cargo-deny for the license check
and the forbidden categories ("Rust crates").

1. **Version catalog only.** Every dependency and plugin is declared in
   `gradle/libs.versions.toml`, with its version. Module build files never
   write inline `"group:artifact:version"` strings, and never declare file
   dependencies, which bypass the catalog and dependency verification.
2. **Convention plugins own the build settings.** The plugins in
   `build-logic/` own the SDK levels, the Kotlin and Compose settings, lint,
   detekt and test options. Module build files apply plugins and declare
   dependencies, nothing more. The SDK levels are catalog versions that only
   the convention plugins read (`docs/01-architecture.md`, "Convention
   plugins").
3. **Pinned and verified.** Gradle dependency verification checks every
   artifact on every Gradle run ("Dependency verification").
4. **Allowed licenses only** ("License allowlist").
5. **No tracking SDKs, and no SDK that makes network calls Aegis doesn't
   control** ("Forbidden dependencies").
6. **Restricted libraries stay in their modules** ("Restricted libraries"
   below).
7. **Never weaken a gate to get a build green.**
   - Never disable dependency verification or the license check.
   - Never add `-x test`, `lint { abortOnError = false }`, detekt
     baselines, or `@Suppress` to get a change through without the user's
     explicit approval.
   - The quality gates aren't configurable per module: never add
     baselines, suppressions or `ignoreFailures` in `QualityConventions.kt`.
   - For Rust (planned): never `#[allow]` a lint the workspace denies,
     never drop `--locked`, never add a configuration override that
     "Rust crates" forbids ("Configuration overrides"), and never add a
     license exception or a cargo-vet exemption without the owner's
     approval. The one documented `#[allow]` is the file-level
     `#![allow(clippy::print_stdout)]` in each `build.rs`, because
     `println!` is Cargo's only channel for `cargo:` instructions
     (`docs/06-native-code.md`, "Safety rules").
     Every ignored advisory needs a written reason, and `cargo update` is
     never run without reviewing the `Cargo.lock` diff ("Rust crates").

### Restricted libraries

Some library groups may be used only by the modules listed for them,
directly or transitively, outside tests. The list is
`ModuleGraphRules.RESTRICTED_GROUPS` in `ModuleGraph.kt`
(`build-logic/convention/`), and `checkModuleGraph` enforces it.

| Library group | Allowed only in | Why |
| :- | :- | :- |
| `com.google.crypto.tink` | `:core:security` | Only `core:security` touches the Keystore and Tink |
| `com.squareup.okhttp3` | `:intel:client`, `:shield:dns` | Only `intel:client` does network I/O for bundles. `shield:dns` owns the DoH upstream |

- On a compile classpath, a restricted group shows up only if some module
  exposes it as `api`, and that leak is itself a violation. On a runtime
  classpath, reaching the group through an allowed module is fine.
- `intel:client` (Phase 2) and `shield:dns` (Phase 3) don't exist yet. The
  rule is in place before them.
- The pure Kotlin/JVM modules (`engine:apk`, `engine:signatures`,
  `engine:heuristics`, `shield:dns`, `core:model`, `core:common`) use no
  Android library outside tests: no group under `androidx`, `com.android`,
  `com.google.android` or `org.robolectric`, and no Android module.
- `feature:*` modules never depend on each other.
- In Rust (planned), only the bridge crates under `native/jni/` may use the
  `jni` crate, and no crate may use the categories in "Forbidden
  dependencies" (`docs/06-native-code.md`, "Layout"). `checkModuleGraph`
  doesn't see Cargo, so `native/deny.toml`'s `[bans]` enforces both
  ("cargo-deny").

The full module rules are in `docs/01-architecture.md` ("Dependency
rules"). Keep the module-graph check passing.

## What counts as a dependency

| Kind | How the policy applies |
| :- | :- |
| A library, shipped or test-only, including a BOM | Declared in the catalog's `[libraries]` and checked by dependency verification. Shipped libraries are also checked against the license allowlist |
| A Gradle plugin | Declared in the catalog and verified like any library. The plugins `build-logic` uses are `[libraries]` entries, because they are implementation dependencies of the convention plugins, so module build files apply them only through the `aegis.*` plugin IDs |
| A file dependency | Not allowed in a declared configuration. `checkModuleGraph` fails, because a file dependency bypasses the version catalog and dependency verification. Use a catalog alias. AGP and Hilt add file dependencies to their own configurations, which the check doesn't count |
| Code bundled inside an artifact | licensee can't see it. Check its license by hand and cover it in the open-source notices, as for SQLCipher ("The SQLCipher exception") |
| Manifest entries a library merges in | Part of adding the library. A merged permission or exported component updates `docs/permissions-and-policy.md` ("Exported components and merged manifest entries") in the same change (`AGENTS.md` rule 11) |
| A Rust crate (planned), shipped or build-only | Declared once in its workspace root's `[workspace.dependencies]` (`native/Cargo.toml`, or `native/fuzz/Cargo.toml` for the fuzz targets) with an exact `=x.y.z` version, pinned by that workspace's committed `Cargo.lock`, and checked by cargo-deny and cargo-vet ("Rust crates"). A build-only crate (a proc-macro or a build-dependency) isn't linked into the `.so`, but it runs code on the build machine, so it is reviewed too |
| The Rust toolchain (planned) | An exact stable channel in `native/rust-toolchain.toml`. A bump is deliberate and reviewed like a dependency bump. The Gradle build never downloads a toolchain: it sets `RUSTUP_AUTO_INSTALL=0`. A dated nightly runs only the fuzz and Miri jobs, never a build that ships (`docs/03-platforms.md`, "Toolchain"). Its standard library is linked into every Rust `.so`, so a bump also re-checks "The toolchain exception" |
| The Android NDK (planned) | Pinned exactly in `gradle/libs.versions.toml` and read only by the convention plugins (AGP's `ndkVersion`), never by a module build file. It comes from the SDK manager, so Gradle dependency verification doesn't cover it (`docs/03-platforms.md`, "Toolchain"). Its LLVM runtime is linked into every Rust `.so`, so a bump also re-checks "The toolchain exception" |
| A Cargo host tool (planned) | cargo-deny, cargo-vet, cargo-llvm-cov, cargo-fuzz and a notices generator. Each is installed with `cargo install --locked <tool>@<exact version>`, or in CI with a SHA-pinned action that verifies checksums. Never `curl … \| sh`, and never from inside the Gradle build |
| A GitHub Action | Pinned by commit SHA. Dependabot proposes updates ("Updates") |
| Third-party data | Not a build dependency, but it has terms of its own ("Third-party data") |

### Third-party data

IOC feeds, blocklists, published crawler IP ranges, curated registries and
ML training datasets are listed in `docs/data-sources.md`, with their terms
and the date each was verified, before the intel pipeline ingests them.
Onboard a new source with `/add-intel-source`. *About › Data sources*
lists every shipped source with its license, and any CC-BY source must
appear there (FR-INTEL-05). Malware samples and raw training data never
enter this repository (`AGENTS.md` rule 12).

## Forbidden dependencies

- **Analytics, advertising, attribution and marketing SDKs** (NFR-PRIV-02,
  `AGENTS.md` rule 7).
- **Any SDK that makes network calls Aegis doesn't control.** By default
  the only traffic Aegis originates is intel downloads and the DNS upstream
  (NFR-PRIV-01). OkHttp is the only HTTP stack (`docs/01-architecture.md`,
  "Technology stack"), and only the modules in "Restricted libraries" may
  use it.
- **Crash reporting, unless the owner agrees first.** NFR-PRIV-02 allows it
  only as opt-in. It would need a `docs/privacy.md` update and a change to
  the Data safety mapping (`docs/permissions-and-policy.md`, "Data safety
  form"), so ask before adding one.
- **The same categories in Rust crates, and two more** (planned).
  `native/deny.toml` bans network, HTTP and TLS crates, crypto and hashing
  crates, memory-mapping and code-loading crates, and telemetry crates
  ("cargo-deny"): native code does no network I/O (`AGENTS.md` rule 7),
  hashing stays in Kotlin (`MessageDigest`), only `core:security` touches
  the Keystore and Tink, and native code never maps a passed file or
  loads a library itself (`docs/06-native-code.md`, "JNI bridge", "Safety
  rules"). A crash-reporting crate needs the owner's agreement first, as
  above ("Rust crates").

When Claude Code writes a `.gradle.kts`, `.gradle` or `.toml` file, the
`pre_tool_guard.py` hook matches these patterns, ignoring case:

| Patterns | Decision |
| :- | :- |
| `firebase-analytics`, `firebase-perf`, `play-services-ads`, `play-services-analytics`, `play-services-measurement`, `com.appsflyer`, `com.adjust.sdk`, `io.branch.sdk`, `com.facebook.android`, `com.mixpanel`, `com.amplitude`, `com.segment.analytics`, `com.flurry`, `com.applovin`, `com.unity3d.ads`, `com.ironsource`, `com.chartboost`, `com.google.android.ump` | Deny: an analytics, ads or attribution SDK, which NFR-PRIV-02 forbids |
| `firebase-crashlytics`, `io.sentry`, `com.bugsnag`, `com.instabug`, `ch.acra` | Ask: a crash-reporting SDK needs opt-in, a `docs/privacy.md` update and a Data safety update |

For a `Cargo.toml`, or a `cargo add` command, the hook also checks the
crates it adds. Its deny list matches four of the `[bans]` groups in
"Rust crates" ("cargo-deny"):

| Crates | Decision |
| :- | :- |
| The `[bans]` groups for network, HTTP and TLS; crypto and hashing; memory mapping and code loading; and telemetry, with their sub-crates, such as `hyper-util` or `openssl-sys` | Deny: native code does no network I/O (`AGENTS.md` rule 7), crypto, hashing, memory mapping or code loading (`docs/06-native-code.md`, "Safety rules"), and has no telemetry (NFR-PRIV-02) |
| `sentry` and its sub-crates | Ask: a crash-reporting crate, as for the SDKs above |

The patterns are a guardrail, not the rule. An SDK the hook doesn't list
is still forbidden if it falls in a category above.

## Before adding a dependency

1. **Look for a platform or AndroidX API first.**
2. **Check four things:**
   - a license on the allowlist, for the artifact and for anything bundled
     inside it
   - active maintenance
   - transitive size
   - any manifest permissions it merges in
3. **Pick a stable release.** Use current stable releases and avoid alphas
   in `engine:*` (`docs/01-architecture.md`, "Technology stack"). Tools
   stay on stable releases too: no alpha toolchain until it is needed and
   reviewed (ADR-0007). The one planned exception is the dated nightly
   Rust toolchain that runs only the fuzz and Miri jobs (ADR-0008).
   Candidates that the stack names, such as dexlib2 (spike S4), get the
   same license check.
4. **Check where it may go.** A pure module can't take an Android library,
   and a restricted group stays in its modules ("Restricted libraries").
5. **Declare it in `gradle/libs.versions.toml`** and reference the catalog
   alias from the module build file.
6. **Regenerate `gradle/verification-metadata.xml`** in the same change and
   review its diff ("Dependency verification").
7. **Update the docs in the same change** if the library merges in a
   permission or an exported component (`/add-permission`,
   `docs/permissions-and-policy.md`).
8. **Run the checks** (`./gradlew licensee checkModuleGraph`, then the
   build), and report what you ran and what it printed.

A Rust crate (planned) follows "Rust crates" ("Adding or updating a crate")
in place of steps 5, 6 and 8.

## License allowlist

Shipped dependencies may use only these licenses (`ALLOWED_SPDX` in
`QualityConventions.kt`, `build-logic/convention/`):

- `Apache-2.0`
- `MIT`
- `BSD-2-Clause`
- `BSD-3-Clause`

Adding a license needs the owner's approval.

- Every module convention plugin applies Cash App's licensee (`licensee`
  1.14.1 in the catalog), alongside detekt and ktlint.
- `./gradlew licensee` fails on a license outside the allowlist. CI runs it
  on every PR.
- The allowlist is project-wide, so most modules use only part of it, and
  licensee ignores the unused entries.

**Rust crates** (planned) are checked by cargo-deny instead, because
licensee sees only Gradle-resolved artifacts ("Rust crates"):

- A crate linked into a shipped `.so` uses the same four licenses.
- A build-time-only crate (a proc-macro or a build-dependency) may also
  use `Unicode-3.0` (decided by the owner on 2026-11-11). Such a crate runs
  on the build machine and isn't linked into the `.so`. The common case is
  `unicode-ident`, licensed `(MIT OR Apache-2.0) AND Unicode-3.0`, which
  proc-macro crates pull in through `proc-macro2`. cargo-deny allows
  `Unicode-3.0` only through a per-crate exception, and CI checks that no
  such crate is linked ("cargo-deny").
- A fuzz-only crate in `native/fuzz/` may also use `NCSA`. The owner
  approved `libfuzzer-sys`, licensed `(MIT OR Apache-2.0) AND NCSA`, for
  fuzzing only on 2026-11-11. It is never linked into a shipped `.so`,
  and the fuzz workspace's own `native/fuzz/deny.toml` allows `NCSA`
  ("Build-time code").
- The Rust standard library and the NDK's LLVM runtime are linked into
  every Rust `.so` but aren't crates, so cargo-deny can't see them. They
  are a documented exception ("The toolchain exception").
- Any other exception needs the owner's approval, per crate, like
  SQLCipher's.

### The SQLCipher exception

`net.zetetic:sqlcipher-android` is licensee's one exception. Its POM names
only a license URL, so licensee can't match it to an SPDX ID. Its LICENSE
file (`github.com/sqlcipher/sqlcipher-android`) is BSD-3-Clause.

- The owner approved allowing exactly the version that was checked
  (2026-11-01). `allowDependency` in `QualityConventions.kt` pins the
  exception to `sqlcipher-license-checked` in the catalog, 4.20.0 today,
  the same as `sqlcipher`.
- When you upgrade SQLCipher, re-read its LICENSE, then bump that entry.
  Until then, licensee fails.
- BSD-3-Clause also requires the copyright notice in the app's
  documentation, so include it in the open-source notices before release
  (Phase 7, "Open-source notices" below).
- The AAR also bundles code that licensee can't see:
  - SQLite (public domain)
  - libtomcrypt, as the crypto provider (license still to be checked)
  - a Java layer forked from AOSP (probably Apache-2.0)

### The toolchain exception

**Planned:** it applies from the first Rust library (decided by the owner
on 2026-11-11). Two parts of the toolchain are linked into every Rust
`.so` without being crates, so neither cargo-deny nor licensee sees them:

- the Rust standard library, whose Unicode tables are `Unicode-3.0`, as
  the toolchain's `COPYRIGHT-library` file states
- the NDK's LLVM runtime, linked in statically: libunwind and the
  compiler-rt builtins, under `Apache-2.0 WITH LLVM-exception`

Neither `Unicode-3.0` nor `Apache-2.0 WITH LLVM-exception` is on the
allowlist, so both parts are a documented exception:

- Re-check them by hand on every Rust or NDK bump, against the new
  toolchain's `COPYRIGHT-library` file and the new NDK's notices
  ("Updates").
- Their notices go in the *Open-source licenses* screen (P7.4;
  "Open-source notices for crates").

The owner's decision for build-only `Unicode-3.0` crates ("License
allowlist") is separate, and stays as it is.

### Open-source notices

**Planned for Phase 7.** An *Open-source licenses* screen, generated from
licensee's `artifacts.json`.

- BSD-3-Clause requires the copyright notice, conditions, and disclaimer in
  binary distributions.
- Apache-2.0 requires its license text and any NOTICE contents.
- The screen also covers what licensee can't see: SQLCipher bundles SQLite
  (public domain), libtomcrypt, and a Java layer forked from AOSP.
- licensee's `artifacts.json` covers only Gradle artifacts. The Rust
  crates linked into a `.so` come from a Cargo-side notices generator,
  the Rust standard library's notices from the pinned toolchain's
  `share/doc/rust/COPYRIGHT-library.html`, and the NDK's LLVM runtime's
  from the pinned NDK's notices ("The toolchain exception"), all merged
  into the same screen (planned; "Open-source notices for crates").

### The project's own license

Not chosen yet (`docs/00-overview.md`, "Open decisions" #7), and there is
no LICENSE file. The choice affects contributions and how third-party data
is redistributed.

## Dependency verification

`gradle/verification-metadata.xml` records a SHA-256 checksum for each
artifact, and Gradle checks what it resolves against it on every run,
locally and in CI (NFR-SEC-07). Verification is strict: the build should
download nothing that a person hasn't reviewed (ADR-0007).

Regenerate the metadata after any dependency change, in the same change.
Run the CI task set with `--write-verification-metadata sha256` from an
**empty Gradle home**, then review the diff. Every new artifact needs a
reason to be there.

A warm Gradle cache isn't enough. Gradle reuses metadata it parsed in
earlier builds, so it doesn't record every parent POM, BOM, or Gradle
module file that a cold cache fetches and verifies. CI always starts cold,
so metadata written from a warm cache can pass locally and fail on GitHub.
That is exactly what broke CI until 2026-11-07.

```bash
export GRADLE_USER_HOME="$(mktemp -d)"   # a cold cache, like CI's
./gradlew --no-configuration-cache --write-verification-metadata sha256 \
  checkModuleGraph checkSourceRules :build-logic:convention:test \
  assembleDebug assembleRelease assembleDebugAndroidTest \
  test lint detekt ktlintCheck licensee koverVerify classes
```

- `classes` covers CodeQL's build (`assembleDebug classes`).
- The empty home has no downloaded JDK, so point `JAVA_HOME` at a JDK 21
  (`docs/03-platforms.md`, "Toolchain").
- Then prove it: run the same tasks again from a second empty Gradle home,
  without `--write-verification-metadata`. Strict verification must pass and
  leave the file unchanged.
- Check each new hash against the checksum its repository publishes (Maven
  Central and Google Maven publish a SHA-1 next to each file).

- With a device or emulator attached, also run `connectedDebugAndroidTest`
  the same way, so that the test-platform artifacts get recorded.
- Gradle records only the artifacts it resolved, which on Linux means only
  the `linux` `aapt2` jar. When AGP changes, add the `osx` and `windows`
  `aapt2` jars for the new version by hand, and check each hash against the
  SHA-1 that Google Maven publishes.
- Never disable dependency verification to get a build green.

**Status (2026-11-08): fixed, and confirmed on GitHub.** The first CI and
CodeQL runs on GitHub failed. Dependency verification rejected BOM metadata
files (for example `bc-jdk18on-bom` 1.80.2, `guava-parent` 33.4.0-jre, and
five `junit-bom` versions), because the metadata was written from a warm
cache. Regenerating it from an empty Gradle home added 15 metadata files (9
`.pom`, 6 `.module`, no libraries). Each one matches its repository's
published SHA-1. From a second empty Gradle home, CI's build job, CodeQL's
build, and `connectedDebugAndroidTest` then passed under strict verification,
and on 2026-11-08 CI on `main` passed on GitHub (`docs/roadmap.md`, P0.3).

### Repositories

The build plugins behind `build-logic` (AGP, KGP, detekt and the rest)
run with full privileges in every build, so repository content filters
limit each repository to the groups it must serve (ADR-0007). The filters
are in `settings.gradle.kts` and `build-logic/settings.gradle.kts`. Keep
the two files in step.

| Repository | Serves |
| :- | :- |
| Google Maven | Only `com.android.*`, `com.google.android.*`, `com.google.testing.platform.*` and `androidx.*` |
| Maven Central | Everything else |
| Gradle Plugin Portal | Only groups that it alone publishes: `org.jlleitschuh.gradle` (the ktlint plugin), plus `org.gradle.kotlin.*` for the plugins `build-logic`'s own build applies |

Module build files can't add repositories: the root settings use
`FAIL_ON_PROJECT_REPOS`.

## Rust crates

**Planned.** Nothing Rust exists yet: the `native/` Cargo workspace
arrives with P0.10, which starts only when a workload is admitted under
ADR-0008 (*Proposed*). These are the full supply-chain rules for its
crates; `docs/06-native-code.md` ("Supply chain") summarizes them, and
"Layout" there describes the workspace.

Gradle dependency verification and licensee see only Gradle-resolved
artifacts, so each Gradle control has a Cargo counterpart. Gradle
verification doesn't cover the Rust toolchain, the NDK or the Cargo host
tools either; "What counts as a dependency" says how each is pinned.

| Gradle | Cargo |
| :- | :- |
| `gradle/libs.versions.toml` | `[workspace.dependencies]` in `native/Cargo.toml`, with exact `=x.y.z` versions |
| `gradle/verification-metadata.xml` | `native/Cargo.lock`, committed, and `--locked` on every cargo command |
| Repository content filters | `deny.toml` `[sources]`: crates.io only |
| licensee and the license allowlist | `deny.toml` `[licenses]` |
| "Forbidden dependencies" | `deny.toml` `[bans]` |
| No counterpart | cargo-vet audits in `native/supply-chain/` |

### Pinning and the lockfile

- `native/Cargo.lock` is committed. It records a SHA-256 checksum for
  every crate, and Cargo rejects a download whose checksum doesn't match.
  It is Cargo's counterpart of `gradle/verification-metadata.xml`.
- Every cargo command, in CI and in the Gradle task, runs with `--locked`,
  which fails if `Cargo.lock` is missing or would change. The alternative
  is `cargo fetch --locked`, then `--frozen` (`--locked` plus
  `--offline`).
  - The scheduled fuzz job runs `cargo fetch --locked`, then
    `cargo fuzz run` with `CARGO_NET_OFFLINE=true`, so nothing new
    resolves even if cargo-fuzz doesn't pass `--locked` through to Cargo.
    P0.10 confirms the flags (`docs/06-native-code.md`, "Gates").
- Review a `Cargo.lock` diff like a verification-metadata diff: every new
  crate or version needs a reason to be there.
- `[workspace.dependencies]` is the counterpart of the version catalog.
  Each crate is declared once in its workspace root, with an exact
  `=x.y.z` version: `native/Cargo.toml`, or `native/fuzz/Cargo.toml` for
  the fuzz workspace, which has its own committed `Cargo.lock`
  (`docs/06-native-code.md`, "Layout"). Member crates write
  `{ workspace = true }`, never a version, `git` or `path` source of
  their own.
- A checksum proves that a crate hasn't changed since it was locked, not
  that it is safe to use: neither Cargo nor crates.io checks signatures.
  The cargo-vet audits cover that ("cargo-vet").

### Sources

Crates come from crates.io only. `deny.toml` `[sources]` denies unknown
registries and git sources. cargo-deny only warns about them by default,
so `deny.toml` sets both to deny.

### Configuration overrides

Some Cargo and rustup settings change where crates come from or which
programs Cargo runs, some of them even during `cargo tree` and
`cargo metadata`. They are forbidden in `native/` and in `spikes/`
(approved by the owner on 2026-11-11; the extra keys below were added on
2026-11-12 as stricter settings). The repository root has no
`.cargo/config.toml` and no `rust-toolchain.toml` at all, because Cargo
also reads the `.cargo/config.toml` of every directory above the one it
runs in, and rustup uses a root `rust-toolchain.toml` wherever no nearer
one exists. The forbidden settings are:

- in a Cargo manifest or a `.cargo/config.toml`:
  - `[patch]` and `[replace]`
  - `[source]` replacement
  - `paths` overrides
  - `rustc`, `rustdoc`, `rustc-wrapper` and `rustc-workspace-wrapper`
    under `[build]`
  - `runner` under `[target.<triple>]`. `linker` there stays allowed,
    because the Android targets need it
  - registry credential providers: `global-credential-providers` under
    `[registry]`, and `[credential-alias]`
  - `[env]`
  - a top-level `include`, which loads further configuration files
- in a `rust-toolchain.toml`: a `path` key

The post-edit hook warns on these keys under `native/` and `spikes/`,
and on any of those files at the repository root ("Enforcement"). Any change to
`rust-toolchain.toml`, `.cargo/config.toml`, `deny.toml` or
`supply-chain/**` is a review trigger (`docs/threat-model.md`, "B4.
Review triggers").

### cargo-deny

`native/deny.toml` configures four checks, and `cargo deny --locked check`
runs them (`docs/06-native-code.md`, "Gates"). The fuzz workspace has its
own `native/fuzz/deny.toml`, checked the same way:

- **`[licenses]`** allows exactly `ALLOWED_SPDX` ("License allowlist").
  `Unicode-3.0` never goes in that list, because it would also admit
  `Unicode-3.0` crates linked into the `.so`, such as `icu_properties`.
  Each build-only crate (a proc-macro or a build-dependency) that needs
  it, such as `unicode-ident`, gets its own `[[licenses.exceptions]]`
  entry, under the owner's decision of 2026-11-11. `include-build` keeps
  its default, `true`, so build dependencies are checked too. Other
  exceptions need the owner's approval, per crate, like SQLCipher's ("The
  SQLCipher exception").
  - `native/fuzz/deny.toml` also allows `NCSA`, for fuzz-only crates such
    as `libfuzzer-sys` ("Build-time code").
  - The Rust standard library and the NDK's LLVM runtime aren't in the
    graph, so cargo-deny can't check them. "The toolchain exception"
    covers them.
- **`[advisories]`:** the RustSec advisory database. Yanked crates are
  denied (cargo-deny's default only warns), and every ignore needs a
  written reason.
- **`[bans]`** denies the categories in "Forbidden dependencies". The
  planned list includes at least:
  - network, HTTP and TLS: `reqwest`, `hyper`, `ureq`, `isahc`, `curl`,
    `surf`, `attohttpc`, `rustls`, `native-tls`, `openssl`, `socket2`,
    `mio`, `tokio`, `async-std`, `h2`, `h3`, `quinn`, `tungstenite`,
    `http`, and the `hickory-*` and `trust-dns-*` crates
  - crypto and hashing: `ring`, `aws-lc-rs`, `boring`, `sha1`, `sha2`,
    `md-5` and `blake3`
  - memory mapping and code loading: `memmap2` and `libloading`
    (`docs/06-native-code.md`, "JNI bridge", "Safety rules")
  - telemetry: `opentelemetry`, `segment` and `posthog`
  - `jni`, except as a direct dependency of the bridge crates, through
    cargo-deny's `wrappers` ("Restricted libraries")

  `pre_tool_guard.py` denies the first four groups in a `Cargo.toml`
  ("Forbidden dependencies"). Neither list ever bans a crate that `jni`
  needs, such as `log`, `cesu8`, `combine` or `thiserror`. `log` in
  particular stays allowed: nothing in Aegis installs a logger, so its
  calls do nothing. A ban sees crates, not code, so it can't stop a crate
  from using `std::net` or `std::process` itself.
- **`[sources]`:** crates.io only ("Sources").

**Build-only check.** The license exceptions are per crate, not per kind
of use, so CI also checks that no crate with a `Unicode-3.0` exception is
linked into a shipped `.so`. For each such crate and each Android target,
this finds nothing:

```bash
cargo tree --locked -e normal,no-proc-macro --target <triple> -i <crate>
```

P0.10 confirms these mechanisms (the per-crate exceptions, `wrappers` and
this check) against the cargo-deny and Cargo docs.

### cargo-vet

`native/supply-chain/` holds cargo-vet's audits, imports and config.

- It imports audits from Google, Mozilla and the Bytecode Alliance.
  Imports aren't transitive.
- Crates linked into a shipped `.so` need `safe-to-deploy`. Build and dev
  crates need `safe-to-run`.
- CI runs `cargo vet --locked`, which uses the recorded imports instead of
  fetching them.
- The fuzz workspace, with its own `Cargo.lock`, is vetted with its own
  configuration (`docs/06-native-code.md`, "Gates").
- A new exemption needs the owner's approval.

### Build-time code

`build.rs` scripts and proc-macros run on the build machine, locally and
in CI, and Cargo doesn't sandbox them. On 2026-08-20 the Rust Security
Response Team confirmed that the crate `proc-macro1` had a build script
that downloaded a malicious payload.

- A new `build.rs` or proc-macro, in a dependency or in an Aegis crate, is
  reviewed.
- One that compiles C or C++ needs the owner's approval. Aegis itself has
  no C or C++ code (`docs/06-native-code.md`, "Layout").
- The owner approved one on 2026-11-11, for fuzzing only:
  `libfuzzer-sys`, whose `build.rs` compiles libFuzzer's C++ sources. It
  is allowed only in `native/fuzz/`, and is never linked into a shipped
  `.so`. Its license is `(MIT OR Apache-2.0) AND NCSA`, so
  `native/fuzz/deny.toml` allows `NCSA` for fuzz-only crates ("License
  allowlist"), and cargo-deny and cargo-vet check `native/fuzz/` with its
  own configuration.

### Adding or updating a crate

1. **Rust only where ADR-0008 admits it** (`docs/06-native-code.md`,
   "Admission criteria").
2. **Check the crate:**
   - its license, and whether it is linked into the `.so`, build-only or
     fuzz-only ("License allowlist")
   - RustSec advisories
   - active maintenance
   - its `unsafe` code, and any `build.rs` or proc-macro ("Build-time
     code")
   - the features it enables, and its size per ABI, which counts toward
     NFR-SIZE-01
3. **Declare it once** in `[workspace.dependencies]`, with an exact
   `=x.y.z` version, and reference it with `{ workspace = true }`.
4. **Update `native/Cargo.lock`** in the same change and review its diff.
   Never run `cargo update` without reviewing the result.
5. **Cover it in cargo-vet:** an imported audit or one recorded in
   `native/supply-chain/` ("cargo-vet").
6. **Run the checks** (`cargo deny --locked check`, `cargo vet --locked`,
   and `cargo tree --locked` to review the graph), and report what you ran
   and what it printed.

Dependabot's `cargo` and `rust-toolchain` entries arrive with P0.10
("Updates"). Once the pinned toolchain is 1.100 or later,
`native/.cargo/config.toml` also sets a cooldown:

```toml
[registry]
global-min-publish-age = "7 days"
```

Cargo then resolves only versions published at least a week earlier, and
versions already in `Cargo.lock` stay allowed. The beta Cargo book
documents the setting as respected from 1.100; confirm it in the 1.100
release notes first.

### Open-source notices for crates

licensee's `artifacts.json` covers only Gradle artifacts, so the Rust side
needs its own sources for the *Open-source licenses* screen (P7.4;
"Open-source notices"):

- The crates linked into each `.so` come from a Cargo-side notices
  generator (for example cargo-about; check its license before using it).
- The Rust standard library is linked into every `.so`, but it isn't in
  Cargo's dependency graph, so such a generator doesn't see it. Its
  notices come from the pinned toolchain's
  `share/doc/rust/COPYRIGHT-library.html`, which the `rustc` component
  ships, filtered to what the Android targets link ("The toolchain
  exception").
- The NDK's LLVM runtime, linked in statically (libunwind and the
  compiler-rt builtins), isn't in the graph either. Its notices come from
  the pinned NDK's notices ("The toolchain exception").
- All three are merged into that one screen.

## Updates

Dependabot (`.github/dependabot.yml`) opens update PRs every week:

- **Gradle**, from the root directory, with at most 5 open PRs. AndroidX
  updates (`androidx.*`) are grouped, and so are Kotlin and KSP updates
  (`org.jetbrains.kotlin*`, `com.google.devtools.ksp*`).
- **GitHub Actions.**

Dependabot doesn't regenerate `gradle/verification-metadata.xml`, so a
Gradle update PR fails CI until someone reviews the new artifacts and
regenerates the metadata in the same PR. That review step is intended.

**Planned (P0.10):** Dependabot's `cargo` and `rust-toolchain` ecosystems,
for both workspace roots (directories `/native` and `/native/fuzz`), each
with a cooldown. Not before P0.10, because `native/` doesn't exist yet. A
crate update PR gets the same review as a Gradle one: the `Cargo.lock`
diff, then cargo-deny and cargo-vet ("Rust crates").

Some upgrades need a manual step:

- **SQLCipher:** re-read the new version's LICENSE, then bump
  `sqlcipher-license-checked` ("The SQLCipher exception").
- **AGP:** add the `osx` and `windows` `aapt2` jars by hand ("Dependency
  verification").
- **Rust toolchain** (planned): bump the exact channel in
  `native/rust-toolchain.toml` on purpose, review it like a dependency
  bump, and move `rust-version` with it (`docs/03-platforms.md`,
  "Toolchain"). Re-check the new toolchain's `COPYRIGHT-library` file
  ("The toolchain exception").
- **NDK** (planned): bump the catalog entry on purpose, and re-check the
  new NDK's notices for its LLVM runtime ("The toolchain exception").

### Pins with a reason

Comments in the catalog explain these entries. Read the comment before you
change one.

| Catalog entry | Value | Why |
| :- | :- | :- |
| `sqlcipher-license-checked` | 4.20.0 | The `sqlcipher-android` version whose LICENSE was last read (BSD-3-Clause). Change it only after re-reading the license of the version in `sqlcipher` |
| `detekt-kotlin` | 2.0.21 | detekt 1.23.x runs on the Kotlin compiler it was built with, not the project's Kotlin (2.4.21). `QualityConventions.kt` forces this version on the `detekt` configuration |
| `androidx-test-espresso` | 3.7.0 | Compose `ui-test` pulls Espresso 3.5, which breaks on API 37 (`InputManager.getInstance` was removed) |
| `sdk-compile`, `sdk-target`, `sdk-min` | 37, 37, 29 | SDK levels (ADR-0007). The convention plugins read them, never module build files |
| `jvm-target` | 17 | All modules compile to Java 17 bytecode (ADR-0007) |

P0.10 (planned) adds the NDK version to the catalog, with a comment
(proposed: r30 LTS, `30.0.16248370`; S8 confirms it). The Rust toolchain
is pinned in `native/rust-toolchain.toml` instead, and the linker targets
API 29, the minSdk. `docs/03-platforms.md` ("Toolchain") has both.

The Gradle daemon runs on JDK 21 (`gradle/gradle-daemon-jvm.properties`),
because detekt 1.23 can't start on JDK 25 (`docs/03-platforms.md`,
"Toolchain").

## Enforcement

| Check | What it enforces | Where it runs |
| :- | :- | :- |
| Gradle dependency verification | Every resolved artifact matches `gradle/verification-metadata.xml` | Every Gradle run, locally and in CI |
| `./gradlew licensee` | The license allowlist, and the SQLCipher pin | CI ("License allowlist" step in `.github/workflows/ci.yml`) |
| `./gradlew checkModuleGraph` | Declared dependencies and resolved production classpaths: no file dependencies, `feature:*` modules never depend on each other, no Android library in a pure module, restricted groups stay in their modules. Checking resolved classpaths means a rule can't be bypassed through a transitive dependency | CI ("Module graph and source rules" step) |
| `./gradlew :build-logic:convention:test` | Tests for those checks | CI ("Build-logic tests" step) |
| `cargo deny --locked check` (planned, P0.10) | Licenses, bans, advisories and sources for Rust crates ("Rust crates"), in `native/` and, with its own `deny.toml`, in `native/fuzz/` | CI, once `native/` exists |
| `cargo tree --locked -e normal,no-proc-macro -i <crate>` per excepted crate and Android target (planned, P0.10) | No crate with a `Unicode-3.0` license exception is linked into a `.so` ("cargo-deny") | CI, once `native/` exists |
| `cargo vet --locked` (planned, P0.10) | Every crate is audited or covered by an imported audit, in both workspaces | CI, once `native/` exists |
| `--locked` on every cargo command, and an offline fuzz run (planned, P0.10) | `native/Cargo.lock` and `native/fuzz/Cargo.lock` don't change during a build or a fuzz run ("Pinning and the lockfile") | CI and the `aegis.android.rust` Gradle task |
| `.claude/hooks/pre_tool_guard.py` | Denies analytics, ads and attribution SDKs; asks before crash-reporting SDKs. In a `Cargo.toml` or a `cargo add` command, denies the crates of four `[bans]` groups (network, HTTP and TLS; crypto and hashing; memory mapping and code loading; telemetry) and asks before a crash-reporting crate. Asks before a cargo command without `--locked` or `--frozen` that resolves dependencies (such as `build`, `test` or `tree`) or runs `cargo deny`, `cargo vet` (`cargo vet fmt` included) or `cargo ndk`, and before `cargo deny init`. Denies a Bash command that pipes a download into a shell | Claude Code, before a tool writes a `.gradle.kts`, `.gradle` or `.toml` file, or runs a Bash command |
| `.claude/settings.json` | Asks before `cargo add`, `cargo update`, `cargo install`, `cargo publish` and `rustup`, and before the cargo-vet subcommands that write audits, exemptions or imports, such as `certify`, `add-exemption` and `import` | Claude Code, before a Bash command |
| `.claude/hooks/post_edit_checks.py` | Warns about inline dependency coordinates in Gradle build files (not `settings.gradle.kts`); about a dependency in a `Cargo.toml` under `native/` or `spikes/` that uses `git =` or doesn't use `workspace = true` (except a workspace root's `[workspace.dependencies]`); under the same two directories, about the keys "Configuration overrides" forbids; and about any `.cargo/config.toml` or `rust-toolchain.toml` at the repository root | Claude Code, after an edit |
| `.claude/rules/build-and-dependencies.md` | Loads these rules for agents | Claude Code, when it touches `**/*.gradle.kts`, `gradle/**`, `build-logic/**`, `.github/workflows/**`, or, anywhere under `native/` (the fuzz workspace included), a Cargo manifest, `Cargo.lock`, `rust-toolchain.toml` or `deny.toml`, or a file under `.cargo/` or `supply-chain/` |
| `.claude/rules/rust-native.md` | Loads the Rust rules for agents, these supply-chain rules included | Claude Code, when it touches `native/**`, or a `.rs` file, Cargo manifest, `Cargo.lock`, `rust-toolchain.toml` or `.cargo/` file under `spikes/` |
| Dependabot | Weekly update PRs, which must pass dependency verification. The `cargo` and `rust-toolchain` entries arrive with P0.10 | GitHub |

The hooks are guardrails, not a security boundary. CI gates and code
review remain the enforcement points. Release signing and CI secrets are
covered in `docs/05-release.md` ("Signing and secrets").
