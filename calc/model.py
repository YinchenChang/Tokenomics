"""讀輸入表與算式表、檢查、依相依順序計算、寫結果表（規格 v0.2 第 2–7 節）。

v0.2 新增：輸入表選用欄（source2、label_zh、tag_note）、標記的括號說明與「／」雙標記、
過渡標記（待證據、—）、模組登記表 data/modules.csv（橋接檔與額外輸入檔）、
維度對應（dims.csv 的 map 欄）、跨模組引用（模組.名稱）、沿用他模組算式（@模組.名稱）、
以及 compute(overrides) 供擬合工具替換個別格。"""
import csv
import glob
import hashlib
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


class _Coords(dict):
    """本格座標；查不到的維度依 dims.csv 的 map 欄由本格其他維度對應過去。"""

    def __init__(self, base, dim_map):
        super().__init__(base)
        self._map = dim_map

    def extended(self, extra):
        c = _Coords(self, self._map)
        c.update(extra)
        return c

    def __missing__(self, d):
        for p, k in list(self.items()):
            m = self._map.get((p, k), {})
            if d in m:
                return m[d]
        raise CalcError(f"本格 {dict(self)} 沒有對應到維度 {d} 的鍵（dims.csv map 欄）")


def default_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        rows = []
        for row in rd:
            rows.append((rd.line_num, row))
        return rd.fieldnames or [], rows


# ---------------------------------------------------------------- 載入快取（純內部）
# 深的模組樹裡，同一個上游模組會被每一個引用它的模組各載入一次（各自一個 Model 物件），
# 每次都重讀、重新檢查同一批 CSV。這裡把「載入並檢查通過後的狀態」依（root、模組、輸入資料夾）記下來，
# 之後再載入同一個模組時，只要它讀過的每一個檔（含上游的上游）內容雜湊都沒變，就直接複製這份狀態。
# 對外行為不變：每次載入仍得到全新、互不共用的 Model 物件（含各自的上游物件）；只有載入成功的結果會被記住；
# 任何一個檔的內容或橋接檔清單變了就整個重新載入。環境變數 CALC_LOAD_CACHE=0 可關閉。
# 由 tests/calc/test_load_cache.py 證明有無快取的結果逐位元相同。
_PROTO = {}


def _cache_on():
    return os.environ.get("CALC_LOAD_CACHE", "1") != "0"


def clear_load_cache():
    _PROTO.clear()


def _digest(path, ctx):
    """檔案內容雜湊（不存在＝None）；同一次頂層載入內每個檔只讀一次。"""
    key = ("file", path)
    if key not in ctx:
        try:
            with open(path, "rb") as f:
                ctx[key] = hashlib.sha1(f.read()).hexdigest()
        except OSError:
            ctx[key] = None
    return ctx[key]


def _copy_state(src):
    """載入後的狀態 → 一份獨立的複本（只共用不可變的字串、數字與算式語法樹）。"""
    inputs = {}
    for n, e in src["inputs"].items():
        cells = {}
        for c, r in e["cells"].items():
            row = dict(r)
            row["_tags"] = list(r["_tags"])
            cells[c] = row
        inputs[n] = {"dims": e["dims"], "unit": e["unit"], "cells": cells, "files": set(e["files"])}
    return {
        "dim_map": {k: dict(v) for k, v in src["dim_map"].items()},
        "dim_maps_to": {k: set(v) for k, v in src["dim_maps_to"].items()},
        "dim_keys": {k: list(v) for k, v in src["dim_keys"].items()},
        "dim_labels": dict(src["dim_labels"]),
        "warnings": list(src["warnings"]),
        "inputs": inputs,
        "formulas": {n: dict(f) for n, f in src["formulas"].items()},
        "order": list(src["order"]),
    }


_STATE_FIELDS = ("dim_map", "dim_maps_to", "dim_keys", "dim_labels", "warnings", "inputs", "formulas", "order")


def _float(text, where):
    try:
        return float(text)
    except (TypeError, ValueError):
        raise CalcError(f"{where}：不是數值 {text!r}")


