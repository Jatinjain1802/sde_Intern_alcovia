# Alcovia assistant tools

With Python 3.11+, run `python server.py` from this directory. No packages are required.
The default address is http://localhost:8000 (set `PORT` to override).
Run `python -m unittest discover -v` for the HTTP tests.

Use `GET /tools` to discover the available tools and `POST /tools/<name>` to call one.
The upstream app supplies the authenticated caller ID and role. Run this service locally
as `POST /reset` is a test endpoint that clears all actions.

The synthetic fixtures come from the [Alcovia assignment](https://github.com/gaurav-alcovia/sde-intern-take-home).
