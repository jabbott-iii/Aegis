#!/usr/bin/env python3
"""PostToolUse checks for the Aegis repository.

Runs after Edit, Write, or MultiEdit and reports project-rule violations back to Claude.
It exits 2 with the findings on stderr, which Claude sees. The edit has already happened,
so these checks are warnings to fix, not blocks.

Checks:
- Kotlin: Android imports in pure modules, `!!` in engine code, GlobalScope, runBlocking,
  and direct logging outside the app's logcat sink. The `!!`, GlobalScope, runBlocking, and
  logging checks are early warnings for a subset of what `./gradlew checkSourceRules` (build-logic
  SourceRules.kt) fails on in CI, over the same files. Keep their prefixes, file scope, and
  exemptions in step with it. Android imports in pure modules fail CI through compilation (the
  modules are pure JVM) and checkModuleGraph.
- AndroidManifest.xml: permissions missing from docs/permissions-and-policy.md, and
  exported components
- Gradle build files: inline dependency versions (the version catalog is required)
- strings.xml: forbidden security claims (ui-and-copy rule)
- Rust under native/ and spikes/ (docs/06-native-code.md, Safety rules; NFR-SEC-08). These mirror
  the `unsafe_code = "forbid"` lint, the clippy lints, and the cargo-deny settings that P0.10
  creates; until then the hook is the only check. Comments, string and char literals, and
  identifiers such as `unsafe_code` are ignored. A bridge crate is any crate under a directory
  named `jni` (native/jni/<process>); its src/, tests/, benches/, and examples/ don't count.
  - .rs outside a bridge crate: `unsafe` blocks (`unsafe extern` blocks too), functions, impls,
    traits, or `#[unsafe(...)]` attributes
  - .rs in a bridge crate: an `unsafe` block or impl without a `// SAFETY:` comment in the
    comment lines directly above it. As in clippy's undocumented_unsafe_blocks, `SAFETY:` is
    case-insensitive, and the search first walks up through the earlier lines of a statement
    that continues onto the block's line (code lines that don't end in `;`, `{`, or `}`), then
    scans the comment lines above them: blank lines and attributes in between are fine, a code
    line ends the comment lines, and a comment on the block's own line doesn't count.
  - any .rs: println!, print!, eprintln!, eprint!, dbg!, or log::, tracing::, android_logger,
    android_log_sys, or __android_log_* use (rule 8). A build script's `println!("cargo:...")`
    is Cargo's instruction channel and is exempt, also when rustfmt wraps it over several lines.
  - Cargo.toml: a dependency with a git source, or a member crate's dependency that doesn't use
    `workspace = true` (a workspace root's [workspace.dependencies] declares the versions, so only
    its git check applies) (docs/02-dependency-policy.md, Rust crates)
  - Cargo.toml and .cargo/config.toml (or the legacy .cargo/config): [patch], [replace],
    [source] replacement, a top-level `paths` override, [build] rustc, rustdoc, rustc-wrapper, or
    rustc-workspace-wrapper, [env], a [target.<triple>] (or [target.<cfg>]) runner, the registry
    credential providers [registry] global-credential-providers and [credential-alias], or a
    top-level `include` (an [[include]] table too), as tables, dotted keys, or inline-table keys.
    A [target.<triple>] linker is fine. Some of these run other programs even during cargo tree
    and cargo metadata (docs/02-dependency-policy.md, Rust crates).
  - rust-toolchain.toml (or the legacy rust-toolchain): a `path` key, which makes rustup use the
    toolchain in that directory
- The repository root: any .cargo/config.toml, .cargo/config, rust-toolchain.toml, or
  rust-toolchain there, because Cargo and rustup read those files from parent directories, so a
  root file would reach every Rust build in native/ and spikes/

Standard library only. Any internal error exits 0, so a hook bug never blocks work.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

MAX_BYTES = 2 * 1024 * 1024

PURE_MODULE_PREFIXES = (
    "engine/apk/", "engine/signatures/", "engine/heuristics/",
    "shield/dns/", "core/model/", "core/common/",
)
NO_BANG_BANG_PREFIXES = (
    "engine/", "shield/", "ai/", "intel/", "core/security/", "core/common/", "core/model/",
)
# The logging facade's only Android adapter, and the only exemption from the logging rules.
LOGCAT_SINK = re.compile(r"^app/src/main/kotlin/(.+/)?logging/LogcatSink\.kt$")

ANDROID_IMPORT = re.compile(r"^\s*import\s+(android|androidx)\.", re.MULTILINE)
GLOBAL_SCOPE = re.compile(r"\bGlobalScope\b")
RUN_BLOCKING = re.compile(r"\brunBlocking\b")
# Not a member call (`w.println(`), not part of a longer name, and not a declaration (`fun println(`).
BARE = r"(?<![\w.$])(?<!\bfun\s)"
DIRECT_LOGGING = re.compile(
    rf"(^\s*import\s+android\.util\.Log\b|{BARE}Log\.[vdiwe]\s*\(|{BARE}println\s*\()", re.MULTILINE
)
# String literals, block comments that close on the same line, and line comments, matched in one
# left-to-right pass so that whichever starts first wins: "image/*" is a string, not a comment.
CODE_NOISE = re.compile(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//.*$')

USES_PERMISSION = re.compile(r'<uses-permission(?:-sdk-23)?[^>]*android:name\s*=\s*"([^"]+)"')
EXPORTED_TRUE = re.compile(r'android:exported\s*=\s*"true"')

INLINE_DEPENDENCY = re.compile(
    r'\b(implementation|api|ksp|kapt|compileOnly|runtimeOnly|testImplementation|androidTestImplementation|'
    r'debugImplementation|releaseImplementation|classpath)\s*\(\s*"[^"$]+:[^"$]+:[^"$]+"\s*\)'
)

FORBIDDEN_CLAIMS = [
    "100% protection", "100% safe", "guaranteed", "unhackable", "invisible to ai",
    "ai can't access", "ai cannot access", "blocks inbound", "inbound protection",
    "real-time file protection", "completely safe", "fully protected",
]

# --- Rust (native/ and spikes/) -------------------------------------------------------------------

RUST_ROOTS = ("native/", "spikes/")
# A crate's own directories: a `jni` below one of them is a module, not a bridge crate
CRATE_DIRS = ("src", "tests", "benches", "examples")
# Where a comment, a string, or a char literal can start. Raw strings (r"..", r#".."#, br"..")
# need the r to stand alone, so r#unsafe (a raw identifier) and names ending in r aren't strings.
RUST_LITERAL_START = re.compile(r'//|/\*|(?<![A-Za-z0-9_])[bc]?r(#*)"|"|\'')
RUST_CHAR = re.compile(r"""'(?:\\(?:x[0-9A-Fa-f]{2}|u\{[0-9A-Fa-f_]{1,6}\}|.)|[^\\'\n])'""")
# `unsafe` the keyword, not part of a name (unsafe_code, undocumented_unsafe_blocks, r#unsafe).
UNSAFE = r"(?<![\w#])unsafe"
# What clippy's undocumented_unsafe_blocks wants a SAFETY comment on: an unsafe block or impl
UNSAFE_DOCUMENTED = re.compile(UNSAFE + r"(?:\s*\{|\s+impl\b)")
# Literals are blanked to "" first, so `unsafe extern "C" fn` arrives as `unsafe extern "" fn`.
# Blocks, #[unsafe(...)] attributes, extern blocks, named fns (not `unsafe fn(..)` pointer types),
# impls, traits, and auto traits: what the `unsafe_code` lint rejects.
UNSAFE_ITEM = re.compile(
    UNSAFE + r'(?:\s*[{(]|\s+(?:extern\s*(?:""\s*)?)?(?:fn\s+\w|\{)|\s+(?:auto\s+)?(?:impl|trait)\b)'
)
# Case-insensitive, as in clippy's undocumented_unsafe_blocks (// Safety: counts)
SAFETY_MARK = re.compile(r"\bSAFETY:", re.IGNORECASE)
# In the comment-marking mode of rust_code_lines, each comment becomes one of these characters.
SAFETY_NOTE, COMMENT = "\x01", "\x02"
ATTRIBUTE_LINE = re.compile(r"^#!?\[.*\]$")
# A code line ending in one of these ends a statement or opens or closes a block, so the walk up
# through a statement's earlier lines (has_safety_comment) stops below it.
STATEMENT_END = (";", "{", "}")
RUST_PRINT = re.compile(r"(?<![\w])(?:e?print(?:ln)?|dbg)\s*!\s*[(\[{]")
RUST_LOG = re.compile(
    r"(?<![\w:])(?:::)?(?:log|tracing)::|(?<![\w])(?:android_logger|android_log_sys)\b|(?<![\w])__android_log_\w+"
)
# Matched on text that keeps string literals, so a string on the line after `println!(` counts.
CARGO_INSTRUCTION = re.compile(r'(?<![\w])println\s*!\s*\(\s*(?:r#*)?"cargo:')

