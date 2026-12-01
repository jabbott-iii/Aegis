# Subsystem: `audit`

`aegis-audit` (`rust/crates/audit`) will turn facts about the phone's settings and its apps into
findings, each with a fix the user can apply in the system's Settings app. It will guarantee that
it never changes a setting, because it receives facts as plain values and calls nothing; that the
same facts and bundle always give the same findings, as ADR-0015 (verdicts are deterministic)
requires; and that every finding names its rule, the facts that triggered it, and a fix. The
platform code collects the facts, because only Kotlin and Swift can read them, as ADR-0010 (Rust
owns detection and data; Kotlin and Swift own the OS) sets out. Nothing is built yet: M4.1 builds
the rules, M4.2 and M4.3 collect the facts on Android and iOS, M4.4 shows the results, M4.5 runs
them in the iOS nightly device check, and M7.2 adds the rule for AI apps with screen access.

## Why this design

A phone with no screen lock, a year-old security patch, or a stranger's app holding accessibility
access is at risk before any malware arrives. The Device audit reports those risks. Reading the
settings needs platform APIs, but judging them doesn't, so the work splits in two:

- **Kotlin and Swift read facts.** Each fact is a plain value, such as "screen lock set: yes" or
  "apps holding notification access: these three". The platform code makes no judgments.
- **Rust judges them.** One set of rules serves both platforms, and tests on the host check every
  rule against fact fixtures without a device.

The audit never changes a setting, even where an API would allow it. Each finding offers a fix
that opens the right Settings screen, and the user decides. Thresholds, such as how old a security
patch may be, come from the signature bundle (`docs/specs/intel.md`), so they can change without an
app update.

What it trades away: iOS gives apps few facts, so the iOS audit is much shorter than
Android's.

## Device facts

```rust
pub struct DeviceFacts {
    pub os: Os,                              // Android { api_level } or Ios
    pub os_version: String,                  // as the OS reports it, such as "16" or "26.1"
    pub today: LocalDate,                    // passed by the caller; Rust reads no clock
    pub screen_lock: LockState,              // Secure, None, or Unknown
    pub security_patch: Option<LocalDate>,   // Android only
    pub developer_options: Option<bool>,     // Android only
    pub usb_debugging: Option<bool>,         // Android only
    pub user_ca_certificates: Option<u32>,   // Android only: certificates the user installed
    pub apps: Vec<AppAccess>,                // Android only; always empty on iOS
}

pub struct AppAccess {
    pub package: String,
    pub label: String,
    pub preinstalled: bool,                  // shipped with the phone's system image
    pub accessibility: bool,
    pub notification_listener: bool,
    pub device_admin: bool,
    pub overlay: bool,                       // may draw over other apps
    pub install_unknown_apps: bool,          // may install other apps
    pub granted: Vec<RuntimePermission>,     // SMS, call log, contacts, microphone, camera, ...
}
```

- **On Android** (M4.2), Kotlin reads every field. How it reads each one is in
  `docs/specs/android.md`, "Device facts".
- **On iOS** (M4.3), Swift can read two facts: whether a passcode is set, through the
  LocalAuthentication framework, and the iOS version. iOS doesn't let an app list other apps or
  read their access, so `apps` stays empty and every Android-only field is `None`. Whether iOS
  exposes any further fact, such as an installed configuration profile, is a question for M4.3
  (`docs/specs/ios.md`, "Device facts").
- **An unknown fact is never a risk.** A field the platform couldn't read stays `None`, and no rule
  fires on it.

## The rules

```rust
pub struct AuditInput<'a> {
    pub facts: &'a DeviceFacts,
    pub bundle: &'a Bundle,                  // thresholds and app lists (docs/specs/intel.md)
    pub kept: &'a KeepList,                  // rule and app pairs the user chose to keep
    pub previous: Option<&'a AccessSnapshot>, // the last audit's app access (M7.2)
}

pub enum Fix {
    OpenSettings(SettingsScreen),            // the platform code maps each to an intent or URL
    OpenAppInfo { package: String },
    Instructions,                            // no screen to open; the app explains the steps
}

pub fn evaluate(input: &AuditInput) -> AuditResult;   // findings, each with a Fix, and a snapshot
```

Each finding is *Suspicious*, in the categories of `docs/specs/core.md`, "Verdicts and findings",
with its rule ID, the fact values that triggered it, and its `Fix`.

