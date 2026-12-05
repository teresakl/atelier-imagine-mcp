import ast
import unittest
from pathlib import Path

SRC_PKG = Path(__file__).resolve().parents[1] / "src" / "atelier_imagine_mcp"
LAYER_ORDER = {
    "contracts": 0,
    "storage": 1,
    "domain": 2,
    "services": 3,
    "server": 4,
}


class TestArchitectureGuard(unittest.TestCase):
    def test_layer_ordering_and_zero_anti_patterns(self) -> None:
        violations: list[str] = []
        mod_graph: dict[str, set[str]] = {}

        for py_file in SRC_PKG.glob("*.py"):
            mod_name = py_file.stem
            if mod_name == "__init__":
                continue
            mod_graph.setdefault(mod_name, set())
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))

            for node in ast.walk(tree):
                if isinstance(node, ast.ExceptHandler):
                    is_broad = node.type is None or (
                        isinstance(node.type, ast.Name)
                        and node.type.id in {"Exception", "BaseException"}
                    )
                    if is_broad:
                        violations.append(
                            f"{py_file.name}:{node.lineno} broad bare/Exception handler forbidden"
                        )

                if isinstance(node, ast.ImportFrom) and node.module:
                    parts = node.module.split(".")
                    if parts[0] == "atelier_imagine_mcp" and len(parts) >= 2:
                        target_mod = parts[1]
                        if target_mod != mod_name and target_mod in LAYER_ORDER:
                            mod_graph[mod_name].add(target_mod)
                            if LAYER_ORDER[mod_name] < LAYER_ORDER[target_mod]:
                                violations.append(
                                    f"{py_file.name}:{node.lineno} lower layer '{mod_name}' "
                                    f"imports upper layer '{target_mod}'"
                                )
                            for alias in node.names:
                                if alias.name.startswith("_") and not alias.name.startswith("__"):
                                    violations.append(
                                        f"{py_file.name}:{node.lineno} cross-module private import "
                                        f"{target_mod}.{alias.name}"
                                    )

                if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
                    first, last = node.values[0], node.values[-1]
                    if (
                        isinstance(first, ast.Call)
                        and isinstance(first.func, ast.Name)
                        and first.func.id == "getattr"
                        and isinstance(last, (ast.Dict, ast.List))
                    ):
                        violations.append(
                            f"{py_file.name}:{node.lineno} ghost fallback getattr(...) or container"
                        )

        self.assertEqual(violations, [], "Architecture guard violations:\n" + "\n".join(violations))


if __name__ == "__main__":
    unittest.main()