# A table header: [name], or an array of tables such as [[bin]], which ends a dependency table
TOML_TABLE = re.compile(r"^\s*(\[\[?)\s*(.+?)\s*\]\]?\s*$")
TOML_KEY = re.compile(
    r"""^\s*["']?([A-Za-z0-9_-]+)["']?\s*(?:\.\s*["']?([A-Za-z0-9_-]+)["']?\s*)?=\s*(.*)$"""
)
TOML_STRING = re.compile(r'"(?:\\.|[^"\\])*"|\'[^\']*\'')
TABLE_KEY = r"""(?:'[^']*'|"[^"]*"|[^.'"]+)"""
CRATE_KEY = r"""\.\s*["']?([A-Za-z0-9_-]+)["']?"""
# [dependencies], [dev-dependencies], [build-dependencies], [target.<cfg>.dependencies],
# and the one-crate form [dependencies.<name>]
MEMBER_DEPENDENCIES = re.compile(
    r"(?:target\." + TABLE_KEY + r"\.)?(?:dev[-_]|build[-_])?dependencies(?:" + CRATE_KEY + r")?"
)
WORKSPACE_DEPENDENCIES = re.compile(r"workspace\.dependencies(?:" + CRATE_KEY + r")?")
PATCH_DEPENDENCIES = re.compile(r"patch\." + TABLE_KEY + r"(?:" + CRATE_KEY + r")?")
WORKSPACE_TRUE = re.compile(r"\bworkspace\s*=\s*true\b")
GIT_SOURCE = re.compile(r"\bgit\s*=")
# Any TOML key path: bare or quoted parts joined by dots (build.rustc-wrapper, patch."crates-io")
TOML_KEY_PART = r"""(?:"(?:\\.|[^"\\])*"|'[^']*'|[A-Za-z0-9_-]+)"""
TOML_KEY_PATH = TOML_KEY_PART + r"(?:\s*\.\s*" + TOML_KEY_PART + r")*"
TOML_ENTRY = re.compile(r"^\s*(" + TOML_KEY_PATH + r")\s*=(.*)$")
TOML_PART = re.compile(r""""((?:\\.|[^"\\])*)"|'([^']*)'|([A-Za-z0-9_-]+)""")
# A key inside an inline table, once its string values are blanked
INLINE_KEY = re.compile(r"[{,]\s*(" + TOML_KEY_PATH + r")\s*=")
# Group 1 is a quoted key (followed by . or =), which stays; any other string is a value
TOML_STRING_VALUE = re.compile(r"""("(?:\\.|[^"\\])*"|'[^']*')(?=\s*[.=])|"(?:\\.|[^"\\])*"|'[^']*'""")
# Cargo configuration that swaps in other code or runs other programs (docs/02-dependency-policy.md,
# Rust crates). Cargo reads only the kebab-case keys: rustc_wrapper is an unused key.
# Top-level tables, or keys: `include` is a string, an array, or [[include]] tables.
CARGO_OVERRIDE_TABLES = ("patch", "replace", "source", "env", "credential-alias", "include")
# [build] keys that name a program Cargo runs
BUILD_PROGRAMS = ("rustc", "rustdoc", "rustc-wrapper", "rustc-workspace-wrapper")


