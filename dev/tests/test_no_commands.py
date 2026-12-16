"""Players only use the Activity / apps: no player-facing message may tell them to type a `!command`. Docstrings
(the old command help) don't count; developer / admin commands and the box filter syntax (`!legendary`: "not
legendary") are allowed."""
import ast
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2] / "pokebot"
BANG = re.compile(r"(?<![\w!=<>])!([a-z][a-z-]*)")
ALLOWED_FILES = {"cmds/dev.py", "activity_dev.py", "boxfilter.py", "cmds/admin.py", "autorelease.py",
                 "announce.py"}   # (box filter syntax; announce.py: only the dev command !announce replies)

found = []
for path in ROOT.rglob("*.py"):
    rel = path.relative_to(ROOT).as_posix()
    if rel in ALLOWED_FILES or rel.startswith("locales/"):
        continue
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs and BANG.search(node.value):
            found.append(f"{rel}:{node.lineno}: {node.value[:80]!r}")
assert not found, "\n".join(found)
print("NO PLAYER COMMANDS OK")
