"""讀輸入表與算式表、檢查、依相依順序計算、寫結果表（規格 v0.2 第 2–7 節）。

v0.2（A 段）新增：輸入表選用欄（source2、label_zh、tag_note）、標記的括號說明與「／」雙標記、
過渡標記（待證據、—）、跨維度加總 sum_over。"""
import csv
import glob
import itertools
import os
import re

from .expr import FUNCS, CalcError, evaluate, parse, refs, required_dims

INPUT_FIXED = ["name", "value", "unit", "tag", "low", "high",
               "source", "date", "note_zh"]
OPTIONAL_COLS = ["source2", "label_zh", "tag_note"]  # 選用欄，不是維度（規格 v0.2 第 3.1 節）
FORMULA_COLS = ["name", "dims", "expr", "unit", "note_zh"]
TAGS = {"Verified", "Interested-party", "Analogy", "Assumed", "Derived",
        "Decision"}
RANGE_TAGS = {"Analogy", "Assumed"}
TRANSITIONAL_TAGS = {"待證據", "—"}  # 搬家期間的過渡值：只發警告（規格 v0.2 第 3.3 節）
TAG_PAREN_RE = re.compile(r"^(.*?)\s*[（(](.*)[）)]\s*$")
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
BRIDGE_SOURCE_RE = re.compile(r"^v[0-9.]+ 活頁簿 [A-Za-z_0-9]+![A-Z]+[0-9]+")
RESERVED = set(FUNCS)


def parse_tag(text):
    """標記文字 → (主標記清單, 錯誤訊息或 None, 是否為過渡值)。

    允許：標準標記；標準標記＋括號說明（例 Interested-party（NVIDIA））；
    以「／」連接的兩個標準標記（例 Derived／Assumed）；過渡值 待證據、—；空白。"""
    t = (text or "").strip()
    if not t:
        return [], None, False
    if t in TRANSITIONAL_TAGS:
        return [], None, True
    m = TAG_PAREN_RE.match(t)
    core = m.group(1).strip() if m else t
    parts = [p.strip() for p in core.split("／")]
    if len(parts) > 2:
        return [], f"tag {t!r} 最多兩個標記以「／」連接", False
    bad = [p for p in parts if p not in TAGS]
    if bad:
        return [], f"tag {t!r} 不在規格清單（無法辨識 {bad}）", False
    return parts, None, False


def default_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        rows = []
        for row in rd:
            rows.append((rd.line_num, row))
        return rd.fieldnames or [], rows


def _float(text, where):
    try:
        return float(text)
    except (TypeError, ValueError):
        raise CalcError(f"{where}：不是數值 {text!r}")