def rel_path(file_path: str, project_dir: str) -> str:
    try:
        return Path(file_path).resolve().relative_to(Path(project_dir).resolve()).as_posix()
    except Exception:  # noqa: BLE001
        return Path(file_path).as_posix()


def is_checked_source(rel: str) -> bool:
    """The files checkSourceRules scans: each module's src/ tree, minus test source sets
    (test*, androidTest*, screenshotTest*) and the testing:* helpers. build-logic isn't a module."""
    if rel.startswith(("testing/", "build-logic/")):
        return False
    source_set = re.search(r"(^|/)src/([^/]+)/", rel)
    return bool(source_set) and not source_set.group(2).startswith(("test", "androidTest", "screenshotTest"))


def code_lines(text: str) -> list[tuple[int, str]]:
    """Lines with string literals and comments removed (approximate, good enough for linting)."""
    out = []
    in_block = False
    for i, line in enumerate(text.splitlines(), start=1):
        if in_block:
            if "*/" in line:
                line = line.split("*/", 1)[1]
                in_block = False
            else:
                continue
        line = CODE_NOISE.sub(lambda m: '""' if m.group(0).startswith('"') else "", line)
        if "/*" in line:  # only a real block-comment opener is left, and it runs past this line
            line = line.split("/*", 1)[0]
            in_block = True
        out.append((i, line))
    return out


