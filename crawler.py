"""
crawler.py — Core download and scraping engine.
Used by main.py; not meant to be run directly.
"""

import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urljoin


FFMPEG = "/opt/homebrew/bin/ffmpeg"
DOWNLOADS_DIR = Path.home() / "Downloads"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,pt-BR;q=0.8",
}


def check_and_install_deps():
    """Auto-install required packages if missing."""
    packages = {
        "yt_dlp": "yt-dlp",
        "requests": "requests",
        "bs4": "beautifulsoup4",
        "questionary": "questionary",
    }
    for module, package in packages.items():
        try:
            __import__(module)
        except ImportError:
            print(f"[setup] Installing {package}...")
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "--user", package],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print(f"[setup] {package} installed.")


def sanitize_name(name: str) -> str:
    """Remove characters invalid in file/directory names."""
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name or "Unknown"


def organize_path(base_dir: str | Path, meta: dict) -> Path:
    """Build output path: base/Series/Season XX/SxxExx - Title.mkv"""
    series = sanitize_name(meta.get("series") or "Unknown Series")
    season = int(meta.get("season") or 1)
    episode = int(meta.get("episode") or 1)
    title = sanitize_name(meta.get("title") or "Episode")

    dest = (
        Path(base_dir)
        / series
        / f"Season {season:02d}"
        / f"S{season:02d}E{episode:02d} - {title}.mkv"
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    return dest


def build_quality_format(quality: str) -> str:
    """Map quality string to yt-dlp format selector."""
    if quality == "1080p":
        return "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best[height<=1080]/best"
    if quality == "720p":
        return "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=720]+bestaudio/best[height<=720]/best"
    return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"


def download_with_ytdlp(url: str, output_dir: str | Path, quality: str = "best", no_subs: bool = False) -> bool:
    """
    Attempt download with yt-dlp.
    Returns True on success, False if site is unsupported.
    """
    fmt = build_quality_format(quality)
    output_template = os.path.join(
        str(output_dir),
        "%(series,playlist_title,uploader)s",
        "Season %(season_number,playlist_index|01)02d",
        "S%(season_number,playlist_index|01)02dE%(episode_number,playlist_index|01)02d - %(episode,title)s.%(ext)s",
    )

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--format", fmt,
        "--merge-output-format", "mkv",
        "--output", output_template,
        "--ffmpeg-location", FFMPEG,
        "--yes-playlist",
        "--no-warnings",
        "--progress",
    ]

    if not no_subs:
        cmd += ["--embed-subs", "--write-subs", "--sub-langs", "all,-live_chat"]

    cmd.append(url)

    print(f"[yt-dlp] Attempting download: {url}")
    result = subprocess.run(cmd)

    if result.returncode == 0:
        return True

    print("[yt-dlp] Download failed or site unsupported. Trying manual fallback...")
    return False


def fetch_html(url: str, referer: str = "") -> tuple[str, str]:
    """Fetch a URL and return (html, final_url). Returns ('', '') on error."""
    import requests
    hdrs = dict(HEADERS)
    if referer:
        hdrs["Referer"] = referer
    try:
        resp = requests.get(url, headers=hdrs, timeout=15)
        resp.raise_for_status()
        return resp.text, resp.url
    except Exception as e:
        print(f"[scraper] Failed to fetch {url}: {e}")
        return "", ""


def extract_stream_from_iframe(src: str, page_url: str) -> str:
    """
    Given an iframe src, try to extract the actual stream URL.
    Handles:
    - ?d=<url>  (proxy pattern like anivideo.net)
    - fetch the iframe page itself and look for m3u8/mp4
    """
    qs = parse_qs(urlparse(src).query)
    if "d" in qs:
        candidate = qs["d"][0]
        if re.search(r"\.(m3u8|mp4|ts)", candidate, re.I):
            return candidate

    html, final_url = fetch_html(src, referer=page_url)
    if not html:
        return ""

    for pat in [
        r'["\']([^"\']+\.m3u8(?:\?[^"\']*)?)["\']',
        r'["\']([^"\']+\.mp4(?:\?[^"\']*)?)["\']',
        r'file\s*:\s*["\']([^"\']+(?:\.m3u8|\.mp4)[^"\']*)["\']',
        r'"hls"\s*:\s*["\']([^"\']+)["\']',
        r'src\s*:\s*["\']([^"\']+(?:m3u8|\.mp4)[^"\']*)["\']',
    ]:
        m = re.search(pat, html, re.I)
        if m:
            candidate = m.group(1)
            if candidate.startswith("//"):
                candidate = "https:" + candidate
            elif candidate.startswith("/"):
                parsed = urlparse(final_url)
                candidate = f"{parsed.scheme}://{parsed.netloc}{candidate}"
            return candidate

    return ""


