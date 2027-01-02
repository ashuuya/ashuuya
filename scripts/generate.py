#!/usr/bin/env python3
"""Generate the Shikimori and Libre.fm profile cards (stdlib only)."""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from xml.sax.saxutils import escape as _escape

VERSION = "0.2.11"

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

UA = f"ashuuya-profile-cards/{VERSION} (+https://github.com/ashuuya/ashuuya)"
TZ = timezone.utc
UPDATE_MINUTE_UTC = 0
SHIKIMORI_UPDATE_MINUTE_UTC = 17
SHIKIMORI_UPDATE_HOURS_UTC = (2, 4, 6, 8, 10, 12, 14)
LIBREFM_UPDATE_HOURS_UTC = tuple(range(24))

SHIKI_BASE = os.environ.get("SHIKI_BASE", "https://shikimori.rip").rstrip("/")
SHIKI_ID = 101969
LIBREFM_API = "https://libre.fm/2.0/"
LIBREFM_USER = "ashuuya"
ITUNES_API = "https://itunes.apple.com/search"

DEFAULT_TITLE_LANG = "romaji"
FAV_ANIME_LIMIT = 12
FAV_MANGA_LIMIT = 8
FAV_RANOBO_LIMIT = 8
FAV_VN_LIMIT = 12
RECENT_LIMIT = 6
TOP_LIMIT = 5

BG = "#0d1117"
PANEL = "#161b22"
BORDER = "#30363d"
TEXT = "#e6edf3"
MUTED = "#8b949e"
SHIKI_ACCENT = "#f778ba"
LIBRE_ACCENT = "#f0883e"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Ubuntu, sans-serif"

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
ANIME_STATUS = {"completed": "Completed", "watching": "Watching", "rewatching": "Rewatching"}
MANGA_STATUS = {"completed": "Completed", "watching": "Reading", "rewatching": "Re-reading"}
ANIME_WATCHED = {"completed"}
MANGA_READING = {"watching", "rewatching"}


def esc(value: object) -> str:
    return _escape("" if value is None else str(value))


def trunc(value: object, limit: int) -> str:
    text = " ".join(("" if value is None else str(value)).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def normalize_title_lang(value: str | None) -> str:
    value = (value or DEFAULT_TITLE_LANG).strip().lower()
    if value in ("ru", "russian", "rus"):
        return "ru"
    if value in ("romaji", "en", "english"):
        return "romaji"
    raise ValueError(f"TITLE_LANG must be romaji or ru, got: {value!r}")


def title_lang() -> str:
    return normalize_title_lang(os.environ.get("TITLE_LANG", DEFAULT_TITLE_LANG))


def title_fields(item: dict, lang: str) -> tuple[str, str]:
    name = (item.get("name") or "").strip()
    russian = (item.get("russian") or "").strip()
    if lang == "ru":
        primary = russian or name or "Untitled"
        secondary = name if russian and name and name != russian else ""
    else:
        primary = name or russian or "Untitled"
        secondary = ""
    return primary, secondary


def avg_score(scores: dict | list | None) -> tuple[float | None, int]:
    if isinstance(scores, list):
        pairs = [(item.get("name"), item.get("value")) for item in scores if isinstance(item, dict)]
    else:
        pairs = list((scores or {}).items())
    total = 0
    count = 0
    for key, value in pairs:
        if str(key).isdigit() and str(value).isdigit():
            total += int(key) * int(value)
            count += int(value)
    if not count:
        return None, 0
    return round(total / count, 1), count


def status_counts(raw: dict | list | None) -> dict:
    if isinstance(raw, list):
        return {str(item.get("name")): int(item.get("size") or 0) for item in raw if isinstance(item, dict)}
    return raw or {}


def fmt_date(value: str) -> str:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(TZ)
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}"


def fmt_datetime(value: str) -> str:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(TZ)
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}, {dt.hour:02d}:{dt.minute:02d} UTC"


