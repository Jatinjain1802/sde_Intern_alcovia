"""Build a standalone demo. Only copy explicitly selected synthetic data."""
from pathlib import Path
import json
import shutil
import sys

here = Path(__file__).resolve().parent
root = here.parent
out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else here / "dist"
runtime = Path(sys.argv[2]) if len(sys.argv) > 2 else here / "node_modules" / "pyodide"
if json.loads((runtime / "package.json").read_text())["version"] != "0.27.7":
    raise RuntimeError("Install pyodide@0.27.7 before building")
(out / "runtime").mkdir(parents=True, exist_ok=True)
for name in ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"):
    shutil.copyfile(runtime / name, out / "runtime" / name)
for src in (here / "public").iterdir():
    if src.is_file():
        shutil.copyfile(src, out / src.name)
files = {}
for name in ("core.py", "tools.py", "scheduling.py", "actions.py", "faqs.py"):
    files[name] = (root / name).read_text(encoding="utf-8")
for name in ("meta","students","parents","coaches","roadmaps","progress_logs","sessions","faqs"):
    path = f"data/{name}.json"
    rows = json.loads((root / path).read_text(encoding="utf-8"))
    if isinstance(rows, list):
        for row in rows:
            for key in ("internal_note", "phone", "email", "logged_by", "joined_on"):
                row.pop(key, None)
    files[path] = json.dumps(rows)
(out / "bundle.json").write_text(json.dumps(files), encoding="utf-8")