def lines_matching(text: str, rx: re.Pattern[str], limit: int = 5) -> list[int]:
    hits = [n for n, line in code_lines(text) if rx.search(line)]
    return hits[:limit]


def check_kotlin(rel: str, text: str) -> list[str]:
    if not is_checked_source(rel):
        return []
    issues: list[str] = []
    if rel.startswith(PURE_MODULE_PREFIXES) and ANDROID_IMPORT.search(text):
        issues.append("Android/AndroidX import in a pure-Kotlin module. Move platform code behind an interface "
                      "with an adapter in engine:scanner, shield:vpn, or app (docs/01-architecture.md, Module layout).")
    if rel.startswith(NO_BANG_BANG_PREFIXES):
        lines = lines_matching(text, re.compile(r"!!"))
        if lines:
            issues.append(f"`!!` used at line(s) {lines}. Engine code must handle absence explicitly (kotlin-engine rule).")
    lines = lines_matching(text, GLOBAL_SCOPE)
    if lines:
        issues.append(f"GlobalScope at line(s) {lines}. Use structured concurrency with an injected scope.")
    lines = lines_matching(text, RUN_BLOCKING)
    if lines:
        issues.append(f"runBlocking in main sources at line(s) {lines}.")
    if not LOGCAT_SINK.match(rel):
        lines = lines_matching(text, DIRECT_LOGGING)
        if lines:
            issues.append(f"Direct logging (android.util.Log/println) at line(s) {lines}. Use the core:common "
                          "logging facade and keep PII out of logs (docs/privacy.md, Logging).")
    return issues


def check_manifest(rel: str, text: str, project_dir: str) -> list[str]:
    if rel.startswith("testing/fixtures/"):
        return []
    issues: list[str] = []
    policy = Path(project_dir) / "docs" / "permissions-and-policy.md"
    policy_text = policy.read_text(encoding="utf-8", errors="replace") if policy.is_file() else ""
    undocumented = sorted({
        name for name in USES_PERMISSION.findall(text)
        if name.rsplit(".", 1)[-1] not in policy_text
    })
    if undocumented:
        issues.append(f"Permission(s) not in docs/permissions-and-policy.md: {', '.join(undocumented)}. "
                      "Run /add-permission (disclosure, fallback, Play declaration, docs/privacy.md update).")
    exported = len(EXPORTED_TRUE.findall(text))
    if exported:
        issues.append(f"{exported} component(s) marked android:exported=\"true\". Confirm each is in the allowed "
                      "exported set, protected or input-validated, and reflected in docs/threat-model.md B3.")
    return issues


def check_gradle(rel: str, text: str) -> list[str]:
    if rel.endswith("settings.gradle.kts"):
        return []
    lines = lines_matching_raw(text, INLINE_DEPENDENCY)
    if lines:
        return [f"Inline dependency coordinates at line(s) {lines}. Declare them in gradle/libs.versions.toml "
                "and reference the catalog alias (build-and-dependencies rule)."]
    return []


def lines_matching_raw(text: str, rx: re.Pattern[str], limit: int = 5) -> list[int]:
    hits = [i for i, line in enumerate(text.splitlines(), start=1) if rx.search(line)]
    return hits[:limit]


def check_strings(text: str) -> list[str]:
    lower = text.lower()
    found = [p for p in FORBIDDEN_CLAIMS if p in lower]
    if found:
        return [f"Forbidden or unverified security claim(s): {', '.join(repr(p) for p in found)}. "
                "Use the approved wording in .claude/rules/ui-and-copy.md and the feature specs."]
    return []


def comment_mark(comment: str) -> str:
    return SAFETY_NOTE if SAFETY_MARK.search(comment) else COMMENT


