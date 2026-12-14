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

import subprocess
import sys
from pathlib import Path

from .workbook import REPO_ROOT, Workbook, norm, parse_ref  # noqa: F401
from openpyxl.utils import get_column_letter, range_boundaries

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "tools"))
import textdb_snapshot as TS  # noqa: E402  # 沿用快照的判定規則與取值
import textdb_interface_map as TIM  # noqa: E402  # 列對照（rowmap）→ 格、Interface／L1 的轉接鏈解析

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
    def __init__(self, xlsx_path: str | Path | None = None, baseline: bool = False, label_date: str = ""):
        super().__init__(xlsx_path)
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
        self._fwd: dict = {}
        self._memo: dict = {}
        self.begin_page("")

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
        tgt = self._over.get(key)
        if tgt is None:
            raw = self._wb[sheet][cell].value
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                tgt = self._forward_target(sheet, cell)
        if tgt is not None:
            if key not in self._memo:
                self._memo[key] = norm(_py(self._tdb.value(tgt)))
            return self._memo[key]
        v = norm(self._wb[sheet][cell].value)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            self._fallback.add(key)
        return v

    def begin_page(self, page: str):
        self.page = page
        self._fallback: set = set()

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
