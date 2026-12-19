from siteatlas.report import build_html, build_markdown


ATLAS = {
    "schema": "siteatlas.atlas/v1",
    "version": "0.1.0",
    "generated_at": "2026-12-19T00:00:00+00:00",
    "start_url": "https://example.com/",
    "out_dir": "/tmp/atlas",
    "counts": {
        "pages": 1,
        "links": 3,
        "images": 1,
        "canvases": 1,
        "webgl": 1,
        "webgl_programs": 1,
        "videos": 1,
        "widget_candidates": 2,
        "interactions": 1,
        "listeners": 4,
        "responses": 7,
        "failed_requests": 0,
    },
    "pages": [
        {
            "number": 1,
            "url": "https://example.com/",
            "final_url": "https://example.com/",
            "depth": 0,
            "status": 200,
            "title": "Example <fixture>",
            "directory": "pages/001/home-12345678",
            "document": "pages/001/home-12345678/page.json",
            "screenshots": {
                "desktop": "pages/001/home-12345678/desktop.png",
                "mobile": "pages/001/home-12345678/mobile-390x844.png",
            },
            "counts": {"canvases": 1, "webgl": 1, "webgl_programs": 1, "videos": 1,
                       "widget_candidates": 2, "interactions": 1, "listeners": 4},
        }
    ],
    "warnings": ["A warning"],
    "limits": ["A bounded capture."],
}


def test_markdown_and_html_escape_title_and_include_links():
    markdown = build_markdown(ATLAS)
    html = build_html(ATLAS)
    assert "# SiteAtlas capture report" in markdown
    assert "Example <fixture>" in markdown
    assert "pages/001/home-12345678/desktop.png" in markdown
    assert "Example &lt;fixture&gt;" in html
    assert "pages/001/home-12345678/desktop.png" in html
    assert "https://example.com/" in html