def rust_code_lines(text: str, keep_strings: bool = False, mark_comments: bool = False) -> list[tuple[int, str]]:
    """Rust lines with comments, strings, and char literals blanked out ("" and ''), keeping the
    line numbers. Unlike code_lines, it follows Rust's lexer: nested block comments, multi-line
    and raw strings (r#"..."#), byte and C strings, and char literals such as '"' next to
    lifetimes ('a). keep_strings keeps string literals as written; mark_comments puts one
    character where each comment starts: SAFETY_NOTE if it contains `SAFETY:` (in any case),
    else COMMENT."""
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        m = RUST_LITERAL_START.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i:m.start()])
        token, i = m.group(0), m.start()
        if token == "//":
            end = text.find("\n", i)
            end = n if end < 0 else end
            if mark_comments:
                out.append(comment_mark(text[i:end]))
            i = end
        elif token == "/*":  # block comments nest in Rust
            depth, end = 0, i
            while end < n:
                if text.startswith("/*", end):
                    depth, end = depth + 1, end + 2
                elif text.startswith("*/", end):
                    depth, end = depth - 1, end + 2
                    if depth == 0:
                        break
                else:
                    end += 1
            out.append((comment_mark(text[i:end]) if mark_comments else "") + "\n" * text.count("\n", i, end))
            i = end
        elif token == "'":
            char = RUST_CHAR.match(text, i)
            out.append("''" if char else "'")  # otherwise a lifetime or a label
            i = char.end() if char else i + 1
        elif m.group(1) is not None:  # a raw string: no escapes, ends at the quote and its hashes
            close = '"' + m.group(1)
            end = text.find(close, m.end())
            end = n if end < 0 else end + len(close)
            out.append(text[i:end] if keep_strings else '""' + "\n" * text.count("\n", i, end))
            i = end
        else:  # a string with escapes, possibly over several lines
            end = i + 1
            while end < n and text[end] != '"':
                end += 2 if text[end] == "\\" else 1
            end = min(end + 1, n)
            out.append(text[i:end] if keep_strings else '""' + "\n" * text.count("\n", i, end))
            i = end
    return list(enumerate("".join(out).split("\n"), start=1))


def in_rust_scope(rel: str) -> bool:
    return rel.startswith(RUST_ROOTS)


def is_bridge(rel: str) -> bool:
    """Whether the file belongs to a bridge crate: a directory named `jni` in the crate's path,
    which ends where the crate's own src/, tests/, benches/, or examples/ starts. So
    native/jni/parser/src/lib.rs is a bridge file, and native/crates/apk/src/jni/mod.rs isn't."""
    parts = rel.split("/")[:-1]
    for k, part in enumerate(parts):
        if part in CRATE_DIRS:
            parts = parts[:k]
            break
    return "jni" in parts


def marked_code(line: str) -> str:
    """A line of rust_code_lines(text, mark_comments=True) without its comment marks."""
    return line.replace(SAFETY_NOTE, "").replace(COMMENT, "").strip()


def continues(line: str) -> bool:
    """Whether a marked line is code that doesn't end in `;`, `{`, or `}`, so the statement it
    belongs to goes on to the next line (`let v = f(`, `len,`, `.iter()`, `let x: u8 =`)."""
    code = marked_code(line)
    return bool(code) and not code.endswith(STATEMENT_END)


def has_safety_comment(n: int, marked: dict[int, str]) -> bool:
    """A case-insensitive `SAFETY:` comment in the comment lines directly above line n, or above
    the statement that continues onto line n. As in clippy's undocumented_unsafe_blocks, the
    search first walks up through the statement's earlier lines (continues), then scans the
    comment lines above them: blank lines and attributes in between are fine, a code line ends the
    search, and a comment on line n itself, or on an earlier line of its statement, doesn't count.
    A multi-line string's first line is a code line (it holds ""), so text inside a string never
    counts. `marked` is rust_code_lines(text, mark_comments=True)."""
    start = n  # the first line of the statement that holds line n
    while start > 1 and continues(marked[start - 1]):
        start -= 1
    for k in range(start - 1, 0, -1):
        line = marked[k]
        code = marked_code(line)
        if code and not ATTRIBUTE_LINE.match(code):
            return False
        if SAFETY_NOTE in line:
            return True
    return False