def next_update(now: datetime, hours: tuple[int, ...], minute: int = UPDATE_MINUTE_UTC) -> datetime:
    now = now.astimezone(TZ)
    candidate = now.replace(minute=minute, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(hours=1)
    while candidate.hour not in hours:
        candidate += timedelta(hours=1)
    return candidate


def fmt_ago(uts: int | str | None, nowplaying: bool = False) -> str:
    if nowplaying:
        return "now"
    if not uts:
        return ""
    diff = max(0, int(time.time()) - int(uts))
    if diff < 60:
        return "just now"
    if diff < 3600:
        return f"{diff // 60} min ago"
    if diff < 86400:
        return f"{diff // 3600} hr ago"
    if diff < 86400 * 7:
        days = diff // 86400
        return f"{days} day ago" if days == 1 else f"{days} days ago"
    dt = datetime.fromtimestamp(int(uts), TZ)
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}"


def plays_label(count: int) -> str:
    return f"{count} play" if count == 1 else f"{count} plays"


def fetch(url: str, *, retries: int = 3, delay: float = 2.0, timeout: float = 30) -> bytes:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as exc:
            last = exc
            if attempt + 1 < retries:
                time.sleep(delay * (attempt + 1))
    assert last is not None
    raise last


def get_json(url: str, *, retries: int = 4, delay: float = 2.0, timeout: float = 30):
    last: Exception | None = None
    for attempt in range(retries):
        try:
            return json.loads(fetch(url, retries=1, timeout=timeout).decode("utf-8"))
        except Exception as exc:
            last = exc
            if attempt + 1 < retries:
                time.sleep(delay * (attempt + 1))
    assert last is not None
    raise last


def image_uri(url: str | None, cache: dict[str, str | None]) -> str | None:
    if not url:
        return None
    if url in cache:
        return cache[url]
    uri = None
    try:
        raw = fetch(url, retries=2, delay=1.0, timeout=20)
        mime = None
        if raw.startswith(b"\xff\xd8"):
            mime = "image/jpeg"
        elif raw.startswith(b"\x89PNG"):
            mime = "image/png"
        elif raw.startswith(b"GIF8"):
            mime = "image/gif"
        elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            mime = "image/webp"
        if mime and len(raw) <= 500_000:
            uri = f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")
    except Exception:
        pass
    cache[url] = uri
    return uri


def cover(
    uid: str,
    uri: str | None,
    x: float,
    y: float,
    w: float,
    h: float,
    defs: list[str],
    *,
    rx: float = 6,
    label: str = "?",
) -> str:
    defs.append(f'<clipPath id="{uid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>')
    if uri:
        return (
            f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" '
            f'clip-path="url(#{uid})" xlink:href="{uri}"/>'
        )
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="#21262d" stroke="{BORDER}"/>'
        f'<text x="{x + w / 2:.1f}" y="{y + h / 2 + 5:.1f}" text-anchor="middle" font-size="16" '
        f'fill="{MUTED}">{esc(label)}</text>'
    )


def text(
    x: float,
    y: float,
    value: object,
    *,
    size: int = 12,
    fill: str = TEXT,
    weight: str = "400",
    anchor: str = "start",
) -> str:
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
        f'text-anchor="{anchor}">{esc(value)}</text>'
    )


def svg_doc(width: int, height: int, title: str, defs: list[str], body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{esc(title)}"><title>{esc(title)}</title>'
        f'<style>text{{font-family:{FONT};}}</style>'
        f'<defs>{"".join(defs)}</defs>'
        f'<rect width="{width}" height="{height}" rx="14" fill="{BG}" stroke="{BORDER}"/>'
        f"{body}</svg>\n"
    )


def shiki_url(url: str | None) -> str | None:
    if not url:
        return None
    return url if url.startswith(("http://", "https://")) else SHIKI_BASE + url


def shiki_user_image(user: dict) -> str | None:
    image = user.get("image")
    if isinstance(image, dict):
        return shiki_url(image.get("x160") or image.get("x148") or image.get("x64") or next(iter(image.values()), None))
    if isinstance(image, str):
        return shiki_url(image)
    return None


def shiki_item_image(item: dict) -> str | None:
    image = item.get("image")
    if isinstance(image, dict):
        return shiki_url(image.get("x96") or image.get("preview") or image.get("original") or image.get("x48"))
    if isinstance(image, str):
        if "missing" in image:
            return None
        return shiki_url(image)
    return None


