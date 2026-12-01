# Subsystem: `intel`

`aegis-intel` (`rust/crates/intel`) will read the signature bundle: the signed file of threat
intelligence that every check matches against. A bundle holds known-bad file hashes, package
names, certificate digests, domains, and URL patterns, plus the scam-message rules, the list of
known AI apps, the latest OS versions for the Device audit, and switches that turn heuristic
rules off. The crate will guarantee that it parses nothing in a bundle until both of the
bundle's signatures check out, that it never installs a bundle older than the one in use, and
that a refused bundle leaves the installed one untouched. ADR-0013 (verdicts are made on the
phone; only signature updates and Shield DNS leave it) and ADR-0014 (signature bundles are signed
with Ed25519 and verified before they are parsed) shaped it. Nothing here is built yet: the
spike in M0.5 chooses the sources and the host, M2.2 builds the format, its verification, and a
bundle shipped in the app, and M3.3 builds updates.

## Why this design

Aegis makes every verdict on the phone (ADR-0013), so the bundle is the whole of what it knows
about threats. That makes the bundle the most valuable thing for an attacker to forge: a fake one
could mark their malware clean, or flag every app and drive users away. Two design choices
follow:

- **Signatures before parsing.** HTTPS protects the download, but not against whoever controls
  the host. So each bundle carries Ed25519 signatures (Ed25519 is a widely used public-key
  signature scheme), and the app checks them against a public key built into the app before it
  reads a single field of the bundle. A parser bug can then only be reached with a bundle the
  owner signed.
- **Two keys.** A root key, kept offline, signs a signing key with an expiry date, and the signing
  key signs bundles (ADR-0014). If a signing key leaks, the owner signs a new one with the root,
  and apps accept it without an update.

Everyone who checks a link or scans a file uses the same bundle, so lookups must be fast and
take little memory. The format stores each kind of entry as a sorted array, which a binary
search reads without building any index at load time.

What it trades away: the bundle is only as current as its last download, and an app can't see a
threat that no source has reported. ADR-0013 accepts that in exchange for keeping every lookup
on the phone.

## Sources

The spike in M0.5 chooses the sources, checks each one's license and terms of use, and records
them in this table. Until then, these are candidates, not decisions:

| Candidate | What it offers | To check in M0.5 |
| :- | :- | :- |
| abuse.ch MalwareBazaar | Hashes of malware samples, tagged by platform and family | License, terms, and how many entries are for Android |
| abuse.ch URLhaus | URLs and domains that distribute malware | License, terms, and size |
| abuse.ch ThreatFox | Indicators of compromise, including domains and hashes | License, terms, and overlap with the other two |
| Published stalkerware indicators | Package names, certificates, and domains of stalkerware | Which list, its license, and how often it changes |
| The owner's own lists | Known AI apps, latest OS versions, scam-message rules, and rule switches | How they are reviewed before each release |

M0.5 also decides:

- where bundles are built and signed, and where the signing key is kept;
- where bundles are hosted, such as a release on GitHub, and how the app finds the newest one;
- how large a bundle is, measured from the chosen sources, against the download budget in
  `docs/00-overview.md` ("Budgets").

No source's raw feed reaches the app. The build step filters each feed to what a phone can use,
such as Android hashes and package names, removes duplicates, and writes one bundle.

## The bundle format

A bundle is one binary file, written in little-endian byte order, with a header, a table of
sections, the sections, and a fixed-size trailer that holds the signatures. M2.2 builds the
reader:

```text
header (fixed size)
  magic             8 bytes   "AEGISBND"
  format_version    u16       the reader refuses versions it doesn't know
  sequence          u64       grows by at least one with every bundle the owner publishes
  created           i64       epoch milliseconds
  section_count     u16
section table       section_count × (id u16, offset u64, length u64)
sections            each a sorted array of fixed-size records, plus a shared string table
trailer (fixed size)
  key_id            u32       which signing key this is
  key_public        32 bytes  the signing key's Ed25519 public key
  key_not_after     i64       the signing key's expiry, epoch milliseconds
  root_signature    64 bytes  the root key's signature over key_id, key_public, key_not_after
  bundle_signature  64 bytes  the signing key's signature over every byte before the trailer
```

