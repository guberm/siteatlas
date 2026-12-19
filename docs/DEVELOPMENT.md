# Development

## Setup

```sh
uv venv .venv
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python -m playwright install chromium
```

Optional MCP support:

```sh
uv pip install --python .venv/bin/python -e '.[mcp]'
```

## Test suite

```sh
.venv/bin/python -m pytest -q
```

The suite starts a local fixture server and runs a real Chromium crawl. It checks:

- multi-page BFS from the fixture home;
- desktop and mobile screenshots;
- 2D canvas and WebGL screenshots;
- WebGL shader source and uniform/attribute evidence;
- video metadata and video screenshot;
- event listener detection;
- safe widget clicks;
- Markdown and HTML reports.

## Manual fixture run

```sh
.venv/bin/python -m http.server 8765 --bind 127.0.0.1 \
  --directory tests/fixtures/site
.venv/bin/python -m siteatlas crawl http://127.0.0.1:8765/ \
  --out ./siteatlas-fixture \
  --max-depth 1 --scroll --interact --canvas-frames 2
```

Then open `./siteatlas-fixture/report.html`.

## Adding a probe

1. Extend the init script in `siteatlas/browser_probe.py`.
2. Return serialisable data only. Never return a DOM node, function, or context.
3. Add a page assertion to `tests/test_crawl.py`.
4. Extend the fixture in `tests/fixtures/site/` when the new signal needs a
   realistic local page.
5. Re-run the full test suite.

## Packaging

```sh
.venv/bin/python -m build
```

The package entry point is `siteatlas = siteatlas.cli:main`. The optional MCP
dependency is kept in the `mcp` extra so normal CLI installs stay small.