def scrape_episode_page(ep_url: str, series_url: str) -> dict | None:
    """Fetch an episode page and return a metadata dict with video_url, or None."""
    html, _ = fetch_html(ep_url, referer=series_url)
    if not html:
        return None

    title_m = re.search(r"<title>(.*?)</title>", html, re.I)
    page_title = title_m.group(1).strip() if title_m else ""
    page_title = re.sub(r"\s*[-–|]\s*[^-–|]+$", "", page_title).strip()

    video_url = ""
    iframe_srcs = re.findall(r'<iframe[^>]+src="([^"]+)"', html)
    for src in iframe_srcs:
        if src.startswith("//"):
            src = "https:" + src
        elif src.startswith("/"):
            parsed = urlparse(ep_url)
            src = f"{parsed.scheme}://{parsed.netloc}{src}"

        stream = extract_stream_from_iframe(src, ep_url)
        if stream:
            video_url = stream
            break

    if not video_url:
        for pat in [
            r'["\']([^"\']+\.m3u8(?:\?[^"\']*)?)["\']',
            r'["\']([^"\']+\.mp4(?:\?[^"\']*)?)["\']',
        ]:
            m = re.search(pat, html, re.I)
            if m:
                video_url = m.group(1)
                break

    if not video_url:
        return None

    meta = detect_series_metadata(ep_url, html, page_title)
    meta["video_url"] = video_url
    meta["source_page"] = ep_url
    return meta


def scrape_series_page(url: str) -> list[dict]:
    """Scrape a series page for episode links, then scrape each episode."""
    from bs4 import BeautifulSoup

    html, final_url = fetch_html(url)
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    ep_links: list[str] = []
    seen: set[str] = set()

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("http"):
            href = urljoin(final_url, href)
        if re.search(r"/(video|ep|episode|assistir|watch)/", href, re.I):
            if href not in seen:
                seen.add(href)
                ep_links.append(href)

    if not ep_links:
        return []

    print(f"[scraper] Found {len(ep_links)} episode link(s) on series page.")

    results = []
    for i, ep_url in enumerate(ep_links, 1):
        print(f"[scraper] Scraping episode {i}/{len(ep_links)}: {ep_url}")
        meta = scrape_episode_page(ep_url, url)
        if meta:
            results.append(meta)
        else:
            print(f"[scraper] No stream found for: {ep_url}")

    return results


def scrape_video_links(url: str) -> list[dict]:
    """
    Main scraping entry point.
    Detects series vs single episode page and returns list of metadata dicts.
    """
    from bs4 import BeautifulSoup

    html, final_url = fetch_html(url)
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.find("title")
    page_title = title_tag.get_text(strip=True) if title_tag else ""

    ep_link_count = sum(
        1 for a in soup.find_all("a", href=True)
        if re.search(r"/(video|ep|episode|assistir|watch)/", a["href"], re.I)
    )

    if ep_link_count >= 2:
        print(f"[scraper] Detected series page ({ep_link_count} episode links). Crawling all episodes...")
        return scrape_series_page(url)

    print("[scraper] Treating as single episode page...")
    meta = scrape_episode_page(url, url)
    if meta:
        return [meta]

    found_urls: set[str] = set()
    for tag in soup.find_all(["video", "source"]):
        src = tag.get("src") or tag.get("data-src") or ""
        if src and re.search(r"\.(mp4|m3u8|ts)(\?|$)", src, re.I):
            found_urls.add(src)
    for match in re.finditer(r'(https?://[^\s"\'<>]+\.(?:mp4|m3u8|ts)(?:\?[^\s"\'<>]*)?)', html):
        found_urls.add(match.group(1))

    if not found_urls:
        return []

    base_meta = detect_series_metadata(url, html, page_title)
    return [{**base_meta, "video_url": vu, "source_page": url} for vu in found_urls]


def detect_series_metadata(url: str, html: str, page_title: str) -> dict:
    """Extract series/season/episode/title from URL and page title."""
    combined = f"{url} {page_title}"

    season = 1
    for pat in [
        r"[Ss]eason\s*(\d{1,2})",
        r"[Tt]emporada\s*(\d{1,2})",
        r"\bT(\d{1,2})[Ee]\d",
        r"\bS(\d{1,2})[Ee]\d",
    ]:
        m = re.search(pat, combined)
        if m:
            season = int(m.group(1))
            break

    episode = 1
    for pat in [
        r"[Ee]pis[oó]dio\s*(\d{1,3})",
        r"[Ee]pisode\s*(\d{1,3})",
        r"\bEp\.?\s*(\d{1,3})\b",
        r"\bE(\d{1,3})\b",
    ]:
        m = re.search(pat, combined)
        if m:
            episode = int(m.group(1))
            break

    series = "Unknown Series"
    if page_title:
        clean = re.split(r"\s[-–|]\s", page_title)[0].strip()
        clean = re.sub(r"\s+[Ee]pis[oó]dio\s*\d+.*$", "", clean, flags=re.I).strip()
        clean = re.sub(r"^[Ss]\d{2}[Ee]\d{2}\s*[-–]?\s*", "", clean).strip()
        if clean:
            series = clean

    title = page_title or "Episode"
    m = re.search(r"[Ss]\d{1,2}[Ee]\d{1,3}\s*[-–:]\s*(.+)", page_title)
    if m:
        title = m.group(1).strip()
    elif episode > 1:
        title = f"Episodio {episode:02d}"

    return {
        "series": series,
        "season": season,
        "episode": episode,
        "title": title,
    }


