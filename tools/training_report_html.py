"""段 1E 給 Andy 看的 HTML：訓練與強化學習 v1。

讀：data/results/training_cases*.csv（tools/training_cases.py 產生）、training 與 training_cards 模組、
data/inputs/training_rl_ext_points.csv、data/inputs/training_cases_settings.csv。本檔只排版，不寫參數。

用法：python3 tools/training_report_html.py [輸出路徑]
預設輸出：docs/reports/20261212_第1階段_訓練與強化學習_v1.html
"""
import csv
import html
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402

OUT = os.path.join(REPO, "docs", "reports", "20261212_第1階段_訓練與強化學習_v1.html")
# 等級顯示：一級＝Astra、二級＝Sol、三級＝Terra、四級＝Luna（工作單段 1E）
LEVELS = [("Astra", "一級"), ("Sol", "二級"), ("Terra", "三級"), ("Luna", "四級")]

CSS = """
body{font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif;margin:24px;max-width:1100px;color:#222;line-height:1.6}
h1{font-size:22px} h2{font-size:18px;margin-top:30px;border-bottom:1px solid #ccc}
table{border-collapse:collapse;margin:8px 0;font-size:13px}
td,th{border:1px solid #ccc;padding:3px 8px;text-align:right;vertical-align:top}
th{background:#f3f3f3} td.l,th.l{text-align:left}
code{background:#f6f6f6;padding:1px 4px;border-radius:3px;font-size:12px}
.box{background:#f7f9fc;border:1px solid #cfd8e6;padding:10px 14px;border-radius:6px}
.muted{color:#666;font-size:12px}
"""


def e(x):
    return html.escape(str(x))


def f(v, unit=""):
    if v in ("", None):
        return "—"
    v = float(v)
    if unit in ("T",):
        return f"{v:,.3g} T"
    if unit == "x":
        return f"{v:.3g}"
    if unit in ("GPU-hr",):
        return f"{v/1e6:,.3g} 百萬" if v >= 1e5 else f"{v:,.0f}"
    if unit == "FLOP":
        return f"{v:.3g}"
    if unit == "$":
        return f"{v/1e8:,.3g} 億美元" if v >= 1e8 else f"{v/1e4:,.3g} 萬美元"
    if abs(v) >= 1e3:
        return f"{v:,.0f}"
    return f"{v:,.4g}"


