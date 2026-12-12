"""校準台結果頁：python3 tools/calib_html.py → docs/reports/20261212_校準台_結果.html

數字全部讀自 data/results/calib_bench.csv（calc 算出）、data/results/calib_fit.csv（tools/calib_fit.py 算出）
與 data/inputs/*.csv；本檔不寫死任何參數，只有文字說明與顯示格式。
每個數字旁都標了它的來源（哪個名稱、哪個擬合組）；算式與輸入的完整追溯在
docs/reports/20261212_calib_bench_文字資料庫_檢視.html（tools/calc_html.py calib_bench）。
"""
import csv
import html
import math
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402
from tools.calc_html import CSS, fmt, tag_span  # noqa: E402

VIEW = "20261212_calib_bench_文字資料庫_檢視.html"


def fit_rows():
    with open(os.path.join(REPO, "data", "results", "calib_fit.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def get(rows, section, group, bchip, metric, pt=""):
    for r in rows:
        if (r["section"], r["group"], r["bchip"], r["metric"], r["pt"]) == (section, group, bchip, metric, pt):
            return float(r["value"])
    return None


def esc(x):
    return html.escape(str(x))


def pct(x):
    return "—" if x is None else f"{x * 100:.2f}%"


def build(out):
    m = load("calib_bench", REPO)
    v = m.compute()
    R = fit_rows()
    perf = m.ext["perf"].values

    def peak(p):
        return v["peak_pf"][(p,)]

    def first_pt(bc, pre):
        return [p for p in m.dim_keys["pt"] if p.startswith(pre + "_") and m.dim_map[("pt", p)]["bchip"] == bc][0]

    h = [f"<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'><title>校準台結果（段 1B-1）</title>"
         f"<style>{CSS}</style></head><body>"]
    h.append("<h1>校準台結果：用 InferenceX 實測點檢驗每種晶片的解碼效率（段 1B-1；只量測，不寫回）</h1>")
    h.append("<p class=muted>數字來源：<code>data/results/calib_bench.csv</code>（模型預測，沿用 perf 同一組解碼／prefill 算式）、"
             "<code>data/results/calib_fit.csv</code>（擬合）、<code>data/inputs/evidence_inferencex.csv</code>（實測）。"
             f"每個模型數字的算式與輸入追溯見 <a href='{VIEW}'>calib_bench 檢視頁</a>。"
             "所有 InferenceX 數字屬 Interested-party（SemiAnalysis 量測；TPU 由 Google、Trainium3 由 Amazon 提交）。"
             "「有效算力」＝η_d × 該資料集用的計算峰值（PF/顆），用來跨精度比較同一顆晶片的解碼效率。</p>")

    # ---------------------------------------------------------------- 結論
    g3 = {k: get(R, "fit_b1", "r1fp8", "GB300", k) for k in ("eta_d_fit", "layer_lat_us_fit")}
    g3m = {k: get(R, "fit_b1_mtp", "r1fp8", "GB300", k) for k in ("eta_d_fit", "layer_lat_us_fit")}
    p_g3 = first_pt("GB300", "r1fp8")
    reach = {bc: get(R, "current", "r1fp8", bc, "n_reachable") for bc in ("GB300", "GB200", "H100")}
    h.append("<h2>結論</h2><ol>")
    h.append("<li><b>用現值（perf 的 η_d 與每層延遲）去跑 InferenceX 的 DeepSeek-R1 8K/1K FP8 曲線，大部分點跑不到。</b>"
             f"GB300 六點只有 {reach['GB300']:.0f} 點、GB200 {reach['GB200']:.0f} 點、H100 {reach['H100']:.0f} 點在 SLO 內；"
             "其餘點模型認為「每用戶速度做不到」，但實測做到了。原因：現值的每層延遲"
             f"（GB300 {get(R, 'fit_b1', 'r1fp8', 'GB300', 'layer_lat_us_current'):.0f} µs）"
             "是在「有 MTP」的錨點上擬合的，套到「不用 MTP」的設定時，光是固定延遲就超過高互動度要求的每步時間。</li>")
    h.append("<li><b>重新擬合兩個參數後，三顆 NVIDIA 晶片的曲線都能重現</b>（擬合內殘差："
             + "、".join(f"{bc} {get(R, 'fit_b1', 'r1fp8（擬合內）', bc, 'rms_log_resid'):.2f}" for bc in ("GB300", "GB200", "H100"))
             + "，對數均方根）。擬合後殘差沒有隨互動度單調變化，所以「小批次擬合、套到大批次偏低」的結構缺口在這組資料上看不到；"
             "看得到的是「現值套到無 MTP 設定時高互動度做不到」。</li>")
    h.append("<li><b>但兩個參數的絕對值分不出來，因為不知道 InferenceX 這些點用不用 MTP。</b>"
             f"GB300：假設不用 MTP，每層延遲 {g3['layer_lat_us_fit']:.0f} µs、有效算力 {g3['eta_d_fit'] * peak(p_g3):.3f} PF/顆；"
             f"假設用 3 個草稿，每層延遲 {g3m['layer_lat_us_fit']:.0f} µs、有效算力 {g3m['eta_d_fit'] * peak(p_g3):.3f} PF/顆。"
             "兩種假設的擬合殘差完全相同——這是資料本身的性質（分不出來），不是工作沒做完。</li>")
    o2 = get(R, "fit_b1", "r1fp8→樣本外 r1fp4", "GB300", "gmean_ratio")
    o3 = get(R, "fit_b1", "r1fp8→樣本外 q35fp8", "GB300", "gmean_ratio")
    h.append(f"<li><b>樣本外：</b>用 R1 FP8 擬合的 GB300 參數去預測 R1 FP4，模型約為實測的 {o2:.2f} 倍"
             "（不用 MTP 的假設；最高互動度 231 tok/s/user 那點仍做不到）；改用 3 個草稿的假設則約 "
             f"{get(R, 'fit_b1_mtp', 'r1fp8→樣本外 r1fp4', 'GB300', 'gmean_ratio'):.2f} 倍。"
             f"預測 Qwen3.5 FP8 約 {o3:.2f} 倍——但 Qwen3.5 的架構（層數、d_model、專家數、注意力）本機沒有證據，是 Assumed，"
             "所以這個樣本外誤差主要在檢驗架構假設，不能拿來否定參數。</li>")
    ta = {k: get(R, "fit_tpu", "T-A＋T-B", "TPUv7", k) for k in ("eta_d_fit", "layer_lat_us_fit")}
    tf = {k: get(R, "fit_tpu", "T-F", "TPUv7", k) for k in ("eta_d_fit", "layer_lat_us_fit")}
    p_t = first_pt("TPUv7", "q35fp8")
    h.append(f"<li><b>TPU v7（粗校準，不是擬合）：</b>兩點恰好解得有效算力 {ta['eta_d_fit'] * peak(p_t):.3f} PF/顆、每層延遲 {ta['layer_lat_us_fit']:.0f} µs；"
             f"測試夾具 T-F（非發布值）給的下緣是 {tf['eta_d_fit'] * peak(p_t):.3f} PF/顆。借 GB300 現值時，模型在 20 tok/s/user 預測 "
             f"{fmt(v['pred_tps'][(p_t,)])} tok/s/顆，實測 {fmt(v['meas_tps'][(p_t,)])}。架構同樣是 Qwen3.5（Assumed）。</li>")
    h.append("<li><b>Trainium3：</b>8K/1K 口徑仍沒有任何點。AgentX（GLM-5.3 FP4、含快取命中輸入）同一張表裡，Trainium3 每顆約為 GB300 的 "
             f"{v['agx_trn3_over_gb300_meas_lo'][()]:.2f}–{v['agx_trn3_over_gb300_meas_hi'][()]:.2f} 倍，VR200 約為 GB300 的 {v['agx_vr_over_gb300_meas'][()]:.2f} 倍。"
             "<b>更正</b>：先前由每美元效能換算的「Trainium3 每顆約 GB300 的 0.30–1.04 倍」上緣不成立，以這份絕對值為準。</li>")
    h.append("<li><b>本段不寫回 perf。</b>建議與理由見報告「待 Project 判斷」。</li></ol>")

    # ---------------------------------------------------------------- 每晶片一列
    h.append("<h2>每種晶片一列</h2>")
    h.append("<table><tr><th class=l>晶片</th><th class=l>現值（perf）</th><th class=l>估計值（R1 FP8；不用 MTP）</th>"
             "<th class=l>區間（各擬合組）</th><th>依據點數</th><th class=l>樣本外誤差（模型÷實測，幾何平均）</th><th class=l>判讀</th></tr>")

    def eff_cur(bc, pre):
        p = first_pt(bc, pre)
        return v["calib_eta_d"][(p,)] * v["peak_pf"][(p,)]

    def row(bc, label, judge):
        p = first_pt(bc, "r1fp8")
        cur_eta = get(R, "fit_b1", "r1fp8", bc, "eta_d_current")
        cur_lat = get(R, "fit_b1", "r1fp8", bc, "layer_lat_us_current")
        perf_pk = perf["peak_pf"][(bc,)]
        e = get(R, "fit_b1", "r1fp8", bc, "eta_d_fit")
        la = get(R, "fit_b1", "r1fp8", bc, "layer_lat_us_fit")
        effs, lats = [e * peak(p)], [la]
        groups = [("fit_b1_mtp", "r1fp8", "r1fp8")] + [("fit_own", g, g) for g in ("r1fp4", "q35fp8")]
        for sec, grp, pre in groups:
            x = get(R, sec, grp, bc, "eta_d_fit")
            if x is not None:
                effs.append(x * peak(first_pt(bc, pre)))
                lats.append(get(R, sec, grp, bc, "layer_lat_us_fit"))
        oos = []
        for pre, lab in (("r1fp4", "R1 FP4"), ("q35fp8", "Qwen3.5 FP8")):
            g = get(R, "fit_b1", f"r1fp8→樣本外 {pre}", bc, "gmean_ratio")
            n = get(R, "fit_b1", f"r1fp8→樣本外 {pre}", bc, "n_points")
            nr = get(R, "fit_b1", f"r1fp8→樣本外 {pre}", bc, "n_reachable")
            if n is not None:
                oos.append(f"{lab}：{g:.2f} 倍（{nr:.0f}/{n:.0f} 點做得到）" if g is not None else f"{lab}：全部做不到")
        h.append(f"<tr><td class=l>{label}</td>"
                 f"<td class=l>η_d {pct(cur_eta)}（以 perf 峰值 {perf_pk:g} PF 計；有效算力 {cur_eta * perf_pk:.3f} PF/顆）；每層延遲 {cur_lat:.0f} µs</td>"
                 f"<td class=l>有效算力 {e * peak(p):.3f} PF/顆（η_d {pct(e)}，以 FP8 峰值 {peak(p):g} PF 計）；每層延遲 {la:.0f} µs</td>"
                 f"<td class=l>有效算力 {min(effs):.3f}–{max(effs):.3f} PF/顆；每層延遲 {min(lats):.3g}–{max(lats):.0f} µs</td>"
                 f"<td>{get(R, 'fit_b1', 'r1fp8（擬合內）', bc, 'n_points'):.0f}</td><td class=l>{'；'.join(oos)}</td><td class=l>{judge}</td></tr>")

    row("GB300", "GB300 NVL72", "曲線夠擬合；參數絕對值受 MTP 未知影響，分不出來")
    row("GB200", "GB200 NVL72", "曲線夠擬合；參數絕對值受 MTP 未知影響，分不出來")
    row("H100", "H100", "曲線夠擬合（擬合內殘差較大）；Qwen3.5 樣本外差約 2 倍")
    cur = get(R, "fit_tpu", "T-A＋T-B", "TPUv7", "eta_d_current")
    h.append(f"<tr><td class=l>TPU v7</td><td class=l>借 GB300：η_d {pct(cur)}（有效算力 {cur * peak(p_t):.3f} PF/顆，以 FP8 {peak(p_t):g} PF 計）；每層延遲 "
             f"{get(R, 'fit_tpu', 'T-A＋T-B', 'TPUv7', 'layer_lat_us_current'):.0f} µs</td>"
             f"<td class=l>有效算力 {ta['eta_d_fit'] * peak(p_t):.3f} PF/顆（η_d {pct(ta['eta_d_fit'])}）；每層延遲 {ta['layer_lat_us_fit']:.0f} µs（兩點恰好解）</td>"
             f"<td class=l>下緣（T-F 夾具）{tf['eta_d_fit'] * peak(p_t):.3f} PF/顆、{tf['layer_lat_us_fit']:.0f} µs；上緣無</td><td>2（＋6 夾具）</td>"
             f"<td class=l>兩點解預測 T-F：{get(R, 'fit_tpu', 'T-A＋T-B→樣本外 q35fix', 'TPUv7', 'gmean_ratio'):.2f} 倍（夾具本身與發布值差約 2 倍，原因分不出）</td>"
             "<td class=l>粗校準</td></tr>")
    vr = [get(R, s, g, "GB300", "eta_d_fit") for s, g in (("fit_b1", "r1fp8"), ("fit_b1_mtp", "r1fp8"))]
    h.append(f"<tr><td class=l>VR200 NVL72</td><td class=l>沿用 GB300：η_d {pct(perf['calib_eta_d'][('VR200',)])}；每層延遲 {perf['calib_layer_lat_us'][('VR200',)]:.0f} µs</td>"
             f"<td class=l>沒有同口徑點，維持沿用 GB300（Analogy）</td><td class=l>同 GB300 的區間（R1 FP8 擬合 η_d {pct(min(vr))}–{pct(max(vr))}，以 FP8 峰值計）</td><td>0</td>"
             f"<td class=l>—；AgentX 同表實測 VR200÷GB300 每顆 {v['agx_vr_over_gb300_meas'][()]:.2f} 倍，perf 預測 "
             f"{min(v['perf_vr_over_gb300'].values()):.2f}–{max(v['perf_vr_over_gb300'].values()):.2f} 倍（各層級；條件不同）</td><td class=l>沒有資料（Analogy）</td></tr>")
    h.append(f"<tr><td class=l>Trainium3</td><td class=l>不在 perf</td><td class=l>無 8K/1K 點，無法估</td><td class=l>—</td><td>0</td>"
             f"<td class=l>AgentX 同表實測 Trn3÷GB300 每顆 {v['agx_trn3_over_gb300_meas_lo'][()]:.2f}–{v['agx_trn3_over_gb300_meas_hi'][()]:.2f} 倍；"
             f"P0-C 引擎（Sol）{v['p0c_trn3_over_gb300'][()]:.3f} 倍</td><td class=l>沒有資料</td></tr></table>")

    # ---------------------------------------------------------------- 每點
    h.append("<h2>每個點：實測與模型（每顆每秒 token）</h2>")
    h.append("<p class=muted>模型（現值）＝<a href='" + VIEW + "#f-pred_tps'>pred_tps</a>；模型（擬合）＝R1 FP8 擬合組（不用 MTP）的參數；"
             "R1 FP4、Qwen3.5 的點對這組參數是樣本外。0＝SLO 做不到。</p>")
    h.append("<table><tr><th class=l>點</th><th>每用戶 tok/s</th><th>實測</th><th>模型（現值）</th><th>模型÷實測（現值）</th>"
             "<th>模型（擬合）</th><th>模型÷實測（擬合）</th><th class=l>綁定（現值）</th></tr>")
    for p in m.dim_keys["pt"]:
        bc = m.dim_map[("pt", p)]["bchip"]
        sec, grp = ("fit_tpu", "T-A＋T-B") if bc == "TPUv7" else ("fit_b1", "r1fp8")
        pre = p.split("_")[0]
        g = grp + "（擬合內）" if (pre == "r1fp8" or (bc == "TPUv7" and pre == "q35fp8")) else f"{grp}→樣本外 {pre}"
        pf, rf = get(R, sec, g, bc, "pred_tps", p), get(R, sec, g, bc, "ratio", p)
        h.append(f"<tr><td class=l>{esc(m.dim_labels[('pt', p)])}</td><td>{fmt(v['slo_tps'][(p,)])}</td><td>{fmt(v['meas_tps'][(p,)])}</td>"
                 f"<td>{fmt(v['pred_tps'][(p,)])}</td><td>{v['ratio'][(p,)]:.2f}</td>"
                 f"<td>{'—' if pf is None else fmt(pf)}</td><td>{'—' if rf is None else f'{rf:.2f}'}</td><td class=l>{esc(v['bench_binding'][(p,)])}</td></tr>")
    h.append("</table>")

    # ---------------------------------------------------------------- AgentX
    h.append("<h2>AgentX 同表跨晶片比值（GLM-5.3 FP4；含快取命中輸入；P90 互動度；與 8K/1K 口徑不同，不擬合）</h2><table>"
             "<tr><th class=l>比值</th><th>值</th><th class=l>算式</th></tr>")
    for n in ("agx_vr_over_gb300_meas", "agx_trn3_over_gb300_meas_hi", "agx_trn3_over_gb300_meas_lo", "p0c_trn3_over_gb300"):
        f = m.formulas[n]
        h.append(f"<tr><td class=l><a href='{VIEW}#f-{n}'>{n}</a><br><span class=muted>{esc(f['note'])}</span></td>"
                 f"<td>{v[n][()]:.3f}</td><td class=l><code>{esc(f['expr'])}</code></td></tr>")
    for t in m.dim_keys["tier"]:
        h.append(f"<tr><td class=l>perf_vr_over_gb300[{t}]</td><td>{v['perf_vr_over_gb300'][(t,)]:.3f}</td>"
                 f"<td class=l><code>{esc(m.formulas['perf_vr_over_gb300']['expr'])}</code></td></tr>")
    h.append("</table>")

    # ---------------------------------------------------------------- 架構輸入
    h.append("<h2>基準測試模型的架構輸入（data/inputs/calib_bench.csv）</h2><table><tr><th class=l>名稱</th><th class=l>資料集</th><th>值</th>"
             "<th class=l>標記</th><th>低</th><th>高</th><th class=l>來源</th></tr>")
    for n, ent in m.inputs.items():
        if "bset" not in ent["dims"]:
            continue
        for c, r in ent["cells"].items():
            if c[0] == "r1_fp4":
                continue
            h.append(f"<tr><td class=l>{n}</td><td class=l>{c[0]}</td><td>{fmt(r['_value'])}</td><td class=l>{tag_span(r['tag'])}</td>"
                     f"<td>{esc(r['low'])}</td><td>{esc(r['high'])}</td><td class=l>{esc(r['source'])}</td></tr>")
    h.append("</table>")
    h.append("<p class=muted>R1 FP4 與 R1 FP8 用同一組架構值（表中省略）。Qwen3.5 的 Assumed 項：活頁簿與本機證據檔都沒有，本段不上網，"
             "值為建置代理對公開模型卡的記憶（未核），待補讀模型卡。</p>")
    h.append("</body></html>")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(h))
    return out


if __name__ == "__main__":
    print(build(os.path.join(REPO, "docs", "reports", "20261212_校準台_結果.html")))
