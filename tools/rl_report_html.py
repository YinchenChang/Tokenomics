"""段 3A 給 Andy 的頁面：docs/reports/20261212_強化學習算力_rollout對trainer_v1.html（第二輪）。

只讀結果表與計算器（rl_compute、rl_validate、rl_engine_check、rl_inputs 與 tools/rl_cases.py 產生的 CSV），不寫任何數值參數。
用法：python3 tools/rl_report_html.py
"""
import csv
import html
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402

OUT = os.path.join(REPO, "docs", "reports", "20261212_強化學習算力_rollout對trainer_v1.html")
RES = os.path.join(REPO, "data", "results")
TIERS = [("Astra", "一級"), ("Sol", "二級"), ("Terra", "三級"), ("Luna", "四級")]
GENS = ["H100", "GB200", "GB300", "VR200", "RubinUltra"]
NX = [("TPUv7", "TPU v7（粗校準）"), ("Trn3", "Trainium3（借 GB300）"), ("Trn2g", "Trainium2（借 GB300）"), ("Trn2h", "Trainium2（借 H100）")]
SLAB = {"step_s": "允許步長", "osl": "輸出長度", "eta_pair": "解碼效率（與每層延遲成對）", "isl": "輸入長度", "mfu_pre": "預訓練 MFU",
        "wait_sched": "rollout 排程空檔", "rl_trainer_mfu_coef": "RL 係數", "wait_trainer": "trainer 等資料", "ref_fwd": "參考模型前向（有／無）",
        "value_fwd": "價值模型前向（有／無）", "wait_env": "rollout 等環境", "goodput": "有效時間比例", "turns": "回合數",
        "wait_sync": "權重同步", "prefix_shared": "共用開頭比例", "group": "每題樣本數", "tasks": "題數", "epochs": "輪數", "grad_passes": "每次 rollout 的權重更新次數"}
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
        return f"不適用（固定值 {html.escape(lw)}）"
    return f"{html.escape(lw)}–{html.escape(hg)}"


