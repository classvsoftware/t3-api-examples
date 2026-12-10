#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils[tui]>=2.1.0", "ruff"]
# ///
"""Check every example script against STYLE_GUIDE.md.

Read-only and offline: it needs no credentials and makes no T3 requests. Endpoint
names are checked against the spec bundled with t3api-utils.

For each script it checks:
  - the PEP 723 header: requires-python ">=3.12" and t3api-utils>=2.1.0 (or a later floor)
  - the docstring: says "Read-only" or "Changes Metrc data", and has a "Usage:" section
  - `--help` runs and prints the docstring
  - every endpoint ID or path passed to the client exists in the spec
  - `--sandbox` defaults to None, so T3_SANDBOX still works
  - no input(), requests or httpx
  - the standard error handling at the bottom
  - a .sample.csv next to every *-from-csv.py script
  - a listing in README.md
Then it runs `ruff format --check` and `ruff check` on the whole repository.

Usage:
    uv run tools/check-scripts.py
    uv run tools/check-scripts.py packages/move-packages-from-csv.py
"""

import ast
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

from t3api_utils.spec.loader import bundled_spec
from t3api_utils.spec.registry import Registry

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ["getting-started", "basics", "packages", "items", "transfers", "sales", "cultivation"]
CLIENT_METHODS = {
    "collect", "iter_rows", "get", "download", "report", "report_url",
    "post", "put", "patch", "delete", "bulk", "request",
}  # fmt: skip
PEP723 = re.compile(r"^# /// script\s*$\n(?P<body>(^#(| .*)$\n)+)^# ///\s*$", re.MULTILINE)
T3API_UTILS_DEP = re.compile(r"t3api-utils(\[tui\])?>=(\d+)\.(\d+)\.(\d+)")
MIN_T3API_UTILS = (2, 1, 0)
REGISTRY = Registry(bundled_spec())
PATTERNS = [
    (re.compile("^" + re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(ep.path)) + "$"), ep)
    for ep in REGISTRY.endpoints
]


def endpoint_exists(name: str) -> bool:
    if not name.startswith("/"):
        return name in REGISTRY.ids()
    return any(pattern.match(name) for pattern, _ in PATTERNS)


def pins_t3api_utils(dep: str) -> bool:
    """Whether dep is t3api-utils with a lower bound of 2.1.0 or later and no upper bound."""
    match = T3API_UTILS_DEP.fullmatch(dep.replace(" ", ""))
    return bool(match) and tuple(int(n) for n in match.groups()[1:]) >= MIN_T3API_UTILS


def header_problems(text: str) -> list[str]:
    match = PEP723.search(text)
    if not match:
        return ["no PEP 723 header"]
    body = "".join(
        line[2:] if line.startswith("# ") else line[1:] for line in match["body"].splitlines(True)
    )
    meta = tomllib.loads(body)
    problems = []
    if meta.get("requires-python") != ">=3.12":
        problems.append('requires-python should be ">=3.12"')
    deps = meta.get("dependencies", [])
    if not any(pins_t3api_utils(d) for d in deps):
        problems.append(f"dependencies should include t3api-utils>=2.1.0 or later (found {deps})")
    if "t3.inspect(" in text and not any("[tui]" in d for d in deps):
        problems.append("calls t3.inspect() but doesn't depend on t3api-utils[tui]")
    for banned in ("requests", "httpx"):
        if any(re.match(rf"{banned}\b", d) for d in deps):
            problems.append(f"depends on {banned}; use the T3 client")
    return problems


