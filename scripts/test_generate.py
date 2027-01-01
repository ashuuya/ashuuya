#!/usr/bin/env python3
import sys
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
    assert g.lf_text({"#text": " x "}) == "x"
    assert g.lf_list({"x": {"y": {"name": "one"}}}, "x", "y") == [{"name": "one"}]
    print("ok")


if __name__ == "__main__":
    main()
