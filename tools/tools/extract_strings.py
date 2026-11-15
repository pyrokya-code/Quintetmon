"""Lists every user-facing English template in the bot, as locales/es.py expects them ({0}, {1} ... for f-string holes).

    python tools/extract_strings.py            -> prints templates still missing a Spanish translation
    python tools/extract_strings.py --all      -> prints every template
    python tools/extract_strings.py --json     -> JSON {template: [file:line, ...]}

A template counts as user-facing when it is long enough to be a sentence, is not SQL / a URL / a docstring, and is not an
argument of a logging call. Extra templates are harmless: translation only happens when an outgoing message matches one.
"""
import ast, json, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pokebot")
SKIP_FILES = {"i18n.py", "extract_strings.py"}
SKIP_DIRS = {"locales", "__pycache__"}
SQL = re.compile(r"^\s*(SELECT|UPDATE|INSERT|DELETE|CREATE|ALTER|PRAGMA|WHERE|FROM|ON CONFLICT|AND |ORDER BY|DROP)", re.I)


def template(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        out, n = [], 0
        for v in node.values:
            if isinstance(v, ast.Constant):
                out.append(str(v.value))
            else:
                out.append("{%d}" % n)
                n += 1
        return "".join(out)
    return None


def wanted(text):
    if len(text) < 4 or not re.search(r"[A-Za-z]{3}", text):
        return False
    if SQL.match(text) or text.startswith(("http", "attachment://", "pokebot.", "<t:")):
        return False
    stripped = re.sub(r"\{\d+\}", "", text).strip()
    if not re.search(r"[A-Za-z]{3}", stripped):
        return False
    if re.fullmatch(r"[a-z0-9_\-./]+", text):                      # identifiers / keys / slugs
        return False
    return True


def collect():
    found = {}
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if not name.endswith(".py") or name in SKIP_FILES:
                continue
            path = os.path.join(dirpath, name)
            tree = ast.parse(open(path, encoding="utf-8").read())
            skip = set()
            for node in ast.walk(tree):                              # docstrings and logging calls are not user-facing
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)) and node.body:
                    first = node.body[0]
                    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                        skip.add(id(first.value))
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                        and node.func.value.id in ("LOGGER", "logging"):
                    skip.update(id(n) for n in ast.walk(node))
                if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("execute", "executemany", "executescript"):
                    skip.update(id(n) for n in ast.walk(node))
                if isinstance(node, ast.Subscript):                  # d["key"]
                    skip.update(id(n) for n in ast.walk(node.slice))
                if isinstance(node, ast.JoinedStr):                  # the pieces belong to the whole f-string
                    for v in node.values:
                        skip.update(id(n) for n in ast.walk(v))
                if isinstance(node, ast.Dict):                       # {"key": ...} keys are identifiers, not text
                    for k in node.keys:
                        if k is not None:
                            skip.add(id(k))
                if isinstance(node, ast.keyword) and node.arg in ("slug", "key", "type", "kind", "effect", "target", "class"):
                    skip.add(id(node.value))
                if isinstance(node, ast.Compare):                    # x == "text"
                    skip.update(id(n) for n in ast.walk(node))
            for node in ast.walk(tree):
                if id(node) in skip or not isinstance(node, (ast.Constant, ast.JoinedStr)):
                    continue
                t = template(node)
                if t is not None and wanted(t):
                    found.setdefault(t, []).append(f"{os.path.relpath(path, ROOT)}:{node.lineno}")
    return found


if __name__ == "__main__":
    found = collect()
    if "--json" in sys.argv:
        print(json.dumps(found, indent=1, ensure_ascii=False))
        sys.exit()
    sys.path.insert(0, os.path.join(ROOT, ".."))
    try:
        from pokebot.locales.es import TEMPLATES
    except Exception:
        TEMPLATES = {}
    todo = [t for t in found if "--all" in sys.argv or not TEMPLATES.get(t)]
    for t in sorted(todo, key=lambda t: found[t][0]):
        print(f"{found[t][0]:<28} {t!r}")
    print(f"\n{len(todo)} of {len(found)} templates", file=sys.stderr)
