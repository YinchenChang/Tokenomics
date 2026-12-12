#!/usr/bin/env python3
"""文字資料庫 段 G3：Gov_Map／SRC_Index 的程式檢查，與介面名稱依賴清單的重產。

用法：
  python3 tools/textdb_govmap.py [--baseline] [--write-deps]

資料：data/gov/gov_map.csv（721 個登錄格的判斷欄，原值）、data/gov/decisions.csv（決策登錄）、data/src/（來源紀錄）、
      data/names/_gov_input_map.csv（登錄格 ↔ 輸入表的列）、data/names/_interface_gov.csv（介面名稱的治理標註與 v22.6 依賴清單）、
      data/names/_interface_gov_targets.csv（介面名稱由哪些文字資料庫名稱出值）。
做三件事：
  1. SRC 索引（活頁簿 SRC_Index 頁）：由 data/src 直接產生「SRC_ID → 狀態、等級、審查日」。
  2. Gov_Map 的公式欄（S、T、V–AE、AG–AJ）：照活頁簿公式的規則逐列重算；Checks G 節與 K 節的筆數由這些旗標相加。
  3. 依賴清單：由計算器的讀取關係（算式讀了哪些名稱、一路追到輸入表的列）重產每個介面名稱用到哪些登錄格，
     與 v22.6 的清單（_interface_gov.csv 的 gm_rows）比對；--write-deps 把比對結果寫到 data/names/_interface_gov_deps_calc.csv。
本檔不含任何數值參數；類別與旗標的文字（「原始數據」「高」…）是活頁簿公式裡的判斷規則原文。
"""
import argparse
import csv
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))

from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

from calc import expr  # noqa: E402
from textdb_gov import Gov, gpath, isnum, read_csv, typed  # noqa: E402

BLANK = ("—", "")
FLAG_COLS = {"V": "e1_raw_hardcoded", "W": "e2_analogy_no_peer", "X": "e3_no_range", "Y": "e4_no_reason",
             "Z": "e5_decision_no_id", "AA": "e6_decision_missing", "AB": "e9_src_not_active", "AC": "e10_range_order",
             "AD": "w2_grade3_high", "AE": "e12_src_missing", "AG": "c_flag", "AH": "b_flag"}


def rel(p):
    return os.path.join(REPO, p)


def src_index():
    """SRC_ID → (頁, 列, 狀態, 等級, 審查日)；取代活頁簿 SRC_Index 頁的 5,280 個公式格。"""
    from textdb_interface_map import src_records
    out = {}
    for (sh, row), r in src_records().items():
        if r["src_id"] and r["src_id"] not in BLANK:
            out.setdefault(r["src_id"], (sh, row, r["status"], typed(r["grade"]), r["review_date"]))
    return out


def model_value(g, target):
    """登錄格的模型值（活頁簿 Q 欄）：只取單一位置的登錄格。"""
    if not target or ";" in target:
        return None
    v, err = g.try_eval(target)
    return v if err is None else None


def low_high(g, row, fld):
    rule = row.get(f"{fld}_rule")
    if rule:
        v, err = g.try_eval(rule)
        if err is None:
            return v
    return typed(row[fld])


