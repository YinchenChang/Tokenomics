"""網站的資料來源（文字資料庫版）：版面、標籤、文字取 v22.6 活頁簿；數字取文字資料庫（calc）算出的現行值。

2026-12-14（CLAUDE.md 修訂十二第 0 節）：Excel 不再是事實來源。下游三家公司模型已改讀名稱快照
（data/results/names_snapshot.json，tools/textdb_snapshot.py），網站必須顯示同一批數字。
- 介面與 app/workbook.py 的 Workbook 完全相同（path、names、sheetnames、get、get_name、name_ref、row_values、max_row）。
- 哪些格改用文字資料庫的值，沿用 tools/textdb_snapshot.py 的判定（直接 import，不另寫一套）：
    (1) load_cellmaps()：tests/calc/*cellmap*.csv 中 status／kind 為 ok 或 data 的格（與快照的非具名表同一規則）；
    (2) load_map()：data/names/_interface_map_cells.csv 中，名稱在 _interface_map.csv 標為 producible=yes 的格
        （與快照的具名項同一規則；含 Interface、L1、SRC_ 與治理欄）；
    (3) 列對照表 tests/calc/perf_rowmap.csv、training_rowmap.csv（只認 kind=data 的列；欄→世代、層級由活頁簿第 6、7 列索引
        與 data/dims.csv 對出，沿用 tools/textdb_interface_map.py 的 text_index）；
    (4) Interface／L1 上「單純轉接」的格（=頁!格、=INDEX(範圍, 索引)），沿轉接鏈追到 (1)(3) 已對應的格，取同一個文字資料庫值
        （鏈的解析沿用 tools/textdb_interface_map.py 的 resolve）。
    (5) cellmap 中 status=face 的格（Interface／L1 上另有運算、公式已就地翻成模組算式，快照以名稱取用；這裡補上不在下游名單的名稱）；
        另補 IF_ProgCost_<層級>：與 IF_TrainCost_<層級> 同版面、同欄、同維度，算式為 amortize.am_prog_cost（第 53 列的同型公式；
        v22.6 的 Interface 公式只是把 Training 第 120 列乘以 Unit_Cost 第 8 列），以 baseline 對 xlsx 逐格相同驗收。
  同一格先取 (1)，再 (2)(3)(4)(5)；各套對同一格指向不同目標時記入 conflicts（應為 0）。
- 沒有對應的數字格照活頁簿，並記錄（fallback_cells）；網站每頁頁尾顯示該頁讀到幾格。
- baseline=True：文字模組一律以 v22.6 凍結輸入重算（同 textdb_snapshot --baseline），用來和 v22.6 活頁簿逐項對照。
- 不寫回任何檔案，不改任何輸入或算式。
"""
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

from .workbook import REPO_ROOT, Workbook, norm, parse_ref  # noqa: F401
from openpyxl.utils import get_column_letter, range_boundaries

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "tools"))
import textdb_snapshot as TS  # noqa: E402  # 沿用快照的判定規則與取值
import textdb_interface_map as TIM  # noqa: E402  # 列對照（rowmap）→ 格、Interface／L1 的轉接鏈解析
import textdb_gov as TG  # noqa: E402  # 區間端點、指紋的資料表（data/gov）與即時值規則
from .xl_eval import Evaluator, Graph, Unsupported, XlError  # noqa: E402

LAYOUT_VERSION = "v22.6"


class SourcePath:
    """取代 Workbook.path：頁面文字用 .name 顯示來源；str() 當快取鍵（baseline／現行不同）。"""

    def __init__(self, name: str, key: str):
        self.name, self._key = name, key

    def __str__(self) -> str:
        return self._key

    __fspath__ = __str__


def _py(v):
    """numpy 純量 → Python 內建型別。"""
    return v.item() if hasattr(v, "item") and not isinstance(v, (str, bytes)) else v


