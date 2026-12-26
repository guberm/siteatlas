# SiteAtlas

**Deep multi-page website capture, runtime probing, and evidence reporting.**

SiteAtlas crawls a site within a bounded depth, captures full-page screenshots at
multiple viewports, and records the runtime evidence that normal scraping misses:
canvas frames, WebGL contexts and shader programs, video metadata, DOM event
listeners, and bounded safe clicks on div-based widgets.

It is built for engineers and AI agents who need a rich, reproducible view of a
site before rebuilding, testing, or reviewing it. It is not a login bypass and it
does not claim to recreate server-side application logic.

## Architecture: from URL to evidence

```mermaid
flowchart TD
    CLI["CLI: crawl or probe"] --> Engine["CrawlEngine: bounded capture"]
    MCP["MCP: crawl_site or probe_page"] --> Engine
    Engine --> Browser["Playwright + runtime probe"]
    Browser --> Evidence["atlas.json + pages/"]
    Evidence --> Reports["HTML and Markdown reports"]
```

Explore the five stages in the [interactive architecture walkthrough](docs/siteatlas-evidence-map.html).
Download the HTML file from GitHub and open it locally in a browser to expand
each stage and follow links to the source. The walkthrough works offline and
does not require running SiteAtlas.

## What it captures

- Breadth-first crawl from one start URL, with `max-depth`, `max-pages`, same
  origin, include/exclude regexes, and optional `robots.txt` enforcement.
- For every page: rendered DOM, visible text, metadata, headings, images, links,
  scripts, stylesheets, network responses, failed requests, and full-page
  screenshots at desktop and mobile sizes.
- Canvas: 2D and WebGL canvas metadata plus PNG frame captures.
- WebGL: context information, active programs, shader sources, uniforms, and
  attributes captured through lightweight pre-load instrumentation.
- Video: video element metadata, source URLs, poster, dimensions, ready state, and
  element screenshots.
- Complex widgets: DOM event listener inventory for click, pointer, keyboard,
  input, and change events, plus a conservative probe that can click safe
  non-link, non-form candidates.
- Reports: `atlas.json`, `report.md`, and a standalone `report.html` that
  links every page, screenshot, DOM file, and probe file.

## Install

Requires Python 3.11 or newer.

```sh
python -m pip install siteatlas
python -m playwright install chromium
```

For an isolated install, use a virtual environment:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install siteatlas
python -m playwright install chromium
```

If Chromium is not installed, the first browser launch will fail with a
Playwright message. Install it with the command above and rerun SiteAtlas.

## Quick start

```sh
siteatlas crawl https://example.com --out ./siteatlas-output --max-depth 2
siteatlas crawl https://example.com --out ./siteatlas-output --max-depth 2 --scroll --interact
siteatlas probe https://example.com/app --out ./siteatlas-probe --interact
```

The `crawl` command saves an evidence package and prints a small JSON summary:

```json
{
  "atlas": "/absolute/path/siteatlas-output/atlas.json",
  "report_html": "/absolute/path/siteatlas-output/report.html",
  "report_md": "/absolute/path/siteatlas-output/report.md",
  "pages": 5,
  "counts": {
    "pages": 5,
    "canvases": 2,
    "webgl": 1,
    "webgl_programs": 1,
    "videos": 1,
    "widget_candidates": 3
  }
}
```

Open `report.html` in a browser to review the capture. It uses relative links,
so keep the report beside its `pages/` directory.

## CLI reference

| Command | What it does |
| --- | --- |
| `siteatlas crawl URL --out DIR` | Crawl a site from URL up to `--max-depth` and `--max-pages`. |
| `siteatlas probe URL --out DIR` | Capture one page only (`max-depth 0`, `max-pages 1`) with runtime evidence. |
| `siteatlas report --atlas DIR` | Rebuild `report.md` and `report.html` from an existing `atlas.json`. |
| `siteatlas mcp` | Run the optional stdio MCP server. |
| `siteatlas --version` | Print the version. |

### Capture options

| Option | Default | Purpose |
| --- | ---: | --- |
| `--max-depth` | `2` | Follow links up to this depth. `0` captures only the start page. |
| `--max-pages` | `25` | Hard page limit. The crawl stops when this is reached. |
| `--viewport NAME=WxH` | desktop + mobile | Screenshot size. Repeat for more viewports. |
| `--delay` | `0.25` | Delay between pages in seconds. |
| `--timeout-ms` | `30000` | Playwright navigation timeout. |
| `--wait-ms` | `1000` | Extra wait after `DOMContentLoaded`. |
| `--scroll` | off | Scroll to the bottom before capture to trigger lazy content. |
| `--scroll-steps` | `8` | Number of scroll steps. |
| `--interact` | off | Click safe widget candidates and record the result. |
| `--interact-limit` | `8` | Maximum safe widget clicks per page. |
| `--canvas-frames` | `1` | Frames to sample per canvas; capped at `8`. |
| `--auth-state PATH` | none | Playwright `storage_state` JSON for an authorised session. |
| `--user-agent VALUE` | Playwright default | User-Agent for navigation and robots.txt. |
| `--include REGEX` | none | Only crawl URLs matching this regex; repeatable. |
| `--exclude REGEX` | none | Skip URLs matching this regex; repeatable. |
| `--ignore-robots` | off | Do not read or enforce `robots.txt`. |
| `--headed` | off | Show the browser window while capturing. |
| `--record-video` | off | Record one WebM video per page with Playwright. |
| `--max-assets` | `250` | Maximum network assets saved per page JSON. |
| `--max-responses` | `600` | Maximum network responses recorded per page. |

The defaults are deliberately bounded. Raise limits only after checking that the
site and your machine can handle the extra browser work.

## Output package

```text
siteatlas-output/
|-- atlas.json
|-- report.md
|-- report.html
|-- pages/
|   `-- 001-home-<hash>/
|       |-- page.json
|       |-- page.html
|       |-- page.txt
|       |-- desktop.png
|       |-- mobile-390x844.png
|       |-- probe.json
|       |-- canvas/
|       |   `-- canvas-00-frame-00.png
|       |-- video/
|       |   `-- video-00.png
|       |-- interactions/
|       |   `-- interaction-00.png
|       `-- page.webm              # only with --record-video
`-- videos/                       # Playwright recording source area
```

`atlas.json` is the machine-readable index. Each `page.json` is the detailed
evidence record for one URL, including DOM metadata, links, assets, network
responses, probe state, and captured file paths.

## Runtime probe details

### Canvas and WebGL

SiteAtlas installs a small init script before page scripts run. It wraps
`HTMLCanvasElement.prototype.getContext` to remember real canvas contexts. For
WebGL it also wraps `linkProgram` and `useProgram`, so captured programs can be
inspected later without guessing from a screenshot.

The probe records:

- canvas type, dimensions, visibility, and element metadata;
- WebGL version, renderer, and vendor;
- attached shader sources;
- active uniforms and attributes;
- per-canvas PNG frames.

This is evidence, not automatic source reconstruction. A WebGL scene's game logic,
animation state, and server data are still not recoverable from a frame capture.

### Video

SiteAtlas reads video element metadata and source URLs, and captures a PNG of
each visible video element. With `--record-video`, Playwright also records a WebM
video of the page. Streaming backends, DRM, and media application logic are out
of scope.

### Complex div widgets

The init script records event listeners added through `addEventListener`, including
target summary, selector, event type, capture, passive, and once values. It also
finds common semantic controls such as tabs, expanded elements, and summaries.

With `--interact`, SiteAtlas clicks only bounded safe candidates:

- never links, buttons, form fields, or submit controls;
- never more than `--interact-limit` candidates per page;
- aborts every non-GET request during the interaction pass;
- restores the original page if a click navigates;
- records text change, URL change, and a screenshot after each click.

This covers many div-based tab, accordion, and carousel widgets. It does not
recover JavaScript closures, internal state machines, or arbitrary app logic.

## Authorised sessions

SiteAtlas can use a Playwright storage state from a session you already control.
It never logs in, solves CAPTCHAs, or bypasses access controls.

Create a storage state on a machine where you can sign in yourself:

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context()
    page = context.new_page()
    page.goto("https://app.example.com/login")
    page.pause()  # sign in in the visible browser, then resume
    context.storage_state(path=".siteatlas/auth.json")
    browser.close()
```

