"""把文字資料庫模組的結果輸出成一頁 HTML（每個結果的值、單位、算式、用到的輸入與來源標記）。

用法：python3 tools/calc_html.py <模組> [輸出路徑]
預設輸出：docs/reports/20261212_<模組>_文字資料庫_檢視.html
"""
import html
import itertools
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402
from calc.expr import refs  # noqa: E402
from calc.model import parse_tag  # noqa: E402

KEY_OUTPUTS = ["tok_gw_year", "rack_tps", "prefill_tps_gpu", "decode_tps_gpu", "batch", "binding"]

CSS = """
body{font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif;margin:24px;max-width:1200px;color:#222;line-height:1.5}
h1{font-size:22px} h2{font-size:18px;margin-top:32px;border-bottom:1px solid #ccc}
h3{font-size:15px;margin:20px 0 4px}
table{border-collapse:collapse;margin:6px 0;font-size:13px}
td,th{border:1px solid #ccc;padding:3px 8px;text-align:right;vertical-align:top}
th{background:#f3f3f3} td.l,th.l{text-align:left}
code{background:#f6f6f6;padding:1px 4px;border-radius:3px;font-size:13px}
.expr{display:block;padding:6px 8px;white-space:pre-wrap;word-break:break-word}
.tag{display:inline-block;padding:0 6px;border-radius:8px;font-size:12px;margin-right:2px}
.Verified{background:#d8f0d8}.Interested-party{background:#fde9c8}.Analogy{background:#dfe8fb}
.Assumed{background:#f8d7d7}.Derived{background:#e6e6e6}.Decision{background:#efe0f7}.none{background:#fff;border:1px dashed #999}
.muted{color:#666;font-size:12px} .sec{margin-bottom:18px}
"""


def fmt(v):
    if isinstance(v, bool):
        return "是" if v else "否"
    if isinstance(v, float):
        if v == 0:
            return "0"
        a = abs(v)
        if a >= 1e6 or a < 1e-3:
            return f"{v:.4e}"
        return f"{v:,.6g}" if a >= 1000 else f"{v:.6g}"
    return html.escape(str(v))


def tag_span(t):
    t = t or ""
    prim = parse_tag(t)[0]
    cls = " ".join(prim) if prim else "none"
    return f'<span class="tag {cls}">{html.escape(t) if t else "未標"}</span>'


