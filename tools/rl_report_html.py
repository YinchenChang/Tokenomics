"""段 3A 給 Andy 的頁面：docs/reports/20261212_強化學習算力_rollout對trainer_v1.html。

只讀結果表與計算器（rl_compute、rl_validate、rl_inputs、tools/rl_cases.py 產生的 CSV），不寫任何數值參數。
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
ETA = {"master": "解碼效率＝master 現值（v22.6）", "pr220": "解碼效率＝PR #220 校準（尚未合併）"}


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


def pct(x):
    return html.escape(x) if isinstance(x, str) else f"{x * 100:.3g}%"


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
    ri = load("rl_inputs", REPO)
    ri.compute()
    cases = {}
    for r in read("rl_compute_cases.csv"):
        cases[(r["case"], r["etaset"], r["gen"], r["tier"], r["name"])] = num(r["value"])
    vsens = read("rl_validate_sens.csv")

    def C(case, es, g, t, n):
        return cases.get((case, es, g, t, n), cases.get((case, es, "", t, n), cases.get((case, es, g, "", n))))

    def K(m, n, **kw):
        return tuple(kw[d] for d in m.dims_of(n))

    def expr(m, n):
        fm = m.formulas[n]
        src = f"（沿用 {fm['reused_from']}）" if fm["reused_from"] else ""
        return f"<code>{esc(fm['expr'])}</code>{esc(src)}"

    P = []
    a = P.append
    a("<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'><title>強化學習算力：rollout 對 trainer v1</title>"
      "<style>body{font-family:sans-serif;max-width:1100px;margin:2em auto;line-height:1.55;padding:0 1em}"
      "table{border-collapse:collapse;margin:.6em 0 1.2em}td,th{border:1px solid #bbb;padding:3px 7px;font-size:13px;vertical-align:top}"
      "th{background:#f0f0f0}code{font-size:12px;background:#f6f6f6}.n{text-align:right}.box{background:#fff8e6;border:1px solid #e0c070;padding:.6em 1em}"
      "small{color:#555}</style></head><body>")
    a("<h1>強化學習算力：rollout 對 trainer（段 3A，v1）</h1>")
    a("<p><small>2026-12-12。模組：rl_inputs、rl_compute、rl_validate（文字資料庫）。記帳規則：一顆 GPU 被某項工作占住、別人不能用，那段時間全算在這項工作上；"
      "每項同時給「有效 GPU 小時」（真的在算）與「占用 GPU 小時」＝有效 ÷（1 − 等待比例）。等級：一級＝Astra、二級＝Sol、三級＝Terra、四級＝Luna。"
      "適用「高不確定性預估工作原則」：沒有證據的輸入只給區間；base 只是讓計算能跑的中心值。</small></p>")

    # ---- 1. 結論 ----
    a("<h2>1. 結論先講</h2><div class='box'>")
    for es in ("master", "pr220"):
        lo, ba, hi = (C(c, es, "VR200", "Astra", "ratio_occ") for c in ("low", "base", "high"))
        elo, eba, ehi = (C(c, es, "VR200", "Astra", "ratio_eff") for c in ("low", "base", "high"))
        mn, mx = C("ratio_min", es, "VR200", "Astra", "ratio_occ"), C("ratio_max", es, "VR200", "Astra", "ratio_occ")
        a(f"<p><b>{esc(ETA[es])}</b>：一級模型在 VR200 上 rollout ÷ trainer，<b>占用 {f(ba)}</b>（形狀與等待同向取端點 {f(lo)}–{f(hi)}；"
          f"每項各取使比值最小／最大的一端 {f(mn)}–{f(mx)}）；有效 {f(eba)}（{f(elo)}–{f(ehi)}）。</p>")
        o = C("olmo3_trainer_eff", es, "VR200", "Astra", "ratio_occ")
        a(f"<p>　若 trainer 的效率等於 Olmo 3 實際隱含的值（見第 4 節「必須成立」），占用比會變成 <b>{f(o)}</b>。</p>")
    a("<p>公開案例（分配顆數，rollout：trainer）：LlamaRL 405B 1：1、SemiAnalysis GLM-5 1：1、Olmo 3 32B 2.5：1（作者說算力約 5 倍）、INTELLECT-3 2.75：1、"
      "SemiAnalysis Qwen3-235B 3：1、Olmo 3 7B 3.5：1、阿里巴巴 RollArt 生產 5：1（P5-R 第 0 節，各為單一來源）。</p>"
      "<p><b>讀法</b>：由下而上算出的比值落在公開案例的下緣或以下。驗證（第 4 節）指出主要原因在 trainer 側：模型的 trainer 效率（training 的預訓練 MFU × RL 係數 × 有效時間比例）"
      "對 Olmo 3 的預測是實際的 " + f(w["r_trainer"][("olmo3_32b",)]) + " 倍（模型的 trainer 太慢）；rollout 側在 master 解碼效率下預測是 actor 占用的 "
      + f(w["r_roll"][("olmo3_32b", "v226")]) + "（差額可由等待解釋），在 PR #220 校準值下是 " + f(w["r_roll"][("olmo3_32b", "pr220")])
      + " 倍（超過 1，不能由等待解釋，代表校準後的 H100 解碼偏慢）。所以公開案例的「rollout 占用多」，在本模型裡主要對應到 trainer 很快、加上 rollout 有大量等待，"
      "不是 rollout 本身的運算量大（每個樣本 rollout 運算量只有 trainer 的約三分之一）。</p></div>")

    # ---- 2. 拆解 ----
    a("<h2>2. 為什麼 rollout 占用比 trainer 多或少：一個樣本的拆解（VR200、base、master 解碼效率）</h2>")
    a("<table><tr><th>項目</th>" + "".join(f"<th>{lab}</th>" for _, lab in TIERS) + "<th>算式（名稱）</th></tr>")
    rows = [("每個樣本輸入（新＋快取）tok", "isl", "tier", None), ("　其中真正 prefill 的新輸入 tok", "in_fresh", "tier", None),
            ("　快取輸入 tok（共用開頭＋多回合重讀）", "in_cached", "tier", None), ("每個樣本輸出 tok", "osl", "tier", None),
            ("decode 平均上下文 tok", "ctx_decode", "tier", None), ("批次（序列/GPU）", "batch", "gt", None), ("綁定", "binding", "gt", None),
            ("每用戶 tok/s", "user_tps", "gt", None), ("decode GPU 秒／百萬輸出 token", "gpu_s_per_m_decode", "gt", None),
            ("rollout 有效 GPU 秒（每樣本）", "roll_eff_s", "gt", None), ("trainer 側有效 GPU 秒（每樣本）", "trainer_side_eff_s", "gt", None),
            ("rollout 運算量 FLOP（每樣本）", "roll_flops", "gt", None), ("trainer 運算量 FLOP（每樣本）", "trainer_side_flops", "gt", None),
            ("拆解一：運算量比 rollout÷trainer", "f_flops", "gt", None), ("拆解二：真的在算時 trainer 每秒運算量 ÷ rollout 每秒運算量", "f_speed", "gt", None),
            ("拆解三：等待（1−trainer 等資料）÷（1−rollout 等待）", "f_wait", "s", None), ("＝ rollout÷trainer（占用）", "ratio_occ", "gt", None),
            ("rollout 等效利用率（對 FP8 峰值，占用）", "roll_util_occ_fp8", "gt", "p"), ("trainer 等效利用率（對 FP8 峰值，占用）", "trainer_util_occ", "gt", "p")]
    for lab, n, kind, fmt in rows:
        cells = []
        for t, _ in TIERS:
            if kind == "tier":
                x = v[n][K(rc, n, tier=t)]
            elif kind == "s":
                x = v[n][()]
            else:
                x = v[n][K(rc, n, tier=t, gen="VR200")]
            cells.append(f"<td class='n'>{pct(x) if fmt == 'p' else f(x)}</td>")
        a(f"<tr><td>{esc(lab)}</td>{''.join(cells)}<td>{esc(n)}＝{expr(rc, n)}</td></tr>")
    a("</table>")
    a("<p>等待比例（rl_inputs，Analogy／Assumed，P5-R）：trainer 等資料 " + pct(v["wait_trainer"][()]) + "（30%–75%）；rollout 等環境 "
      + pct(v["wait_env"][()]) + "（0–15%）、排程空檔 " + pct(v["wait_sched"][()]) + "（0–54%）、權重同步 " + pct(v["wait_sync"][()]) + "（0–3.4%）。"
      "rollout 的 GPU 秒用 perf_batch 的批次推論引擎（權重讀取、KV 讀取、批次、每用戶速度下限 20 tok/s、MTP 3 草稿）由下而上算，"
      "不是運算量 ÷ 利用率；trainer 是 token × 每 token 訓練 FLOPs ÷（FP8 峰值 × 預訓練 MFU × RL 係數 × 有效時間比例）。</p>")

    # ---- 3. 四個等級 × 各晶片 ----
    for es in ("master", "pr220"):
        a(f"<h2>3{'a' if es == 'master' else 'b'}. 四個等級 × 各晶片：整個強化學習的占用 GPU 小時（base；{esc(ETA[es])}）</h2>")
        a("<table><tr><th>晶片</th>" + "".join(f"<th>{lab} rollout</th><th>{lab} trainer</th><th>{lab} 比值</th>" for _, lab in TIERS) + "</tr>")
        for g in GENS:
            cells = "".join(f"<td class='n'>{f(C('base', es, g, t, 'roll_occ_gpuh'))}</td><td class='n'>{f(C('base', es, g, t, 'trainer_occ_gpuh'))}</td>"
                            f"<td class='n'>{f(C('base', es, g, t, 'ratio_occ'))}</td>" for t, _ in TIERS)
            a(f"<tr><td>{g}</td>{cells}</tr>")
        a("</table>")
    a("<p><small>整個強化學習＝題數 × 每題樣本數 × 輪數個樣本（training：291,548 題 × 32 × 4.47 輪；區間見 training）。"
      "PR #220 沒有 Rubin Ultra，該列維持 master 值。rollout＝roll_occ_gpuh＝" + expr(rc, "roll_occ_gpuh") + "；trainer＝trainer_occ_gpuh＝"
      + expr(rc, "trainer_occ_gpuh") + "。</small></p>")
    a("<h3>一級模型 VR200：整個強化學習占用量的區間</h3><table><tr><th>情境</th><th>rollout 占用 GPU 小時</th><th>trainer 占用 GPU 小時</th><th>合計 GW·年</th><th>rollout 輸出 token（T）</th></tr>")
    for es in ("master", "pr220"):
        for c, lab in (("low", "全部取低端"), ("base", "base"), ("high", "全部取高端")):
            a(f"<tr><td>{esc(ETA[es])}｜{lab}</td><td class='n'>{f(C(c, es, 'VR200', 'Astra', 'roll_occ_gpuh'))}</td>"
              f"<td class='n'>{f(C(c, es, 'VR200', 'Astra', 'trainer_occ_gpuh'))}</td><td class='n'>{f(C(c, es, 'VR200', 'Astra', 'rl_occ_gw_yr'))}</td>"
              f"<td class='n'>{f(C(c, es, '', 'Astra', 'roll_out_t'))}</td></tr>")
    a("</table>")

    # ---- 同樣 rollout 工作量各晶片 ----
    a("<h2>3c. 同樣的 rollout 工作量（一級，base），各晶片要多少顆·小時、多少 GW·年</h2><table><tr><th>晶片</th><th>rollout 占用 GPU 小時</th><th>每 GW 顆數</th><th>rollout 占用 GW·年</th><th>每用戶 tok/s</th><th>綁定</th></tr>")
    for es in ("master", "pr220"):
        for g in GENS:
            a(f"<tr><td>{g}｜{esc(es)}</td><td class='n'>{f(C('base', es, g, 'Astra', 'roll_occ_gpuh'))}</td><td class='n'>{f(v['gpus_per_gw'][(g,)])}</td>"
              f"<td class='n'>{f(C('base', es, g, 'Astra', 'roll_occ_gw_yr'))}</td><td class='n'>{f(C('base', es, g, 'Astra', 'user_tps'))}</td>"
              f"<td>{f(C('base', es, g, 'Astra', 'binding'))}</td></tr>")
    a("</table><p><small>非 NVIDIA 晶片（TPU v7、Trainium3、Trainium2）：perf_nonnv 模組還在 PR #220、沒有合併到 master，本段依工作單略過。"
      "GW 為 IT 電力口徑（每 GW 顆數＝training.gpus_per_gw）。</small></p>")

    # ---- 4. 驗證 ----
    a("<h2>4. 用公開訓練驗證（rl_validate：同一組算式代入公開訓練自己的架構、晶片、步數、樣本數、長度）</h2>")
    a("<p>事先寫定的判讀標準：預測 ÷ 實際落在 0.5–2.0 視為量級相符；超出就列原因與要補的資料。沒有為了對上實際值調任何輸入。</p>")
    a("<table><tr><th>驗證點</th><th>解碼效率</th><th>比對</th><th>預測</th><th>實際</th><th>預測÷實際</th><th>判讀</th><th>敏感度（一次一項，預測÷實際的最小–最大）</th></tr>")
    labels = {"olmo3_32b": "V1 Olmo 3 Think 32B", "olmo31_32b": "V2 Olmo 3.1（延長段）", "r1zero": "V3 DeepSeek R1-Zero"}

    def sens(rlv, es, name):
        xs = [float(r["value"]) for r in vsens if r["rlv"] == rlv and r["name"] == name and (r["etaset"] in ("", es))
              and r["value"] not in ("共用 GPU",)]
        return f"{f(min(xs))}–{f(max(xs))}" if xs else "—"

    with open(os.path.join(REPO, "data", "inputs", "rl_validate_settings.csv"), encoding="utf-8") as fh:
        judge = {r["name"]: float(r["value"]) for r in csv.DictReader(fh)}

    def verdict(x):
        if isinstance(x, str):
            return x
        return "量級相符" if judge["judge_low"] <= x <= judge["judge_high"] else "超出"
    for rlv in ("olmo3_32b", "olmo31_32b", "r1zero"):
        for es in ("v226", "pr220"):
            esn = "master（4.29%）" if es == "v226" else "PR #220（1.01%）"
            if w["rv_colocated"][(rlv,)] == 1:
                comps = [("rollout＋trainer 有效 對 總 GPU 小時", w["pred_total_eff_gpuh"][(rlv, es)], w["act_total_gpuh"][(rlv,)], w["r_total"][(rlv, es)], "r_total"),
                         ("同上，照工作單字面（trainer × 16 次更新）", w["pred_total_literal_gpuh"][(rlv, es)], w["act_total_gpuh"][(rlv,)], w["r_total_literal"][(rlv, es)], None)]
            else:
                comps = [("rollout 有效 對 actor 占用", w["pred_roll_eff_gpuh"][(rlv, es)], w["act_roll_occ_gpuh"][(rlv,)], w["r_roll"][(rlv, es)], "r_roll"),
                         ("trainer 有效 對 learner 占用 ×（1−0.75）", w["pred_trainer_eff_gpuh"][(rlv,)], w["act_trainer_eff_gpuh"][(rlv,)], w["r_trainer"][(rlv,)], "r_trainer"),
                         ("合計有效 對 總 GPU 小時", w["pred_total_eff_gpuh"][(rlv, es)], w["act_total_gpuh"][(rlv,)], w["r_total"][(rlv, es)], "r_total")]
            for lab, p, act, r, sn in comps:
                a(f"<tr><td>{labels[rlv]}</td><td>{esn}</td><td>{esc(lab)}</td><td class='n'>{f(p)}</td><td class='n'>{f(act)}</td><td class='n'><b>{f(r)}</b></td>"
                  f"<td>{verdict(r)}</td><td>{sens(rlv, es, sn) if sn else "—"}</td></tr>")
    a("</table>")
    a("<table><tr><th>驗證點</th><th>解碼效率</th><th>預測 rollout 等效利用率（有效時間）</th><th>actor 全忙時的等效利用率</th><th>隱含 rollout 等待</th>"
      "<th>隱含閒置（合計）</th><th>預測 rollout÷trainer（有效）</th></tr>")
    for rlv in ("olmo3_32b", "olmo31_32b", "r1zero"):
        for es in ("v226", "pr220"):
            a(f"<tr><td>{labels[rlv]}</td><td>{es}</td><td class='n'>{pct(w['pred_roll_util_eff'][(rlv, es)])}</td><td class='n'>{pct(w['need_roll_util_eff'][(rlv,)])}</td>"
              f"<td class='n'>{pct(w['implied_roll_wait'][(rlv, es)])}</td><td class='n'>{pct(w['implied_idle_total'][(rlv, es)])}</td><td class='n'>{f(w['pred_ratio_eff'][(rlv, es)])}</td></tr>")
    a("</table>")
    a("<p><b>必須成立什麼</b>：(1) Olmo 3 的 trainer 預測是實際的 " + f(w["r_trainer"][("olmo3_32b",)]) + " 倍（超出 0.5–2）："
      "要對上，trainer 的「訓練利用率 × 有效時間比例」必須是 " + pct(w["need_trainer_util"][("olmo3_32b",)]) + "（對 BF16 峰值；模型現值 "
      + pct(w["trainer_util"][("olmo3_32b",)] * w["goodput"][()]) + "）。P5-R 由同一份資料推得 trainer 約 30% MFU，方向一致（同源，不算獨立）。"
      "(2) Olmo 3 的 rollout：master 解碼效率下預測只有 actor 占用的 " + f(w["r_roll"][("olmo3_32b", "v226")]) + "，要成立就必須有 "
      + pct(w["implied_roll_wait"][("olmo3_32b", "v226")]) + " 的 rollout 等待；PR #220 校準值下預測是 actor 占用的 " + f(w["r_roll"][("olmo3_32b", "pr220")])
      + " 倍，要成立就必須「actor 真的在算時的等效利用率」至少 " + pct(w["need_roll_util_eff"][("olmo3_32b",)]) + "（預測 "
      + pct(w["pred_roll_util_eff"][("olmo3_32b", "pr220")]) + "）。(3) R1-Zero：預測只有總量的 " + f(w["r_total"][("r1zero", "v226")]) + "（master）／"
      + f(w["r_total"][("r1zero", "pr220")]) + "（PR #220），差額是隱含的閒置（共用分時的模組切換、卸載與載入）；照工作單字面把 trainer 乘 16 次更新，預測會超出實際（"
      + f(w["r_total_literal"][("r1zero", "v226")]) + "／" + f(w["r_total_literal"][("r1zero", "pr220")]) + "）。</p>")
    a("<p><small>缺的格：Olmo 3 本次執行的確切平均長度（只有 14,628 一個例子，區間 10,000–15,000）、層數與 d_model 等架構（Assumed，建置代理記憶未核）、rollout 與 trainer 的精度（BF16 或 FP8，Assumed）、"
      "提示平均長度、5 天裡約 1 天損失的確切時數；R1-Zero 的平均長度（第三方讀圖 6,100–7,000）、MTP 草稿數、H800 的互連頻寬（沿用 H100）。"
      "Olmo 3.1 延長段的平均長度未揭露（上緣放寬到 32,768）。H100 的 PR #220 校準值以 MTP 3 草稿擬合；Olmo 不用 MTP，所以這是跨設定的套用。</small></p>")

    # ---- 5. 只能假設的格 ----
    a("<h2>5. 只能假設的格（Assumed）與缺的資料</h2><table><tr><th>模組</th><th>名稱</th><th>值</th><th>區間</th><th>缺什麼／說明</th></tr>")
    for mod, m in (("rl_inputs", ri), ("rl_validate", rv), ("training", rc.ext["training"])):
        for n, ent in m.inputs.items():
            if mod == "training" and n not in ("rl_tasks", "grpo_group", "rollout_ref_isl", "rollout_ref_osl", "rl_epochs", "ref_model_fwd", "rl_trainer_mfu_coef", "mfu_pre_base", "goodput"):
                continue
            for c, row in ent["cells"].items():
                if "Assumed" not in row["tag"] and "Analogy" not in row["tag"]:
                    continue
                if mod == "training" and c and c[0] != "Astra":
                    continue
                a(f"<tr><td>{mod}</td><td>{esc(n)}{esc('[' + ','.join(c) + ']') if c else ''}</td><td class='n'>{f(row['_value'])}</td>"
                  f"<td>{esc(row['low'])}–{esc(row['high'])}（{esc(row['tag'])}）</td><td>{esc(row['note_zh'][:160])}</td></tr>")
    a("</table>")

    # ---- 6. 離峰借用 ----
    a("<h2>6. 離峰借用（占用量照算；可借用比例另列）</h2>")
    lo, hi = (float(ri.inputs["rl_borrow_frac"]["cells"][()][e]) for e in ("low", "high"))
    a("<p>一級 VR200（base、master）rollout 占用 " + f(v["roll_occ_gpuh"][K(rc, "roll_occ_gpuh", tier="Astra", gen="VR200")]) + " GPU 小時；"
      f"其中可放在離峰閒置推論機隊上跑的比例沒有任何模型商揭露（P0-H、P5-R），只給 {f(lo)}–{f(hi)}，即 0–" + f(v["roll_occ_gpuh"][K(rc, "roll_occ_gpuh", tier="Astra", gen="VR200")] * hi)
      + " GPU 小時（不從占用扣除）。參考：P0-H 推得 1 GW 服務機隊離峰閒置（時間平均）約 0.31–0.61；DeepSeek 自述夜間縮減推論節點轉研究與訓練（無比例）；"
      "DeepSeek V4 的 rollout 可被搶占後續跑（機制）；RLBoost 的 spot 每 GPU 小時約隨需的 25%。</p>")

    # ---- 7. 輸入來源 ----
    a("<h2>7. 輸入來源（rl_inputs）</h2><table><tr><th>名稱</th><th>值</th><th>區間</th><th>標記</th><th>來源</th></tr>")
    for n, ent in ri.inputs.items():
        row = ent["cells"][()]
        a(f"<tr><td>{esc(n)}<br><small>{esc(row.get('label_zh', ''))}</small></td><td class='n'>{f(row['_value'])}</td><td>{esc(row['low'])}–{esc(row['high'])}</td>"
          f"<td>{esc(row['tag'])}</td><td><small>{esc(row['source'])}</small></td></tr>")
    for n, fm in ri.formulas.items():
        a(f"<tr><td>{esc(n)}</td><td class='n'>{f(next(iter(ri.values[n].values())))}</td><td>見 training</td><td>跨模組引用</td><td><small>{expr(ri, n)}：{esc(fm['note'])}</small></td></tr>")
    a("</table><p><small>完整的每個名稱的算式與輸入追溯：data/formulas/rl_compute.csv、rl_validate.csv；結果：data/results/rl_compute.csv、rl_validate.csv、"
      "rl_compute_cases.csv、rl_compute_sens.csv、rl_validate_sens.csv。產生：python3 tools/rl_cases.py；python3 tools/rl_report_html.py。</small></p>")
    a("</body></html>")
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(P))
    print("已寫入", os.path.relpath(OUT, REPO))


if __name__ == "__main__":
    main()