| Rule ID | Platforms | Finds | Fix |
| :- | :- | :- | :- |
| `audit.no_screen_lock` | Both | No screen lock or passcode | Security settings on Android; instructions on iOS |
| `audit.patch_age` | Android | A security patch older than the bundle's threshold, counted from `today` | System update settings |
| `audit.os_outdated` | Both | An OS version older than the bundle's oldest version still receiving security updates | System update settings on Android; instructions on iOS |
| `audit.developer_options` | Android | Developer options on | Developer options |
| `audit.usb_debugging` | Android | USB debugging on, which lets a connected computer install apps and read data | Developer options |
| `audit.user_ca` | Android | One or more certificate authorities the user installed, which can let someone read encrypted traffic | Trusted credentials |
| `audit.accessibility_app` | Android | An app that isn't preinstalled holding accessibility access, which can read and act on the screen | Accessibility settings |
| `audit.notification_app` | Android | An app that isn't preinstalled holding notification access, which reads every notification | Notification access settings |
| `audit.device_admin_app` | Android | An app that isn't preinstalled holding device administrator access | Device admin apps settings |
| `audit.install_apps` | Android | An app allowed to install other apps | Install unknown apps settings |
| `audit.risky_combination` | Android | An app holding a combination the bundle lists, such as SMS access with accessibility or an overlay, which banking trojans use | App info |

- **Thresholds and combinations come from the bundle.** M4.1 proposes their first values to the
  owner, and nothing in the crate hard-codes them.
- **Preinstalled apps are left out** of the app rules, because phone makers' own apps often hold
  these kinds of access legitimately. The scan's app checks (`docs/specs/scan.md`) still judge them
  against the bundle.
- **Kept findings stay quiet.** When the user keeps a finding, such as a password manager's
  accessibility access, the pair of rule ID and package goes on the keep list
  (`docs/specs/store.md`, "Settings"), and that rule no longer fires for that app.

## AI apps with screen access

M7.2 adds one rule, Android only, for AI apps that can see what the user sees:

| Rule ID | Finds |
| :- | :- |
| `audit.ai_screen_access` | An app on the bundle's list of AI apps, matched by package and signing certificate, that holds accessibility, notification, or overlay access |
| `audit.ai_access_gained` | An app on that list that holds one of those kinds of access now but didn't in `previous`, the last audit's snapshot |

- The bundle's list of AI apps is described in `docs/specs/intel.md`. Matching by signing
  certificate as well as package keeps a fake app with a real app's package name from being
  treated as the real one; `docs/specs/apk.md`, "Fake AI-assistant apps", covers the fakes.
- `evaluate` returns the snapshot of current access, and the store keeps it for the next audit, so
  `audit.ai_access_gained` can compare.
- Whether Android lets an app see that another app holds standing screen-capture permission is a
  question for M7.2. If it doesn't, these rules use accessibility, notification, and overlay
  access only.

## Invariants

1. The crate changes nothing: it takes plain values and returns findings, and calls no platform
   API.
2. The same facts, bundle, keep list, and snapshot always give the same findings in the same order.
3. Every finding names its rule ID, the facts that triggered it, and a `Fix`.
4. A fact that is `None` or `Unknown` never triggers a rule.
5. On iOS, no app rule fires, because `apps` is empty.
6. No app rule fires for a preinstalled app, or for a rule and package pair on the keep list.
7. No input panics, including dates in the future and very long app lists.

## Tests

- **Unit tests** beside each rule land with it: M4.1 for the rules in "The rules", and M7.2 for
  the rules in "AI apps with screen access".
- **`tests/rules.rs`** (M4.1): a table of fact fixtures, from a fully secured phone to one that
  triggers every rule, for Android and iOS, checking invariants 2 to 6. Every fixture runs twice,
  and the two results must be equal.
- **`tests/ai_access.rs`** (M7.2): fixtures for a listed AI app with each kind of access, a fake app
  with a listed package but another certificate, and access gained since a snapshot.
- **Facts from real devices:** M4.2's and M4.3's integration tests (`integration_test/`) read the
  facts on the Android emulator and the iOS Simulator and pass them through the bridge, checking
  that each field arrives with the type and range the rules expect.
- **Invariant 1** is a review check: the crate's dependencies are only `aegis-core` and
  `aegis-intel`, which M4.1's `Verify` confirms with
  `cargo tree -p aegis-audit -e normal --depth 1`.
