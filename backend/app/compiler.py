"""Production multi-version Solidity compiler selection and invocation."""
from __future__ import annotations

import json
import os
import posixpath
import re
import shutil
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOLC_CACHE = REPOSITORY_ROOT / ".cache" / "solc-bins"
LOCAL_SOLC_SCRIPT = REPOSITORY_ROOT / "backend" / "solc" / "compile.cjs"
LOCAL_SOLCJS = REPOSITORY_ROOT / "backend" / "solc" / "node_modules" / ".bin" / "solcjs"

COMMENT_RE = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
PRAGMA_RE = re.compile(r"pragma\s+solidity\s+([^;]+);")
IMPORT_RE = re.compile(r"""import\s+(?:[^;"']*?\s+from\s+)?["']([^"']+)["']\s*;""")
VER_TOKEN_RE = re.compile(r"^(>=|<=|>|<|=|\^|~)?\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?$")


@dataclass(frozen=True)
class CompilerBinary:
    version: tuple[int, int, int]
    version_str: str
    command: tuple[str, ...]
    is_native: bool


class CompilerError(Exception):
    def __init__(self, status_code: int, code: str, message: str, diagnostics: list[str] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.diagnostics = diagnostics or [message]


def _strip_comments(source: str) -> str:
    return COMMENT_RE.sub(" ", source)


def _parse_version_tuple(raw: str) -> tuple[int, int, int] | None:
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", raw)
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


@lru_cache(maxsize=32)
def _probe_version(command: tuple[str, ...]) -> tuple[tuple[int, int, int], str] | None:
    try:
        proc = subprocess.run(
            [*command, "--version"],
            text=True,
            capture_output=True,
            timeout=15,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    text = proc.stdout + "\n" + proc.stderr
    m = re.search(r"Version:\s*([0-9]+\.[0-9]+\.[0-9]+[^\s]*)|([0-9]+\.[0-9]+\.[0-9]+\+commit\.[0-9a-fA-F]+)", text)
    if m:
        full = m.group(1) or m.group(2)
        ver = _parse_version_tuple(full)
        if ver:
            # Strip trailing .Emscripten.clang suffix if solc-js returns extra dots after commit
            cm = re.match(r"^(\d+\.\d+\.\d+\+commit\.[0-9a-fA-F]+)", full)
            return ver, (cm.group(1) if cm else full)
    ver = _parse_version_tuple(text)
    if ver:
        return ver, f"{ver[0]}.{ver[1]}.{ver[2]}"
    return None


def discover_compilers() -> list[CompilerBinary]:
    """Return all usable Solidity compilers, highest version and native preferred."""
    configured = os.getenv("SMARTSHIELD_SOLC_BIN")
    bins: list[CompilerBinary] = []
    seen_commands: set[tuple[str, ...]] = set()

    def try_add(cmd: tuple[str, ...], is_native: bool) -> None:
        if cmd in seen_commands:
            return
        seen_commands.add(cmd)
        probed = _probe_version(cmd)
        if probed:
            ver, full = probed
            bins.append(CompilerBinary(ver, full, cmd, is_native))

    if configured:
        p = Path(configured)
        if p.is_file() and os.access(p, os.X_OK):
            try_add((str(p),), True)
        return bins

    solc_dir = Path(os.getenv("SMARTSHIELD_SOLC_DIR", str(DEFAULT_SOLC_CACHE)))
    if solc_dir.is_dir():
        for exe_name in ("solc.exe", "solc"):
            for cand in sorted(solc_dir.glob(f"*/{exe_name}")):
                if cand.is_file() and os.access(cand, os.X_OK):
                    try_add((str(cand),), True)

    which_solc = shutil.which("solc")
    if which_solc and Path(which_solc).is_file():
        try_add((which_solc,), True)

    node = shutil.which("node")
    if node and LOCAL_SOLC_SCRIPT.is_file():
        try_add((node, str(LOCAL_SOLC_SCRIPT)), False)

    if LOCAL_SOLCJS.is_file() and os.access(LOCAL_SOLCJS, os.X_OK):
        try_add((str(LOCAL_SOLCJS),), False)

    bins.sort(key=lambda b: (b.version, 1 if b.is_native else 0), reverse=True)
    return bins


def _expand_comparator(token: str) -> list[tuple[str, tuple[int, int, int]]] | None:
    m = VER_TOKEN_RE.match(token.strip())
    if not m:
        return None
    op = m.group(1) or "="
    major = int(m.group(2))
    minor_raw, patch_raw = m.group(3), m.group(4)
    minor = int(minor_raw) if minor_raw is not None else 0
    patch = int(patch_raw) if patch_raw is not None else 0

    if op == "^":
        lower = (major, minor, patch)
        if major > 0:
            upper = (major + 1, 0, 0)
        elif minor > 0:
            upper = (0, minor + 1, 0)
        else:
            upper = (0, 0, patch + 1)
        return [(">=", lower), ("<", upper)]
    if op == "~":
        lower = (major, minor, patch)
        upper = (major, minor + 1, 0) if minor_raw is not None else (major + 1, 0, 0)
        return [(">=", lower), ("<", upper)]
    if op == "=" and minor_raw is None:
        return [(">=", (major, 0, 0)), ("<", (major + 1, 0, 0))]
    if op == "=" and patch_raw is None:
        return [(">=", (major, minor, 0)), ("<", (major, minor + 1, 0))]
    if op == "<=" and patch_raw is None:
        return [("<", (major, minor + 1, 0))] if minor_raw is not None else [("<", (major + 1, 0, 0))]
    if op == ">" and patch_raw is None:
        return [(">=", (major, minor + 1, 0))] if minor_raw is not None else [(">=", (major + 1, 0, 0))]
    return [(op, (major, minor, patch))]


def _clause_matches(clause: str, ver: tuple[int, int, int]) -> bool | None:
    clause = clause.strip()
    if not clause:
        return None
    # Handle hyphen ranges: A - B
    if " - " in clause:
        parts = clause.split(" - ", 1)
        c1 = _expand_comparator(">=" + parts[0].strip())
        c2 = _expand_comparator("<=" + parts[1].strip())
        if not c1 or not c2:
            return None
        checks = c1 + c2
    else:
        # Normalize spaces between operator and version (e.g. ">= 0.4.22")
        normalized = re.sub(r"(>=|<=|>|<|=|\^|~)\s+", r"\1", clause)
        checks = []
        for tok in normalized.split():
            exp = _expand_comparator(tok)
            if not exp:
                return None
            checks.extend(exp)
    for op, target in checks:
        if op == "=" and ver != target:
            return False
        if op == ">=" and ver < target:
            return False
        if op == "<=" and ver > target:
            return False
        if op == ">" and ver <= target:
            return False
        if op == "<" and ver >= target:
            return False
    return True


def version_satisfies_pragma(ver: tuple[int, int, int], pragma_expr: str) -> bool:
    clauses = pragma_expr.split("||")
    parsed_any = False
    for cl in clauses:
        res = _clause_matches(cl, ver)
        if res is not None:
            parsed_any = True
            if res:
                return True
    if not parsed_any:
        return False
    return False


def _pragmas_theoretically_satisfiable(pragmas: list[str]) -> bool:
    """Check whether any realistic Solidity version (0.1.0..0.9.30) could satisfy all pragmas."""
    for major, max_min in [(0, 9)]:
        for minor in range(0, max_min + 1):
            for patch in range(0, 35):
                v = (major, minor, patch)
                if all(version_satisfies_pragma(v, p) for p in pragmas):
                    return True
    return False


def extract_pragmas(sources: dict[str, str]) -> list[str]:
    pragmas: list[str] = []
    for content in sources.values():
        clean = _strip_comments(content)
        for m in PRAGMA_RE.finditer(clean):
            pragmas.append(m.group(1).strip())
    return pragmas


def select_compiler(sources: dict[str, str], available: list[CompilerBinary] | None = None) -> CompilerBinary:
    compilers = available if available is not None else discover_compilers()
    if not compilers:
        raise CompilerError(
            503,
            "solc_unavailable",
            "No Solidity compiler was found. Install solc binaries in .cache/solc-bins or backend/solc.",
        )

    pragmas = extract_pragmas(sources)
    if not pragmas:
        # Default to 0.8.20 when present, otherwise highest installed compiler
        for b in compilers:
            if b.version == (0, 8, 20):
                return b
        return compilers[0]

    matching = [b for b in compilers if all(version_satisfies_pragma(b.version, p) for p in pragmas)]
    if matching:
        matching.sort(key=lambda b: (b.version, 1 if b.is_native else 0), reverse=True)
        return matching[0]

    if not _pragmas_theoretically_satisfiable(pragmas):
        raise CompilerError(
            422,
            "compiler_version_conflict",
            "Conflicting Solidity pragma requirements cannot be satisfied simultaneously.",
            diagnostics=[f"Conflicting pragma directives: {'; '.join(pragmas)}"],
        )

    installed_list = ", ".join(sorted({f"{b.version[0]}.{b.version[1]}.{b.version[2]}" for b in compilers}))
    raise CompilerError(
        422,
        "compiler_version_unsupported",
        f"No installed Solidity compiler satisfies pragma requirements ({'; '.join(pragmas)}). Installed: [{installed_list}].",
        diagnostics=[f"Required pragma: {'; '.join(pragmas)}; installed: {installed_list}"],
    )


def gather_local_imports(
    entry_file: str,
    entry_source: str,
    extra_sources: dict[str, str] | None = None,
    base_dir: Path | None = None,
) -> dict[str, str]:
    """Collect transitive imports from extra_sources or safely under base_dir."""
    sources: dict[str, str] = {entry_file: entry_source}
    if extra_sources:
        for k, v in extra_sources.items():
            sources[k] = v

    if base_dir is None:
        return sources

    base_resolved = base_dir.resolve()
    queue = [entry_file]
    seen = {entry_file}
    while queue:
        cur = queue.pop(0)
        content = sources.get(cur, "")
        cur_dir = posixpath.dirname(cur)
        for imp in IMPORT_RE.findall(_strip_comments(content)):
            if not (imp.startswith("./") or imp.startswith("../")):
                continue
            joined = posixpath.normpath(posixpath.join(cur_dir, imp)) if cur_dir else posixpath.normpath(imp)
            if joined in sources:
                if joined not in seen:
                    seen.add(joined)
                    queue.append(joined)
                continue
            cand = (base_resolved / joined).resolve()
            try:
                cand.relative_to(base_resolved)
            except ValueError:
                continue
            if cand.is_file():
                sources[joined] = cand.read_text(encoding="utf-8", errors="replace")
                if joined not in seen:
                    seen.add(joined)
                    queue.append(joined)
    return sources


def compile_solidity(
    source: str,
    file_name: str,
    extra_sources: dict[str, str] | None = None,
    base_dir: Path | None = None,
    timeout_s: int = 20,
) -> tuple[dict[str, Any], str]:
    """Select compatible compiler and compile Solidity sources to AST JSON."""
    all_sources = gather_local_imports(file_name, source, extra_sources=extra_sources, base_dir=base_dir)
    selected = select_compiler(all_sources)

    standard_input = {
        "language": "Solidity",
        "sources": {k: {"content": v} for k, v in all_sources.items()},
        "settings": {"outputSelection": {"*": {"": ["ast"]}}},
    }
    try:
        completed = subprocess.run(
            [*selected.command, "--standard-json"],
            input=json.dumps(standard_input),
            text=True,
            capture_output=True,
            timeout=timeout_s,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise CompilerError(504, "parse_timeout", f"Solidity parsing exceeded {timeout_s} seconds.") from exc
    except OSError as exc:
        raise CompilerError(502, "solc_failure", "The Solidity compiler could not be started.") from exc

    if completed.returncode != 0 and not completed.stdout.strip():
        diag = [completed.stderr.strip()] if completed.stderr.strip() else []
        raise CompilerError(502, "solc_failure", "The Solidity compiler failed.", diagnostics=diag)

    json_start = completed.stdout.find("{")
    if json_start < 0:
        raise CompilerError(502, "solc_invalid_output", "solc returned no JSON output.")
    try:
        compiler_output = json.loads(completed.stdout[json_start:])
    except json.JSONDecodeError as exc:
        raise CompilerError(502, "solc_invalid_output", "solc returned malformed JSON output.") from exc
    if not isinstance(compiler_output, dict):
        raise CompilerError(502, "solc_invalid_output", "solc returned an unexpected value.")

    diagnostics = [
        item.get("formattedMessage", item.get("message", "Unknown compiler error"))
        for item in compiler_output.get("errors", [])
        if item.get("severity") == "error"
    ]
    if diagnostics:
        raise CompilerError(
            422,
            "parse_failed",
            "Solidity compilation failed; analysis was not run.",
            diagnostics=diagnostics,
        )
    if file_name not in compiler_output.get("sources", {}):
        raise CompilerError(502, "ast_missing", "solc completed but did not return the requested source AST.")
    return compiler_output, selected.version_str
