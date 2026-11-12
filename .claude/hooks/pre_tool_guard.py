#!/usr/bin/env python3
"""PreToolUse guard for the Aegis repository.

Enforces project non-negotiables (see AGENTS.md) that permission rules can't express:

- deny: downloading malware samples, or unpacking password-protected sample archives
        (docs/04-quality.md, Malware sample handling)
- deny: a Bash command that pipes a download into a shell (`curl ... | sh`, `wget ... | bash`,
        `curl ... | python3`, `sh -c "$(curl ...)"`, `bash <(curl ...)`, `source <(curl ...)`,
        `eval "$(curl ...)"`), or saves a download and runs it (`curl -o r.sh ... && sh r.sh`),
        such as a rustup install script (docs/06-native-code.md, Toolchain and build).
        Single-quoted text and quoted heredoc bodies don't count, since Bash never runs them.
- deny: writing secrets (private keys, API tokens) into non-test files
- deny: security-weakening Android config (cleartext, user CAs, backup, debuggable)
- deny: trust-all TLS code
- deny: analytics, ads, or attribution SDK dependencies (NFR-PRIV-02)
- deny: a Cargo.toml that adds a crate in the planned [bans] list of native/deny.toml
        (docs/02-dependency-policy.md, cargo-deny), or one of its -/_ sub-crates such as
        openssl-sys, whether an edit or `cargo add` writes it: network, HTTP, and TLS crates
        (reqwest, hyper, tokio, h2, http, rustls, openssl, and the rest of that group), crypto and
        hashing crates (ring, aws-lc-rs, boring, sha1, sha2, md-5, blake3), memory-mapping and
        code-loading crates (memmap2, libloading), and telemetry crates (opentelemetry, segment,
        posthog) (rule 7, NFR-PRIV-01, NFR-PRIV-02). Crates the jni crate needs, such as log,
        cesu8, combine, and thiserror, are never denied.
- ask:  restricted permissions or an AccessibilityService in production manifests (ADR-0004)
- ask:  crash-reporting SDKs, which need a docs/privacy.md update and opt-in, in Gradle files
        and, as the sentry crates, in a Cargo.toml or a `cargo add`
- ask:  a cargo build, check, test, clippy, run, bench, doc, llvm-cov, tree, metadata, fetch,
        fuzz, or miri command (or Cargo's b, c, d, r, or t alias), or a cargo deny, cargo vet
        (cargo vet fmt too), or cargo ndk command, with neither --locked nor --frozen before any
        `--`: it could rewrite Cargo.lock and fetch new crates, whose build.rs and proc-macros
        then run, and cargo vet could also fetch imported audits and rewrite
        supply-chain/imports.lock. Also `cargo deny init`, which writes a template deny.toml
        (docs/02-dependency-policy.md, Rust crates).
- ask:  a cargo-vet subcommand that writes a supply-chain/ directory (certify, add-exemption,
        trust, import, prune, regenerate, record-violation, renew, or init) anywhere after
        `cargo vet`, so also behind cargo-vet's global options (`cargo vet --locked certify`),
        which settings.json's prefix rules miss. Every supply-chain/** change is a review trigger,
        and a new exemption needs the owner's approval (docs/02-dependency-policy.md, cargo-vet).

Input: hook JSON on stdin. Output: a PreToolUse permissionDecision JSON on stdout.
The guard fails open if the input can't be parsed, so a hook bug never blocks all work.
Standard library only.
"""
from __future__ import annotations

import json
import re
import sys
from typing import Iterable

# --- Bash: malware sample handling ------------------------------------------------

