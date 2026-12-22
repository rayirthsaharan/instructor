"""The layer rules from the plan, enforced by reading every import."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "turnout"
STDLIB_ONLY = {"domain"}
ALLOWED = {
    "domain": {"domain"},
    "storage": {"domain", "storage"},
    "services": {"domain", "storage", "services", "demo"},
    "demo": {"domain", "storage", "services", "demo"},
}


def imports(path: Path) -> list[tuple[str, int]]:
    """Every imported module name in a file, with its line."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(a.name, node.lineno) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.append((node.module, node.lineno))
    return found


def files(layer: str) -> list[Path]:
    """Python files of a layer."""
    return sorted((ROOT / layer).rglob("*.py"))


def test_each_layer_imports_only_what_it_may() -> None:
    for layer, allowed in ALLOWED.items():
        for path in files(layer):
            for name, line in imports(path):
                parts = name.split(".")
                if parts[0] == "turnout":
                    assert parts[1] in allowed, f"{path.name}:{line} {layer} must not import {name}"


def test_domain_uses_only_the_standard_library() -> None:
    import sys

    for path in files("domain"):
        for name, line in imports(path):
            top = name.split(".")[0]
            assert top == "turnout" or top in sys.stdlib_module_names, (
                f"{path.name}:{line} imports {name}"
            )


def test_only_storage_touches_sql() -> None:
    for layer in ("domain", "services", "demo"):
        for path in files(layer):
            names = [n for n, _ in imports(path)]
            assert "sqlite3" not in names or path.name in {"backups.py", "app.py"}, path.name
            if path.name in {"backups.py", "app.py"}:
                continue
            text = path.read_text(encoding="utf-8")
            assert "SELECT " not in text and "INSERT INTO" not in text, path.name


def test_ui_calls_services_not_storage_or_demo_internals() -> None:
    for path in files("ui"):
        for name, line in imports(path):
            parts = name.split(".")
            if parts[0] == "turnout":
                assert parts[1] in {"ui", "services", "domain", "help"}, (
                    f"{path.name}:{line} imports {name}"
                )


def test_nobody_but_the_clock_reads_the_time() -> None:
    for path in ROOT.rglob("*.py"):
        if path.name == "clock.py":
            continue
        text = path.read_text(encoding="utf-8")
        assert "datetime.now(" not in text and "date.today(" not in text, path


def test_every_file_stays_under_450_lines() -> None:
    long = {
        p.name: n
        for p in ROOT.rglob("*.py")
        if "ui" not in p.relative_to(ROOT).parts
        and (n := len(p.read_text("utf-8").splitlines())) > 450
    }
    assert not long, long
