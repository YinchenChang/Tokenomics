#!/usr/bin/env python3
"""文字資料庫 段 G3：治理類頁面（Alloc O／P 節、Checks、Gov_Map、SRC_Index）的程式檢查。

用法：
  python3 tools/textdb_gov.py [--baseline] [--json <輸出檔>]

活頁簿原本用約 2.2 萬個公式格做的事，這裡改成「資料表＋程式檢查」（Andy 2026-12-12 決定；不逐格照搬公式）：
  data/gov/rng_meta.csv          區間端點產生時的版本（Alloc C177）
  data/gov/rng_endpoints.csv     Alloc O 節：每個名稱每一格的下限、上限（原值）與「基準（即時）」的取值規則
  data/gov/rng_fingerprint.csv   Alloc P 節：925 個上游輸入格產生端點時的值，與它在文字資料庫的位置
  data/gov/checks_rules.csv      Checks 頁能寫成算式的格（模型值、對照值、筆數），算式用文字資料庫的名稱
  data/gov/checks_verify.csv     Checks V 節：26 個驗證項目的取值規則、通過帶下限與上限、判定方式
  data/gov/gov_map.csv           Gov_Map 721 個登錄格的判斷欄（原值逐字）
規則的算式沿用計算器的算式語言（calc/expr.py；不改計算器），運算元寫成 `模組.名稱[維度=鍵]`；
另有三種本檔才認得的運算元：`src.<SRC_ID>[field=<欄>]`（data/src 的紀錄）、`chk.<名稱>`（V 節計數與 CHK_ 名稱）、
`gov.gm_<編號>[field=low|high]`（Gov_Map 登錄格的低、高）。
本檔不含任何數值參數；容差（1e-9 相對、1e-12 絕對）照抄活頁簿公式裡的寫法，屬檢查規則而非模型參數。
"""
import argparse
import csv
import ctypes
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))

from calc import expr  # noqa: E402

