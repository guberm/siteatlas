"""Small, explicit data types shared by the SiteAtlas modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Viewport:
    """A named CSS viewport used for screenshots."""

    name: str
    width: int
    height: int


@dataclass
class CrawlOptions:
    """Options accepted by the crawl and probe commands."""

    start_url: str
    out: Path
    max_depth: int = 2
    max_pages: int = 25
    viewports: list[Viewport] = field(default_factory=lambda: [
        Viewport("desktop", 1440, 1000),
        Viewport("mobile", 390, 844),
    ])
    delay: float = 0.25
    timeout_ms: int = 30_000
    wait_ms: int = 1_000
    scroll: bool = False
    scroll_steps: int = 8
    interact: bool = False
    interact_limit: int = 8
    canvas_frames: int = 1
    auth_state: Path | None = None
    user_agent: str | None = None
    ignore_robots: bool = False
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    headed: bool = False
    record_video: bool = False
    max_assets: int = 250
    max_responses: int = 600
    max_links_per_page: int = 200

    def primary_viewport(self) -> Viewport:
        """Return the first configured viewport, or a safe desktop default."""

        return self.viewports[0] if self.viewports else Viewport("desktop", 1440, 1000)


@dataclass
class PageResult:
    """One captured page plus the paths of the artifacts written for it."""

    url: str
    depth: int
    directory: Path
    document: dict
    probe: dict
