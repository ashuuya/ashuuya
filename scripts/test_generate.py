#!/usr/bin/env python3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate as g  # noqa: E402


def main() -> None:
    assert g.trunc("abcdef", 4) == "abc…"
    assert g.trunc("  a   b  ", 10) == "a b"
    assert g.avg_score({"10": 1, "8": 1}) == (9.0, 2)
    assert g.avg_score([{"name": "10", "value": 1}, {"name": "8", "value": 1}]) == (9.0, 2)
    assert g.avg_score({}) == (None, 0)
    assert g.status_counts([{"name": "planned", "size": 5}]) == {"planned": 5}
    assert g.fmt_date("2026-11-10T12:00:00+00:00") == "10 Nov 2026"
    assert g.fmt_datetime("2026-11-10T12:00:00+00:00") == "10 Nov 2026, 12:00 UTC"
    hourly = g.LIBREFM_UPDATE_HOURS_UTC
    twice = g.SHIKIMORI_UPDATE_HOURS_UTC
    assert g.next_update(datetime(2027, 1, 1, 16, 8, tzinfo=timezone.utc), hourly) == datetime(2027, 1, 1, 17, 0, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 1, 16, 59, 59, tzinfo=timezone.utc), hourly) == datetime(2027, 1, 1, 17, 0, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 1, 17, 0, tzinfo=timezone.utc), hourly) == datetime(2027, 1, 1, 18, 0, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 2, 16, 8, tzinfo=timezone.utc), twice, minute=17) == datetime(2027, 1, 3, 2, 17, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 2, 11, 59, tzinfo=timezone.utc), twice, minute=17) == datetime(2027, 1, 2, 12, 17, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc), twice, minute=17) == datetime(2027, 1, 2, 12, 17, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 2, 12, 17, tzinfo=timezone.utc), twice, minute=17) == datetime(2027, 1, 2, 14, 17, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 2, 14, 17, tzinfo=timezone.utc), twice, minute=17) == datetime(2027, 1, 3, 2, 17, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 2, 1, 59, tzinfo=timezone.utc), twice, minute=17) == datetime(2027, 1, 2, 2, 17, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 2, 2, 17, tzinfo=timezone.utc), twice, minute=g.SHIKIMORI_UPDATE_MINUTE_UTC) == datetime(2027, 1, 2, 4, 17, tzinfo=timezone.utc)
    assert g.next_update(datetime(2027, 1, 1, 23, 30, tzinfo=timezone.utc), hourly) == datetime(2027, 1, 2, 0, 0, tzinfo=timezone.utc)
    assert g.fmt_ago(0, nowplaying=True) == "now"
    assert g.plays_label(1) == "1 play" and g.plays_label(3) == "3 plays"
    assert g.normalize_title_lang("ru") == "ru" and g.normalize_title_lang(None) == "romaji"
    assert g.title_fields({"name": "Steins;Gate", "russian": "Врата Штейна"}, "romaji") == ("Steins;Gate", "")
    assert g.title_fields({"name": "Steins;Gate", "russian": "Врата Штейна"}, "ru") == ("Врата Штейна", "Steins;Gate")
    assert g.title_fields({"name": "Steins;Gate", "russian": ""}, "ru") == ("Steins;Gate", "")
    rates = [
        {"target_type": "Anime", "status": "completed", "target_id": 1, "updated_at": "2026-11-10T00:00:00+03:00"},
        {"target_type": "Anime", "status": "watching", "target_id": 2, "updated_at": "2026-12-20T00:00:00+03:00"},
        {"target_type": "Manga", "status": "completed", "target_id": 3, "updated_at": "2026-12-21T00:00:00+03:00"},
    ]
    assert g.latest_rate(rates, "Anime", {"completed"})["target_id"] == 1
    assert g.latest_rate(rates, "Manga", {"watching"}) is None
    assert g.shiki_item_image({"image": "/uploads/x.webp"}) == "https://shikimori.rip/uploads/x.webp"
    assert g.shiki_item_image({"image": "/assets/globals/missing_x64.jpg"}) is None
    assert g.esc("<a&b>") == "&lt;a&amp;b&gt;"
    vn_html = (
        '<article class="c-column b-catalog_entry c-visual_novel entry-945 ">'
        '<div class="cover" data-href="/visual_novels/945-katawa-shoujo" data-title="Katawa Shoujo">'
        '<img alt="Katawa Shoujo" src="/uploads/poster/837994/image/preview_alt-x.jpeg" /></div></article>'
        '<article class="c-column b-catalog_entry c-visual_novel entry-2002 ">'
        '<div class="cover" data-href="/visual_novels/2002-steins-gate" data-title="STEINS;GATE">'
        '<img alt="Врата Штейна" src="/uploads/poster/785831/image/preview_alt-y.jpeg" /></div>'
        '<a class="title two_lined" href="/visual_novels/2002-steins-gate" title="STEINS;GATE">'
        '<span class="name-en">STEINS;GATE</span><span class="name-ru">Врата Штейна</span></a></article>'
    )
    vn = g.parse_vn_favourites(vn_html)
    assert vn[0]["id"] == 945 and vn[0]["name"] == "Katawa Shoujo" and vn[0]["russian"] == ""
    assert vn[1]["name"] == "STEINS;GATE" and vn[1]["russian"] == "Врата Штейна"
    assert vn[1]["image"] == "https://shikimori.rip/uploads/poster/785831/image/preview_alt-y.jpeg"
    assert vn[1]["url"] == "https://shikimori.rip/visual_novels/2002-steins-gate"
    assert g.parse_vn_favourites("<div></div>") == []
    assert g.lf_text({"#text": " x "}) == "x"
    assert g.lf_list({"x": {"y": {"name": "one"}}}, "x", "y") == [{"name": "one"}]
    print("ok")


if __name__ == "__main__":
    main()
