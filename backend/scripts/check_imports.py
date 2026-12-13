"""Import every module under app/ and report all failures at once.

Run from backend/: python scripts/check_imports.py
"""
import importlib
import pathlib
import sys
import traceback

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

failures = []
modules = sorted(
    ".".join(p.relative_to(ROOT).with_suffix("").parts).removesuffix(".__init__")
    for p in (ROOT / "app").rglob("*.py")
)
for name in modules:
    try:
        importlib.import_module(name)
    except Exception as exc:  # noqa: BLE001 - we want every failure
        tb = traceback.extract_tb(exc.__traceback__)
        where = next((f for f in reversed(tb) if str(ROOT) in f.filename), tb[-1])
        failures.append(f"{name}: {type(exc).__name__}: {exc} ({where.filename}:{where.lineno})")

for line in failures:
    print(line)
print(f"{len(modules) - len(failures)}/{len(modules)} modules import cleanly")
sys.exit(1 if failures else 0)
