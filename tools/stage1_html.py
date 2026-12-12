"""第 1 階段各晶片產出頁 v2（給 Andy）：python3 tools/stage1_html.py → docs/reports/20261212_第1階段_各晶片產出_v2.html（v1 在 docs/reports/_舊版/）

數字全部讀自 calc 算出的結果（perf、perf_nonnv、calib_bench 模組與它們的情境重算）、
data/results/calib_fit.csv（tools/calib_fit.py）與凍結基線 tests/calc/baseline_v22_6/（改前）。
本檔不寫死任何參數；只有文字、顯示格式與下列顯示用的位數換算：
- 每 GW 每年 token 在結果表的單位是「百萬 token」，顯示時換成「萬兆 token」（1 萬兆＝10^16 token＝10^10 百萬 token），
每個數字旁的連結指向 perf／perf_nonnv 檢視頁的算式與輸入追溯（tools/calc_html.py 產生）。
"""
import csv
import html
import math
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402
from tools.calc_html import CSS, fmt  # noqa: E402

OUT = os.path.join(REPO, "docs", "reports", "20261212_第1階段_各晶片產出_v2.html")
VP = "20261212_perf_文字資料庫_檢視.html"
VX = "20261212_perf_nonnv_文字資料庫_檢視.html"
VB = "20261212_calib_bench_文字資料庫_檢視.html"
VV = "20261212_calib_vp_文字資料庫_檢視.html"
# 顯示用位數換算：1 萬兆＝10^16 token＝10^10 百萬 token
JING_PER_MTOK = 10 ** 10
TIERS = [("Astra", "一級"), ("Sol", "二級"), ("Terra", "三級"), ("Luna", "四級")]
NV = ["VR200", "GB300", "GB200", "H100"]
LABEL = {"VR200": "VR200 NVL72", "GB300": "GB300 NVL72", "GB200": "GB200 NVL72", "H100": "H100",
         "TPUv7": "TPU v7 Ironwood", "Trn3": "Trainium3", "Trn2": "Trainium2", "RU": "Rubin Ultra"}


def esc(x):
    return html.escape(str(x))


UNREACH = {"TTFT 不可達": "達不到首 token 時間", "SLO 不可達": "達不到每用戶速度要求"}


def jing(v):
    return esc(UNREACH.get(v, v)) if isinstance(v, str) else f"{v / JING_PER_MTOK:,.2f}"


def num(v):
    if isinstance(v, str):
        return esc(UNREACH.get(v, v))
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.3g}"


def rng(lo, hi, f):
    return f"{f(lo)}–{f(hi)}"


