"""核對段 3A 頁面上的每個數字都能在結果檔或輸入表找到（依頁面顯示的位數比對）。

數字池：data/results/rl_*.csv、data/inputs 下所有 CSV 的 value／low／high、四個 rl 模組重算的全部值（含 ×100 的百分比），
以及這些值兩兩相除、相乘（頁面上的比值與乘積，例如 160 ÷ 64）。比對不到的數字列出，交人工判讀（多半是章節號、年份、標籤）。
用法：python3 tools/rl_html_check.py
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

PAGE = os.path.join(REPO, "docs", "reports", "20261212_強化學習算力_rollout對trainer_v1.html")


def pool():
    xs = set()

    def add(v):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return
        xs.add(x)
        xs.add(x * 100)
        xs.add(x / 10 ** 15)
    for p in glob.glob(os.path.join(REPO, "data", "results", "rl_*.csv")) + glob.glob(os.path.join(REPO, "data", "inputs", "*.csv")):
        with open(p, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                for k in ("value", "low", "high", "base"):
                    add(r.get(k))
    for mod in ("rl_compute", "rl_validate", "rl_engine_check", "rl_inputs"):
        m = load(mod, REPO)
        v = m.compute()
        for n, cells in v.items():
            for x in cells.values():
                add(x)
    return xs


def parse(tok):
    t = tok.replace(",", "").replace("−", "-")
    if "e" in t:
        a, b = t.split("e")
        dec = len(a.split(".")[1]) if "." in a else 0
        return float(t), 0.5 * 10 ** (int(b) - dec)
    dec = len(t.split(".")[1]) if "." in t else 0
    return float(t), 0.5 * 10 ** (-dec)


def near(arr, x, tol):
    k = bisect.bisect_left(arr, x - tol * 1.000001)
    return k < len(arr) and arr[k] <= x + tol * 1.000001


def main():
    text = open(PAGE, encoding="utf-8").read()
    body = re.sub(r"<code>.*?</code>", " ", text, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    body = html.unescape(body)
    arr = sorted(pool())
    base = [x for x in arr if 10 ** -4 < abs(x) < 10 ** 7]
    toks = re.findall(r"(?<![A-Za-z_])[−-]?\d[\d,]*\.?\d*(?:e-?\d+)?", body)
    direct, pair, bad, pairs = 0, 0, [], []
    for tok in toks:
        tok = tok.rstrip(".,")
        x, tol = parse(tok)
        if x == 0 or near(arr, x, tol):
            direct += 1
            continue
        ok = False
        for a in base:   # 兩兩相除或相乘：b＝x×a 或 b＝x÷a
            if near(arr, x * a, abs(tol * a)) or near(arr, x / a, abs(tol / a)):
                ok = True
                break
        if ok:
            pair += 1
            pairs.append(tok)
        else:
            bad.append(tok)
    print(f"頁面數字 {len(toks)} 個：直接對到結果檔或輸入 {direct}、兩數相除或相乘對到 {pair}、找不到 {len(bad)}")
    print("  兩數相除或相乘：", "、".join(pairs))
    for t, n in Counter(bad).most_common():
        print(f"  {t} ×{n}")


def key_numbers():
    """段 3A 修正新增或改寫的數字：逐一從結果檔取值、照頁面格式化，確認出現在頁面上對應的句子裡。"""
    sys.path.insert(0, os.path.join(REPO, "tools"))
    from rl_report_html import f  # noqa: E402
    text = html.unescape(re.sub(r"<[^>]+>", "", open(PAGE, encoding="utf-8").read()))
    C = {}
    with open(os.path.join(REPO, "data", "results", "rl_compute_cases.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            C[(r["case"], r["gen"], r["tier"], r["name"])] = r["value"]
    V = {}
    with open(os.path.join(REPO, "data", "results", "rl_validate_cases.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            V[(r["case"], r["rlv"], r["name"])] = r["value"]
    S = {}
    with open(os.path.join(REPO, "data", "results", "rl_compute_sens.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["gen"] == "VR200" and r["tier"] == "Astra" and r["name"] == "ratio_occ":
                S[(r["input"], r["end"])] = float(r["value"])

    def cv(case, n="ratio_occ"):
        return float(C[(case, "VR200", "Astra", n)])
    checks = [
        ("A1 同精度縮放", f"→ 占用比 {f(cv('ixcal_sameprec'))}。"),
        ("A1 不乘 0.75", f"占用比為 {f(cv('vr200_nomult'))}，再依實測縮放為 {f(cv('vr200_nomult_ixcal'))}"),
        ("A1 精度不同僅參考", f"若硬用，占用比為 {f(cv('ixcal_otherprec_ref'))}"),
        ("A2 Olmo trainer", f"→ 占用比 {f(cv('olmo3_trainer_eff'))}。"),
        ("A2 保留世代倍數", f"→ {cv('olmo3_trainer_eff_genmult'):#.3g}。"),
        ("A3 步長", f"允許步長 {f(S[('step_s', 'high')])}–{f(S[('step_s', 'low')])}"),
        ("A3 全範圍低", f"→ {f(cv('effosl_isl_min'))}；"),
        ("A3 全範圍高", f"→ {f(cv('effstep_max'))}。"),
        ("A3 只動效率", f"只動效率時 {f(cv('eff_min'))}–{f(cv('eff_max'))}"),
        ("建議1 V1 rollout", f"→ {f(float(V[('eta_abs_fp8', 'olmo3_32b', 'r_roll')]))}"),
        ("建議1 合計", f"→ {f(float(V[('eta_abs_fp8', 'olmo3_32b', 'r_total')]))}"),
        ("建議1 每顆算力比", f"→ {f(float(V[('eta_abs_fp8', 'olmo3_32b', 'f_speed_model')]))}"),
        ("建議1 有效比", f"→ {f(float(V[('eta_abs_fp8', 'olmo3_32b', 'pred_ratio_eff')]))}"),
        ("建議3 時間倍數", f"模型的 {f(cv('must_target', 'need_roll_time_mult'))} 倍"),
        ("建議3 步長", f"短於約 {f(cv('must_target', 'need_step_s'))} 秒"),
    ]
    bad = 0
    for lab, s_ in checks:
        ok = s_ in text
        bad += not ok
        print(f"  {'OK ' if ok else '缺 '}{lab}：{s_}")
    print(f"重點數字 {len(checks)} 項，缺 {bad} 項")
    return bad


if __name__ == "__main__":
    main()
    sys.exit(1 if key_numbers() else 0)