def check_rust(rel: str, text: str) -> list[str]:
    if not in_rust_scope(rel):
        return []
    issues: list[str] = []
    code = rust_code_lines(text)
    if is_bridge(rel):
        marked = dict(rust_code_lines(text, mark_comments=True))
        lines = [n for n, line in code if UNSAFE_DOCUMENTED.search(line) and not has_safety_comment(n, marked)][:5]
        if lines:
            issues.append(f"`unsafe` block or impl at line(s) {lines} without a `// SAFETY:` comment in the comment "
                          "lines directly above it, or above the statement it is part of; a comment on the same line "
                          "doesn't count (docs/06-native-code.md, Safety rules).")
    else:
        lines = [n for n, line in code if UNSAFE_ITEM.search(line)][:5]
        if lines:
            issues.append(f"`unsafe` at line(s) {lines} outside a JNI bridge crate. Only bridge crates, under a `jni` "
                          "directory such as native/jni/<process>, may use `unsafe`; core crates forbid it "
                          "(docs/06-native-code.md, Safety rules; NFR-SEC-08).")
    # A build script's cargo: instructions, counted per line where their println! starts
    instructions: dict[int, int] = {}
    if rel.rsplit("/", 1)[-1] == "build.rs":
        kept = "\n".join(line for _, line in rust_code_lines(text, keep_strings=True))
        start, pos = 1, 0
        for m in CARGO_INSTRUCTION.finditer(kept):
            start, pos = start + kept.count("\n", pos, m.start()), m.start()
            instructions[start] = instructions.get(start, 0) + 1
    lines = [
        n for n, line in code
        if RUST_LOG.search(line) or len(RUST_PRINT.findall(line)) > instructions.get(n, 0)
    ][:5]
    if lines:
        issues.append(f"Printing or logging (println!, print!, eprintln!, eprint!, dbg!, log::, tracing::, "
                      f"android_logger, android_log_sys, __android_log_*) at line(s) {lines}. Native code never "
                      "prints or logs: return event codes and counts, and Kotlin logs them through the core:common "
                      "facade (rule 8; docs/06-native-code.md, Safety rules; docs/privacy.md, Logging).")
    return issues


def toml_code(line: str) -> str:
    """A TOML line without its comment (a # outside strings)."""
    quote = ""
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 2
                continue
            if c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c == "#":
            return line[:i]
        i += 1
    return line


def bracket_depth(value: str) -> int:
    bare = TOML_STRING.sub('""', value)
    return bare.count("{") + bare.count("[") - bare.count("}") - bare.count("]")


def gather_value(value: str, lines: list[str], i: int) -> tuple[str, int]:
    """A value that opens an inline table or array over several lines, joined with the lines up
    to where it closes, and the index of the line after it. The depth is counted line by line, so
    an unclosed array costs linear time, not quadratic."""
    parts, depth = [value], bracket_depth(value)
    while depth > 0 and i < len(lines):
        parts.append(lines[i])
        depth += bracket_depth(lines[i])
        i += 1
    return " ".join(parts), i


def dependency_table(header: str) -> tuple[str, str | None]:
    """The kind of a Cargo.toml table ("member", "workspace", "patch", or "" for any other table)
    and, for the one-crate form such as [dependencies.<name>], the crate's name."""
    for kind, rx in (("member", MEMBER_DEPENDENCIES), ("workspace", WORKSPACE_DEPENDENCIES),
                     ("patch", PATCH_DEPENDENCIES)):
        m = rx.fullmatch(header)
        if m:
            return kind, m.group(1)
    return "", None