MALWARE_HOSTS = re.compile(
    r"(bazaar\.abuse\.ch|mb-api\.abuse\.ch|datalake\.abuse\.ch|androzoo\.uni\.lu|"
    r"virusshare\.com|malshare\.com|vx-underground\.org|virussign\.com)",
    re.IGNORECASE,
)
FETCHERS = re.compile(r"\b(curl|wget|aria2c|python3?|node|fetch|Invoke-WebRequest)\b", re.IGNORECASE)
# Metadata and hash-list queries (for example, MalwareBazaar get_taginfo) are fine. Sample downloads are not.
SAMPLE_DOWNLOAD = re.compile(r"(get_?file|getfile|/download|\.apk\b|\.apks\b|\.xapk\b|\.dex\b|\.zip\b|\.7z\b)", re.IGNORECASE)
SAMPLE_ARCHIVE_PASSWORD = re.compile(
    r"\b(unzip|7z|7za|7zz)\b[^\n]*(-P\s*['\"]?infected|-pinfected|--password[= ]['\"]?infected)",
    re.IGNORECASE,
)

# --- Bash: piping a download into a shell ----------------------------------------------

# A directory prefix such as /usr/bin/ or ~/.cargo/bin/. Path components can't hold a /, so
# matching stays linear on long tokens (an \S*/ prefix rescans the token at every position).
PATH = r"(?:[\w.~${}-]*/)*"
# Wrappers (sudo -u root, /usr/bin/env, nohup) and VAR=value assignments before a command
WRAPPERS = (
    r"(?:" + PATH + r"(?:sudo|env|command|exec|nohup|time)\b(?:\s+-[ugCDhprtTU]\s+[^-\s]\S*|\s+-\S+)*\s+"
    r"|\w+=\S*\s+)*"
)
DOWNLOADER = PATH + r"(?:curl|wget)\b"
SHELL = PATH + r"(?:ba|da|z|k|fi)?sh\b"
INTERPRETER = PATH + r"(?:python[0-9.]*|perl|ruby)\b"
# python3, python3 -u -, perl: the program comes from stdin (no -c, -m, or -e argument, no script)
STDIN_PROGRAM = INTERPRETER + r"(?:\s+-[\w-]+)*(?:\s+-(?![\w-])|\s*(?=$|[;&|)`\n]))"
# sh -c, bash -lc, zsh -ec: the next argument is a script the shell runs
SHELL_C = SHELL + r"(?:\s+-\w+)*?\s+-\w*c\s+"
# A command position: the start, after a separator, inside $( or `, or at the start of a
# `sh -c "..."` script, behind optional wrappers. Anchoring the fetcher there keeps
# `grep -rn "curl ... | sh" docs/` and commit messages from matching. runs_download blanks
# single-quoted text and quoted heredoc bodies first, which Bash never runs.
CMD_START = r"(?:^|[;&|(\n`]|\$\(|(?<![^\s;&|(`])" + SHELL_C + r"['\"])\s*" + WRAPPERS
# curl ... | sh, wget -qO- ... | sudo bash -s -- -y, curl ... |& sh, curl ... | python3 (a single
# pipe, so `curl ... || sh x.sh` is fine)
PIPE_TO_SHELL = re.compile(
    CMD_START + DOWNLOADER + r"[^\n]*?(?<!\|)\|(?!\|)&?\s*" + WRAPPERS + r"(?:" + SHELL + r"|" + STDIN_PROGRAM + r")"
)
# sh -c "$(curl ...)", bash <(curl ...)
SHELL_RUNS_DOWNLOAD = re.compile(
    CMD_START + SHELL + r"(?:\s+-\w+)*?\s+(?:<\(|-\w*c\s+['\"]?(?:\$\(|`))\s*" + DOWNLOADER
)
# source <(curl ...), . <(curl ...), eval "$(curl ...)"
SOURCE_RUNS_DOWNLOAD = re.compile(CMD_START + r"(?:source|\.|eval)\s+(?:<\(|['\"]?(?:\$\(|`))\s*" + DOWNLOADER)
# The single-quoted script of `bash -lc '...'`, checked on its own
SHELL_SCRIPT = re.compile(r"(?:^|[;&|(\s`])" + SHELL_C + r"'([^']*)'")
# <<EOF, <<-'EOF', <<"EOF", <<\EOF, but not a <<< here-string. Group 5 is the unquoted delimiter.
HEREDOC = re.compile(r"(?<!<)<<(?!<)(-?)\s*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\(\w+)|([A-Za-z_]\w*))")
# bash <<'EOF', cat <<'EOF' | sh: the heredoc's line hands its body to a shell
FEEDS_SHELL = re.compile(r"(?:^|[;&|(]|\$\()\s*" + WRAPPERS + SHELL)
# Saving a download, then running it: curl -o r.sh ... && sh r.sh, wget .../i.sh; ./i.sh
SEPARATOR = re.compile(r"(\|\||&&|\|&?|\$\(|[;&\n()`])")
LEADING_WRAPPERS = re.compile(r"\s*" + WRAPPERS)
RUNS_FILE = re.compile(r"(?:" + SHELL + r"|" + INTERPRETER + r"|source\b|\.(?=\s))(?:\s+-\S+)*\s+(\S+)")