def latest_rate(rates: list, target_type: str, statuses: set[str] | None = None) -> dict | None:
    best = None
    best_dt = None
    for rate in rates or []:
        if str(rate.get("target_type") or "").lower() != target_type.lower():
            continue
        if statuses is not None and rate.get("status") not in statuses:
            continue
        if not rate.get("target_id") or not rate.get("updated_at"):
            continue
        try:
            dt = datetime.fromisoformat(rate["updated_at"].replace("Z", "+00:00"))
        except ValueError:
            continue
        if best_dt is None or dt > best_dt:
            best, best_dt = rate, dt
    return best


def shikimori_rates(target_type: str, statuses: tuple[str, ...]) -> list:
    rows: list = []
    for status in statuses:
        query = urllib.parse.urlencode(
            {"user_id": SHIKI_ID, "target_type": target_type, "status": status}
        )
        payload = get_json(f"{SHIKI_BASE}/api/v2/user_rates?{query}")
        if isinstance(payload, list):
            rows.extend(payload)
        elif isinstance(payload, dict):
            rows.extend(payload.get("user_rates") or payload.get("items") or [])
    return rows


def shikimori_detail(target_type: str, target_id: int | str, cache: dict[tuple[str, int], dict]) -> dict:
    key = (target_type, int(target_id))
    if key not in cache:
        path = "animes" if target_type == "Anime" else "mangas"
        cache[key] = get_json(f"{SHIKI_BASE}/api/{path}/{int(target_id)}")
    return cache[key]


class _VNFavoritesParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[dict] = []
        self._item: dict | None = None
        self._capture: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag == "article":
            if "c-visual_novel" in classes and self._item is None:
                match = re.search(r"entry-(\d+)", " ".join(classes)) or re.search(r"(\d+)", attrs.get("id") or "")
                self._item = {
                    "id": int(match.group(1)) if match else None,
                    "name_en": "",
                    "name_ru": "",
                    "data_title": "",
                    "image": None,
                    "url": None,
                }
            return
        if self._item is None:
            return
        if attrs.get("data-title") and not self._item["data_title"]:
            self._item["data_title"] = attrs["data-title"].strip()
        if tag == "img":
            src = attrs.get("src") or ""
            if src and not src.startswith("data:") and "missing" not in src and not self._item["image"]:
                self._item["image"] = src
        elif tag == "div":
            href = attrs.get("data-href") or ""
            if href.startswith("/visual_novels/") and not self._item["url"]:
                self._item["url"] = href
        elif tag == "a":
            href = attrs.get("href") or ""
            if href.startswith("/visual_novels/") and not self._item["url"]:
                self._item["url"] = href
            if "title" in classes and attrs.get("title") and not self._item["data_title"]:
                self._item["data_title"] = attrs["title"].strip()
        elif tag == "span":
            if "name-en" in classes:
                self._capture, self._buf = "name_en", []
            elif "name-ru" in classes:
                self._capture, self._buf = "name_ru", []

    def handle_data(self, data: str) -> None:
        if self._item is not None and self._capture:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._item is None:
            return
        if tag == "span" and self._capture:
            value = " ".join("".join(self._buf).split())
            if value:
                self._item[self._capture] = value
            self._capture, self._buf = None, []
        elif tag == "article":
            item = self._item
            self._item, self._capture, self._buf = None, None, []
            self.items.append(item)


def parse_vn_favourites(page: str) -> list[dict]:
    parser = _VNFavoritesParser()
    parser.feed(page)
    parser.close()
    out: list[dict] = []
    seen: set[int] = set()
    for item in parser.items:
        if item["id"] in seen:
            continue
        seen.add(item["id"])
        name = item["name_en"] or item["data_title"] or item["name_ru"] or "Untitled"
        out.append(
            {
                "id": item["id"],
                "name": name,
                "russian": item["name_ru"],
                "image": shiki_url(item["image"]),
                "url": shiki_url(item["url"]),
            }
        )
    return out


def shikimori_vn_favourites(nickname: str) -> list[dict]:
    page = fetch(f"{SHIKI_BASE}/{urllib.parse.quote(nickname)}/favorites").decode("utf-8", "replace")
    return parse_vn_favourites(page)


