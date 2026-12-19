# Architecture

SiteAtlas is a bounded browser crawler with a runtime evidence layer and a
report writer. It deliberately has no hidden network service and no telemetry.

## Flow

```mermaid
flowchart LR
  A[Start URL] --> B[Robots and URL filter]
  B --> C[Breadth-first queue]
  C --> D[Playwright page]
  D --> E[Pre-load instrumentation]
  E --> F[DOM and network capture]
  F --> G[Canvas, WebGL, video, widgets]
  G --> H[Page evidence files]
  H --> I[Discovered links]
  I --> C
  H --> J[atlas.json]
  J --> K[report.md and report.html]
```

## Modules

| Module | Responsibility |
| --- | --- |
| `cli.py` | Parse options, dispatch crawl/probe/report/mcp, print JSON summary. |
| `crawler.py` | BFS queue, robots and filters, Playwright contexts, screenshots, network callbacks, artifact writing. |
| `browser_probe.py` | Init script, DOM evaluation, WebGL program serialisation, canvas/video capture, safe interactions. |
| `report.py` | Markdown and self-contained HTML report builders. |
| `models.py` | `Viewport`, `CrawlOptions`, and `PageResult` dataclasses. |
| `utils.py` | URL canonicalisation, same-origin checks, asset detection, slugs, JSON helpers. |
| `mcp_server.py` | Optional FastMCP stdio tools for `crawl_site`, `probe_page`, `read_report`, and `list_artifacts`. |

## Crawl algorithm

1. Normalise the start URL. Reject non-HTTP schemes.
2. Read `/robots.txt` unless `--ignore-robots` is set. A 404 or network error
   allows the crawl and adds a warning.
3. Start a BFS queue with `(start_url, depth=0)`.
4. For each URL, skip if already seen, off-origin, an asset extension, filtered
   out by `--include` / `--exclude`, or disallowed by robots.
5. Capture the page with a real Chromium context. Record network responses and
   failed requests.
6. Save DOM, visible text, screenshots, and the runtime probe.
7. Add discovered same-origin links when `depth < max_depth`.
8. Stop at `max_pages`, write `atlas.json`, and build the reports.

`/index.html` and `/index.htm` are normalized to `/` so a link back to
`index.html` does not create a duplicate root page.

## Runtime layer

The init script is installed before any page script:

- `EventTarget.prototype.addEventListener` records event listener metadata and
  annotates elements with `data-siteatlas-id` so Playwright can find them later.
- `HTMLCanvasElement.prototype.getContext` records real 2D and WebGL contexts.
- For WebGL, `linkProgram` and `useProgram` retain real program objects.
- `HTMLMediaElement.prototype.play` marks video elements that played.

Serialisation happens in the page context. DOM nodes, WebGL contexts, functions,
and closures are never passed across the Playwright boundary.

## Safe interaction pass

`--interact` is an optional evidence pass, not a crawler requirement.

- It skips anchors, buttons, form fields, selects, textareas, and forms.
- It clicks at most `--interact-limit` candidates per page.
- It installs `page.route` to abort every non-GET request while clicking.
- It records text length change, URL change, and a screenshot.
- If a click navigates to another URL, it tries to go back once and continues.

## Error policy

One bad page should not destroy the rest of the crawl. A navigation or capture
exception adds a warning to the atlas and the queue continues. Missing Chromium
or an invalid auth state is a hard error because no useful capture can run.

## Data ownership

All files are written under the `--out` directory chosen by the caller. The
browser profile is ephemeral unless `--auth-state` supplies a storage state.
No API keys, tokens, or captured data are sent to a SiteAtlas service.