def shell_code(command: str, blank_single_quotes: bool = True) -> str:
    """The command without the text Bash never expands or runs: single-quoted strings become '',
    comments and the bodies of quoted heredocs (<<'EOF') are dropped, unless the heredoc feeds a
    shell. Double-quoted text and unquoted heredoc bodies stay, since $(...) in them runs; quotes in
    an unquoted heredoc body are literal. An unclosed quote is kept as it is."""
    out: list[str] = []
    heredocs: list[tuple[re.Match[str], str]] = []
    contexts: list[bool | None] = []  # per open ( or $(: None, or the double-quote state to restore
    i, n, in_double = 0, len(command), False
    while i < n:
        c = command[i]
        if c == "\\" and i + 1 < n:
            out.append(command[i:i + 2])
            i += 2
            continue
        if c == "\n" and heredocs:  # the bodies follow this line, one after another
            out.append(c)
            i += 1
            for m, line in heredocs:
                delimiter = next(g for g in m.groups()[1:] if g)
                end = re.compile("^" + ("\t*" if m.group(1) else "") + re.escape(delimiter) + "$", re.M)
                found = end.search(command, i)
                stop = found.start() if found else n
                if FEEDS_SHELL.search(line):
                    out.append(shell_code(command[i:stop], blank_single_quotes))
                elif m.group(5):  # unquoted: expanded, so $(...) in it runs
                    out.append(command[i:stop])
                i = stop
            heredocs = []
            continue
        if c == "$" and command.startswith("$(", i):  # a command substitution, even inside "..."
            contexts.append(in_double)
            in_double = False
            out.append("$(")
            i += 2
            continue
        if c == '"':
            in_double = not in_double
        elif in_double:
            pass
        elif c == "#" and (i == 0 or command[i - 1] in " \t\n;&|()"):  # a comment, up to the newline
            end = command.find("\n", i)
            i = n if end < 0 else end
            continue
        elif c == "(":
            contexts.append(None)
        elif c == ")" and contexts:
            restore = contexts.pop()
            in_double = in_double if restore is None else restore
        elif c == "'":
            end = command.find("'", i + 1)
            if end >= 0:
                out.append("''" if blank_single_quotes else command[i:end + 1])
                i = end + 1
                continue
        elif c == "<":
            m = HEREDOC.match(command, i)
            if m:
                line_end = command.find("\n", i)
                heredocs.append((m, command[command.rfind("\n", 0, i) + 1:n if line_end < 0 else line_end]))
                out.append(m.group(0))
                i = m.end()
                continue
        out.append(c)
        i += 1
    return "".join(out)


def file_name(token: str) -> str:
    """The base name a download token names: a URL, `r.sh` after -o, `>/tmp/r.sh`, `--output=r.sh`."""
    token = token.strip("\"'").lstrip("<>")
    if token.startswith("-"):
        token = token.partition("=")[2]
    name = re.split(r"[?#]", token, maxsplit=1)[0].rstrip("/").rsplit("/", 1)[-1]
    return "" if name in (".", "..") else name