Then pass it to a capture:

```sh
siteatlas crawl https://app.example.com \
  --out ./siteatlas-auth \
  --auth-state .siteatlas/auth.json \
  --max-depth 3 --max-pages 30
```

Keep the storage state private. It is a bearer session for your account, not a
public configuration file.

## MCP server

Install the optional extra:

```sh
pip install "siteatlas[mcp]"
siteatlas mcp
```

Example client configuration:

```json
{
  "mcpServers": {
    "siteatlas": {
      "command": "siteatlas",
      "args": ["mcp"]
    }
  }
}
```

The server exposes `crawl_site`, `probe_page`, `read_report`, and
`list_artifacts`. Crawl and probe calls write to the `out` directory you pass to
the tool. Keep `out` inside a directory you are willing to let the MCP client
write to.

## Design boundaries

SiteAtlas is intentionally honest about what it can and cannot prove.

- One start URL is one crawl root; linked pages are followed only within
  `max-depth`, `max-pages`, same origin, and your filters.
- Canvas and WebGL are captured as visual and shader/program evidence. The
  original scene logic is not reconstructed.
- Video is captured as metadata, screenshots, and optional page recording. The
  streaming backend is not reproduced.
- Div widgets are probed through DOM listeners and safe clicks. Hidden JavaScript
  closures and arbitrary application state are not recovered.
- Server-side behavior, authentication, payments, private APIs, and DRM are not
  recreated.
- `--interact` is conservative by design: it blocks non-GET requests, skips form
  controls, and is capped.
- You are responsible for permission, copyright, trademark, and acceptable use of
  any site you capture.

## Development

```sh
uv venv .venv
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q
```

The test suite starts a local multi-page fixture with:

- a menu div and click listener;
- a 2D canvas and a WebGL canvas with shaders and uniforms;
- a video element with a poster;
- div-based tabs, an accordion, and a carousel.

It runs a real Chromium crawl through the engine and checks the screenshot,
report, canvas, video, listener, and interaction artifacts.

## Project layout

```text
siteatlas/
|-- cli.py             command-line interface
|-- crawler.py         breadth-first crawler and evidence writer
|-- browser_probe.py    init script, DOM evaluation, runtime capture
|-- report.py           Markdown and HTML reports
|-- models.py           typed options and result models
|-- utils.py            URL, filesystem, JSON, and text helpers
`-- mcp_server.py       optional stdio MCP server
```

## License

MIT. See [LICENSE](LICENSE).