def read(path):
    with open(os.path.join(REPO, path), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main(out=OUT):
    m = load("training", REPO)
    m.compute()
    cards = load("training_cards", REPO)
    cards.compute()
    settings = {r["name"]: r["value"] for r in read("data/inputs/training_cases_settings.csv")}
    gen = settings["report_gen"]
    cases = {(r["name"], r["tier"], r["gen"]): r for r in read("data/results/training_cases.csv")}
    sens = read("data/results/training_cases_sens.csv")
    need = {(r["tier"], r["item"]): r for r in read("data/results/training_cases_need.csv")}
    ext = read("data/inputs/training_rl_ext_points.csv")

    def c(name, tier, col):
        return cases[(name, tier, gen)][col]

    def expr(name):
        return f"<code>{e(name)} = {e(m.formulas[name]['expr'])}</code>"

    def inp_row(name, tier=None):
        ent = m.inputs[name]
        key = (tier,) if ent["dims"] == ("tier",) else ()
        return ent["cells"][key]

    a = "Astra"
    P = []
    P.append(f"<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'><title>訓練與強化學習 v1（段 1E）</title><style>{CSS}</style></head><body>")
    P.append("<h1>第 1 階段：訓練與強化學習 v1</h1>")
    P.append(f"<p class='muted'>2026-12-12；文字資料庫段 1E；世代 {e(gen)}；等級：一級＝Astra、二級＝Sol、三級＝Terra、四級＝Luna。"
             "每個數字的算式寫在表下，輸入的來源見 (a) 與 <code>data/inputs/training.csv</code>。適用高不確定性預估工作原則：沒有證據的輸入只給區間。</p>")

    # 結論
    P.append("<h2>結論先講</h2><div class='box'><ul>")
    P.append(f"<li>強化學習改成由下而上：<b>rollout 輸出 token ＝ 題數 × 每題樣本數 × 每次輸出長度 × 輪數</b>。"
             f"一級模型的新值是 {f(c('rl_rollout_out_tokens', a, 'base'), 'T')}（全部取低端 {f(c('rl_rollout_out_tokens', a, 'low'), 'T')}、全部取高端 {f(c('rl_rollout_out_tokens', a, 'high'), 'T')}），"
             f"原本倒推的值是 {f(c('rl_rollout_out_tokens', a, 'v22_6'), 'T')}。</li>")
    P.append(f"<li>一級模型強化學習 ÷ 預訓練：GPU 小時 {f(c('rl_over_pre_gpuh', a, 'base'), 'x')}（{f(c('rl_over_pre_gpuh', a, 'low'), 'x')}–{f(c('rl_over_pre_gpuh', a, 'high'), 'x')}），"
             f"FLOP {f(c('rl_over_pre_flops', a, 'base'), 'x')}（{f(c('rl_over_pre_flops', a, 'low'), 'x')}–{f(c('rl_over_pre_flops', a, 'high'), 'x')}）；"
             f"原值 {f(c('rl_over_pre_gpuh', a, 'v22_6'), 'x')}／{f(c('rl_over_pre_flops', a, 'v22_6'), 'x')}。區間跨三個數量級以上，因為四項輸入的區間相乘；base 只是讓計算能跑的中心值。</li>")
    P.append(f"<li>要讓新算法等於原倒推值 {f(c('rl_rollout_out_tokens', a, 'v22_6'), 'T')}：題數 {float(settings['need_tasks']):,.0f}、每題 {float(settings['need_samples']):.0f} 個樣本、每次 {float(settings['need_osl']):,.0f} token 時，"
             f"每題要重複 <b>{float(need[(a, 'epochs_at_example')]['value']):.0f} 輪</b>；只跑 1 輪則要 {float(need[(a, 'tasks_at_example_1epoch')]['value'])/1e4:,.0f} 萬題。"
             "公開的題庫約 8.5 萬到 10 萬題、R1-Zero 只重複 1 次，所以原倒推值沒有證據支持。</li>")
    P.append(f"<li>一級模型最終訓練合計 FLOP：{f(c('final_flops', a, 'base'), 'FLOP')}（{f(c('final_flops', a, 'low'), 'FLOP')}–{f(c('final_flops', a, 'high'), 'FLOP')}），原值 {f(c('final_flops', a, 'v22_6'), 'FLOP')}。"
             "預訓練的兩家外部錨點分開並列、不選邊（見 (d)）。</li>")
    P.append("<li>新增兩列：trainer 等資料的閒置（掛帳 GPU 小時 ＝ 有效小時 ÷（1 − 閒置比例））與環境 CPU（只當對照列，不進合計）。</li>")
    P.append("</ul></div>")

    # (a)
    P.append("<h2>(a) 強化學習四項輸入：現值、區間、證據</h2>")
    P.append("<table><tr><th class='l'>輸入</th><th>現值（base）</th><th>低</th><th>高</th><th class='l'>標記</th><th class='l'>v22.6</th><th class='l'>證據與說明</th></tr>")
    base_rows = read("tests/calc/baseline_v22_6/training.csv")
    oldv = {}
    for r in base_rows:
        oldv.setdefault(r["name"], {})[r["tier"]] = r["value"]
    items = [("rl_tasks", "題數", "Astra", "（新增）"),
             ("grpo_group", "每題樣本數", None, oldv["grpo_group"][""]),
             ("rollout_ref_osl", "每次輸出長度（tok）", "Astra", "／".join(f"{lv} {float(oldv['rollout_ref_osl'][t]):,.0f}" for t, lv in LEVELS)),
             ("rollout_ref_isl", "每次輸入長度（tok）", "Astra", "／".join(f"{lv} {float(oldv['rollout_ref_isl'][t]):,.0f}" for t, lv in LEVELS)),
             ("rl_epochs", "每題重複幾輪", "Astra", "（新增）"),
             ("rl_trainer_idle_frac", "trainer 閒置比例", None, "（新增；v22.6 等於 0）")]
    for n, lab, t, old in items:
        r = inp_row(n, t)
        P.append(f"<tr><td class='l'>{e(lab)}<br><code>{e(n)}</code></td><td>{f(r['_value'])}</td><td>{f(r['low'])}</td><td>{f(r['high'])}</td>"
                 f"<td class='l'>{e(r['tag'])}</td><td class='l'>{e(old)}</td><td class='l'>{e(r['note_zh'][:420])}<br><span class='muted'>來源：{e(r['source'][:300])}</span></td></tr>")
    P.append("</table><p class='muted'>四個等級的值與區間相同（無分層證據，四層暫用同值）。base 規則：有區間而沒有理由偏向任一端時，取 low 與 high 的幾何平均；閒置比例含 0，取算術中點 0.375。</p>")

    # (b)
    P.append("<h2>(b) 新算法的 rollout token 與 GPU 小時 vs 原倒推值</h2>")
    P.append("<table><tr><th class='l'>等級</th><th class='l'>項目</th><th>原值（v22.6）</th><th>全部取低端</th><th>base</th><th>全部取高端</th></tr>")
    for name, lab, u in [("rl_rollout_out_tokens", "rollout 輸出 token", "T"), ("rl_rollout_gpuh", "rollout GPU 小時", "GPU-hr"),
                         ("rl_trainer_gpuh", "trainer GPU 小時（含閒置）", "GPU-hr"), ("rl_gpuh", "強化學習 GPU 小時合計", "GPU-hr"),
                         ("rl_rollout_over_trainer_gpuh", "rollout ÷ trainer（GPU 小時）", "x")]:
        for t, lv in LEVELS:
            P.append(f"<tr><td class='l'>{lv}</td><td class='l'>{lab}</td>" + "".join(
                f"<td>{f(c(name, t, col), u)}</td>" for col in ("v22_6", "low", "base", "high")) + "</tr>")
    P.append("</table>")
    P.append("<p>算式：<br>" + "<br>".join(expr(n) for n in ("rl_rollout_out_tokens", "rl_samples", "rl_prefill_fresh_t", "rl_rollout_gpuh", "rl_trainer_gpuh_eff", "rl_trainer_gpuh", "rl_gpuh", "rl_rollout_over_trainer_gpuh")) + "</p>")
    P.append("<p class='muted'>「全部取低端／高端」：題數、樣本數、輸出與輸入長度、輪數、閒置比例六項同時取低或同時取高。rollout 效率與 trainer MFU 係數不放進同向區間（它們的低端使 GPU 小時變大），只列在敏感度表。"
             "rollout ÷ trainer 的外部證據：Olmo 3 以 GPU 數 2.5 倍、以算力約 5 倍（單一來源、非前緣模型）；新算法 base 低於 1，主因是加入了 trainer 閒置，且 rollout 每 M token GPU 秒仍是 v22.6 長度下算的值（見 (f)）。</p>")
    P.append("<h3>必須成立什麼（要讓新算法等於原倒推值）</h3><table><tr><th class='l'>等級</th><th class='l'>條件</th><th>需要</th></tr>")
    for t, lv in LEVELS:
        for item in ("epochs_at_example", "epochs_at_v22_6_osl", "epochs_at_base", "tasks_at_example_1epoch", "tasks_at_base_1epoch", "ratio_old_over_base"):
            r = need[(t, item)]
            P.append(f"<tr><td class='l'>{lv}</td><td class='l'>{e(r['note_zh'])}</td><td>{f(r['value'])} {e(r['unit'])}</td></tr>")
    P.append("</table>")

    # (c)
    P.append("<h2>(c) 強化學習 ÷ 預訓練：新區間與外部各點</h2>")
    P.append("<table><tr><th class='l'>等級</th><th class='l'>口徑</th><th>原值</th><th>全部取低端</th><th>base</th><th>全部取高端</th></tr>")
    for t, lv in LEVELS:
        for name, lab in (("rl_over_pre_gpuh", "GPU 小時"), ("rl_over_pre_flops", "FLOP")):
            P.append(f"<tr><td class='l'>{lv}</td><td class='l'>{lab}</td>" + "".join(
                f"<td>{f(c(name, t, col), 'x')}</td>" for col in ("v22_6", "low", "base", "high")) + "</tr>")
    P.append("</table><p>算式：" + expr("rl_over_pre_gpuh") + "<br>" + expr("rl_over_pre_flops") + "</p>")
    P.append("<table><tr><th class='l'>外部點</th><th>值</th><th class='l'>口徑</th><th class='l'>標記</th><th class='l'>來源與說明</th></tr>")
    for r in ext:
        P.append(f"<tr><td class='l'>{e(r['label_zh'])}</td><td>{e(r['value'])}</td><td class='l'>{e(r['basis'])}</td><td class='l'>{e(r['tag'])}</td>"
                 f"<td class='l'>{e(r['source'])}；{e(r['note_zh'])}</td></tr>")
    P.append("</table><p class='muted'>成本比與 GPU 小時比不完全可比：成本比含每小時價格差異；GPT-4.5 與 V3.2 是「後訓練」整體，不只強化學習。</p>")
    P.append("<h3>一次只動一項（一級模型，GPU 小時口徑）</h3><table><tr><th class='l'>輸入</th><th>取低端</th><th>base</th><th>取高端</th></tr>")
    for r in sens:
        if r["name"] == "rl_over_pre_gpuh" and r["tier"] == a and r["gen"] == gen:
            P.append(f"<tr><td class='l'><code>{e(r['input'])}</code></td><td>{f(r['at_low'], 'x')}</td><td>{f(r['base'], 'x')}</td><td>{f(r['at_high'], 'x')}</td></tr>")
    P.append("</table><p class='muted'>完整敏感度表（四個等級、五個世代、五個輸出）：<code>data/results/training_cases_sens.csv</code>。</p>")

    # (d)
    P.append("<h2>(d) 預訓練三方對照（一級模型）</h2>")
    P.append("<table><tr><th class='l'>來源</th><th>值（FLOP）</th><th>低</th><th>高</th><th class='l'>性質</th><th>預訓練現值 ÷ 錨點</th><th>最終合計現值 ÷ 錨點</th><th class='l'>說明</th></tr>")
    for v in cards.dim_keys["vendor"]:
        r = cards.inputs["ext_train_flop"]["cells"][(v,)]
        P.append(f"<tr><td class='l'>{e(v)}</td><td>{f(r['_value'], 'FLOP')}</td><td>{f(r['low'], 'FLOP')}</td><td>{f(r['high'], 'FLOP')}</td><td class='l'>{e(r['tag'])}</td>"
                 f"<td>{f(cards.values['tc_pre_over_ext'][(v,)], 'x')}</td><td>{f(cards.values['tc_final_over_ext'][(v,)], 'x')}</td><td class='l'>{e(r['note_zh'])}</td></tr>")
    P.append(f"<tr><td class='l'>training 模組現值</td><td>預訓練 {f(cards.values['tc_pre_flops_t1'][()], 'FLOP')}<br>最終合計 {f(cards.values['tc_final_flops_t1'][()], 'FLOP')}</td>"
             f"<td colspan='5'></td><td class='l'>最終合計 v22.6 為 {f(c('final_flops', a, 'v22_6'), 'FLOP')}；本段只改強化學習，預訓練輸入未動</td></tr></table>")
    P.append("<p>算式：" + "<br>".join(f"<code>{e(n)} = {e(cards.formulas[n]['expr'])}</code>" for n in cards.formulas) + "</p>")
    P.append("<p class='muted'>Anthropic 的錨點是上限說法（多數模型低於 1e26），不是點值，所以「現值 ÷ 錨點 &lt; 1」只表示與上限相容。Epoch 的 9.4e26 未區分預訓練與後訓練，與「最終合計」比較較可比。兩家各自要取什麼值，列在報告「待 Project 判斷」。</p>")

    # (e)
    P.append("<h2>(e) 環境 CPU（對照列，不進合計）</h2>")
    r = inp_row("rl_env_cost_frac_of_gpu")
    P.append(f"<p>環境 CPU 與沙盒成本占 GPU 成本：base {float(r['_value']):.2%}（{float(r['low']):.1%}–{float(r['high']):.1%}），{e(r['tag'])}，{e(r['source'])}。"
             f"每個沙盒 {inp_row('rl_env_sandbox_vcpu')['_value']:.0f} vCPU、{inp_row('rl_env_sandbox_mem_gib')['_value']:.0f} GiB（對照輸入）。</p>")
    P.append("<table><tr><th class='l'>等級</th><th>以原 RL GPU 小時</th><th>全部取低端</th><th>base</th><th>全部取高端</th></tr>")
    for t, lv in LEVELS:
        P.append(f"<tr><td class='l'>{lv}</td>" + "".join(f"<td>{f(c('rl_env_cost_usd', t, col), '$')}</td>" for col in ("v22_6", "low", "base", "high")) + "</tr>")
    P.append("</table><p>算式：" + expr("rl_env_cost_usd") + "</p><p class='muted'>比例固定取 base；只有 RL GPU 小時隨情境變動。用每 GPU 小時的經濟成本（與 P0-G 的 49–116 萬美元同口徑）；Sandman 原文以隨需牌價計。</p>")

    # (f)
    P.append("<h2>(f) 哪些格只能假設、缺哪一項資料</h2><table><tr><th class='l'>輸入</th><th class='l'>狀態</th><th class='l'>缺什麼</th></tr>")
    gaps = [("題數 rl_tasks", "下緣有開源證據（8.5 萬、10 萬題）；上緣 100 萬是外推", "任何閉源前緣模型的 RL 題數"),
            ("每題樣本數 grpo_group", "下緣 R1-Zero 16；上緣 64 來自訪談", "前緣代理任務實際用的樣本數（Olmo 3 Table 49、V4 第 5.2 節未讀）"),
            ("每次長度 rollout_ref_osl／isl", "Assumed；只有開源平均與最長值", "前緣代理任務的平均 rollout 長度"),
            ("輪數 rl_epochs", "Assumed；只有下緣 R1-Zero 1", "任何前緣模型的重複使用次數（上緣 20 沒有證據）"),
            ("trainer 閒置 rl_trainer_idle_frac", "Analogy；只有 Olmo 3 一筆 75%", "非同步 RL 在前緣規模的閒置比例"),
            ("rollout 每 M token GPU 秒（Perf_Batch 橋接）", "仍是 v22.6 長度（Luna 8K 等）下算的值", "Perf_Batch 搬家後，依新長度重算 KV 與批次"),
            ("環境 CPU 比例", "Verified 但單一來源（Amazon）", "第二家的量測；每次 rollout 的 CPU 核心小時"),
            ("預訓練算力（兩家）", "Epoch 由硬體推估；Anthropic 只有上限", "叢集規模 × 天數的報導、系統卡或監管申報")]
    for g in gaps:
        P.append("<tr>" + "".join(f"<td class='l'>{e(x)}</td>" for x in g) + "</tr>")
    P.append("</table>")
    P.append("<p class='muted'>產生：<code>python3 tools/training_cases.py</code> → <code>python3 tools/training_report_html.py</code>。</p></body></html>")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(P))
    print("已寫入", os.path.relpath(out, REPO))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else OUT)