csv.field_size_limit(int(ctypes.c_ulong(-1).value // 2))
GOV_DIR = os.path.join(REPO, "data", "gov")
REL_TOL, ABS_TOL = 1e-9, 1e-12   # 活頁簿 Alloc O 節 R 欄、P 節 E 欄公式裡的容差（原文 0.000000001、0.000000000001）


RNG_FILES = ("rng_meta.csv", "rng_endpoints.csv", "rng_fingerprint.csv")


def gpath(name, baseline=False):
    """baseline＝True 時，區間三檔讀 v22.6 凍結副本 data/gov/v22_6/（2026-12-13 起現行檔由 tools/textdb_ranges.py 重產）。"""
    if baseline and name in RNG_FILES:
        return os.path.join(GOV_DIR, "v22_6", name)
    return os.path.join(GOV_DIR, name)


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def available():
    return os.path.exists(gpath("rng_endpoints.csv")) and os.path.exists(gpath("rng_fingerprint.csv"))


def isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def typed(text):
    """資料表的文字 → 值：空白＝None；能讀成數字的是數字；其他是文字。"""
    if text is None or text == "":
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


class Gov:
    """以文字資料庫的值執行治理檢查。tdb：tools/textdb_snapshot.TextDB（決定讀現行輸入或 v22.6 基線）。"""

    def __init__(self, tdb=None, baseline=False):
        if tdb is None:
            from textdb_snapshot import TextDB
            tdb = TextDB(baseline)
        self.tdb = tdb
        self._src = None
        self._ast = {}
        self._verify = None
        self._govmap = None

    def _baseline(self):
        tdb = getattr(self, "tdb", None)
        return bool(getattr(tdb, "baseline", False))

    # ------------------------------------------------------------ 取值
    def _lookup(self, rn, sel, coords=None):
        mod, _, name = rn.partition(".")
        if mod == "src":
            if self._src is None:
                self._src = {r["src_id"]: r for r in self.tdb.src.values()}
            from textdb_snapshot import src_typed
            fld = sel.get("field", "value")
            v = src_typed(fld, self._src[name][fld])
            return float(v) if isnum(v) else v
        if mod == "chk":
            return float(self.verify_counts()[name])
        if mod == "gov":
            v = typed(self.govmap()["GM" + name[3:]][sel["field"]])   # gov.gm_594 → GM594
            return float(v) if isnum(v) else v
        md = self.tdb.model(mod)
        dims = md.dims_of(name)
        v = md.values[name][tuple(sel[d] for d in dims)]
        return float(v) if isnum(v) else v

    def eval(self, text):
        if text not in self._ast:
            self._ast[text] = expr.parse(text)
        v = expr.evaluate(self._ast[text], self._lookup, {}, None)
        return v

    def try_eval(self, text):
        try:
            return self.eval(text), None
        except (expr.CalcError, KeyError, StopIteration) as e:
            return None, f"{type(e).__name__}: {e}"

    def govmap(self):
        if self._govmap is None:
            self._govmap = {r["gm_id"]: r for r in read_csv(gpath("gov_map.csv"))}
        return self._govmap

    # ------------------------------------------------------------ Checks V 節（驗證計數）
    def verify_items(self):
        """每個驗證項目的 E（模型 ÷ 對照或模型值）與 F（結果）。判定方式照活頁簿 F 欄四種寫法。"""
        if self._verify is not None:
            return self._verify
        out = []
        for r in read_csv(gpath("checks_verify.csv")):
            lo, hi = typed(r["lo"]), typed(r["hi"])
            e, err = (None, "未寫成算式") if not r["e_expr"] else self.try_eval(r["e_expr"])
            mode = r["mode"]
            if err is not None:
                res = None
            elif not (isnum(e) and isnum(lo)):
                res = "—"
            else:
                in_hi = (e <= hi) if isnum(hi) else True
                if mode == "softcap":      # V1–V3：高於上限但未超過軟上限＝警示
                    cap = self.eval(r["softcap_expr"])
                    res = 0 if e < lo else (1 if in_hi else (0 if e > cap else "警示"))
                elif mode == "band":
                    res = 1 if (e >= lo and in_hi) else 0
                elif mode == "identity":
                    res = "恆等式（非驗證）" if (e >= lo and in_hi) else "恆等式不成立"
                elif mode == "identity_zero":   # V18：E＝0 才成立
                    res = "恆等式（非驗證）" if e == 0 else "恆等式不成立（K 被改寫）"
                elif mode == "calib_related":
                    res = "校準相關（非獨立）：" + ("帶內" if (e >= lo and in_hi) else "帶外")
                else:
                    raise ValueError(f"checks_verify.csv：未知的判定方式 {mode!r}")
            out.append({"id": r["id"], "e": e, "result": res, "error": err, "mode": mode, "lo": lo, "hi": hi})
        self._verify = out
        return out

    def verify_counts(self):
        """CHK_VerifyTotal／Pass／Fail／Warn（Checks F144:F147 的算法：F 欄為數字者計入，『警示』另計）。"""
        items = self.verify_items()
        bad = [i["id"] for i in items if i["error"] is not None]
        if bad:
            raise expr.CalcError(f"驗證項目無法計算：{bad}")
        nums = [i["result"] for i in items if isnum(i["result"])]
        warn = sum(1 for i in items if i["result"] == "警示")
        return {"verify_total": len(nums) + warn, "verify_pass": sum(nums), "verify_fail": len(nums) - sum(nums),
                "verify_warn": warn}

    # ------------------------------------------------------------ Alloc O、P 節（區間時效）
    def rng_endpoints(self):
        """每一格：基準（即時）是否落在［下限, 上限］之外（活頁簿 R 欄的算法與容差）。"""
        out = []
        for r in read_csv(gpath("rng_endpoints.csv", self._baseline())):
            lo, hi = float(r["lo"]), float(r["hi"])
            live, err = self.try_eval(r["live"])
            if err is None and isnum(live):
                outside = (live < lo - REL_TOL * abs(lo) - ABS_TOL) or (live > hi + REL_TOL * abs(hi) + ABS_TOL)
            else:
                outside = True   # 算不出來或不是數字：一律視為在區間外（活頁簿裡文字與數字比較恆為「大於」）
            out.append({"name": r["name"], "cell": r["cell"], "lo": lo, "hi": hi, "live": live, "outside": outside,
                        "error": err})
        return out

    def rng_fingerprint(self):
        """每一格：現在的輸入值與產生端點時記錄的值是否不同（活頁簿 P 節 E 欄的算法與容差）。"""
        out = []
        bands = {v["xlsx_row"]: v for v in read_csv(gpath("checks_verify.csv"))}
        for r in read_csv(gpath("rng_fingerprint.csv", self._baseline())):
            rec = float(r["recorded"])
            if r["kind"] == "verify_band":
                # 驗證項目的通過帶（活頁簿 Checks H、I 欄）：現值＝checks_verify.csv 的 lo／hi 欄
                cur = typed(bands[r["cell"][1:]]["lo" if r["cell"][0] == "H" else "hi"])
                ok = isnum(cur) and abs(cur - rec) <= REL_TOL * abs(rec) + ABS_TOL
                out.append({"sheet": r["sheet"], "cell": r["cell"], "recorded": rec, "current": cur, "mismatch": not ok,
                            "kind": r["kind"]})
                continue
            if not r["textdb"]:
                out.append({"sheet": r["sheet"], "cell": r["cell"], "recorded": rec, "current": None, "mismatch": None,
                            "kind": r["kind"]})
                continue
            cur, err = self.try_eval(r["textdb"])
            ok = err is None and isnum(cur) and abs(cur - rec) <= REL_TOL * abs(rec) + ABS_TOL
            out.append({"sheet": r["sheet"], "cell": r["cell"], "recorded": rec, "current": cur, "mismatch": not ok,
                        "kind": r["kind"], "error": err})
        return out

    def rng_status(self):
        """RNG_Version／RNG_Current／RNG_OutCount／指紋不符格數／RNG_StaleFlag（Alloc C177:C180、C452）。"""
        if not hasattr(self, "_rng"):
            meta = {r["key"]: r["value"] for r in read_csv(gpath("rng_meta.csv", self._baseline()))}
            cur = open(os.path.join(REPO, "model", "CURRENT"), encoding="utf-8").read().strip()
            cur = cur[:-5] if cur.endswith(".xlsx") else cur
            ends = self.rng_endpoints()
            fps = self.rng_fingerprint()
            out_count = sum(1 for e in ends if e["outside"])
            fp_bad = sum(1 for f in fps if f["mismatch"])
            ok = meta["rng_version"] == cur and out_count == 0 and fp_bad == 0
            self._rng = {"rng_version": meta["rng_version"], "rng_current": cur, "out_count": out_count,
                         "fp_cells": len(fps), "fp_checked": sum(1 for f in fps if f["mismatch"] is not None),
                         "fp_mismatch": fp_bad, "stale_flag": "一致" if ok else "區間過期"}
        return self._rng

    # ------------------------------------------------------------ Checks 其餘能寫成算式的格
    def checks(self):
        out = []
        for r in read_csv(gpath("checks_rules.csv")):
            v, err = self.try_eval(r["expr"])
            out.append({"check_id": r["check_id"], "cell": r["cell"], "role": r["role"], "value": v, "error": err})
        return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--baseline", action="store_true", help="以 v22.6 基線輸入計算（預設讀現行輸入）")
    ap.add_argument("--json", help="把全部結果寫成 JSON")
    a = ap.parse_args(argv)
    g = Gov(baseline=a.baseline)
    rs = g.rng_status()
    print(f"區間時效：{rs['stale_flag']}（端點版本 {rs['rng_version']}；現行 {rs['rng_current']}；"
          f"基準落在區間外 {rs['out_count']} 格；指紋不符 {rs['fp_mismatch']} 格／可比 {rs['fp_checked']} 格／共 {rs['fp_cells']} 格）")
    items = g.verify_items()
    bad = [i for i in items if i["error"] is not None]
    if not bad:
        vc = g.verify_counts()
        print(f"驗證計數：項目 {vc['verify_total']}、通過 {vc['verify_pass']}、失敗 {vc['verify_fail']}、警示 {vc['verify_warn']}")
    else:
        print(f"驗證項目無法計算：{[(i['id'], i['error']) for i in bad]}")
    cs = g.checks()
    print(f"Checks 算式規則：{len(cs)} 條，其中算不出來 {sum(1 for c in cs if c['error'])} 條")
    import textdb_govmap
    for line in textdb_govmap.summary(g):
        print(line)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"rng": rs, "verify": items, "checks": cs, "govmap": textdb_govmap.report(g)}, f,
                      ensure_ascii=False, indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
