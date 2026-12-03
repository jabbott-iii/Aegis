# Subsystem: `apk`

`aegis-apk` (`rust/crates/apk`) will read Android package files: an APK (Android package, the
ZIP archive an Android app ships in), and the bundles that hold several APKs, such as XAPK and
APKM. From each it will take the package name, permissions, components, signing certificate, and
the patterns in its DEX code (Dalvik executable, the compiled form of an app's code). It will
match them against the signature bundle and the heuristic rules, and flag apps that pose as
well-known AI assistants. It will guarantee that it parses in memory without extracting anything
to disk, stays within its limits on any input, including a ZIP bomb (an archive built to expand
to an enormous size), and never calls an app *Malicious* from a heuristic. ADR-0015 (verdicts are
deterministic: rules decide, never a language model or a score alone) and ADR-0018 (on Android,
Aegis asks for "All files access" and the full app list) shaped it. Nothing here is built yet:
M2.4 builds the parsers and their fuzz targets, and M7.1 adds the check for fake AI-assistant
apps.

## Why this design

Malware for Android arrives as APKs, so the APK parser is the part of Aegis that attackers will
aim at most directly: a file crafted to crash or confuse it could hide itself, or attack the
scanner. Three choices follow from that:

- **Parse in memory, never extract.** Writing entries to disk would let a hostile name such as
  `../../x` reach places it shouldn't, and would cost storage. The parser reads only the few
  entries it needs, inflated into bounded buffers.
- **Read only what the checks use.** The parser reads the ZIP's central directory, the manifest,
  the signing block, and the DEX files' string and method tables. It doesn't decode resources,
  layouts, or native libraries, so less code faces hostile input.
- **Heuristics stay *Suspicious*.** Patterns in code, such as loading code at run time, also
  appear in legitimate apps. A finding from one can ask for the user's attention, but only a match
  against the bundle can call an app *Malicious* (ADR-0015).

What it trades away: without full DEX analysis, the heuristics see which APIs an app refers to,
not how it uses them. Deep DEX analysis waits in the roadmap's backlog.

## Reading an APK

An APK is a ZIP archive. M2.4 builds a reader for the parts of the ZIP format that APKs use:

1. Find the end-of-central-directory record by searching backward from the end of the file,
   within the most a ZIP comment can add (65,535 bytes plus the record's 22).
2. Read the central directory, the archive's table of contents: each entry's name, compression
   method, sizes, and offset. ZIP64, the extension for archives over 4 GB, is refused as
   `Unsupported`, because no app the store accepts needs it.
3. Read an entry's local header, check that it agrees with its central-directory entry, and
   inflate the entry if it is compressed with Deflate. Only "stored" and "Deflate" are accepted.

```rust
pub struct ApkReader<'a> { /* the file's bytes, or a reader over them, and the entry table */ }

impl<'a> ApkReader<'a> {
    pub fn open(source: &'a mut dyn ReadAt, len: u64, limits: &Limits) -> Result<Self, ApkError>;
    pub fn entries(&self) -> &[Entry];
    pub fn read(&self, name: &str, max_bytes: u64) -> Result<Vec<u8>, ApkError>;
}

/// What `aegis-scan` knows about an installed app (`docs/specs/scan.md`, "Scan targets").
pub struct InstalledApp<'a> {
    pub package: &'a str,
    pub label: &'a str,
    pub cert_digests: &'a [[u8; 32]], // verified by Android at install
}

pub fn check_app(
    app: &InstalledApp<'_>,
    reader: Option<&ApkReader<'_>>, // None when the APK is over the size limit
    bundle: &Bundle,
) -> Result<Vec<Finding>, ApkError>;

pub fn check_file(reader: &ApkReader<'_>, path: &str, bundle: &Bundle)
    -> Result<Vec<Finding>, ApkError>;
```

The reader refuses an archive, with an `ApkError` that the scan counts as
`SkipReason::Malformed`, when:

- two entries' data overlap, which is how one kind of ZIP bomb reuses the same bytes many times;
- an entry's local header disagrees with its central-directory entry, a trick that shows
  different contents to different tools;
- an entry expands beyond its limit, or beyond the ratio limit of inflated to compressed size
  (see "Limits"), whatever sizes the headers declare;
- the archive holds more entries than its limit.

Some oddities aren't refusals but findings, because Android installs such files or because they
point to tampering:

- **Duplicate names.** Two entries with the same name let different tools read different code;
  Android's "Master Key" bug of 2013 (CVE-2013-4787) worked this way. A duplicate makes a
  *Suspicious* finding, `apk.duplicate-entry`.
- **Unsafe names.** A name with `..`, a leading `/`, a backslash, or a NUL byte makes a
  *Suspicious* finding, `apk.unsafe-entry-name`. The name is never used as a path.

A package bundle, such as XAPK or APKM, is a ZIP whose entries are APKs. The reader opens each
inner APK as a nested archive, one level deep, within the same total limits.

Inflating will need a Deflate decoder, from a crate or written for Aegis. M2.4 asks the owner
which, through the register in `docs/02-dependency-policy.md` (ADR-0007: ask before each
third-party package, and keep a register).

## The manifest

`AndroidManifest.xml` in an APK is binary XML (AXML): a string pool, a table that maps attributes
to resource IDs, and a stream of element chunks. M2.4 builds a parser that reads:

- the package name, `versionCode`, `minSdkVersion`, and `targetSdkVersion`;
- each `uses-permission`;
- each component (activity, service, receiver, and provider), with the permission that guards it
  and the actions of its intent filters;
- the flags `debuggable`, `testOnly`, and `allowBackup`.

```rust
pub struct Manifest {
    pub package: String,
    pub version_code: i64,
    pub min_sdk: Option<u32>,
    pub target_sdk: Option<u32>,
    pub permissions: Vec<String>,
    pub components: Vec<Component>,
    pub flags: ManifestFlags,
}

pub fn parse_manifest(bytes: &[u8], limits: &Limits) -> Result<Manifest, ApkError>;
```

The parser accepts UTF-8 and UTF-16 string pools, checks every offset and length against the
chunk that holds it, and refuses a string pool or element stream larger than its limit. It
doesn't resolve resource references, so an app's label comes from Kotlin for installed apps
(`docs/specs/scan.md`, "Scan targets"). For a loose APK file, M7.1 decides whether reading the
label from `resources.arsc`, the compiled resource table, is worth the extra parser.

## The signing certificate

Every APK is signed, and the signing certificate identifies its developer: two apps with the same
certificate come from the same key holder. Aegis matches the SHA-256 digest of each signing
certificate against the bundle's certificate entries.

- **Installed apps.** Android verified the signature when it installed the app, so Kotlin passes
  the digests of the verified certificates (M2.5), and this crate uses those.
- **APK files in storage.** The crate reads the APK Signing Block, which sits just before the
  central directory and starts its footer with the magic `APK Sig Block 42`. It takes the
  certificates from the v3 block (ID `0xf05368c0`) if present, else from the v2 block (ID
  `0x7109871a`), and from the JAR signature in `META-INF/` (scheme v1) when neither exists. It
  reads only as much of the DER encoding, the binary format of X.509 certificates, as it needs to
  find each certificate's bytes, and hashes them.

```rust
pub fn signing_certificates(reader: &ApkReader<'_>, limits: &Limits)
    -> Result<Vec<[u8; 32]>, ApkError>;
```

The crate doesn't check the signature itself for files in storage, which would need RSA and
elliptic-curve crates. So a crafted file could carry a well-known certificate without a valid
signature. Android would refuse to install it, but the fake AI-assistant check below could miss
it. M2.4 records whether verifying signatures for loose files is worth the crates, as a question
for the owner.

## DEX heuristics

Each `classes*.dex` file starts with the magic `dex\n` and a version, followed by tables of
strings, types, and method references. M2.4 builds a parser that reads those tables, within its
limits, and the heuristics look for references to APIs that malware relies on. Each rule has a
stable ID and yields *Suspicious* at most:

| Rule ID | Pattern | Why it matters |
| :- | :- | :- |
| `apk.dynamic-code` | `DexClassLoader` or `InMemoryDexClassLoader` | Loads code that the scan can't see. |
| `apk.sms-abuse` | Sends or reads SMS through `SmsManager`, with the SMS permissions | Premium-rate fraud and stealing one-time codes |
| `apk.accessibility-abuse` | An accessibility service that performs gestures or global actions | Takes over the screen. |
| `apk.overlay` | Draws over other apps, with `SYSTEM_ALERT_WINDOW` | Fake login screens over real apps |
| `apk.device-admin` | A device-admin receiver that can lock or wipe | Ransomware and stalkerware |
| `apk.hidden-icon` | Disables its own launcher component | Hides from the user. |

- The list is proposed, and M2.4 tunes it against the false-positive corpus in
  `docs/04-quality.md`. A rule combines a manifest fact and a code reference where it can, which
  makes it rarer in ordinary apps.
- The signature bundle can turn a rule off by its ID, so a rule that misfires can be stopped
  without an app update (`docs/specs/intel.md`, "The bundle format").
- Findings carry the rule ID and the matched API names as evidence, never the app's code.

## Fake AI-assistant apps

Malware often poses as a popular AI assistant to win trust. M7.1 builds a check that compares
each app with the bundle's list of known AI apps (`docs/specs/intel.md`, "The bundle format"). Each
listed app has its names, its official package names, and the digests of every certificate its
publisher signs with, including builds for other stores.

An app makes a *Suspicious* finding, `apk.fake-ai-assistant` in the `AiThreat` category, when
both are true:

1. Its label or package name resembles a listed app's. Names are compared after folding case,
   mapping look-alike characters (such as Cyrillic `а` for Latin `a`) to one form, and removing
   punctuation and spaces. A match means the folded name contains the folded brand name, or is
   within a small edit distance of it; M7.1 sets the distance from the false-positive corpus.
2. None of its certificate digests is among that app's official ones.

- An app signed with an official certificate is never flagged, whatever its name.
- An app that uses an official package name with another certificate is flagged too, at
  *Suspicious*, because some stores sign their own builds; the bundle lists those certificates
  once they are known.
- The look-alike table comes from Unicode's confusables data. M7.1 decides whether the bundle
  carries the subset Aegis needs or the crate builds it in, and records its license in the
  register.

## Limits

These limits keep hostile archives from exhausting memory or time. The values aren't chosen yet:
M2.4 sets each from the largest legitimate apps installed on the Developer Device Platform
Android phone that M0.3 picks (ADR-0027), plus a margin, and records them here.

| Limit | What it bounds |
| :- | :- |
| `max_entries` | Entries in one archive |
| `max_entry_bytes` | Inflated size of one entry the crate reads (the manifest, a DEX file) |
| `max_total_bytes` | Inflated bytes read from one archive, all entries together |
| `max_ratio` | Inflated size divided by compressed size, for any entry |
| `max_dex_files` | `classes*.dex` files read from one APK |
| `max_nested_apks` | Inner APKs read from one package bundle |
| `max_strings` | Strings in one manifest's or DEX file's string table |
| `max_signing_block_bytes` | Size of the APK Signing Block |

When an archive hits a limit, the crate stops reading it and returns an error. The scan counts it
as skipped with `SkipReason::Malformed`, and still matches its hash.

## Invariants

1. The crate never writes a file, and never uses an entry name as a path.
2. No input makes it read beyond its limits or panic.
3. Inflated bytes never exceed `max_entry_bytes` or `max_total_bytes`, whatever sizes the
   headers declare.
4. An archive with overlapping entries, or with a local header that disagrees with its
   central-directory entry, is refused.
5. A finding from a DEX heuristic or the fake AI-assistant check is never *Malicious*.
6. An app with a certificate on a listed AI app's official list never makes an
   `apk.fake-ai-assistant` finding.
7. A rule the bundle turns off makes no finding.
8. The same bytes and bundle always give the same findings.

## Tests

- **ZIP reading** (M2.4): `rust/crates/apk/tests/zip.rs` builds archives in the test, including
  overlapping entries, disagreeing headers, duplicate and unsafe names, ZIP64 records, and entries
  that expand far beyond their declared sizes. It checks each refusal and finding (invariants 1,
  3, and 4).
- **Manifests** (M2.4): `rust/crates/apk/tests/manifest.rs` parses manifests from benign test APKs
  built from source, with UTF-8 and UTF-16 string pools, and damaged copies of them.
- **Signing blocks** (M2.4): `rust/crates/apk/tests/signing.rs` reads v1, v2, and v3 signatures
  from test APKs signed with test keys made for the purpose, and checks the digests.
- **Fixtures** (M2.4): the test APKs are built from source by a script that M2.4 adds, and
  `rust/crates/apk/tests/fixtures/README.md` says how. No real app's APK and no malware is ever
  committed (`docs/04-quality.md`).
- **Heuristics** (M2.4): `rust/crates/apk/tests/heuristics.rs` checks each rule with a test APK
  that triggers it, a benign APK that doesn't, and a bundle that turns it off (invariants 5 and
  7).
- **Fake AI-assistant apps** (M7.1): `rust/crates/apk/tests/fake_ai.rs` checks look-alike labels
  and package names, official certificates, and names that only resemble a brand by chance
  (invariant 6).
- **Fuzzing** (M2.4): fuzz targets in `rust/fuzz/` for the ZIP reader, the manifest parser, the
  signing block, and the DEX tables feed them random and mutated input and check invariants 2 and
  3. cargo-fuzz still needs approval as a tool in the register.
- **Determinism** (M2.4): each test file runs its cases twice and compares the findings
  (invariant 8).