def shikimori_data() -> dict:
    base = f"{SHIKI_BASE}/api/users/{SHIKI_ID}"
    user = get_json(base)
    favourites = get_json(base + "/favourites")
    favourites["visual_novels"] = shikimori_vn_favourites(user.get("nickname") or "")
    return {
        "user": user,
        "favourites": favourites,
        "anime_rates": shikimori_rates("Anime", ("completed",)),
        "manga_rates": shikimori_rates("Manga", ("watching", "rewatching")),
    }


def render_shikimori(data: dict) -> str:
    user = data["user"]
    lang = title_lang()
    stats = user.get("stats") or {}
    statuses = stats.get("statuses") or {}
    anime_stats = status_counts(statuses.get("anime"))
    manga_stats = status_counts(statuses.get("manga"))
    favs = data["favourites"] or {}
    cache: dict[str, str | None] = {}
    detail_cache: dict[tuple[str, int], dict] = {}
    defs: list[str] = []
    parts: list[str] = []

    width, height = 880, 872
    parts.append(cover("sh-avatar", image_uri(shiki_user_image(user), cache), 28, 24, 56, 56, defs, rx=28, label="Λ"))
    parts.append(text(100, 47, "shikimori.rip", size=22, weight="700"))
    now = datetime.now(TZ)
    updated = fmt_datetime(now.isoformat())
    upcoming = fmt_datetime(
        next_update(now, SHIKIMORI_UPDATE_HOURS_UTC, SHIKIMORI_UPDATE_MINUTE_UTC).isoformat()
    )
    parts.append(text(100, 68, user.get("nickname") or "Shikimori", size=12, fill=MUTED))
    parts.append(text(852, 45, f"updated {updated}", size=11, fill=MUTED, anchor="end"))
    parts.append(text(852, 61, f"next ~ {upcoming}", size=11, fill=MUTED, anchor="end"))

    def stat_box(x: int, title: str, counters: dict, scores: dict, labels: list[tuple[str, str]]) -> None:
        parts.append(f'<rect x="{x}" y="96" width="404" height="100" rx="10" fill="{PANEL}" stroke="{BORDER}"/>')
        parts.append(text(x + 16, 120, title, size=14, weight="700"))
        avg, _ = avg_score(scores)
        if avg is not None:
            parts.append(text(x + 404 - 16, 120, f"★ {avg:.1f}", size=12, fill=MUTED, anchor="end"))
        col_w = (404 - 32) / 5
        for i, (key, label) in enumerate(labels):
            cx = x + 16 + col_w * i + col_w / 2
            parts.append(text(cx, 151, counters.get(key, 0), size=17, weight="700", anchor="middle"))
            parts.append(text(cx, 171, label, size=10, fill=MUTED, anchor="middle"))

    stat_box(
        28,
        "Anime",
        anime_stats,
        (stats.get("scores") or {}).get("anime") or {},
        [
            ("planned", "Planned"),
            ("watching", "Watching"),
            ("completed", "Completed"),
            ("on_hold", "On hold"),
            ("dropped", "Dropped"),
        ],
    )
    stat_box(
        448,
        "Manga/Ranobe",
        manga_stats,
        (stats.get("scores") or {}).get("manga") or {},
        [
            ("planned", "Planned"),
            ("watching", "Reading"),
            ("completed", "Completed"),
            ("on_hold", "On hold"),
            ("dropped", "Dropped"),
        ],
    )

    def last_card(x: int, label_text: str, rate: dict | None, target_type: str, is_manga: bool) -> None:
        parts.append(f'<rect x="{x}" y="214" width="404" height="116" rx="10" fill="{PANEL}" stroke="{BORDER}"/>')
        if not rate:
            parts.append(text(x + 16, 238, label_text, size=11, fill=SHIKI_ACCENT))
            parts.append(text(x + 16, 276, "No data", size=14, fill=MUTED))
            return
        item = shikimori_detail(target_type, rate["target_id"], detail_cache)
        uri = image_uri(shiki_item_image(item), cache)
        parts.append(cover(f"sh-last-{target_type.lower()}", uri, x + 12, 227, 60, 90, defs, label="A" if not is_manga else "M"))
        primary, secondary = title_fields(item, lang)
        parts.append(text(x + 88, 246, label_text, size=11, fill=SHIKI_ACCENT))
        parts.append(text(x + 88, 272, trunc(primary, 34), size=14, weight="700"))
        if secondary:
            parts.append(text(x + 88, 292, trunc(secondary, 42), size=11, fill=MUTED))
            meta_y = 314
        else:
            meta_y = 294
        status_map = MANGA_STATUS if is_manga else ANIME_STATUS
        status_text = status_map.get(rate.get("status") or "", rate.get("status") or "")
        units: list[str] = []
        if is_manga:
            chapters = rate.get("chapters")
            total_chapters = item.get("chapters")
            if chapters:
                if total_chapters and str(total_chapters) != str(chapters):
                    units.append(f"{chapters} / {total_chapters} ch.")
                else:
                    units.append(f"{chapters} ch.")
            volumes = rate.get("volumes")
            total_volumes = item.get("volumes")
            if volumes:
                if total_volumes and str(total_volumes) != str(volumes):
                    units.append(f"{volumes} / {total_volumes} vol.")
                else:
                    units.append(f"{volumes} vol.")
        else:
            watched = rate.get("episodes")
            total_episodes = item.get("episodes")
            if watched is not None and total_episodes:
                units.append(f"{watched} / {total_episodes} ep.")
            elif watched:
                units.append(f"{watched} ep.")
            elif total_episodes:
                units.append(f"{total_episodes} ep.")
        meta = " · ".join([status_text] + units + [fmt_date(rate["updated_at"])])
        parts.append(text(x + 88, meta_y, meta, size=11))

    last_card(28, "Last watched", latest_rate(data["anime_rates"], "Anime", ANIME_WATCHED), "Anime", False)
    last_card(448, "Last read", latest_rate(data["manga_rates"], "Manga", MANGA_READING), "Manga", True)

    parts.append(text(28, 358, "Favourites", size=13, weight="700"))

    def fav_row(
        label: str,
        items: list,
        target_type: str,
        y_label: int,
        y_covers: int,
        limit: int,
        prefix: str,
        resolve_detail: bool = True,
    ) -> None:
        parts.append(text(28, y_label, label, size=12, fill=MUTED, weight="700"))
        items = (items or [])[:limit]
        if not items:
            parts.append(text(28, y_covers + 20, "No favourites yet", size=12, fill=MUTED))
            return
        n = len(items)
        w = 60.0
        gap = min(16.0, (824 - n * w) / (n - 1)) if n > 1 else 0.0
        if gap < 6:
            w = max(24.0, (824 - 6 * (n - 1)) / n)
            gap = 6.0
        h = round(w * 1.4)
        for i, entry in enumerate(items):
            item = entry
            if resolve_detail:
                try:
                    detail = shikimori_detail(target_type, entry["id"], detail_cache)
                    item = {**entry, **{k: v for k, v in detail.items() if v not in (None, "")}}
                except Exception:
                    pass
            title, _ = title_fields(item, lang)
            x = 28 + i * (w + gap)
            uri = image_uri(shiki_item_image(item), cache)
            body = cover(f"{prefix}-{i}", uri, round(x, 1), y_covers, round(w, 1), h, defs, label=title[:1] or "?")
            parts.append(f"<g><title>{esc(title)}</title>{body}</g>")

    fav_row("Anime", favs.get("animes") or [], "Anime", 382, 392, FAV_ANIME_LIMIT, "sh-fav-a")
    fav_row("Manga", favs.get("mangas") or [], "Manga", 504, 514, FAV_MANGA_LIMIT, "sh-fav-m")
    fav_row("Ranobe", favs.get("ranobe") or [], "Manga", 626, 636, FAV_RANOBO_LIMIT, "sh-fav-r")
    fav_row("Visual novels", favs.get("visual_novels") or [], "Manga", 748, 758, FAV_VN_LIMIT, "sh-fav-v", resolve_detail=False)

    return svg_doc(width, height, "Shikimori card", defs, "".join(parts))