def esc(s):
    return html.escape(str(s))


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
    a("<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'><title>強化學習算力：rollout 對 trainer v1（第二輪）</title>"
      "<style>body{font-family:sans-serif;max-width:1150px;margin:2em auto;line-height:1.55;padding:0 1em}"
      "table{border-collapse:collapse;margin:.6em 0 1.2em}td,th{border:1px solid #bbb;padding:3px 7px;font-size:13px;vertical-align:top}"
      "th{background:#f0f0f0}code{font-size:12px;background:#f6f6f6}.n{text-align:right}.box{background:#fff8e6;border:1px solid #e0c070;padding:.6em 1em}"
      ".fix{background:#eef6ff;border:1px solid #9bc;padding:.5em 1em}small{color:#555}</style></head><body>")
    a("<h1>強化學習算力：rollout 對 trainer（段 3A，v1 第二輪）</h1>")
    a("<p><small>2026-12-12。模組：rl_inputs、rl_compute、rl_validate、rl_engine_check。記帳規則：一顆 GPU 被某項工作占住、別人不能用，那段時間全算在這項工作上；"
      "每項同時給「有效 GPU 小時」（真的在算）與「占用 GPU 小時」＝有效 ÷（1 − 等待比例）。等級：一級＝Astra、二級＝Sol、三級＝Terra、四級＝Luna。"
      "適用「高不確定性預估工作原則」。<b>效率的分母規則</b>：每個效率都寫明相對哪個精度的峰值；比較兩個效率前先換成同一個峰值（或比實體 FLOP/秒）。"
      "trainer 利用率一律是 FP8 口徑（分母＝FP8 訓練峰值）；rollout 解碼效率是占「該次 rollout 實際精度的峰值」（Blackwell 起為 NVFP4，H100 為 FP8，Olmo 3 的 BF16 rollout 用 BF16 峰值）。</small></p>")
    a("<div class='fix'><b>第二輪更正（獨立核對 P5-V 不通過後）</b>：(1) 第一輪把 FP8 口徑的 trainer 利用率乘上 BF16 峰值，trainer 預測÷實際寫成 2.78，是分母錯了一倍；改正後約 1.4。"
      "(2) 第一輪用的「PR #220 校準值」（H100 1.01%、VR200 9.54%）已被獨立核對判不通過（P1-V M1、M3），整組移除，不進任何結論；解碼效率改用 master 的中心（v22.6）與區間。"
      "(3) Olmo 3 架構與精度改用官方 config 與 open-instruct 原始碼（P5-S）；滑窗層另寫正確算式。(4) rollout 速度下限改為「每條軌跡輸出 ÷ 允許的步長」。"
      "(5)「trainer 約 30% 利用率」不是 Olmo 作者原話，是由顆數與等待比例推得的 BF16 口徑數字（Derived，同源）。</div>")

    # ---- 1. 結論 ----
    A = ("VR200", "Astra")
    a("<h2>1. 結論先講（一級模型、VR200）</h2><div class='box'>")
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
    a(f"<p><b>rollout ÷ trainer 占用比：中心 {f(c('base', *A, 'ratio_occ'))}</b>；有效比 {f(c('base', *A, 'ratio_eff'))}。"
      f"與公開案例的顆數比（1 到 5）<b>同量級或偏低，不能說低於</b>：只動效率時 {f(c('eff_min', *A, 'ratio_occ'))}–{f(c('eff_max', *A, 'ratio_occ'))}"
      f"（涵蓋 1 到 3.7）；效率端點再加上步長、輸出與輸入長度的端點時 {f(full_lo)}–{f(full_hi)}（涵蓋整個 1 到 5）。</p><ul>"
      f"<li>只動效率（解碼效率與延遲成對取 master 區間、trainer 的預訓練 MFU、RL 係數、有效時間比例；每項各取使比值最小／最大的一端）：占用比 {f(c('eff_min', *A, 'ratio_occ'))}–{f(c('eff_max', *A, 'ratio_occ'))}；有效比 {f(c('eff_min', *A, 'ratio_eff'))}–{f(c('eff_max', *A, 'ratio_eff'))}。<b>這個區間不含形狀輸入</b>（步長、輸出與輸入長度等），也沒有動 VR200 的批次口徑倍數。</li>"
      f"<li>效率加等待（再加四項等待的端點）：占用比 {f(c('effwait_min', *A, 'ratio_occ'))}–{f(c('effwait_max', *A, 'ratio_occ'))}。</li>"
      f"<li>效率端點再加形狀端點（全範圍）：低端＝效率低端 ＋ 輸出 {f(float(rc.ext['training'].inputs['rollout_ref_osl']['cells'][('Astra',)]['low']))}、輸入 {f(float(rc.ext['training'].inputs['rollout_ref_isl']['cells'][('Astra',)]['high']))} tok → {f(c('effosl_isl_min', *A, 'ratio_occ'))}；"
      f"高端＝效率高端 ＋ 步長 {f(float(ri.inputs['rl_step_s']['cells'][()]['low']))} 秒 → {f(c('effstep_max', *A, 'ratio_occ'))}。步長、輸出、輸入三項同時取使比值變大的一端時，{esc(c('effstep_osl_isl_max', *A, 'ratio_occ'))}（rollout 達不到速度下限）。</li>"
      f"<li>形狀與等待同向取端點（題數、樣本、長度、輪數、回合、步長、四項等待一起取低端或一起取高端）：{f(c('low', *A, 'ratio_occ'))}–{f(c('high', *A, 'ratio_occ'))}。同向一起動時，增加 rollout 與 trainer 工作量的輸入互相抵消；但步長與輸出長度只作用在 rollout 的速度下限，單獨動時變化大（見下方敏感度）。</li>"
      f"<li>情境：trainer 的「訓練利用率 × 有效時間」取 Olmo 3（H100）的隱含值 {pct(need)}（分母：H100 FP8 峰值 {f(tpk_h, 4)} PF）；模型在 VR200 的同口徑值為 {tu_vr * gp * 100:.4g}%"
      f"（＝利用率 {pct(tu_vr)} × 有效時間 {f(gp)}；分母：VR200 FP8 峰值 {f(tpk_vr)} PF；利用率已含世代倍數 {f(genm)}）→ 占用比 {f(c('olmo3_trainer_eff', *A, 'ratio_occ'))}。"
      f"若保留世代倍數 {f(genm)}（VR200 取 {pct(need * genm)}）→ {c('olmo3_trainer_eff_genmult', *A, 'ratio_occ'):#.3g}。</li>"
      f"<li>情境：rollout 時間依<b>同精度（4 位元）</b>的低互動度實測點縮放（GB300 FP4 一點，模型÷實測 {f(gb_same)}；VR200 類比 GB300）→ 占用比 {f(c('ixcal_sameprec', *A, 'ratio_occ'))}。"
      f"注意：VR200 的解碼效率另乘 v22.6 批次口徑倍數 {f(vr_mult)}（Derived，{f(float(bm_row['low']))}–{f(float(bm_row['high']))}），GB300 檢驗點的倍數是 {f(gb_mult)}。"
      f"若 VR200 照 GB300 不乘 {f(vr_mult)}，占用比為 {f(c('vr200_nomult', *A, 'ratio_occ'))}，再依實測縮放為 {f(c('vr200_nomult_ixcal', *A, 'ratio_occ'))}。</li>"
      f"<li>僅供參考、精度不同：GB300 FP8 點（模型÷實測 {f(gb_other)}）檢驗的是「把 4 位元效率比例套到 8 位元峰值」，與 4 位元 rollout 精度不同，不用於上面的情境；若硬用，占用比為 {f(c('ixcal_otherprec_ref', *A, 'ratio_occ'))}。</li>"
      f"<li>情境：若新晶片上 rollout 的相對效率與 Olmo 3 在 H100 上一樣差（只有一條類比路徑）→ 占用比 {f(c('olmo3_rel_eff_min', *A, 'ratio_occ'))}–{f(c('olmo3_rel_eff_max', *A, 'ratio_occ'))}；有效比 {f(c('olmo3_rel_eff_min', *A, 'ratio_eff'))}–{f(c('olmo3_rel_eff_max', *A, 'ratio_eff'))}。</li></ul>")
    a("<p><b>與公開案例怎麼比</b>：公開的顆數比（LlamaRL 405B 1：1、SemiAnalysis GLM-5 1：1、Olmo 3 32B 2.5：1、INTELLECT-3 2.75：1、SemiAnalysis Qwen3-235B 3：1、Olmo 3 7B 3.5：1、阿里巴巴 RollArt 生產 5：1；各為單一來源）"
      "是<b>分配量</b>，等待已含在內，對應模型的<b>占用比</b>。模型中心落在 1：1 附近；只動效率的區間涵蓋 1：1 到約 3.7：1，再加上形狀端點涵蓋整個 1：1 到 5：1，所以<b>與公開案例同量級或偏低，不能說低於</b>。</p>")
    a(f"<p><b>有效比並列</b>：Olmo 3（H100、BF16、32B 稠密）實際的有效比是 {f(w['act_ratio_eff_min'][('olmo3_32b',)])}–{f(w['act_ratio_eff_max'][('olmo3_32b',)])}"
      f"（actor 忙碌比例未揭露：下緣取模型預測的忙碌、上緣取 100%）；模型對 Olmo 3 本身算出 {f(w['pred_ratio_eff'][('olmo3_32b',)])}；模型對一級模型在 VR200 上算出 {f(c('base', *A, 'ratio_eff'))}。"
      f"差距來自 rollout 的相對效率：真的在算時 trainer 每顆算力 ÷ rollout 每顆算力（兩邊都換成實體 FLOP/秒），Olmo 實況 {f(w['f_speed_act_min'][('olmo3_32b',)])}–{f(w['f_speed_act_max'][('olmo3_32b',)])}、模型對 Olmo {f(w['f_speed_model'][('olmo3_32b',)])}、"
      f"模型對一級 VR200 {f(c('base', *A, 'f_speed'))}。VR200 的較低值來自三個假設：新晶片（VR200 解碼效率＝GB300 的值 {pct(gb_eta)} × 批次口徑倍數 {f(vr_mult)}＝{pct(vr_eta)}，都占 NVFP4 峰值，沒有 VR200 實測）、4 位元權重與 NVFP4 峰值、MoE（每 token 只讀啟用參數）。這些是 Assumed／Analogy／Derived，不是量測。</p>")
    order = sorted(csens, key=lambda k: (k != "step_s", -(max(csens[k].values()) / min(csens[k].values()))))
    items = []
    flat = []
    for k in order:
        lo_, hi_ = min(csens[k].values()), max(csens[k].values())
        if abs(hi_ / lo_ - 1) < 10 ** -3:
            flat.append(SLAB.get(k, k))
        else:
            items.append(f"{esc(SLAB.get(k, k))} {f(lo_)}–{f(hi_)}")
    a(f"<p><b>比值最敏感的輸入</b>（一次一項取 low／high，其他不動；一級 VR200 占用比，中心 {f(c('base', *A, 'ratio_occ'))}）：" + "、".join(items)
      + f"。不影響比值（變動小於千分之一）：{esc('、'.join(flat))}。<b>「只動效率」的 {f(c('eff_min', *A, 'ratio_occ'))}–{f(c('eff_max', *A, 'ratio_occ'))} 不含形狀</b>；"
      "步長與輸出長度只改 rollout 的速度下限，不會同時放大兩邊。</p></div>")

    # ---- 2. 拆解 ----
    a("<h2>2. 一個樣本的拆解（VR200、base）</h2>")
    a("<table><tr><th>項目</th>" + "".join(f"<th>{lab}</th>" for _, lab in TIERS) + "<th>算式（名稱）</th></tr>")
    rows = [("每個樣本輸入 tok", "isl", "tier", None), ("　真正 prefill 的新輸入 tok", "in_fresh", "tier", None),
            ("　快取輸入 tok（共用開頭＋多回合重讀）", "in_cached", "tier", None), ("每個樣本輸出 tok", "osl", "tier", None),
            ("允許步長 秒", "step_s", "s", None), ("每用戶速度下限 tok/s", "slo_tps", "tier", None),
            ("批次（序列/GPU）", "batch", "gt", None), ("綁定", "binding", "gt", None),
            (f"解碼效率（占 NVFP4 {f(v['peak_pf'][('VR200',)])} PF；＝GB300 的值 {pct(gb_eta)} × 批次口徑倍數 {f(vr_mult)}）", "eta_d", "g", "p"),
            ("decode GPU 秒／百萬輸出 token", "gpu_s_per_m_decode", "gt", None),
            ("rollout 有效 GPU 秒", "roll_eff_s", "gt", None), ("trainer 側有效 GPU 秒", "trainer_side_eff_s", "gt", None),
            (f"trainer 利用率（占 FP8 {f(tpk_vr)} PF；不含有效時間 {f(gp)}）", "trainer_util", "g", "p"),
            (f"trainer 利用率 × 有效時間（占 FP8 {f(tpk_vr)} PF；與 Olmo 3 隱含的 {pct(need)} 同口徑，後者分母為 H100 FP8 {f(tpk_h, 4)} PF）", "trainer_util*goodput", "tug", "p4"),
            ("拆解一：運算量比 rollout÷trainer", "f_flops", "gt", None), ("拆解二：真的在算時 trainer 每顆算力 ÷ rollout 每顆算力（實體 FLOP/秒）", "f_speed", "gt", None),
            ("拆解三：（1−trainer 等資料）÷（1−rollout 等待）", "f_wait", "s", None), ("＝ rollout÷trainer（占用）", "ratio_occ", "gt", None),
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
    a("</table><p><small>等待（rl_inputs，Analogy／Assumed）：trainer 等資料 " + pct(v["wait_trainer"][()]) + "（30–75%）；rollout 等環境 "
      + pct(v["wait_env"][()]) + "（0–15%）、排程空檔 " + pct(v["wait_sched"][()]) + "（0–54%）、權重同步 " + pct(v["wait_sync"][()]) + "（0–3.4%）。"
      "rollout 用 perf_batch 的批次推論引擎由下而上算（權重與 KV 讀取、批次、速度下限、MTP 3 草稿），trainer 是 token × 每 token 訓練 FLOPs ÷（FP8 峰值 × 訓練利用率 × 有效時間比例）。</small></p>")

    # ---- 3. 驗證 ----
    a("<h2>3. 用公開訓練驗證（同一組算式；解碼效率中心＝master v22.6）</h2>")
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
      f"{pct(v['roll_wait'][()])}、高端 72%）；解碼效率取 low（0.55%）時預測超過占用（不可能），取 high 時須 89% 等待。"
      f"(3) R1-Zero：須有 {pct(w['implied_idle_total'][('r1zero',)])} 的閒置（共用分時的切換、卸載與載入）；照工作單字面（× 16）預測 {f(w['r_total_literal'][('r1zero',)])} 倍，不可能。</p>")
    a("<p><small>缺的格：Olmo 3 750 步那次的牆鐘（改用 750 步 × 576–1,000 秒）、平均輸出長度（只有 14,628 一個例子）、actor 的忙碌比例、75% 等待與「每步 1,000 秒中 125 秒訓練」兩個口徑如何調和；"
      "R1-Zero 的平均長度（第三方讀圖）、MTP 草稿數、H800 互連（沿用 H100）、rollout 與 trainer 是否共用同一批 GPU（P5-S：原文只說模組用完卸載）。H100 解碼效率是在 FP8 資料上擬合，套到 BF16 rollout 時假設「效率比例不隨精度變」。</small></p>")

    # ---- 4. 批次引擎檢驗 ----
    a("<h2>4. 批次引擎對低互動度實測點（最接近 rollout 條件）</h2>")
    a("<table><tr><th>實測點（InferenceX，DeepSeek-R1 8K/1K）</th><th>精度與峰值</th><th>實測每顆 tok/s</th><th>模型（解碼效率中心）</th><th>模型÷實測：中心</th><th>low</th><th>high</th><th>互動服務引擎（perf）÷實測</th></tr>")
    for (p,) in e["ratio"]:
        a(f"<tr><td>{esc(re_.dim_labels.get(('rxp', p), p))}</td><td>{f(e['peak_pf'][(p,)])} PF</td><td class='n'>{f(e['meas_tps'][(p,)])}</td><td class='n'>{f(e['pred_tps'][(p,)])}</td>"
          f"<td class='n'><b>{f(e['ratio'][(p,)])}</b></td><td class='n'>{f(ec[('low', p, 'ratio')])}</td><td class='n'>{f(ec[('high', p, 'ratio')])}</td><td class='n'>{f(e['ratio_serving'][(p,)])}</td></tr>")
    a("</table><p><small>代進批次引擎的條件：同一個模型（DeepSeek-R1，架構在 calib_bench）、同精度、ISL 8,192／OSL 1,024、速度下限＝該點的每用戶速度、無服務快取。"
      "與 rollout 條件不同的地方：(1) 每顆 tok/s 含輸入 token（模型同樣含）；(2) 實測有推測解碼（MTP，草稿數未知；模型用 3 草稿）；(3) 分離式部署（prefill 與 decode 分開；模型以工作量配比）；"
      "(4) 輸出只有 1,024、上下文 9K，rollout 是數萬 token；(5) GB200 的批次口徑倍數 2.05 使批次引擎比互動服務引擎快。H200 的點（12.9 tok/s/user、3,370 tok/s）不在 perf 的晶片表，沒有算。"
      f"(6) GB300 FP8 那一點用的是 4 位元口徑的解碼效率（perf.csv：占 4 位元計算峰值）乘 FP8 峰值，它檢驗的是「效率比例跨精度沿用」，不是 4 位元 rollout。"
      f"(7) 檢驗點都沒有 VR200 的批次口徑倍數（GB300 為 {f(gb_mult)}）；VR200 rollout 的解碼效率另乘 {f(vr_mult)}。"
      "用法：模型÷實測 &lt; 1 表示模型高估時間；rollout 時間 × 本值＝與實測一樣快時的時間。第 1 節「依實測點縮放」情境<b>只用與 rollout 同精度的點</b>：GB300 FP4、GB200 FP4、H100 FP8 各一點；VR200 以 GB300 FP4 類比；GB300 FP8 點只列為參考。</small></p>")

    # ---- 5. 等級 × 晶片 ----
    a("<h2>5. 四個等級 × 各晶片：整個強化學習的占用 GPU 小時（base）</h2>")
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
    a("<h2>6. 只能假設或類比的格</h2><table><tr><th>模組</th><th>名稱</th><th>值</th><th>區間（標記）</th><th>說明</th></tr>")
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
                  f"<td>{rng}（{esc(row['tag'])}）</td><td><small>{esc(row['note_zh'][:180])}</small></td></tr>")
    a("</table>")

    # ---- 7. 離峰 ----
    occ = v["roll_occ_gpuh"][K(rc, "roll_occ_gpuh", tier="Astra", gen="VR200")]
    hi = float(ri.inputs["rl_borrow_frac"]["cells"][()]["high"])
    a("<h2>7. 離峰借用（占用量照算；可借用比例另列）</h2><p>一級 VR200（base）rollout 占用 " + f(occ) + " GPU 小時；可放在離峰閒置推論機隊上跑的比例沒有任何模型商揭露（P0-H、P5-R），只給 0–" + f(hi)
      + "，即 0–" + f(occ * hi) + " GPU 小時（不從占用扣除）。參考：P0-H 1 GW 服務機隊離峰閒置（時間平均）約 0.31–0.61；DeepSeek 自述夜間縮減推論節點轉研究與訓練（無比例）；DeepSeek V4 rollout 可被搶占後續跑（機制）。</p>")

    # ---- 8. 輸入來源 ----
    a("<h2>8. 輸入來源（rl_inputs）</h2><table><tr><th>名稱</th><th>值</th><th>區間</th><th>標記</th><th>來源</th></tr>")
    for n, ent in ri.inputs.items():
        row = ent["cells"][()]
        a(f"<tr><td>{esc(n)}<br><small>{esc(row.get('label_zh', ''))}</small></td><td class='n'>{f(row['_value'])}</td><td>{rng_of(row)}</td>"
          f"<td>{esc(row['tag'])}</td><td><small>{esc(row['source'])}</small></td></tr>")
    for n, fm in ri.formulas.items():
        a(f"<tr><td>{esc(n)}</td><td class='n'>{f(next(iter(ri.values[n].values())))}</td><td>見 training</td><td>跨模組引用</td><td><small>{expr(ri, n)}：{esc(fm['note'])}</small></td></tr>")
    a("</table><p><small>完整算式與輸入追溯：data/formulas/rl_compute.csv、rl_validate.csv、rl_engine_check.csv；結果：data/results/rl_*.csv。產生：python3 tools/rl_cases.py；python3 tools/rl_report_html.py。</small></p>")
    a("</body></html>")
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(P))
    print("已寫入", os.path.relpath(OUT, REPO))


if __name__ == "__main__":
    main()
