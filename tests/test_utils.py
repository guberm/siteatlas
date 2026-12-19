from siteatlas.utils import (
    is_asset_url,
    normalize_url,
    parse_viewport,
    same_origin,
    slugify_url,
)


def test_normalize_url_strips_fragment_and_sorts_query():
    value = normalize_url("HTTPS://Example.COM:443/path?b=2&a=1#section")
    assert value == "https://example.com/path?a=1&b=2"


def test_normalize_url_rejects_non_http_schemes():
    assert normalize_url("mailto:user@example.com") is None
    assert normalize_url("javascript:alert(1)") is None
    assert normalize_url("file:///etc/passwd") is None


def test_asset_detection_and_origin():
    assert is_asset_url("https://example.com/styles.css")
    assert is_asset_url("https://example.com/image.webp?size=large")
    assert not is_asset_url("https://example.com/about")
    assert same_origin("https://example.com/a", "https://example.com/b")
    assert not same_origin("https://example.com/a", "https://cdn.example.com/b")


def test_slug_is_stable_and_parse_viewport():
    first = slugify_url("https://example.com/docs/start")
    second = slugify_url("https://example.com/docs/start")
    assert first == second
    assert first.startswith("docs-start-")
    viewport = parse_viewport("mobile=390x844")
    assert (viewport.name, viewport.width, viewport.height) == ("mobile", 390, 844)