def librefm_call(method: str, **params):
    query = urllib.parse.urlencode({"method": method, "user": LIBREFM_USER, "format": "json", **params})
    payload = get_json(f"{LIBREFM_API}?{query}", retries=5, delay=3.0)
    time.sleep(1.5)
    return payload


def librefm_data() -> dict:
    return {
        "recent": librefm_call("user.getrecenttracks", limit=RECENT_LIMIT),
        "artists": librefm_call("user.gettopartists", period="1month", limit=TOP_LIMIT),
        "tracks": librefm_call("user.gettoptracks", period="1month", limit=TOP_LIMIT),
        "info": librefm_call("user.getinfo"),
    }


def lf_text(value: object) -> str:
    if isinstance(value, dict):
        value = value.get("#text")
    return str(value).strip() if value else ""


def lf_list(payload: dict, outer: str, inner: str) -> list:
    node = payload.get(outer) or {}
    items = node.get(inner) if isinstance(node, dict) else None
    if isinstance(items, dict):
        return [items]
    return items if isinstance(items, list) else []


def recent_items(payload: dict) -> list[dict]:
    out = []
    for track in lf_list(payload, "recenttracks", "track")[:RECENT_LIMIT]:
        attr = track.get("@attr") or {}
        date = track.get("date") or {}
        out.append(
            {
                "title": track.get("name") or "",
                "artist": lf_text(track.get("artist")),
                "now": str(attr.get("nowplaying", "")).lower() == "true",
                "uts": date.get("uts") if isinstance(date, dict) else None,
            }
        )
    return out


