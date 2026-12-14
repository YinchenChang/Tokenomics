"""活頁簿公式的小型求值器與上游追蹤（網站轉接層用；唯讀、不新增任何參數）。

用途（2026-12-14 第三輪）：網站的數字大多直接取文字資料庫；少數格（L1 頁的比值、判讀、讀法欄，Checks 計數，Alloc 的區間時效旗標）
在 v22.6 活頁簿是「由別的格算出來」的公式，而它的上游已改值。這些格不能沿用 v22.6 的舊值，所以：
  1. Graph.tainted(頁, 格)：沿 v22.6 公式的引用往上游追，遇到「文字資料庫現行值 ≠ v22.6 值」的格就算受影響；
  2. Evaluator：照該格 v22.6 的公式文字，用現行上游值重新求值（引用經 getter 回到網站的取值函式，所以上游若也受影響會遞迴重算）。
支援的函式只有 v22.6 這些格實際用到的；遇到不認得的函式或語法就丟 Unsupported，由呼叫端列為「無法重算」（建置失敗）。
"""
from __future__ import annotations

import math
import re
from typing import Callable

from openpyxl.formula import Tokenizer
from openpyxl.utils import get_column_letter, range_boundaries


class Unsupported(Exception):
    pass


class XlError(Exception):
    """Excel 錯誤值（#DIV/0!、#VALUE! 等）；IFERROR 會接住。"""


class Rng:
    """二維區塊（列的列表）。"""

    def __init__(self, rows):
        self.rows = rows

    def flat(self):
        return [v for r in self.rows for v in r]

    @property
    def shape(self):
        return len(self.rows), (len(self.rows[0]) if self.rows else 0)


def _num(v):
    if isinstance(v, Rng):
        flat = v.flat()
        if len(flat) == 1:
            return _num(flat[0])
        raise Unsupported("陣列用於純量運算")
    if v is None or v == "":
        return 0.0
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(v)
    except (TypeError, ValueError):
        raise XlError("#VALUE!")


def _text(v):
    if isinstance(v, Rng):
        flat = v.flat()
        if len(flat) == 1:
            return _text(flat[0])
        raise Unsupported("陣列用於文字運算")
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        return repr(int(v)) if v == int(v) and abs(v) < 1e15 else repr(v)
    return str(v)


def _isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fmt_text(v, f: str) -> str:
    """TEXT(v, f)：只支援 0、0.0…、0%、0.0% 這幾種寫法（v22.6 用到的）。"""
    v = _num(v)
    m = re.fullmatch(r"0(?:\.(0+))?(%?)", f)
    if not m:
        raise Unsupported(f"TEXT 格式 {f!r}")
    d = len(m.group(1) or "")
    if m.group(2):
        v *= 100
    # Excel 四捨五入（遠離零）
    q = 10 ** d
    r = math.floor(abs(v) * q + 0.5 + 1e-12) / q
    s = f"{math.copysign(r, v):.{d}f}"
    return s + ("%" if m.group(2) else "")


def _cmp_key(v):
    # Excel 比較序：數字 < 文字 < 布林
    if isinstance(v, bool):
        return (2, v)
    if _isnum(v) or v is None:
        return (0, 0.0 if v is None else float(v))
    return (1, str(v).lower())


def _binop(op, a, b):
    if isinstance(a, Rng) or isinstance(b, Rng):
        # 陣列運算：逐元素
        ra = a if isinstance(a, Rng) else None
        rb = b if isinstance(b, Rng) else None
        base = ra or rb
        h, w = base.shape
        out = []
        for i in range(h):
            row = []
            for j in range(w):
                x = ra.rows[i][j] if ra else a
                y = rb.rows[i][j] if rb else b
                row.append(_binop(op, x, y))
            out.append(row)
        return Rng(out)
    if op == "&":
        return _text(a) + _text(b)
    if op in ("=", "<>", "<", ">", "<=", ">="):
        if _isnum(a) and _isnum(b):
            x, y = float(a), float(b)
            eq = abs(x - y) <= 1e-15 * max(abs(x), abs(y))   # 與試算表一致：容許約 15 位有效數字內的差
            lt = x < y and not eq
            gt = x > y and not eq
            return {"=": eq, "<>": not eq, "<": lt, ">": gt, "<=": lt or eq, ">=": gt or eq}[op]
        ka, kb = _cmp_key(a), _cmp_key(b)
        return {"=": ka == kb, "<>": ka != kb, "<": ka < kb, ">": ka > kb, "<=": ka <= kb, ">=": ka >= kb}[op]
    x, y = _num(a), _num(b)
    if op == "+":
        return x + y
    if op == "-":
        return x - y
    if op == "*":
        return x * y
    if op == "/":
        if y == 0:
            raise XlError("#DIV/0!")
        return x / y
    if op == "^":
        return x ** y
    raise Unsupported(op)