class Model:
    def __init__(self, root, module):
        self.root = root
        self.module = module
        self.errors = []      # 致命錯誤（build 會停）
        self.warnings = []    # 規格要求但搬家期間允許暫缺的項目
        self.dim_keys = {}    # dim -> [key, ...]（依 order）
        self.dim_labels = {}  # (dim, key) -> label_zh
        self.inputs = {}      # name -> dict(dims, unit, cells{coords: row})
        self.formulas = {}    # name -> dict(dims, expr, ast, unit, note, where)
        self.order = []       # 算式計算順序
        self.values = {}      # name -> {coords tuple: value}
        self._load()

    # ------------------------------------------------------------ loading
    def _rel(self, path):
        return os.path.relpath(path, self.root)

    def _load(self):
        self._load_dims()
        files = [os.path.join(self.root, "data", "inputs", f"{self.module}.csv")]
        files += sorted(glob.glob(os.path.join(self.root, "data", "inputs", "_bridge_*.csv")))
        if not os.path.exists(files[0]):
            raise CalcError(f"找不到輸入表 {self._rel(files[0])}")
        for path in files:
            self._load_inputs(path, bridge=os.path.basename(path).startswith("_bridge_"))
        self._check_input_coverage()
        fpath = os.path.join(self.root, "data", "formulas", f"{self.module}.csv")
        if not os.path.exists(fpath):
            raise CalcError(f"找不到算式表 {self._rel(fpath)}")
        self._load_formulas(fpath)
        if not self.errors:
            self._check_formulas()
        if not self.errors:
            self._toposort()
        if self.errors:
            raise CalcError("\n".join(self.errors))

    def _load_dims(self):
        path = os.path.join(self.root, "data", "dims.csv")
        cols, rows = _read_csv(path)
        tmp = {}
        for ln, r in rows:
            d, k = r["dim"].strip(), r["key"].strip()
            where = f"{self._rel(path)}:{ln}"
            if not NAME_RE.match(d):
                self.errors.append(f"{where}：維度名稱不合規則 {d!r}")
            if not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", k):
                self.errors.append(f"{where}：鍵不合規則 {k!r}")
            tmp.setdefault(d, []).append((_float(r["order"], where), k))
            self.dim_labels[(d, k)] = r.get("label_zh", "")
        for d, lst in tmp.items():
            keys = [k for _, k in sorted(lst)]
            if len(set(keys)) != len(keys):
                self.errors.append(f"{self._rel(path)}：維度 {d} 有重複的鍵")
            self.dim_keys[d] = keys

    def _load_inputs(self, path, bridge):
        cols, rows = _read_csv(path)
        rel = self._rel(path)
        missing = [c for c in INPUT_FIXED if c not in cols]
        if missing:
            self.errors.append(f"{rel}：缺欄位 {missing}")
            return
        dimcols = [c for c in cols if c not in INPUT_FIXED and c not in OPTIONAL_COLS]
        for d in dimcols:
            if d not in self.dim_keys:
                self.errors.append(f"{rel}：欄位 {d} 不是已定義的維度（data/dims.csv）")
        for ln, r in rows:
            where = f"{rel}:{ln}"
            name = (r["name"] or "").strip()
            if not NAME_RE.match(name) or name in RESERVED or name in self.dim_keys:
                self.errors.append(f"{where}：名稱不合規則或與保留字衝突 {name!r}")
                continue
            dims = tuple(d for d in self.dim_order() if d in dimcols and (r.get(d) or "").strip())
            coords = tuple(r[d].strip() for d in dims)
            for d, k in zip(dims, coords):
                if k not in self.dim_keys.get(d, []):
                    self.errors.append(f"{where}：{d}={k} 不是已定義的鍵")
            try:
                val = _float(r["value"], where)
            except CalcError as e:
                self.errors.append(str(e))
                continue
            tag = (r["tag"] or "").strip()
            prim, terr, transitional = parse_tag(tag)
            if terr:
                self.errors.append(f"{where}：{terr}")
            if transitional:
                self.warnings.append(f"{where}：{name} tag 為過渡值 {tag!r}（--strict 不通過）")
            if bridge:
                if prim != ["Derived"]:
                    self.errors.append(f"{where}：橋接表的 tag 必須是 Derived")
                if not BRIDGE_SOURCE_RE.match(r["source"] or ""):
                    self.errors.append(f"{where}：橋接表 source 須寫「v<版> 活頁簿 <頁>!<格>」")
            if not tag:
                self.warnings.append(f"{where}：{name} tag 空白（{(r['note_zh'] or '')[:40]}）")
            for b in ("low", "high"):
                if (r[b] or "").strip():
                    try:
                        _float(r[b], where)
                    except CalcError as e:
                        self.errors.append(str(e))
            if set(prim) & RANGE_TAGS and not ((r["low"] or "").strip() and (r["high"] or "").strip()):
                self.warnings.append(f"{where}：{name} 為 {tag} 但缺 low/high")
            ent = self.inputs.setdefault(name, {"dims": dims, "unit": r["unit"], "cells": {}, "files": set()})
            ent["files"].add(rel)
            if ent["dims"] != dims:
                self.errors.append(f"{where}：{name} 的維度 {dims} 與先前列 {ent['dims']} 不同")
                continue
            if (ent["unit"] or "") != (r["unit"] or ""):
                self.errors.append(f"{where}：{name} 的單位 {r['unit']!r} 與先前列 {ent['unit']!r} 不同")
            if coords in ent["cells"]:
                self.errors.append(f"{where}：{name}{list(coords)} 重複定義")
                continue
            row = dict(r)
            row["_where"] = where
            row["_value"] = val
            row["_tags"] = prim
            ent["cells"][coords] = row

    def _check_input_coverage(self):
        for name, ent in self.inputs.items():
            need = set(itertools.product(*[self.dim_keys[d] for d in ent["dims"]]))
            have = set(ent["cells"])
            if need - have:
                miss = sorted(need - have)[:3]
                self.errors.append(f"輸入 {name}（{sorted(ent['files'])}）缺格：{miss}…")

    def _load_formulas(self, path):
        cols, rows = _read_csv(path)
        rel = self._rel(path)
        missing = [c for c in FORMULA_COLS if c not in cols]
        if missing:
            self.errors.append(f"{rel}：缺欄位 {missing}")
            return
        for ln, r in rows:
            where = f"{rel}:{ln}"
            name = (r["name"] or "").strip()
            if not NAME_RE.match(name) or name in RESERVED or name in self.dim_keys:
                self.errors.append(f"{where}：名稱不合規則或與保留字衝突 {name!r}")
                continue
            if name in self.formulas or name in self.inputs:
                self.errors.append(f"{where}：名稱 {name} 已在輸入表或算式表定義過")
                continue
            dims_txt = (r["dims"] or "").strip()
            dims = tuple(d.strip() for d in dims_txt.split(",")) if dims_txt else ()
            bad = [d for d in dims if d not in self.dim_keys]
            if bad:
                self.errors.append(f"{where}：未定義的維度 {bad}")
                continue
            dims = tuple(d for d in self.dim_order() if d in dims)
            try:
                ast = parse(r["expr"] or "", self.dim_keys.keys())
            except CalcError as e:
                self.errors.append(f"{where}：{name} 算式錯誤：{e}")
                continue
            self.formulas[name] = {"dims": dims, "expr": r["expr"], "ast": ast,
                                   "unit": r["unit"], "note": r["note_zh"], "where": where}

    def dim_order(self):
        return list(self.dim_keys.keys())

    def dims_of(self, name):
        if name in self.inputs:
            return self.inputs[name]["dims"]
        return self.formulas[name]["dims"]

    def _check_formulas(self):
        for name, f in self.formulas.items():
            where = f["where"]
            bad = False
            for _, rn, sel in refs(f["ast"]):
                if rn not in self.inputs and rn not in self.formulas:
                    self.errors.append(f"{where}：{name} 用到未定義的名稱 {rn}")
                    bad = True
                    continue
                rd = self.dims_of(rn)
                for d, k in sel.items():
                    if d not in rd:
                        self.errors.append(f"{where}：{rn}[{d}=…] 但 {rn} 沒有維度 {d}")
                        bad = True
                    elif k not in self.dim_keys[d]:
                        self.errors.append(f"{where}：{rn}[{d}={k}] 鍵未定義")
                        bad = True
            if bad:
                continue

            def ref_dims(rn, sel):
                return [d for d in self.dims_of(rn) if d not in sel]
            try:
                need = required_dims(f["ast"], ref_dims)
            except CalcError as e:
                self.errors.append(f"{where}：{name} {e}")
                continue
            extra = sorted(d for d in need if d not in f["dims"])
            if extra:
                self.errors.append(
                    f"{where}：維度不符：{name} 宣告 {list(f['dims'])}，但算式需要維度 {extra}"
                    "（名稱帶有的維度或維度變數，未被 [維度=鍵] 指定、也未被 sum_over 加總）")

    def _toposort(self):
        deps = {n: sorted({r[1] for r in refs(f["ast"]) if r[1] in self.formulas})
                for n, f in self.formulas.items()}
        state, order = {}, []

        def visit(n, stack):
            s = state.get(n)
            if s == 2:
                return
            if s == 1:
                cyc = stack[stack.index(n):] + [n]
                lines = "、".join(f"{c}（{self.formulas[c]['where']}）" for c in cyc[:-1])
                raise CalcError("循環相依：" + " → ".join(cyc) + "；涉及：" + lines)
            state[n] = 1
            stack.append(n)
            for d in deps[n]:
                visit(d, stack)
            stack.pop()
            state[n] = 2
            order.append(n)

        try:
            for n in self.formulas:  # 依算式表列序走訪，結果穩定
                visit(n, [])
        except CalcError as e:
            self.errors.append(str(e))
            return
        self.order = order

    # ------------------------------------------------------------ compute
    def compute(self):
        vals = {}
        for name, ent in self.inputs.items():
            vals[name] = {c: row["_value"] for c, row in ent["cells"].items()}

        def lookup(rn, sel, coords):
            rd = self.dims_of(rn)
            key = tuple(sel[d] if d in sel else coords[d] for d in rd)
            return vals[rn][key]

        for name in self.order:
            f = self.formulas[name]
            out = {}
            for combo in itertools.product(*[self.dim_keys[d] for d in f["dims"]]):
                coords = dict(zip(f["dims"], combo))
                try:
                    out[combo] = evaluate(f["ast"], lookup, coords, self.dim_keys)
                except CalcError as e:
                    raise CalcError(f"{f['where']}：{name}{list(combo)} 計算失敗：{e}")
            vals[name] = out
        self.values = vals
        return vals

    # ------------------------------------------------------------ output
    def results_path(self):
        return os.path.join(self.root, "data", "results", f"{self.module}.csv")

    def result_rows(self):
        dims = [d for d in self.dim_order()
                if any(d in self.formulas[n]["dims"] for n in self.order)]
        header = ["name"] + dims + ["value", "unit"]
        rows = []
        for name in self.formulas:  # 依算式表列序輸出
            f = self.formulas[name]
            for combo, v in self.values[name].items():
                c = dict(zip(f["dims"], combo))
                rows.append([name] + [c.get(d, "") for d in dims] + [fmt_value(v), f["unit"]])
        return header, rows

    def write_results(self, path=None):
        path = path or self.results_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        header, rows = self.result_rows()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)
        return path


def fmt_value(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        return repr(v)
    return str(v)


def load(module, root=None):
    return Model(root or default_root(), module)
