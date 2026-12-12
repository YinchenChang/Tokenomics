"""第 1 階段各晶片產出頁（給 Andy）：python3 tools/stage1_html.py → docs/reports/20261212_第1階段_各晶片產出_v1.html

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

OUT = os.path.join(REPO, "docs", "reports", "20261212_第1階段_各晶片產出_v1.html")
VP = "20261212_perf_文字資料庫_檢視.html"
VX = "20261212_perf_nonnv_文字資料庫_檢視.html"
VB = "20261212_calib_bench_文字資料庫_檢視.html"
# 顯示用位數換算：1 萬兆＝10^16 token＝10^10 百萬 token
JING_PER_MTOK = 10 ** 10
TIERS = [("Astra", "一級"), ("Sol", "二級"), ("Terra", "三級"), ("Luna", "四級")]
NV = ["VR200", "GB300", "GB200", "H100"]
LABEL = {"VR200": "VR200 NVL72", "GB300": "GB300 NVL72", "GB200": "GB200 NVL72", "H100": "H100",
         "TPUv7": "TPU v7 Ironwood", "Trn3": "Trainium3", "Trn2": "Trainium2"}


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

    def X(vals, name, **c):
        return vals[name][tuple(c[d] for d in nx.dims_of(name))]

    def nxcell(metric, key, tier):
        if key == "TPUv7":
            return tuple(X(xc[c], metric, chip_x="TPUv7", tier=tier) for c in ("base", "low", "high"))
        return (X(xc["base"], f"nx_{metric}_mid", nx_chip=key, tier=tier),
                X(xc["low"], f"nx_{metric}_lo", nx_chip=key, tier=tier), X(xc["high"], f"nx_{metric}_hi", nx_chip=key, tier=tier))

    analogy = {"VR200", "Trn3", "Trn2"}

    h = ["<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'><title>第 1 階段：各晶片產出 v1</title>"
         f"<style>{CSS} .big td{{font-size:13px}} .note{{font-size:12px;color:#555}} td.an{{background:#e8eefc}}</style></head><body>"]
    h.append("<h1>第 1 階段：七種晶片的每 GW 產出（v1，2026-12-12）</h1>")
    h.append("<p class=muted>數字由 repo 的文字資料庫程式算出：perf（NVIDIA 四顆）、perf_nonnv（TPU v7、Trainium3、Trainium2）。"
             f"每個數字的算式與輸入來源：<a href='{VP}'>perf 檢視頁</a>、<a href='{VX}'>perf_nonnv 檢視頁</a>、"
             f"<a href='{VB}'>校準台檢視頁</a>；表頭的連結直接跳到該算式。區間是情境重算（解碼效率取低端且每層延遲取高端＝低；反之＝高；"
             "非 NVIDIA 另含每顆攤功率的區間），不是機率區間。</p>")

    # ---------------------------------------------------------------- 結論
    g = {c: nvcell("tok_gw_year", c, "Sol") for c in NV}
    h.append("<h2>結論</h2><ol>")
    h.append("<li><b>解碼效率改用各晶片自己的實測校準</b>（InferenceX DeepSeek-R1 8K/1K FP8 原始跑測點，全部是 MTP 配置）。"
             "改後二級（Sol 參考規格）每 GW 每年："
             + "、".join(f"{LABEL[c]} {jing(g[c][0])} 萬兆 token（{rng(g[c][1], g[c][2], jing)}）" for c in ("GB300", "GB200", "H100"))
             + f"；VR200 沒有實測點，沿用 GB300 的校準值，區間 {rng(g['VR200'][1], g['VR200'][2], jing)} 萬兆 token（中心值 {jing(g['VR200'][0])}，Analogy）。</li>")
    chg = {c: (before["tok_gw_year"][(c, "Sol")], S["tok_gw_year"][(c, "Sol")]) for c in NV}
    eo = {c: (base_m.inputs["calib_eta_d"]["cells"][(c,)]["_value"], P["calib_eta_d"]["cells"][(c,)]["_value"]) for c in NV}
    h.append("<li><b>改前對改後（二級）：</b>" + "、".join(f"{LABEL[c]} {pct(*chg[c])}" for c in NV)
             + "。解碼效率（占 perf 峰值）改前→改後：" + "、".join(f"{LABEL[c]} {eo[c][0] * 100:.2f}%→{eo[c][1] * 100:.2f}%" for c in ("GB300", "GB200", "H100"))
             + "。擬合只用模型實際運作的互動度範圍（每用戶 ≤ "
             f"{cb.inputs['fit_max_user_tps']['cells'][()]['_value']:g} tok/s）的點。</li>")
    t = nxcell("tok_gw_year", "TPUv7", "Sol")
    t3 = nxcell("tok_gw_year", "Trn3", "Sol")
    t2 = nxcell("tok_gw_year", "Trn2", "Sol")
    h.append(f"<li><b>TPU v7（粗校準）：</b>二級每 GW 每年 {jing(t[0])} 萬兆 token（{rng(t[1], t[2], jing)}）；只有兩個發布點，上緣沒有資料。</li>")
    h.append(f"<li><b>Trainium3（沒有同口徑實測）：</b>兩條算法的包絡 {rng(t3[1], t3[2], jing)} 萬兆 token（中心值 {jing(t3[0])}，Analogy，只是讓下游能算）。"
             f"甲法（借 GB300 校準效率）{jing(X(xc['base'], 'tok_gw_year', chip_x='Trn3', tier='Sol'))} 萬兆；"
             f"乙法（AgentX 同表每顆 0.18–0.26 倍 × GB300 模型值）{rng(xc['base']['trn3_b_tok_gw_year_lo'][('Sol',)], xc['base']['trn3_b_tok_gw_year_hi'][('Sol',)], jing)} 萬兆。"
             "缺：Trainium3 在 8K/1K 口徑的實測點、每顆功耗。</li>")
    h.append(f"<li><b>Trainium2（沒有任何推論實測）：</b>借 GB300 與借 H100 兩個值的包絡 {rng(t2[1], t2[2], jing)} 萬兆 token（中心值 {jing(t2[0])}，Analogy）；"
             "兩值差很多，所以區間很寬。缺：Trainium2 的推論實測點；精度只有 FP8，沒有 4 位元。</li>")
    h.append("</ol>")
    h.append("<h2>這一版最不確定的三件事</h2><ol>")
    h.append("<li><b>草稿數未知。</b>InferenceX 的點全是 MTP 配置，但頁面沒寫草稿數。草稿 1、3、5 三種假設擬合得一樣好，參數的絕對值卻不同；區間已包住這三種假設。</li>")
    h.append(f"<li><b>H100 的校準值比舊值低約四分之三</b>（{eo['H100'][0] * 100:.2f}% → {eo['H100'][1] * 100:.2f}%），依據只有 4 個點（另 1 點不單調排除），而且點本身不規則；"
             "可能有一部分是跨節點通訊等其他項被效率吸收。</li>")
    h.append("<li><b>非 NVIDIA 晶片借用 NVIDIA 的效率。</b>TPU v7 只有兩點粗校準；Trainium3、Trainium2 沒有同口徑實測，效率借 GB300 或 H100，區間因此很寬。</li></ol>")

    # ---------------------------------------------------------------- 總表
    pt = perf.inputs
    cond = "；".join(f"{lab}（{t_}）：輸入 {pt['isl']['cells'][(t_,)]['_value']:,.0f}、輸出 {pt['osl']['cells'][(t_,)]['_value']:,.0f} token、"
                    f"速度要求 {S['slo_tps'][(t_,)] if 'slo_tps' in S else 0:.1f} tok/s/用戶"
                    for t_, lab in TIERS)
    h.append("<h2>總表：每 GW 每年 token（七種晶片 × 四個等級）</h2>")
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
                if isinstance(x[0], str):
                    return f"{f(x[0])}（上緣 {f(x[2])}）"
                return f"{f(x[0])}（{rng(x[1], x[2], f)}）"
            h.append(f"<tr><td class=l>{label if first else ''}</td><td class=l>{lab}</td><td{cl}>{br(gw, jing)}</td>"
                     f"<td{cl}>{br(cs)}</td><td{cl}>{br(mw)}</td><td{cl}>{br(kw)}</td><td class=l>{ev if first else ''}</td></tr>")
            first = False

    ev = {"GB300": "有實測校準（運作範圍內 4 點）", "GB200": "有實測校準（運作範圍內 4 點）", "H100": "有實測校準（4 點；1 點不單調排除）",
          "VR200": "Analogy：沿用 GB300 校準值；缺 VR200 的 8K/1K 實測點",
          "TPUv7": "粗校準（2 點恰好解；Qwen3.5 架構 Assumed）",
          "Trn3": "沒有同口徑資料：甲、乙兩法包絡；缺 8K/1K 實測點、每顆功耗",
          "Trn2": "沒有任何推論實測：借 GB300、借 H100 兩值包絡；只有 FP8"}
    for c in NV:
        row(LABEL[c], lambda t_, c=c: tuple(nvcell(mm, c, t_) for mm in ("tok_gw_year", "tok_per_chip_s", "tok_per_mw_s", "tok_per_kwh")),
            ev[c], c in analogy)
    for k in ("TPUv7", "Trn3", "Trn2"):
        row(LABEL[k], lambda t_, k=k: tuple(nxcell(mm, k, t_) for mm in ("tok_gw_year", "tok_per_chip_s", "tok_per_mw_s", "tok_per_kwh")),
            ev[k], k in analogy)
    h.append("</table>")
    cpg = {k: nx.values["nx_chips_per_gw"][(k,)] for k in ("TPUv7", "Trn3", "Trn2")}
    h.append("<p class=note>每 GW 顆數："
             + "、".join(f"{LABEL[c]} {S['racks_per_gw'][(c,)] * S['gpus_per_rack'][(c,)]:,.0f}" for c in NV) + "（perf：活頁簿 DC_Cost 的機架數 × 每架顆數）；"
             + "、".join(f"{LABEL[k]} {cpg[k]:,.0f}" for k in cpg)
             + f"（{link(VX, 'chips_per_gw', 'perf_nonnv')}：1 GW ÷ 每顆攤功率；TPU v7 每顆攤 "
             f"{nx.values['power_kw_per_chip'][('TPUv7',)]:.3g} kW、Trainium3 {nx.values['power_kw_per_chip'][('Trn3',)]:.3g} kW、"
             f"Trainium2 {nx.values['power_kw_per_chip'][('Trn2g',)]:.3g} kW＝每櫃 27 kW ÷ 32 顆）。"
             "每度電＝1 kWh 的 IT 電力額度（與每 GW 同口徑），不是實際平均用電。"
             "「達不到首 token 時間」＝首 token 時間超過該等級上限（Trainium2 借 H100 時連 prefill 效率一起借，代表「軟體成熟度與 H100 同級」，一級做不到）。</p>")
    h.append("<p class=note><span style='background:#e8eefc'>　淡藍底　</span>＝Analogy：這顆晶片沒有自己的同口徑實測，效率沿用別顆晶片；"
             "中心值只是讓下游模型能算的數，請以區間為主。VR200 的中心值＝沿用 GB300 校準值算出；Trainium3＝甲、乙兩法的幾何平均（乙法先取下緣與上緣的幾何平均）；"
             "Trainium2＝借 GB300、借 H100 兩值的幾何平均（一級借 H100 做不到，所以中心值也寫做不到）。TPU v7 的中心值＝粗校準值。</p>")

    # ---------------------------------------------------------------- 附：Trainium3、Trainium2 各法
    h.append("<h3>附表：Trainium3、Trainium2 各算法的值（每 GW 每年，萬兆 token＝10 的 16 次方；base 情境）</h3>")
    h.append("<table><tr><th class=l>算法</th>" + "".join(f"<th>{lab}</th>" for _, lab in TIERS) + "<th class=l>做法</th></tr>")
    B = xc["base"]
    h.append("<tr><td class=l>Trainium3 甲法</td>" + "".join(f"<td>{jing(X(B, 'tok_gw_year', chip_x='Trn3', tier=t_))}</td>" for t_, _ in TIERS)
             + f"<td class=l>{link(VX, 'tok_gw_year', '借 GB300 校準後的效率直接算')}（{esc(tag_of(nx, 'calib_eta_d', 'Trn3'))}）</td></tr>")
    h.append("<tr><td class=l>Trainium3 乙法</td>" + "".join(
        f"<td>{rng(B['trn3_b_tok_gw_year_lo'][(t_,)], B['trn3_b_tok_gw_year_hi'][(t_,)], jing)}</td>" for t_, _ in TIERS)
             + f"<td class=l>{link(VX, 'trn3_b_tok_gw_year_lo', 'AgentX 同表每顆比值')} {B['trn3_rel_lo'][()]:.2f}–{B['trn3_rel_hi'][()]:.2f} 倍 × GB300 模型值；將就的方法（口徑不同）</td></tr>")
    for k, lab in (("Trn2g", "Trainium2 借 GB300"), ("Trn2h", "Trainium2 借 H100")):
        h.append(f"<tr><td class=l>{lab}</td>" + "".join(f"<td>{jing(X(B, 'tok_gw_year', chip_x=k, tier=t_))}</td>" for t_, _ in TIERS)
                 + f"<td class=l>{esc(tag_of(nx, 'calib_eta_d', k))}；FP8 峰值 {nx.values['peak_pf'][(k,)]:g} PF、權重 {nx.values['spec_expert_bpp'][(k,)]:g} B/參數</td></tr>")
    h.append("</table>")

    # ---------------------------------------------------------------- 改前對改後
    h.append("<h2>改前對改後（NVIDIA 四顆；base）</h2>")
    h.append("<p class=note>改前＝v22.6 活頁簿的校準值（凍結在 tests/calc/baseline_v22_6/）；改後＝本段寫回的實測擬合值。其他輸入一格不變。</p>")
    h.append("<table><tr><th class=l>晶片</th><th class=l>等級</th><th>每 GW 每年 改前（萬兆）</th><th>改後（萬兆）</th><th>變動</th>"
             "<th>每顆每秒 改前</th><th>改後</th><th>變動</th></tr>")
    for c in NV:
        for i, (t_, lab) in enumerate(TIERS):
            a, b = before["tok_gw_year"][(c, t_)], S["tok_gw_year"][(c, t_)]
            x, y = before["tok_per_chip_s"][(c, t_)], S["tok_per_chip_s"][(c, t_)]
            h.append(f"<tr><td class=l>{LABEL[c] if i == 0 else ''}</td><td class=l>{lab}</td><td>{jing(a)}</td><td>{jing(b)}</td><td>{pct(a, b)}</td>"
                     f"<td>{num(x)}</td><td>{num(y)}</td><td>{pct(x, y)}</td></tr>")
    h.append("</table>")
    h.append("<table><tr><th class=l>參數</th>" + "".join(f"<th>{LABEL[c]}<br>改前</th><th>改後（low–high）</th>" for c in NV) + "</tr>")
    for name, lab, sc, u in (("calib_eta_d", "解碼效率（占 perf 峰值）", 100, "%"), ("calib_layer_lat_us", "每層延遲", 1, " µs")):
        cells = []
        for c in NV:
            o = base_m.inputs[name]["cells"][(c,)]["_value"]
            n = P[name]["cells"][(c,)]
            cells.append(f"<td>{o * sc:.3g}{u}</td><td>{n['_value'] * sc:.3g}{u}（{float(n['low']) * sc:.3g}–{float(n['high']) * sc:.3g}）</td>")
        h.append(f"<tr><td class=l>{link(VP, name.replace('calib_', ''), lab)}</td>{''.join(cells)}</tr>")
    h.append("</table>")
    h.append("<p class=note>perf 的峰值：GB300 15 PF、GB200 10 PF（NVFP4）、H100 1.979 PF（FP8）、VR200 35 PF。校準用的是 FP8 跑測點、以 FP8 峰值擬合；"
             "寫回時沿用同一比例乘 perf 的峰值。理由：InferenceX 同一顆晶片、同一模型，4 位元的每顆吞吐約為 8 位元的兩倍（GB300 內插點：FP8 97 tok/s/user 5,528、FP4 93 tok/s/user 12,534），"
             "支持「效率比例不隨精度變、有效算力隨峰值加倍」。另一讀法「有效算力相同」的樣本外誤差見下；只有少數點，仍屬未解的不確定。</p>")

    # ---------------------------------------------------------------- 模型對實測
    h.append("<h2>模型對實測（每個實測點的 模型 ÷ 實測）</h2>")
    h.append("<p class=note>測試條件（InferenceX）：輸入 8,192、輸出 1,024 token；沒有快取命中；速度要求＝該點的實測每用戶速度（Median 互動度）；"
             "不設首 token 時間上限；NVIDIA 點全是 MTP 配置、分離式部署（模型用 3 個草稿）。1＝模型正好重現實測。"
             "改前＝v22.6 校準值；改後＝本段寫回值（TPU v7 改後＝它自己的粗校準）。B2（FP4）沒有參與擬合，是樣本外檢查。</p>")
    umax = cb.inputs["fit_max_user_tps"]["cells"][()]["_value"]
    h.append("<table><tr><th class=l>資料集</th><th class=l>晶片</th><th>實測每用戶 tok/s</th><th>實測每顆 tok/s</th>"
             "<th>改前 模型÷實測</th><th>改後 模型÷實測</th><th class=l>用途</th></tr>")
    for pre, ds in (("r1z", "R1 FP8 原始點（擬合）"), ("r1fp4", "R1 FP4（樣本外）"), ("q35fp8", "Qwen3.5 FP8（TPU 粗校準）")):
        for bc in (("TPUv7",) if pre == "q35fp8" else ("GB300", "GB200", "H100")):
            pts = [p for p in cb.dim_keys["pt"] if p.startswith(pre + "_") and cb.dim_map[("pt", p)]["bchip"] == bc]
            for p in pts:
                b0 = fit("current", pre, bc, "ratio", p)
                if bc == "TPUv7":
                    b1 = fit("fit_tpu", "T-A＋T-B（擬合內）", bc, "ratio", p)
                else:
                    b1 = cv["ratio"][(p,)]
                use = PTNOTE.get(p, "")
                if pre == "r1z" and use.startswith("擬合（B1z）") and cv["slo_tps"][(p,)] > umax:
                    use = "超出運作範圍，未用於擬合"
                h.append(f"<tr><td class=l>{ds}</td><td class=l>{bc}</td><td>{cv['slo_tps'][(p,)]:g}</td><td>{num(cv['meas_tps'][(p,)])}</td>"
                         f"<td>{'做不到' if not b0 else f'{b0:.2f}'}</td><td>{'做不到' if not b1 else f'{b1:.2f}'}</td>"
                         f"<td class=l>{esc(use)}</td></tr>")
    h.append("</table>")
    h.append("<h3>兩組擬合並列：運作範圍內（寫回用）對全部點</h3>")
    h.append("<table><tr><th class=l>晶片</th><th class=l>擬合組</th><th>點數</th><th>解碼效率（low–high）</th><th>每層延遲 µs（low–high）</th>"
             "<th>擬合內殘差（對數均方根）</th><th>樣本外 B2：同比例</th><th>樣本外 B2：同有效算力</th></tr>")
    for bc in ("GB300", "GB200", "H100"):
        for sec, rec, lab in (("fit_b1z", "recommend", f"運作範圍內（≤{umax:g}）"), ("fit_b1z_all", "recommend_all", "全部點（對照）")):
            e = [fit(rec, "B1z", bc, f"eta_d_fp8_{x}") for x in ("base", "low", "high")]
            la = [fit(rec, "B1z", bc, f"layer_lat_us_fp8_{x}") for x in ("base", "low", "high")]
            o = [fit(sec, "mtp=3→樣本外 r1fp4 " + k, bc, "gmean_ratio") for k in ("同比例", "同有效算力")]
            h.append(f"<tr><td class=l>{bc}</td><td class=l>{lab}</td><td>{fit(rec, 'B1z', bc, 'n_fit_points'):.0f}</td>"
                     f"<td>{e[0] * 100:.2f}%（{e[1] * 100:.2f}–{e[2] * 100:.2f}%）</td><td>{la[0]:.0f}（{la[1]:.0f}–{la[2]:.0f}）</td>"
                     f"<td>{fit(sec, 'mtp=3（擬合內）', bc, 'rms_log_resid'):.3f}</td>"
                     + "".join(f"<td>{'無 FP4 點' if x is None else f'{x:.2f} 倍'}</td>" for x in o) + "</tr>")
    h.append("</table>")
    h.append("<p class=note>超出運作範圍的高互動度點有斷崖（例：GB300 從 115 到 169 tok/s/user，實測每顆由 4,593 掉到 660），兩個參數的模型做不出斷崖；"
             "全部點一起擬合時殘差被撐大，運作範圍內的值反而變差。樣本外＝B2（R1 FP4，3 點，未參與擬合），模型÷實測幾何平均。"
             "H200 的 7 點只登錄作對照（perf 沒有 H200）。</p>")

    # ---------------------------------------------------------------- 每種晶片一句
    h.append("<h2>每種晶片一句判讀</h2><ul>")
    for k, s in (("GB300", "有實測校準：運作範圍內 4 個原始跑測點擬合（另 2 點超出範圍）；草稿數未知，區間含 1–5 個草稿三種假設與擬合殘差。"),
                 ("GB200", "有實測校準：運作範圍內 4 個原始跑測點擬合（另 3 點超出範圍）；同上。"),
                 ("H100", "有實測校準：4 個點擬合（28.8 tok/s/user 那點不單調排除）；效率比改前低約四分之三，可能有一部分是跨節點通訊等其他項被效率吸收（待判斷）。"),
                 ("VR200", "沒有資料：沿用 GB300 校準值（Analogy；中心值只供下游計算），區間再放寬 GB300 與 GB200 兩顆的差距；缺 VR200 的 8K/1K 實測點。"),
                 ("TPUv7", "粗校準：兩個發布點恰好解出兩個參數，下緣用測試夾具；Qwen3.5 架構是 Assumed 未核；上緣沒有資料。"),
                 ("Trn3", "沒有同口徑資料：甲法（借 GB300 效率）與乙法（AgentX 比值，將就）並列取包絡；缺 8K/1K 實測點、每顆功耗。"),
                 ("Trn2", "沒有任何推論實測：借 GB300 與借 H100（連 prefill 一起借＝軟體成熟度與 H100 同級）兩個值並列取包絡；只有 FP8、沒有 4 位元；每 GW 顆數由每櫃 24–27 kW 推。")):
        h.append(f"<li><b>{LABEL[k]}</b>：{s}</li>")
    h.append("</ul>")

    # ---------------------------------------------------------------- 附表：校準輸入與來源標記
    h.append("<h2>附表：本頁用到的校準輸入（值、區間、來源標記）</h2>")
    h.append("<table><tr><th class=l>模組</th><th class=l>名稱</th><th class=l>晶片</th><th>值</th><th>low</th><th>high</th><th class=l>標記</th><th class=l>來源</th></tr>")
    for mod, m, page in (("perf", perf, VP), ("perf_nonnv", nx, VX)):
        for name in ("calib_eta_d", "calib_layer_lat_us"):
            for c, row_ in m.inputs[name]["cells"].items():
                h.append(f"<tr><td class=l>{mod}</td><td class=l><a href='{page}#i-{name}'>{name}</a></td><td class=l>{c[0]}</td>"
                         f"<td>{fmt(row_['_value'])}</td><td>{fmt(float(row_['low'])) if row_['low'] else '（無）'}</td>"
                         f"<td>{fmt(float(row_['high'])) if row_['high'] else '（無）'}</td><td class=l>{esc(row_['tag'])}</td>"
                         f"<td class=l>{esc(row_['source'])}</td></tr>")
    h.append("</table></body></html>")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(h))
    return OUT


if __name__ == "__main__":
    print(build())