def runs_fetched_file(command: str) -> bool:
    """Whether one command saves a download and then runs it (curl -o r.sh URL && sh r.sh,
    wget URL/i.sh; ./i.sh). It compares base names with every file and URL that the download, and
    the rest of its pipeline (| tee r.sh), names."""
    fetched: set[str] = set()
    parts = SEPARATOR.split(command)  # segment, separator, segment, ...
    in_download = False
    for index in range(0, len(parts), 2):
        segment = parts[index]
        rest = segment[LEADING_WRAPPERS.match(segment).end():]
        if re.match(DOWNLOADER, rest) or (in_download and parts[index - 1] in ("|", "|&")):
            in_download = True
            fetched.update(file_name(token) for token in rest.split()[1:])
            continue
        in_download = False
        run = RUNS_FILE.match(rest)
        target = run.group(1) if run else next(iter(rest.split()), "")
        if (run or "/" in target) and file_name(target) in fetched - {""}:
            return True
    return False


def shell_parts(command: str) -> list[str]:
    """The command's shell code (shell_code), plus each `bash -c '...'` script, checked on its own."""
    parts = [shell_code(command)]
    parts += [m.group(1) for m in SHELL_SCRIPT.finditer(shell_code(command, blank_single_quotes=False))]
    return parts


def runs_download(command: str) -> bool:
    """Whether the command pipes or hands a download to a shell, or saves one and runs it. Literal
    text (single quotes, quoted heredoc bodies) doesn't count; a `bash -c '...'` script is checked
    on its own."""
    parts = shell_parts(command)
    return any(
        rx.search(part) for part in parts for rx in (PIPE_TO_SHELL, SHELL_RUNS_DOWNLOAD, SOURCE_RUNS_DOWNLOAD)
    ) or any(runs_fetched_file(part) for part in parts)


# --- Content: secrets ----------------------------------------------------------------

SECRET_PATTERNS = [
    (re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"), "a private key block"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), "a Google API key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "an AWS access key ID"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "a GitHub token"),
]

# --- Content: Android config ---------------------------------------------------------------

MANIFEST_DENY = [
    (re.compile(r'usesCleartextTraffic\s*=\s*"true"'), "enables cleartext traffic (NFR-SEC-04)"),
    (re.compile(r'android:allowBackup\s*=\s*"true"'), "enables backup of app data (NFR-PRIV-04)"),
    (re.compile(r'android:debuggable\s*=\s*"true"'), "makes the app debuggable (NFR-SEC-05)"),
]
NETWORK_CONFIG_DENY = [
    (re.compile(r'cleartextTrafficPermitted\s*=\s*"true"'), "permits cleartext traffic (NFR-SEC-04)"),
    (re.compile(r'<certificates\s+[^>]*src\s*=\s*"user"'), "trusts user-installed CAs (NFR-SEC-04, ADR-0002)"),
]
RESTRICTED_PERMISSIONS = (
    "READ_SMS|RECEIVE_SMS|SEND_SMS|RECEIVE_MMS|RECEIVE_WAP_PUSH|WRITE_SMS|READ_CALL_LOG|WRITE_CALL_LOG|"
    "PROCESS_OUTGOING_CALLS|ACCESS_FINE_LOCATION|ACCESS_COARSE_LOCATION|ACCESS_BACKGROUND_LOCATION|"
    "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS|PACKAGE_USAGE_STATS|SYSTEM_ALERT_WINDOW|READ_EXTERNAL_STORAGE|"
    "READ_MEDIA_IMAGES|READ_MEDIA_VIDEO|READ_MEDIA_AUDIO|RECORD_AUDIO|READ_CONTACTS|READ_PHONE_STATE"
)
USES_RESTRICTED_PERMISSION = re.compile(
    r'<uses-permission(?:-sdk-23)?[^>]*android:name\s*=\s*"android\.permission\.(' + RESTRICTED_PERMISSIONS + r')"'
)
ACCESSIBILITY_SERVICE = re.compile(
    r'android\.permission\.BIND_ACCESSIBILITY_SERVICE|android\.accessibilityservice\.AccessibilityService'
)