def git_short(root: Path = REPO_ROOT) -> str:
    try:
        return subprocess.run(["git", "-C", str(root), "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return "unknown"


class TextDBWorkbook(Workbook):
    def __init__(self, xlsx_path: str | Path | None = None, baseline: bool = False, label_date: str = "", force_recompute: bool = False):
        super().__init__(xlsx_path)
        self.force_recompute = force_recompute      # 測試用：每個公式格都照公式重算（baseline 下應與 v22.6 存值相同，驗證求值器）
        self.xlsx_path = self.path
        self.baseline = baseline
        sha = git_short()
        mode = "baseline：v22.6 凍結輸入" if baseline else "現行輸入"
        self.source_label = (f"Tokenomics 文字資料庫（commit {sha}，{label_date}；{mode}）；版面與文字沿用 {LAYOUT_VERSION}")
        self.path = SourcePath(self.source_label, f"textdb:{'baseline' if baseline else 'live'}:{sha}")
        self._tdb = TS.TextDB(baseline)
        self._over, self.conflicts = self._build_overlay()
        self._tim = TIM.Workbook(self.xlsx_path)
        self._add_rowmaps()
        self._add_progcost()
        self._text_over = {} if baseline else self._load_text_overrides()   # baseline 要與 v22.6 活頁簿逐位相同，不套用
        self.text_overrides_applied: set = set()
        self._fwd: dict = {}
        self._const: dict = {}       # (頁, 格) → 常數（區間端點、指紋記錄值；取自 data/gov）
        self._live: dict = {}        # (頁, 格) → 即時值規則（data/gov/rng_endpoints.csv 的 live 欄）
        self._add_gov()
        self._names_up = {n.upper(): d.attr_text for n, d in self._tim.wf.defined_names.items()}
        self._chg: dict = {}
        self._rc: dict = {}          # 重算過的格
        self.recomputed: set = set()
        self.stale_failures: list = []
        self._gov = None
        self._graph = Graph(self._tim.wf, self._names_up, self._is_changed, self._is_seeded)
        self._ev = Evaluator(self._cell, self._names_up, self._graph.formula)
        self._memo: dict = {}
        self._cached_formula: set = set()
        self._in_eval = 0
        self.begin_page("")

    @staticmethod
    def _load_text_overrides():
        """data/site/text_overrides.csv：固定文字（非公式）裡引用的數字或定性比較已與現值不符者的更正表（2026-12-15）。
        只在 textdb 現行模式套用；原文必須逐字相同才換（活頁簿文字若變了，建置失敗而不是悄悄套錯）。"""
        path = REPO_ROOT / "data" / "site" / "text_overrides.csv"
        if not path.exists():
            return {}
        with open(path, encoding="utf-8", newline="") as f:
            return {(r["sheet"], r["cell"]): r for r in csv.DictReader(f)}

    # ── 對應表 ──
    @staticmethod
    def _build_overlay():
        over = dict(TS.load_cellmaps())                      # (sheet, cell) → 目標
        conflicts = []
        nmap, cells = TS.load_map()
        for (ext, ref), target in cells.items():
            if nmap.get(ext, {}).get("producible") != "yes":
                continue
            sh, cell = ref.split("!")
            key = (sh, cell)
            if key in over and over[key].split("[")[0] != target.split("[")[0]:
                conflicts.append((sh, cell, over[key], target))
            over.setdefault(key, target)
        import glob
        for path in sorted(glob.glob(TS.rel("tests/calc/*cellmap*.csv"))):
            for r in TS.read_csv(path):
                if r.get("status") == "face" and r.get("module") and r.get("name") and r["sheet"] in TIM.FACE:
                    sel = ",".join(x for x in (r.get("coords") or "").split(";") if x)
                    tgt = f'{r["module"]}.{r["name"]}' + (f"[{sel}]" if sel else "")
                    key = (r["sheet"], r["cell"])
                    if key in over and over[key] != tgt:
                        conflicts.append((key[0], key[1], over[key], tgt))
                    over.setdefault(key, tgt)
        return over, conflicts

    def _add_rowmaps(self):
        """(3) 列對照表（Perf、Training）。"""
        self.rowmap_cells = 0
        for (sh, cell), (mod, name, coords, why) in TIM.text_index(self._tim).items():
            if "rowmap" not in why:
                continue
            sel = ",".join(f"{d}={k}" for d, k in coords.items())
            tgt = f"{mod}.{name}" + (f"[{sel}]" if sel else "")
            old = self._over.get((sh, cell))
            if old is not None and old != tgt:
                self.conflicts.append((sh, cell, old, tgt))
            elif old is None:
                self._over[(sh, cell)] = tgt
                self.rowmap_cells += 1
        # 輸入表 source 欄寫的活頁簿位址（Train_In!C12 等輸入格）：text_index 的 data/inputs 項，取文字資料庫輸入值
        self.input_cells = 0
        for (sh, cell), (mod, name, coords, why) in TIM.text_index(self._tim).items():
            if not why.startswith("data/inputs/"):
                continue
            sel = ",".join(f"{d}={k}" for d, k in coords.items())
            tgt = f"{mod}.{name}" + (f"[{sel}]" if sel else "")
            old = self._over.get((sh, cell))
            if old is not None and old != tgt:
                self.conflicts.append((sh, cell, old, tgt))
            elif old is None:
                raw = self._wb[sh][cell].value
                if isinstance(raw, (int, float)) and not isinstance(raw, bool):   # 只取數字輸入格（文字標記欄不覆蓋）
                    self._over[(sh, cell)] = tgt
                    self.input_cells += 1

    def _add_gov(self):
        """區間端點（M3）：Alloc O 節每個名稱三列（下限、基準（即時）、上限），cell＝基準列；P 節指紋記錄值（D 欄）。
        取 data/gov（baseline 模式取 v22_6 凍結副本），不用 v22.6 活頁簿的常數。"""
        self.gov_cells = 0
        for r in TG.read_csv(TG.gpath("rng_endpoints.csv", self.baseline)):
            sh, cell = r["cell"].split("!")
            col, row = "".join(ch for ch in cell if ch.isalpha()), int("".join(ch for ch in cell if ch.isdigit()))
            self._const[(sh, f"{col}{row - 1}")] = float(r["lo"])
            self._const[(sh, f"{col}{row + 1}")] = float(r["hi"])
            self._live[(sh, cell)] = r["live"]
            self.gov_cells += 3
        for i, r in enumerate(TG.read_csv(TG.gpath("rng_fingerprint.csv", self.baseline))):
            self._const[("Alloc", f"D{455 + i}")] = float(r["recorded"])
            self.gov_cells += 1

    def _gov_eval(self, expr):
        if self._gov is None:
            self._gov = TG.Gov(tdb=self._tdb)
        v, err = self._gov.try_eval(expr)
        if err:
            raise Unsupported(f"區間即時值 {expr}：{err}")
        return v

    def _seeded_value(self, key):
        if key in self._const:
            return self._const[key]
        if key in self._live:
            return norm(_py(self._gov_eval(self._live[key])))
        return norm(_py(self._tdb.value(self._over[key])))

    def _is_seeded(self, sheet, cell):
        k = (sheet, cell)
        return k in self._const or k in self._live or k in self._over

    def _is_changed(self, sheet, cell):
        k = (sheet, cell)
        if k not in self._chg:
            try:
                nv = self._seeded_value(k)
            except Exception:
                self._chg[k] = False
                return False
            ov = norm(self._wb[sheet][cell].value)
            if isinstance(nv, (int, float)) and isinstance(ov, (int, float)) and not isinstance(nv, bool):
                self._chg[k] = abs(nv - ov) > 1e-9 * max(abs(ov), abs(nv), 1e-300)
            else:
                self._chg[k] = (nv != ov) and not (nv in (None, "") and ov in (None, ""))
        return self._chg[k]

    def _add_progcost(self):
        """(5) IF_ProgCost_<層級>：版面同 IF_TrainCost_<層級>（face 對應已在 overlay），模組算式 am_prog_cost。"""
        import re
        n = 0
        for tier in ("Luna", "Sol", "Astra", "Terra"):
            if f"IF_TrainCost_{tier}" not in self.names or f"IF_ProgCost_{tier}" not in self.names:
                continue
            sh_t, ref_t = self.name_ref(f"IF_TrainCost_{tier}")
            sh_p, ref_p = self.name_ref(f"IF_ProgCost_{tier}")
            row_t, row_p = re.search(r"\d+", ref_t).group(), re.search(r"\d+", ref_p).group()
            c1, _, c2, _ = range_boundaries(ref_t)
            for c in range(c1, c2 + 1):
                L = get_column_letter(c)
                tgt = self._over.get((sh_t, f"{L}{row_t}"))
                if tgt and tgt.startswith("amortize.am_train_cost["):
                    key = (sh_p, f"{L}{row_p}")
                    if key not in self._over:
                        self._over[key] = tgt.replace("am_train_cost", "am_prog_cost", 1)
                        n += 1
        self.progcost_cells = n

    def _forward_target(self, sheet: str, cell: str):
        """(4) Interface／L1 的單純轉接格 → 轉接鏈終點已對應的目標；沒有則 None。"""
        key = (sheet, cell)
        if key not in self._fwd:
            tgt = None
            if sheet in TIM.FACE:
                from openpyxl.utils.cell import coordinate_from_string
                from openpyxl.utils import column_index_from_string
                col, row = coordinate_from_string(cell)
                r = TIM.resolve(self._tim, sheet, column_index_from_string(col), row)
                if r.get("cls") == "forward" and r.get("final"):
                    fs, fc, fr = r["final"]
                    tgt = self._over.get((fs, f"{get_column_letter(fc)}{fr}"))
            self._fwd[key] = tgt
        return self._fwd[key]

    # ── 取值 ──
    def _cell(self, sheet: str, cell: str):
        key = (sheet, cell)
        if key in self._memo:
            return self._memo[key]
        if key in self._const or key in self._live or key in self._over:
            v = self._seeded_value(key)
            self._memo[key] = v
            return v
        if key in self._rc and self._rc[key] and self._rc[key][0] == "ok":
            self._note_rc(key)
            return self._rc[key][1]
        tgt = None
        raw = self._wb[sheet][cell].value
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            tgt = self._forward_target(sheet, cell)
        if tgt is not None:
            self._over[key] = tgt
            v = norm(_py(self._tdb.value(tgt)))
            self._memo[key] = v
            return v
        # 公式格：上游若有「文字資料庫現行值 ≠ v22.6」的格，照 v22.6 公式文字用現行上游值重算（不沿用舊值）
        f = self._graph.formula(sheet, cell)
        if f is not None and (self.force_recompute or self._graph.tainted(sheet, cell)):
            if key not in self._rc:
                self._rc[key] = None
                self._in_eval += 1
                try:
                    self._rc[key] = ("ok", norm(self._ev.evaluate(sheet, f)))
                except (Unsupported, XlError, RecursionError, ValueError, KeyError, TypeError) as e:
                    self._rc[key] = ("fail", norm(self._wb[sheet][cell].value))
                    self.stale_failures.append((f"{sheet}!{cell}", f"{type(e).__name__}: {e}"))
                finally:
                    self._in_eval -= 1
            st, v = self._rc[key]
            if st == "ok":
                self._note_rc(key)
            return v
        v = norm(raw)
        if key in self._text_over and f is None:
            r = self._text_over[key]
            if v != r["original_text"]:
                raise RuntimeError(f"文字更正表 {sheet}!{cell} 的原文與活頁簿不符：{v!r}")
            v = r["new_text"]
            self.text_overrides_applied.add(key)
            self._memo[key] = v
            return v
        if f is not None:
            self._cached_formula.add(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and not self._in_eval:
            self._fallback.add(key)      # 重算時為了算別格而讀的上游不算「頁面顯示的格」
        return v

    def _note_rc(self, key):
        self.recomputed.add(key)
        self._pg_rc.add(key)

    @property
    def page_recomputed(self) -> list:
        return sorted(self._pg_rc)

    def audit(self) -> list:
        """建置檢查（a）：頁面讀到的格若沿用 v22.6 存值，其公式上游不得含「文字資料庫現行值 ≠ v22.6」的格。
        受影響的格都已照公式重算；重算不了（求值器不支援）的列在 stale_failures。回傳違規清單（空＝通過）。"""
        bad = [(c, f"無法重算：{why}") for c, why in self.stale_failures]
        for (sh, c) in self._cached_formula:
            t = self._graph.tainted(sh, c)
            if t:
                bad.append((f"{sh}!{c}", f"沿用 v22.6 存值，但上游 {t} 已改值"))
        return bad

    def begin_page(self, page: str):
        self.page = page
        self._fallback: set = set()
        self._pg_rc: set = set()

    @property
    def fallback_cells(self) -> list:
        return sorted(self._fallback)

    def ported_cell_count(self) -> int:
        return len(self._memo)

    def get(self, sheet: str, ref: str):
        if ":" not in ref:
            return self._cell(sheet, ref)
        c1, r1, c2, r2 = range_boundaries(ref)
        return [[self._cell(sheet, f"{get_column_letter(c)}{r}") for c in range(c1, c2 + 1)] for r in range(r1, r2 + 1)]

    def row_values(self, sheet: str, row: int, max_col: int | None = None) -> list:
        mc = self._wb[sheet].max_column
        n = min(max_col, mc) if max_col else mc
        return [self._cell(sheet, f"{get_column_letter(c)}{row}") for c in range(1, n + 1)]
