"""從 v22.6 活頁簿抽出 Training 頁讀取的輸入（Train_In 與上游頁），寫成文字資料庫輸入表（段 1C，搬家用）。

用法：python3 tools/textdb_extract_training.py [活頁簿路徑]

產出：
  data/dims.csv（只在檔尾追加 gen 維度；已存在就不動）
  data/inputs/training.csv                 Train_In 全部數值格、Training 直接讀的上游常數格與 SRC 引用格
  data/inputs/_bridge_Perf_Batch.csv       Perf_Batch 算式格（過渡期橋接；tag 一律 Derived）
  data/inputs/_bridge_<頁>_training.csv    其他上游頁的算式格；perf 模組已有同頁橋接檔，為了不改它的檔，另開一個

本檔只含「哪一格對應哪個名稱」的位址表，不含任何參數值；所有數值都從活頁簿讀出。
分類規則同段 1A（規格 docs/plan/20261212_文字資料庫規格_v0.1.md 第 8 節），差異寫在段 1C 報告：
  1. 與 perf 模組同名、同一格的輸入（Arch 第 7、16–19 列、Inputs!E5）直接複製 data/inputs/perf.csv 的列。
  2. 同一名稱有部分格是上游算式時（Spec_Rack!F40），該格放在 training.csv、tag 為 Derived，
     不放橋接表——橋接表會被每個模組讀入，只放部分格會讓其他模組報「缺格」。
"""
import csv
import os
import re
import sys

import openpyxl

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
from textdb_extract_perf import clean, num, src_tag, tag_from_text  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER = "v22.6"
TODAY = "2026-12-12"
COLS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# 世代：鍵、活頁簿世代索引（Training 第 6 列）。標籤在執行時從 Spec_Rack 第 4 列讀。
GENS = [("H100", 1), ("GB200", 2), ("GB300", 3), ("VR200", 4), ("RubinUltra", 5)]
# 層級：鍵、活頁簿層級索引（Training 第 7 列；1 Luna／2 Sol／3 Astra／4 Terra）
TIERS = [("Luna", 1), ("Sol", 2), ("Terra", 4), ("Astra", 3)]


def col_c(idx):        # 索引 1 → C 欄
    return COLS[2 + idx - 1]


def col_dc(idx):       # DC_Cost：INDEX(C:Q, 3*(世代-1)+2) → D、G、J、M、P
    return COLS[2 + 3 * (idx - 1) + 1]


def col_pb(g, t):      # Perf_Batch：INDEX(C:V, 4*(世代-1)+層級)
    return COLS[2 + 4 * (g - 1) + (t - 1)]


# Train_In：(名稱, 維度, 列, 單位)；tag 欄 D、說明欄 H；Terra 另有 G 欄（標記與區間）
TRAIN_IN = [
    ("mfu_pre_base", "", 6), ("goodput", "", 7), ("sft_mfu_coef", "", 8),
    ("rl_trainer_mfu_coef", "", 9), ("ref_model_fwd", "", 10), ("rollout_eff_base", "", 11),
    ("grpo_group", "", 12), ("rd_mult", "", 13), ("synth_tier", "", 15),
    ("train_gen_default", "", 16), ("train_gen_alt", "", 17),
    ("mfu_gen_mult", "gen", 21),
    ("pre_tokens_base", "tier", 25), ("pre_seq_len", "tier", 26), ("lc_tokens", "tier", 27),
    ("lc_seq_len", "tier", 28), ("sft_tokens", "tier", 29), ("sft_seq_len", "tier", 30),
    ("batch_tps_floor", "tier", 31), ("rollout_ref_isl", "tier", 32), ("rollout_ref_osl", "tier", 33),
    ("rl_rollout_out_tokens", "tier", 34), ("distill_out_tokens", "tier", 35),
    ("teacher_tier", "tier", 36), ("synth_tokens", "tier", 37), ("eval_tokens", "tier", 38),
    ("anchor_v3_pre_tokens", "", 41), ("anchor_v3_pre_gpuh_m", "", 42),
    ("anchor_v3_pre_seq_len", "", 43), ("anchor_grok4_rl_over_pre", "", 45),
    ("anchor_frontier_pre_flop_low", "", 46), ("anchor_frontier_pre_flop_mid", "", 47),
    ("anchor_frontier_pre_flop_high", "", 48),
]

