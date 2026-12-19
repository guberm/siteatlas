# Runtime probes

SiteAtlas captures what a normal HTML scraper misses. This page explains the
signals, how to read them, and where the evidence stops.

## Canvas

Every visible canvas is captured as a PNG. With `--canvas-frames N`, SiteAtlas
samples up to eight frames per canvas. Each frame path is recorded in
`probe.json` under `canvas_screenshots`.

Canvas type is recorded from the actual `getContext` call:

- `2d`
- `webgl`
- `webgl2`
- `experimental-webgl`

A canvas screenshot shows the rendered pixels. It does not reveal drawing calls,
game state, or the JavaScript that produced the image.

## WebGL

SiteAtlas wraps `HTMLCanvasElement.prototype.getContext` before page scripts run.
For each WebGL context it records:

- context type;
- `VERSION`, `RENDERER`, and `VENDOR`;
- linked programs seen by `linkProgram` and `useProgram`;
- attached shader sources;
- active uniforms and attributes.

Example page evidence:

```json
{
  "webgl": [
    {
      "type": "webgl",
      "version": "WebGL 1.0 (OpenGL ES 2.0 Chromium)",
      "renderer": "WebKit WebGL",
      "programs": [
        {
          "shaders": [
            {"type": 35633, "source": "attribute vec2 position; ..."},
            {"type": 35632, "source": "precision mediump float; ..."}
          ],
          "uniforms": [{"name": "color", "type": 35665, "size": 1}],
          "attributes": [{"name": "position", "type": 35664, "size": 1}]
        }
      ]
    }
  ]
}
```

This is useful for understanding a scene, reviewing shaders, and preserving
evidence. It is not a decompiler: game logic, physics, texture pipelines, and
server data can still be absent.

## Video

SiteAtlas records:

- current source and `<source>` children;
- poster URL;
- dimensions and duration when the browser provides them;
- ready state, paused state, and current time;
- a PNG of each visible video element.

With `--record-video`, Playwright records a WebM for each page while the page is
open. The video is a visual recording of the page, not a download of its media
stream. DRM and streaming application logic remain out of scope.

## Complex div widgets

Many real interfaces use divs with JavaScript listeners instead of semantic
buttons or ARIA roles. SiteAtlas records listener metadata before that happens:

- event type;
- target tag, id, classes, role, and visible text;
- generated `data-siteatlas-id` for later lookup;
- capture, passive, and once flags.

The widget candidate list is the union of:

- elements with click, pointer, keyboard, input, or change listeners;
- tabs, buttons, expanded elements, and summaries that expose semantic roles.

`--interact` clicks a bounded set of div candidates, never links or form
controls. It aborts non-GET requests so a click cannot submit a form or call a
mutating API. The report records whether text changed, whether the URL changed,
and a screenshot after the click.

Some widgets still need custom probing: canvas-only controls, drag and drop,
hidden closures, route-based apps, and widgets that depend on a backend action.

## Authorised capture

Use `--auth-state` with a Playwright `storage_state` file created by signing in
yourself. Keep the file private. SiteAtlas does not perform login, solve a
CAPTCHA, or bypass a paywall.