def download_video(video_url: str, dest_path: Path, source_page_url: str) -> bool:
    """Route to yt-dlp (HLS) or ffmpeg (direct mp4/ts)."""
    is_hls = bool(re.search(r"\.m3u8", video_url, re.I))
    if is_hls:
        return _download_hls_ytdlp(video_url, dest_path, source_page_url)
    return _download_direct_ffmpeg(video_url, dest_path, source_page_url)


def _download_hls_ytdlp(video_url: str, dest_path: Path, source_page_url: str) -> bool:
    """Use yt-dlp native HLS downloader (handles non-standard segment extensions like .webp)."""
    out_template = str(dest_path.with_suffix("")) + ".%(ext)s"

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--no-warnings",
        "--merge-output-format", "mkv",
        "--ffmpeg-location", FFMPEG,
        "--add-header", f"Referer:{source_page_url}",
        "--add-header", f"User-Agent:{HEADERS['User-Agent']}",
        "--output", out_template,
        "--no-playlist",
        video_url,
    ]

    print(f"[yt-dlp/hls] Downloading: {video_url}")
    print(f"[yt-dlp/hls] Output: {dest_path}")
    result = subprocess.run(cmd)

    if result.returncode == 0:
        for ext in ["mkv", "mp4", "ts", "webm"]:
            candidate = dest_path.with_suffix(f".{ext}")
            if candidate.exists():
                if candidate != dest_path:
                    candidate.rename(dest_path)
                return True
        if dest_path.exists():
            return True

    return False


def _download_direct_ffmpeg(video_url: str, dest_path: Path, source_page_url: str) -> bool:
    """Use ffmpeg for direct mp4/ts URLs."""
    headers_str = (
        f"Referer: {source_page_url}\r\n"
        f"User-Agent: {HEADERS['User-Agent']}\r\n"
    )

    cmd = [
        FFMPEG,
        "-headers", headers_str,
        "-i", video_url,
        "-c", "copy",
        "-y",
        str(dest_path),
    ]

    print(f"[ffmpeg] Downloading: {video_url}")
    print(f"[ffmpeg] Output: {dest_path}")
    result = subprocess.run(cmd)
    return result.returncode == 0


def run_download(url: str, episode: int | None = None, quality: str = "best") -> bool:
    """
    Full download flow for a given URL.
    Tries yt-dlp first, falls back to manual scraping.
    Returns True if at least one file was downloaded successfully.
    """
    output_dir = DOWNLOADS_DIR

    # Try yt-dlp first
    if download_with_ytdlp(url, output_dir, quality):
        return True

    # Manual scraping fallback
    print("\n[fallback] Starting manual scraping...")
    entries = scrape_video_links(url)

    if not entries:
        print(
            "\n[error] No downloadable video links found.\n"
            "The site may use heavy JavaScript rendering or DRM protection.\n"
            "Tip: grab the direct stream URL from DevTools (Network → m3u8/mp4) and use 'Download via link'."
        )
        return False

    if episode is not None:
        entries = [e for e in entries if int(e.get("episode") or 0) == episode]
        if not entries:
            print(f"[error] Episode {episode} not found.")
            return False

    print(f"\n[fallback] Found {len(entries)} video link(s) to download.")
    any_success = False

    for i, entry in enumerate(entries, 1):
        video_url = entry["video_url"]
        source_page = entry.get("source_page", url)
        dest = organize_path(output_dir, entry)

        if dest.exists():
            print(f"[skip] Already exists: {dest}")
            any_success = True
            continue

        print(f"\n[{i}/{len(entries)}] {entry.get('series', '')} - Ep {entry.get('episode', '?')}")
        ok = download_video(video_url, dest, source_page)
        if ok:
            print(f"[ok] Saved: {dest}")
            any_success = True
        else:
            print(f"[fail] Failed: {video_url}")
            if dest.exists():
                dest.unlink()

    return any_success