def pct(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return "—"
    return f"{(b / a - 1) * 100:+.1f}%"


def link(page, name, text):
    return f"<a href='{page}#f-{name}' title='點開看算式與輸入來源'>{text}</a>"


def case_values(m):
    out = {}
    for case in m.CASES:
        out[case] = m.compute(overrides=m.case_overrides(case)[0])
    m.compute()
    return out


def tag_of(m, name, key):
    return m.inputs[name]["cells"][(key,)]["tag"]


def build():
    perf = load("perf", REPO)
    pc = case_values(perf)
    base_m = load("perf", REPO, inputs_dir=os.path.join(REPO, "tests", "calc", "baseline_v22_6"))
    before = base_m.compute()
    nx = load("perf_nonnv", REPO)
    xc = case_values(nx)
    cb = load("calib_bench", REPO)
    cv = cb.compute()
    with open(os.path.join(REPO, "data", "results", "calib_fit.csv"), encoding="utf-8") as f:
        FIT = list(csv.DictReader(f))
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as f:
        PTNOTE = {r["key"]: r["note_zh"] for r in csv.DictReader(f) if r["dim"] == "pt"}

    def fit(section, group, bchip, metric, pt=""):
        for r in FIT:
            if (r["section"], r["group"], r["bchip"], r["metric"], r["pt"]) == (section, group, bchip, metric, pt):
                return float(r["value"])
        return None

    P = perf.inputs
    S = perf.values

    # ---------------------------------------------------------------- 每格的 base／low／high
    def nvcell(metric, chip, tier):
        return tuple(pc[c][metric][(chip, tier)] for c in ("base", "low", "high"))

    def rucell(metric, tier):
        return tuple(pc[c][metric + "_ru"][(tier,)] for c in ("base", "low", "high"))

    def X(vals, name, **c):
        return vals[name][tuple(c[d] for d in nx.dims_of(name))]

    def nxcell(metric, key, tier):
        if key == "TPUv7":
            return tuple(X(xc[c], metric, chip_x="TPUv7", tier=tier) for c in ("base", "low", "high"))
        return (X(xc["base"], f"nx_{metric}_mid", nx_chip=key, tier=tier),
                X(xc["low"], f"nx_{metric}_lo", nx_chip=key, tier=tier), X(xc["high"], f"nx_{metric}_hi", nx_chip=key, tier=tier))

    analogy = {"VR200", "RU", "Trn3", "Trn2"}
    umax = cb.inputs["fit_max_user_tps"]["cells"][()]["_value"]
    with open(os.path.join(REPO, "data", "results", "calib_vp_eval.csv"), encoding="utf-8") as f:
        EV = list(csv.DictReader(f))

    def ev(section, chip, metric, vp="", set_="fit4"):
        for r in EV:
            if (r["section"], r["chip"], r["metric"], r["vp"], r["set"]) == (section, chip, metric, vp, set_):
                return r["value"]
        return None

    vpm = load("calib_vp", REPO)
    vpv = vpm.compute()

    def npass_wo(set_, chips=None):
        n_ = 0
        t_ = 0
        for k in vpm.dim_keys["vp"]:
            c_ = vpm.dim_map[("vp", k)]["chip"]
            if k.startswith("v4p_") or not vpm.inputs["vp_count"]["cells"][(k,)]["_value"]:
                continue
            if chips and c_ not in chips:
                continue
            t_ += 1
            n_ += ev("point", c_, "status", k, set_) == "通過"
        return n_, t_

    def what_if(chip, eta, lat, tier="Sol"):
        v = perf.compute(overrides={"calib_eta_d": {(chip,): eta}, "calib_layer_lat_us": {(chip,): lat}})
        out = v["tok_gw_year"][(chip, tier)]
        perf.compute()
        return out

    h = ["<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'><title>第 1 階段：各晶片產出 v2</title>"
         f"<style>{CSS} .big td{{font-size:13px}} .note{{font-size:12px;color:#555}} td.an{{background:#e8eefc}}</style></head><body>"]
    h.append("<h1>第 1 階段：八種晶片的每 GW 產出（v2，2026-12-12）</h1>")
    h.append("<p class=muted>數字由 repo 的文字資料庫程式算出：perf（NVIDIA 四顆）、perf_nonnv（TPU v7、Trainium3、Trainium2）、"
             "calib_vp（v22.6 既有的效能驗證點）。Rubin Ultra 也由 perf 算（v2 新增）。"
             f"每個數字的算式與輸入來源：<a href='{VP}'>perf 檢視頁</a>、<a href='{VX}'>perf_nonnv 檢視頁</a>、"
             f"<a href='{VB}'>校準台檢視頁</a>、<a href='{VV}'>驗證點檢視頁</a>；表頭的連結直接跳到該算式。"
             "區間是情境重算：解碼效率與每層延遲成對使用（悲觀情境兩者都取 low 組、樂觀都取 high 組；各組來源見「改前對改後」表下），非 NVIDIA 另含每顆攤功率的區間；不是機率區間。</p>")

    # ---------------------------------------------------------------- 結論
    g = {c: nvcell("tok_gw_year", c, "Sol") for c in NV}
    R4 = {c: (fit("recommend", "r1z4", c, "eta_d_base"), fit("recommend", "r1z4", c, "layer_lat_us_base")) for c in ("GB300", "GB200")}
    R8 = {c: (fit("recommend8", "r1z", c, "eta_d_base"), fit("recommend8", "r1z", c, "layer_lat_us_base")) for c in ("GB300", "GB200", "H100")}
    npass = {s_: float(ev("summary", "", "n_pass", set_=s_)) for s_ in ("old", "fit8", "fit4")}
    ncount = float(ev("summary", "", "n_count", set_="old"))
    with open(os.path.join(REPO, "data", "results", "perf_nonnv_eta8.csv"), encoding="utf-8") as f:
        E8 = list(csv.DictReader(f))

    def e8(case, name, key="", tier=""):
        """回傳（改值前＝若仍按 4 位元峰值比例借用, 現行＝8 位元等價基準）。"""
        for r in E8:
            if (r["case"], r["name"], r["key"], r["tier"]) == (case, name, key, tier):
                return tuple(None if not x else (x if not x[0].isdigit() else float(x)) for x in (r["value"], r["value_current"]))
        return None
    V0 = nx.values
    fac8, pr8, mr8 = V0["eta8_factor"][()], V0["eta8_peak_ratio"][()], V0["eta8_meas_ratio"][()]
    y4, y8 = V0["eta8_tps_fp4"][()], V0["eta8_tps_fp8"][()]
    assert e8("", "eta8_factor")[0] == fac8, "對照檔的倍數與 perf_nonnv 不符"
    xu = V0["eta8_x_user_tps"][()]
    p71, p94 = "r1fp8_GB300_071", "r1fp8_GB300_094"
    ed_old = nx.inputs["calib_eta_d"]["cells"][("Trn3",)]["_value"]
    ed_new = ed_old * V0["eta_basis_x"][("Trn3",)]

    def chg(k_, t_):
        m_, l_, u_ = e8("base", "nx_tok_gw_year_mid", k_, t_), e8("low", "nx_tok_gw_year_lo", k_, t_), e8("high", "nx_tok_gw_year_hi", k_, t_)
        def one(j):
            if isinstance(m_[j], str):
                return f"{jing(m_[j])}（上緣 {jing(u_[j])}）"
            return f"{jing(m_[j])}（{rng(l_[j], u_[j], jing)}）"
        return one(0), one(1), pct(m_[0], m_[1])
    h.append("<h2>結論</h2><ol>")
    s3, s2 = chg("Trn3", "Sol"), chg("Trn2", "Sol")
    h.append("<li><b>2026-12-12 改值：非 NVIDIA 借用效率改 8 位元等價基準</b>（Andy 2026-12-12 21:49 決定）。"
             f"Trainium3 與「Trainium2 借 GB300」借用的 GB300 解碼效率，原本是「占 GB300 4 位元峰值的比例」{ed_old * 100:.2f}%，"
             f"改成「占 8 位元峰值的比例」{ed_new * 100:.2f}%（乘 {fac8:.3f} 倍，Derived）。"
             f"二級每 GW 每年：Trainium3 {s3[0]} → <b>{s3[1]}</b> 萬兆 token（{s3[2]}）；Trainium2（兩值合併）{s2[0]} → <b>{s2[1]}</b>（{s2[2]}）。"
             "各等級的改前改後見「改值前後對照」表。NVIDIA 四顆、Rubin Ultra、TPU v7 沒有動。理由：與 NVIDIA 晶片「效率要寫明以哪個精度的峰值為基準」同一原則（Trainium3 的 4 位元峰值與 8 位元相同、Trainium2 只有 8 位元）。"
             "這是依原則改基準，不是新證據：倍數只有一條證據路徑（InferenceX，同一發布者），兩個吞吐值都是由實測點內插，而且把記憶體與軟體因素也算進效率差，所以只是量級。</li>")
    h.append("<li><b>NVIDIA 四顆的中心值都維持 v22.6，只有區間變了。</b>"
             "二級（Sol 參考規格）每 GW 每年："
             + "、".join(f"{LABEL[c]} {jing(g[c][0])} 萬兆 token" + ("（萬兆＝10 的 16 次方）" if c == NV[0] else "") + f"（{rng(g[c][1], g[c][2], jing)}）" for c in NV)
             + "。GB300、GB200 的下緣等於中心值，原因見「改前對改後」表下說明；不代表沒有下行風險。VR200 是 Analogy（沿用 GB300），中心值只供下游計算。</li>")
    h.append("<li><b>GB300、GB200 改在 4 位元（perf 實際用的精度）直接校準</b>（InferenceX R1 8K/1K FP4 原始點，每用戶 ≤125 tok/s 各 3 點）。"
             "擬合殘差很小（" + "、".join(f"{c} {float(ev('stop_rule', c, 'resid4')):.3f}" for c in ("GB300", "GB200")) + "；但 3 點擬 2 個參數，只剩 1 點可檢驗），"
             f"但在 v22.6 的既有驗證點上通過項數比舊參數少（全部 {ncount:.0f} 點：舊參數 {npass['old']:.0f} 項、4 位元擬合 {npass['fit4']:.0f} 項、8 位元擬合 {npass['fit8']:.0f} 項；"
             f"扣掉舊參數自己的 2 個校準點：{npass_wo('old')[1]} 點中 {npass_wo('old')[0]}／{npass_wo('fit4')[0]}／{npass_wo('fit8')[0]}）。"
             "依本段寫定的停損規則（規則與結果在同一次提交，無法從紀錄證明是先寫的），兩顆都<b>不寫回</b>：中心值維持 v22.6，4 位元擬合只拿來放寬區間的上緣。"
             f"若寫回，二級每 GW 會是 GB300 {jing(what_if('GB300', *R4['GB300']))}、GB200 {jing(what_if('GB200', *R4['GB200']))} 萬兆 token。"
             "維持 v22.6 是依停損規則「證據不足以改就不改」，不是新證據證明 v22.6 正確（v22.6 的中心值怎麼來的，見總表證據欄）。</li>")
    h.append(f"<li><b>H100 中心值不動，區間變寬</b>：{rng(g['H100'][1], g['H100'][2], jing)} 萬兆 token（二級）。"
             "InferenceX 的四點說 H100 比舊值弱很多，活頁簿三個獨立 Hopper 點卻說舊模型已經偏低；兩組證據方向相反，分不出來。"
             "上緣來自 V22：那是 H200（記憶體頻寬比 H100 大）、批次口徑（不限每用戶速度）的點，所以只是寬鬆的上限。</li>")
    h.append("<li><b>8 位元校準不能直接套到 4 位元</b>（上一版草稿曾把 8 位元的校準直接套到 4 位元，已撤回）：同晶片同模型，GB200 的 4 位元對 8 位元峰值比 2、吞吐比 2.31；"
             "GB300 峰值比 3、吞吐比只有 2.19（都是由實測點內插的同互動度值；上一輪獨立核對 P1-V 的計算，互動度 93 tok/s/user）。所以 8 位元擬合的效率比例拿到 4 位元會高估 GB300。</li>")
    t = nxcell("tok_gw_year", "TPUv7", "Sol")
    t3 = nxcell("tok_gw_year", "Trn3", "Sol")
    t2 = nxcell("tok_gw_year", "Trn2", "Sol")
    B0 = xc["base"]
    a3 = tuple(X(xc[c], "tok_gw_year", chip_x="Trn3", tier="Sol") for c in ("base", "low", "high"))
    b3lo = xc["low"]["trn3_b_tok_gw_year_lo"][("Sol",)]
    assert t3[0] == a3[0] and t3[1] == min(a3[1], b3lo) and t3[2] == xc["high"]["trn3_b_tok_gw_year_hi"][("Sol",)], "Trainium3 區間的來源與頁面文字不符"
    lo_by_b = t3[1] == b3lo and b3lo < a3[1]
    pw = {k: {"lo": float(nx.inputs["cand_power_kw_per_chip"]["cells"][(k,)]["low"]),
              "hi": float(nx.inputs["cand_power_kw_per_chip"]["cells"][(k,)]["high"]), "tag": nx.inputs["cand_power_kw_per_chip"]["cells"][(k,)]["tag"]}
          for k in ("TPUv7", "Trn3")}
    h.append(f"<li><b>TPU v7（粗校準）：</b>二級每 GW 每年 {jing(t[0])} 萬兆 token（{rng(t[1], t[2], jing)}）。"
             f"效率只有兩個發布點，上緣沒有資料；上緣 {jing(t[2])} 只反映每顆攤功率取下緣 0.99 kW（每 GW 可裝較多顆），每顆每秒的上緣等於中心值。"
             "區間不含 Qwen3.5 架構（Assumed）的不確定。</li>")
    h.append(f"<li><b>Trainium3（沒有同口徑實測）：</b>二級每 GW 每年中心值 {jing(t3[0])} 萬兆 token（Analogy，只是讓下游能算），區間 {rng(t3[1], t3[2], jing)}。"
             f"中心值＝甲法（借 GB300 校準後的效率、按 8 位元等價基準換算後由下而上算）。"
             + (f"下緣 {jing(t3[1])}＝乙法在悲觀情境（GB300 悲觀組＝v22.6 中心值、每顆功率 {pw['Trn3']['hi']:g} kW）的值，甲法在同一情境是 {jing(a3[1])}；" if lo_by_b
                else f"下緣 {jing(t3[1])}＝甲法配每顆功率 {pw['Trn3']['hi']:g} kW；") +
             f"上緣 {jing(t3[2])}＝乙法在樂觀情境（GB300 樂觀參數、每顆功率 {pw['Trn3']['lo']:g} kW）的值，甲法在同一情境是 {jing(a3[2])}。"
             f"乙法（AgentX 同表每顆 {B0['trn3_rel_lo'][()]:.2f}–{B0['trn3_rel_hi'][()]:.2f} 倍 × GB300 模型值）只是量級參考（base 情境 {rng(B0['trn3_b_tok_gw_year_lo'][('Sol',)], B0['trn3_b_tok_gw_year_hi'][('Sol',)], jing)}），"
             f"所以區間兩端超出甲法的部分（下緣 {jing(t3[1])} 對甲法 {jing(a3[1])}、上緣 {jing(t3[2])} 對甲法 {jing(a3[2])}）都只有量級意義。"
             f"只用甲法時二級區間是 {rng(a3[1], a3[2], jing)}；區間兩端要不要由乙法決定是待判斷事項（改值後下緣也改由乙法決定），現行區間暫不動（2026-12-12 決定維持兩法包絡）。"
             "乙法的口徑：GLM-5.3 FP4、AgentX（代理式長對話）、含快取命中的輸入、P90 互動度，Trainium3 在 144–188 tok/s/user 對 GB300 在 168。"
             f"改值前（借用效率仍按 4 位元峰值比例）二級是 {s3[0]}。"
             "缺：Trainium3 在 8K/1K 口徑的實測點、每顆功耗（每顆功率是 Analogy，見總表下）。</li>")
    h.append(f"<li><b>Trainium2（沒有任何推論實測）：</b>二級每 GW 每年，借 GB300 與借 H100 兩個值的包絡 {rng(t2[1], t2[2], jing)} 萬兆 token（中心值 {jing(t2[0])}，Analogy）。"
             f"借 GB300 那一值已按 8 位元等價基準換算；借 H100 那一值本來就是 8 位元基準。改值前二級是 {s2[0]}。中心值是兩值的幾何平均，只有一值變，所以中心值只動約一半。"
             "缺：Trainium2 的推論實測點；精度只有 FP8，沒有 4 位元。</li>")
    ru = rucell("tok_gw_year", "Sol")
    rum = load("calib_v22", REPO).inputs["ce_eta_d_mult"]["cells"][("RubinUltra",)]
    h.append(f"<li><b>Rubin Ultra（v2 新增；沒有任何實測）：</b>二級每 GW 每年 {jing(ru[0])} 萬兆 token（Analogy）。"
             f"效率與每層延遲沿用 GB300 的 v22.6 校準值乘 {rum['_value']:g}（{S['calib_eta_d_ru'][()] * 100:.2f}%，占 4 位元峰值 {S['peak_pf_ru'][()]:g} PF 的比例；{S['calib_layer_lat_us_ru'][()]:.0f} µs；與 VR200 中心值相同），不是 Rubin Ultra 自己的校準；"
             f"v22.6 的效率倍數原有區間 {float(rum['low']):g}–{float(rum['high']):g}，但沒有接進情境，"
             "perf 沒有替它設區間（low、high 情境都等於中心值），所以本頁<b>沒有獨立區間</b>。"
             f"它不確定的程度至少與 VR200 相同（VR200 二級 {rng(g['VR200'][1], g['VR200'][2], jing)}），請以此為參考，不要把單一數字當準。缺：Rubin Ultra 的任何推論實測點。</li>")
    h.append("</ol>")
    h.append("<h2>名詞</h2><p class=note>MTP（多 token 預測）＝每步先猜幾個 token 再一次驗證的加速法，「草稿數」是每步猜幾個；"
             "殘差＝模型值與實測值在對數上的平均差距（0.01 約等於 1%）；V4-Pro、R1＝DeepSeek 的兩個模型；InferenceX＝SemiAnalysis 發布的推論跑測；"
             "AgentX＝InferenceX 的代理式長對話情境；V1–V22＝v22.6 活頁簿既有的效能驗證點編號（活頁簿 Checks 頁 V 節）；P1-V＝上一輪的獨立核對；"
             "T-A、T-B＝TPU v7 文章的兩個發布點；T-F＝SemiAnalysis 程式庫裡的測試資料（不是正式發布值，頁面也稱「測試夾具」）；"
             "prefill＝讀入輸入的階段；Hopper＝H100、H200、H800 這一代；8 位元、4 位元＝計算與權重的精度（FP8、FP4）；"
             "情境 low／high＝把校準參數同時推到悲觀或樂觀那一組重算，不是機率區間；base 情境＝三個情境的中間那個（全部用中心值）；"
             "包絡＝取各算法、各情境的最低到最高；MLPerf、LMSYS、vLLM、SGLang、TensorRT-LLM＝跑測或推論軟體的名稱；NVL72＝72 顆一櫃；"
             "8K/1K＝輸入 8,192、輸出 1,024 token；MXFP4、MXFP8、NVFP4＝不同廠商的 4 位元、8 位元格式；"
             "8 位元等價基準＝把效率寫成「占 8 位元峰值的比例」（2026-12-12 起非 NVIDIA 借用效率採用）。</p>")
    h.append("<h2>這一版最不確定的事</h2><ol>")
    h.append("<li><b>草稿數未知。</b>InferenceX 的點全是 MTP 配置，但沒寫草稿數。草稿 1、3、5 三種假設擬合得一樣好，參數的絕對值卻不同。</li>")
    h.append("<li><b>H100 兩組證據方向相反，所以中心值沒動。</b>InferenceX 四點形狀不規則、留一點交叉驗證不穩；活頁簿三個獨立 Hopper 點方向相反。</li>")
    h.append("<li><b>擬合點全部來自同一個發布者（SemiAnalysis），而且「每用戶 ≤125 tok/s」這個擬合範圍是看過資料後才定的。</b></li>")
    h.append("<li><b>校準用的模型與四個等級的參考架構不同。</b>校準用 DeepSeek-R1（啟用 37B、全注意力）；四個等級是 13–180B、部分層壓縮注意力。</li>")
    h.append("<li><b>非 NVIDIA 晶片借用 NVIDIA 的效率。</b>TPU v7 只有兩點粗校準；Trainium3、Trainium2 沒有同口徑實測。"
             f"2026-12-12 起借用的效率按 8 位元等價基準換算（倍數 {fac8:.3f}）。這個倍數把 GB300 4 位元對 8 位元的吞吐差距全部算成效率差；"
             "實際上還混有記憶體（4 位元權重 bytes 減半）與軟體因素，所以只是量級。倍數只有一條證據路徑（InferenceX，同一發布者），"
             "兩個吞吐值也都是由實測點內插。Trainium3 該用哪個基準，資料本身分不出來（它的 4 位元與 8 位元峰值相同）；改值是依「效率要寫明峰值基準」的原則決定，不是新證據。"
             f"若仍按 4 位元峰值比例借用，Trainium3 二級是 {s3[0]}、Trainium2 合併 {s2[0]}（見「改值前後對照」表）。"
             "重判條件：出現 Trainium3 或 Trainium2 在 8K/1K 口徑的實測點時，改用自己的校準，不再借用。</li></ol>")

    # ---------------------------------------------------------------- 總表
    pt = perf.inputs
    cond = "；".join(f"{lab}（{t_}）：輸入 {pt['isl']['cells'][(t_,)]['_value']:,.0f}、輸出 {pt['osl']['cells'][(t_,)]['_value']:,.0f} token、"
                    f"速度要求 {S['slo_tps'][(t_,)] if 'slo_tps' in S else 0:.1f} tok/s/用戶"
                    for t_, lab in TIERS)
    h.append("<h2>總表：每 GW 每年 token（八種晶片 × 四個等級）</h2>")
    h.append(f"<p class=note>測試條件（perf 的參考任務）：{esc(cond)}；快取命中 {pt['cache_hit']['cells'][()]['_value'] * 100:.0f}%；"
             f"MTP 草稿 {pt['mtp_drafts']['cells'][()]['_value']:.0f} 個；1 GW＝IT 電力；100% 利用率。等級對應的是參考規格（Astra／Sol／Terra／Luna），不是特定公司的模型。"
             "Analogy 的格用淡藍底（見表下說明）。</p>")
    h.append("<table class=big><tr><th class=l>晶片</th><th class=l>等級</th>"
             f"<th>{link(VP, 'tok_gw_year', '每 GW 每年')}<br>萬兆 token（10 的 16 次方）<br>中心值（low–high）</th>"
             f"<th>{link(VP, 'tok_per_chip_s', '每顆每秒')}<br>token／秒／顆<br>中心值（low–high）</th>"
             f"<th>{link(VP, 'tok_per_mw_s', '每 MW 每秒')}<br>token／秒／MW<br>中心值（low–high）</th>"
             f"<th>{link(VP, 'tok_per_kwh', '每度電')}<br>token／kWh<br>中心值（low–high）</th><th class=l>證據</th></tr>")

    def row(label, cells, ev, is_an):
        first = True
        for (t_, lab) in TIERS:
            gw, cs, mw, kw = cells(t_)
            cl = " class=an" if is_an else ""

            def br(x, f=num):
                if not isinstance(x[0], str) and x[0] == x[1] == x[2] and is_an:
                    return f"{f(x[0])}（無獨立區間）"
                if isinstance(x[0], str):
                    return f"{f(x[0])}（上緣 {f(x[2])}）"
                return f"{f(x[0])}（{rng(x[1], x[2], f)}）"
            h.append(f"<tr><td class=l>{label if first else ''}</td><td class=l>{lab}</td><td{cl}>{br(gw, jing)}</td>"
                     f"<td{cl}>{br(cs)}</td><td{cl}>{br(mw)}</td><td{cl}>{br(kw)}</td><td class=l>{ev if first else ''}</td></tr>")
            first = False

    evid = {"GB300": "中心值＝v22.6：用 DeepSeek V4-Pro 的 2 個實測點恰好解出兩個參數（沒有多餘的點可檢驗；這兩點標為 4 位元，精度尚未回查原頁）；上緣＝4 位元擬合（3 點、同一發布者），未通過寫回停損",
          "GB200": "中心值＝v22.6：GB300 的效率 × 1.15（v22.6 的假設倍數，不是 GB200 自己的校準）；上緣＝4 位元擬合（3 點、同一發布者），未通過寫回停損",
          "H100": "中心值＝v22.6：GB300 的效率 × 1.2、每層延遲 × 1.5（v22.6 的假設倍數，不是 H100 自己的校準）；標記 Derived／Assumed：這兩個倍數是 Assumed，區間兩端是 Derived；下緣＝8 位元擬合（4 點、同一發布者，形狀不規則）；上緣＝讓 H200 批次口徑點（V22）對上實測所需的效率",
          "VR200": "Analogy：沿用 GB300 校準值；缺 VR200 的 8K/1K 實測點",
          "TPUv7": f"粗校準（2 點恰好解；Qwen3.5 架構 Assumed）；效率以 FP8 峰值 {nx.values['peak_pf'][('TPUv7',)]:g} PF 計",
          "Trn3": f"沒有同口徑資料：甲、乙兩法包絡（上下緣都是乙法；改值前下緣是甲法）；效率借自 GB300，2026-12-12 起按 8 位元等價基準換算（GB300 4 位元峰值比例 × {fac8:.3f}），套在 Trainium3 的 MXFP4 峰值 {nx.values['peak_pf'][('Trn3',)]:g} PF（與 MXFP8 相同）上；缺 8K/1K 實測點、每顆功耗",
          "RU": f"Analogy：效率與延遲沿用 GB300 的 v22.6 校準值（占 4 位元峰值的比例；數值同 VR200 中心值），不是自己的校準；沒有區間；峰值 {S['peak_pf_ru'][()]:g} PF（4 位元）；缺任何實測點",
          "Trn2": f"沒有任何推論實測：借 GB300、借 H100 兩值包絡；只有 FP8（峰值 {nx.values['peak_pf'][('Trn2g',)]:g} PF）；借 GB300 的效率 2026-12-12 起按 8 位元等價基準換算（× {fac8:.3f}），借 H100 的本來就是 8 位元基準"}
    for c in NV:
        row(LABEL[c], lambda t_, c=c: tuple(nvcell(mm, c, t_) for mm in ("tok_gw_year", "tok_per_chip_s", "tok_per_mw_s", "tok_per_kwh")),
            evid[c], c in analogy)
    row(LABEL["RU"], lambda t_: tuple(rucell(mm, t_) for mm in ("tok_gw_year", "tok_per_chip_s", "tok_per_mw_s", "tok_per_kwh")), evid["RU"], True)
    for k in ("TPUv7", "Trn3", "Trn2"):
        row(LABEL[k], lambda t_, k=k: tuple(nxcell(mm, k, t_) for mm in ("tok_gw_year", "tok_per_chip_s", "tok_per_mw_s", "tok_per_kwh")),
            evid[k], k in analogy)
    h.append("</table>")
    cpg = {k: nx.values["nx_chips_per_gw"][(k,)] for k in ("TPUv7", "Trn3", "Trn2")}
    h.append("<p class=note>每 GW 顆數："
             + "、".join(f"{LABEL[c]} {S['racks_per_gw'][(c,)] * S['gpus_per_rack'][(c,)]:,.0f}" for c in NV)
             + f"、Rubin Ultra {S['racks_per_gw_ru'][()] * S['gpus_per_rack_ru'][()]:,.0f}" + "（perf：活頁簿 DC_Cost 的機架數 × 每架顆數）；"
             + "、".join(f"{LABEL[k]} {cpg[k]:,.0f}" for k in cpg)
             + f"（{link(VX, 'chips_per_gw', 'perf_nonnv')}：1 GW ÷ 每顆攤功率；TPU v7 每顆攤 "
             f"{nx.values['power_kw_per_chip'][('TPUv7',)]:.4g} kW（{esc(pw['TPUv7']['tag'])}，{pw['TPUv7']['lo']:.2f}–{pw['TPUv7']['hi']:.2f} kW；Google 未公布單顆功率，由 pod 總功率攤）、"
             f"Trainium3 {nx.values['power_kw_per_chip'][('Trn3',)]:.3g} kW（{esc(pw['Trn3']['tag'])}，{pw['Trn3']['lo']:.2f}–{pw['Trn3']['hi']:.2f} kW；全攤，含主機與網路；AWS 未公布，各家說法 0.5–1 kW 互相衝突、口徑未查）、"
             f"Trainium2 {nx.values['power_kw_per_chip'][('Trn2g',)]:.3g} kW＝每櫃 27 kW ÷ 32 顆）。"
             "每度電＝1 kWh 的 IT 電力額度（與每 GW 同口徑），不是實際平均用電。"
             "「達不到首 token 時間」＝首 token 時間超過該等級上限（Trainium2 借 H100 時連 prefill 效率一起借，代表「軟體成熟度與 H100 同級」，一級做不到）。</p>")
    h.append("<p class=note><span style='background:#e8eefc'>　淡藍底　</span>＝Analogy：這顆晶片沒有自己的同口徑實測，效率沿用別顆晶片；"
             "中心值只是讓下游模型能算的數，請以區間為主。VR200 的中心值＝沿用 GB300 校準值算出；Rubin Ultra＝沿用 GB300 的 v22.6 校準值，沒有區間（「無獨立區間」不代表確定，見結論）；Trainium3＝甲法（乙法不進中心值，但區間下緣、上緣分別是乙法在悲觀、樂觀情境的值）；"
             "Trainium2＝借 GB300、借 H100 兩值的幾何平均（一級借 H100 做不到，所以中心值也寫做不到）。"
             "Trainium2 借 GB300 那一值的下緣等於中心值（跟著 GB300），不涵蓋「跨晶片借用」本身的不確定，這部分靠與借 H100 那一值並列取包絡來補。TPU v7 的中心值＝粗校準值。</p>")

    # ---------------------------------------------------------------- 附：Trainium3、Trainium2 各法
    h.append("<h3>附表：Trainium3、Trainium2 各算法的值（每 GW 每年，萬兆 token＝10 的 16 次方；base 情境）</h3>")
    h.append("<table><tr><th class=l>算法</th>" + "".join(f"<th>{lab}</th>" for _, lab in TIERS) + "<th class=l>做法</th></tr>")
    B = xc["base"]
    h.append("<tr><td class=l>Trainium3 甲法</td>" + "".join(f"<td>{jing(X(B, 'tok_gw_year', chip_x='Trn3', tier=t_))}</td>" for t_, _ in TIERS)
             + f"<td class=l>{link(VX, 'eta_d', '借 GB300 校準後的效率、按 8 位元等價基準換算後直接算')}（{esc(tag_of(nx, 'calib_eta_d', 'Trn3'))}）</td></tr>")
    h.append("<tr><td class=l>Trainium3 乙法</td>" + "".join(
        f"<td>{rng(B['trn3_b_tok_gw_year_lo'][(t_,)], B['trn3_b_tok_gw_year_hi'][(t_,)], jing)}</td>" for t_, _ in TIERS)
             + f"<td class=l>{link(VX, 'trn3_b_tok_gw_year_lo', 'AgentX 同表每顆比值')} {B['trn3_rel_lo'][()]:.2f}–{B['trn3_rel_hi'][()]:.2f} 倍 × GB300 模型值；將就的方法（口徑不同）</td></tr>")
    for k, lab in (("Trn2g", "Trainium2 借 GB300"), ("Trn2h", "Trainium2 借 H100")):
        h.append(f"<tr><td class=l>{lab}</td>" + "".join(f"<td>{jing(X(B, 'tok_gw_year', chip_x=k, tier=t_))}</td>" for t_, _ in TIERS)
                 + f"<td class=l>{esc(tag_of(nx, 'calib_eta_d', k))}；FP8 峰值 {nx.values['peak_pf'][(k,)]:g} PF、權重 {nx.values['spec_expert_bpp'][(k,)]:g} B/參數"
                 + (f"；借來的效率按 8 位元等價基準換算（× {fac8:.3f}）後套在 Trainium2 的 FP8 峰值上（改值前後見對照表）" if k == "Trn2g" else "；H100 的效率本來就以 FP8 峰值計") + "</td></tr>")
    h.append("</table>")
    h.append("<p class=note>本附表只列 base 情境。Trainium3 甲法在悲觀、樂觀情境的二級值："
             f"{jing(a3[1])}、{jing(a3[2])}；乙法在樂觀情境的上端 {jing(xc['high']['trn3_b_tok_gw_year_hi'][('Sol',)])} 就是總表的區間上緣。</p>")

    # ---------------------------------------------------------------- 改值前後對照
    h.append("<h3>改值前後對照：借用效率的基準（2026-12-12 改值）</h3>")
    h.append(f"<p class=note><b>倍數怎麼來</b>：{fac8:.3f}＝峰值比 ÷ 吞吐比，兩邊都是 GB300。"
             f"峰值比＝{link(VX, 'eta8_peak_ratio', 'GB300 4 位元峰值 ÷ 8 位元峰值')}＝{perf.values['peak_pf'][('GB300',)]:g} ÷ {cv['b_peak_fp8_pf'][('GB300',)] if 'b_peak_fp8_pf' in cv else cb.inputs['b_peak_fp8_pf']['cells'][('GB300',)]['_value']:g} PF＝{pr8:g}（兩者都是 NVIDIA 公布的規格；4 位元峰值在 perf 輸入標 {esc(tag_of(perf, 'peak_pf', 'GB300'))}（活頁簿依精度選取的算式），8 位元峰值標 {esc(cb.inputs['b_peak_fp8_pf']['cells'][('GB300',)]['tag'])}）。"
             f"吞吐比＝{link(VX, 'eta8_meas_ratio', '同互動度 ' + format(xu, 'g') + ' tok/s/user 的每顆吞吐，4 位元 ÷ 8 位元')}＝{y4:,.0f} ÷ {y8:,.0f}＝{mr8:.3f}；"
             f"兩者都是由實測點內插（InferenceX，Interested-party（SemiAnalysis））：4 位元的 {y4:,.0f} 是 InferenceX 的 FP4 內插點，"
             f"8 位元的 {y8:,.0f} 由 {cv['slo_tps'][(p71,)]:g} tok/s/user（{cv['meas_tps'][(p71,)]:,.0f}）與 {cv['slo_tps'][(p94,)]:g} tok/s/user（{cv['meas_tps'][(p94,)]:,.0f}）兩點內插（吞吐取對數、互動度取線性）。"
             "<b>限制</b>：這個倍數把 GB300 4 位元對 8 位元的吞吐差距全部算成效率差；實際上還混有記憶體（權重 bytes 減半）與軟體因素，所以只是量級。只有一條證據路徑（同一發布者），沒有區間。"
             "三個情境都乘同一倍數，延遲不動；Trainium2 借 H100 那一值本來就是 8 位元基準，不動。"
             "對照情境定義在 data/cases/perf_nonnv_eta8.csv，結果在 data/results/perf_nonnv_eta8.csv（tools/stage1_eta8.py 以計算器重算）。</p>")
    h.append("<table><tr><th class=l>晶片</th><th class=l>等級</th><th>改值前（4 位元峰值比例）<br>中心值（區間）</th><th>現行（8 位元等價基準）<br>中心值（區間）</th><th>中心值變動</th></tr>")
    for k_, lab_ in (("Trn3", "Trainium3"), ("Trn2", "Trainium2（兩值合併）")):
        for i, (t_, lab) in enumerate(TIERS):
            a_, b_, c_ = chg(k_, t_)
            h.append(f"<tr><td class=l>{lab_ if i == 0 else ''}</td><td class=l>{lab}</td><td>{a_}</td><td>{b_}</td><td>{c_}</td></tr>")
    h.append("</table>")
    rows8 = []
    for k_ in ("Trn3", "Trn2"):
        for t_, lab in TIERS:
            m_, l_, u_ = e8("base", "nx_tok_gw_year_mid", k_, t_), e8("low", "nx_tok_gw_year_lo", k_, t_), e8("high", "nx_tok_gw_year_hi", k_, t_)
            if not isinstance(u_[1], str) and not isinstance(u_[0], str) and u_[1] > u_[0]:
                rows8.append(f"{LABEL[k_]} {lab}上緣 {jing(u_[0])} → {jing(u_[1])}")
            if not isinstance(l_[1], str) and not isinstance(l_[0], str) and l_[1] > l_[0]:
                rows8.append(f"{LABEL[k_]} {lab}下緣 {jing(l_[0])} → {jing(l_[1])}")
    h.append("<p class=note>讀法：Trainium3 的區間上緣不變（由乙法決定，乙法不用借來的效率）；下緣變成由乙法決定（甲法的悲觀值升到乙法之上）。"
             "Trainium2 的中心值是借 GB300 與借 H100 兩值的幾何平均，只有借 GB300 那一值變，所以中心值變動約為一半；二到四級的區間兩端都來自借 H100 那一值，所以不變；一級借 H100 做不到首 token 時間，上緣來自借 GB300 那一值，所以會動。"
             "區間有移動的格：" + "、".join(rows8) + "。"
             f"<b>下緣變窄沒有新證據</b>：例如 Trainium3 二級下緣 {jing(e8('low', 'nx_tok_gw_year_lo', 'Trn3', 'Sol')[0])} → {jing(e8('low', 'nx_tok_gw_year_lo', 'Trn3', 'Sol')[1])}，只來自基準的原則決定；"
             f"若基準選錯，悲觀值會回到改值前的 {jing(e8('low', 'nx_tok_gw_year_lo', 'Trn3', 'Sol')[0])}，而它已不在現行區間內。要不要把「4 位元基準」保留為悲觀端，屬待判斷；這次不改區間。</p>")

    # ---------------------------------------------------------------- 改前對改後
    h.append("<h2>改前對改後（NVIDIA 四顆與 Rubin Ultra）</h2>")
    h.append("<p class=note>改前＝v22.6 活頁簿（凍結在 tests/calc/baseline_v22_6/）。中心值全部沒變；NVIDIA 四顆只有區間（low–high）變了，Rubin Ultra 沒有區間。</p>")
    h.append("<table><tr><th class=l>晶片</th><th class=l>等級</th><th>v22.6（萬兆 token）</th><th>改後中心值</th><th>改後 low–high</th></tr>")
    for c in NV:
        for i, (t_, lab) in enumerate(TIERS):
            cell = nvcell("tok_gw_year", c, t_)
            h.append(f"<tr><td class=l>{LABEL[c] if i == 0 else ''}</td><td class=l>{lab}</td><td>{jing(before['tok_gw_year'][(c, t_)])}</td>"
                     f"<td>{jing(cell[0])}</td><td>{rng(cell[1], cell[2], jing)}</td></tr>")
    for i, (t_, lab) in enumerate(TIERS):
        cell = rucell("tok_gw_year", t_)
        h.append(f"<tr><td class=l>{LABEL['RU'] if i == 0 else ''}</td><td class=l>{lab}</td><td>{jing(before['tok_gw_year_ru'][(t_,)])}</td>"
                 f"<td>{jing(cell[0])}</td><td>無獨立區間</td></tr>")
    h.append("</table>")
    h.append("<table><tr><th class=l>參數</th>" + "".join(f"<th>{LABEL[c]}<br>中心值</th><th>low 組／high 組</th>" for c in NV) + "</tr>")
    for name, lab, sc, u in (("calib_eta_d", "解碼效率（占 perf 峰值）", 100, "%"), ("calib_layer_lat_us", "每層延遲", 1, " µs")):
        cells = []
        for c in NV:
            n = P[name]["cells"][(c,)]
            if u == "%":
                cells.append(f"<td>{n['_value'] * sc:.2f}{u}</td><td>{float(n['low']) * sc:.2f}／{float(n['high']) * sc:.2f}{u}</td>")
            else:
                cells.append(f"<td>{n['_value'] * sc:.0f}{u}</td><td>{float(n['low']) * sc:.0f}／{float(n['high']) * sc:.0f}{u}</td>")
        h.append(f"<tr><td class=l>{link(VP, name.replace('calib_', ''), lab)}</td>{''.join(cells)}</tr>")
    h.append("</table>")
    h.append("<p class=note>low 組、high 組成對使用：悲觀情境兩者都取 low 組，樂觀情境都取 high 組，不把不同假設的效率與延遲混搭。"
             "各組來源：GB300、GB200 的 high 組＝4 位元擬合中效率最高的草稿數假設，low 組＝v22.6 中心值；"
             "H100 的 low 組＝8 位元擬合中效率最低的草稿數假設，high 組＝讓 V22（H200 批次口徑）對上實測所需的效率，配 v22.6 延遲；"
             "VR200＝GB300 的兩組再各向外放寬「GB300 與 GB200 兩顆 4 位元擬合值之差」。</p>")
    lowr = {}
    for c in ("GB300", "GB200"):
        e_, l_ = fit("recommend", "r1z4", c, "eta_d_low"), fit("recommend", "r1z4", c, "layer_lat_us_lowpair")
        lowr[c] = (e_, l_, [what_if(c, e_, l_, t_) / before["tok_gw_year"][(c, t_)] - 1 for t_, _ in TIERS])
    g3 = lowr["GB300"][2]
    g3o = [x for i, x in enumerate(g3) if TIERS[i][0] != "Sol"]
    g3s = g3[[t_ for t_, _ in TIERS].index("Sol")]
    h.append(f"<p class=note>GB300、GB200 的區間下緣等於中心值。原因：4 位元擬合中最悲觀那一組（GB300 效率 {lowr['GB300'][0] * 100:.2f}%、延遲 {lowr['GB300'][1]:.0f} µs；"
             f"GB200 {lowr['GB200'][0] * 100:.2f}%、{lowr['GB200'][1]:.0f} µs）"
             f"算出的每 GW 產出幾乎都不低於 v22.6（GB300 二級{'低' if g3s < 0 else '高'} {abs(g3s) * 100:.2f}%，其他等級高 {min(g3o) * 100:.0f}–{max(g3o) * 100:.0f}%；"
             f"GB200 高 {min(lowr['GB200'][2]) * 100:.0f}–{max(lowr['GB200'][2]) * 100:.0f}%），所以這批校準資料沒有給出明顯比中心值更低的數。"
             "這不代表沒有下行風險：區間只涵蓋「效率與延遲校準」這一項，不含利用率（本表假設 100%）、校準模型（DeepSeek-R1）與四個等級架構的差異、軟體版本。"
             "GB200 另有一個舊軟體驗證點（V14 vLLM：模型是實測的 4.5 倍，超出 1–3 倍的通過帶），指向更低。"
             f"perf 的峰值：GB300 {S['peak_pf'][('GB300',)]:g} PF、GB200 {S['peak_pf'][('GB200',)]:g} PF、VR200 {S['peak_pf'][('VR200',)]:g} PF、Rubin Ultra {S['peak_pf_ru'][()]:g} PF（以上 4 位元）、H100 {S['peak_pf'][('H100',)]:g} PF（8 位元）；"
             f"perf_nonnv：TPU v7 {nx.values['peak_pf'][('TPUv7',)]:g} PF（FP8）、Trainium3 {nx.values['peak_pf'][('Trn3',)]:g} PF（MXFP4，與 MXFP8 相同）、Trainium2 {nx.values['peak_pf'][('Trn2g',)]:g} PF（FP8）。</p>")

    # ---------------------------------------------------------------- 三組參數
    h.append("<h2>三組校準參數並列</h2>")
    h.append("<table><tr><th class=l>晶片</th><th class=l>擬合組</th><th>點數</th><th>解碼效率（草稿 3）</th><th>每層延遲 µs（草稿 3）</th>"
             "<th>low 組／high 組（效率）</th><th>擬合內殘差</th><th>若寫回：二級每 GW（萬兆）</th></tr>")
    for c in ("GB300", "GB200", "H100"):
        h.append(f"<tr><td class=l>{c}</td><td class=l>v22.6（舊參數）</td><td>—</td><td>{base_m.inputs['calib_eta_d']['cells'][(c,)]['_value'] * 100:.2f}%</td>"
                 f"<td>{base_m.inputs['calib_layer_lat_us']['cells'][(c,)]['_value']:.0f}</td><td>—</td><td>—</td><td>{jing(before['tok_gw_year'][(c, 'Sol')])}</td></tr>")
        for sec, rec, pre, lab in (("fit_b1z4", "recommend", "r1z4", "4 位元、運作範圍內"), ("fit_b1z", "recommend8", "r1z", "8 位元、運作範圍內"),
                                   ("fit_b1z_all", "recommend8_all", "r1z", "8 位元、全部點")):
            eb = fit(rec, pre, c, "eta_d_base")
            if eb is None:
                continue
            lb = fit(rec, pre, c, "layer_lat_us_base")
            h.append(f"<tr><td class=l></td><td class=l>{lab}</td><td>{fit(rec, pre, c, 'n_fit_points'):.0f}</td><td>{eb * 100:.2f}%</td><td>{lb:.0f}</td>"
                     f"<td>{fit(rec, pre, c, 'eta_d_low') * 100:.2f}%／{fit(rec, pre, c, 'eta_d_high') * 100:.2f}%</td>"
                     f"<td>{fit(sec, 'mtp=3（擬合內）', c, 'rms_log_resid'):.3f}</td><td>{jing(what_if(c, eb, lb))}</td></tr>")
    h.append("</table>")
    h.append("<p class=note>GB300 與 GB200 的效率與延遲會互相補償：資料只定得出兩個參數的組合。例：8 位元擬合 GB300 效率 9.54% 配延遲 185 µs，"
             "GB200 5.53% 配 137 µs；GB300 延遲固定在 137 µs 時最佳效率是 7.67%（殘差 0.10）（上一輪獨立核對 P1-V 的計算）。4 位元擬合同樣：GB200 效率（6.09%）高於 GB300（4.41%），"
             "但延遲較短（141 對 159 µs）；有效算力（效率 × 峰值）兩顆相近（0.61 對 0.66 PF）。「8 位元、全部點」那組的殘差大，是因為高互動度的斷崖點。</p>")

    # ---------------------------------------------------------------- 樣本外驗證點
    h.append("<h2>既有驗證點：三組參數的 模型 ÷ 實測</h2>")
    h.append("<p class=note>v22.6 活頁簿 Checks V 節的服務口徑效能驗證點（條件、精度、通過門檻照活頁簿；V4-Pro 兩錨點的門檻 0.67–1.5 是本段停損規則）。"
             "這些點不是本輪擬合用的點，但其中 V4-Pro 兩錨點是 v22.6 舊參數的校準點（見表下）。以 v22.6 參數重算，16 點的模型值與活頁簿逐格相同（測試檢查）。活頁簿的批次口徑校準點、V20 不納入；V21 只作參考、不計入。"
             f"三組：舊參數、8 位元擬合（上一版草稿曾寫回、已撤回）、4 位元擬合（GB300、GB200 用 4 位元，H100 用舊值）。</p>")
    h.append("<table><tr><th class=l>點</th><th class=l>晶片</th><th>實測</th><th>通過帶</th><th>舊參數</th><th>8 位元擬合</th><th>4 位元擬合</th></tr>")
    for k in vpm.dim_keys["vp"]:
        cells = []
        for s_ in ("old", "fit8", "fit4"):
            cells.append(f"<td>{float(ev('point', vpm.dim_map[('vp', k)]['chip'], 'ratio', k, s_)):.2f}　{esc(ev('point', vpm.dim_map[('vp', k)]['chip'], 'status', k, s_))}</td>")
        lo_, hi_ = vpm.inputs["vp_pass_lo"]["cells"][(k,)]["_value"], vpm.inputs["vp_pass_hi"]["cells"][(k,)]["_value"]
        wh = vpm.inputs["vp_warn_hi"]["cells"][(k,)]["_value"]
        band = f"{lo_:g}–{hi_:g}" + (f"（≤{wh:g} 警示）" if wh else "")
        cnt = "" if vpm.inputs["vp_count"]["cells"][(k,)]["_value"] or "不計入" in vpm.dim_labels[("vp", k)] else "（不計入）"
        h.append(f"<tr><td class=l><a href='{VV}#i-vp_meas'>{esc(vpm.dim_labels[('vp', k)])}</a>{cnt}</td><td class=l>{vpm.dim_map[('vp', k)]['chip']}</td>"
                 f"<td>{num(vpv['vp_meas'][(k,)])}</td><td>{band}</td>{''.join(cells)}</tr>")
    h.append(f"<tr><td class=l><b>通過項數</b>（計入 {ncount:.0f} 點）</td><td></td><td></td><td></td>"
             f"<td><b>{npass['old']:.0f}</b></td><td><b>{npass['fit8']:.0f}</b></td><td><b>{npass['fit4']:.0f}</b></td></tr></table>")
    rows_ = []
    for c, lab in (("GB300", "GB300（連同沿用它的 VR200 點）"), ("GB200", "GB200")):
        rows_.append(f"<tr><td class=l>{lab}</td><td>{float(ev('stop_rule', c, 'resid4')):.4f} ≤ 2 × {float(ev('stop_rule', c, 'resid8')):.4f}："
                     f"{'成立' if float(ev('stop_rule', c, 'rule_a')) else '不成立'}</td>"
                     f"<td>4 位元 {float(ev('stop_rule', c, 'n_pass_fit4')):.0f} 項、舊參數 {float(ev('stop_rule', c, 'n_pass_old')):.0f} 項（共 {float(ev('stop_rule', c, 'n_points')):.0f} 點）；"
                     f"錨點 {'在帶內' if float(ev('stop_rule', c, 'anchors_ok')) else '不在帶內'}：{'成立' if float(ev('stop_rule', c, 'rule_b')) else '不成立'}</td>"
                     f"<td><b>{'寫回' if float(ev('stop_rule', c, 'write_back')) else '不寫回（維持 v22.6 中心值）'}</b></td></tr>")
    h.append("<h3>寫回停損判定（每顆晶片只換自己的參數）</h3><p class=note>規則與結果在同一次提交，無法從紀錄證明規則是先寫的。</p><table><tr><th class=l>晶片</th><th>(a) 4 位元殘差不大於 8 位元的兩倍</th>"
             "<th>(b) 通過項數不少於舊參數，且 V4-Pro 錨點在 0.67–1.5</th><th>判定</th></tr>" + "".join(rows_) + "</table>")
    a_old, a_n = npass_wo("old")
    g_old, g_n = npass_wo("old", ("GB300", "VR200"))
    h.append(f"<p class=note>V4-Pro 兩錨點是 v22.6 舊參數自己的校準點，對舊參數不是樣本外（舊參數在這兩點必然通過）。"
             f"扣掉這兩點：全部 {a_n} 點中，舊參數通過 {a_old}、4 位元擬合 {npass_wo('fit4')[0]}、8 位元擬合 {npass_wo('fit8')[0]}；"
             f"GB300 組舊參數 {g_old}／{g_n}、4 位元擬合 {npass_wo('fit4', ('GB300', 'VR200'))[0]}／{g_n}。判定不變。</p>")
    hn = [(r["vp"], r["value"]) for r in EV if r["section"] == "h100_high"]
    h.append("<p class=note>H100 的上緣：讓獨立 Hopper 點（H100、H200、H800 這一代）的 模型÷實測＝1 所需的解碼效率（延遲維持 v22.6）："
             + "、".join(f"{k.upper()} {'無解（再大也達不到）' if x == '無解' else f'{float(x) * 100:.1f}%'}" for k, x in hn)
             + "；取可解者中較小的值（V22：H200、批次口徑，所以是寬鬆上限）。</p>")

    # ---------------------------------------------------------------- 模型對實測（擬合點）
    def cb_with(params):
        ov = {"calib_eta_d": {}, "calib_layer_lat_us": {}}
        for p_ in cb.dim_keys["pt"]:
            bc_ = cb.dim_map[("pt", p_)]["bchip"]
            if bc_ in params:
                ov["calib_eta_d"][(p_,)], ov["calib_layer_lat_us"][(p_,)] = params[bc_]
        out = cb.compute(overrides=ov)
        cb.compute()
        return out
    cb8 = cb_with(R8)
    cb4 = cb_with(R4)
    h.append("<h2>擬合用的實測點：模型 ÷ 實測（逐點）</h2>")
    h.append("<p class=note>InferenceX R1 8K/1K（輸入 8,192、輸出 1,024；沒有快取；速度要求＝該點的實測每用戶速度；不設首 token 時間上限；全是 MTP 配置、分離式部署；模型用 3 個草稿）。"
             "欄位：v22.6 參數；8 位元擬合（草稿 3 的 base）；4 位元擬合（同）。每組只在自己的精度上擬合，另一精度的點就是它的樣本外（同一個效率比例直接乘該精度的峰值）。</p>")
    h.append("<table><tr><th class=l>資料集</th><th class=l>晶片</th><th>實測每用戶 tok/s</th><th>實測每顆 tok/s</th><th>v22.6</th><th>8 位元擬合</th><th>4 位元擬合</th><th class=l>用途</th></tr>")
    for pre, ds in (("r1z", "R1 FP8 原始點"), ("r1z4", "R1 FP4 原始點"), ("r1fp4", "R1 FP4 內插點")):
        for bc in ("GB300", "GB200", "H100"):
            pts = [p_ for p_ in cb.dim_keys["pt"] if p_.startswith(pre + "_") and cb.dim_map[("pt", p_)]["bchip"] == bc]
            for p_ in pts:
                b0 = fit("current", pre, bc, "ratio", p_)
                o8 = cb8["ratio"][(p_,)]
                o4 = cb4["ratio"][(p_,)] if bc in R4 else None

                def f2(x):
                    return "—" if x is None else ("做不到" if x == 0 else f"{x:.2f}")
                use = PTNOTE.get(p_, "").replace("擬合（B1z4）", "擬合（4 位元）").replace("擬合（B1z）", "擬合（8 位元）")
                if pre == "r1fp4":
                    use = use.replace("樣本外（B2）", "樣本外（對 v22.6 與 8 位元擬合）；對 4 位元擬合是擬合點的內插")
                use = use.replace("樣本外（B2）", "樣本外")
                if use.startswith("擬合") and cv["slo_tps"][(p_,)] > umax:
                    use = "超出運作範圍，未用於擬合"
                h.append(f"<tr><td class=l>{ds}</td><td class=l>{bc}</td><td>{cv['slo_tps'][(p_,)]:g}</td><td>{num(cv['meas_tps'][(p_,)])}</td>"
                         f"<td>{f2(b0)}</td><td>{f2(o8)}</td><td>{f2(o4)}</td><td class=l>{esc(use)}</td></tr>")
    h.append("</table>")
    h.append("<p class=note>「—」＝H100 沒有 4 位元，沒有 4 位元擬合。FP4 內插點在運作範圍內只有 93 tok/s/user 那一點；它看起來是由同一批 FP4 原始點內插出來的（落在擬合點 68.7 與 96.9 之間），所以對 4 位元擬合不是獨立檢驗（本頁沒有回查內插的出處）。"
             "H200、B300、B200 的點只登錄作對照（perf 沒有這些晶片）。</p>")

    # ---------------------------------------------------------------- 每種晶片一句
    h.append("<h2>每種晶片一句判讀</h2><ul>")
    for k, s_ in (("GB300", "中心值維持 v22.6；4 位元直接校準（3 點、同一發布者）擬合殘差很小（3 點擬 2 個參數）但既有驗證點的通過項數變少，未寫回，只用來放寬上緣。"),
                  ("GB200", "同 GB300：4 位元校準（3 點）未通過寫回停損，中心值維持 v22.6。"),
                  ("H100", "中心值維持 v22.6；InferenceX 8 位元四點與活頁簿三個獨立 Hopper 點方向相反，分不出來，所以只放寬區間（下緣 InferenceX、上緣獨立點）。"),
                  ("VR200", "沒有資料：沿用 GB300（Analogy；中心值只供下游計算），區間再放寬 GB300 與 GB200 兩顆 4 位元擬合值的差距；缺 VR200 的 8K/1K 實測點。"),
                  ("RU", "沒有資料：效率與延遲沿用 GB300 的 v22.6 校準值（數值同 VR200 中心值，Analogy；不是自己的校準），perf 沒有替它設區間，所以本頁沒有獨立區間；不確定程度至少與 VR200 相同。"),
                  ("TPUv7", "粗校準：兩個發布點恰好解出兩個參數，下緣用 SemiAnalysis 程式庫裡的測試資料（不是正式發布值）那一組；Qwen3.5 架構是 Assumed 未核，區間不含它的不確定；效率上緣沒有資料。"),
                  ("Trn3", f"沒有同口徑資料：中心值＝甲法（借 GB300 效率、按 8 位元等價基準換算，由下而上算）；乙法（AgentX 比值）只是量級參考，不進中心值，但區間兩端都是乙法的值（下緣悲觀情境、上緣樂觀情境；只用甲法時二級區間 {rng(a3[1], a3[2], jing)}，見結論）；2026-12-12 改值後二級約高 30%；缺 8K/1K 實測點、每顆功耗。"),
                  ("Trn2", "沒有任何推論實測：借 GB300 與借 H100（連 prefill 一起借＝軟體成熟度與 H100 同級）兩個值並列取包絡；借 GB300 那一值按 8 位元等價基準換算（改值後二級合併約高 14%）；只有 FP8、沒有 4 位元；每 GW 顆數由每櫃 24–27 kW 推。")):
        h.append(f"<li><b>{LABEL[k]}</b>：{s_}</li>")
    h.append("</ul>")

    # ---------------------------------------------------------------- 附表：校準輸入與來源標記
    h.append("<h2>附表：本頁用到的校準輸入（值、區間、來源標記）</h2>")
    h.append("<table><tr><th class=l>模組</th><th class=l>名稱（程式內名稱，供追溯）</th><th class=l>晶片（程式內名稱）</th><th>值</th><th>low</th><th>high</th><th class=l>標記</th><th class=l>來源</th></tr>")
    for mod, m, page in (("perf", perf, VP), ("perf_nonnv", nx, VX)):
        for name in ("calib_eta_d", "calib_layer_lat_us"):
            for c, row_ in m.inputs[name]["cells"].items():
                h.append(f"<tr><td class=l>{mod}</td><td class=l><a href='{page}#i-{name}'>{name}</a></td><td class=l>{c[0]}</td>"
                         f"<td>{fmt(row_['_value'])}</td><td>{fmt(float(row_['low'])) if row_['low'] else '（無）'}</td>"
                         f"<td>{fmt(float(row_['high'])) if row_['high'] else '（無）'}</td><td class=l>{esc(row_['tag'])}</td>"
                         f"<td class=l>{esc(row_['source'])}</td></tr>")
    h.append("</table>")
    h.append(f"<p class=note>perf_nonnv 的 Trn3、Trn2g 兩列解碼效率是借來的原值（占 GB300 4 位元峰值的比例）；計算時再乘 {link(VX, 'eta_basis_x', '8 位元等價倍數')} {fac8:.3f}（由開關 <a href='{VX}#i-eta8_apply'>eta8_apply</a>＝1 決定；程式內的開關名稱，1＝這一列按 8 位元等價基準換算；Decision：Andy 2026-12-12），即 {ed_new * 100:.2f}%。其他列不乘。</p>")
    h.append("<p class=note>附表的晶片名：Trn3＝Trainium3、Trn2g＝Trainium2 借 GB300、Trn2h＝Trainium2 借 H100、GB300ref＝在 perf_nonnv 裡重算的 GB300（供 Trainium3 乙法乘比值）、TPUv7＝TPU v7。</p>")
    h.append(f"<p class=note>Rubin Ultra 的校準值不在上表（它不是輸入，而是讀 v22.6 舊校準的算式；沿用 GB300 的 v22.6 校準值乘 {rum['_value']:g} 倍，不是自己的校準）：解碼效率 {link(VP, 'calib_eta_d_ru', format(S['calib_eta_d_ru'][()] * 100, '.4f') + '%')}、"
             f"每層延遲 {link(VP, 'calib_layer_lat_us_ru', format(S['calib_layer_lat_us_ru'][()], '.1f') + ' µs')}；沒有 low、high。</p></body></html>")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(h))
    return OUT


if __name__ == "__main__":
    print(build())
