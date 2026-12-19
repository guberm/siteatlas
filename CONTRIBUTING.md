# Contributing

All issues, pull requests, docs, tests, and commits are in English.

## Before a pull request

```sh
uv venv .venv
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python -m pytest -q
```

Keep changes focused. Explain what new evidence SiteAtlas records and what it still
cannot prove. A new probe needs a local fixture and a real browser test.

## Code style

- Keep the action layer explicit and local.
- Do not add telemetry or a hosted dependency.
- Never print a token, cookie, storage state, or private URL.
- Keep network callbacks bounded.
- Prefer plain JSON structures over framework-specific objects.
- Add English docstrings to new public functions.

## Issues

Useful issue reports include:

- the URL class you are testing (public, local, authorised, or synthetic);
- Python version and Playwright version;
- the exact SiteAtlas command;
- the expected evidence and what was missing;
- a redacted excerpt of `atlas.json` or a page `probe.json` when safe.
