"""Product, test and script consumers import board owning modules and the leaf TaskError."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from tests import source_trees

ROOT = Path(__file__).resolve().parents[1]
PRODUCT = ROOT / "src" / "ummanu"


def symbol_imports(path: Path, tree: ast.Module) -> list[str]:
    """Old symbol imports, including qualified and constant getattr references."""
    relative = path.relative_to(ROOT).as_posix()
    package = ".".join(path.relative_to(ROOT / "src").with_suffix("").parts[:-1]) if path.is_relative_to(ROOT / "src") else "tests"
    aliases: dict[str, str] = {}
    violations = []
    for node in source_trees.imports(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                aliases[alias.asname or alias.name.split(".")[0]] = alias.name if alias.asname else alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level:
                module = ".".join(package.split(".")[:len(package.split(".")) - node.level + 1] + ([module] if module else []))
            for alias in node.names:
                aliases[alias.asname or alias.name] = f"{module}.{alias.name}"
                if path.is_relative_to(PRODUCT) and module == "ummanu.tasks" and alias.name in {"TaskError", "*"}:
                    violations.append(f"{relative}:{node.lineno}: tasks error import")
                if module == "ummanu.board" and not (PRODUCT / "board" / f"{alias.name}.py").is_file() and not (PRODUCT / "board" / alias.name / "__init__.py").is_file():
                    violations.append(f"{relative}:{node.lineno}: board symbol {alias.name}")

    def qualified(node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return aliases.get(node.id, node.id)
        if isinstance(node, ast.Attribute):
            return f"{qualified(node.value)}.{node.attr}"
        return ""

    qualified_modules = {"ummanu", "ummanu.tasks", "ummanu.board"}
    if not qualified_modules.intersection(aliases.values()):
        return violations
    for node in source_trees.walk(tree):
        name = qualified(node) if isinstance(node, ast.Attribute) else ""
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
            name = f"{qualified(node.args[0])}.{node.args[1].value}"
        board_name = name.rsplit(".", 1)[-1]
        board_symbol = name.startswith("ummanu.board.") and name.count(".") == 2 and not board_name.startswith("__") and not (PRODUCT / "board" / f"{board_name}.py").is_file() and not (PRODUCT / "board" / board_name / "__init__.py").is_file()
        if (path.is_relative_to(PRODUCT) and name == "ummanu.tasks.TaskError") or board_symbol:
            violations.append(f"{relative}:{node.lineno}: {name}")
    return violations


class KernelImportConsumerTests(unittest.TestCase):
    def assert_consumers_use_owning_modules(self, directory: Path, naming: tuple[str, ...]) -> None:
        violations = []
        for path, tree in source_trees.modules(directory, naming=naming):
            if "board/migrations/versions/" in path.as_posix():
                continue
            violations.extend(symbol_imports(path, tree))
        self.assertEqual(violations, [])

    def test_product_consumers_use_leaf_errors_and_board_owning_modules(self) -> None:
        self.assert_consumers_use_owning_modules(ROOT / "src", ("ummanu.board", ".board import", "TaskError"))

    def test_test_consumers_use_board_owning_modules(self) -> None:
        self.assert_consumers_use_owning_modules(ROOT / "tests", ("from ummanu.board import", "import ummanu.board", "from ummanu import board", ".board import"))

    def test_script_consumers_use_board_owning_modules(self) -> None:
        self.assert_consumers_use_owning_modules(ROOT / "scripts", ("from ummanu.board import", "import ummanu.board", "from ummanu import board", ".board import"))

    def test_guard_detects_qualified_and_dynamic_legacy_symbols(self) -> None:
        tree = ast.parse("import ummanu.tasks as tasks\nimport ummanu.board as board\na = tasks.TaskError\nb = getattr(tasks, 'TaskError')\nc = board.Actor\nd = getattr(board, 'transition')\n")
        self.assertEqual(len(symbol_imports(PRODUCT / "probe.py", tree)), 4)
        tree = ast.parse("from ummanu.board import owner_events\nfrom ummanu.tasks import TaskReader\n")
        self.assertEqual(symbol_imports(PRODUCT / "probe.py", tree), [])