# --- Content: Kotlin/Java TLS ---------------------------------------------------------------

TRUST_ALL = [
    (re.compile(r"hostnameVerifier\s*\{\s*_?\w*\s*,\s*_?\w*\s*->\s*true\s*\}", re.IGNORECASE), "a trust-all HostnameVerifier"),
    (re.compile(r"ALLOW_ALL_HOSTNAME_VERIFIER"), "ALLOW_ALL_HOSTNAME_VERIFIER"),
    (re.compile(r"override\s+fun\s+checkServerTrusted\s*\([^)]*\)\s*(\{\s*\}|=\s*Unit)"), "an empty checkServerTrusted (trust-all TrustManager)"),
]

# --- Content: dependencies -------------------------------------------------------------------

FORBIDDEN_SDKS = re.compile(
    r"(firebase-analytics|firebase-perf|play-services-ads|play-services-analytics|play-services-measurement|"
    r"com\.appsflyer|com\.adjust\.sdk|io\.branch\.sdk|com\.facebook\.android|com\.mixpanel|com\.amplitude|"
    r"com\.segment\.analytics|com\.flurry|com\.applovin|com\.unity3d\.ads|com\.ironsource|com\.chartboost|"
    r"com\.google\.android\.ump)",
    re.IGNORECASE,
)
CRASH_REPORTING_SDKS = re.compile(r"(firebase-crashlytics|io\.sentry|com\.bugsnag|com\.instabug|ch\.acra)", re.IGNORECASE)

# --- Content: Rust crates (Cargo.toml) ----------------------------------------------------------

# The groups of the planned [bans] list in native/deny.toml (docs/02-dependency-policy.md,
# cargo-deny). A crate name, or one of its -/_ sub-crates (hyper-util, openssl-sys, aws-lc-sys,
# opentelemetry_sdk). `ring` and `segment` match only exactly, so unrelated crates such as
# ring-buffer and segment-tree stay allowed. Never list a crate the jni crate needs (log, cesu8,
# combine, thiserror, cfg-if, jni-sys, walkdir).
FAMILY = r"(?:[-_][A-Za-z0-9_-]+)?"
NETWORK_CRATES = (
    r"(?:reqwest|hyper|ureq|isahc|curl|surf|attohttpc|rustls|native[-_]tls|openssl|socket2|mio|tokio|"
    r"async[-_]std|h2|h3|quinn|tungstenite|http|hickory|trust[-_]dns)" + FAMILY
)
CRYPTO_CRATES = r"(?:(?:aws[-_]lc|boring|sha1|sha2|md[-_]5|blake3)" + FAMILY + r"|ring)"
LOADING_CRATES = r"(?:memmap2|libloading)" + FAMILY
TELEMETRY_CRATES = r"(?:(?:opentelemetry|posthog)" + FAMILY + r"|segment)"
CRASH_REPORTING_CRATES = r"sentry" + FAMILY
# (crates, decision, what they are and why), for a Cargo.toml and for `cargo add`
CRATE_RULES = [
    (NETWORK_CRATES, "deny", "a network, HTTP, or TLS crate. Native code does no network I/O "
     "(rule 7, NFR-PRIV-01; docs/06-native-code.md, Safety rules)."),
    (CRYPTO_CRATES, "deny", "a crypto or hashing crate. Hashing stays in Kotlin (MessageDigest), and only "
     "core:security touches the Keystore and Tink (docs/06-native-code.md, Safety rules)."),
    (LOADING_CRATES, "deny", "a memory-mapping or code-loading crate. Rust reads a passed file descriptor with "
     "pread, never mmap, and loads no other library (docs/06-native-code.md, JNI bridge, Safety rules)."),
    (TELEMETRY_CRATES, "deny", "a telemetry or analytics crate, which NFR-PRIV-02 forbids "
     "(rule 7; docs/06-native-code.md, Safety rules)."),
    (CRASH_REPORTING_CRATES, "ask", "a crash-reporting crate. It requires opt-in, and updates to "
     "docs/privacy.md and the Data safety mapping."),
]