def top_artists(payload: dict) -> list[dict]:
    out = []
    for artist in lf_list(payload, "topartists", "artist")[:TOP_LIMIT]:
        try:
            plays = int(artist.get("playcount") or 0)
        except (TypeError, ValueError):
            plays = 0
        out.append({"name": artist.get("name") or "", "plays": plays})
    return out


def top_tracks(payload: dict) -> list[dict]:
    out = []
    for track in lf_list(payload, "toptracks", "track")[:TOP_LIMIT]:
        try:
            plays = int(track.get("playcount") or 0)
        except (TypeError, ValueError):
            plays = 0
        out.append({"title": track.get("name") or "", "artist": lf_text(track.get("artist")), "plays": plays})
    return out


def librefm_user(payload: dict) -> dict:
    info = payload.get("user") if isinstance(payload.get("user"), dict) else payload
    image = None
    images = info.get("image")
    if isinstance(images, list):
        by_size = {entry.get("size"): entry.get("#text") for entry in images if isinstance(entry, dict)}
        image = by_size.get("large") or by_size.get("medium") or by_size.get("extralarge") or by_size.get("small")
    elif isinstance(images, str):
        image = images
    return {"playcount": info.get("playcount"), "image": image or None}


def itunes_cover(term: str, cache: dict[str, str | None]) -> str | None:
    key = " ".join((term or "").lower().split())
    if not key:
        return None
    if key in cache:
        return cache[key]
    query = urllib.parse.urlencode({"term": key, "entity": "song", "limit": 1, "media": "music"})
    url = None
    try:
        data = get_json(f"{ITUNES_API}?{query}", retries=2, delay=1.0, timeout=15)
        results = data.get("results") or []
        if results:
            art = results[0].get("artworkUrl100") or results[0].get("artworkUrl60")
            if art:
                url = re.sub(r"\d+x\d+bb", "200x200bb", art)
    except Exception:
        pass
    cache[key] = url
    time.sleep(0.3)
    return url