def grid(m, name):
    dims = m.dims_of(name)
    vals = m.values[name]
    if not dims:
        v = vals[()]
        return f'<table><tr><td title="{html.escape(repr(v))}">{fmt(v)}</td></tr></table>'
    if len(dims) == 1:
        keys = m.dim_keys[dims[0]]
        head = "".join(f"<th>{k}</th>" for k in keys)
        body = "".join(f'<td title="{html.escape(repr(vals[(k,)]))}">{fmt(vals[(k,)])}</td>' for k in keys)
        return f"<table><tr>{head}</tr><tr>{body}</tr></table>"
    d0, d1 = dims[0], dims[1]
    out = ["<table><tr><th class=l>" + d0 + " ＼ " + d1 + "</th>"]
    out += [f"<th>{k}</th>" for k in m.dim_keys[d1]]
    out.append("</tr>")
    for a in m.dim_keys[d0]:
        out.append(f"<tr><th class=l>{a}</th>")
        for b in m.dim_keys[d1]:
            v = vals[(a, b)]
            out.append(f'<td title="{html.escape(repr(v))}">{fmt(v)}</td>')
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def link_expr(m, text):
    def rep(mo):
        w = mo.group(0)
        if w in m.formulas:
            return f'<a href="#f-{w}">{w}</a>'
        if w in m.inputs:
            return f'<a href="#i-{w}">{w}</a>'
        if "." in w:  # 跨模組引用：連到該模組的檢視頁
            mod, _, n = w.partition(".")
            return f'<a href="20261212_{mod}_文字資料庫_檢視.html#{"f" if n in m.ext[mod].formulas else "i"}-{n}">{w}</a>'
        return w
    parts = re.split(r'("[^"]*")', text)
    return "".join(html.escape(p) if p.startswith('"') else
                   re.sub(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?", rep, html.escape(p)) for p in parts)


def transitive_inputs(m, name, memo):
    if name in memo:
        return memo[name]
    if name in m.inputs or "." in name:  # 跨模組名稱視為本模組的外來輸入
        memo[name] = {name}
        return memo[name]
    out = set()
    for _, rn, _ in refs(m.formulas[name]["ast"]):
        out |= transitive_inputs(m, rn, memo)
    memo[name] = out
    return out


def input_tags(m, name):
    if "." in name:
        mod, _, n = name.partition(".")
        o = m.ext[mod]
        if n in o.formulas:
            return [f"{mod} 算式"]
        return sorted({(c.get("tag") or "") for c in o.inputs[n]["cells"].values()})
    return sorted({(c.get("tag") or "") for c in m.inputs[name]["cells"].values()})


def build(module, out_path):
    m = load(module, REPO)
    m.compute()
    memo = {}
    h = [f"<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='utf-8'>"
         f"<title>{module} — 文字資料庫檢視</title><style>{CSS}</style></head><body>"]
    h.append(f"<h1>{module} 模組 — 文字資料庫檢視（{'段 1B-2 改值版' if module == 'perf' else '規格 v0.3'}）</h1>")
    h.append("<p class=muted>本頁由 <code>python3 tools/calc_html.py "
             f"{module}</code> 產生，數字來自 <code>data/results/{module}.csv</code>"
             f"（<code>python -m calc build {module}</code>）。算式來自 <code>data/formulas/{module}.csv</code>，"
             f"輸入來自 <code>data/inputs/{module}.csv</code> 與 <code>data/inputs/_bridge_*.csv</code>。"
             "規格：<code>docs/plan/20261212_文字資料庫規格_v0.3.md</code>。"
             + ("段 1B-2 起 calib_eta_d、calib_layer_lat_us 改為 InferenceX 實測擬合值（不再等於活頁簿）；"
                "以凍結的 v22.6 輸入（tests/calc/baseline_v22_6/）重算，仍與活頁簿 Perf 頁逐格相同（tests/calc/test_perf_migration.py）。"
                if module == "perf" else "")
             + "滑鼠停在數字上可看完整精度。</p>")
    h.append("<p class=muted>來源標記：" + "".join(tag_span(t) for t in
             ["Verified", "Interested-party", "Analogy", "Assumed", "Derived", "Decision", ""]) +
             "　Derived＝過渡期橋接（上游頁尚未搬家，值取自活頁簿）；未標＝活頁簿帶不到單格標記，待 Project 判斷。</p>")
    n_warn = len(m.warnings)
    h.append(f"<p class=muted>規格檢查警告 {n_warn} 項（tag 空白或 Analogy／Assumed 缺區間），清單見文末。</p>")

    h.append("<h2>一、關鍵輸出速覽</h2>")
    for n in KEY_OUTPUTS:
        if n in m.formulas:
            f = m.formulas[n]
            h.append(f"<h3><a href='#f-{n}'>{n}</a>　{html.escape(f['note'] or '')}（{html.escape(f['unit'] or '')}）</h3>")
            h.append(grid(m, n))

    h.append("<h2>二、算式（依計算順序）</h2>")
    for n in m.order:
        f = m.formulas[n]
        direct = []
        for _, rn, sel in refs(f["ast"]):
            if rn not in direct:
                direct.append(rn)
        ti = sorted(transitive_inputs(m, n, memo))
        h.append(f"<div class=sec id='f-{n}'><h3>{n}　<span class=muted>{html.escape(f['note'] or '')}</span></h3>")
        h.append(f"<div>單位：{html.escape(f['unit'] or '（無）')}　維度：{', '.join(f['dims']) or '（純量）'}"
                 f"　<span class=muted>{html.escape(f['where'])}</span></div>")
        h.append(f"<code class=expr>{n} = {link_expr(m, f['expr'])}</code>")
        h.append(grid(m, n))
        h.append("<div>直接用到：" + "、".join(
            f"<a href='#{'f' if d in m.formulas else 'i'}-{d}'>{d}</a>" for d in direct) + "</div>")
        if f.get("reused_from"):
            h.append(f"<div class=muted>本列算式沿用 <code>{f['reused_from']}</code>（同一份文字，名稱在本模組解析）</div>")
        h.append("<div>追溯到的輸入：" + "　".join(
            f"<a href='#i-{d}'>{d}</a>" + "".join(tag_span(t) for t in input_tags(m, d)) for d in ti) + "</div></div>")

    h.append("<h2>三、輸入（含過渡期橋接）</h2>")
    h.append("<table><tr><th class=l>名稱</th><th class=l>維度鍵</th><th>值</th><th class=l>單位</th>"
             "<th class=l>標記</th><th>低</th><th>高</th><th class=l>來源</th><th class=l>日期</th><th class=l>說明</th></tr>")
    for n in sorted(m.inputs):
        ent = m.inputs[n]
        first = True
        for combo in itertools.product(*[m.dim_keys[d] for d in ent["dims"]]):
            c = ent["cells"][combo]
            anchor = f" id='i-{n}'" if first else ""
            first = False
            h.append(f"<tr{anchor}><td class=l>{n}</td><td class=l>{'、'.join(combo) or '—'}</td>"
                     f"<td title='{html.escape(repr(c['_value']))}'>{fmt(c['_value'])}</td>"
                     f"<td class=l>{html.escape(c['unit'] or '')}</td><td class=l>{tag_span(c['tag'])}</td>"
                     f"<td>{fmt(float(c['low'])) if c['low'] else ''}</td><td>{fmt(float(c['high'])) if c['high'] else ''}</td>"
                     f"<td class=l>{html.escape(c['source'] or '')}</td><td class=l>{html.escape(c['date'] or '')}</td>"
                     f"<td class=l>{html.escape(c['note_zh'] or '')}<br><span class=muted>{html.escape(c['_where'])}</span></td></tr>")
    h.append("</table>")
    h.append("<h2>四、規格檢查警告</h2><ul>" +
             "".join(f"<li class=muted>{html.escape(w)}</li>" for w in m.warnings) + "</ul>")
    h.append("</body></html>")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(h))
    return out_path


if __name__ == "__main__":
    mod = sys.argv[1] if len(sys.argv) > 1 else "perf"
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        REPO, "docs", "reports", f"20261212_{mod}_文字資料庫_檢視.html")
    print(build(mod, out))
