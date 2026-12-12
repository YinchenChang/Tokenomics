"""核對各晶片產出頁 v2 上的每個數字都能在結果檔、輸入表或計算器重算值找到（依頁面顯示的位數比對），並檢查連結與用詞。

數字池：data/results 下 perf*、calib*、chip、rl_nonnv 以外的相關結果檔、data/inputs 全部 CSV 的 value／low／high、
perf、perf_nonnv（含 low／base／high 情境）、calib_bench、calib_vp 重算的全部值與凍結基線 v22.6 的 perf；
每個值另加 ×100（百分比）與 ÷10^10（百萬 token → 萬兆 token）；再加兩兩相除、相乘，與改值前後的變動百分比。
找不到的數字列出，交人工判讀（多半是章節號、年份、等級說明裡的固定字）。
用法：python3 tools/stage1_html_check.py（找不到 0、重點數字缺 0、連結壞 0、禁用詞 0 時回傳 0）
"""
import bisect
import csv
import glob
import html
import os
import re
import sys
from collections import Counter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from calc import load  # noqa: E402
from tools import stage1_html  # noqa: E402

PAGE = stage1_html.OUT
NUM_RE = r"(?<![A-Za-z_\d])[−-]?\d[\d,]*\.?\d*(?:e-?\d+)?"
JING = stage1_html.JING_PER_MTOK
BANNED = ("換算係數", "反推係數", "係數", "京", "_ru", "事先寫定", "樣本外驗證點", "實測每顆吞吐")


def pool():
    xs = set()

    def add(v):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return
        for y in (x, x * 100, x / JING):
            xs.add(y)
    files = (glob.glob(os.path.join(REPO, "data", "results", "perf*.csv")) + glob.glob(os.path.join(REPO, "data", "results", "calib*.csv"))
             + glob.glob(os.path.join(REPO, "data", "inputs", "*.csv")))
    for p in files:
        with open(p, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                for k in ("value", "low", "high", "value_current"):
                    add(r.get(k))
    for mod in ("perf", "perf_nonnv", "calib_bench", "calib_vp"):
        m = load(mod, REPO)
        for case in m.CASES:
            for cells in m.compute(overrides=m.case_overrides(case)[0]).values():
                for x in cells.values():
                    add(x)
    bm = load("perf", REPO, inputs_dir=os.path.join(REPO, "tests", "calc", "baseline_v22_6"))
    for cells in bm.compute().values():
        for x in cells.values():
            add(x)
    with open(os.path.join(REPO, "data", "results", "perf_nonnv_eta8.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try:
                add((float(r["value_current"]) / float(r["value"]) - 1))
            except (TypeError, ValueError, ZeroDivisionError):
                pass
    return xs


def parse(tok):
    t = tok.replace(",", "").replace("−", "-")
    dec = len(t.split(".")[1]) if "." in t else 0
    return float(t), 0.5 * 10 ** (-dec)


def near(arr, x, tol):
    k = bisect.bisect_left(arr, x - tol * 1.000001)
    return k < len(arr) and arr[k] <= x + tol * 1.000001


def anchors_ok(text):
    bad = []
    for page, anc in set(re.findall(r"href='([^'#]+)#([^']+)'", text)):
        p = os.path.join(os.path.dirname(PAGE), page)
        if not os.path.exists(p) or (f"id='{anc}'" not in open(p, encoding="utf-8").read()):
            bad.append(f"{page}#{anc}")
    return bad


def key_numbers(text):
    """改值的重點數字：從結果檔取值、照頁面格式化，確認出現在頁面上。"""
    E = {}
    with open(os.path.join(REPO, "data", "results", "perf_nonnv_eta8.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            E[(r["case"], r["name"], r["key"], r["tier"])] = (r["value"], r["value_current"])

    def j(v):
        return stage1_html.jing(float(v)) if v[0].isdigit() else stage1_html.jing(v)
    checks = []
    for k, lab in (("Trn3", "Trainium3"), ("Trn2", "Trainium2")):
        for t, tl in stage1_html.TIERS:
            m, lo, hi = E[("base", "nx_tok_gw_year_mid", k, t)], E[("low", "nx_tok_gw_year_lo", k, t)], E[("high", "nx_tok_gw_year_hi", k, t)]
            for i in (0, 1):
                if m[i][0].isdigit():
                    checks.append((f"{lab} {tl} {'改值前' if i == 0 else '現行'}", f"{j(m[i])}（{j(lo[i])}–{j(hi[i])}）"))
                else:
                    checks.append((f"{lab} {tl} {'改值前' if i == 0 else '現行'}", f"{j(m[i])}（上緣 {j(hi[i])}）"))
    f8 = float(E[("", "eta8_factor", "", "")][0])
    checks.append(("倍數", f"{f8:.3f}"))
    nx = load("perf_nonnv", REPO)
    v = nx.compute()
    checks.append(("吞吐比", f"{v['eta8_meas_ratio'][()]:.3f}"))
    checks.append(("8 位元吞吐", f"{v['eta8_tps_fp8'][()]:,.0f}"))
    p = load("perf", REPO).compute()
    for t, tl in stage1_html.TIERS:
        checks.append((f"Rubin Ultra {tl}", f"{stage1_html.jing(p['tok_gw_year_ru'][(t,)])}（無獨立區間）"))
    bad = 0
    for lab, s_ in checks:
        ok = s_ in text
        bad += not ok
        if not ok:
            print(f"  缺 {lab}：{s_}")
    print(f"重點數字 {len(checks)} 項，缺 {bad} 項")
    return bad


def main():
    raw = open(PAGE, encoding="utf-8").read()
    body = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<style>.*?</style>", " ", raw, flags=re.S)))
    arr = sorted(pool())
    base = [x for x in arr if 10 ** -3 < abs(x) < 10 ** 4]
    toks = [t.rstrip(".,") for t in re.findall(NUM_RE, body)]
    direct, pair, bad = 0, 0, []
    for tok in toks:
        x, tol = parse(tok)
        if x == 0 or near(arr, x, tol):
            direct += 1
            continue
        if any(near(arr, x * a, abs(tol * a)) or near(arr, x / a, abs(tol / a)) for a in base):
            pair += 1
        else:
            bad.append(tok)
    print(f"頁面數字 {len(toks)} 個：直接對到 {direct}、兩數相除或相乘對到 {pair}、找不到 {len(bad)}")
    for t, n in Counter(bad).most_common():
        print(f"  {t} ×{n}")
    kb = key_numbers(body)
    ab = anchors_ok(raw)
    print(f"連結壞掉 {len(ab)} 個 {ab}")
    bw = [w for w in BANNED if w in body]
    print(f"不該出現的詞：{bw}")
    return len(bad) + kb + len(ab) + len(bw)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