# Train_In 算式格裡引用的 SRC（Train_In!C44 ＝ SRC_MOD_034 ÷ SRC_MOD_040）：(名稱, SRC 名稱, 引用格)
SRC_ONLY = [("anchor_r1_rl_gpuh_m", "SRC_MOD_034", "Train_In!C44")]

# 上游頁：(名稱, 維度, 頁, 列, 欄函式或固定欄, 標記欄, 單位)
UPSTREAM = [
    ("fp8_peak_pf", "gen", "Spec_Rack", 40, col_c, "H", "PF/GPU"),
    ("arch_scale_gen", "gen", "Spec_Rack", 44, col_c, "H", "x"),
    ("h_tpk", "", "Tech_Registry", 25, "E", None, "x"),
    ("h_mfu", "", "Tech_Registry", 26, "E", None, "x"),
    ("h_tok", "", "Tech_Registry", 27, "E", None, "x"),
    ("h_roll", "", "Tech_Registry", 28, "E", None, "x"),
    ("dc_gpus", "gen", "DC_Cost", 14, col_dc, None, "顆"),
    ("gpu_hr_cost_acct", "gen", "DC_Cost", 57, col_dc, None, "$/GPU-hr"),
    ("gpu_hr_cost_econ", "gen", "DC_Cost", 58, col_dc, None, "$/GPU-hr"),
    ("pb_gpu_s_per_m_prefill", "gen,tier", "Perf_Batch", 101, col_pb, None, "GPU-s/M"),
    ("pb_gpu_s_per_m_decode", "gen,tier", "Perf_Batch", 103, col_pb, None, "GPU-s/M"),
    ("pb_flops_decode_g", "gen,tier", "Perf_Batch", 65, col_pb, None, "GFLOP"),
    ("pb_flops_prefill_g", "gen,tier", "Perf_Batch", 67, col_pb, None, "GFLOP"),
]

# 與 perf 模組同名同格（Arch、Inputs）：直接複製 data/inputs/perf.csv 的列（不含已在橋接表的格）
FROM_PERF = ["arch_active_params", "full_attn_frac", "full_attn_span", "other_compress",
             "other_window", "ctl_gw"]

