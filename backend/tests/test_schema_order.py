"""Pydantic schema modules must define every class before a field uses it (standard library only).

Without `from __future__ import annotations`, a field like `draw: PublicDraw | None` is evaluated when the class is
created, so naming a class that is defined further down the file crashes the app at startup (NameError). These
tests read the files with `ast`, so they run even where pydantic is not installed.
"""
import ast
import builtins
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def _names_in(node: ast.AST) -> set[str]:
    return {child.id for child in ast.walk(node) if isinstance(child, ast.Name)}


def late_references(source: str) -> list[tuple[str, str, int]]:
    """(class, missing name, line) for class-level annotations that use a name not yet defined at that point."""
    tree = ast.parse(source)
    if any(isinstance(node, ast.ImportFrom) and node.module == "__future__"
           and any(alias.name == "annotations" for alias in node.names) for node in tree.body):
        return []
    defined = set(dir(builtins))
    problems = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            defined.update((alias.asname or alias.name).split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.AnnAssign):
                    annotation = item.annotation
                    # String annotations ("Model") are resolved later by pydantic and are fine.
                    if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
                        continue
                    for name in sorted(_names_in(annotation) - defined - {node.name}):
                        problems.append((node.name, name, item.lineno))
            defined.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                defined.update(child.id for child in ast.walk(target) if isinstance(child, ast.Name))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defined.add(node.name)
    return problems


class SchemaOrderTests(unittest.TestCase):
    def test_schema_classes_are_defined_before_use(self):
        files = sorted(APP.rglob("schemas.py")) + sorted(APP.rglob("schemas/*.py"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(file=str(path.relative_to(APP))):
                self.assertEqual(late_references(path.read_text(encoding="utf-8")), [],
                                 "move these classes above the class that uses them")

    def test_the_check_catches_a_late_class(self):
        bad = "from pydantic import BaseModel\nclass A(BaseModel):\n    b: B | None\nclass B(BaseModel):\n    x: int\n"
        self.assertEqual(late_references(bad), [("A", "B", 3)])
        self.assertEqual(late_references(bad.replace("b: B | None", 'b: "B | None"')), [])


if __name__ == "__main__":
    unittest.main()