def cargo_dependency(crates: str) -> re.Pattern[str]:
    """A Cargo.toml dependency on one of `crates`: a key (`name = ...`, `name.workspace = true`),
    a `[dependencies.name]` table (any dependency kind or target), or a renamed dependency
    (`package = "name"`). Keys must start the line, so comments and values don't count."""
    name = "(" + crates + ")"
    return re.compile(
        r"""^\s*["']?""" + name + r"""["']?\s*[=.]"""
        + r"""|^\s*\[[^\]\n]*dependencies\s*\.\s*["']?""" + name + r"""["']?\s*\]"""
        + r"""|\bpackage\s*=\s*["']""" + name + r"""["']""",
        re.IGNORECASE | re.MULTILINE,
    )


CARGO_DEPENDENCY_RULES = [(cargo_dependency(crates), decision, why) for crates, decision, why in CRATE_RULES]


def cargo_add(crates: str) -> re.Pattern[str]:
    """A `cargo add` command naming one of `crates` (name or name@version). It writes the Cargo.toml
    without Edit or Write, so check_content never sees that change."""
    return re.compile(
        CMD_START + r"cargo\s+(?:\+\S+\s+)?add\b[^;&|\n)`]*?(?<=\s)(" + crates + r")(?:@[^\s\"']*)?(?=\s|$|[;&|)`\"'])",
        re.IGNORECASE,
    )


CARGO_ADD_RULES = [(cargo_add(crates), decision, why) for crates, decision, why in CRATE_RULES]


def crate_name(m: re.Match[str]) -> str:
    return next(g for g in m.groups() if g)


# --- Bash: cargo without --locked ------------------------------------------------------------------

# A cargo command and its arguments, up to the next separator. Uses CMD_START, like cargo_add.
CARGO_COMMAND = re.compile(CMD_START + PATH + r"cargo(?=\s|$)([^;&|\n)`]*)")
# Subcommands that resolve the dependency graph: without --locked or --frozen they can rewrite
# Cargo.lock and fetch new crates. b, c, d, r, and t are Cargo's built-in aliases. cargo-deny,
# cargo-vet (every subcommand, fmt too), and cargo-ndk resolve it through cargo metadata or a
# cargo build; cargo vet without --locked also fetches imported audits into supply-chain/.
CARGO_RESOLVING = frozenset({
    "build", "check", "test", "clippy", "run", "bench", "doc", "llvm-cov", "tree", "metadata", "fetch",
    "fuzz", "miri", "deny", "vet", "ndk", "b", "c", "d", "r", "t",
})
CARGO_LOCK_FLAGS = frozenset({"--locked", "--frozen"})
# Cargo's global options that take the next word as their value: cargo -C native --config k=v build
CARGO_VALUE_OPTIONS = frozenset({"-C", "--config", "-Z", "--color", "--explain"})
# cargo-vet subcommands that write a supply-chain/ directory. settings.json asks for them too, but
# its prefix rules miss a cargo-vet global option before them (cargo vet --locked certify ...).
VET_WRITES = frozenset({
    "certify", "add-exemption", "trust", "import", "prune", "regenerate", "record-violation", "renew", "init",
})


def cargo_words(args: str) -> list[str]:
    """A cargo command's words, without quotes, up to a bare `--` (after it, words go to the program
    or the test harness, so a --locked there doesn't count)."""
    words = [word.strip("\"'") for word in args.split()]
    return words[:words.index("--")] if "--" in words else words


