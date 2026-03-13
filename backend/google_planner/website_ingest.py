import re
from collections import deque
from urllib.parse import urljoin, urlparse, urlunparse
import xml.etree.ElementTree as ET

import requests
from bs4 import BeautifulSoup


DEFAULT_MAX_PAGES = 6
DEFAULT_MAX_DEPTH = 2
DEFAULT_TIMEOUT_SECONDS = 12
MAX_PAGE_TEXT_CHARS = 10000
PRIORITY_PATH_TERMS = (
    "service",
    "services",
    "program",
    "programs",
    "treatment",
    "pricing",
    "price",
    "about",
    "contact",
    "faq",
    "condition",
    "conditions",
    "plans",
)
FALLBACK_PATHS = (
    "/about",
    "/services",
    "/programs",
    "/plans",
    "/pricing",
    "/faq",
    "/contact",
)
ECOMMERCE_PATH_TERMS = (
    "shop",
    "products",
    "product",
    "collections",
    "collection",
    "category",
    "categories",
    "store",
    "item",
    "items",
)
MAX_SITEMAP_FILES = 6
MAX_SITEMAP_URLS = 200


def _normalize_url(url: str) -> str:
    cleaned = (url or "").strip()
    if not cleaned:
        return ""
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    return cleaned


def _canonicalize_url(url: str) -> str:
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    path = re.sub(r"/{2,}", "/", path)
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def _same_domain(url: str, root_domain: str) -> bool:
    return urlparse(url).netloc == root_domain


def _extract_page_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for node in soup(["script", "style", "noscript"]):
        node.decompose()

    parts: list[str] = []
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    if title:
        parts.append(f"Title: {title}")

    main_container = soup.find("main") or soup.find("article")
    source = main_container if main_container else soup

    for tag in source.find_all(["h1", "h2", "h3", "p", "li"]):
        text = tag.get_text(" ", strip=True)
        if text:
            parts.append(text)

    merged = "\n".join(parts)
    return merged[:MAX_PAGE_TEXT_CHARS]


def _score_link(url: str, anchor_text: str) -> int:
    parsed = urlparse(url)
    path = parsed.path.lower()
    text = (anchor_text or "").lower()
    score = 0

    for term in PRIORITY_PATH_TERMS:
        if term in path:
            score += 6
        if term in text:
            score += 3

    for term in ECOMMERCE_PATH_TERMS:
        if term in path:
            score += 5
        if term in text:
            score += 2

    if parsed.query:
        score -= 2
    if "#" in url:
        score -= 1
    score -= min(path.count("/"), 6)
    return score


def _discover_candidate_links(base_url: str, html: str, root_domain: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    scored: list[tuple[int, str]] = []
    seen = set()

    for anchor in soup.find_all("a", href=True):
        absolute = _canonicalize_url(urljoin(base_url, anchor["href"]).split("#")[0])
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https"):
            continue
        if not _same_domain(absolute, root_domain):
            continue
        if absolute in seen:
            continue
        seen.add(absolute)
        anchor_text = anchor.get_text(" ", strip=True)
        scored.append((_score_link(absolute, anchor_text), absolute))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [url for _, url in scored]


def _fallback_links(root_url: str) -> list[str]:
    candidates: list[str] = []
    for path in FALLBACK_PATHS:
        candidates.append(_canonicalize_url(urljoin(root_url, path)))
    return candidates


def _parse_xml_locs(xml_text: str) -> tuple[list[str], list[str]]:
    sitemap_urls: list[str] = []
    page_urls: list[str] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return sitemap_urls, page_urls

    root_tag = root.tag.lower()
    if root_tag.endswith("sitemapindex"):
        for node in root.iter():
            if node.tag.lower().endswith("loc") and node.text:
                sitemap_urls.append(node.text.strip())
    elif root_tag.endswith("urlset"):
        for node in root.iter():
            if node.tag.lower().endswith("loc") and node.text:
                page_urls.append(node.text.strip())
    return sitemap_urls, page_urls


def _fetch_sitemap_urls(session: requests.Session, root_url: str) -> list[str]:
    root_domain = urlparse(root_url).netloc
    sitemap_queue: deque[str] = deque([_canonicalize_url(urljoin(root_url, "/sitemap.xml"))])
    seen_sitemaps = set()
    discovered_pages: list[str] = []
    discovered_set = set()

    while sitemap_queue and len(seen_sitemaps) < MAX_SITEMAP_FILES and len(discovered_pages) < MAX_SITEMAP_URLS:
        sitemap_url = sitemap_queue.popleft()
        if sitemap_url in seen_sitemaps:
            continue
        seen_sitemaps.add(sitemap_url)
        try:
            response = session.get(sitemap_url, timeout=DEFAULT_TIMEOUT_SECONDS)
            response.raise_for_status()
        except Exception:
            continue

        child_sitemaps, page_urls = _parse_xml_locs(response.text)
        for child in child_sitemaps:
            normalized = _canonicalize_url(child)
            if _same_domain(normalized, root_domain) and normalized not in seen_sitemaps:
                sitemap_queue.append(normalized)

        for page in page_urls:
            normalized = _canonicalize_url(page)
            parsed = urlparse(normalized)
            if parsed.scheme not in ("http", "https"):
                continue
            if not _same_domain(normalized, root_domain):
                continue
            if normalized in discovered_set:
                continue
            discovered_set.add(normalized)
            discovered_pages.append(normalized)
            if len(discovered_pages) >= MAX_SITEMAP_URLS:
                break

    return discovered_pages


def fetch_website_context(
    website_url: str,
    max_pages: int = DEFAULT_MAX_PAGES,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> list[dict[str, str]]:
    root_url = _canonicalize_url(_normalize_url(website_url))
    if not root_url:
        return []

    root_domain = urlparse(root_url).netloc
    pages: list[dict[str, str]] = []
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Safari/537.36"
            )
        }
    )

    queue: deque[tuple[str, int]] = deque([(root_url, 0)])
    visited = set()
    queued = {root_url}
    sitemap_seed_urls = _fetch_sitemap_urls(session, root_url)

    while queue and len(pages) < max_pages:
        current_url, depth = queue.popleft()
        if current_url in visited:
            continue
        visited.add(current_url)

        try:
            response = session.get(current_url, timeout=DEFAULT_TIMEOUT_SECONDS)
            response.raise_for_status()
        except Exception:
            continue

        html = response.text
        page_text = _extract_page_text(html)
        if page_text:
            pages.append({"url": current_url, "text": page_text})

        if depth >= max_depth:
            continue

        candidates = _discover_candidate_links(current_url, html, root_domain)
        if depth == 0:
            sitemap_ranked = sorted(
                sitemap_seed_urls,
                key=lambda candidate_url: _score_link(candidate_url, ""),
                reverse=True,
            )
            candidates = sitemap_ranked + candidates
            existing = set(candidates)
            for fallback in _fallback_links(root_url):
                if fallback not in existing:
                    candidates.append(fallback)
        for link in candidates:
            if link not in visited and link not in queued:
                queued.add(link)
                queue.append((link, depth + 1))

    return pages
