"""Markdown and HTML report builders for SiteAtlas."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any


def _value(value: Any) -> str:
    return html.escape(str(value if value is not None else ""))


def _badge(label: str, value: Any) -> str:
    return f'<span class="badge"><span class="badge-label">{_value(label)}</span><strong>{_value(value)}</strong></span>'


def build_markdown(atlas: dict[str, Any]) -> str:
    counts = atlas.get("counts", {})
    lines = [
        "# SiteAtlas capture report",
        "",
        f"- Start URL: {atlas.get('start_url', '')}",
        f"- Generated: {atlas.get('generated_at', '')}",
        f"- Atlas version: {atlas.get('version', '')}",
        f"- Pages captured: {counts.get('pages', 0)}",
        "",
        "## Coverage",
        "",
        "| Metric | Count |",
        "| --- | ---: |",
        f"| Pages | {counts.get('pages', 0)} |",
        f"| Links | {counts.get('links', 0)} |",
        f"| Images | {counts.get('images', 0)} |",
        f"| Canvases | {counts.get('canvases', 0)} |",
        f"| WebGL contexts | {counts.get('webgl', 0)} |",
        f"| WebGL programs | {counts.get('webgl_programs', 0)} |",
        f"| Videos | {counts.get('videos', 0)} |",
        f"| Widget candidates | {counts.get('widget_candidates', 0)} |",
        f"| Interactions | {counts.get('interactions', 0)} |",
        f"| Event listeners | {counts.get('listeners', 0)} |",
        f"| Network responses | {counts.get('responses', 0)} |",
        f"| Failed requests | {counts.get('failed_requests', 0)} |",
        "",
        "## Pages",
        "",
        "| # | Page | Title | Status | Depth | Desktop | Mobile |",
        "| ---: | --- | --- | ---: | ---: | --- | --- |",
    ]
    for page in atlas.get("pages", []):
        shots = page.get("screenshots", {})
        desktop = shots.get("desktop", "")
        mobile = ""
        for name, path in shots.items():
            if name != "desktop":
                mobile = path
                break
        lines.append(
            f"| {page.get('number', '')} | [{_value(page.get('url', ''))}]({_value(page.get('url', ''))}) | "
            f"{_value(page.get('title', ''))} | {_value(page.get('status', ''))} | "
            f"{_value(page.get('depth', ''))} | {_value(desktop)} | {_value(mobile)} |"
        )
    lines += ["", "## Runtime details", ""]
    for page in atlas.get("pages", []):
        page_counts = page.get("counts", {})
        lines.append(f"### {page.get('number', '')}. {page.get('title') or page.get('url', '')}")
        lines.append("")
        lines.append(f"- URL: {page.get('url', '')}")
        lines.append(f"- Page directory: `{page.get('directory', '')}`")
        lines.append(
            "- Runtime: "
            f"{page_counts.get('canvases', 0)} canvases, "
            f"{page_counts.get('webgl', 0)} WebGL contexts, "
            f"{page_counts.get('webgl_programs', 0)} WebGL programs, "
            f"{page_counts.get('videos', 0)} videos, "
            f"{page_counts.get('widget_candidates', 0)} widget candidates, "
            f"{page_counts.get('interactions', 0)} interactions."
        )
        lines.append("")
    if atlas.get("warnings"):
        lines += ["## Warnings", ""]
        lines += [f"- {warning}" for warning in atlas["warnings"]]
        lines.append("")
    lines += [
        "## Limits",
        "",
        *[f"- {item}" for item in atlas.get("limits", [])],
        "",
        "This report is an evidence package. It records visible captures and "
        "runtime observations; it does not claim to reconstruct server-side "
        "behavior, authentication, payment flows, or application logic.",
        "",
    ]
    return "\n".join(lines)


def build_html(atlas: dict[str, Any]) -> str:
    counts = atlas.get("counts", {})
    cards = []
    for page in atlas.get("pages", []):
        shots = page.get("screenshots", {})
        desktop = shots.get("desktop", "")
        mobile = next((path for name, path in shots.items() if name != "desktop"), "")
        page_counts = page.get("counts", {})
        image_html = ""
        if desktop:
            image_html += (
                f'<a class="shot" href="{_value(desktop)}" target="_blank" rel="noreferrer">'
                f'<img src="{_value(desktop)}" alt="Desktop screenshot of {_value(page.get("title") or page.get("url"))}" loading="lazy">'
                f'<span>Desktop</span></a>'
            )
        if mobile:
            image_html += (
                f'<a class="shot mobile-shot" href="{_value(mobile)}" target="_blank" rel="noreferrer">'
                f'<img src="{_value(mobile)}" alt="Mobile screenshot of {_value(page.get("title") or page.get("url"))}" loading="lazy">'
                f'<span>Mobile</span></a>'
            )
        cards.append(
            f"""<article class="card">
  <div class="card-head">
    <div>
      <p class="eyebrow">Page {_value(page.get('number', ''))} · depth {_value(page.get('depth', ''))} · HTTP {_value(page.get('status', ''))}</p>
      <h3>{_value(page.get('title') or '(untitled page)')}</h3>
      <a class="url" href="{_value(page.get('url', ''))}" target="_blank" rel="noreferrer">{_value(page.get('url', ''))}</a>
    </div>
  </div>
  <div class="shots">{image_html}</div>
  <div class="badges">
    {_badge('Canvas', page_counts.get('canvases', 0))}
    {_badge('WebGL', page_counts.get('webgl', 0))}
    {_badge('Programs', page_counts.get('webgl_programs', 0))}
    {_badge('Video', page_counts.get('videos', 0))}
    {_badge('Widgets', page_counts.get('widget_candidates', 0))}
    {_badge('Clicks', page_counts.get('interactions', 0))}
    {_badge('Listeners', page_counts.get('listeners', 0))}
  </div>
  <details>
    <summary>Evidence files</summary>
    <ul>
      <li><a href="{_value(page.get('document', ''))}">page.json</a></li>
      <li><a href="{_value(page.get('directory', ''))}/page.html">rendered DOM</a></li>
      <li><a href="{_value(page.get('directory', ''))}/page.txt">visible text</a></li>
      <li><a href="{_value(page.get('directory', ''))}/probe.json">runtime probe</a></li>
    </ul>
  </details>