def flags(g):
    """每個登錄格的 S、T 與各旗標（規則照活頁簿 Gov_Map 第 5 列起的公式）。"""
    idx = src_index()
    decisions = {r["decision_id"] for r in read_csv(gpath("decisions.csv"))}
    imap = {r["gm_id"]: r for r in read_csv(rel("data/names/_gov_input_map.csv"))}
    out = []
    for r in read_csv(gpath("gov_map.csv")):
        F, G_, H, J, M_, N, P, U = (r["category"], r["range_role"], r["src_id"], r["decision_id"], r["range_text"],
                                    r["reason"], r["sens_band"], r["build_state"])
        # 低、高：有規則算式的（活頁簿裡是連到輸入頁低／高欄的公式）即時重算；其餘用表裡的原值
        K = low_high(g, r, "low")
        L = low_high(g, r, "high")
        has_id = H not in BLANK
        rec = idx.get(H) if has_id else None
        S = "—" if not has_id else (rec[2] if rec else "不存在")
        T = "—" if not has_id else (rec[3] if rec else "不存在")
        Q = model_value(g, imap[r["gm_id"]]["textdb"]) if imap[r["gm_id"]]["status"] == "matched" else None
        f = {"gm_id": r["gm_id"], "xlsx_row": int(r["xlsx_row"]), "src_status": S, "src_grade": T, "model_value": Q}
        f["V"] = int(F == "原始數據" and U != "連結 SRC")
        f["W"] = int(F == "Analogy" and not has_id)
        f["X"] = int(F in ("Analogy", "Assumed") and G_ not in ("低", "高") and not isnum(K) and not isnum(L) and M_ in BLANK)
        f["Y"] = int(F in ("Analogy", "Assumed", "Derived（待改公式）", "Derived（公式）") and N in ("—", "", "0"))
        f["Z"] = int(F == "Decision" and J in BLANK)
        f["AA"] = int(J not in BLANK and J not in decisions)
        f["AB"] = int(F == "原始數據" and S != "Active")
        f["AC"] = int(isnum(K) and isnum(L) and isnum(Q) and (Q < min(K, L) or Q > max(K, L)))
        f["AC_checked"] = not (isnum(K) and isnum(L)) or isnum(Q)   # 有數值區間、卻取不到模型值＝這一格沒檢查到
        f["AD"] = int(isnum(T) and P == "高" and T == 3)
        f["AE"] = int(S == "不存在")
        f["AG"] = int(P == "高" and (f["AD"] == 1 or f["X"] == 1))
        f["AH"] = int(P == "高" and f["AG"] == 0 and (F != "原始數據" or T != 1))
        f["AI"] = rec[4] if (P == "高" and has_id and rec) else "—"
        ai = f["AI"]
        f["AJ"] = int(ai.replace("-", "")) if (isinstance(ai, str) and len(ai) == 10 and ai.replace("-", "").isdigit()) else 0
        out.append(f)
    return out


def counts(g, max_row=None):
    """Checks G 節、K 節中由登錄資料算出的筆數（鍵＝活頁簿的檢查編號）。
    max_row：只算 Gov_Map 這一列以前的登錄格（活頁簿的計數公式範圍寫到第 700 列，比對 v22.6 時用）。"""
    fl = [f for f in flags(g) if max_row is None or f["xlsx_row"] <= max_row]
    gm = [r for r in read_csv(gpath("gov_map.csv")) if max_row is None or int(r["xlsx_row"]) <= max_row]
    from textdb_interface_map import src_records
    src = list(src_records().values())
    active = [r for r in src if r["status"] == "Active"]
    iface = read_csv(rel("data/names/_interface_gov.csv"))
    c = {
        "E1": sum(f["V"] for f in fl), "E2": sum(f["W"] for f in fl), "E3": sum(f["X"] for f in fl),
        "E4": sum(f["Y"] for f in fl), "E5": sum(f["Z"] for f in fl), "E6": sum(f["AA"] for f in fl),
        "E8": sum(1 for r in active if r["evidence_id"] in BLANK),
        "E9": sum(f["AB"] for f in fl), "E10": sum(f["AC"] for f in fl), "E12": sum(f["AE"] for f in fl),
        "W1": sum(1 for r in active if r["stance"] == "利害關係方" and r["second_src_id"] in BLANK),
        "W2": sum(f["AD"] for f in fl),
        "I4": sum(1 for r in gm if r["category"] == "原始數據（G0-2 保留）"),
        "I5": sum(1 for r in gm if r["category"] == "Derived（待改公式）"),
        "I6": sum(1 for r in gm if r["range_text"] == "結構選擇（無數值區間）"),
        "I7": sum(1 for r in gm if r["category"] == "原始數據（切片二）"),
        "I8": sum(1 for r in gm if r["tag_change"] not in BLANK),
        "K1": sum(1 for r in iface if r["conf"] == "—" and r["ext_name"] and not r["ext_name"].startswith("IF_Hdr")),
        "K2": sum(1 for r in iface if r["conf"] == "A" and r["use_suffix"] and "上限" not in r["use"]),
        "K5": sum(1 for r in gm if r["sens_band"] == "高" and r["category"] in ("Assumed", "Analogy")),
    }
    c["E10_unchecked"] = sum(1 for f in fl if not f["AC_checked"])
    return c


