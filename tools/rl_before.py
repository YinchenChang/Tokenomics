"""強化學習占用比「改值前」的狀態（改值 2026-12-12：強化學習占用比一致做法）。

讀 data/cases/rl_before_consistent.csv（要覆寫的 rl_compute 名稱；mode set＝改成該值、name＝取同一模組另一個名稱的值），
回傳 Model.compute(overrides) 用的覆寫表。用途：v2 頁的補證取法（tools/rl_3b_proposal.py、tools/rl_page_v2_fix.py）
是相對改值前的基準算的，改值後仍要能重算出同樣的數字；v3 頁的對照表也用它列出改值前的值。不寫任何輸入檔。
"""
import csv
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE = os.path.join(REPO, "data", "cases", "rl_before_consistent.csv")


def rows():
    with open(CASE, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def overrides(rc):
    """rc：已 load 的 rl_compute 模組。先以 master 算一次取 name 模式要的值。"""
    v = rc.compute()
    ov = {}
    for r in rows():
        n = r["name"]
        if r["mode"] == "set":
            x = float(r["value"])
        elif r["mode"] == "name":
            x = v[r["value"]][()]
        else:
            raise ValueError(r["mode"])
        ov[n] = {k: x for k in v[n]}
    return ov


def merged(*ovs):
    out = {}
    for o in ovs:
        for n, cells in o.items():
            out.setdefault(n, {}).update(cells)
    return out