def cargo_subcommand(words: list[str]) -> tuple[str, list[str]]:
    """The subcommand and the words after it, skipping a +toolchain and cargo's global options."""
    i = 1 if words and words[0].startswith("+") else 0
    while i < len(words) and words[i].startswith("-"):
        i += 2 if words[i] in CARGO_VALUE_OPTIONS else 1
    return (words[i], words[i + 1:]) if i < len(words) else ("", [])


def check_cargo_commands(parts: list[str]) -> list[str]:
    """Asks for cargo commands that resolve dependencies without --locked or --frozen (cargo deny,
    cargo vet, and cargo ndk included), for `cargo deny init`, and for cargo-vet subcommands that
    write. `parts` is shell_parts(command)."""
    unlocked: list[str] = []
    vet_writes: list[str] = []
    deny_init = False
    for part in parts:
        for m in CARGO_COMMAND.finditer(part):
            words = cargo_words(m.group(1))
            sub, rest = cargo_subcommand(words)
            if sub in CARGO_RESOLVING and not CARGO_LOCK_FLAGS.intersection(words):
                unlocked.append(f"`cargo {sub}`")
            deny_init |= sub == "deny" and "init" in rest
            if sub == "vet":
                vet_writes += [f"`{word}`" for word in rest if word in VET_WRITES]
    ask: list[str] = []
    if unlocked:
        vet = (" `cargo vet` without `--locked` also fetches imported audits and can rewrite "
               "supply-chain/imports.lock." if "`cargo vet`" in unlocked else "")
        ask.append(
            f"{', '.join(dict.fromkeys(unlocked))} without `--locked` or `--frozen`. Without them, cargo can rewrite "
            f"Cargo.lock and fetch new crates, whose build.rs and proc-macros then run.{vet} Every cargo command runs "
            "with `--locked` (docs/02-dependency-policy.md, Rust crates)."
        )
    if deny_init:
        ask.append(
            "`cargo deny init` writes a template deny.toml. Aegis's deny.toml follows docs/02-dependency-policy.md "
            "(cargo-deny), and every change to a deny.toml is a review trigger (docs/threat-model.md, B4. Review "
            "triggers)."
        )
    if vet_writes:
        ask.append(
            f"The cargo-vet subcommand(s) {', '.join(dict.fromkeys(vet_writes))} write a supply-chain/ directory "
            "(audits, exemptions, imports, or config). Every change to a supply-chain/** file is a review trigger "
            "(docs/threat-model.md, B4. Review triggers), and a new exemption needs the owner's approval "
            "(docs/02-dependency-policy.md, cargo-vet)."
        )
    return ask


def is_test_path(path: str) -> bool:
    p = path.replace("\\", "/")
    return bool(re.search(r"(^|/)(src/test|src/androidTest|src/jvmTest|testing)/", p))


def is_fixture_path(path: str) -> bool:
    return bool(re.search(r"(^|/)testing/fixtures/", path.replace("\\", "/")))


def find(patterns: Iterable[tuple[re.Pattern[str], str]], text: str) -> list[str]:
    return [label for rx, label in patterns if rx.search(text)]


