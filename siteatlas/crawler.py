"""Breadth-first multi-page crawler and capture engine for SiteAtlas."""

from __future__ import annotations

import re
import shutil
import time
from collections import deque
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx
from playwright.sync_api import sync_playwright

from . import __version__
from .browser_probe import (
    capture_runtime,
    collect_dom,
    install_instrumentation,
)
from .models import CrawlOptions, PageResult
from .utils import (
    ensure_dir,
    is_asset_url,
    normalize_url,
    same_origin,
    slugify_url,
    trim_text,
    utc_now,
    write_json,
)


class CrawlEngine:
    """Run a bounded BFS crawl and write a complete evidence atlas."""

    def __init__(self, options: CrawlOptions) -> None:
        self.options = options
        self.out = options.out.expanduser().resolve()
        self.include = [re.compile(pattern) for pattern in options.include]
        self.exclude = [re.compile(pattern) for pattern in options.exclude]
        self.seen: set[str] = set()
        self.pages: list[dict[str, Any]] = []
        self.warnings: list[str] = []
        self.robots: RobotFileParser | None = None
        start = normalize_url(options.start_url)
        if start is None:
            raise ValueError(f"invalid start URL: {options.start_url!r}")
        self.start_url: str = start

    def run(self) -> dict[str, Any]:
        ensure_dir(self.out)
        self._load_robots()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=not self.options.headed,
                args=[
                    "--use-gl=swiftshader",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                ],
            )
            try:
                viewport = self.options.primary_viewport()
                state = str(self.options.auth_state) if self.options.auth_state else None
                if state and not Path(state).expanduser().is_file():
                    raise FileNotFoundError(f"auth state file not found: {state}")
                context_kwargs: dict[str, Any] = {
                    "viewport": {"width": viewport.width, "height": viewport.height},
                    "ignore_https_errors": True,
                }
                if state:
                    context_kwargs["storage_state"] = state
                if self.options.user_agent:
                    context_kwargs["user_agent"] = self.options.user_agent
                if self.options.record_video:
                    video_dir = ensure_dir(self.out / "videos")
                    context_kwargs["record_video_dir"] = str(video_dir)
                    context_kwargs["record_video_size"] = {
                        "width": viewport.width,
                        "height": viewport.height,
                    }
                context = browser.new_context(**context_kwargs)
                try:
                    self._crawl(context)
                finally:
                    context.close()
            finally:
                browser.close()
        atlas = self._build_atlas()
        write_json(self.out / "atlas.json", atlas)
        from .report import write_reports

        write_reports(self.out, atlas)
        return atlas

    def _load_robots(self) -> None:
        if self.options.ignore_robots:
            return
        robots_url = urljoin(self.start_url, "/robots.txt")
        parser = RobotFileParser()
        parser.set_url(robots_url)
        try:
            response = httpx.get(
                robots_url,
                follow_redirects=True,
                timeout=10.0,
                headers={"User-Agent": self.options.user_agent or "SiteAtlas/0.1"},
            )
            if response.status_code == 200:
                parser.parse(response.text.splitlines())
                self.robots = parser
            else:
                self.warnings.append(
                    f"robots.txt returned HTTP {response.status_code}; crawl is not restricted by robots.txt"
                )
        except Exception as exc:
            self.warnings.append(
                f"robots.txt could not be read ({type(exc).__name__}); crawl is not restricted by robots.txt"
            )

    def _allowed(self, url: str) -> bool:
        if url in self.seen:
            return False
        if not same_origin(self.start_url, url):
            return False
        if is_asset_url(url):
            return False
        if self.include and not any(pattern.search(url) for pattern in self.include):
            return False
        if any(pattern.search(url) for pattern in self.exclude):
            return False
        if self.robots is not None and not self.robots.can_fetch(
            self.options.user_agent or "*", url
        ):
            return False
        return True

    def _crawl(self, context: Any) -> None:
        queue: deque[tuple[str, int]] = deque([(self.start_url, 0)])
        while queue and len(self.pages) < self.options.max_pages:
            url, depth = queue.popleft()
            if url in self.seen:
                continue
            if not self._allowed(url):
                continue
            self.seen.add(url)
            page_number = len(self.pages) + 1
            page_dir = ensure_dir(
                self.out / "pages" / f"{page_number:03d}-{slugify_url(url)}"
            )
            try:
                page_result = self._capture_page(context, url, depth, page_dir, page_number)
            except Exception as exc:
                self.warnings.append(
                    f"page failed: {url} ({type(exc).__name__}: {trim_text(str(exc), 300)})"
                )
                continue
            self.pages.append(page_result.document["summary"])
            if depth < self.options.max_depth:
                for link in page_result.document.get("links", []):
                    href = link.get("href")
                    if not href:
                        continue
                    normalized = normalize_url(href, base=url)
                    if normalized and self._allowed(normalized):
                        queue.append((normalized, depth + 1))
            if self.options.delay:
                time.sleep(self.options.delay)

    def _capture_page(
        self,
        context: Any,
        url: str,
        depth: int,
        page_dir: Path,
        page_number: int,
    ) -> PageResult:
        page = context.new_page()
        responses: list[dict[str, Any]] = []
        failed_requests: list[dict[str, Any]] = []

        def on_response(response: Any) -> None:
            if len(responses) >= self.options.max_responses:
                return
            request = response.request
            try:
                headers = response.headers or {}
                content_type = headers.get("content-type", "")
                responses.append({
                    "url": response.url,
                    "status": response.status,
                    "method": request.method,
                    "resource_type": request.resource_type,
                    "content_type": content_type,
                })
            except Exception:
                pass

        def on_failed(request: Any) -> None:
            if len(failed_requests) >= 120:
                return
            failed_requests.append({
                "url": request.url,
                "method": request.method,
                "resource_type": request.resource_type,
                "failure": request.failure or "",
            })

        page.on("response", on_response)
        page.on("requestfailed", on_failed)
        install_instrumentation(page)
        status: int | None = None
        try:
            response = page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=self.options.timeout_ms,
            )
            status = response.status if response is not None else None
            page.wait_for_timeout(self.options.wait_ms)
            if self.options.scroll:
                self._scroll_page(page)
            dom = collect_dom(page)
            page_html = page.content()
            page_text = page.locator("body").inner_text(timeout=5000) if page.locator("body").count() else ""
            (page_dir / "page.html").write_text(page_html, encoding="utf-8")
            (page_dir / "page.txt").write_text(page_text, encoding="utf-8")
            screenshots = self._capture_screenshots(page, page_dir)
            primary = self.options.primary_viewport()
            page.set_viewport_size({"width": primary.width, "height": primary.height})
            page.wait_for_timeout(200)
            probe = capture_runtime(page, page_dir, self.options)
            write_json(page_dir / "probe.json", probe)
            documents = self._build_document(
                page=page,
                url=url,
                final_url=page.url,
                status=status,
                depth=depth,
                page_dir=page_dir,
                dom=dom,
                page_text=page_text,
                screenshots=screenshots,
                probe=probe,
                responses=responses,
                failed_requests=failed_requests,
            )
            document_path = page_dir / "page.json"
            write_json(document_path, documents)
            summary = {
                "number": page_number,
                "url": url,
                "final_url": documents["final_url"],
                "depth": depth,
                "status": status,
                "title": documents["title"],
                "directory": str(page_dir.relative_to(self.out)),
                "document": str(document_path.relative_to(self.out)),
                "screenshots": screenshots,
                "counts": documents["counts"],
            }
            return PageResult(url=url, depth=depth, directory=page_dir, document={"summary": summary, "links": documents["links"]}, probe=probe)
        finally:
            if self.options.record_video:
                video = page.video
                try:
                    page.close()
                finally:
                    if video is not None:
                        try:
                            source = Path(video.path())
                            if source.exists():
                                shutil.move(str(source), str(page_dir / "page.webm"))
                        except Exception as exc:
                            self.warnings.append(
                                f"video move failed for {url}: {type(exc).__name__}"
                            )
            else:
                page.close()

    def _scroll_page(self, page: Any) -> None:
        steps = max(1, min(self.options.scroll_steps, 60))
        for step in range(steps):
            page.evaluate(
                "({step, total}) => window.scrollTo(0, Math.max(0, (document.documentElement.scrollHeight - innerHeight) * step / total))",
                {"step": step + 1, "total": steps},
            )
            page.wait_for_timeout(120)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(150)

    def _capture_screenshots(self, page: Any, page_dir: Path) -> dict[str, str]:
        screenshots: dict[str, str] = {}
        for viewport in self.options.viewports:
            try:
                page.set_viewport_size({"width": viewport.width, "height": viewport.height})
                page.wait_for_timeout(250)
                filename = (
                    "desktop.png"
                    if viewport.name == "desktop"
                    else f"{viewport.name}-{viewport.width}x{viewport.height}.png"
                )
                target = page_dir / filename
                try:
                    page.screenshot(path=str(target), full_page=True, timeout=8000)
                except Exception:
                    page.screenshot(path=str(target), full_page=False, timeout=5000)
                screenshots[viewport.name] = str(target.relative_to(self.out))
            except Exception as exc:
                self.warnings.append(
                    f"screenshot failed for {page.url} at {viewport.name}: {type(exc).__name__}"
                )
        return screenshots

    def _build_document(
        self,
        *,
        page: Any,
        url: str,
        final_url: str,
        status: int | None,
        depth: int,
        page_dir: Path,
        dom: dict[str, Any],
        page_text: str,
        screenshots: dict[str, str],
        probe: dict[str, Any],
        responses: list[dict[str, Any]],
        failed_requests: list[dict[str, Any]],
    ) -> dict[str, Any]:
        links = []
        for link in dom.get("links", []):
            normalized = normalize_url(link.get("href", ""), base=final_url)
            if normalized:
                links.append({**link, "href": normalized})
        assets: dict[str, dict[str, Any]] = {}
        for response in responses:
            if response.get("resource_type") in {"image", "font", "stylesheet", "script", "media"}:
                assets.setdefault(response["url"], response)
        probe_summary = probe.get("summary", {})
        counts = {
            "links": len(links),
            "images": len(dom.get("images", [])),
            "canvases": probe_summary.get("canvas_count", 0),
            "webgl": probe_summary.get("webgl_count", 0),
            "webgl_programs": probe_summary.get("webgl_program_count", 0),
            "videos": probe_summary.get("video_count", 0),
            "widget_candidates": probe_summary.get("widget_candidate_count", 0),
            "interactions": probe_summary.get("interaction_count", 0),
            "listeners": probe_summary.get("listener_count", 0),
            "responses": len(responses),
            "failed_requests": len(failed_requests),
        }
        return {
            "schema": "siteatlas.page/v1",
            "url": url,
            "final_url": final_url,
            "status": status,
            "depth": depth,
            "captured_at": utc_now(),
            "title": dom.get("title", ""),
            "lang": dom.get("lang", ""),
            "charset": dom.get("charset", ""),
            "metadata": dom.get("metadata", {}),
            "headings": dom.get("headings", []),
            "images": dom.get("images", []),
            "links": links,
            "scripts": dom.get("scripts", []),
            "stylesheets": dom.get("stylesheets", []),
            "interactive": dom.get("interactive", []),
            "text": trim_text(page_text, 200_000),
            "screenshots": screenshots,
            "assets": list(assets.values())[: self.options.max_assets],
            "responses": responses,
            "failed_requests": failed_requests,
            "probe": probe,
            "counts": counts,
            "files": {
                "html": "page.html",
                "text": "page.txt",
                "probe": "probe.json",
                "video": "page.webm" if self.options.record_video else None,
            },
        }

    def _build_atlas(self) -> dict[str, Any]:
        totals = {
            "pages": len(self.pages),
            "links": 0,
            "images": 0,
            "canvases": 0,
            "webgl": 0,
            "webgl_programs": 0,
            "videos": 0,
            "widget_candidates": 0,
            "interactions": 0,
            "listeners": 0,
            "responses": 0,
            "failed_requests": 0,
        }
        for page in self.pages:
            for key, value in page.get("counts", {}).items():
                if key in totals:
                    totals[key] += int(value or 0)
        return {
            "schema": "siteatlas.atlas/v1",
            "version": __version__,
            "generated_at": utc_now(),
            "start_url": self.start_url,
            "out_dir": str(self.out),
            "options": {
                "max_depth": self.options.max_depth,
                "max_pages": self.options.max_pages,
                "viewports": [
                    {"name": viewport.name, "width": viewport.width, "height": viewport.height}
                    for viewport in self.options.viewports
                ],
                "delay": self.options.delay,
                "timeout_ms": self.options.timeout_ms,
                "wait_ms": self.options.wait_ms,
                "scroll": self.options.scroll,
                "interact": self.options.interact,
                "interact_limit": self.options.interact_limit,
                "canvas_frames": self.options.canvas_frames,
                "ignore_robots": self.options.ignore_robots,
                "record_video": self.options.record_video,
                "include": self.options.include,
                "exclude": self.options.exclude,
                "auth_state": bool(self.options.auth_state),
            },
            "pages": sorted(self.pages, key=lambda item: item.get("number", 0)),
            "counts": totals,
            "warnings": self.warnings,
            "limits": [
                "One URL maps to one captured page; discovered links are followed only up to max_depth and max_pages.",
                "Canvas and WebGL frames are captured as images and shader/program evidence; application logic is not reconstructed.",
                "Video elements are recorded to metadata and screenshots; streaming backends are not cloned.",
                "Complex widgets are probed through DOM event listeners and bounded safe clicks, not through JavaScript closure recovery.",
            ],
        }


def crawl(options: CrawlOptions) -> dict[str, Any]:
    """Run a crawl and return the atlas summary."""

    return CrawlEngine(options).run()
