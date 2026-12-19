"""Command-line entry point for SiteAtlas."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .crawler import CrawlEngine
from .models import CrawlOptions, Viewport
from .report import write_reports
from .utils import parse_viewport, read_json


def _add_capture_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("url", help="Start URL (http or https)")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("siteatlas-output"),
        help="Output directory (default: ./siteatlas-output)",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=2,
        help="Maximum link depth from the start page (default: 2)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=25,
        help="Maximum number of pages to capture (default: 25)",
    )
    parser.add_argument(
        "--viewport",
        action="append",
        default=None,
        metavar="NAME=WIDTHxHEIGHT",
        help=(
            "Viewport to screenshot; repeat for several. "
            "Defaults to desktop=1440x1000 and mobile=390x844."
        ),
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.25,
        help="Delay between pages in seconds (default: 0.25)",
    )
    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=30_000,
        help="Navigation timeout in milliseconds (default: 30000)",
    )
    parser.add_argument(
        "--wait-ms",
        type=int,
        default=1_000,
        help="Extra wait after DOMContentLoaded (default: 1000)",
    )
    parser.add_argument(
        "--scroll",
        action="store_true",
        help="Scroll to the bottom before capture to trigger lazy content",
    )
    parser.add_argument(
        "--scroll-steps",
        type=int,
        default=8,
        help="Number of scroll steps (default: 8)",
    )
    parser.add_argument(
        "--interact",
        action="store_true",
        help=(
            "Click bounded safe widget candidates, block non-GET requests, "
            "and record interactions"
        ),
    )
    parser.add_argument(
        "--interact-limit",
        type=int,
        default=8,
        help="Maximum safe widget clicks (default: 8)",
    )
    parser.add_argument(
        "--canvas-frames",
        type=int,
        default=1,
        help="Canvas frames to sample per canvas (default: 1, maximum: 8)",
    )
    parser.add_argument(
        "--auth-state",
        type=Path,
        default=None,
        help="Playwright storage_state JSON for an authorised browser session",
    )
    parser.add_argument(
        "--user-agent",
        default=None,
        help="Custom User-Agent for navigation and robots.txt",
    )
    parser.add_argument(
        "--include",
        action="append",
        default=[],
        metavar="REGEX",
        help="Only crawl URLs matching this regex; repeatable",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="REGEX",
        help="Skip URLs matching this regex; repeatable",
    )
    parser.add_argument(
        "--ignore-robots",
        action="store_true",
        help="Do not read or enforce robots.txt",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Show the browser window while capturing",
    )
    parser.add_argument(
        "--record-video",
        action="store_true",
        help="Record one WebM video per page with Playwright",
    )
    parser.add_argument(
        "--max-assets",
        type=int,
        default=250,
        help="Maximum network assets saved in each page.json (default: 250)",
    )
    parser.add_argument(
        "--max-responses",
        type=int,
        default=600,
        help="Maximum network responses recorded per page (default: 600)",
    )


def _options_from_args(args: argparse.Namespace, *, probe: bool = False) -> CrawlOptions:
    viewports = [parse_viewport(value) for value in (args.viewport or [])] if args.viewport else [
        Viewport("desktop", 1440, 1000),
        Viewport("mobile", 390, 844),
    ]
    if args.max_depth < 0 or args.max_pages < 1:
        raise ValueError("max-depth must be >= 0 and max-pages must be >= 1")
    if args.delay < 0:
        raise ValueError("delay must be >= 0")
    if args.interact_limit < 0:
        raise ValueError("interact-limit must be >= 0")
    if args.canvas_frames < 1:
        raise ValueError("canvas-frames must be >= 1")
    return CrawlOptions(
        start_url=args.url,
        out=args.out,
        max_depth=0 if probe else args.max_depth,
        max_pages=1 if probe else args.max_pages,
        viewports=viewports,
        delay=args.delay,
        timeout_ms=args.timeout_ms,
        wait_ms=args.wait_ms,
        scroll=args.scroll,
        scroll_steps=args.scroll_steps,
        interact=args.interact,
        interact_limit=args.interact_limit,
        canvas_frames=min(args.canvas_frames, 8),
        auth_state=args.auth_state,
        user_agent=args.user_agent,
        ignore_robots=args.ignore_robots,
        include=list(args.include or []),
        exclude=list(args.exclude or []),
        headed=args.headed,
        record_video=args.record_video,
        max_assets=max(1, args.max_assets),
        max_responses=max(1, args.max_responses),
    )


def _print_summary(out: Path, atlas: dict) -> None:
    summary = {
        "atlas": str(out / "atlas.json"),
        "report_html": str(out / "report.html"),
        "report_md": str(out / "report.md"),
        "pages": len(atlas.get("pages", [])),
        "counts": atlas.get("counts", {}),
    }
    print(json.dumps(summary, indent=2))


def _run_capture(args: argparse.Namespace, *, probe: bool = False) -> int:
    options = _options_from_args(args, probe=probe)
    atlas = CrawlEngine(options).run()
    _print_summary(options.out.expanduser().resolve(), atlas)
    return 0


def _run_report(args: argparse.Namespace) -> int:
    atlas_dir = args.atlas.expanduser().resolve()
    atlas = read_json(atlas_dir / "atlas.json")
    if not isinstance(atlas, dict):
        raise ValueError("atlas.json must contain a JSON object")
    markdown_path, html_path = write_reports(atlas_dir, atlas)
    print(json.dumps({"report_md": str(markdown_path), "report_html": str(html_path)}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="siteatlas",
        description=(
            "Deep multi-page website capture, WebGL/canvas/video probing, "
            "and an evidence report for each page."
        ),
    )
    parser.add_argument("--version", action="store_true", help="Print the version and exit")
    subparsers = parser.add_subparsers(dest="command")

    crawl_parser = subparsers.add_parser("crawl", help="Crawl a site up to max-depth")
    _add_capture_arguments(crawl_parser)
    crawl_parser.set_defaults(handler=lambda args: _run_capture(args, probe=False))

    probe_parser = subparsers.add_parser(
        "probe",
        help="Probe one page (max-depth 0, max-pages 1) and write runtime evidence",
    )
    _add_capture_arguments(probe_parser)
    probe_parser.set_defaults(handler=lambda args: _run_capture(args, probe=True))

    report_parser = subparsers.add_parser(
        "report",
        help="Rebuild report.md and report.html from an existing atlas directory",
    )
    report_parser.add_argument("--atlas", type=Path, required=True, help="Directory containing atlas.json")
    report_parser.set_defaults(handler=_run_report)

    mcp_parser = subparsers.add_parser("mcp", help="Run the optional stdio MCP server")
    mcp_parser.set_defaults(handler=lambda args: _run_mcp())

    return parser


def _run_mcp() -> int:
    from .mcp_server import run

    run()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        print(__version__)
        return 0
    if not getattr(args, "command", None):
        parser.print_help()
        return 2
    try:
        return int(args.handler(args))
    except KeyboardInterrupt:
        print("cancelled", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