| Section | Records | Used by |
| :- | :- | :- |
| File hashes | SHA-256, sorted, each with a metadata index | `scan` |
| Package names | Package names, sorted, each with a metadata index | `apk`, `scan` |
| Certificate digests | SHA-256 of a signing certificate, sorted, each with a metadata index | `apk` |
| Domains | Lowercase names in their ASCII (punycode) form, sorted, exact or with subdomains | `shield`, `content` |
| URL patterns | Host and path patterns, sorted by host | `content` |
| Protected domains | Often-imitated domains, such as banks and app stores, in ASCII form, sorted | `content` (lookalike links) |
| Link shorteners | Hosts of link-shortening services, sorted | `content` |
| Scam-message rules | Rule IDs with their patterns and categories | `content` |
| Prompt-injection phrases | Rule IDs with their phrase lists, for instructions aimed at AI assistants | `content` |
| Known AI apps | Names, official package names, and official certificate digests | `apk`, `audit` |
| Latest OS versions | The newest Android security patch and iOS version the owner has confirmed | `audit` |
| Audit thresholds | The oldest security patch and OS versions still accepted, and the risky permission combinations | `audit` |
| Rule switches | IDs of heuristic rules to turn off | every crate with heuristics |
| Metadata | Verdict, category, family name, and source for each indicator | every lookup |

- Each indicator's metadata gives its verdict and category (`docs/specs/core.md`, "Verdicts and
  findings"), so the bundle can mark one entry *Malicious* and another *Suspicious*. Entries from
  third-party feeds will be *Malicious* only when M0.5 finds the feed reliable enough; that
  decision is recorded here.
- The rule switches let the owner stop a misfiring heuristic, such as one in
  `docs/specs/apk.md`, "DEX heuristics", without an app update. A switch can only turn a rule
  off; it can't add a rule or raise a verdict.
- The reader checks that every section is sorted and free of duplicates when it loads the bundle,
  and refuses a bundle whose sections aren't, so a lookup's binary search is always correct.

```rust
pub struct Bundle { /* the verified bytes and the section table */ }

impl Bundle {
    pub fn sequence(&self) -> u64;
    pub fn created(&self) -> EpochMillis;
    pub fn file_hash(&self, sha256: &[u8; 32]) -> Option<Indicator>;
    pub fn package(&self, name: &str) -> Option<Indicator>;
    pub fn certificate(&self, digest: &[u8; 32]) -> Option<Indicator>;
    pub fn domain(&self, name: &str) -> Option<Indicator>; // checks the name and its parents
    pub fn known_ai_apps(&self) -> &[KnownAiApp];
    pub fn rule_enabled(&self, rule: &RuleId) -> bool;
}
```

## Verification

M2.2 builds verification as the only way to get a `Bundle`:

```rust
pub struct RootKey(/* the root's Ed25519 public key, built into the app */);

pub fn verify(
    bytes: Vec<u8>,
    root: &RootKey,
    now: EpochMillis,         // the device's clock, passed by the caller
    installed: Option<u64>,   // the sequence of the bundle in use
) -> Result<Bundle, IntelError>;
```

`verify` works in this order, and stops at the first failure:

1. Refuse a file larger than the size limit that M0.5 sets, or smaller than a header and a
   trailer.
2. Read the trailer, at its fixed position at the end of the file. This is the only part read
   before the signatures check out.
3. Check `root_signature` with the root key: the signing key must be one the root vouched for.
4. Check that `now` and `created` are both no later than `key_not_after`. The device's clock can
   be wrong, so checking `created` as well means a key past its expiry can't sign a bundle that
   claims to be older.
