"""給 Andy 的頁面：docs/reports/20261212_強化學習算力_rollout對trainer_v3.html（v1、v2 移到 docs/reports/_舊版/；v2 是改值前的快照，不再重產）。

v3（2026-12-12 改值後）：結論區改為採用值（一致做法）、改值前與其他取法的對照、限制與「什麼觀察會讓我們再調」；對照數字讀 tools/rl_consistent_cases.py 的結果。

只讀結果表與計算器（rl_compute、rl_validate、rl_engine_check、rl_inputs 與 tools/rl_cases.py 產生的 CSV），不寫任何數值參數。
用法：python3 tools/rl_report_html.py
"""
import csv
import html
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402
sys.path.insert(0, os.path.join(REPO, "tools"))
import rl_before  # noqa: E402

OUT = os.path.join(REPO, "docs", "reports", "20261212_強化學習算力_rollout對trainer_v3.html")
RES = os.path.join(REPO, "data", "results")
TIERS = [("Astra", "一級"), ("Sol", "二級"), ("Terra", "三級"), ("Luna", "四級")]
GENS = ["H100", "GB200", "GB300", "VR200", "RubinUltra"]
NX = [("TPUv7", "TPU v7（粗校準）"), ("Trn3", "Trainium3（借 GB300）"), ("Trn2g", "Trainium2（借 GB300）"), ("Trn2h", "Trainium2（借 H100）")]
SLAB = {"step_s": "允許步長", "osl": "輸出長度", "eta_pair": "解碼效率（與每層延遲成對）", "isl": "輸入長度", "mfu_pre": "預訓練 MFU",
        "wait_sched": "rollout 排程空檔", "rl_trainer_mfu_coef": "RL 係數", "wait_trainer": "trainer 等資料", "ref_fwd": "參考模型前向（有／無）",
        "value_fwd": "價值模型前向（有／無）", "wait_env": "rollout 等環境", "goodput": "有效時間比例", "turns": "回合數",
        "wait_sync": "權重同步", "prefix_shared": "共用開頭比例", "group": "每題樣本數", "tasks": "題數", "epochs": "輪數", "grad_passes": "每次 rollout 的權重更新次數",
        "wait_roll_total": "rollout 等待合計", "conc_cap": "每顆同時軌跡上限"}
VLAB = {"olmo3_32b": "V1 Olmo 3 Think 32B", "olmo31_32b": "V2 Olmo 3.1（延長段）", "r1zero": "V3 DeepSeek R1-Zero"}


def f(x, d=3):
    if isinstance(x, str):
        return html.escape(x)
    if x == 0:
        return "0"
    a = abs(x)
    if a >= 10 ** 5 or a < 10 ** -3:
        return f"{x:.{d}g}".replace("e+0", "e").replace("e+", "e").replace("e-0", "e-")
    if a >= 100:
        return f"{x:,.0f}"
    return f"{x:.{d}g}"


def pct(x, d=3):
    return html.escape(x) if isinstance(x, str) else f"{x * 100:.{d}g}%"


def rng_of(row):
    lw, hg = (row["low"] or "").strip(), (row["high"] or "").strip()
    if not lw and not hg:
        return "不適用（沒有區間）"
    if lw and hg and float(lw) == float(hg):
        return f"不適用（固定值 {f(float(lw))}）"
    return f"{f(float(lw))}–{f(float(hg))}"


def esc(s):
    return html.escape(str(s))


def esc_path(s):
    """跳脫後，把 repo 內的檔案路徑包進 code（路徑裡的日期不是頁面上的數字）。"""
    return re.sub(r"((?:docs|data|tools)/[^\s；，、。）)」]+)", r"<code>\1</code>", esc(s))