def render_librefm(data: dict) -> str:
    recents = recent_items(data["recent"])
    artists = top_artists(data["artists"])
    tracks = top_tracks(data["tracks"])
    info = librefm_user(data["info"])
    cache: dict[str, str | None] = {}
    defs: list[str] = []
    parts: list[str] = []

    width, height = 880, 604
    parts.append(cover("lf-avatar", image_uri(info["image"], cache), 28, 24, 48, 48, defs, rx=24, label="L"))
    parts.append(text(88, 45, "libre.fm", size=22, weight="700"))
    subtitle = LIBREFM_USER
    if info["playcount"]:
        playcount = str(info["playcount"])
        subtitle += f" · {playcount} scrobble" if playcount == "1" else f" · {playcount} scrobbles"
    parts.append(text(88, 66, subtitle, size=12, fill=MUTED))
    now = datetime.now(TZ)
    updated = fmt_datetime(now.isoformat())
    upcoming = fmt_datetime(next_update(now, LIBREFM_UPDATE_HOURS_UTC).isoformat())
    parts.append(text(852, 45, f"updated {updated}", size=11, fill=MUTED, anchor="end"))
    parts.append(text(852, 61, f"next ~ {upcoming}", size=11, fill=MUTED, anchor="end"))

    parts.append(text(28, 108, "Listening recently", size=13, weight="700"))
    if not recents:
        parts.append(text(28, 150, "No plays yet", size=12, fill=MUTED))
    for i in range(RECENT_LIMIT):
        x = 28 + (i % 2) * 420
        y = 122 + (i // 2) * 62
        if i >= len(recents):
            continue
        item = recents[i]
        uri = image_uri(itunes_cover(f"{item['artist']} {item['title']}", cache), cache)
        parts.append(cover(f"lf-recent-{i}", uri, x, y, 44, 44, defs, label="♪"))
        parts.append(text(x + 56, y + 18, trunc(item["title"], 32), size=13, weight="600"))
        parts.append(text(x + 56, y + 36, trunc(item["artist"], 30), size=11, fill=MUTED))
        when = fmt_ago(item["uts"], item["now"])
        if when:
            parts.append(text(x + 404, y + 36, when, size=10, fill=MUTED, anchor="end"))

    parts.append(text(28, 328, "Top artists · month", size=13, weight="700"))
    if not artists:
        parts.append(text(28, 366, "No data", size=12, fill=MUTED))
    for i, artist in enumerate(artists[:TOP_LIMIT]):
        y = 342 + i * 48
        parts.append(text(28, y + 22, str(i + 1), size=11, fill=MUTED))
        upper = image_uri(itunes_cover(artist["name"], cache), cache)
        parts.append(cover(f"lf-artist-{i}", upper, 48, y, 36, 36, defs, label=artist["name"][:1] or "♪"))
        parts.append(text(94, y + 22, trunc(artist["name"], 32), size=12, weight="600"))
        parts.append(text(432, y + 22, plays_label(artist["plays"]), size=10, fill=MUTED, anchor="end"))

    parts.append(text(448, 328, "Top tracks · month", size=13, weight="700"))
    if not tracks:
        parts.append(text(448, 366, "No data", size=12, fill=MUTED))
    for i, track in enumerate(tracks[:TOP_LIMIT]):
        y = 342 + i * 48
        uri = image_uri(itunes_cover(f"{track['artist']} {track['title']}", cache), cache)
        parts.append(cover(f"lf-track-{i}", uri, 448, y, 36, 36, defs, label="♪"))
        parts.append(text(494, y + 16, trunc(track["title"], 32), size=12, weight="600"))
        parts.append(text(494, y + 32, trunc(track["artist"], 30), size=10, fill=MUTED))
        parts.append(text(852, y + 16, plays_label(track["plays"]), size=10, fill=MUTED, anchor="end"))

    return svg_doc(width, height, "Libre.fm card", defs, "".join(parts))


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(content)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def main() -> None:
    targets = sys.argv[1:] or ["shikimori", "librefm"]
    unknown = set(targets) - {"shikimori", "librefm"}
    if unknown:
        raise SystemExit(f"unknown target(s): {', '.join(sorted(unknown))}")
    written: list[str] = []
    if "shikimori" in targets:
        shiki_svg = render_shikimori(shikimori_data())
        write_atomic(ASSETS / "shikimori.svg", shiki_svg)
        written.append(f"shikimori.svg ({len(shiki_svg)} B)")
    if "librefm" in targets:
        libre_svg = render_librefm(librefm_data())
        write_atomic(ASSETS / "librefm.svg", libre_svg)
        written.append(f"librefm.svg ({len(libre_svg)} B)")
    print(f"profile-cards {VERSION}: wrote {', '.join(written)}")


if __name__ == "__main__":
    main()