TAGS = ["Interested-party", "Verified", "Analogy", "Assumed", "Derived", "Decision"]
HDR = ["name", "chip", "tier", "gen", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
NUM = r"([0-9][0-9,]*(?:\.[0-9]+)?)"
RANGE_RE = re.compile(r"區間\s*" + NUM + r"\s*[–\-~]\s*" + NUM)
TIER_RANGE_RE = r"{tier}\s*\[(\w[\w-]*)，區間\s*" + NUM + r"\s*[–\-~]\s*" + NUM


def to_f(s):
    return float(s.replace(",", ""))


def ranges(text):
    return [(to_f(a), to_f(b)) for a, b in RANGE_RE.findall(clean(text))]


def coords_of(dims):
    if dims == "gen":
        return [("", g, gi, None) for g, gi in GENS]
    if dims == "tier":
        return [(t, "", None, ti) for t, ti in TIERS]
    if dims == "gen,tier":
        return [(t, g, gi, ti) for g, gi in GENS for t, ti in TIERS]
    return [("", "", None, None)]


class Extractor:
    def __init__(self, wb_path):
        self.wbf = openpyxl.load_workbook(wb_path)
        self.wbv = openpyxl.load_workbook(wb_path, data_only=True)
        self.dn = self.wbf.defined_names
        self.main, self.bridge = [], {}

    def src_row(self, sid, ref, name, tier, gen, v, unit):
        ss, sa = self.dn[sid].attr_text.split("!")
        sa = sa.replace("$", "")
        ws = self.wbf[ss]
        r = int(re.sub(r"[A-Z]", "", sa))
        g = lambda c: ws[f"{c}{r}"].value  # noqa: E731
        sv = num(self.wbv[ss][sa].value)
        assert v is None or sv == v, (name, sid, sv, v)
        tag = src_tag(g("L"), g("K"))
        lo = "" if g("D") in (None, "", "—") else repr(num(g("D")))
        hi = "" if g("E") in (None, "", "—") else repr(num(g("E")))
        note = (f"引用 {sid}（{clean(g('B'))}）；SRC 來源等級 {g('K')}、立場 {g('L')}、狀態 {g('O')}；"
                f"tag 由 SRC 立場／等級機械對應（規格 8.3，待 Project 確認）")
        if not tag:
            note += "；此等級無對應，tag 留空"
        if tag in ("Analogy", "Assumed") and not (lo and hi):
            note += "；SRC 無低／高，區間待補"
        src = f"{sid}（{ref}；SRC 表 {ss}!{sa}）：{clean(g('J'))}" if ref else \
            f"{sid}（{VER} 活頁簿 {ss}!{sa}）：{clean(g('J'))}"
        return [name, "", tier, gen, repr(sv), unit, tag, lo, hi, src, clean(g("I")), note]

    # ---------------------------------------------------------------- Train_In
    def train_in(self):
        ws, wv = self.wbf["Train_In"], self.wbv["Train_In"]
        for name, dims, row in TRAIN_IN:
            unit = clean(ws[f"B{row}"].value)
            dtext = clean(ws[f"D{row}"].value)
            htext = clean(ws[f"H{row}"].value)
            for tier, gen, gi, ti in coords_of(dims):
                col = col_c(gi) if dims == "gen" else col_c(ti) if dims == "tier" else "C"
                addr = f"{col}{row}"
                f = ws[addr].value
                v = num(wv[addr].value)
                ref = f"{VER} 活頁簿 Train_In!{addr}"
                m = re.match(r"^=(SRC_[A-Z]+_\d+)$", f) if isinstance(f, str) else None
                if m:
                    self.main.append(self.src_row(m.group(1), ref, name, tier, gen, v, unit))
                    continue
                assert not (isinstance(f, str) and f.startswith("=")), (name, addr, f)
                tag, lo, hi, notes, srctext = "", "", "", [], ""
                if dims == "tier" and tier == "Terra":
                    gtext = clean(ws[f"G{row}"].value)
                    srctext = f"G 欄（Terra 標記與區間）：{gtext}｜H 欄：{htext}"
                    tag = tag_from_text(gtext)
                    rg = ranges(gtext)
                    if not tag:
                        notes.append(f"G 欄為「{gtext[:40]}」，無法對應到單一標記，tag 留空")
                    if len(rg) == 1 and rg[0][0] <= v <= rg[0][1]:
                        lo, hi = repr(rg[0][0]), repr(rg[0][1])
                        notes.append("low／high 取自 Train_In G 欄（Terra 專用欄）文字「區間…」")
                elif dims == "tier":
                    srctext = f"H 欄：{htext}"
                    mt = re.search(TIER_RANGE_RE.format(tier=tier), htext)
                    if mt and mt.group(1) in TAGS and to_f(mt.group(2)) <= v <= to_f(mt.group(3)):
                        tag, lo, hi = mt.group(1), repr(to_f(mt.group(2))), repr(to_f(mt.group(3)))
                        notes.append(f"tag 與 low／high 取自 H 欄中標明「{tier} [標記，區間…]」的文字")
                    else:
                        tag = tag_from_text(htext)
                        rg = ranges(htext)
                        if not tag:
                            notes.append(f"H 欄為「{htext[:40]}」，無法對應到單一標記，tag 留空")
                        if tag and len(rg) == 1 and rg[0][0] <= v <= rg[0][1]:
                            lo, hi = repr(rg[0][0]), repr(rg[0][1])
                            notes.append("low／high 取自 H 欄文字「區間…」：H 欄是 Luna、Sol、Astra 共用的列說明"
                                         "（Terra 另有 G 欄），套用於本格，待 Project 確認")
                        elif rg:
                            notes.append("H 欄含區間文字，但無法確定對應本格，未帶入 low／high")
                else:
                    srctext = f"D 欄（標記）：{dtext}｜H 欄：{htext}" if dtext else f"H 欄：{htext}"
                    tag = dtext if dtext in TAGS else tag_from_text(htext)
                    if dims == "gen":
                        tag = ""
                        notes.append("H 欄為各世代混合說明，無法確定對應哪一格，tag 與區間留空")
                    elif not tag:
                        notes.append(f"標記欄空白、說明為「{htext[:40]}」，無法對應到單一標記，tag 留空")
                    rg = ranges(htext)
                    if dims != "gen" and len(rg) == 1 and rg[0][0] <= v <= rg[0][1]:
                        lo, hi = repr(rg[0][0]), repr(rg[0][1])
                        notes.append("low／high 取自 Train_In H 欄文字「區間…」")
                if tag in ("Analogy", "Assumed") and not (lo and hi):
                    notes.append("區間待補")
                self.main.append([name, "", tier, gen, repr(v), unit, tag, lo, hi,
                                  f"{ref}；來源欄：{srctext}", "", "；".join(notes)])
        for name, sid, cite in SRC_ONLY:
            r = self.src_row(sid, None, name, "", "", None, "")
            ss, sa = self.dn[sid].attr_text.split("!")
            r[5] = clean(self.wbf[ss][f"F{re.sub(r'[A-Z$]', '', sa)}"].value)
            r[11] = f"{cite} 的算式引用此 SRC；" + r[11]
            self.main.append(r)

    # ---------------------------------------------------------------- 上游頁
    def upstream(self):
        for name, dims, sheet, row, colspec, tcol, unit in UPSTREAM:
            ws, wv = self.wbf[sheet], self.wbv[sheet]
            for tier, gen, gi, ti in coords_of(dims):
                if dims == "gen,tier":
                    col = colspec(gi, ti)
                elif dims == "gen":
                    col = colspec(gi)
                else:
                    col = colspec
                addr = f"{col}{row}"
                f = ws[addr].value
                v = num(wv[addr].value)
                ref = f"{VER} 活頁簿 {sheet}!{addr}"
                m = re.match(r"^=(SRC_[A-Z]+_\d+)$", f) if isinstance(f, str) else None
                if m:
                    self.main.append(self.src_row(m.group(1), ref, name, tier, gen, v, unit))
                    continue
                if isinstance(f, str) and f.startswith("="):
                    row_ = [name, "", tier, gen, repr(v), unit, "Derived", "", "", ref, TODAY,
                            f"過渡期橋接：上游頁尚未搬家；活頁簿算式 {f}"]
                    if self.mixed(name, sheet, row, dims):
                        row_[11] = ("上游算式格；同名其他格為常數或 SRC 引用，為免全域橋接表只含部分格，"
                                    f"放在本輸入表（tag Derived）；活頁簿算式 {f}")
                        self.main.append(row_)
                    else:
                        self.bridge.setdefault(sheet, []).append(row_)
                    continue
                ttext = clean(ws[f"{tcol}{row}"].value) if tcol else ""
                tag = tag_from_text(ttext)
                notes = []
                if not tag:
                    notes.append(f"活頁簿標記欄為「{ttext[:50]}」，無法對應到單一標記，tag 留空"
                                 if tcol else "來源頁沒有標記欄，tag 留空")
                if tag in ("Analogy", "Assumed"):
                    notes.append("區間待補")
                self.main.append([name, "", tier, gen, repr(v), unit, tag, "", "",
                                  ref + (f"；來源欄：{ttext}" if ttext else ""), "", "；".join(notes)])

    def mixed(self, name, sheet, row, dims):
        ws = self.wbf[sheet]
        kinds = set()
        for tier, gen, gi, ti in coords_of(dims):
            col = col_c(gi) if sheet == "Spec_Rack" else None
            if col is None:
                return False
            f = ws[f"{col}{row}"].value
            kinds.add(isinstance(f, str) and f.startswith("=") and not re.match(r"^=SRC_[A-Z]+_\d+$", f))
        return len(kinds) > 1

    # ---------------------------------------------------------------- perf 同名格
    def from_perf(self):
        """複製 perf.csv 的列：(a) FROM_PERF 名稱（本模組會用到）；(b) 名稱有部分格在 perf 的橋接表——
        計算器會把所有橋接表讀進每個模組，不補齊其餘格會報「缺格」，故一併複製（本模組不使用）。"""
        bridged, bnames = set(), set()
        for path in os.listdir(os.path.join(REPO, "data", "inputs")):
            if path.startswith("_bridge_") and "_training" not in path and path != "_bridge_Perf_Batch.csv":
                with open(os.path.join(REPO, "data", "inputs", path), encoding="utf-8") as fh:
                    for r in csv.DictReader(fh):
                        bridged.add((r["name"], r.get("tier", ""), r.get("chip", "")))
                        bnames.add(r["name"])
        with open(os.path.join(REPO, "data", "inputs", "perf.csv"), encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if (r["name"], r["tier"], r["chip"]) in bridged:
                    continue
                if r["name"] in FROM_PERF:
                    why = "與 perf 模組同名同格，列複製自 data/inputs/perf.csv（段 1C）"
                elif r["name"] in bnames:
                    why = ("本模組不使用；此名稱有部分格在 perf 的橋接表，計算器會把所有橋接表讀進每個模組，"
                           "為免「缺格」錯誤而複製 data/inputs/perf.csv 的其餘格（段 1C；待 Project 判斷）")
                else:
                    continue
                note = (r["note_zh"] + "；" if r["note_zh"] else "") + why
                self.main.append([r["name"], r["chip"], r["tier"], "", r["value"], r["unit"], r["tag"],
                                  r["low"], r["high"], r["source"], r["date"], note])

    # ---------------------------------------------------------------- dims
    def dims(self):
        path = os.path.join(REPO, "data", "dims.csv")
        with open(path, encoding="utf-8") as fh:
            have = {(r["dim"], r["key"]) for r in csv.DictReader(fh)}
        add = []
        for i, (k, gi) in enumerate(GENS, 1):
            if ("gen", k) not in have:
                label = clean(self.wbv["Spec_Rack"][f"{col_c(gi)}4"].value)
                add.append(["gen", k, i, label,
                            f"v22.6 Training 世代索引 {gi}（段 1C 訓練模組；perf 的 chip 尚無 Rubin Ultra，待合併）"])
        if add:
            with open(path, "a", newline="", encoding="utf-8") as fh:
                csv.writer(fh, lineterminator="\n").writerows(add)

    def write(self):
        def w(path, rows):
            with open(path, "w", newline="", encoding="utf-8") as fh:
                wr = csv.writer(fh, lineterminator="\n")
                wr.writerow(HDR)
                wr.writerows(rows)
        inp = os.path.join(REPO, "data", "inputs")
        w(os.path.join(inp, "training.csv"), self.main)
        for sheet, rows in self.bridge.items():
            fn = "_bridge_Perf_Batch.csv" if sheet == "Perf_Batch" else f"_bridge_{sheet}_training.csv"
            w(os.path.join(inp, fn), rows)
        print(f"training.csv {len(self.main)} 列；橋接 " +
              "、".join(f"{s} {len(r)} 列" for s, r in self.bridge.items()))


def main(wb_path):
    e = Extractor(wb_path)
    e.dims()
    e.train_in()
    e.upstream()
    e.from_perf()
    e.write()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_WB)
