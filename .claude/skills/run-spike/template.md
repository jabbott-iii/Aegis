# Spike S<n> — <title>

- **Status:** Planned | Running | Complete
- **Owner:** <name>
- **Dates:** <start> – <end>
- **Blocks:** <phases / requirement IDs / ADRs>
- **Branch / code:** `spike/S<n>-<slug>` · `spikes/S<n>-<slug>/`

## Question

<One sentence, copied from the spike's task in docs/roadmap.md.>

## Pass criteria

| # | Criterion (from docs/roadmap.md) | Threshold |
| :- | :- | :- |
| 1 | | |

## Method

- **Setup:** <devices, OS versions, builds, network conditions>
- **Procedure:** <numbered steps that someone else could repeat>
- **Measurements:** <what is measured, with which tool, and how many runs>
- **Native code (S4's Rust arm, S8):** <the Rust toolchain, NDK and target
  versions, and the build profile; delete this line for other spikes>

## Results

| Device | OS / build | Network | Metric | Value | Runs | Date |
| :- | :- | :- | :- | :- | :- | :- |
| | | | | | | |

Raw logs and traces: <path or attachment reference>. Keep large binaries
out of the repo. For native code, record peak memory including native
allocations, not the Java heap alone. Use the same metric for both
implementations and name it (for example PSS from `dumpsys meminfo`, or
memcg anonymous memory plus swap); S4 proposes the metric for
NFR-PERF-04. Also record the `.so` size per ABI.

## Outcome

| # | Criterion | Result | Evidence |
| :- | :- | :- | :- |
| 1 | | Pass / Fail / Inconclusive | |

## Decision and follow-ups

- **Decision:** <what we will do>
- **ADR updates:** <ADR-NNNN → Accepted / Rejected / revised in place, as the owner decides>
- **Spec updates:** <files and sections>
- **New risks:** <if any; add them to docs/00-overview.md, "Top risks and mitigations">