def resolve_str(node: ast.AST, constants: dict[str, str]) -> str | None:
    """The string value of a literal, a module constant, or an f-string of those."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return constants.get(node.id)
    if isinstance(node, ast.JoinedStr):
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant):
                parts.append(str(value.value))
            elif isinstance(value, ast.FormattedValue) and (
                part := resolve_str(value.value, constants)
            ):
                parts.append(part)
            else:
                return None
        return "".join(parts)
    return None


def code_problems(tree: ast.Module) -> list[str]:
    problems = []
    doc = ast.get_docstring(tree) or ""
    if not doc:
        problems.append("no module docstring")
    else:
        if "Read-only" not in doc and "Changes Metrc data" not in doc:
            problems.append('docstring should say "Read-only" or "Changes Metrc data"')
        if "Usage:" not in doc:
            problems.append('docstring has no "Usage:" section')

    constants = {
        target.id: node.value.value
        for node in tree.body
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
        for target in node.targets if isinstance(target, ast.Name)
    }  # fmt: skip
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = (
                [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module or ""]
            )
            if any(n.split(".")[0] in ("requests", "httpx") for n in names):
                problems.append("imports requests/httpx; use the T3 client")
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id == "input":
            problems.append(
                f"line {node.lineno}: input(); use t3.ask(), t3.confirm() or t3.choose()"
            )
        if isinstance(func, ast.Attribute) and func.attr in CLIENT_METHODS and node.args:
            receiver = func.value
            if isinstance(receiver, ast.Name) and receiver.id in (
                "t3",
                "parser",
                "row",
                "args",
                "os",
            ):
                continue
            if isinstance(receiver, ast.Attribute) and receiver.attr == "http":
                continue  # client.http is the escape hatch for routes outside the spec
            first = node.args[1] if func.attr == "request" and len(node.args) > 1 else node.args[0]
            name = resolve_str(first, constants)
            if name and (name.startswith("/v2/") or re.fullmatch(r"[A-Z][A-Z0-9_]+", name)):
                if not endpoint_exists(name):
                    problems.append(f"line {node.lineno}: {name} isn't in the spec")
        if isinstance(func, ast.Attribute) and func.attr == "add_argument":
            flags = [a.value for a in node.args if isinstance(a, ast.Constant)]
            if "--sandbox" in flags:
                default = next((k.value for k in node.keywords if k.arg == "default"), None)
                if not (isinstance(default, ast.Constant) and default.value is None):
                    problems.append("--sandbox must use default=None, or it overrides T3_SANDBOX")
    return problems


def check_script(path: Path, readme: str) -> list[str]:
    text = path.read_text()
    rel = path.relative_to(ROOT).as_posix()
    problems = header_problems(text)
    tree = ast.parse(text)
    problems += code_problems(tree)
    if "except t3.T3Error as exc:" not in text or "sys.exit(130)" not in text:
        problems.append(
            "missing the standard error handling at the bottom (see STYLE_GUIDE.md#errors)"
        )
    if path.stem.endswith("-from-csv") and not path.with_name(f"{path.stem}.sample.csv").exists():
        problems.append(f"missing {path.stem}.sample.csv")
    if rel not in readme:
        problems.append("not listed in README.md")
    env = {**os.environ, "T3_SPEC": "bundled"}
    run = subprocess.run(
        [sys.executable, str(path), "--help"], capture_output=True, text=True, timeout=60, env=env
    )
    first_line = (ast.get_docstring(tree) or "").splitlines()[0:1]
    if run.returncode != 0:
        problems.append(f"--help failed: {(run.stderr or run.stdout).strip().splitlines()[-1:]}")
    elif first_line and first_line[0] not in run.stdout:
        problems.append("--help doesn't print the docstring")
    return problems


def main() -> None:
    targets = [Path(a).resolve() for a in sys.argv[1:]] or sorted(
        p for folder in FOLDERS for p in (ROOT / folder).glob("*.py")
    )
    readme = (ROOT / "README.md").read_text()
    failed = 0
    for path in targets:
        problems = check_script(path, readme)
        failed += bool(problems)
        mark = "✗" if problems else "✓"
        print(f"{mark} {path.relative_to(ROOT)}")
        for problem in problems:
            print(f"    {problem}")

    for command in (["format", "--check"], ["check"]):
        run = subprocess.run(
            [sys.executable, "-m", "ruff", *command, str(ROOT)], capture_output=True, text=True
        )
        mark = "✓" if run.returncode == 0 else "✗"
        print(f"{mark} ruff {' '.join(command)}")
        if run.returncode != 0:
            failed += 1
            print("    " + (run.stdout or run.stderr).strip().replace("\n", "\n    "))

    print(f"\n{len(targets)} script(s) checked, {failed} problem area(s).")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