def check_bash(command: str) -> tuple[list[str], list[str]]:
    deny: list[str] = []
    if MALWARE_HOSTS.search(command) and FETCHERS.search(command) and SAMPLE_DOWNLOAD.search(command):
        deny.append(
            "This command downloads a sample from a malware-sample host. Live samples must never enter this working "
            "tree; evaluate real samples only in the isolated lab (docs/04-quality.md, Malware sample handling). Hash or metadata queries "
            "are fine."
        )
    if SAMPLE_ARCHIVE_PASSWORD.search(command):
        deny.append(
            "This command unpacks a password-protected malware sample archive. That isn't allowed in this repo "
            "(docs/04-quality.md, Malware sample handling)."
        )
    if runs_download(command):
        deny.append(
            "This command pipes a download into a shell, or saves one and runs it. Never run `curl ... | sh` or "
            "similar: the developer installs rustup themselves, and host tools install with "
            "`cargo install --locked <tool>@<exact version>` (docs/06-native-code.md, Toolchain and build)."
        )
    parts = shell_parts(command)
    ask = check_cargo_commands(parts)
    for rx, decision, why in CARGO_ADD_RULES:
        m = next(filter(None, (rx.search(part) for part in parts)), None)
        if m:
            (deny if decision == "deny" else ask).append(f"`cargo add` of '{crate_name(m)}', {why}")
    return deny, ask


def check_content(path: str, text: str) -> tuple[list[str], list[str]]:
    deny: list[str] = []
    ask: list[str] = []
    p = path.replace("\\", "/")
    name = p.rsplit("/", 1)[-1]

    if not is_test_path(p):
        for label in find(SECRET_PATTERNS, text):
            deny.append(f"The new content contains {label}. Secrets must never be written to the repo (docs/05-release.md, Signing and secrets).")

    if name == "AndroidManifest.xml" and not is_fixture_path(p):
        for label in find(MANIFEST_DENY, text):
            deny.append(f"This manifest change {label}.")
        for m in USES_RESTRICTED_PERMISSION.finditer(text):
            ask.append(
                f"This change adds restricted permission {m.group(1)}, which docs/permissions-and-policy.md lists as "
                "deliberately not requested. It needs an ADR or doc change and the user's approval."
            )
        if ACCESSIBILITY_SERVICE.search(text):
            ask.append("This change declares an AccessibilityService. ADR-0004 forbids that in the Aegis app.")

    if "/res/xml/" in p and not is_fixture_path(p):
        for label in find(NETWORK_CONFIG_DENY, text):
            deny.append(f"This network security config change {label}.")

    if name.endswith((".kt", ".java")) and not is_test_path(p):
        for label in find(TRUST_ALL, text):
            deny.append(f"The new code contains {label}. That disables TLS verification (NFR-SEC-04).")

    if name.endswith((".gradle.kts", ".gradle", ".toml")):
        m = FORBIDDEN_SDKS.search(text)
        if m:
            deny.append(f"The dependency '{m.group(1)}' is an analytics, ads, or attribution SDK, which NFR-PRIV-02 forbids.")
        m = CRASH_REPORTING_SDKS.search(text)
        if m:
            ask.append(
                f"The dependency '{m.group(1)}' is a crash-reporting SDK. It requires opt-in, and updates to "
                "docs/privacy.md and the Data safety mapping."
            )

    if name == "Cargo.toml":
        for rx, decision, why in CARGO_DEPENDENCY_RULES:
            m = rx.search(text)
            if m:
                (deny if decision == "deny" else ask).append(f"The crate '{crate_name(m)}' is {why}")

    return deny, ask


def emit(decision: str, reasons: list[str]) -> None:
    out = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": "Aegis guard: " + " | ".join(reasons),
        }
    }
    sys.stdout.write(json.dumps(out))


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:  # noqa: BLE001 - fail open on malformed input
        return 0
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}

    if tool == "Bash":
        deny, ask = check_bash(str(ti.get("command", "")))
    elif tool in ("Edit", "Write", "MultiEdit"):
        path = str(ti.get("file_path", ""))
        if tool == "Write":
            text = str(ti.get("content", ""))
        elif tool == "Edit":
            text = str(ti.get("new_string", ""))
        else:
            text = "\n".join(str(e.get("new_string", "")) for e in ti.get("edits", []) or [])
        deny, ask = check_content(path, text)
    else:
        return 0

    if deny:
        emit("deny", deny)
    elif ask:
        emit("ask", ask)
    return 0


if __name__ == "__main__":
    sys.exit(main())
