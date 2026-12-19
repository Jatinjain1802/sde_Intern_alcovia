# Assistant playground

This optional static demo runs the repository’s Python tools in a browser worker.
The assignment server and its HTTP contract stay unchanged. The inspector shows
the equivalent API calls. No Python HTTP server runs on the public site.

From this folder with npm and Python 3.11+ installed, run

```sh
npm install --no-save --ignore-scripts pyodide@0.27.7
python build.py
python -m http.server 8080 --bind 127.0.0.1 --directory dist
```

Open http://127.0.0.1:8080. Choose a parent, teen or coach. Try moving S001
to 26 December 2026 at 16:30 IST and then to 16:45. Only the second fits the
mentor’s schedule. Reload to start over.

Use only the supplied fictional data. The build omits private notes and contact
details, but every shipped record and role is available to the browser.
The role picker simulates identity. Each tab uses a temporary filesystem, so
reset and changes affect only that tab. Rebuild after edits to Python or fixtures.

The demo uses unmodified [Pyodide 0.27.7](https://github.com/pyodide/pyodide/tree/0.27.7)
under the Mozilla Public License 2.0. See runtime notices in the demo.