def check_cargo_manifest(rel: str, text: str) -> list[str]:
    if not in_rust_scope(rel):
        return []
    lines = [toml_code(line) for line in text.split("\n")]
    deps: list[dict] = []  # one per crate and table: line, crate, kind, workspace, git
    kind, single, table = "", None, {}
    i = 0
    while i < len(lines):
        number, line = i + 1, lines[i]
        i += 1
        header = TOML_TABLE.match(line)
        if header:
            kind, single = dependency_table(header.group(2))
            table = {}
            if kind and single:
                table[single] = {"line": number, "crate": single, "kind": kind, "workspace": False, "git": False}
                deps.append(table[single])
            continue
        m = TOML_KEY.match(line) if kind else None
        if not m:
            continue
        key, attr, value = m.groups()
        value, i = gather_value(value, lines, i)  # an inline table or array over several lines
        crate, attr = (single, key) if single else (key, attr)
        dep = table.get(crate)
        if dep is None:
            dep = table[crate] = {"line": number, "crate": crate, "kind": kind, "workspace": False, "git": False}
            deps.append(dep)
        bare = TOML_STRING.sub('""', value)
        if attr is None:  # crate = "1.0", or crate = { ... }
            dep["workspace"] |= bool(WORKSPACE_TRUE.search(bare))
            dep["git"] |= bool(GIT_SOURCE.search(bare))
        elif attr == "workspace":  # crate.workspace = true, or workspace = true in [dependencies.crate]
            dep["workspace"] |= bare.strip() == "true"
        elif attr == "git":
            dep["git"] = True

    issues: list[str] = []
    git = [d for d in deps if d["git"]][:5]
    if git:
        issues.append(f"Git dependency source(s) at line(s) {[d['line'] for d in git]}: "
                      f"{', '.join(d['crate'] for d in git)}. Crates come from crates.io only "
                      "(docs/02-dependency-policy.md, Rust crates).")
    not_inherited = [d for d in deps if d["kind"] == "member" and not d["workspace"]][:5]
    if not_inherited:
        issues.append(f"Dependency(ies) without `workspace = true` at line(s) {[d['line'] for d in not_inherited]}: "
                      f"{', '.join(d['crate'] for d in not_inherited)}. Declare each crate once in its workspace "
                      "root's [workspace.dependencies] (for example native/Cargo.toml) with an exact =x.y.z version, "
                      "and write `name = { workspace = true }` in the member crate (docs/02-dependency-policy.md, "
                      "Rust crates).")
    return issues + cargo_override_issues(text)


def toml_segments(key: str) -> list[str]:
    """A key path's parts without their quotes: `patch."crates-io"` gives patch and crates-io."""
    return [next(g for g in m.groups() if g is not None) for m in TOML_PART.finditer(key)]


def toml_entries(text: str) -> list[tuple[int, list[str], str | None]]:
    """(line, full key path, value) for each table header (value None) and key of a TOML file.
    Comments are removed, multi-line values are gathered, and the keys of an inline table
    (`build = { rustc-wrapper = "x" }`) are added under the key's path, all at any depth."""
    lines = [toml_code(line) for line in text.split("\n")]
    entries: list[tuple[int, list[str], str | None]] = []
    table: list[str] = []
    i = 0
    while i < len(lines):
        number, line = i + 1, lines[i]
        i += 1
        header = TOML_TABLE.match(line)
        if header:
            table = toml_segments(header.group(2))
            entries.append((number, table, None))
            continue
        m = TOML_ENTRY.match(line)
        if not m:
            continue
        key, value = m.groups()
        value, i = gather_value(value, lines, i)
        path = table + toml_segments(key)
        entries.append((number, path, value))
        kept = TOML_STRING_VALUE.sub(lambda s: s.group(0) if s.group(1) else '""', value)
        entries += [(number, path + toml_segments(k.group(1)), value) for k in INLINE_KEY.finditer(kept)]
    return entries


def cargo_override(path: list[str]) -> bool:
    """[patch], [replace], [source] replacement, [env], [credential-alias], a top-level `include`
    or `paths` override, [build] rustc, rustdoc, rustc-wrapper, or rustc-workspace-wrapper, a
    [target.<triple>] or [target.<cfg>] runner (not linker, and not a crate named runner in
    [target.<cfg>.dependencies]), or [registry] global-credential-providers."""
    return bool(path) and (
        path[0] in CARGO_OVERRIDE_TABLES
        or path == ["paths"]
        or (path[0] == "build" and len(path) > 1 and path[1] in BUILD_PROGRAMS)
        or (path[0] == "target" and len(path) == 3 and path[2] == "runner")
        or path[:2] == ["registry", "global-credential-providers"]
    )


def toolchain_override(path: list[str]) -> bool:
    """The `path` key of rust-toolchain.toml's [toolchain] table (also as toolchain.path, or in an
    inline table)."""
    return path == ["toolchain", "path"]


