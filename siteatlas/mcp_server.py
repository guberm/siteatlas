"""Optional stdio MCP server for SiteAtlas.

Install with: pip install "siteatlas[mcp]"
Run with: siteatlas mcp
"""

from __future__ import annotations

import json
from pathlib import Path

from . import __version__
from .crawler import CrawlEngine
from .models import CrawlOptions, Viewport


def run() -> None:
    """Start the FastMCP stdio server."""

    try:
        from fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError(
            'MCP support is not installed. Run: pip install "siteatlas[mcp]"'
        ) from exc

    mcp = FastMCP("siteatlas")

    @mcp.tool()
    def crawl_site(
        url: str,
        out: str = "siteatlas-output",
        max_depth: int = 1,
        max_pages: int = 8,
        interact: bool = False,
        scroll: bool = False,
        auth_state: str = "",
    ) -> str:
        """Crawl a public or authorised site and return the evidence paths."""

        options = CrawlOptions(
            start_url=url,
            out=Path(out),
            max_depth=max(0, min(max_depth, 4)),
            max_pages=max(1, min(max_pages, 60)),
            viewports=[Viewport("desktop", 1440, 1000), Viewport("mobile", 390, 844)],
            interact=interact,
            scroll=scroll,
            auth_state=Path(auth_state) if auth_state else None,
        )
        atlas = CrawlEngine(options).run()
        return json.dumps({
            "version": __version__,
            "atlas": str(options.out.expanduser().resolve() / "atlas.json"),
            "report_html": str(options.out.expanduser().resolve() / "report.html"),
            "pages": len(atlas.get("pages", [])),
            "counts": atlas.get("counts", {}),
        }, indent=2)

    @mcp.tool()
    def probe_page(
        url: str,
        out: str = "siteatlas-probe",
        interact: bool = True,
        scroll: bool = True,
        auth_state: str = "",
    ) -> str:
        """Capture one page with runtime probes for canvas, WebGL, video, and widgets."""

        options = CrawlOptions(
            start_url=url,
            out=Path(out),
            max_depth=0,
            max_pages=1,
            viewports=[Viewport("desktop", 1440, 1000), Viewport("mobile", 390, 844)],
            interact=interact,
            scroll=scroll,
            auth_state=Path(auth_state) if auth_state else None,
            canvas_frames=3,
        )
        atlas = CrawlEngine(options).run()
        return json.dumps({
            "version": __version__,
            "atlas": str(options.out.expanduser().resolve() / "atlas.json"),
            "report_html": str(options.out.expanduser().resolve() / "report.html"),
            "pages": len(atlas.get("pages", [])),
            "counts": atlas.get("counts", {}),
        }, indent=2)

    @mcp.tool()
    def read_report(atlas: str = "siteatlas-output") -> str:
        """Read report.md or atlas.json from an existing capture directory."""

        root = Path(atlas).expanduser().resolve()
        report = root / "report.md"
        if report.exists():
            return report.read_text(encoding="utf-8")
        data = root / "atlas.json"
        if data.exists():
            return data.read_text(encoding="utf-8")
        raise FileNotFoundError(f"no report.md or atlas.json under {root}")

    @mcp.tool()
    def list_artifacts(atlas: str = "siteatlas-output") -> str:
        """List files inside an atlas directory in a stable order."""

        root = Path(atlas).expanduser().resolve()
        if not root.exists():
            raise FileNotFoundError(f"atlas directory does not exist: {root}")
        files = sorted(
            str(path.relative_to(root))
            for path in root.rglob("*")
            if path.is_file()
        )
        return json.dumps({"root": str(root), "files": files}, indent=2)

    mcp.run()


if __name__ == "__main__":
    run()
