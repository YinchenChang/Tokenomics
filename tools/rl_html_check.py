"""核對強化學習算力頁（v2）上的每個數字都能在結果檔或輸入表找到（依頁面顯示的位數比對）。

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

PAGE = os.path.join(REPO, "docs", "reports", "20261212_強化學習算力_rollout對trainer_v2.html")
EVID_DIR = os.path.join(REPO, "docs", "evidence", "20261212_RL算力補證")
EVID = os.path.join(EVID_DIR, "v2頁_證據摘錄.csv")
NUM_RE = r"(?<![A-Za-z_])[−-]?\d[\d,]*\.?\d*(?:e-?\d+)?"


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
    for p in (glob.glob(os.path.join(REPO, "data", "results", "rl_*.csv")) + glob.glob(os.path.join(REPO, "data", "inputs", "*.csv"))
              + glob.glob(os.path.join(REPO, "data", "cases", "rl_*.csv"))):
        with open(p, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                for k in ("value", "low", "high", "base", "osl_needed_or_cap", "input_value"):
                    add(r.get(k))
    for mod in ("rl_compute", "rl_validate", "rl_validate_step", "rl_engine_check", "rl_inputs"):
        m = load(mod, REPO)
        v = m.compute()
        for n, cells in v.items():
            for x in cells.values():
                add(x)
    for tok in evidence_numbers()[0]:
        add(tok.replace(",", ""))
    return xs


def evidence_numbers():
    """證據摘錄 CSV（頁面第 2 節）的每個數字，必須逐字出現在它標明的證據筆記裡。回傳（全部數字, 對不到的數字）。"""
    allx, miss = [], []
    with open(EVID, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            md = open(os.path.join(EVID_DIR, r["file"]), encoding="utf-8").read()
            for fld in ("number", "basis"):
                for tok in re.findall(NUM_RE, r[fld]):
                    tok = tok.rstrip(".,")
                    allx.append(tok)
                    if tok not in md:
                        miss.append((r["id"], tok))
    return allx, miss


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
    toks = re.findall(NUM_RE, body)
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
    checks += v2_checks(f)
    bad = 0
    for lab, s_ in checks:
        ok = s_ in text
        bad += not ok
        print(f"  {'OK ' if ok else '缺 '}{lab}：{s_}")
    print(f"重點數字 {len(checks)} 項，缺 {bad} 項")
    _, miss = evidence_numbers()
    print(f"證據摘錄的數字對證據筆記：對不到 {len(miss)} 個 {miss}")
    banned = [w_ for w_ in ("全範圍", "P5-V", "P1-V", "PR #", "換算係數", "反推係數", "京", "一致指向", "低於公開顆數比的下緣", "受頻寬限制」的方向", "驗證點中間值", "傾向偏高", "可能範圍大致") if w_ in text]
    print(f"不該出現的詞：{banned}")
    return bad + len(miss) + len(banned)


def v2_checks(f):
    """v2 新增的數字：從結果檔取值、照頁面格式化，確認出現在頁面對應的句子裡。"""
    P = {}
    with open(os.path.join(REPO, "data", "results", "rl_3b_proposal.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try:
                P[(r["scenario"], r["tier"], r["gen"], r["name"])] = float(r["value"])
            except ValueError:
                pass
    with open(os.path.join(REPO, "data", "cases", "rl_3b_proposal.csv"), encoding="utf-8") as fh:
        K = {r["scenario"]: r for r in csv.DictReader(fh)}
    X = {}
    with open(os.path.join(REPO, "data", "results", "rl_page_v2_extra.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            X[(r["case"], r["gen"], r["tier"], r["name"])] = r["value"]
    ST = {}
    with open(os.path.join(REPO, "data", "results", "rl_validate_step.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            ST[(r["name"], r["rls"])] = r["value"]
    VA = {}
    with open(os.path.join(REPO, "data", "results", "rl_validate.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            VA[(r["name"], r["rlv"])] = r["value"]
    VI = {}
    with open(os.path.join(REPO, "data", "inputs", "rl_validate.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            VI[(r["name"], r["rlv"])] = float(r["value"])
    NE = {}
    with open(os.path.join(REPO, "data", "results", "rl_validate_step_need.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            NE[(r["rls"], r["target"])] = float(r["osl_needed_or_cap"])

    def p(sc, g="VR200"):
        return P[(sc, "Astra", g, "ratio_occ")]
    F = {}
    with open(os.path.join(REPO, "data", "results", "rl_page_v2_fix.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            F[(r["scenario"], r["gen"], r["tier"], r["name"])] = float(r["value"])

    def fv(sc):
        return F[(sc, "VR200", "Astra", "ratio_occ")]
    conc = [fv(f"conc_wait_{m}_{e}") for m in ("geomean", "median") for e in ("low", "base", "high")]
    alls = [fv("wait_olmo3_h100adj"), p("roll_r_mid"), fv("wait_geomean"), fv("wait_median")] + conc
    lo_all, hi_all = min(alls), max(alls)
    SS = {}
    with open(os.path.join(REPO, "data", "results", "rl_validate_step_sens.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["metric"] == "r_roll_step":
                SS[(r["rls"], r["input"], r["end"])] = float(r["value"]) if r["value"][:1].isdigit() else r["value"]

    def d2(x):
        return f"{x:.2f}"
    out = [
        ("v2 結論列", f"現行中心 {d2(p('base'))}，可能偏低　｜　補證後各種取法的中心值都高於現行中心，落在 {d2(lo_all)}–{d2(hi_all)}（這是幾種取法並列，不是統計區間或外框；補證建議本身的區間是 {d2(p('roll_r_high'))}–{d2(p('roll_r_low'))}；未扣重複的上緣 {d2(p('conc_8_r_mid'))}）　｜　公開案例的顆數比：1 到 5　｜　補證建議尚未採用，等判斷"),
        ("v2 N2", f"區間 {d2(min(conc))}–{d2(max(conc))} 只動 Olmo 同時在飛的步數與統計量；新三列的併發數固定在中心值"),
        ("v2 N2 偏高", "差額中 H100 引擎偏差的部分沒有扣"),
        ("v2 N1 第 4 節", "補證後各種取法的中心值都高於現行中心，落在"),
        ("v2 建議 示意", "扣掉 H100 引擎偏差（示意，不能整個套用）"),
        ("v2 建議 開啟", "要開啟併發上限才成立"),
        ("v2 結論措辭 M2", f"現有驗證點傾向顯示現行中心 {d2(p('base'))} 可能偏低，但還不能確定，也不能確定低多少"),
        ("v2 第三種成因 M2", "或驗證點的回應長度假設偏短"),
        ("v2 M3 同在 H100", f"同在 H100 上，模型的現行中心是 {d2(p('base', 'H100'))}，若採用補證建議則是 {d2(p('roll_r_mid', 'H100'))}，都在 1 到 5 之內"),
        ("v2 M1 中位數", f"取五列中位數 {d2(F[('wait_median', '', '', 'r_used')])} 時占用比 {d2(fv('wait_median'))}"),
        ("v2 M1 幾何平均列", f"等待 1 − {f(F[('wait_geomean', '', '', 'r_used')])}{d2(fv('wait_geomean'))}"),
        ("v2 M4 一致值", f"{d2(fv('conc_wait_geomean_base'))}（{d2(min(conc))}–{d2(max(conc))}）"),
        ("v2 M7 示意", f"扣掉時約 {d2(fv('wait_olmo3_h100adj'))}（示意，FP8 點不能直接套到 BF16 rollout）"),
        ("v2 S2 RollArt 環境", f"預測÷實際 {d2(F[('rollart_env', '', '', 'r_roll_step')])}"),
        ("v2 S3 INTELLECT-3 FP8", f"改 FP8（Assumed，BF16 或 FP8）時 {SS[('intellect3', 'rs_infer_bpp', 'low')]:.3f}"),
        ("v2 S3 RollArt FP8", f"改 FP8（Assumed，BF16 或 FP8）時 {SS[('rollart8b', 'rs_infer_bpp', 'low')]:.3f}"),
        ("v2 待判斷1", f"乙 {d2(p('roll_r_mid'))}（{d2(p('roll_r_high'))}–{d2(p('roll_r_low'))}）；H100 {d2(p('base', 'H100'))} → {d2(p('roll_r_mid', 'H100'))}、GB300 {d2(p('base', 'GB300'))} → {d2(p('roll_r_mid', 'GB300'))}"),
        ("v2 待判斷3", f"乙中心 {d2(p('step_2272'))}；步長 {f(float(K['step_430']['value']))} 秒時 {d2(p('step_430'))}、{f(float(K['step_12000']['value']))} 秒時 {d2(p('step_12000'))}"),
        ("v2 待判斷4", f"乙 {d2(p('conc_8'))}；丙 {d2(p('conc_8_r_mid'))}"),
        ("v2 舉例不是外框 16.3", f"tok 為 {f(float(X[('effstep_isl_max', 'VR200', 'Astra', 'ratio_occ')]))}。"),
        ("v2 舉例不是外框", "舉例，不是外框"),
        ("v2 並列最敏感", "並列最敏感"),
        ("v2 記帳規則", "全算 rollout 占用"),
    ]
    for k in ("intellect3", "llamarl405", "rollart8b"):
        out.append((f"v2 總表 {k} rollout", f"{d2(float(ST[('r_roll_step', k)]))}"))
        out.append((f"v2 總表 {k} trainer", f"{d2(float(ST[('r_tr_step', k)]))}"))
        out.append((f"v2 總表 {k} 全忙長度", f"須平均輸出約 {f(NE[(k, 'r_roll_step')])} tok"))
    for k in ("olmo3_32b", "olmo31_32b"):
        occ = float(VA[("pred_trainer_eff_gpuh", k)]) / (VI[("rv_gpus_trainer", k)] * float(VA[("hours", k)]))
        out.append((f"v2 總表 {k} trainer 占用基準", f"{d2(occ)}（對 learner × 忙碌比例"))
    out.append(("v2 總表 R1-Zero 合計", f"合計 {d2(float(VA[('r_total', 'r1zero')]))}"))
    return [x for x in out if x[1]]


if __name__ == "__main__":
    main()
    sys.exit(1 if key_numbers() else 0)