def src_same_key_count():
    """E7：同指標、同口徑、同對象有兩筆以上 Active 的筆數（每頁各自計；重複者每筆各計 1）。"""
    from textdb_interface_map import src_records
    by = {}
    for (sh, _), r in src_records().items():
        if r["status"] == "Active":
            by.setdefault((sh, r["metric"], r["basis"], r["applies_to"]), []).append(r["src_id"])
    return sum(len(v) for v in by.values() if len(v) > 1)


# ---------------------------------------------------------------- 依賴清單重產
SRC_RE = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")


class Deps:
    """由計算器載入的算式表追「一個名稱往上游會讀到哪些名稱」（輸入與中間算式都算），再換成 Gov_Map 的登錄格。
    只看讀取關係，不計算。粒度是「名稱」：同一名稱的所有維度鍵（各世代、各層級、各校準點）視為一起被讀到，
    所以比活頁簿逐格追的清單寬。"""

    def __init__(self):
        from calc import load
        self._load = load
        self.models = {}
        self.memo = {}
        self.name_to_gm = {}
        self.cell_to_gm = {}     # (頁, 格) → 登錄列：輸入表 source 欄寫的活頁簿位址（含橋接表：讀的是另一模組的同一格）
        self.cells = set()
        for r in read_csv(gpath("gov_map.csv")):
            m = re.fullmatch(r"([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?", r["cell"] or "")
            if not m:
                continue
            c1, r1 = column_index_from_string(m.group(1)), int(m.group(2))
            c2, r2 = (column_index_from_string(m.group(3)), int(m.group(4))) if m.group(3) else (c1, r1)
            for rr in range(r1, r2 + 1):
                for cc in range(c1, c2 + 1):
                    self.cell_to_gm.setdefault((r["sheet"], f"{get_column_letter(cc)}{rr}"), int(r["xlsx_row"]))
        self.bridge = {(r["sheet"], r["cell"]): r["textdb"].split("[")[0]
                       for r in read_csv(rel("data/names/_bridge_targets.csv"))}
        for r in read_csv(rel("data/names/_gov_input_map.csv")):
            for t in (r["textdb"] or "").split(";"):
                if t:
                    self.name_to_gm.setdefault(t.split("[")[0], set()).add(int(r["xlsx_row"]))

    def model(self, mod):
        if mod not in self.models:
            self.models[mod] = self._load(mod, REPO)
        return self.models[mod]

    def upstream(self, mod, name):
        """(模組, 名稱) → 它自己與上游全部名稱（`模組.名稱`）的集合。"""
        key = (mod, name)
        if key in self.memo:
            return self.memo[key]
        self.memo[key] = set()   # 防循環
        md = self.model(mod)
        out = {f"{mod}.{name}"}
        if name in md.inputs:
            for row in md.inputs[name]["cells"].values():
                m = SRC_RE.search(row.get("source") or "")
                if not m:
                    continue
                addr = (m.group(1), m.group(2))
                if addr in self.cell_to_gm:
                    out.add(("cell",) + addr)
                if addr in self.bridge and self.bridge[addr] != f"{mod}.{name}":
                    m2, _, n2 = self.bridge[addr].partition(".")   # 橋接表：穿過凍結值，繼續追算出它的模組
                    out |= self.upstream(m2, n2)
        if name in md.formulas:
            for ref in expr.refs(md.formulas[name]["ast"]):
                rn = ref[1]
                if "." in rn:
                    m2, _, n2 = rn.partition(".")
                    out |= self.upstream(m2, n2)
                else:
                    out |= self.upstream(mod, rn)
        self.memo[key] = out
        return out

    def gm_rows(self, names):
        seen = set()
        for n in names:
            mod, _, name = n.partition(".")
            if mod == "src":
                seen.add(n)
                continue
            seen |= self.upstream(mod, name)
        out = set()
        for n in seen:
            if isinstance(n, tuple):
                out.add(self.cell_to_gm[n[1:]])
            else:
                out |= self.name_to_gm.get(n, set())
        return out


def parse_rows(text):
    out = set()
    for part in (text or "").split(";"):
        if not part:
            continue
        a, _, b = part.partition(":")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def fmt_rows(rows):
    rows, out, i = sorted(rows), [], 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and rows[j + 1] == rows[j] + 1:
            j += 1
        out.append(str(rows[i]) if i == j else f"{rows[i]}:{rows[j]}")
        i = j + 1
    return ";".join(out)