class Model:
    def __init__(self, root, module, _stack=(), inputs_dir=None, _ctx=None):
        self._ctx = {} if _ctx is None else _ctx   # 單次頂層載入共用：檔案雜湊與快取有效性
        self._deps = []       # 本模組載入時讀過（或檢查過是否存在）的檔
        self._glob = None     # 橋接檔萬用字元的結果（有用到才記）
        self.root = root
        self.module = module
        # v0.3：指定輸入資料夾（預設 data/inputs）；只作用在本模組，被引用的模組仍讀 data/inputs
        self.inputs_dir = inputs_dir or os.path.join(root, "data", "inputs")
        self._stack = tuple(_stack) + (module,)
        self.ext = {}         # 跨模組引用：模組名 -> Model
        self.dim_map = {}     # (dim, key) -> {另一維度: 鍵}
        self.dim_maps_to = {}  # dim -> 這個維度可對應到的其他維度集合
        self.errors = []      # 致命錯誤（build 會停）
        self.warnings = []    # 規格要求但搬家期間允許暫缺的項目
        self.dim_keys = {}    # dim -> [key, ...]（依 order）
        self.dim_labels = {}  # (dim, key) -> label_zh
        self.inputs = {}      # name -> dict(dims, unit, cells{coords: row})
        self.formulas = {}    # name -> dict(dims, expr, ast, unit, note, where)
        self.order = []       # 算式計算順序
        self.values = {}      # name -> {coords tuple: value}
        if not _cache_on():
            self._load()
            return
        key = (self.root, self.module, self.inputs_dir)
        proto = _PROTO.get(key)
        if proto is not None and self._proto_valid(proto):
            self._adopt(proto)
            return
        self._load()
        _PROTO[key] = {
            "state": _copy_state({f: getattr(self, f) for f in _STATE_FIELDS}),
            "deps": [(p, _digest(p, self._ctx)) for p in self._deps],
            "glob": self._glob,
            "ext": [(mod, _PROTO.get((self.root, mod, os.path.join(self.root, "data", "inputs"))))
                    for mod in self.ext],
        }

    # ------------------------------------------------------------ load cache（純內部）
    def _proto_valid(self, proto):
        """快取的載入狀態仍然有效：讀過的每個檔內容相同、橋接檔清單相同、每個上游的快取也仍有效且是同一份。"""
        vkey = ("valid", id(proto))
        if vkey in self._ctx:
            return self._ctx[vkey][1]
        ok = all(_digest(p, self._ctx) == d for p, d in proto["deps"])
        if ok and proto["glob"] is not None:
            pattern, found = proto["glob"]
            ok = sorted(glob.glob(pattern)) == found
        if ok:
            default_inputs = os.path.join(self.root, "data", "inputs")
            for mod, child in proto["ext"]:
                if child is None or _PROTO.get((self.root, mod, default_inputs)) is not child \
                        or not self._proto_valid(child):
                    ok = False
                    break
        self._ctx[vkey] = (proto, ok)   # 連同 proto 本身存著，id 不會被別的物件重用
        return ok

    def _adopt(self, proto):
        for f, v in _copy_state(proto["state"]).items():
            setattr(self, f, v)
        for mod, _ in proto["ext"]:   # 上游各自一個新物件，順序與重新載入時相同
            self.ext[mod] = Model(self.root, mod, self._stack, _ctx=self._ctx)

    # ------------------------------------------------------------ loading
    def _rel(self, path):
        return os.path.relpath(path, self.root)

    def _registry(self):
        """data/modules.csv：module、bridges（* 全部｜空白＝無｜以 ; 分隔的來源頁）、inputs（額外輸入檔，以 ; 分隔）。
        模組沒有登記時沿用 v0.1：讀全部橋接檔、沒有額外輸入檔。"""
        path = os.path.join(self.root, "data", "modules.csv")
        if not os.path.exists(path):
            return None
        _, rows = _read_csv(path)
        for _, r in rows:
            if (r.get("module") or "").strip() == self.module:
                return r
        return None

    def _load(self):
        self._deps.append(os.path.join(self.root, "data", "dims.csv"))
        self._deps.append(os.path.join(self.root, "data", "modules.csv"))
        self._load_dims()
        inp_dir = self.inputs_dir
        files = [os.path.join(inp_dir, f"{self.module}.csv")]
        self._deps.append(files[0])
        if not os.path.exists(files[0]):
            raise CalcError(f"找不到輸入表 {self._rel(files[0])}")
        reg = self._registry()
        extra = []
        if reg is None or (reg.get("bridges") or "").strip() == "*":
            bridges = sorted(glob.glob(os.path.join(inp_dir, "_bridge_*.csv")))
            self._glob = (os.path.join(inp_dir, "_bridge_*.csv"), list(bridges))
        else:
            bridges = [os.path.join(inp_dir, f"_bridge_{b.strip()}.csv")
                       for b in (reg.get("bridges") or "").split(";") if b.strip()]
        if reg is not None:
            extra = [os.path.join(inp_dir, f"{x.strip()}.csv")
                     for x in (reg.get("inputs") or "").split(";") if x.strip()]
        self._deps += extra + bridges
        for path in extra + bridges:
            if not os.path.exists(path):
                self.errors.append(f"data/modules.csv：{self.module} 登記的 {self._rel(path)} 不存在")
        files += [p for p in extra + bridges if os.path.exists(p)]
        for path in files:
            self._load_inputs(path, bridge=os.path.basename(path).startswith("_bridge_"))
        self._check_input_coverage()
        fpath = os.path.join(self.root, "data", "formulas", f"{self.module}.csv")
        self._deps.append(fpath)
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
        maps = []
        for ln, r in rows:
            d, k = r["dim"].strip(), r["key"].strip()
            where = f"{self._rel(path)}:{ln}"
            if not NAME_RE.match(d):
                self.errors.append(f"{where}：維度名稱不合規則 {d!r}")
            if not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", k):
                self.errors.append(f"{where}：鍵不合規則 {k!r}")
            tmp.setdefault(d, []).append((_float(r["order"], where), k))
            self.dim_labels[(d, k)] = r.get("label_zh", "")
            mp = {}
            for part in filter(None, ((r.get("map") or "").split(";"))):
                if "=" not in part:
                    self.errors.append(f"{where}：map 欄寫法應為 維度=鍵；以 ; 分隔，看到 {part!r}")
                    continue
                d2, k2 = (x.strip() for x in part.split("=", 1))
                mp[d2] = k2
                maps.append((where, d, d2, k2))
            self.dim_map[(d, k)] = mp
        for d, lst in tmp.items():
            keys = [k for _, k in sorted(lst)]
            if len(set(keys)) != len(keys):
                self.errors.append(f"{self._rel(path)}：維度 {d} 有重複的鍵")
            self.dim_keys[d] = keys
        for where, d, d2, k2 in maps:
            if d2 == d or d2 not in tmp:
                self.errors.append(f"{where}：map 指向未定義或自身的維度 {d2}")
            elif k2 not in self.dim_keys[d2]:
                self.errors.append(f"{where}：map {d2}={k2} 鍵未定義")
            else:
                self.dim_maps_to.setdefault(d, set()).add(d2)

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
            expr_text, reused = (r["expr"] or "").strip(), None
            if expr_text.startswith("@"):
                # 沿用他模組的算式文字，名稱在本模組解析（規格 v0.2 第 4.6 節）
                ref = expr_text[1:].strip()
                mod, _, fname = ref.partition(".")
                try:
                    other = self._ext(mod)
                except CalcError as e:
                    self.errors.append(f"{where}：{name} 沿用 {ref} 失敗：{e}")
                    continue
                if fname not in other.formulas:
                    self.errors.append(f"{where}：{name} 沿用的 {ref} 不是 {mod} 的算式")
                    continue
                reused = ref
                expr_text = other.formulas[fname]["expr"]
            try:
                ast = parse(expr_text, self.dim_keys.keys())
            except CalcError as e:
                self.errors.append(f"{where}：{name} 算式錯誤：{e}")
                continue
            self.formulas[name] = {"dims": dims, "expr": expr_text, "ast": ast, "reused_from": reused,
                                   "unit": r["unit"], "note": r["note_zh"], "where": where}

    def dim_order(self):
        return list(self.dim_keys.keys())

    def _ext(self, mod):
        """載入被引用的模組（同一 root、同一 dims.csv）；禁止跨模組循環。"""
        if mod == self.module or mod in self._stack:
            raise CalcError(f"跨模組循環：{' → '.join(self._stack + (mod,))}")
        if mod not in self.ext:
            self.ext[mod] = Model(self.root, mod, self._stack, _ctx=self._ctx)
        return self.ext[mod]

    def has_name(self, name):
        if "." in name:
            mod, _, n = name.partition(".")
            try:
                other = self._ext(mod)
            except CalcError as e:
                self.errors.append(str(e))
                return False
            return n in other.inputs or n in other.formulas
        return name in self.inputs or name in self.formulas

    def dims_of(self, name):
        if "." in name:
            mod, _, n = name.partition(".")
            return self.ext[mod].dims_of(n)
        if name in self.inputs:
            return self.inputs[name]["dims"]
        return self.formulas[name]["dims"]

    def reachable(self, d, fdims):
        """維度 d 在宣告維度 fdims 的算式裡是否可用（直接宣告，或由某個宣告維度對應過去）。"""
        return d in fdims or any(d in self.dim_maps_to.get(p, ()) for p in fdims)

    def _check_formulas(self):
        for name, f in self.formulas.items():
            where = f["where"]
            bad = False
            for _, rn, sel in refs(f["ast"]):
                if not self.has_name(rn):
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
                need = required_dims(f["ast"], ref_dims, self.dim_maps_to)
            except CalcError as e:
                self.errors.append(f"{where}：{name} {e}")
                continue
            extra = sorted(d for d in need if not self.reachable(d, f["dims"]))
            if extra:
                self.errors.append(
                    f"{where}：維度不符：{name} 宣告 {list(f['dims'])}，但算式需要維度 {extra}"
                    "（名稱帶有的維度或維度變數，未被 [維度=鍵] 指定、也未被 sum_over 等沿維度彙總的函式彙總）")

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
    def compute(self, overrides=None):
        """依序計算。overrides＝{name: {座標 tuple: 值}}：算完該名稱後以這些值取代對應格
        （供擬合工具試算參數；不寫檔）。"""
        overrides = overrides or {}
        vals = {}
        for mod, other in self.ext.items():
            if not other.values:
                other.compute()
            for n, cells in other.values.items():
                vals[f"{mod}.{n}"] = cells
        for name, ent in self.inputs.items():
            vals[name] = {c: row["_value"] for c, row in ent["cells"].items()}
            vals[name].update(overrides.get(name, {}))

        def lookup(rn, sel, coords):
            rd = self.dims_of(rn)
            key = tuple(sel[d] if d in sel else coords[d] for d in rd)
            return vals[rn][key]

        for name in self.order:
            f = self.formulas[name]
            out = {}
            for combo in itertools.product(*[self.dim_keys[d] for d in f["dims"]]):
                coords = _Coords(zip(f["dims"], combo), self.dim_map)
                try:
                    out[combo] = evaluate(f["ast"], lookup, coords, self.dim_keys)
                except CalcError as e:
                    raise CalcError(f"{f['where']}：{name}{list(combo)} 計算失敗：{e}")
            out.update(overrides.get(name, {}))
            vals[name] = out
        self.values = vals
        return vals

    # ------------------------------------------------------------ cases（v0.3）
    CASES = ("low", "base", "high")

    def cases_path(self):
        return os.path.join(self.root, "data", "cases", f"{self.module}.csv")

    def case_table(self):
        """data/cases/<模組>.csv：name、low_case（low 情境取該輸入的 low 或 high）、note_zh。
        沒有這個檔＝沒有情境。high 情境一律取 low_case 的相反端。"""
        path = self.cases_path()
        if not os.path.exists(path):
            return []
        _, rows = _read_csv(path)
        out, errs = [], []
        for ln, r in rows:
            where = f"{self._rel(path)}:{ln}"
            name, side = (r.get("name") or "").strip(), (r.get("low_case") or "").strip()
            if name not in self.inputs:
                errs.append(f"{where}：{name} 不是本模組的輸入")
            elif side not in ("low", "high"):
                errs.append(f"{where}：low_case 必須是 low 或 high，看到 {side!r}")
            else:
                out.append((name, side))
        if errs:
            raise CalcError("\n".join(errs))
        return out

    def case_overrides(self, case):
        """情境 case（low／base／high）→ (overrides, 缺端的格清單)。缺 low 或 high 的格沿用 value。"""
        if case not in self.CASES:
            raise CalcError(f"情境必須是 {self.CASES} 之一，看到 {case!r}")
        ov, missing = {}, []
        if case == "base":
            return ov, missing
        for name, side in self.case_table():
            pick = side if case == "low" else ("high" if side == "low" else "low")
            cells = {}
            for c, row in self.inputs[name]["cells"].items():
                txt = (row.get(pick) or "").strip()
                if txt:
                    cells[c] = float(txt)
                else:
                    cells[c] = row["_value"]
                    missing.append(f"{name}{list(c)} 缺 {pick}，沿用 value")
            ov[name] = cells
        return ov, missing

    def case_rows(self):
        """三個情境各算一次；回傳 (header, rows, 缺端清單)。欄位＝case＋結果表欄位。"""
        header, rows, notes = None, [], []
        for case in self.CASES:
            ov, miss = self.case_overrides(case)
            notes += [f"{case}：{x}" for x in miss]
            self.compute(overrides=ov)
            h, rs = self.result_rows()
            header = ["case"] + h
            rows += [[case] + r for r in rs]
        self.compute()
        return header, rows, notes

    def write_cases(self, path=None):
        path = path or os.path.join(self.root, "data", "results", f"{self.module}_cases.csv")
        header, rows, notes = self.case_rows()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)
        return path, notes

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


def load(module, root=None, inputs_dir=None):
    return Model(root or default_root(), module, inputs_dir=inputs_dir)
