"""Playwright instrumentation and runtime probing for SiteAtlas.

The init script is injected before page scripts run. It records DOM event
listeners, canvas/WebGL contexts, WebGL programs and shader sources without
adding any third-party package to the page.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .models import CrawlOptions
from .utils import ensure_dir, trim_text

INIT_SCRIPT = r"""
(() => {
  if (window.__siteatlas) return;
  const state = window.__siteatlas = {
    listeners: [],
    canvases: [],
    webgl: [],
    programs: [],
    activeProgram: null,
    activeContext: null,
    maxListeners: 1600,
    maxPrograms: 240,
    maxCanvases: 120,
  };

  const describe = (target) => {
    try {
      if (!(target instanceof Element)) {
        return { tag: String(target && target.nodeName || 'other') };
      }
      const tag = target.tagName.toLowerCase();
      const id = target.id ? '#' + target.id : '';
      const classes = Array.from(target.classList || []).slice(0, 10);
      const role = target.getAttribute('role') || '';
      const aria = target.getAttribute('aria-label') || target.getAttribute('aria-expanded') || '';
      const text = String(target.innerText || target.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 140);
      return { tag, id, classes, role, aria, text };
    } catch (error) {
      return { tag: 'error' };
    }
  };

  const originalAdd = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function(type, listener, options) {
    try {
      if (state.listeners.length < state.maxListeners) {
        let capture = false;
        let passive = false;
        let once = false;
        if (typeof options === 'boolean') {
          capture = options;
        } else if (options && typeof options === 'object') {
          capture = Boolean(options.capture);
          passive = Boolean(options.passive);
          once = Boolean(options.once);
        }
        let selector = null;
        if (this instanceof Element) {
          if (!this.dataset.siteatlasId) {
            this.dataset.siteatlasId = 'sa-' + (state.listeners.length + 1);
          }
          selector = this.dataset.siteatlasId;
        }
        state.listeners.push({
          type: String(type),
          target: describe(this),
          selector,
          capture,
          passive,
          once,
        });
      }
    } catch (error) { /* instrumentation must never break the page */ }
    return originalAdd.apply(this, arguments);
  };

  const originalGetContext = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function(type, ...args) {
    const context = originalGetContext.call(this, type, ...args);
    try {
      if (context && state.canvases.length < state.maxCanvases) {
        const key = String(type);
        const existing = state.canvases.find((entry) => entry.canvas === this && entry.type === key);
        if (!existing) {
          state.canvases.push({ canvas: this, type: key, context });
        }
        if (/webgl/i.test(key) && !state.webgl.some((entry) => entry.canvas === this)) {
          const webglEntry = { canvas: this, type: key, context };
          state.webgl.push(webglEntry);
          try {
            if (typeof context.linkProgram === 'function') {
              const originalLink = context.linkProgram;
              context.linkProgram = function(program) {
                try {
                  if (program && state.programs.length < state.maxPrograms && !state.programs.includes(program)) {
                    state.programs.push(program);
                  }
                } catch (error) { /* ignore */ }
                return originalLink.call(this, program);
              };
            }
            if (typeof context.useProgram === 'function') {
              const originalUse = context.useProgram;
              context.useProgram = function(program) {
                try {
                  state.activeProgram = program || null;
                  state.activeContext = context;
                  if (program && state.programs.length < state.maxPrograms && !state.programs.includes(program)) {
                    state.programs.push(program);
                  }
                } catch (error) { /* ignore */ }
                return originalUse.call(this, program);
              };
            }
          } catch (error) { /* WebGL objects may be non-writable in some builds */ }
        }
      }
    } catch (error) { /* instrumentation must never break the page */ }
    return context;
  };

  const originalPlay = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function() {
    try {
      if (this.tagName === 'VIDEO') {
        this.dataset.siteatlasVideo = '1';
      }
    } catch (error) { /* ignore */ }
    return originalPlay.apply(this, arguments);
  };
})();
"""


DOM_EVALUATION = r"""
() => {
  const state = window.__siteatlas || {};
  const visible = (element) => {
    try {
      const rect = element.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0;
    } catch (error) {
      return false;
    }
  };
  const metadata = {};
  for (const meta of Array.from(document.querySelectorAll('meta'))) {
    const name = meta.getAttribute('name') || meta.getAttribute('property') || meta.getAttribute('http-equiv');
    if (name) metadata[name] = String(meta.getAttribute('content') || '').slice(0, 2000);
  }
  const headings = Array.from(document.querySelectorAll('h1,h2,h3,h4,h5,h6')).slice(0, 400).map((el) => ({
    tag: el.tagName.toLowerCase(),
    text: String(el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 400),
  }));
  const images = Array.from(document.querySelectorAll('img')).slice(0, 500).map((el) => ({
    src: el.currentSrc || el.src || '',
    alt: String(el.getAttribute('alt') || '').slice(0, 400),
    width: el.naturalWidth || el.width || null,
    height: el.naturalHeight || el.height || null,
    loading: el.getAttribute('loading') || '',
  }));
  const links = Array.from(document.querySelectorAll('a[href]')).slice(0, 1000).map((el) => ({
    href: el.href || '',
    text: String(el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 220),
    rel: String(el.getAttribute('rel') || ''),
    target: String(el.getAttribute('target') || ''),
  }));
  const scripts = Array.from(document.querySelectorAll('script[src]')).slice(0, 300).map((el) => el.src);
  const stylesheets = Array.from(document.querySelectorAll('link[rel~="stylesheet"]')).slice(0, 300).map((el) => el.href);
  const videos = Array.from(document.querySelectorAll('video')).slice(0, 60).map((el, index) => {
    const sources = Array.from(el.querySelectorAll('source')).map((source) => ({
      src: source.src || '',
      type: source.type || '',
    }));
    return {
      index,
      src: el.currentSrc || el.src || '',
      poster: el.poster || '',
      width: el.videoWidth || el.width || null,
      height: el.videoHeight || el.height || null,
      duration: Number.isFinite(el.duration) ? el.duration : null,
      readyState: el.readyState,
      paused: el.paused,
      currentTime: el.currentTime,
      sources,
      tracks: Array.from(el.textTracks || []).map((track) => ({ kind: track.kind, label: track.label, language: track.language })),
    };
  });
  const canvases = Array.from(document.querySelectorAll('canvas')).slice(0, 120).map((el, index) => ({
    index,
    width: el.width,
    height: el.height,
    clientWidth: el.clientWidth,
    clientHeight: el.clientHeight,
    visible: visible(el),
    id: el.id || '',
    className: typeof el.className === 'string' ? el.className : '',
  }));
  const interactive = Array.from(document.querySelectorAll('[role="tab"], [role="button"], [aria-expanded], [data-state], details > summary')).slice(0, 200).map((el, index) => ({
    index,
    tag: el.tagName.toLowerCase(),
    text: String(el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 160),
    role: el.getAttribute('role') || '',
    ariaLabel: el.getAttribute('aria-label') || '',
    ariaExpanded: el.getAttribute('aria-expanded') || '',
    id: el.id || '',
    className: typeof el.className === 'string' ? el.className : '',
  }));
  return {
    title: document.title || '',
    url: location.href,
    lang: document.documentElement.lang || '',
    charset: document.characterSet || '',
    viewport: { width: window.innerWidth, height: window.innerHeight },
    metadata,
    headings,
    images,
    links,
    scripts,
    stylesheets,
    videos,
    canvases,
    interactive,
    textLength: (document.body && document.body.innerText ? document.body.innerText.length : 0),
  };
}
"""


PROBE_EVALUATION = r"""
() => {
  const state = window.__siteatlas || {};
  const canvasInfo = (state.canvases || []).map((entry, index) => {
    let rect = { width: 0, height: 0 };
    try { rect = entry.canvas.getBoundingClientRect(); } catch (error) { /* ignore */ }
    return {
      index,
      type: entry.type,
      width: entry.canvas.width,
      height: entry.canvas.height,
      clientWidth: entry.canvas.clientWidth,
      clientHeight: entry.canvas.clientHeight,
      rectWidth: rect.width,
      rectHeight: rect.height,
      visible: rect.width > 0 && rect.height > 0,
      id: entry.canvas.id || '',
      className: typeof entry.canvas.className === 'string' ? entry.canvas.className : '',
    };
  });

  const serializeProgram = (gl, program) => {
    try {
      const shaders = gl.getAttachedShaders(program) || [];
      const shaderData = shaders.map((shader) => {
        let source = '';
        let shaderType = null;
        try { source = gl.getShaderSource(shader) || ''; } catch (error) { /* ignore */ }
        try { shaderType = gl.getShaderParameter(shader, gl.SHADER_TYPE); } catch (error) { /* ignore */ }
        return { type: shaderType, source: String(source).slice(0, 30000) };
      });
      const uniforms = [];
      const attributes = [];
      const uniformCount = Math.min(Number(gl.getProgramParameter(program, gl.ACTIVE_UNIFORMS) || 0), 96);
      const attributeCount = Math.min(Number(gl.getProgramParameter(program, gl.ACTIVE_ATTRIBUTES) || 0), 96);
      for (let index = 0; index < uniformCount; index += 1) {
        const info = gl.getActiveUniform(program, index);
        if (info) uniforms.push({ name: info.name, type: info.type, size: info.size });
      }
      for (let index = 0; index < attributeCount; index += 1) {
        const info = gl.getActiveAttrib(program, index);
        if (info) attributes.push({ name: info.name, type: info.type, size: info.size });
      }
      return { shaders: shaderData, uniforms, attributes };
    } catch (error) {
      return { error: String(error) };
    }
  };

  const webgl = (state.webgl || []).map((entry, index) => {
    const gl = entry.context;
    const record = {
      index,
      type: entry.type,
      width: entry.canvas.width,
      height: entry.canvas.height,
      version: null,
      renderer: null,
      vendor: null,
      programs: [],
    };
    try { record.version = gl.getParameter(gl.VERSION); } catch (error) { /* ignore */ }
    try { record.renderer = gl.getParameter(gl.RENDERER); } catch (error) { /* ignore */ }
    try { record.vendor = gl.getParameter(gl.VENDOR); } catch (error) { /* ignore */ }
    const programs = (state.programs || []).slice(-24);
    if (state.activeProgram && !programs.includes(state.activeProgram)) programs.push(state.activeProgram);
    record.programs = programs.map((program) => serializeProgram(gl, program));
    return record;
  });

  const videos = Array.from(document.querySelectorAll('video')).map((element, index) => ({
    index,
    src: element.currentSrc || element.src || '',
    poster: element.poster || '',
    width: element.videoWidth || element.width || null,
    height: element.videoHeight || element.height || null,
    duration: Number.isFinite(element.duration) ? element.duration : null,
    readyState: element.readyState,
    paused: element.paused,
    currentTime: element.currentTime,
    sources: Array.from(element.querySelectorAll('source')).map((source) => ({
      src: source.src || '',
      type: source.type || '',
    })),
  }));

  const listeners = (state.listeners || []).slice(0, 1800);
  const candidateMap = new Map();
  for (const listener of listeners) {
    if (!listener.selector) continue;
    if (!['click', 'mousedown', 'pointerdown', 'keydown', 'change', 'input'].includes(listener.type)) continue;
    const current = candidateMap.get(listener.selector) || {
      selector: listener.selector,
      target: listener.target,
      events: [],
    };
    if (!current.events.includes(listener.type)) current.events.push(listener.type);
    candidateMap.set(listener.selector, current);
  }
  const blockedTags = new Set(['a', 'button', 'input', 'select', 'textarea', 'form']);
  const candidates = Array.from(candidateMap.values())
    .filter((candidate) => candidate.target && !blockedTags.has(candidate.target.tag))
    .slice(0, 120)
    .map((candidate) => ({
      selector: candidate.selector,
      tag: candidate.target.tag,
      text: candidate.target.text || '',
      role: candidate.target.role || '',
      events: candidate.events,
      source: 'listener',
    }));

  const semantic = Array.from(document.querySelectorAll('[role="tab"], [role="button"], [aria-expanded], details > summary')).slice(0, 80);
  semantic.forEach((element, index) => {
    if (element.dataset.siteatlasId) return;
    const tag = element.tagName.toLowerCase();
    if (blockedTags.has(tag)) return;
    element.dataset.siteatlasId = 'sa-sem-' + (index + 1);
    candidates.push({
      selector: element.dataset.siteatlasId,
      tag,
      text: String(element.innerText || element.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 160),
      role: element.getAttribute('role') || '',
      events: ['semantic'],
      source: 'semantic',
    });
  });

  return {
    listeners,
    listenerCount: listeners.length,
    canvasInfo,
    webgl,
    videos,
    candidates: candidates.slice(0, 160),
    summary: {
      listenerCount: listeners.length,
      canvasCount: canvasInfo.length,
      webglCount: webgl.length,
      webglProgramCount: webgl.reduce((total, item) => total + (item.programs ? item.programs.length : 0), 0),
      videoCount: videos.length,
      widgetCandidateCount: Math.min(candidates.length, 160),
    },
  };
}
"""


def install_instrumentation(page: Any) -> None:
    """Install the runtime instrumentation before navigating to a page."""

    page.add_init_script(INIT_SCRIPT)


def collect_dom(page: Any) -> dict:
    """Return the DOM, metadata, links, media and accessibility summary."""

    return page.evaluate(DOM_EVALUATION)


def collect_probe_state(page: Any) -> dict:
    """Return serializable listener, WebGL, video and widget state."""

    return page.evaluate(PROBE_EVALUATION)


def _safe_screenshot(locator: Any, path: Path) -> str | None:
    try:
        ensure_dir(path.parent)
        locator.screenshot(path=str(path), timeout=4000)
        return str(path)
    except Exception:
        return None


def capture_runtime(page: Any, directory: Path, options: CrawlOptions) -> dict:
    """Capture runtime state and media screenshots into *directory*.

    This function only reads page state. It can optionally click safe widget
    candidates, but blocks every non-GET request while doing so.
    """

    ensure_dir(directory)
    probe = collect_probe_state(page)
    captured: dict[str, Any] = {
        "listeners": probe.get("listeners", []),
        "listener_count": probe.get("listenerCount", 0),
        "canvas_info": probe.get("canvasInfo", []),
        "canvas_screenshots": [],
        "webgl": probe.get("webgl", []),
        "videos": probe.get("videos", []),
        "video_screenshots": [],
        "widget_candidates": probe.get("candidates", []),
        "interactions": [],
        "blocked_methods": [],
    }

    canvas_count = min(page.locator("canvas").count(), 60)
    for index in range(canvas_count):
        locator = page.locator("canvas").nth(index)
        if not locator.is_visible():
            continue
        frames = []
        for frame_index in range(max(1, min(options.canvas_frames, 8))):
            if frame_index:
                page.wait_for_timeout(250)
            frame_path = directory / "canvas" / f"canvas-{index:02d}-frame-{frame_index:02d}.png"
            saved = _safe_screenshot(locator, frame_path)
            if saved:
                frames.append(str(frame_path))
        if frames:
            captured["canvas_screenshots"].append({
                "index": index,
                "type": captured["canvas_info"][index].get("type") if index < len(captured["canvas_info"]) else None,
                "frames": frames,
            })

    video_count = min(page.locator("video").count(), 24)
    for index in range(video_count):
        locator = page.locator("video").nth(index)
        if not locator.is_visible():
            continue
        video_path = directory / "video" / f"video-{index:02d}.png"
        saved = _safe_screenshot(locator, video_path)
        if saved:
            captured["video_screenshots"].append({"index": index, "screenshot": str(video_path)})

    if options.interact:
        captured["interactions"], captured["blocked_methods"] = _interact(page, directory, options, captured)

    captured["summary"] = {
        "listener_count": captured["listener_count"],
        "canvas_count": len(captured["canvas_info"]),
        "webgl_count": len(captured["webgl"]),
        "webgl_program_count": sum(len(item.get("programs", [])) for item in captured["webgl"]),
        "video_count": len(captured["videos"]),
        "canvas_screenshot_count": len(captured["canvas_screenshots"]),
        "video_screenshot_count": len(captured["video_screenshots"]),
        "widget_candidate_count": len(captured["widget_candidates"]),
        "interaction_count": len(captured["interactions"]),
        "blocked_method_count": len(captured["blocked_methods"]),
    }
    return captured


def _interact(page: Any, directory: Path, options: CrawlOptions, probe: dict) -> tuple[list[dict], list[str]]:
    """Click a bounded set of safe widget candidates.

    Links, buttons, form fields and submit controls are never clicked. Every
    non-GET request is aborted while this helper runs. The page's original URL
    is restored if a click navigates.
    """

    candidates = probe.get("widget_candidates", [])
    interactions: list[dict] = []
    blocked: list[str] = []

    def route_handler(route: Any) -> None:
        method = route.request.method.upper()
        if method not in {"GET", "HEAD", "OPTIONS"}:
            blocked.append(f"{method} {route.request.url}")
            route.abort()
        else:
            route.continue_()

    page.route("**/*", route_handler)
    try:
        for index, candidate in enumerate(candidates[: max(0, options.interact_limit)]):
            selector = candidate.get("selector")
            if not selector:
                continue
            locator = page.locator(f'[data-siteatlas-id="{selector}"]')
            try:
                if locator.count() != 1 or not locator.is_visible() or not locator.is_enabled():
                    continue
                url_before = page.url
                text_before = trim_text(page.locator("body").inner_text(timeout=3000), 12000)
                length_before = len(text_before)
                record = {
                    "index": index,
                    "selector": selector,
                    "tag": candidate.get("tag"),
                    "text": candidate.get("text"),
                    "events": candidate.get("events", []),
                    "source": candidate.get("source"),
                    "url_before": url_before,
                    "ok": False,
                }
                locator.click(timeout=2500)
                page.wait_for_timeout(350)
                text_after = trim_text(page.locator("body").inner_text(timeout=3000), 12000)
                record["text_length_before"] = length_before
                record["text_length_after"] = len(text_after)
                record["text_changed"] = text_before != text_after
                record["url_after"] = page.url
                record["navigated"] = page.url != url_before
                record["ok"] = True
                screenshot = directory / "interactions" / f"interaction-{index:02d}.png"
                try:
                    ensure_dir(screenshot.parent)
                    page.screenshot(path=str(screenshot), full_page=False)
                    record["screenshot"] = str(screenshot)
                except Exception:
                    pass
                interactions.append(record)
                if page.url != url_before:
                    try:
                        page.go_back(wait_until="domcontentloaded", timeout=8000)
                    except Exception:
                        break
            except Exception as exc:
                interactions.append({
                    "index": index,
                    "selector": selector,
                    "tag": candidate.get("tag"),
                    "text": candidate.get("text"),
                    "events": candidate.get("events", []),
                    "ok": False,
                    "error": f"{type(exc).__name__}: {exc}",
                })
    finally:
        try:
            page.unroute("**/*", route_handler)
        except Exception:
            pass
    return interactions, blocked


def probe_summary(probe: dict) -> dict:
    """Return the compact runtime summary for reports."""

    return probe.get("summary", {})