DEPS_HEADER = ["xlsx_row", "ext_name", "n_v22_6", "n_calc", "n_both", "only_v22_6", "only_calc"]


def deps_table():
    """每個介面名稱：v22.6 的依賴清單 對 由計算器讀取關係重產的清單（都以 Gov_Map 列號表示）。"""
    d = Deps()
    gov = {r["xlsx_row"]: r for r in read_csv(rel("data/names/_interface_gov.csv"))}
    out = []
    for t in read_csv(rel("data/names/_interface_gov_targets.csv")):
        old = parse_rows(gov[t["xlsx_row"]]["gm_rows"])
        new = d.gm_rows([n for n in t["textdb_names"].split(";") if n])
        out.append({"xlsx_row": t["xlsx_row"], "ext_name": t["ext_name"], "n_v22_6": len(old), "n_calc": len(new),
                    "n_both": len(old & new), "only_v22_6": fmt_rows(old - new), "only_calc": fmt_rows(new - old)})
    return out


# 活頁簿 Checks D97:D99 三個合計各加了哪些檢查（編號照活頁簿；RG2／RG3 兩條取較大者）
TOTALS = {
    "GOV_Errors": ["E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E10", "E11", "E12", "E13", "H1", "H2", "X1", "X7",
                   "K2", "K3", "Z1", "Z2", "Z3a", "Z3b", "Z3c", "Z3d", "Z4a", "Z4b"],
    "GOV_Warnings": ["W1", "W2", "H3", "K1", "M1", "M2", "M3", "M4", "RG1", "RG2|RG3", "RG4", "P1", "Z4c", "Z4d"],
    "GOV_Info": ["I1", "I2", "I3", "I4", "I5", "I6", "I7", "I8", "K4", "K5", "K6", "K7", "M5"],
}


def gov_totals(g, max_row=None):
    """三個合計：把各條程式檢查的筆數照活頁簿的清單相加。回傳 {合計名: (已算出的合計, [還沒有程式檢查的編號])}。
    活頁簿寫死為 0 或已不適用的（E11、E13）與由既有測試守護的（X1）以 0 計。"""
    c = dict(counts(g, max_row))
    c["E7"] = src_same_key_count()
    c.update({"E11": 0, "E13": 0, "X1": 0})
    rs = g.rng_status()
    c.update({"RG1": int(rs["rng_version"] != rs["rng_current"]), "RG2": int(rs["out_count"] > 0),
              "RG3": int(rs["fp_mismatch"] > 0)})
    for r in g.checks():
        if r["role"] == "count" and r["error"] is None:
            c[r["check_id"]] = r["value"]
    out = {}
    for name, ids in TOTALS.items():
        tot, missing = 0, []
        for i in ids:
            parts = i.split("|")
            if all(p in c for p in parts):
                tot += max(c[p] for p in parts)
            else:
                missing.append(i)
        out[name] = (tot, missing)
    return out


def report(g):
    return {"counts": counts(g), "E7": src_same_key_count(), "totals": gov_totals(g)}


def summary(g):
    c = counts(g)
    yield ("治理計數（Gov_Map 登錄資料）：" + "、".join(f"{k}={v}" for k, v in c.items()) + f"、E7={src_same_key_count()}")
    for name, (tot, missing) in gov_totals(g).items():
        yield f"{name}：已有程式檢查的項目合計 {tot:g}" + (f"；尚無程式檢查：{'、'.join(missing)}" if missing else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--write-deps", action="store_true", help="重產 data/names/_interface_gov_deps_calc.csv")
    a = ap.parse_args(argv)
    for line in summary(Gov(baseline=a.baseline)):
        print(line)
    rows = deps_table()
    print(f"依賴清單：{len(rows)} 個介面列；與 v22.6 完全相同 {sum(1 for r in rows if not r['only_v22_6'] and not r['only_calc'])}；"
          f"計算器多讀 {sum(1 for r in rows if r['only_calc'])} 列；v22.6 有而計算器沒有 {sum(1 for r in rows if r['only_v22_6'])} 列")
    if a.write_deps:
        with open(rel("data/names/_interface_gov_deps_calc.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=DEPS_HEADER, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