_PREC = {"=": 1, "<>": 1, "<": 1, ">": 1, "<=": 1, ">=": 1, "&": 2, "+": 3, "-": 3, "*": 4, "/": 4, "^": 5}


class Evaluator:
    """cell(sheet, addr)→值；name(名稱)→(頁, 範圍文字) 或 None；rng(sheet, c1, r1, c2, r2)→Rng（預設由 cell 組）。"""

    def __init__(self, cell: Callable, names: dict, formula: Callable):
        self.cell = cell
        self.names = names          # 大寫名稱 → attr_text
        self.formula = formula      # (頁, 格) → 公式文字（含 =）或 None

    # ── 取範圍 ──
    def _area(self, sheet, text):
        t = text.replace("$", "")
        if "!" in t:
            sh, r = t.rsplit("!", 1)
            sh = sh.strip("'").replace("''", "'")
        else:
            sh, r = sheet, t
        if r.upper() in self.names and "!" not in t:
            return self._area(sheet, self.names[r.upper()])
        c1, r1, c2, r2 = range_boundaries(r)
        return sh, c1, r1, c2, r2

    def ref_value(self, sheet, text):
        sh, c1, r1, c2, r2 = self._area(sheet, text)
        if (c1, r1) == (c2, r2):
            return self.cell(sh, f"{get_column_letter(c1)}{r1}")
        return Rng([[self.cell(sh, f"{get_column_letter(c)}{r}") for c in range(c1, c2 + 1)] for r in range(r1, r2 + 1)])

    # ── 解析 ──
    def evaluate(self, sheet, formula: str):
        toks = [t for t in Tokenizer(formula).items if t.type != "WHITE-SPACE"]
        save = (getattr(self, "_t", None), getattr(self, "_i", 0), getattr(self, "_sheet", None))   # 可重入：引用會遞迴重算別格
        self._t, self._i, self._sheet = toks, 0, sheet
        try:
            v = self._expr(0)
            if self._i != len(toks):
                raise Unsupported("公式沒有讀完")
        finally:
            self._t, self._i, self._sheet = save
        if isinstance(v, Rng):
            v = v.rows[0][0]
        return v

    def _peek(self):
        return self._t[self._i] if self._i < len(self._t) else None

    def _expr(self, minp):
        left = self._unary()
        while True:
            t = self._peek()
            if t is None or t.type != "OPERATOR-INFIX":
                return left
            p = _PREC.get(t.value)
            if p is None:
                raise Unsupported(f"運算子 {t.value}")
            if p < minp:
                return left
            self._i += 1
            right = self._expr(p + 1)
            left = _binop(t.value, left, right)

    def _unary(self):
        t = self._peek()
        if t is not None and t.type == "OPERATOR-PREFIX":
            self._i += 1
            v = self._unary()
            return _binop("*", v, -1.0) if t.value == "-" else v
        v = self._primary()
        t = self._peek()
        while t is not None and t.type == "OPERATOR-POSTFIX":
            self._i += 1
            v = _binop("/", v, 100.0)
            t = self._peek()
        return v

    def _primary(self):
        t = self._peek()
        if t is None:
            raise Unsupported("公式不完整")
        self._i += 1
        if t.type == "OPERAND":
            if t.subtype == "NUMBER":
                return float(t.value)
            if t.subtype == "TEXT":
                return t.value[1:-1].replace('""', '"')
            if t.subtype == "LOGICAL":
                return t.value.upper() == "TRUE"
            if t.subtype == "RANGE":
                return self.ref_value(self._sheet, t.value)
            raise Unsupported(f"運算元 {t.subtype}")
        if t.type == "PAREN" and t.subtype == "OPEN":
            v = self._expr(0)
            c = self._peek()
            if c is None or c.type != "PAREN":
                raise Unsupported("括號不成對")
            self._i += 1
            return v
        if t.type == "FUNC" and t.subtype == "OPEN":
            name = t.value[:-1].upper()
            return self._call(name)
        raise Unsupported(f"記號 {t.type}/{t.value}")

    def _args(self, lazy_first=False):
        """讀到對應的 ) 為止，回傳各引數的（惰性）起訖位置，以便 IF／IFERROR 只算需要的分支。"""
        args, depth, start = [], 0, self._i
        i = self._i
        toks = self._t
        cur = i
        while i < len(toks):
            t = toks[i]
            if t.type in ("FUNC", "PAREN") and t.subtype == "OPEN":
                depth += 1
            elif t.type in ("FUNC", "PAREN") and t.subtype == "CLOSE":
                if depth == 0:
                    args.append((cur, i))
                    self._i = i + 1
                    return args
                depth -= 1
            elif t.type == "SEP" and t.subtype == "ARG" and depth == 0:
                args.append((cur, i))
                cur = i + 1
            i += 1
        raise Unsupported("函式括號不成對")

    def _eval_span(self, span):
        a, b = span
        if a == b:
            return None            # 空引數
        save_t, save_i = self._t, self._i
        self._t, self._i = save_t[a:b], 0
        try:
            v = self._expr(0)
            if self._i != len(self._t):
                raise Unsupported("引數沒有讀完")
        finally:
            self._t, self._i = save_t, save_i
        return v

    def _call(self, name):
        spans = self._args()
        ev = lambda k: self._eval_span(spans[k])        # noqa: E731
        n = len(spans)
        if name == "IF":
            c = ev(0)
            if isinstance(c, Rng):
                c = c.flat()[0]
            cond = bool(c) if not isinstance(c, str) else (_ for _ in ()).throw(XlError("#VALUE!"))
            if cond:
                return ev(1) if n > 1 else True
            return ev(2) if n > 2 else False
        if name == "IFERROR":
            try:
                v = ev(0)
                if isinstance(v, str) and v.startswith("#"):
                    raise XlError(v)
                return v
            except XlError:
                return ev(1)
        if name in ("AND", "OR"):
            vals = []
            for k in range(n):
                v = ev(k)
                vals += [x for x in (v.flat() if isinstance(v, Rng) else [v]) if x is not None and x != ""]
            vals = [bool(_num(x)) if not isinstance(x, bool) else x for x in vals]
            return all(vals) if name == "AND" else any(vals)
        if name == "NOT":
            return not bool(ev(0))
        if name in ("TRUE", "FALSE"):
            return name == "TRUE"
        args = [ev(k) for k in range(n)]
        if name == "LN":
            x = _num(args[0])
            if x <= 0:
                raise XlError("#NUM!")
            return math.log(x)
        if name == "AVERAGE":
            vals = [float(x) for a in args for x in (a.flat() if isinstance(a, Rng) else [a]) if _isnum(x)]
            if not vals:
                raise XlError("#DIV/0!")
            return sum(vals) / len(vals)
        if name == "ISNUMBER":
            if isinstance(args[0], Rng):
                return Rng([[_isnum(x) for x in r] for r in args[0].rows])
            return _isnum(args[0])
        if name == "ABS":
            if isinstance(args[0], Rng):
                return Rng([[abs(_num(x)) for x in r] for r in args[0].rows])
            return abs(_num(args[0]))
        if name == "TEXT":
            return _fmt_text(args[0], _text(args[1]))
        if name == "INDEX":
            r = args[0]
            if not isinstance(r, Rng):
                r = Rng([[r]])
            h, w = r.shape
            i = int(_num(args[1])) if n > 1 and args[1] is not None else 0
            j = int(_num(args[2])) if n > 2 and args[2] is not None else 0
            if n == 2 and h == 1:
                i, j = 1, i
            elif n == 2 and w == 1:
                j = 1
            if not (1 <= i <= h and 1 <= j <= w):
                raise XlError("#REF!")
            return r.rows[i - 1][j - 1]
        if name == "SUM":
            s = 0.0
            for a in args:
                s += sum(float(x) for x in (a.flat() if isinstance(a, Rng) else [a]) if _isnum(x))
            return s
        if name == "COUNT":
            return float(sum(1 for a in args for x in (a.flat() if isinstance(a, Rng) else [a]) if _isnum(x)))
        if name in ("MAX", "MIN"):
            vals = [float(x) for a in args for x in (a.flat() if isinstance(a, Rng) else [a]) if _isnum(x)]
            return (max(vals) if name == "MAX" else min(vals)) if vals else 0.0
        if name == "COUNTIF":
            rng, crit = args
            vals = rng.flat() if isinstance(rng, Rng) else [rng]
            return float(sum(1 for x in vals if _countif_match(x, crit)))
        if name == "SUMPRODUCT":
            arrs = [a if isinstance(a, Rng) else Rng([[a]]) for a in args]
            h, w = arrs[0].shape
            s = 0.0
            for i in range(h):
                for j in range(w):
                    p = 1.0
                    for a in arrs:
                        x = a.rows[i][j]
                        p *= (1.0 if x is True else 0.0 if x is False else float(x) if _isnum(x) else 0.0)
                    s += p
            return s
        if name == "ROUND":
            d = int(_num(args[1]))
            v = _num(args[0])
            q = 10 ** d
            return math.copysign(math.floor(abs(v) * q + 0.5) / q, v)
        raise Unsupported(f"函式 {name}")


