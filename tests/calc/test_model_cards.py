"""模型規格卡輸入表檢查。計算器目前不收文字值，也沒有 vendor／level 維度，故直接用 csv 模組讀。"""
import csv
import os

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = os.path.join(REPO, "data", "inputs", "model_cards.csv")
TAGS = {"Verified", "Interested-party", "Analogy", "Assumed", "Derived", "Decision"}
COLS = ["name", "vendor", "level", "value", "unit", "tag", "low", "high",
        "source", "date", "note_zh"]


def rows():
    with open(PATH, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        assert rd.fieldnames == COLS
        return list(rd)


def test_readable_and_nonempty():
    assert len(rows()) > 100


def test_every_vendor_level_has_card_model():
    have = {(r["vendor"], r["level"]) for r in rows() if r["name"] == "card_model" and r["value"]}
    for v in ("OpenAI", "Anthropic", "Google"):
        for lv in ("L1", "L2", "L3", "L4"):
            assert (v, lv) in have, (v, lv)


def test_tags_allowed_and_range_present():
    for r in rows():
        assert r["tag"] in TAGS, r
        if r["tag"] in ("Analogy", "Assumed"):
            assert r["low"] and r["high"], r


def test_no_duplicates_and_numeric_values():
    seen = set()
    text_names = {"card_model", "card_model_alt", "release_date", "release_date_alt"}
    for r in rows():
        k = (r["name"], r["vendor"], r["level"])
        assert k not in seen, k
        seen.add(k)
        if r["value"] and r["name"] not in text_names:
            float(r["value"])
        for c in ("low", "high"):
            if r[c]:
                float(r[c])
        if not r["value"]:
            assert r["note_zh"], k
