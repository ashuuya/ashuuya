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
    assert g.fmt_date("2026-11-10T12:00:00+00:00") == "10 ноя 2026"
    assert g.esc("<a&b>") == "&lt;a&amp;b&gt;"
    assert g.lf_text({"#text": " x "}) == "x"
    assert g.lf_list({"x": {"y": {"name": "one"}}}, "x", "y") == [{"name": "one"}]
    print("ok")


if __name__ == "__main__":
    main()