def _countif_match(x, crit):
    if isinstance(crit, str):
        m = re.fullmatch(r"(<=|>=|<>|<|>|=)?(.*)", crit)
        op, rest = m.group(1) or "=", m.group(2)
        try:
            val = float(rest)
            return _isnum(x) and _binop(op, float(x), val)
        except ValueError:
            return isinstance(x, str) and _binop(op, x, rest) if op in ("=", "<>") else False
    if _isnum(crit):
        return _isnum(x) and float(x) == float(crit)
    return False


# ─────────────────────────── 上游追蹤 ───────────────────────────
class Graph:
    """v22.6 公式的引用圖：某格（公式格）的上游若含「changed」格，就算 tainted。"""

    BIG = 20000

    def __init__(self, wf, names: dict, changed: Callable[[str, str], bool], overlay: Callable[[str, str], bool]):
        self.wf, self.names, self.changed, self.overlay = wf, names, changed, overlay
        self._prec: dict = {}
        self._memo: dict = {}

    def _expand(self, sheet, ref):
        ref = ref.replace("$", "")
        if "!" in ref:
            sh, r = ref.rsplit("!", 1)
            sh = sh.strip("'").replace("''", "'")
        else:
            sh, r = sheet, ref
        if sh not in self.wf.sheetnames:
            return []
        try:
            c1, r1, c2, r2 = range_boundaries(r)
        except Exception:
            return []
        ws = self.wf[sh]
        c1, r1 = c1 or 1, r1 or 1
        c2, r2 = c2 or ws.max_column, r2 or ws.max_row
        if (c2 - c1 + 1) * (r2 - r1 + 1) > self.BIG:
            return []
        return [(sh, f"{get_column_letter(c)}{r}") for c in range(c1, c2 + 1) for r in range(r1, r2 + 1)]

    def formula(self, sheet, cell):
        v = self.wf[sheet][cell].value
        return v if isinstance(v, str) and v.startswith("=") else None

    def precedents(self, sheet, cell):
        k = (sheet, cell)
        if k not in self._prec:
            f = self.formula(sheet, cell)
            out = []
            if f:
                try:
                    toks = Tokenizer(f).items
                except Exception:
                    toks = []
                for t in toks:
                    if t.type == "OPERAND" and t.subtype == "RANGE":
                        val = t.value
                        if val.upper() in self.names:
                            for part in self.names[val.upper()].split(","):
                                out += self._expand(sheet, part)
                        else:
                            out += self._expand(sheet, val)
            self._prec[k] = out
        return self._prec[k]

    def tainted(self, sheet, cell):
        """回傳第一個找到的 changed 上游格 'Sheet!A1'，沒有則 None。迭代式（避免遞迴過深）。"""
        root = (sheet, cell)
        if root in self._memo:
            return self._memo[root]
        stack = [(root, iter(self.precedents(*root)))]
        self._memo[root] = None            # 進行中視為乾淨（循環參照不會在 v22.6 出現）
        path = [root]
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                stack.pop()
                path.pop()
                continue
            if nxt in self._memo:
                r = self._memo[nxt]
            elif self.overlay(*nxt):
                r = f"{nxt[0]}!{nxt[1]}" if self.changed(*nxt) else None
                self._memo[nxt] = r
            else:
                self._memo[nxt] = None
                stack.append((nxt, iter(self.precedents(*nxt))))
                path.append(nxt)
                continue
            if r:
                # 整條路徑上的格都受影響
                for p in path:
                    self._memo[p] = r
                return self._memo[root]
        return None