def toml_overrides(text: str, forbidden) -> list[tuple[int, str]]:
    """(line, key) for each table or key that `forbidden` matches, once per line; the keys of a
    forbidden table aren't listed again."""
    found: dict[int, str] = {}
    in_forbidden_table = False
    for number, path, value in toml_entries(text):
        if value is None:
            in_forbidden_table = forbidden(path)
            if in_forbidden_table:
                found.setdefault(number, "[" + ".".join(path) + "]")
        elif not in_forbidden_table and forbidden(path):
            found.setdefault(number, ".".join(path))
    return list(found.items())[:5]


def cargo_override_issues(text: str) -> list[str]:
    found = toml_overrides(text, cargo_override)
    if not found:
        return []
    return [f"Cargo configuration override(s) at line(s) {[n for n, _ in found]}: {', '.join(k for _, k in found)}. "
            "In native/ and spikes/, no Cargo manifest or .cargo/config.toml uses [patch], [replace], [source] "
            "replacement, `paths` overrides, [build] rustc, rustdoc, rustc-wrapper, or rustc-workspace-wrapper, "
            "[env], a [target.<triple>] runner, registry credential providers ([registry] "
            "global-credential-providers, [credential-alias]), or a top-level `include`: they can swap in other "
            "code or run other programs, some even during cargo tree and cargo metadata. A [target.<triple>] "
            "linker is fine (docs/02-dependency-policy.md, Rust crates)."]


# Cargo merges .cargo/config.toml from every parent directory into each command, and rustup reads
# rust-toolchain files from parent directories too, so the repository root must have neither.
ROOT_CARGO_FILES = (".cargo/config.toml", ".cargo/config", "rust-toolchain.toml", "rust-toolchain")
ROOT_CARGO_MESSAGE = ("A Cargo configuration or rust-toolchain file at the repository root. Cargo merges "
                      ".cargo/config.toml from every parent directory into each command, and rustup reads "
                      "rust-toolchain files from parent directories, so a root file would reach every Rust build "
                      "in native/ and spikes/. Keep these files inside native/ (docs/02-dependency-policy.md, "
                      "Rust crates).")


def check_cargo_config(rel: str, text: str) -> list[str]:
    if rel in ROOT_CARGO_FILES:
        return [ROOT_CARGO_MESSAGE]
    return cargo_override_issues(text) if in_rust_scope(rel) else []


def check_rust_toolchain(rel: str, text: str) -> list[str]:
    if rel in ROOT_CARGO_FILES:
        return [ROOT_CARGO_MESSAGE]
    if not in_rust_scope(rel):
        return []
    found = toml_overrides(text, toolchain_override)
    if not found:
        return []
    return [f"A `path` key at line(s) {[n for n, _ in found]} of a rust-toolchain file. It makes rustup use the "
            "toolchain in that directory, whose cargo and rustc then run even for cargo tree and cargo metadata. "
            "Name a pinned channel instead (docs/02-dependency-policy.md, Rust crates; docs/06-native-code.md, "
            "Toolchain and build)."]


def main() -> int:
    try:
        data = json.load(sys.stdin)
        ti = data.get("tool_input") or {}
        file_path = str(ti.get("file_path", ""))
        if not file_path:
            return 0
        project_dir = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
        path = Path(file_path)
        if not path.is_file() or path.stat().st_size > MAX_BYTES:
            return 0
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = rel_path(file_path, project_dir)
        name = path.name

        issues: list[str] = []
        if name.endswith(".kt"):
            issues = check_kotlin(rel, text)
        elif name == "AndroidManifest.xml":
            issues = check_manifest(rel, text, project_dir)
        elif name.endswith(".gradle.kts"):
            issues = check_gradle(rel, text)
        elif name == "strings.xml" and "/res/values" in f"/{rel}":
            issues = check_strings(text)
        elif name.endswith(".rs"):
            issues = check_rust(rel, text)
        elif name == "Cargo.toml":
            issues = check_cargo_manifest(rel, text)
        elif name in ("config.toml", "config") and path.parent.name == ".cargo":
            issues = check_cargo_config(rel, text)
        elif name in ("rust-toolchain.toml", "rust-toolchain"):
            issues = check_rust_toolchain(rel, text)

        if issues:
            sys.stderr.write(f"Aegis post-edit checks for {rel}:\n" + "\n".join(f"- {i}" for i in issues) + "\n")
            return 2
        return 0
    except Exception:  # noqa: BLE001 - never block work because of a hook bug
        return 0


if __name__ == "__main__":
    sys.exit(main())