5. Check `bundle_signature` over every byte before the trailer with the signing key.
6. Only now parse the header: refuse an unknown `format_version`, and a `sequence` that isn't
   higher than `installed` (a rollback).
7. Parse the section table and the sections within their limits, and check that each section is
   sorted and free of duplicates.

- Ed25519 checks will come from a crate such as `ed25519-dalek`, and SHA-256 from one such as
  `sha2`. Neither is approved yet; M2.2 asks for them in the register in
  `docs/02-dependency-policy.md` (ADR-0007: ask before each third-party package, and keep a
  register).
- The private keys never appear in the repository, in CI logs, or in any document. The procedure
  for keeping them and for replacing a signing key is in `docs/05-release.md`.
- Test builds use test keys that the tests generate. A release build trusts only the root key
  that M0.5 creates, so a bundle signed with a test key can never load in a released app.

## Updates

- **The bundle in the app.** Each app build ships a bundle in its assets, verified like any other
  (M2.2). It is the bundle in use until an update arrives, and the fallback whenever the
  installed bundle can't be read.
- **Downloading** (M3.3). Before each scheduled scan, and when the user asks, the app downloads
  the newest bundle with a plain HTTPS request that carries no account, device ID, or app list
  (ADR-0013). M3.3 settles whether Dart or the platform code makes the request.
- **Installing** (M3.3). The download goes to a temporary file in the app's private storage, and
  `verify` checks it against the installed bundle's sequence. Only a verified bundle replaces the
  installed one, by renaming the new file over the old, so a failure at any point leaves the
  installed bundle in use.
- **Refusals.** A bundle with an unknown format version means the app is too old for it: the app
  keeps its bundle and tells the user an app update is needed. Any other refusal keeps the
  installed bundle, and the next update tries again.
- **Freshness.** Each report records the sequence of the bundle its scan used
  (`docs/specs/core.md`, "The report model"), and Home shows when the bundle was created
  (`docs/specs/app.md`).

## Invariants

1. `verify` reads nothing but the trailer until both signatures check out.
2. A bundle whose sequence isn't higher than the installed bundle's is never installed.
3. A refused or interrupted update leaves the installed bundle in use, unchanged.
4. A bundle with an unknown format version is refused.
5. A bundle signed by a key past its expiry, or with a `created` time after it, is refused.
6. Every section of a loaded bundle is sorted and free of duplicates, so every lookup is a
   correct binary search.
7. A rule switch can only turn a heuristic rule off.
8. No input makes `verify` or a lookup panic, and parsing stays within its limits.
9. A release build trusts only the release root key.

## Tests

- **Format and lookups** (M2.2): `rust/crates/intel/tests/format.rs` builds bundles in the test
  with a builder for tests only, and checks every section's lookups, the parent-domain matching,
  and the refusal of unsorted and duplicated sections (invariant 6).
- **Verification** (M2.2): `rust/crates/intel/tests/verify.rs` signs bundles with keys the test
  generates, then checks a bundle with one byte changed at every position, a wrong root, an
  expired key, a `created` time after the expiry, a rollback, and an unknown format version
  (invariants 1, 2, 4, and 5). It checks invariant 1 by changing bytes before the trailer and
  showing that the error is a signature failure, never a parse error.
- **Updates** (M3.3): `rust/crates/intel/tests/update.rs` interrupts an install at each step and
  checks that the installed bundle is still the one in use (invariant 3).
- **Rule switches** (M2.2): a test checks that a switch turns a rule off and can't affect any
  other rule (invariant 7).
- **Fuzzing** (M2.4): a fuzz target in `rust/fuzz/` feeds random and mutated bundles to the
  section parser through a constructor that only test and fuzz builds have, which skips the
  signature checks, and checks invariant 8. cargo-fuzz still needs approval as a tool in the
  register.
- **Release key** (M2.2): a test built in release mode checks that the root key in use is the
  release one (invariant 9).
