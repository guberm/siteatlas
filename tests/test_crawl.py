from __future__ import annotations

import json

from siteatlas.crawler import CrawlEngine
from siteatlas.models import CrawlOptions, Viewport


def test_multipage_crawl_captures_runtime(site_url, tmp_path):
    options = CrawlOptions(
        start_url=site_url,
        out=tmp_path / "atlas",
        max_depth=1,
        max_pages=10,
        viewports=[
            Viewport("desktop", 1200, 800),
            Viewport("mobile", 390, 844),
        ],
        delay=0,
        wait_ms=150,
        scroll=True,
        interact=True,
        interact_limit=4,
        canvas_frames=2,
    )
    atlas = CrawlEngine(options).run()
    counts = atlas["counts"]
    pages = {page["url"]: page for page in atlas["pages"]}
    base = site_url.rstrip("/")

    assert counts["pages"] >= 5
    assert f"{base}/about.html" in pages
    assert f"{base}/canvas.html" in pages
    assert f"{base}/video.html" in pages
    assert f"{base}/widgets.html" in pages
    assert counts["canvases"] >= 2
    assert counts["webgl"] >= 1
    assert counts["webgl_programs"] >= 1
    assert counts["videos"] >= 1
    assert counts["widget_candidates"] >= 1
    assert counts["interactions"] >= 1

    out = options.out
    assert (out / "atlas.json").is_file()
    assert (out / "report.md").is_file()
    assert (out / "report.html").is_file()

    canvas_page = pages[f"{base}/canvas.html"]
    canvas_dir = out / canvas_page["directory"]
    assert (canvas_dir / "desktop.png").is_file()
    assert any((canvas_dir / "canvas").glob("canvas-*.png"))
    document = json.loads((canvas_dir / "page.json").read_text(encoding="utf-8"))
    assert document["counts"]["canvases"] >= 2
    assert document["counts"]["webgl"] >= 1
    assert document["counts"]["webgl_programs"] >= 1
    assert document["probe"]["webgl"][0]["programs"][0]["shaders"]
    assert document["probe"]["summary"]["canvas_screenshot_count"] >= 1
    assert document["title"] == "Canvas and WebGL fixture"

    widget_page = pages[f"{base}/widgets.html"]
    widget_dir = out / widget_page["directory"]
    widget_document = json.loads((widget_dir / "page.json").read_text(encoding="utf-8"))
    assert widget_document["probe"]["summary"]["listener_count"] >= 1
    assert widget_document["probe"]["summary"]["interaction_count"] >= 1
    assert widget_document["probe"]["interactions"][0]["ok"] is True