def read(name):
    with open(os.path.join(RES, name), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def num(v):
    try:
        return float(v)
    except ValueError:
        return v


def main():
    rc = load("rl_compute", REPO)
    v = rc.compute()
    rv = load("rl_validate", REPO)
    w = rv.compute()
    re_ = load("rl_engine_check", REPO)
    e = re_.compute()
    ri = load("rl_inputs", REPO)
    ri.compute()
    with open(os.path.join(REPO, "data", "inputs", "rl_validate_settings.csv"), encoding="utf-8") as fh:
        judge = {r["name"]: float(r["value"]) for r in csv.DictReader(fh)}
    C = {}
    for r in read("rl_compute_cases.csv"):
        C[(r["case"], r["gen"], r["tier"], r["name"])] = num(r["value"])

    def c(case, g, t, n):
        for k in ((case, g, t, n), (case, "", t, n), (case, g, "", n), (case, "", "", n)):
            if k in C:
                return C[k]
        return "—"
    vs = read("rl_validate_sens.csv")
    vcase = {(r["case"], r["rlv"], r["name"]): num(r["value"]) for r in read("rl_validate_cases.csv")}
    csens = {}
    for r in read("rl_compute_sens.csv"):
        if r["gen"] == "VR200" and r["tier"] == "Astra" and r["name"] == "ratio_occ":
            csens.setdefault(r["input"], {})[r["end"]] = num(r["value"])
    ec = {(r["case"], r["rxp"], r["name"]): num(r["value"]) for r in read("rl_engine_check_cases.csv")}
    nx = {(r["case"], r["chip_x"], r["tier"], r["name"]): num(r["value"]) for r in read("rl_nonnv.csv")}

    def K(m, n, **kw):
        return tuple(kw[d] for d in m.dims_of(n))

    def expr(m, n):
        fm = m.formulas[n]
        src = f"（沿用 {fm['reused_from']}）" if fm["reused_from"] else ""
        return f"<code>{esc(fm['expr'])}</code>{esc(src)}"

    def sens(rlv, name):
        xs = [float(r["value"]) for r in vs if r["rlv"] == rlv and r["name"] == name and r["value"] != "共用 GPU"]
        return f"{f(min(xs))}–{f(max(xs))}" if xs else "—"

    def sens_of(rlv, name, inp, mark=False):
        xs = [float(r["value"]) for r in vs if r["rlv"] == rlv and r["name"] == name and r["input"] == inp]
        return "／".join(f(x) + ("（不可能）" if mark and x > 1 else "") for x in xs) if xs else "—"

    P = []
    a = P.append
    a("<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'><title>強化學習算力：rollout 對 trainer v3</title>"
      "<style>body{font-family:sans-serif;max-width:1150px;margin:2em auto;line-height:1.55;padding:0 1em}"
      "table{border-collapse:collapse;margin:.6em 0 1.2em}td,th{border:1px solid #bbb;padding:3px 7px;font-size:13px;vertical-align:top}"
      "th{background:#f0f0f0}code{font-size:12px;background:#f6f6f6}.n{text-align:right}.box{background:#fff8e6;border:1px solid #e0c070;padding:.6em 1em}"
      ".fix{background:#eef6ff;border:1px solid #9bc;padding:.5em 1em}.big{font-size:17px}small{color:#555}</style></head><body>")
    a("<h1>強化學習算力：rollout 對 trainer（v3：2026-12-12 改值後）</h1>")
    a("<p><small>2026-12-12。v3：Andy 2026-12-12 決定採用 v2 頁列出的「一致做法」，已寫進 rl_inputs、rl_compute（改值工作單 <code>docs/workorders/20261212_改值_強化學習占用比一致做法.md</code>）。v2 頁（改值前）移到 docs/reports/_舊版/。計算模組：rl_inputs、rl_compute、rl_validate、rl_validate_step、rl_engine_check；採用值與對照情境：tools/rl_consistent_cases.py → data/results/rl_consistent_cases.csv；區間：tools/rl_cases.py → data/results/rl_compute_cases.csv。"
      "等級：一級＝Astra、二級＝Sol、三級＝Terra、四級＝Luna。適用「高不確定性預估工作原則」：證據到哪裡判斷到哪裡；追求真理也要追求 CP 值。"
      "<b>效率的分母規則</b>：每個效率都寫明相對哪個精度的峰值、哪顆晶片；比較兩個效率前先換成同一個峰值（或比實體 FLOP/秒）。"
      "trainer 利用率一律是 FP8 口徑（分母＝該晶片 FP8 訓練峰值）；rollout 解碼效率是占「該次 rollout 實際精度的峰值」（Blackwell 起為 NVFP4，H100 為 FP8，BF16 rollout 用 BF16 峰值）。"
      "來源與說明欄裡的 P0-x、P5-x 是本研究在研究端的證據筆記編號（repo 未收錄原檔）；「段 3A」「段 3B」是本研究的工作段落（3A＝v1 頁的建置、3B＝補驗證與補證據）；V1–V8 是驗證點編號（V4、V7 沒有做）。</small></p>")

    # ---- 0. 結論（v3：採用一致做法） ----
    A = ("VR200", "Astra")
    prop = {(r_["scenario"], r_["tier"], r_["gen"], r_["name"]): num(r_["value"]) for r_ in read("rl_3b_proposal.csv")}
    with open(os.path.join(REPO, "data", "cases", "rl_3b_proposal.csv"), encoding="utf-8") as fh:
        pcase = {r_["scenario"]: r_ for r_ in csv.DictReader(fh)}

    def pr(sc, n="ratio_occ", g="VR200", t="Astra"):
        return prop[(sc, t, g, n)]

    def d2(x):
        return f"{x:.2f}"
    rs = load("rl_validate_step", REPO)
    st = rs.compute()
    sneed = {(r_["rls"], r_["target"]): r_ for r_ in read("rl_validate_step_need.csv")}
    ssens = {(r_["rls"], r_["metric"], r_["input"], r_["end"]): (r_["input_value"], num(r_["value"])) for r_ in read("rl_validate_step_sens.csv")}
    xtra = {(r_["case"], r_["gen"], r_["tier"], r_["name"]): num(r_["value"]) for r_ in read("rl_page_v2_extra.csv")}
    CS = {(r_["scenario"], r_["gen"], r_["tier"], r_["name"]): num(r_["value"]) for r_ in read("rl_consistent_cases.csv")}

    def cs(sc, n="ratio_occ", g="VR200", t="Astra"):
        return CS[(sc, g, t, n)]
    base_c = c("base", *A, "ratio_occ")
    assert abs(base_c - cs("master")) <= abs(base_c) * 10 ** -12
    before_c = cs("before")
    assert abs(before_c - pr("base")) <= abs(before_c) * 10 ** -12
    roll_rs = {"olmo3_32b": w["r_roll"][("olmo3_32b",)], "olmo31_32b": w["r_roll"][("olmo31_32b",)]}
    for k_ in ("intellect3", "llamarl405", "rollart8b"):
        roll_rs[k_] = st["r_roll_step"][(k_,)]
    low4 = sorted(roll_rs.values())[:-1]
    r1z = w["r_total"][("r1zero",)]
    wait_now = v["roll_wait"][("Astra",)]
    wait_low_t = v["roll_wait"][("Sol",)]   # r2：二到四級（不開上限）用不加上限推得的等待
    wait_before = cs("before", "roll_wait", "", "Astra")
    wait_mid = float(pcase["roll_r_mid"]["value"])
    with open(os.path.join(REPO, "data", "cases", "rl_page_v2_fix.csv"), encoding="utf-8") as fh:
        fxc = {r_["name"]: r_ for r_ in csv.DictReader(fh)}
    fx = {(r_["scenario"], r_["gen"], r_["tier"], r_["name"]): num(r_["value"]) for r_ in read("rl_page_v2_fix.csv")}
    h100s = fx[("val", "", "", "h100_time_scale")]
    gbs0 = [x for (p_,), x in e["roll_time_scale"].items() if re_.dim_map[("rxp", p_)]["chip"] == "GB300" and e["peak_pf"][(p_,)] == v["peak_pf"][("GB300",)]][0]
    gm_r, md_r = fx[("wait_geomean", "", "", "r_used")], fx[("wait_median", "", "", "r_used")]
    inf_all = [cs(f"inflight_{m_}_{e_}") for m_ in ("geomean", "median") for e_ in ("low", "base", "high")]
    inf_lo, inf_hi = min(inf_all), max(inf_all)
    capr = ri.inputs["rl_conc_cap"]["cells"][("Astra",)]
    with open(os.path.join(REPO, "docs", "evidence", "20261212_RL算力補證", "v2頁_證據摘錄.csv"), encoding="utf-8") as fh:
        fw_row = [r_ for r_ in csv.DictReader(fh) if r_["id"] == "E6"][0]
    fw_tps = float(re.search(r"每顆 ([\d.]+) tok/s", fw_row["number"]).group(1))
    cap_on = {t_: v["conc_cap_on"][(t_,)] for t_, _ in TIERS}
    with open(os.path.join(REPO, "data", "cases", "rl_before_consistent.csv"), encoding="utf-8") as fh:
        cap_off = float([r_ for r_ in csv.DictReader(fh) if r_["name"] == "conc_cap_on"][0]["value"])   # 改值前＝不開
    fs_nocap = rc.compute({"conc_cap_on": {k_: cap_off for k_ in v["conc_cap_on"]}})["f_speed"][("Astra", "VR200")]
    for t_ in ("Sol", "Terra", "Luna"):   # 結論區寫「採用值落在這些取法之間」，這裡確認
        assert cs("r1_lowtier_capwait_nocap", t=t_) < cs("master", t=t_) < min(cs("cap_all_tiers", t=t_), cs("cap_all_tiers_high", t=t_)), t_
    v = rc.compute()
    off_labs = "、".join(lab_ for t_, lab_ in TIERS if cap_on[t_] != 1)
    with open(os.path.join(REPO, "data", "cases", "rl_before_consistent.csv"), encoding="utf-8") as fh:
        bstep = float([r_ for r_ in csv.DictReader(fh) if r_["name"] == "step_s"][0]["value"])
    wr = ri.inputs["rl_wait_roll_total"]["cells"][("Astra",)]
    wr2 = ri.inputs["rl_wait_roll_total"]["cells"][("Sol",)]
    stp = ri.inputs["rl_step_s"]["cells"][()]
    olf = fxc["olmo_inflight"]
    capd = {k_: CS[("derive", "", "", f"r_roll_capped_base[{k_}]")] for k_ in roll_rs}
    olmo_cap_lo = min(CS[("derive", "", "", f"r_roll_capped_{e_}[{k_}]")] for e_ in ("low", "high") for k_ in ("olmo3_32b", "olmo31_32b"))
    olmo_cap_hi = max(CS[("derive", "", "", f"r_roll_capped_{e_}[{k_}]")] for e_ in ("low", "high") for k_ in ("olmo3_32b", "olmo31_32b"))
    gm_cap = CS[("derive", "", "", "r_geomean_base")]
    h_now, h_before = cs("master", g="H100"), cs("before", g="H100")
    L = {lay: (c(f"{lay}_min", *A, "ratio_occ"), c(f"{lay}_max", *A, "ratio_occ")) for lay in ("eff", "effwait", "effwaitstep", "effwaitstepcap")}
    LH = {lay: (c(f"{lay}_min", "H100", "Astra", "ratio_occ"), c(f"{lay}_max", "H100", "Astra", "ratio_occ")) for lay in ("eff", "effwait", "effwaitstepcap")}
    a("<h2>0. 結論先講（一級模型、VR200；rollout ÷ trainer 的占用 GPU 小時比）</h2><div class='box'>")
    a(f"<p class='big'><b>採用值 {d2(base_c)}</b>（rollout 以 VR200 NVFP4 峰值口徑算、trainer 以 VR200 FP8 峰值口徑算）　｜　"
      f"<b>2026-12-12 改值</b>：Andy 決定照 chat 端建議採用「一致做法」；<b>改值前 {d2(before_c)}</b>　｜　"
      f"<b>同在 H100 上 {d2(h_now)}</b>（改值前 {d2(h_before)}；rollout 與 trainer 都是 H100 FP8 峰值口徑）　｜　公開案例的顆數比：1 到 5（多數是 Hopper 世代）</p>")
    a(f"<p><b>區間：完整區間有多寬目前不知道，只能分項列出。</b>一次只動一項（其他維持採用值）："
      f"rollout 等待合計取 {f(float(wr['low']))}／{f(float(wr['high']))} 時 {d2(cs('wait_low'))}–{d2(cs('wait_high'))}；"
      f"每顆同時軌跡上限取 {f(float(capr['high']))}／{f(float(capr['low']))} 條時 {d2(cs('cap_high'))}–{d2(cs('cap_low'))}；"
      f"允許步長取 {f(float(stp['high']))}／{f(float(stp['low']))} 秒時 {d2(cs('step_high'))}–{d2(cs('step_low'))}；"
      f"Olmo 每步同時在跑 {f(float(olf['low']))}–{f(float(olf['high']))} 步與統計量（幾何平均或中位數）{d2(inf_lo)}–{d2(inf_hi)}。"
      f"多項一起取端點（每項各取讓比值最小／最大的一端；<b>舉例，不是外框</b>）：只動效率 {f(L['eff'][0])}–{f(L['eff'][1])}；效率加等待 {f(L['effwait'][0])}–{f(L['effwait'][1])}；"
      f"再加步長 {f(L['effwaitstep'][0])}–{f(L['effwaitstep'][1])}；再加併發上限 {f(L['effwaitstepcap'][0])}–{f(L['effwaitstepcap'][1])}。</p>")
    a("<p class='big'><b>限制（請先讀）</b></p><ul>"
      f"<li><b>{d2(base_c)} 是幾種取法裡邏輯最一致的，不代表最準。</b>它是唯一同時處理等待與併發、且扣掉重複計算的取法，但它依賴的假設最多。</li>"
      f"<li><b>沒有扣掉 H100 批次引擎本身的偏差，可能偏高。</b>第 7 節 H100 FP8 低互動度實測點，模型比實測快 {f(h100s)} 倍（GB300 FP4 點反而慢，{f(gbs0)}）；驗證點的差額裡可能有一部分是這個 H100 特有的誤差，這次整段都當成等待帶到 VR200。</li>"
      "<li><b>驗證點都是 Hopper（H100、H200、H800）上的開放模型（8B–405B），回應長度多數是假設；一級模型在 VR200 上沒有任何 rollout 實測。</b></li>"
      f"<li><b>另一種可能：驗證點的回應長度假設偏短。</b>那樣差額主要是長度造成的，不會帶到 VR200（VR200 用自己的長度輸入），改值前的 {d2(before_c)} 反而接近。現有資料分不開這幾種成因。</li>"
      f"<li>五個驗證點中，INTELLECT-3、LlamaRL、RollArt 的併發數固定在中心值（例如 INTELLECT-3 每步同時在跑 {f(float(rs.inputs['rs_inflight']['cells'][('intellect3',)]['low']))}–{f(float(rs.inputs['rs_inflight']['cells'][('intellect3',)]['high']))} 步沒有取端點），所以上面「Olmo 步數與統計量」的 {d2(inf_lo)}–{d2(inf_hi)} 只是一部分的不確定。</li>"
      f"<li><b>併發上限只對一級開；二到四級沒有直接證據。</b>每顆 {f(capr['_value'])} 條的來源是前緣尺寸的 Kimi K3；{off_labs}沒有對應證據，而且小模型一顆 GPU 能同時放更多條軌跡，所以不開（開關 0，待判斷）。"
      f"等待合計必須在與實際套用相同的上限假設下推得，所以{off_labs}改用五個驗證點<b>不加上限</b>的幾何平均推得的 {f(wait_low_t)}（區間 {f(float(wr2['low']))}–{f(float(wr2['high']))}）；這是把一級的做法在「不開上限」的前提下自洽地套用，<b>不是直接證據</b>。"
      f"對照（VR200）：若像上一輪那樣沿用一級的 {f(wait_now)} 又不開上限，併發不足那一塊哪裡都沒算，二級 {d2(cs('r1_lowtier_capwait_nocap', t='Sol'))}、三級 {d2(cs('r1_lowtier_capwait_nocap', t='Terra'))}、四級 {d2(cs('r1_lowtier_capwait_nocap', t='Luna'))}，偏低；"
      f"比照一級套 {f(capr['_value'])} 條時 {d2(cs('cap_all_tiers', t='Sol'))}／{d2(cs('cap_all_tiers', t='Terra'))}／{d2(cs('cap_all_tiers', t='Luna'))}；上限取 {f(float(capr['high']))} 條時 {d2(cs('cap_all_tiers_high', t='Sol'))}／{d2(cs('cap_all_tiers_high', t='Terra'))}／{d2(cs('cap_all_tiers_high', t='Luna'))}。"
      f"採用的 {d2(cs('master', t='Sol'))}／{d2(cs('master', t='Terra'))}／{d2(cs('master', t='Luna'))} 落在這些取法之間，但哪一個對，現有資料判斷不了。步長 {f(stp['_value'])} 秒對四個等級一體適用。</li></ul>")
    a("<table><tr><th>等級</th><th>併發上限</th><th>rollout 等待合計</th><th>VR200（改前 → 改後）</th><th>GB300（改前 → 改後）</th><th>H100（改前 → 改後）</th>"
      f"<th>VR200 情境：沿用一級等待、不開上限（偏低）</th><th>VR200 情境：比照一級套 {f(capr['_value'])} 條</th><th>VR200 情境：上限 {f(float(capr['high']))} 條</th></tr>"
      + "".join(f"<tr><td>{lab_}</td><td>{('每顆 ' + f(capr['_value']) + ' 條') if cap_on[t_] == 1 else '不開（無證據，待判斷）'}</td>"
                + f"<td class='n'>{f(v['roll_wait'][(t_,)])}（{'加上限推得' if cap_on[t_] == 1 else '不加上限推得；無直接證據'}）</td>"
                + "".join(f"<td class='n'>{d2(cs('before', g=g_, t=t_))} → <b>{d2(cs('master', g=g_, t=t_))}</b></td>" for g_ in ("VR200", "GB300", "H100"))
                + ("<td class='n'>—</td><td class='n'>—</td>" if cap_on[t_] == 1 else f"<td class='n'>{d2(cs('r1_lowtier_capwait_nocap', t=t_))}</td><td class='n'>{d2(cs('cap_all_tiers', t=t_))}</td>")
                + f"<td class='n'>{d2(cs('cap_all_tiers_high', t=t_))}</td></tr>" for t_, lab_ in TIERS)
      + "</table><p><small>峰值口徑：VR200、GB300 的 rollout 為 NVFP4 峰值、trainer 為 FP8 峰值；H100 兩邊都是 FP8 峰值。一級的「上限 " + f(float(capr['high'])) + " 條」就是一次只動上限的高端。</small></p>")
    a(f"<p><b>和公開案例怎麼比</b>：公開顆數比 1 到 5 多數是 Hopper 世代的系統。同在 H100 上，採用值是 {d2(h_now)}（改值前 {d2(h_before)}），在 1 到 5 之內。"
      f"VR200 的 {d2(base_c)} 不能直接拿來和 Hopper 的顆數比比較（模型認為新晶片上 rollout 相對變快）。</p>")
    a("<h3>採用值怎麼來的</h3>"
      f"<p>(1) 五個有單獨 rollout 數字的公開驗證點，模型算出的 rollout「真的在算」時間只占實際占用的 {d2(low4[0])}–{d2(max(roll_rs.values()))}（R1-Zero 只有 rollout＋trainer 合計 {d2(r1z)}，不列入）。"
      f"(2) 先對每個驗證點各自加併發上限（每顆同時在生成的軌跡＝每步樣本 × 同時在跑的步數 ÷ rollout 顆數；Olmo 3 每步 {f(rv.inputs['rv_prompts']['cells'][('olmo3_32b',)]['_value'] * rv.inputs['rv_group']['cells'][('olmo3_32b',)]['_value'])} 條、{f(rv.inputs['rv_gpus_rollout']['cells'][('olmo3_32b',)]['_value'])} 顆 actor、同時在跑 {f(float(olf['value']))} 步，Assumed），"
      f"加上限後依序 Olmo 3 {f(capd['olmo3_32b'])}、Olmo 3.1 {f(capd['olmo31_32b'])}、INTELLECT-3 {f(capd['intellect3'])}、LlamaRL {f(capd['llamarl405'])}、RollArt {f(capd['rollart8b'])}，幾何平均 {f(gm_cap)}。"
      f"(3) rollout 等待合計＝1 − {f(gm_cap)}＝<b>{f(wait_now)}</b>（區間 {f(float(wr['low']))}–{f(float(wr['high']))}：兩端是加上限後最好與最差的點 LlamaRL、INTELLECT-3；Olmo 步數 {f(float(olf['low']))}–{f(float(olf['high']))} 時 Olmo 兩列 {f(olmo_cap_lo)}–{f(olmo_cap_hi)}，在兩端之間）。"
      f"決定：差額先全算成等待，不另立 rollout 實際效率。已知的三個分項（等環境 {pct(v['wait_env'][()])}、排程空檔 {pct(v['wait_sched'][()])}、權重同步 {pct(v['wait_sync'][()])}）合計 {f(v['roll_wait_parts'][()])}，與一級合計的差 {f(v['roll_wait_gap'][('Astra',)])} 是現有資料分不開的部分。"
      f"(4) 一級模型也加每顆 {f(capr['_value'])} 條的上限（Fireworks 16 顆 GB300 跑 128 條軌跡；利害關係方的示範，屬部署選擇，類比；區間 {f(float(capr['low']))}–{f(float(capr['high']))} 條）。"
      f"VR200 一級的批次引擎（不加上限）算出每顆 {f(v['batch_engine'][('Astra', 'VR200')])} 條（改值前 {f(cs('before', 'batch'))} 條），加上限後是 {f(v['batch'][('Astra', 'VR200')])} 條，所以 rollout 的有效 GPU 小時變多：有效比 {f(cs('before', 'ratio_eff'))} → {f(cs('master', 'ratio_eff'))}。"
      f"方向佐證（不是驗證）：Fireworks 實測每顆 {f(fw_tps)} 輸出 tok/s（GB300、每顆 8 條、含等工具的時間）；模型一級 GB300 在 {f(v['batch'][('Astra', 'GB300')])} 條時 decode 每顆 {f(v['decode_tps_gpu'][('Astra', 'GB300')])} tok/s，乘（1 − 等待 {f(wait_now)}）＝{f(v['decode_tps_gpu'][('Astra', 'GB300')] * (1 - wait_now))} tok/s，同量級；Kimi K3 與一級模型尺寸不同。"
      f"(5) 允許步長改為 {f(stp['_value'])} 秒（{f(float(stp['low']))} 與 {f(float(stp['high']))} 的幾何平均；{f(float(stp['low']))} 秒是 NeMo RL 約 3B 啟用參數小模型在 H100 上的每步時間，當一級模型的下緣屬於類比）。"
      f"一級 VR200 的批次由上限決定，步長不影響採用值（步長用原值時 {f(cs('oldstep'))}）。</p>")
    a("<h3>其他取法與改值前（對照；全部用計算器算出，data/results/rl_consistent_cases.csv）</h3>"
      "<table><tr><th>取法</th><th>假設</th><th>VR200（除末列外為一級）</th><th>H100（除末列外為一級）</th></tr>"
      f"<tr><td>改值前</td><td>rollout 等待合計 {f(wait_before)}（三個分項相加）、不設併發上限、步長 {f(bstep)} 秒</td><td class='n'>{d2(before_c)}</td><td class='n'>{d2(h_before)}</td></tr>"
      f"<tr><td>扣掉 H100 引擎偏差（示意，不能整個套用）</td><td>改值前的基準，等待＝1 − Olmo 3 的值 {f(roll_rs['olmo3_32b'])} × {f(h100s)}＝{f(fx[('wait_olmo3_h100adj', '', '', 'roll_wait')])}。那一點是 FP8，驗證點多數是 BF16；整個套到 LlamaRL 會超過 1（不可能）</td><td class='n'>{d2(cs('before_h100adj'))}</td><td class='n'>{d2(cs('before_h100adj', g='H100'))}</td></tr>"
      f"<tr><td>取 Olmo 3 的值（v2 的補證建議）</td><td>改值前的基準，等待＝1 − {f(roll_rs['olmo3_32b'])}＝{f(fx[('wait_olmo3', '', '', 'roll_wait')])}（v2 頁四捨五入成 {d2(wait_mid)} 時 {d2(pr('roll_r_mid'))}，區間 {d2(pr('roll_r_high'))}–{d2(pr('roll_r_low'))}）；不加併發上限</td><td class='n'>{d2(cs('before_wait_olmo3'))}</td><td class='n'>{d2(cs('before_wait_olmo3', g='H100'))}</td></tr>"
      f"<tr><td>五列幾何平均</td><td>同上，等待＝1 − {f(gm_r)}；不加併發上限</td><td class='n'>{d2(cs('before_wait_geomean'))}</td><td class='n'>{d2(cs('before_wait_geomean', g='H100'))}</td></tr>"
      f"<tr><td>五列中位數</td><td>同上，等待＝1 − {f(md_r)}（RollArt 的值）；不加併發上限</td><td class='n'>{d2(cs('before_wait_median'))}</td><td class='n'>{d2(cs('before_wait_median', g='H100'))}</td></tr>"
      f"<tr><td><b>一致做法（採用）</b></td><td>驗證點先加併發上限再推等待 {f(wait_now)}；一級模型加每顆 {f(capr['_value'])} 條上限；步長 {f(stp['_value'])} 秒</td><td class='n'><b>{d2(base_c)}</b></td><td class='n'><b>{d2(h_now)}</b></td></tr>"
      f"<tr><td>採用，但不開併發上限</td><td>等待 {f(wait_now)} 照用、批次不設上限（等待是在加上限的前提下推的，兩者不一致，只供對照）</td><td class='n'>{d2(cs('nocap'))}</td><td class='n'>{d2(cs('nocap', g='H100'))}</td></tr>"
      f"<tr><td>未扣重複的上緣</td><td>改值前的基準加每顆 {f(capr['_value'])} 條上限，等待用「沒加上限」的驗證值推的 {d2(wait_mid)}：併發不足的部分算了兩次</td><td class='n'>{d2(cs('before_cap_wait_upper'))}</td><td class='n'>{d2(cs('before_cap_wait_upper', g='H100'))}</td></tr>"
      f"<tr><td>二到四級比照一級也套 {f(capr['_value'])} 條（不採用）</td><td>四個等級都開併發上限，等待都用一級加上限推得的 {f(wait_now)}；{off_labs}沒有對應證據</td>"
      f"<td class='n'>二級 {d2(cs('cap_all_tiers', t='Sol'))}、三級 {d2(cs('cap_all_tiers', t='Terra'))}、四級 {d2(cs('cap_all_tiers', t='Luna'))}（採用：{d2(cs('master', t='Sol'))}、{d2(cs('master', t='Terra'))}、{d2(cs('master', t='Luna'))}）</td>"
      f"<td class='n'>二級 {d2(cs('cap_all_tiers', g='H100', t='Sol'))}、三級 {d2(cs('cap_all_tiers', g='H100', t='Terra'))}、四級 {d2(cs('cap_all_tiers', g='H100', t='Luna'))}（採用：{d2(cs('master', g='H100', t='Sol'))}、{d2(cs('master', g='H100', t='Terra'))}、{d2(cs('master', g='H100', t='Luna'))}）</td></tr></table>")
    a("<p><b>什麼觀察會讓我們改回去或再調</b></p><ul>"
      "<li>新晶片（Blackwell、Rubin）上 rollout 的實測（每顆吞吐、或 rollout 占用 GPU 小時）：可以直接取代 VR200 的推估，也能檢查 H100 引擎偏差有沒有帶過去。</li>"
      "<li>前緣實驗室公布 actor 對 learner 的顆數比，或 rollout 占訓練 GPU 小時的比例：直接對到本頁的占用比。</li>"
      f"<li>驗證點公布實際回應長度：若比假設長，差額有一部分是長度造成的，採用值應往改值前的 {d2(before_c)} 調。</li>"
      "<li>能把 H100 引擎偏差與等待拆開的資料（同一系統的 rollout 實測吞吐與占用同時公布）：扣掉偏差後採用值會往下調。</li>"
      f"<li>前緣規模每顆同時跑幾條軌跡（例如 Kimi K2.5 說最多 10 萬條並行任務，但顆數未揭露）：若到 {f(float(capr['high']))} 條，一級 VR200 降到約 {d2(cs('cap_high'))}；若只有 {f(float(capr['low']))} 條，升到約 {d2(cs('cap_low'))}。</li>"
      "<li>小模型每顆同時跑幾條軌跡的實測（目前沒有）：這是二到四級最該補的證據，會決定二到四級要不要開上限、等待用哪一個。</li></ul></div>")
    a("<div class='fix'><b>記帳規則（Andy 定）</b>：rollout 占住的 GPU，即使閒置在等（等環境、等排程、等權重同步），只要別人不能用，那段時間<b>全算 rollout 占用</b>；trainer 等資料也一樣算 trainer 占用。"
      "每項同時給兩個數：「有效 GPU 小時」（真的在算）與「占用 GPU 小時」＝有效 ÷（1 − 等待比例）。<b>對外講占用</b>；有效只用來拆解原因。本頁的「占用比」都是占用 GPU 小時之比。"
      f"一級 VR200：rollout 有效 {f(c('base', *A, 'roll_eff_gpuh'))}、占用 {f(c('base', *A, 'roll_occ_gpuh'))} GPU 小時；trainer 側有效 {f(c('base', *A, 'trainer_eff_gpuh'))}、占用 {f(c('base', *A, 'trainer_occ_gpuh'))} GPU 小時。</div>")

    # ---- 1. 驗證總表 ----
    a("<h2>1. 驗證總表：六列公開驗證（同一組算式代入公開系統）</h2>")
    a("<p>「預測」＝批次引擎與訓練算式算出的<b>真的在算的 GPU 秒</b>；「實際」＝<b>顆數 × 時間的占用</b>（閒置也算）。預測 ÷ 實際小於 1：實際占用比模型算的多（等待或效率高估）；大於 1 表示預測超過占用，不可能。"
      "rollout 的解碼效率都用 H100 擬合值 " + pct(w["calib_eta_d"][("olmo3_32b",)]) + "（在 FP8 資料上、對 H100 FP8 峰值擬合），乘上該次 rollout 精度的峰值；H200、H800 的計算峰值與 H100 相同，HBM 用各自的值。"
      "trainer 用 FP8 峰值 " + f(w["train_peak_pf"][("olmo3_32b",)], 4) + " PF × 訓練利用率 × 有效時間（與 rl_compute 同口徑）。</p>")
    a("<table><tr><th>系統</th><th>晶片與顆數</th><th>rollout 預測÷實際</th><th>trainer 預測÷實際</th><th>預測的基準（精度、峰值、晶片）</th><th>實際的基準（占用）</th>"
      "<th>假設的輸入與敏感範圍（一次一項）</th><th>必須成立什麼</th></tr>")
    for k in ("olmo3_32b", "olmo31_32b", "r1zero"):
        gro, gtr, hrs = rv.inputs["rv_gpus_rollout"]["cells"][(k,)]["_value"], rv.inputs["rv_gpus_trainer"]["cells"][(k,)]["_value"], w["hours"][(k,)]
        rprec = f"rollout {'BF16' if w['rv_infer_bpp'][(k,)] >= 2 else 'FP8'}，峰值 {f(w['peak_pf'][(k,)], 4)} PF（{'H800，計算峰值同 H100' if k == 'r1zero' else 'H100'}）"
        osl_s = sens_of(k, "r_total" if w["rv_colocated"][(k,)] == 1 else "r_roll", "rv_osl")
        eta_s = sens_of(k, "r_total" if w["rv_colocated"][(k,)] == 1 else "r_roll", "eta_pair", True)
        if w["rv_colocated"][(k,)] == 1:
            a(f"<tr><td>{VLAB[k]}</td><td>H800，{f(gro)} 顆共用（rollout 與 trainer 分時）</td><td colspan='2' class='n'>合計 <b>{d2(w['r_total'][(k,)])}</b>（rollout＋trainer 有效 ÷ 可用總 GPU 小時）</td>"
              f"<td><small>{esc(rprec)}；trainer FP8 {f(w['train_peak_pf'][(k,)], 4)} PF</small></td><td><small>{f(gro)} 顆 × {f(hrs)} 小時＝{w['act_total_gpuh'][(k,)]:,.0f} GPU 小時</small></td>"
              f"<td><small>平均輸出 {f(w['osl'][(k,)])} tok（第三方讀圖，Analogy）→ 合計 {osl_s}；解碼效率 low／high → {eta_s}</small></td>"
              f"<td><small>須有 {pct(w['implied_idle_total'][(k,)])} 的閒置（切換、卸載與載入）</small></td></tr>")
            continue
        tr_occ = w["pred_trainer_eff_gpuh"][(k,)] / (gtr * hrs)
        a(f"<tr><td>{VLAB[k]}</td><td>H100，actor {f(gro)}＋learner {f(gtr)} 顆</td><td class='n'><b>{d2(w['r_roll'][(k,)])}</b></td>"
          f"<td class='n'><b>{d2(tr_occ)}</b><br><small>（對 learner × 忙碌比例 {pct(rv.inputs['rv_trainer_busy']['cells'][(k,)]['_value'])}：{d2(w['r_trainer'][(k,)])}）</small></td>"
          f"<td><small>{esc(rprec)}；trainer FP8 {f(w['train_peak_pf'][(k,)], 4)} PF（H100）</small></td>"
          f"<td><small>rollout {f(gro)} 顆 × {f(hrs)} 小時；trainer {f(gtr)} 顆 × {f(hrs)} 小時</small></td>"
          f"<td><small>平均輸出 {f(w['osl'][(k,)])} tok（只有一個例子，Assumed）→ rollout {osl_s}；解碼效率 low／high → {eta_s}</small></td>"
          f"<td><small>rollout 須有 {pct(w['implied_roll_wait'][(k,)])} 的等待。trainer：若 learner 忙碌 {pct(rv.inputs['rv_trainer_busy']['cells'][(k,)]['_value'])}（Analogy），FP8 口徑的「利用率 × 有效時間」須 {pct(w['need_trainer_util'][(k,)])}（模型 {pct(w['trainer_util'][(k,)] * w['goodput'][()])}）；"
          f"以占用計，trainer 有 {pct(1 - tr_occ, 2)} 的時間在等" + ("，與 Olmo 作者說的約 75% 一致" if k == "olmo3_32b" else "") + "</small></td></tr>")
    SL = {"intellect3": ("V5 INTELLECT-3（106B／12B MoE）", "H200"), "llamarl405": ("V6 LlamaRL 405B（稠密）", "H100"), "rollart8b": ("V8 RollArt Qwen3-8B 代理任務", "H800")}
    for k, (lab, chip) in SL.items():
        sin = rs.inputs
        gro, gtr = sin["rs_gpus_rollout"]["cells"][(k,)]["_value"], sin["rs_gpus_trainer"]["cells"][(k,)]["_value"]
        step = sin["rs_step_s"]["cells"][(k,)]["_value"]
        col = sin["rs_colocated"]["cells"][(k,)]["_value"] == 1
        bpp = sin["rs_infer_bpp"]["cells"][(k,)] if (k,) in sin["rs_infer_bpp"]["cells"] else None
        prec = "BF16" if st["peak_pf"][(k,)] < st["train_peak_pf"][(k,)] else "FP8"
        ptag = f"（{esc(bpp['tag'])}）" if bpp and ("Assumed" in bpp["tag"]) else ""
        osl_row = sin["rs_osl"]["cells"][(k,)]
        lo_v, lo_r = ssens[(k, "r_roll_step", "rs_osl", "low")]
        hi_v, hi_r = ssens[(k, "r_roll_step", "rs_osl", "high")]
        hi_txt = f(hi_r) if isinstance(hi_r, float) else "速度下限不可達"
        if col:
            gtxt = f"{f(gro)} 顆同步共用（rollout 與 trainer 輪流）"
            atxt = (f"每步 {f(step)} 秒中生成占 {pct(sin['rs_gen_frac']['cells'][(k,)]['_value'])}、訓練占 {pct(sin['rs_train_frac']['cells'][(k,)]['_value'])}："
                    f"rollout {st['act_roll_gpus_s'][(k,)]:,.0f}、trainer {st['act_tr_gpus_s'][(k,)]:,.0f} GPU 秒。rollout 只算生成時段；按記帳規則把環境初始化 {pct(float(fxc['rollart_env_frac']['value']))} 也算進 rollout 時，"
                    f"rollout 實際 {fx[('rollart_env', '', '', 'act_roll_gpus_s')]:,.0f} GPU 秒，預測÷實際 {d2(fx[('rollart_env', '', '', 'r_roll_step')])}")
        else:
            gtxt = f"rollout {f(gro)}＋trainer {f(gtr)} 顆"
            atxt = f"每步 {f(step)} 秒 × 顆數：rollout {st['act_roll_gpus_s'][(k,)]:,.0f}、trainer {st['act_tr_gpus_s'][(k,)]:,.0f} GPU 秒"
        need = sneed[(k, "r_roll_step")]
        cap = st["r_roll_capped"][(k,)]
        a(f"<tr><td>{lab}</td><td>{chip}，{gtxt}</td><td class='n'><b>{d2(st['r_roll_step'][(k,)])}</b>"
          + (f"<br><small>加併發上限（每顆 {f(st['batch_conc'][(k,)])} 條）：{d2(cap)}</small>" if abs(cap - st['r_roll_step'][(k,)]) > abs(cap) * 10 ** -3 else "")
          + f"</td><td class='n'><b>{d2(st['r_tr_step'][(k,)])}</b></td>"
          f"<td><small>rollout {prec}{ptag}，峰值 {f(st['peak_pf'][(k,)], 4)} PF（{chip}）；trainer FP8 {f(st['train_peak_pf'][(k,)], 4)} PF；預測每步 rollout {f(st['pred_roll_gpus_s'][(k,)])}、trainer {f(st['pred_tr_gpus_s'][(k,)])} GPU 秒</small></td>"
          f"<td><small>{atxt}</small></td>"
          f"<td><small>平均輸出 {f(osl_row['_value'])} tok（{esc(osl_row['tag'])}，{f(float(osl_row['low']))}–{f(float(osl_row['high']))}）→ rollout {f(lo_r)}–{hi_txt}"
          + (f"；rollout 精度改 FP8（Assumed，BF16 或 FP8）時 {ssens[(k, 'r_roll_step', 'rs_infer_bpp', 'low')][1]:.3f}" if ptag else "") + "</small></td>"
          f"<td><small>rollout 全忙須平均輸出約 {f(float(need['osl_needed_or_cap']))} tok</small></td></tr>")
    a("</table><p><small>v1 驗證點的 trainer「預測÷實際」改用與新三點相同的占用基準（learner 顆數 × 時間）；括號內是 v1 原本的基準（learner × 實際忙碌比例，Analogy 12.5–25%）。"
      "R1-Zero 的 rollout 與 trainer 共用同一批 GPU，只能比合計。新三點的回應長度都沒有揭露（Assumed），結果對長度極敏感，所以它們是「必須成立什麼」，不是驗證通過。"
      "算式：data/formulas/rl_validate.csv、rl_validate_step.csv；結果：data/results/rl_validate.csv、rl_validate_step.csv、rl_validate_step_sens.csv、rl_validate_step_need.csv。</small></p>")

    # ---- 2. 新證據 ----
    with open(os.path.join(REPO, "docs", "evidence", "20261212_RL算力補證", "v2頁_證據摘錄.csv"), encoding="utf-8") as fh:
        evid = list(csv.DictReader(fh))
    a("<h2>2. 新證據（最重要的五筆；全部見 <code>docs/evidence/20261212_RL算力補證/</code>）</h2>")
    a("<table><tr><th>出處</th><th>數字</th><th>兩邊的基準</th><th>來源標記</th><th>利害關係</th><th>對應模型的量</th></tr>")
    # 「對應模型的量」欄裡的模型數字由結果帶入（核對 P13-V N1：不手寫）：大括號是名稱
    vb4 = rc.compute(rl_before.overrides(rc))
    qv = {"h100_gb200_eff": f(v["roll_eff_s"][("Astra", "H100")] / v["roll_eff_s"][("Astra", "GB200")], 2),
          "h100_gb200_eff_before": f(vb4["roll_eff_s"][("Astra", "H100")] / vb4["roll_eff_s"][("Astra", "GB200")], 2),
          "gb200_batch_engine": f(v["batch_engine"][("Astra", "GB200")]), "gb200_batch": f(v["batch"][("Astra", "GB200")]),
          "vr200_batch_engine": f(v["batch_engine"][("Astra", "VR200")]), "vr200_batch_before": f(vb4["batch"][("Astra", "VR200")]),
          "vr200_batch": f(v["batch"][("Astra", "VR200")]), "cap": f(capr["_value"])}
    v = rc.compute()
    for e_ in evid:
        e_["model_qty"] = e_["model_qty"].format(**qv)
    for e_ in evid:
        if e_["status"] == "採用":
            a(f"<tr><td>{esc(e_['source'])}</td><td>{esc(e_['number'])}</td><td><small>{esc(e_['basis'])}</small></td><td>{esc(e_['tag'])}</td><td><small>{esc(e_['interest'])}</small></td><td><small>{esc(e_['model_qty'])}</small></td></tr>")
    a("</table><p><b>讀法</b>：新晶片對 Hopper 的強化學習端到端每顆加速，實測只有 1.1–1.7 倍（生成加訓練合計、開放模型、BF16）。NeMo 兩點比頻寬比與峰值比都低很多，分不出是哪一個在限制；"
      "只有 vime 一點貼近頻寬比，而且精度沒有寫。模型的 rollout 是每序列算力綁定（第 5 節的「綁定」列），不是頻寬綁定。這些證據拆不出 rollout 與 trainer，"
      "<b>還不能縮小 VR200 rollout 效率的區間</b>。代理型 rollout 每顆只有約 8 條軌跡，是採用的併發上限的依據（Fireworks 的 8 條是部署選擇，不是硬體上限）。</p>")
    a("<p><b>未採用</b>：" + "；".join(f"{esc(e_['source'])}（{esc(e_['model_qty'])}）" for e_ in evid if e_["status"] == "未採用") + "。</p>")

    # ---- 3. 2026-12-12 的決定（v2 頁第 3 節的四項） ----
    a("<h2>3. 2026-12-12 的決定（v2 頁第 3 節的四項待判斷，已寫進 rl_inputs）</h2>")
    a("<p>Andy 2026-12-12 21:49 決定照 chat 端建議。chat 端建議原文：「我的建議是 2.31（一致做法）：它是唯一同時處理等待與併發、且扣掉重複計算的取法。但它依賴最多假設，所以區間要配寬」；"
      "補充：「它並沒有扣掉引擎偏差，完整區間有多寬目前不知道。所以 2.31 是幾種取法裡邏輯最一致的，不代表最準。」trainer 效率、VR200 批次口徑倍數不改。</p>")
    a("<table><tr><th>#</th><th>項目</th><th>改值前</th><th>決定（已採用）</th><th>寫在哪裡</th></tr>")
    a(f"<tr><td>1</td><td>rollout 等待合計（含效率差額）</td><td>{f(wait_before)}（等環境＋排程空檔＋權重同步）</td>"
      f"<td>一致做法（一級）：{f(wait_now)}，區間 {f(float(wr['low']))}–{f(float(wr['high']))}，Analogy（推導見第 0 節）。二到四級（r2）：不加上限推得的 {f(wait_low_t)}（{f(float(wr2['low']))}–{f(float(wr2['high']))}；無直接證據，待判斷）</td><td><code>rl_inputs.rl_wait_roll_total</code>；<code>rl_compute.roll_wait</code></td></tr>")
    a("<tr><td>2</td><td>第 1 項的差額怎麼記</td><td>—</td><td>全算成等待（不另立 rollout 實際效率）；已知三個分項保留為對照（<code>roll_wait_parts</code>），差額另列（<code>roll_wait_gap</code>）</td><td><code>rl_compute</code></td></tr>")
    a(f"<tr><td>3</td><td>允許步長</td><td>{f(bstep)} 秒</td><td>中心 {f(stp['_value'])} 秒，區間 {f(float(stp['low']))}–{f(float(stp['high']))} 秒（Assumed；下緣屬類比）</td><td><code>rl_inputs.rl_step_s</code></td></tr>")
    a(f"<tr><td>4</td><td>併發上限</td><td>不設</td><td>做成輸入、帶等級：一級開啟，每顆 {f(capr['_value'])} 條（{f(float(capr['low']))}–{f(float(capr['high']))}；{esc(capr['tag'])}），開關 <code>rl_conc_cap_on[Astra]</code>＝{f(cap_on['Astra'])}；{off_labs}不開（開關 0；chat 端 2026-12-12 裁定：無對應證據，待判斷）</td><td><code>rl_inputs.rl_conc_cap</code>；<code>rl_compute.batch</code>＝{expr(rc, 'batch')}</td></tr></table>")
    a("<p>之後兩次 chat 端裁定（2026-12-12）：r1「併發上限只適用一級」——Andy 的決定針對一級模型在 VR200 上的中心值，每顆 8 條的來源是前緣尺寸模型，二到四級沒有證據；"
      "r2「二到四級的等待合計改用不加上限推得的值」——獨立核對指出，二到四級不開上限卻沿用一級加上限推得的等待，併發不足那一塊哪裡都沒算、結果偏低；原則同一致做法：等待合計要在與實際套用相同的上限假設下推得。</p>")
    a("<p><small>原值逐字保留在各輸入列的說明欄。工作單 <code>docs/workorders/20261212_改值_強化學習占用比一致做法.md</code>；報告 <code>docs/reports/20261212_改值_強化學習占用比一致做法.md</code>。"
      "v2 的補證情境仍可重算：data/cases/rl_3b_proposal.csv、tools/rl_3b_proposal.py、tools/rl_page_v2_fix.py 都先套改值前狀態（data/cases/rl_before_consistent.csv、tools/rl_before.py）。</small></p>")
    a("<div class='fix'><b>v1 的更正紀錄（上一輪獨立核對判不通過後已改，保留供追溯）</b>：(1) 原把 FP8 口徑的 trainer 利用率乘上 BF16 峰值，trainer 預測÷實際寫成 2.78，分母錯了一倍；改正後約 1.4。"
      "(2) 原用的一組解碼效率校準值（H100 1.01%、VR200 9.54%）經獨立核對判不通過，整組移除；解碼效率改用 master 的中心（v22.6）與區間。"
      "(3) Olmo 3 架構與精度改用官方 config 與訓練程式原始碼；滑窗層另寫正確算式。(4) rollout 速度下限改為「每條軌跡輸出 ÷ 允許的步長」。"
      "(5)「trainer 約 30% 利用率」不是 Olmo 作者原話，是由顆數與等待比例推得的 BF16 口徑數字（Derived）。</div>")

    # ---- 4. 採用值的區間與情境 ----
    a("<h2>4. 採用值的區間與情境（一級模型、VR200）</h2><div class='box'>")
    pbm = rc.ext["perf_batch"].values["pbc_cal_batch_eta_d"]
    vr_mult = pbm[("VR200",)]
    with open(os.path.join(REPO, "data", "inputs", "calib_v22.csv"), encoding="utf-8") as fh:
        bm_row = [r_ for r_ in csv.DictReader(fh) if r_["name"] == "ci_batch_eta_mult_vr200"][0]
    assert float(bm_row["value"]) == vr_mult
    gb_mult = pbm[("GB300",)]
    gb_eta = v["eta_d"][("GB300",)]
    vr_eta = v["eta_d"][("VR200",)]
    tu_vr = v["trainer_util"][("VR200",)]
    gp = v["goodput"][()]
    tpk_vr = v["train_peak_pf"][("VR200",)]
    tpk_h = w["train_peak_pf"][("olmo3_32b",)]
    need = w["need_trainer_util"][("olmo3_32b",)]
    genm = v["mfu_pre"][("VR200",)] / v["mfu_pre"][("H100",)]
    gb_same = [x for (p,), x in e["roll_time_scale"].items() if re_.dim_map[("rxp", p)]["chip"] == "GB300" and e["peak_pf"][(p,)] == v["peak_pf"][("GB300",)]][0]
    gb_other = [x for (p,), x in e["roll_time_scale"].items() if re_.dim_map[("rxp", p)]["chip"] == "GB300" and e["peak_pf"][(p,)] != v["peak_pf"][("GB300",)]][0]
    full_lo = min(c("effstep_min", *A, "ratio_occ"), c("effosl_isl_min", *A, "ratio_occ"))
    full_hi = max(c("effstep_max", *A, "ratio_occ"), c("effosl_isl_max", *A, "ratio_occ"))
    a(f"<p>本節全部用<b>採用後的輸入</b>（2026-12-12 改值後）。<b>採用值 {f(c('base', *A, 'ratio_occ'))}</b>；有效比 {f(c('base', *A, 'ratio_eff'))}。"
      f"以下區間都是每項各取讓比值最小／最大的一端的組合（舉例，不是外框）：只動效率時 {f(c('eff_min', *A, 'ratio_occ'))}–{f(c('eff_max', *A, 'ratio_occ'))}。效率端點再加上步長、輸出與輸入長度的端點時 {f(full_lo)}–{esc(full_hi) if isinstance(full_hi, str) else f(full_hi)}。</p><ul>"
      f"<li>只動效率（解碼效率與延遲成對取 master 區間、trainer 的預訓練 MFU、RL 係數、有效時間比例；每項各取使比值最小／最大的一端）：占用比 {f(c('eff_min', *A, 'ratio_occ'))}–{f(c('eff_max', *A, 'ratio_occ'))}；有效比 {f(c('eff_min', *A, 'ratio_eff'))}–{f(c('eff_max', *A, 'ratio_eff'))}。<b>這個區間不含形狀輸入</b>（步長、輸出與輸入長度等），也沒有動 VR200 的批次口徑倍數。</li>"
      f"<li>效率加等待（再加 trainer 等資料與 rollout 等待合計兩項的端點）：占用比 {f(c('effwait_min', *A, 'ratio_occ'))}–{f(c('effwait_max', *A, 'ratio_occ'))}；"
      f"再加允許步長：{f(c('effwaitstep_min', *A, 'ratio_occ'))}–{f(c('effwaitstep_max', *A, 'ratio_occ'))}；再加併發上限：{f(c('effwaitstepcap_min', *A, 'ratio_occ'))}–{f(c('effwaitstepcap_max', *A, 'ratio_occ'))}。"
      f"同在 H100 上：只動效率 {f(LH['eff'][0])}–{f(LH['eff'][1])}、效率加等待 {f(LH['effwait'][0])}–{f(LH['effwait'][1])}、全部加上 {f(LH['effwaitstepcap'][0])}–{f(LH['effwaitstepcap'][1])}。</li>"
      f"<li>效率端點再加形狀端點（<b>舉例，不是外框</b>）：低端＝效率低端 ＋ 輸出 {f(float(rc.ext['training'].inputs['rollout_ref_osl']['cells'][('Astra',)]['low']))}、輸入 {f(float(rc.ext['training'].inputs['rollout_ref_isl']['cells'][('Astra',)]['high']))} tok → {f(c('effosl_isl_min', *A, 'ratio_occ'))}；"
      f"高端＝效率高端 ＋ 步長 {f(float(ri.inputs['rl_step_s']['cells'][()]['low']))} 秒 → {f(c('effstep_max', *A, 'ratio_occ'))}。步長、輸出、輸入三項同時取使比值變大的一端時，{esc(c('effstep_osl_isl_max', *A, 'ratio_occ'))}（rollout 達不到速度下限）。"
      f"另有組合更極端：效率加等待的低端 {f(c('effwait_min', *A, 'ratio_occ'))}；效率高端＋步長 {f(float(ri.inputs['rl_step_s']['cells'][()]['low']))} 秒＋輸入 {f(float(rc.ext['training'].inputs['rollout_ref_isl']['cells'][('Astra',)]['low']))} tok 為 {f(xtra[('effstep_isl_max', 'VR200', 'Astra', 'ratio_occ')])}。接近速度下限時比值急升，上端實際上沒有固定上限。</li>"
      f"<li>形狀與等待同向取端點（題數、樣本、長度、輪數、回合、步長、兩項等待一起取低端或一起取高端）：{f(c('low', *A, 'ratio_occ'))}–{f(c('high', *A, 'ratio_occ'))}。同向一起動時，增加 rollout 與 trainer 工作量的輸入互相抵消；但步長與輸出長度只作用在 rollout 的速度下限，單獨動時變化大（見下方敏感度）。</li>"
      f"<li>情境：trainer 的「訓練利用率 × 有效時間」取 Olmo 3（H100）的隱含值 {pct(need)}（分母：H100 FP8 峰值 {f(tpk_h, 4)} PF）；模型在 VR200 的同口徑值為 {tu_vr * gp * 100:.4g}%"
      f"（＝利用率 {pct(tu_vr)} × 有效時間 {f(gp)}；分母：VR200 FP8 峰值 {f(tpk_vr)} PF；利用率已含世代倍數 {f(genm)}）→ 占用比 {f(c('olmo3_trainer_eff', *A, 'ratio_occ'))}。"
      f"若保留世代倍數 {f(genm)}（VR200 取 {pct(need * genm)}）→ {c('olmo3_trainer_eff_genmult', *A, 'ratio_occ'):#.3g}。</li>"
      f"<li>情境：rollout 時間依<b>同精度（4 位元）</b>的低互動度實測點縮放（GB300 FP4 一點，模型÷實測 {f(gb_same)}；VR200 類比 GB300）→ 占用比 {f(c('ixcal_sameprec', *A, 'ratio_occ'))}。"
      f"注意：VR200 的解碼效率另乘 v22.6 批次口徑倍數 {f(vr_mult)}（Derived，{f(float(bm_row['low']))}–{f(float(bm_row['high']))}），GB300 檢驗點的倍數是 {f(gb_mult)}。"
      f"若 VR200 照 GB300 不乘 {f(vr_mult)}，占用比為 {f(c('vr200_nomult', *A, 'ratio_occ'))}，再依實測縮放為 {f(c('vr200_nomult_ixcal', *A, 'ratio_occ'))}。</li>"
      f"<li>僅供參考、精度不同：GB300 FP8 點（模型÷實測 {f(gb_other)}）檢驗的是「把 4 位元效率比例套到 8 位元峰值」，與 4 位元 rollout 精度不同，不用於上面的情境；若硬用，占用比為 {f(c('ixcal_otherprec_ref', *A, 'ratio_occ'))}。</li>"
      f"<li>情境：若新晶片上 rollout 的相對效率與 Olmo 3 在 H100 上一樣差（只有一條類比路徑）→ 占用比 {f(c('olmo3_rel_eff_min', *A, 'ratio_occ'))}–{f(c('olmo3_rel_eff_max', *A, 'ratio_occ'))}；有效比 {f(c('olmo3_rel_eff_min', *A, 'ratio_eff'))}–{f(c('olmo3_rel_eff_max', *A, 'ratio_eff'))}。</li></ul>")
    a("<p><b>與公開案例怎麼比</b>：公開的顆數比（LlamaRL 405B 1：1、SemiAnalysis GLM-5 1：1、Olmo 3 32B 2.5：1、INTELLECT-3 2.75：1、SemiAnalysis Qwen3-235B 3：1、Olmo 3 7B 3.5：1、阿里巴巴 RollArt 生產 5：1；各為單一來源）"
      f"是<b>分配量</b>，等待已含在內，對應模型的<b>占用比</b>。採用值在 VR200 上是 {f(c('base', *A, 'ratio_occ'))}、同在 H100 上是 {f(c('base', 'H100', 'Astra', 'ratio_occ'))}；"
      "這些顆數比多數來自 Hopper 世代，所以拿 H100 的值比較；VR200 的值不能直接比（模型認為新晶片上 rollout 相對變快）。</p>")
    a(f"<p><b>有效比並列</b>：Olmo 3（H100、BF16、32B 稠密）實際的有效比是 {f(w['act_ratio_eff_min'][('olmo3_32b',)])}–{f(w['act_ratio_eff_max'][('olmo3_32b',)])}"
      f"（actor 忙碌比例未揭露：下緣取模型預測的忙碌、上緣取 100%）；模型對 Olmo 3 本身算出 {f(w['pred_ratio_eff'][('olmo3_32b',)])}；模型對一級模型在 VR200 上算出 {f(c('base', *A, 'ratio_eff'))}。"
      f"差距來自 rollout 的相對效率：真的在算時 trainer 每顆算力 ÷ rollout 每顆算力（兩邊都換成實體 FLOP/秒），Olmo 實況 {f(w['f_speed_act_min'][('olmo3_32b',)])}–{f(w['f_speed_act_max'][('olmo3_32b',)])}、模型對 Olmo {f(w['f_speed_model'][('olmo3_32b',)])}、"
      f"模型對一級 VR200 {f(c('base', *A, 'f_speed'))}（已含每顆 {f(capr['_value'])} 條的併發上限；不加上限時 {f(fs_nocap)}）。不加上限時 VR200 的較低值來自三個假設：新晶片（VR200 解碼效率＝GB300 的值 {pct(gb_eta)} × 批次口徑倍數 {f(vr_mult)}＝{pct(vr_eta)}，都占 NVFP4 峰值，沒有 VR200 實測）、4 位元權重與 NVFP4 峰值、MoE（每 token 只讀啟用參數）。這些是 Assumed／Analogy／Derived，不是量測。</p>")
    order = sorted(csens, key=lambda k: (k != "step_s", -(max(csens[k].values()) / min(csens[k].values()))))
    items = []
    flat = []
    for k in order:
        lo_, hi_ = min(csens[k].values()), max(csens[k].values())
        if abs(hi_ / lo_ - 1) < 10 ** -3:
            flat.append(SLAB.get(k, k))
        else:
            items.append(f"{esc(SLAB.get(k, k))} {f(lo_)}–{f(hi_)}")
    rk = sorted(csens, key=lambda k: -(max(csens[k].values()) / min(csens[k].values())))[:4]

    def spread(k):
        return f(max(csens[k].values()) / min(csens[k].values()))
    a(f"<p><b>比值最敏感的輸入</b>（一次一項取 low／high，其他不動；一級 VR200 占用比，中心 {f(c('base', *A, 'ratio_occ'))}）："
      f"<b>{esc(SLAB.get(rk[0], rk[0]))}最敏感</b>（高低端相差 {spread(rk[0])} 倍），其次 " + "、".join(f"{esc(SLAB.get(k, k))}（{spread(k)} 倍）" for k in rk[1:]) + "。全部："  + "、".join(items)
      + f"。不影響比值（變動小於千分之一）：{esc('、'.join(flat))}。<b>「只動效率」的 {f(c('eff_min', *A, 'ratio_occ'))}–{f(c('eff_max', *A, 'ratio_occ'))} 不含形狀</b>；"
      "步長與輸出長度只改 rollout 的速度下限，不會同時放大兩邊。</p></div>")

    # ---- 2. 拆解 ----
    a("<h2>5. 一個樣本的拆解（VR200、base）</h2>")
    a("<table><tr><th>項目</th>" + "".join(f"<th>{lab}</th>" for _, lab in TIERS) + "<th>算式（名稱）</th></tr>")
    rows = [("每個樣本輸入 tok", "isl", "tier", None), ("　真正 prefill 的新輸入 tok", "in_fresh", "tier", None),
            ("　快取輸入 tok（共用開頭＋多回合重讀）", "in_cached", "tier", None), ("每個樣本輸出 tok", "osl", "tier", None),
            ("允許步長 秒", "step_s", "s", None), ("每用戶速度下限 tok/s", "slo_tps", "tier", None),
            ("批次引擎算出的批次（未加上限；序列/GPU）", "batch_engine", "gt", None), ("採用的批次（加每顆同時軌跡上限後；序列/GPU）", "batch", "gt", None),
            ("併發上限是否壓低了批次", "cap_binds", "gt", None), ("綁定", "binding", "gt", None),
            (f"解碼效率（占 NVFP4 {f(v['peak_pf'][('VR200',)])} PF；＝GB300 的值 {pct(gb_eta)} × 批次口徑倍數 {f(vr_mult)}）", "eta_d", "g", "p"),
            ("decode GPU 秒／百萬輸出 token", "gpu_s_per_m_decode", "gt", None),
            ("rollout 有效 GPU 秒", "roll_eff_s", "gt", None), ("trainer 側有效 GPU 秒", "trainer_side_eff_s", "gt", None),
            (f"trainer 利用率（占 FP8 {f(tpk_vr)} PF；不含有效時間 {f(gp)}）", "trainer_util", "g", "p"),
            (f"trainer 利用率 × 有效時間（占 FP8 {f(tpk_vr)} PF；與 Olmo 3 隱含的 {pct(need)} 同口徑，後者分母為 H100 FP8 {f(tpk_h, 4)} PF）", "trainer_util*goodput", "tug", "p4"),
            ("拆解一：運算量比 rollout÷trainer", "f_flops", "gt", None), ("拆解二：真的在算時 trainer 每顆算力 ÷ rollout 每顆算力（實體 FLOP/秒）", "f_speed", "gt", None),
            ("rollout 等待合計", "roll_wait", "tier", "p"), ("拆解三：（1−trainer 等資料）÷（1−rollout 等待）", "f_wait", "tier", None), ("＝ rollout÷trainer（占用）", "ratio_occ", "gt", None),
            ("rollout 等效利用率（占用；對 FP8 峰值）", "roll_util_occ_fp8", "gt", "p"), ("trainer 等效利用率（占用；對 FP8 峰值）", "trainer_util_occ", "gt", "p")]
    for lab, n, kind, fm in rows:
        cells = []
        for t, _ in TIERS:
            if kind == "tier":
                x = v[n][K(rc, n, tier=t)]
            elif kind == "s":
                x = v[n][()]
            elif kind == "g":
                x = v[n][K(rc, n, gen="VR200")]
            elif kind == "tug":
                x = v["trainer_util"][("VR200",)] * v["goodput"][()]
            else:
                x = v[n][K(rc, n, tier=t, gen="VR200")]
            cells.append(f"<td class='n'>{pct(x, 4) if fm == 'p4' else (pct(x) if fm == 'p' else f(x))}</td>")
        fx = f"<code>{esc(n)}</code>（兩個名稱相乘）" if kind == "tug" else f"{esc(n)}＝{expr(rc, n)}"
        a(f"<tr><td>{esc(lab)}</td>{''.join(cells)}<td>{fx}</td></tr>")
    a("</table><p><small>等待（rl_inputs，Analogy／Assumed）：trainer 等資料 " + pct(v["wait_trainer"][()]) + "（30–75%）；rollout 等待合計：一級 " + pct(v["roll_wait"][("Astra",)]) + "（" + pct(float(wr["low"])) + "–" + pct(float(wr["high"])) + "；加上限推得），二到四級 " + pct(wait_low_t) + "（" + pct(float(wr2["low"])) + "–" + pct(float(wr2["high"])) + "；不加上限推得，無直接證據），見第 0 節；"
      "其中已知分項：等環境 " + pct(v["wait_env"][()]) + "（0–15%）、排程空檔 " + pct(v["wait_sched"][()]) + "（0–54%）、權重同步 " + pct(v["wait_sync"][()]) + "（0–3.4%），合計 " + pct(v["roll_wait_parts"][()]) + "，只供對照。"
      "rollout 用 perf_batch 的批次推論引擎由下而上算（權重與 KV 讀取、批次、速度下限、MTP 3 草稿），trainer 是 token × 每 token 訓練 FLOPs ÷（FP8 峰值 × 訓練利用率 × 有效時間比例）。</small></p>")

    # ---- 3. 驗證 ----
    a("<h2>6. v1 的三個驗證點細表：用公開訓練驗證（同一組算式；解碼效率中心＝master v22.6）</h2>")
    a(f"<p>事先寫定的判讀：trainer 與合計，預測÷實際 {f(judge['judge_low'])}–{f(judge['judge_high'])} 視為量級相符；"
      "rollout 側 actor 的忙碌比例沒有揭露，所以 rollout 不判對錯，只寫「要成立須有多少等待」；預測÷實際大於 1 的（預測的有效時間超過占用時間）標「不可能」。</p>")
    a("<table><tr><th>驗證點</th><th>精度與峰值</th><th>比對</th><th>預測</th><th>實際</th><th>預測÷實際</th><th>判讀</th><th>一次一項敏感度</th><th>解碼效率 low／high</th></tr>")
    for k in ("olmo3_32b", "olmo31_32b", "r1zero"):
        rprec = f"rollout {'BF16' if w['rv_infer_bpp'][(k,)] >= 2 else 'FP8'}，解碼效率占 {f(w['peak_pf'][(k,)], 4)} PF"
        tprec = f"trainer 實際 {'BF16' if w['rv_train_bpp'][(k,)] >= 2 else 'FP8'}；利用率占 FP8 {f(w['train_peak_pf'][(k,)], 4)} PF"
        if w["rv_colocated"][(k,)] == 1:
            comps = [("rollout＋trainer 有效 對 可用總 GPU 小時（共用分時）", w["pred_total_eff_gpuh"][(k,)], w["act_total_gpuh"][(k,)], w["r_total"][(k,)], "r_total", "tot"),
                     ("同上，照工作單字面（trainer × 16 次更新；不進結論）", w["pred_total_literal_gpuh"][(k,)], w["act_total_gpuh"][(k,)], w["r_total_literal"][(k,)], None, "tot")]
        else:
            comps = [("rollout 有效 對 actor 占用", w["pred_roll_eff_gpuh"][(k,)], w["act_roll_occ_gpuh"][(k,)], w["r_roll"][(k,)], "r_roll", "roll"),
                     ("trainer 有效 對 learner × 實際忙碌（12.5–25%）", w["pred_trainer_eff_gpuh"][(k,)], w["act_trainer_eff_gpuh"][(k,)], w["r_trainer"][(k,)], "r_trainer", "tr"),
                     ("合計有效 對 可用總 GPU 小時", w["pred_total_eff_gpuh"][(k,)], w["act_total_gpuh"][(k,)], w["r_total"][(k,)], "r_total", "tot")]
        for lab, p, act, r, sn, kind in comps:
            if isinstance(r, str):
                ver = r
            elif r > 1 and kind in ("roll", "tot"):
                ver = "不可能（>1）"
            elif kind == "roll":
                ver = f"要成立須有 {pct(1 - r)} 的 rollout 等待"
            elif kind == "tot":
                ver = f"要成立須有 {pct(1 - r)} 的閒置"
            else:
                ver = "量級相符" if judge["judge_low"] <= r <= judge["judge_high"] else "超出"
            prec = rprec if kind == "roll" else (tprec if kind == "tr" else rprec + "；" + tprec)
            a(f"<tr><td>{VLAB[k]}</td><td><small>{esc(prec)}</small></td><td>{esc(lab)}</td><td class='n'>{f(p)}</td><td class='n'>{f(act)}</td><td class='n'><b>{f(r)}</b></td>"
              f"<td>{ver}</td><td>{sens(k, sn) if sn else '—'}</td><td>{sens_of(k, sn, 'eta_pair', kind in ('roll', 'tot')) if sn else '—'}</td></tr>")
    a("</table>")
    a("<table><tr><th>驗證點</th><th>trainer 每顆實體算力：模型／實際（PF）</th><th>實際以 FP8 峰值表示（＝必須成立的利用率×有效時間）</th><th>同上以 BF16 峰值表示</th>"
      "<th>rollout 真的在算時每顆算力：模型（PF）</th><th>actor 全忙時（PF）</th><th>模型 rollout 利用率（對實際精度峰值）</th><th>actor 全忙時利用率（同）</th></tr>")
    for k in ("olmo3_32b", "olmo31_32b"):
        a(f"<tr><td>{VLAB[k]}</td><td class='n'>{f(w['trainer_pf_model'][(k,)])}／{f(w['trainer_pf_actual'][(k,)])}</td><td class='n'>{pct(w['need_trainer_util'][(k,)])}（模型 {pct(w['trainer_util'][(k,)] * w['goodput'][()])}）</td>"
          f"<td class='n'>{pct(w['need_trainer_util_bf16'][(k,)])}（模型 {pct(w['trainer_util_model_bf16'][(k,)])}）</td>"
          f"<td class='n'>{f(w['roll_pf_pred'][(k,)] / 10 ** 15)}</td><td class='n'>{f(w['roll_pf_need'][(k,)] / 10 ** 15)}</td>"
          f"<td class='n'>{pct(w['pred_roll_util_eff'][(k,)])}</td><td class='n'>{pct(w['need_roll_util_eff'][(k,)])}</td></tr>")
    a("</table>")
    o, o2 = "olmo3_32b", "olmo31_32b"
    a(f"<p><b>另一種讀法（H100 解碼效率當絕對算力）</b>：H100 的解碼效率 {pct(w['calib_eta_d'][(o,)])} 是在 FP8 資料上、對 FP8 峰值 {f(w['train_peak_pf'][(o,)], 4)} PF 擬合的。上表把它乘 BF16 峰值 {f(w['peak_pf'][(o,)])} PF（假設「效率占峰值的比例不隨精度變」）。"
      f"若改把它當絕對算力（效率 × FP8 峰值，BF16 執行時照樣保有 FP8 口徑的算力）：V1 rollout 預測÷實際 {f(w['r_roll'][(o,)])} → {f(vcase[('eta_abs_fp8', o, 'r_roll')])}（V2 {f(w['r_roll'][(o2,)])} → {f(vcase[('eta_abs_fp8', o2, 'r_roll')])}），"
      f"V1 合計 {f(w['r_total'][(o,)])} → {f(vcase[('eta_abs_fp8', o, 'r_total')])}；模型對 Olmo 3 的每顆算力比（trainer ÷ rollout，實體 FLOP/秒）{f(w['f_speed_model'][(o,)])} → {f(vcase[('eta_abs_fp8', o, 'f_speed_model')])}，"
      f"有效比 {f(w['pred_ratio_eff'][(o,)])} → {f(vcase[('eta_abs_fp8', o, 'pred_ratio_eff')])}。兩種讀法哪個對，沒有 H100 BF16 解碼的實測可判斷。</p>")
    mt = {r_["name"]: num(r_["value"]) for r_ in read("rl_compute_cases.csv") if r_["case"] == "must_target" and r_["gen"] == "VR200" and r_["tier"] == "Astra"}
    ns = mt["need_step_s"]
    a(f"<p><b>一級 VR200 要到 Olmo 3 32B 的顆數比 {f(mt['target_ratio_occ'])}（actor {f(w['rv_gpus_rollout'][(o,)])} ÷ learner {f(w['rv_gpus_trainer'][(o,)])}）須成立什麼</b>（一次一項）："
      f"rollout 時間須是模型的 {f(mt['need_roll_time_mult'])} 倍（rollout 的實際效率只有模型假設的 1/{f(mt['need_roll_time_mult'])}），"
      f"或允許步長短於約 {f(ns) if isinstance(ns, float) else esc(ns)} 秒（中心 {f(v['step_s'][()])} 秒；區間 {f(float(ri.inputs['rl_step_s']['cells'][()]['low']))}–{f(float(ri.inputs['rl_step_s']['cells'][()]['high']))} 秒）。</p>")
    lo = sens_of("olmo3_32b", "r_trainer", "rv_lost_h")
    a(f"<p><b>必須成立什麼</b>：(1) trainer：Olmo 3 要對上，FP8 口徑的「訓練利用率 × 有效時間」須 {pct(w['need_trainer_util'][('olmo3_32b',)])}（模型在 H100 為 {pct(w['trainer_util'][('olmo3_32b',)] * w['goodput'][()])}；兩者分母都是 H100 FP8 {f(w['train_peak_pf'][('olmo3_32b',)], 4)} PF，差 {f(w['r_trainer'][('olmo3_32b',)])} 倍，在判讀帶內）；"
      f"trainer 忙碌比例取 12.5% 或 25% 時為 {sens_of('olmo3_32b', 'r_trainer', 'rv_trainer_busy')}；扣掉損失 1 天時為 {lo}。"
      f"(2) rollout（V1）：master 中心下預測是 actor 占用的 {f(w['r_roll'][('olmo3_32b',)])}，要成立須有 {pct(w['implied_roll_wait'][('olmo3_32b',)])} 的等待（rl_inputs base 合計 "
      f"一級 {pct(v['roll_wait'][('Astra',)])}、高端 {pct(float(wr['high']))}）；解碼效率取 low（0.55%）時預測超過占用（不可能），取 high 時須 89% 等待。"
      f"(3) R1-Zero：須有 {pct(w['implied_idle_total'][('r1zero',)])} 的閒置（共用分時的切換、卸載與載入）；照工作單字面（× 16）預測 {f(w['r_total_literal'][('r1zero',)])} 倍，不可能。</p>")
    a("<p><small>缺的格：Olmo 3 750 步那次的牆鐘（改用 750 步 × 576–1,000 秒）、平均輸出長度（只有 14,628 一個例子）、actor 的忙碌比例、75% 等待與「每步 1,000 秒中 125 秒訓練」兩個口徑如何調和；"
      "R1-Zero 的平均長度（第三方讀圖）、MTP 草稿數、H800 互連（沿用 H100）、rollout 與 trainer 是否共用同一批 GPU（原文只說模組用完卸載）。H100 解碼效率是在 FP8 資料上擬合，套到 BF16 rollout 時假設「效率比例不隨精度變」。</small></p>")

    # ---- 4. 批次引擎檢驗 ----
    a("<h2>7. 批次引擎對低互動度實測點（最接近 rollout 條件）</h2>")
    a("<table><tr><th>實測點（InferenceX，DeepSeek-R1 8K/1K）</th><th>精度與峰值</th><th>實測每顆 tok/s</th><th>模型（解碼效率中心）</th><th>模型÷實測：中心</th><th>low</th><th>high</th><th>互動服務引擎（perf）÷實測</th></tr>")
    for (p,) in e["ratio"]:
        a(f"<tr><td>{esc(re_.dim_labels.get(('rxp', p), p))}</td><td>{f(e['peak_pf'][(p,)])} PF</td><td class='n'>{f(e['meas_tps'][(p,)])}</td><td class='n'>{f(e['pred_tps'][(p,)])}</td>"
          f"<td class='n'><b>{f(e['ratio'][(p,)])}</b></td><td class='n'>{f(ec[('low', p, 'ratio')])}</td><td class='n'>{f(ec[('high', p, 'ratio')])}</td><td class='n'>{f(e['ratio_serving'][(p,)])}</td></tr>")
    a("</table><p><small>代進批次引擎的條件：同一個模型（DeepSeek-R1，架構在 calib_bench）、同精度、ISL 8,192／OSL 1,024、速度下限＝該點的每用戶速度、無服務快取。"
      "與 rollout 條件不同的地方：(1) 每顆 tok/s 含輸入 token（模型同樣含）；(2) 實測有推測解碼（MTP，草稿數未知；模型用 3 草稿）；(3) 分離式部署（prefill 與 decode 分開；模型以工作量配比）；"
      "(4) 輸出只有 1,024、上下文 9K，rollout 是數萬 token；(5) GB200 的批次口徑倍數 2.05 使批次引擎比互動服務引擎快。H200 的點（12.9 tok/s/user、3,370 tok/s）不在 perf 的晶片表，沒有算。"
      f"(6) GB300 FP8 那一點用的是 4 位元口徑的解碼效率（perf.csv：占 4 位元計算峰值）乘 FP8 峰值，它檢驗的是「效率比例跨精度沿用」，不是 4 位元 rollout。"
      f"(7) 檢驗點都沒有 VR200 的批次口徑倍數（GB300 為 {f(gb_mult)}）；VR200 rollout 的解碼效率另乘 {f(vr_mult)}。"
      "用法：模型÷實測 &lt; 1 表示模型高估時間；rollout 時間 × 本值＝與實測一樣快時的時間。第 4 節「依實測點縮放」情境<b>只用與 rollout 同精度的點</b>：GB300 FP4、GB200 FP4、H100 FP8 各一點；VR200 以 GB300 FP4 類比；GB300 FP8 點只列為參考。</small></p>")

    # ---- 5. 等級 × 晶片 ----
    a("<h2>8. 四個等級 × 各晶片：整個強化學習的占用 GPU 小時（base）</h2>")
    a("<table><tr><th>晶片</th>" + "".join(f"<th>{lab} rollout</th><th>{lab} trainer</th><th>{lab} 比值</th>" for _, lab in TIERS) + "</tr>")
    for g in GENS:
        a(f"<tr><td>{g}</td>" + "".join(f"<td class='n'>{f(c('base', g, t, 'roll_occ_gpuh'))}</td><td class='n'>{f(c('base', g, t, 'trainer_occ_gpuh'))}</td>"
                                       f"<td class='n'>{f(c('base', g, t, 'ratio_occ'))}</td>" for t, _ in TIERS) + "</tr>")
    a("</table>")
    a("<h3>同樣的 rollout 工作量（一級、base 形狀與等待），各晶片要多少占用 GPU 小時與 GW·年</h3>"
      "<table><tr><th>晶片</th><th>占用 GPU 小時：中心（解碼效率 low–high）</th><th>GW·年：中心（low–high）</th><th>效率來源</th></tr>")
    for g in GENS:
        a(f"<tr><td>{g}</td><td class='n'>{f(c('base', g, 'Astra', 'roll_occ_gpuh'))}（{f(c('eta_low', g, 'Astra', 'roll_occ_gpuh'))}–{f(c('eta_high', g, 'Astra', 'roll_occ_gpuh'))}）</td>"
          f"<td class='n'>{f(c('base', g, 'Astra', 'roll_occ_gw_yr'))}（{f(c('eta_low', g, 'Astra', 'roll_occ_gw_yr'))}–{f(c('eta_high', g, 'Astra', 'roll_occ_gw_yr'))}）</td>"
          f"<td><small>{'perf.csv 區間（Rubin Ultra 無區間）' if g == 'RubinUltra' else 'master perf.csv 中心 v22.6、區間'}；批次引擎</small></td></tr>")
    for x, lab in NX:
        a(f"<tr><td>{lab}</td><td class='n'>{f(nx[('base', x, 'Astra', 'roll_occ_gpuh')])}（{f(nx[('low', x, 'Astra', 'roll_occ_gpuh')])}–{f(nx[('high', x, 'Astra', 'roll_occ_gpuh')])}）</td>"
          f"<td class='n'>{f(nx[('base', x, 'Astra', 'roll_occ_gw_yr')])}（{f(nx[('low', x, 'Astra', 'roll_occ_gw_yr')])}–{f(nx[('high', x, 'Astra', 'roll_occ_gw_yr')])}）</td>"
          f"<td><small>perf_nonnv（互動服務引擎，換成強化學習長度、速度下限、無快取；沒有批次口徑倍數）；效率為借用或粗校準</small></td></tr>")
    a("</table><p><small>GW 為 IT 電力口徑。trainer 側（一級 VR200）占用 " + f(c("base", "VR200", "Astra", "trainer_occ_gpuh")) + " GPU 小時；整個強化學習占用（一級 VR200）base "
      + f(c("base", "VR200", "Astra", "rl_occ_gpuh")) + "、形狀全部取低端 " + f(c("low", "VR200", "Astra", "rl_occ_gpuh")) + "、高端 " + f(c("high", "VR200", "Astra", "rl_occ_gpuh")) + " GPU 小時。</small></p>")

    # ---- 6. Assumed ----
    a("<h2>9. 只能假設或類比的格</h2><table><tr><th>模組</th><th>名稱</th><th>值</th><th>區間（標記）</th><th>說明</th></tr>")
    for mod, m in (("rl_inputs", ri), ("rl_validate", rv), ("training", rc.ext["training"])):
        for n, ent in m.inputs.items():
            if mod == "training" and n not in ("rl_tasks", "grpo_group", "rollout_ref_isl", "rollout_ref_osl", "rl_epochs", "ref_model_fwd", "rl_trainer_mfu_coef", "mfu_pre_base", "goodput"):
                continue
            for cc, row in ent["cells"].items():
                if "Assumed" not in row["tag"] and "Analogy" not in row["tag"]:
                    continue
                if mod == "training" and cc and cc[0] != "Astra":
                    continue
                rng = rng_of(row)
                a(f"<tr><td>{mod}</td><td>{esc(n)}{esc('[' + ','.join(cc) + ']') if cc else ''}</td><td class='n'>{f(row['_value'])}</td>"
                  f"<td>{rng}（{esc(row['tag'])}）</td><td><small>{esc_path(row['note_zh'][:180])}</small></td></tr>")
    a("</table>")

    # ---- 7. 離峰 ----
    occ = v["roll_occ_gpuh"][K(rc, "roll_occ_gpuh", tier="Astra", gen="VR200")]
    hi = float(ri.inputs["rl_borrow_frac"]["cells"][()]["high"])
    a("<h2>10. 離峰借用（占用量照算；可借用比例另列）</h2><p>一級 VR200（base）rollout 占用 " + f(occ) + " GPU 小時；可放在離峰閒置推論機隊上跑的比例沒有任何模型商揭露（本研究前兩輪證據筆記都沒找到），只給 0–" + f(hi)
      + "，即 0–" + f(occ * hi) + " GPU 小時（不從占用扣除）。參考：本研究估計 1 GW 服務機隊離峰閒置（時間平均）約 0.31–0.61；DeepSeek 自述夜間縮減推論節點轉研究與訓練（無比例）；DeepSeek V4 rollout 可被搶占後續跑（機制）。</p>")

    # ---- 8. 輸入來源 ----
    a("<h2>11. 輸入來源（rl_inputs）</h2><table><tr><th>名稱</th><th>值</th><th>區間</th><th>標記</th><th>來源</th></tr>")
    for n, ent in ri.inputs.items():
        for cc_, row in ent["cells"].items():
            a(f"<tr><td>{esc(n)}{esc('[' + ','.join(cc_) + ']') if cc_ else ''}<br><small>{esc(row.get('label_zh', ''))}</small></td><td class='n'>{f(row['_value'])}</td><td>{rng_of(row)}</td>"
              f"<td>{esc(row['tag'])}</td><td><small>{esc_path(row['source'])}</small></td></tr>")
    for n, fm in ri.formulas.items():
        a(f"<tr><td>{esc(n)}</td><td class='n'>{f(next(iter(ri.values[n].values())))}</td><td>見 training</td><td>跨模組引用</td><td><small>{expr(ri, n)}：{esc(fm['note'])}</small></td></tr>")
    a("</table><p><small>完整算式與輸入追溯：data/formulas/rl_compute.csv、rl_validate.csv、rl_engine_check.csv；結果：data/results/rl_*.csv。產生：python3 tools/rl_cases.py；python3 tools/rl_report_html.py。</small></p>")
    a("</body></html>")
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(P))
    print("已寫入", os.path.relpath(OUT, REPO))


if __name__ == "__main__":
    main()