</article>"""
        )
    warning_html = ""
    if atlas.get("warnings"):
        warning_html = (
            "<section class=\"panel warnings\"><h2>Warnings</h2><ul>"
            + "".join(f"<li>{_value(item)}</li>" for item in atlas["warnings"])
            + "</ul></section>"
        )
    limits_html = "".join(f"<li>{_value(item)}</li>" for item in atlas.get("limits", []))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SiteAtlas report · {_value(atlas.get('start_url', ''))}</title>
<style>
:root {{ color-scheme: light dark; --bg: #f5f7fb; --card: #ffffff; --ink: #142033; --muted: #61708a; --line: #dfe6f2; --accent: #2563eb; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg: #0b1020; --card: #131b2f; --ink: #eef4ff; --muted: #9aa9c5; --line: #25324d; --accent: #8ab4ff; }} }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 32px; background: var(--bg); color: var(--ink); font: 15px/1.55 ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif; }}
main {{ max-width: 1180px; margin: 0 auto; }}
.hero {{ padding: 28px; border: 1px solid var(--line); background: var(--card); border-radius: 18px; }}
.eyebrow {{ margin: 0 0 6px; color: var(--muted); font-size: 12px; letter-spacing: .08em; text-transform: uppercase; }}
h1 {{ margin: 0 0 10px; font-size: clamp(28px, 5vw, 46px); line-height: 1.08; }}
h2 {{ margin: 0 0 16px; font-size: 22px; }}
h3 {{ margin: 4px 0 4px; font-size: 20px; }}
.url {{ color: var(--accent); overflow-wrap: anywhere; text-decoration: none; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr)); gap: 12px; margin-top: 22px; }}
.stat {{ border: 1px solid var(--line); border-radius: 12px; padding: 14px; background: color-mix(in srgb, var(--card) 88%, var(--accent) 12%); }}
.stat span {{ display: block; color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .06em; }}
.stat strong {{ font-size: 26px; }}
.panel {{ margin-top: 20px; padding: 22px; border: 1px solid var(--line); background: var(--card); border-radius: 16px; }}
.cards {{ display: grid; gap: 18px; margin-top: 22px; }}
.card {{ padding: 22px; border: 1px solid var(--line); background: var(--card); border-radius: 16px; }}
.card-head {{ display: flex; justify-content: space-between; gap: 16px; }}
.shots {{ display: flex; overflow-x: auto; gap: 12px; margin: 16px 0; }}
.shot {{ display: flex; flex-direction: column; gap: 6px; min-width: 240px; max-width: 100%; }}
.mobile-shot {{ min-width: 160px; max-width: 190px; }}
.shot img {{ width: 100%; height: auto; border: 1px solid var(--line); border-radius: 10px; }}
.shot span {{ color: var(--muted); font-size: 12px; }}
.badges {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0; }}
.badge {{ display: inline-flex; gap: 6px; padding: 5px 9px; border: 1px solid var(--line); border-radius: 999px; font-size: 12px; }}
.badge-label {{ color: var(--muted); }}
details {{ margin-top: 12px; color: var(--muted); }}
details ul {{ margin: 8px 0 0; padding-left: 20px; }}
a {{ color: var(--accent); }}
.warnings {{ border-color: #d97706; }}
.limits {{ margin-top: 20px; color: var(--muted); }}
@media (max-width: 640px) {{ body {{ padding: 16px; }} .hero, .card, .panel {{ padding: 16px; }} .shots {{ flex-direction: column; }} .mobile-shot {{ min-width: 120px; max-width: 160px; }} }}
</style>
</head>
<body>
<main>
  <section class="hero">
    <p class="eyebrow">SiteAtlas · multi-page evidence report</p>
    <h1>{_value(atlas.get('start_url', 'Captured site'))}</h1>
    <p>Generated {_value(atlas.get('generated_at', ''))} · version {_value(atlas.get('version', ''))}</p>
    <div class="grid">
      <div class="stat"><span>Pages</span><strong>{_value(counts.get('pages', 0))}</strong></div>
      <div class="stat"><span>Canvases</span><strong>{_value(counts.get('canvases', 0))}</strong></div>
      <div class="stat"><span>WebGL</span><strong>{_value(counts.get('webgl', 0))}</strong></div>
      <div class="stat"><span>WebGL programs</span><strong>{_value(counts.get('webgl_programs', 0))}</strong></div>
      <div class="stat"><span>Videos</span><strong>{_value(counts.get('videos', 0))}</strong></div>
      <div class="stat"><span>Widget candidates</span><strong>{_value(counts.get('widget_candidates', 0))}</strong></div>
      <div class="stat"><span>Interactions</span><strong>{_value(counts.get('interactions', 0))}</strong></div>
      <div class="stat"><span>Listeners</span><strong>{_value(counts.get('listeners', 0))}</strong></div>
    </div>
  </section>
  {warning_html}
  <section class="cards">
    {''.join(cards) if cards else '<p class="panel">No pages were captured.</p>'}
  </section>
  <section class="panel limits">
    <h2>Read this before using the capture</h2>
    <ul>{limits_html}</ul>
    <p>This is an evidence package, not a promise that a server, a login flow, a payment flow, or hidden application logic was reproduced.</p>
  </section>
</main>
</body>
</html>
"""


def write_reports(out: Path, atlas: dict[str, Any]) -> tuple[Path, Path]:
    """Write report.md and report.html beside atlas.json."""

    markdown_path = out / "report.md"
    html_path = out / "report.html"
    markdown_path.write_text(build_markdown(atlas), encoding="utf-8")
    html_path.write_text(build_html(atlas), encoding="utf-8")
    return markdown_path, html_path
