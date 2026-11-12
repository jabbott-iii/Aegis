---
name: run-spike
description: Use when asked to start, run, or record a Phase 0 technical spike (S1–S8 in docs/roadmap.md). Plans, runs, and writes up the spike, then feeds its outcome back into the ADRs and specs.
argument-hint: "<spike-id, e.g. S1>"
arguments: [spike]
disable-model-invocation: true
---

# Run a spike

Spike: `$spike`

A spike answers one platform question with evidence. Its code is
throwaway. Its write-up is what gets kept.

## 1. Frame it

1. Read the `$spike` task in `docs/roadmap.md` ("Phase 0 — Foundations
   and technical spikes"): the question, what it blocks, and its pass
   criteria.
2. Read every doc section that references `$spike`
   (`grep -rn "$spike\b" docs/`), so you know exactly which decisions and
   UI claims depend on it.
3. Create `docs/spikes/$spike-<short-slug>.md` from
   [template.md](template.md). Fill in the question, the pass criteria,
   and the method **before** writing any code.

## 2. Build the experiment

- Put spike code in `spikes/$spike-<slug>/` (a standalone Gradle module
  or app). S8 and S4's Rust arm may add a Cargo workspace in the same
  directory.
- Work on a branch named `spike/$spike-<slug>`, and tell the user to
  create it if it doesn't exist. Don't create branches or commit
  yourself.
- Production modules must never import spike code. It still follows the
  security rules in `AGENTS.md` ("Non-negotiable rules"): no TLS
  interception, no live malware, no secrets.
- Spike Rust also follows `docs/06-native-code.md` ("Safety rules"): no
  network I/O, no logging, and no crypto, hashing or telemetry crates.
  `.claude/rules/rust-native.md` loads for Rust and Cargo files under
  `spikes/`, and the post-edit hook's Rust checks apply there as under
  `native/`: `unsafe` belongs only in a bridge crate, which is any crate
  under a directory named `jni`. Host tools come from
  `cargo install --locked <tool>@<exact version>`, with the user's OK
  first, never from `curl … | sh` or from inside the Gradle build. On the
  owner's 15 GB machine, cap Cargo jobs (`CARGO_BUILD_JOBS`) and build
  one ABI at a time, so that Gradle and the emulator still fit.
- Spike crates follow `docs/02-dependency-policy.md` ("Rust crates"),
  although `deny.toml` and cargo-vet don't exist yet: crates.io only, a
  `Cargo.lock` kept with the spike code, and `--locked` on every cargo
  command once it exists (the guard hook asks before one that has neither
  `--locked` nor `--frozen`). No `[patch]`, `[replace]`, `[source]`
  replacement, `paths` overrides, `[build] rustc`, `rustc-wrapper`,
  `rustc-workspace-wrapper` or `rustdoc`, `[target.<triple>] runner`,
  `[env]`, or registry credential providers
  (`[registry] global-credential-providers`, `[credential-alias]`) in a
  Cargo manifest or `.cargo/config.toml`, no top-level `include` in Cargo
  configuration, and no `path` key in `rust-toolchain.toml`
  ("Configuration overrides"); `[target.<triple>] linker` stays allowed.
  Before the first build, show the user each new crate and whether it has
  a `build.rs` or is a proc-macro ("Build-time code"). A crate that
  compiles C or C++ needs the owner's approval.
- Instrument the experiment with timings, memory, battery stats, and
  logs, so the results are numbers and not impressions. For native code,
  measure peak memory including native allocations, with the same metric
  for both implementations (for example PSS from `dumpsys meminfo`, or
  memcg anonymous memory plus swap), not the Java heap alone, and the
  `.so` size per ABI.
- **S8 (Rust build integration and JNI bridge)** builds its hello-JNI
  `cdylib` through a prototype of the in-repo `aegis.android.rust`
  plugin approach, never a third-party Rust Gradle plugin
  (`docs/06-native-code.md`, "Toolchain and build"). It loads the
  library in an `isolatedProcess` service on API 29 and API 37 emulators
  and a 16 KB page-size emulator image, and its write-up,
  `docs/spikes/S8-<slug>.md`, answers every question in the task's `Do`
  line. It also checks that the prototype task sets
  `RUSTUP_AUTO_INSTALL=0` and fails with a message naming the pinned
  toolchain when it isn't installed, so a Gradle build never downloads a
  toolchain.
- **S4's Rust arm** is a throwaway Rust prototype measured next to
  dexlib2 and the custom Kotlin parser, against A3
  (`docs/06-native-code.md`, "Admission criteria"): the same corpus,
  through the same Kotlin entry point, so JNI marshalling and copies
  count, with Jetpack Microbenchmark for the kernel and Macrobenchmark
  for the end-to-end path. S4 proposes the peak-memory metric for
  NFR-PERF-04, and the owner confirms it. S4 also records which provider
  serves `MessageDigest` SHA-256 and the inflate throughput, so A2 has
  data. The prototype lives in the spike's own code and is built with
  plain Cargo (or cargo-ndk) outside Gradle, so it doesn't need S8. Say
  in the write-up's Method how it was built.

## 3. Run it

- Cover the device matrix that the pass criteria require
  (`docs/04-quality.md`, "Device matrix").
- Where a physical device run is needed, give the user exact steps and
  commands, and record their results. **Never invent measurements.**
- Record raw results in the spike doc's results table, with the device,
  OS, build, and date.

## 4. Decide and propagate

1. State the outcome against each pass criterion: pass, fail, or
   inconclusive (with what's missing).
2. Update every affected doc:
   - **The ADRs the spike tests** (`docs/decisions.md`; for example
     ADR-0003 is validated in S1–S3, and ADR-0008 in S4 and S8): the
     outcome makes each *Accepted* or *Rejected*, or calls for a
     revision. Only the owner accepts an ADR, so put the outcome to them,
     and once they decide, change its `Status` line, its row in the index
     table at the top of `docs/decisions.md`, and the status line above
     that table. A still-*Proposed* ADR that the owner revises is edited
     in place with a dated note (`/record-decision`, step 4).
   - **The spec sections that waited on this spike.** For example, S3
     decides the AI Crawler Shield copy, and S2 sets the route cap.
   - **For S8 and S4's Rust arm:** `docs/06-native-code.md` ("Open
     questions", and "Candidate workloads" if an expected outcome
     changed). Add `Note (from S8): …` lines under P0.10 with the pins
     and numbers S8 chose, and `Note (from S4): …` lines under P6.1 with
     the Rust arm's result against A3. If Rust is chosen for P6.1, it
     depends on P0.10.
   - **The spike's task in `docs/roadmap.md`:** indented `Note:` lines
     with the outcome and the key numbers. Tick its box only as
     `AGENTS.md` ("Definition of done for a roadmap task") allows.
   - **`docs/roadmap.md` and `docs/00-overview.md` ("Scope estimate"),**
     if estimates or scope changed.
   - **`docs/00-overview.md` ("Top risks and mitigations"),** for new
     risks.
3. Summarize for the user: the outcome, its evidence, what it unblocks,
   and any new risks. Don't commit.
