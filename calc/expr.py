"""算式解析與求值（文字資料庫規格 v0.1 第 4 節）。

只支援規格明列的語法：數字、字串、名稱、名稱[維度=鍵]、
+ - * / ^、比較（== != < <= > >=）、括號，以及 FUNCS 列出的函式。
不使用 Python eval。
"""
import itertools
import math
import re


class CalcError(Exception):
    """計算器錯誤；訊息須指出檔案與列號。"""


# ---------------------------------------------------------------- tokenizer
_TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<num>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
  | (?P<str>"[^"]*")
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)
  | (?P<op>==|!=|<=|>=|[-+*/^(),<>\[\]=])
""", re.VERBOSE)


def tokenize(text):
    pos, out = 0, []
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m:
            raise CalcError(f"無法辨識的字元 {text[pos]!r}（位置 {pos}）")
        kind = m.lastgroup
        if kind != "ws":
            out.append((kind, m.group(kind)))
        pos = m.end()
    out.append(("end", None))
    return out


# ---------------------------------------------------------------- AST nodes
# ('num', float) ('str', s) ('ref', name, {dim: key}) ('dim', dim)
# ('neg', a) ('bin', op, a, b) ('call', fname, [args])

FUNCS = {
    # 名稱: (最少參數數, 最多參數數；None＝不限)
    "min": (1, None), "max": (1, None), "where": (3, 3),
    "ceil": (1, 1), "floor": (1, 1), "sqrt": (1, 1), "abs": (1, 1),
    "isnum": (1, 1), "concat": (1, None),
    "and": (1, None), "or": (1, None), "not": (1, 1),
    "sum_over": (2, None),  # sum_over(x, 維度1[, 維度2…])：沿列出的維度加總（規格 v0.2 第 4.3 節）
    # 規格 v0.4 第 4.3 節：自然對數、指數；沿維度取最小、最大、連乘（參數與檢查比照 sum_over）
    "ln": (1, 1), "exp": (1, 1),
    "min_over": (2, None), "max_over": (2, None), "prod_over": (2, None),
}

# 沿維度彙總的函式（第 1 個參數是被彙總的算式，第 2 個起是維度名稱）
OVER_FUNCS = ("sum_over", "min_over", "max_over", "prod_over")

_CMP = ("==", "!=", "<", "<=", ">", ">=")


class _Parser:
    def __init__(self, text, dim_names):
        self.toks = tokenize(text)
        self.i = 0
        self.dim_names = dim_names

    def peek(self):
        return self.toks[self.i]

    def take(self, kind=None, val=None):
        tok = self.toks[self.i]
        if (kind and tok[0] != kind) or (val and tok[1] != val):
            raise CalcError(f"語法錯誤：預期 {val or kind}，看到 {tok[1]!r}")
        self.i += 1
        return tok

    def parse(self):
        node = self.comparison()
        if self.peek()[0] != "end":
            raise CalcError(f"語法錯誤：多餘的 {self.peek()[1]!r}")
        return node

    def comparison(self):
        left = self.additive()
        tok = self.peek()
        if tok[0] == "op" and tok[1] in _CMP:
            self.i += 1
            right = self.additive()
            left = ("bin", tok[1], left, right)
            nxt = self.peek()
            if nxt[0] == "op" and nxt[1] in _CMP:
                raise CalcError("比較運算不可連寫（請用 and(...)）")
        return left

    def additive(self):
        left = self.term()
        while self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            left = ("bin", op, left, self.term())
        return left

    def term(self):
        left = self.unary()
        while self.peek()[0] == "op" and self.peek()[1] in ("*", "/"):
            op = self.take()[1]
            left = ("bin", op, left, self.unary())
        return left

    def unary(self):
        tok = self.peek()
        if tok[0] == "op" and tok[1] in ("-", "+"):
            self.i += 1
            inner = self.unary()
            return ("neg", inner) if tok[1] == "-" else inner
        return self.power()

    def power(self):
        base = self.atom()
        if self.peek()[0] == "op" and self.peek()[1] == "^":
            self.i += 1
            return ("bin", "^", base, self.unary())  # 右結合
        return base

    def atom(self):
        kind, val = self.peek()
        if kind == "num":
            self.i += 1
            return ("num", float(val))
        if kind == "str":
            self.i += 1
            return ("str", val[1:-1])
        if kind == "op" and val == "(":
            self.i += 1
            node = self.comparison()
            self.take("op", ")")
            return node
        if kind == "name":
            self.i += 1
            if "." in val:  # 跨模組引用 模組.名稱（規格 v0.2 第 7.4 節）
                mod, _, base = val.partition(".")
                if self.peek() == ("op", "("):
                    raise CalcError(f"{val}( ：函式名稱不可帶模組前綴")
                if re.match(r"^\$?[A-Za-z]{1,3}\$?\d+$", base):
                    raise CalcError(f"{val} 看起來像儲存格位址；算式只能用名稱")
            if "." not in val and self.peek() == ("op", "("):
                if val not in FUNCS:
                    raise CalcError(f"未列於規格的函式 {val}()")
                self.i += 1
                args = []
                if self.peek() != ("op", ")"):
                    args.append(self.comparison())
                    while self.peek() == ("op", ","):
                        self.i += 1
                        args.append(self.comparison())
                self.take("op", ")")
                lo, hi = FUNCS[val]
                if len(args) < lo or (hi is not None and len(args) > hi):
                    raise CalcError(f"函式 {val}() 參數數目不對：{len(args)}")
                if val in OVER_FUNCS:
                    names = [a[1] for a in args[1:] if a[0] == "dim"]
                    if len(names) != len(args) - 1:
                        raise CalcError(f"{val}(x, 維度…)：第 2 個起的參數必須是維度名稱")
                    if len(set(names)) != len(names):
                        raise CalcError(f"{val}：同一維度列了兩次")
                return ("call", val, args)
            if "." not in val and val in self.dim_names:
                return ("dim", val)
            if re.match(r"^\$?[A-Za-z]{1,3}\$?\d+$", val):
                raise CalcError(f"{val} 看起來像儲存格位址；算式只能用名稱")
            sel = {}
            if self.peek() == ("op", "["):
                self.i += 1
                while True:
                    d = self.take("name")[1]
                    self.take("op", "=")
                    k = self.take("name")[1]
                    if d in sel:
                        raise CalcError(f"{val}[...] 重複指定維度 {d}")
                    sel[d] = k
                    if self.peek() == ("op", ","):
                        self.i += 1
                        continue
                    break
                self.take("op", "]")
            return ("ref", val, sel)
        raise CalcError(f"語法錯誤：看到 {val!r}")


def parse(text, dim_names=()):
    return _Parser(text, set(dim_names)).parse()


def refs(node, out=None):
    """回傳 AST 內所有 ('ref', name, sel) 節點。"""
    if out is None:
        out = []
    t = node[0]
    if t == "ref":
        out.append(node)
    elif t == "neg":
        refs(node[1], out)
    elif t == "bin":
        refs(node[2], out)
        refs(node[3], out)
    elif t == "call":
        for a in node[2]:
            refs(a, out)
    return out


def required_dims(node, ref_dims, maps_to=None):
    """算式需要本格提供的維度（廣播檢查用）。ref_dims(name, sel) → 該引用未被指定掉的維度集合。
    sum_over／min_over／max_over／prod_over(x, d…) 內的 d 由函式自己走訪，不需要外層提供；d 必須是 x 需要的維度，否則報錯。
    maps_to＝{維度: 可對應到的維度集合}（dims.csv map 欄）；被加總維度可對應到的維度也一併由函式提供。"""
    maps_to = maps_to or {}
    t = node[0]
    if t == "ref":
        return set(ref_dims(node[1], node[2]))
    if t == "dim":
        return {node[1]}
    if t == "neg":
        return required_dims(node[1], ref_dims, maps_to)
    if t == "bin":
        return required_dims(node[2], ref_dims, maps_to) | required_dims(node[3], ref_dims, maps_to)
    if t == "call":
        if node[1] in OVER_FUNCS:
            inner = required_dims(node[2][0], ref_dims, maps_to)
            summed = [a[1] for a in node[2][1:]]
            missing = [d for d in summed if d not in inner]
            if missing:
                word = "加總" if node[1] == "sum_over" else "彙總"
                raise CalcError(f"{node[1]}：被{word}的維度 {missing} 不在 x 的維度 {sorted(inner)} 內")
            covered = set(summed)
            for d in summed:
                covered |= set(maps_to.get(d, ()))
            return {d for d in inner if d not in covered}
        out = set()
        for a in node[2]:
            out |= required_dims(a, ref_dims, maps_to)
        return out
    return set()


def dims_used(node, out=None):
    if out is None:
        out = set()
    t = node[0]
    if t == "dim":
        out.add(node[1])
    elif t == "neg":
        dims_used(node[1], out)
    elif t == "bin":
        dims_used(node[2], out)
        dims_used(node[3], out)
    elif t == "call":
        for a in node[2]:
            dims_used(a, out)
    return out


# ---------------------------------------------------------------- evaluator
def _isnum(v):
    return isinstance(v, float) and not isinstance(v, bool)


def _num(v, what):
    if not _isnum(v):
        raise CalcError(f"{what} 需要數值，得到 {v!r}")
    return v


def _extend(coords, extra):
    if hasattr(coords, "extended"):
        return coords.extended(extra)
    d = dict(coords)
    d.update(extra)
    return d


def evaluate(node, lookup, coords, dim_keys=None):
    """lookup(name, sel, coords) → 值；coords 為本格的 {維度: 鍵}；dim_keys＝{維度: [鍵…]}（sum_over 用）。"""
    t = node[0]
    if t == "num":
        return node[1]
    if t == "str":
        return node[1]
    if t == "dim":
        return coords[node[1]]
    if t == "ref":
        return lookup(node[1], node[2], coords)
    if t == "neg":
        return -_num(evaluate(node[1], lookup, coords, dim_keys), "負號")
    if t == "bin":
        op = node[1]
        a = evaluate(node[2], lookup, coords, dim_keys)
        b = evaluate(node[3], lookup, coords, dim_keys)
        if op in ("==", "!="):
            if isinstance(a, bool) or isinstance(b, bool):
                raise CalcError("真假值不可再比較")
            same = (a == b) if type(a) is type(b) else False
            return same if op == "==" else not same
        if op in _CMP:
            if type(a) is not type(b) or isinstance(a, bool):
                raise CalcError(f"比較 {op} 兩側型別不同：{a!r}、{b!r}")
            return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
        a = _num(a, op)
        b = _num(b, op)
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                raise CalcError("除以 0")
            return a / b
        if op == "^":
            try:
                r = a ** b
            except (OverflowError, ZeroDivisionError) as e:
                raise CalcError(f"次方無法計算：{e}")
            if isinstance(r, complex):
                raise CalcError("負數的非整數次方")
            return float(r)
    if t == "call":
        f, args = node[1], node[2]
        if f == "where":
            c = evaluate(args[0], lookup, coords, dim_keys)
            if not isinstance(c, bool):
                raise CalcError(f"where 的條件需要真假值，得到 {c!r}")
            return evaluate(args[1] if c else args[2], lookup, coords, dim_keys)
        if f == "and":
            for a in args:
                v = evaluate(a, lookup, coords, dim_keys)
                if not isinstance(v, bool):
                    raise CalcError("and 需要真假值")
                if not v:
                    return False
            return True
        if f == "or":
            for a in args:
                v = evaluate(a, lookup, coords, dim_keys)
                if not isinstance(v, bool):
                    raise CalcError("or 需要真假值")
                if v:
                    return True
            return False
        if f in OVER_FUNCS:
            if dim_keys is None:
                raise CalcError(f"{f} 需要維度表")
            dims = [a[1] for a in args[1:]]
            word = "被加總值" if f == "sum_over" else "被彙總值"
            acc = None
            for combo in itertools.product(*[dim_keys[d] for d in dims]):
                extra = dict(zip(dims, combo))
                v = evaluate(args[0], lookup, _extend(coords, extra), dim_keys)
                if not _isnum(v):
                    where = ", ".join(f"{d}={k}" for d, k in extra.items())
                    raise CalcError(f"{f} 的{word}在 [{where}] 不是數值：{v!r}")
                if f == "sum_over":
                    acc = (0.0 if acc is None else acc) + v
                elif f == "prod_over":
                    acc = (1.0 if acc is None else acc) * v
                elif f == "min_over":
                    acc = v if acc is None else min(acc, v)
                else:
                    acc = v if acc is None else max(acc, v)
            if acc is None:
                raise CalcError(f"{f}：維度 {dims} 沒有任何鍵")
            return acc
        vals = [evaluate(a, lookup, coords, dim_keys) for a in args]
        if f == "not":
            if not isinstance(vals[0], bool):
                raise CalcError("not 需要真假值")
            return not vals[0]
        if f == "isnum":
            return _isnum(vals[0])
        if f == "concat":
            return "".join(v if isinstance(v, str) else _fmt(v) for v in vals)
        nums = [_num(v, f) for v in vals]
        if f == "min":
            return min(nums)
        if f == "max":
            return max(nums)
        if f == "ceil":
            return float(math.ceil(nums[0]))
        if f == "floor":
            return float(math.floor(nums[0]))
        if f == "abs":
            return abs(nums[0])
        if f == "sqrt":
            if nums[0] < 0:
                raise CalcError("sqrt 負數")
            return math.sqrt(nums[0])
        if f == "ln":
            if nums[0] <= 0:
                raise CalcError("ln 的引數須大於 0")
            return math.log(nums[0])
        if f == "exp":
            try:
                return math.exp(nums[0])
            except OverflowError:
                raise CalcError("exp 溢位")
    raise CalcError(f"未知節點 {t}")


def _fmt(v):
    if isinstance(v, bool):
        raise CalcError("concat 不接受真假值")
    return repr(v)


def to_text(node):
    """把 AST 轉回算式文字（HTML 用）。"""
    t = node[0]
    if t == "num":
        v = node[1]
        return repr(int(v)) if v.is_integer() and abs(v) < 1e16 else repr(v)
    if t == "str":
        return f'"{node[1]}"'
    if t == "dim":
        return node[1]
    if t == "ref":
        if node[2]:
            return node[1] + "[" + ", ".join(f"{d}={k}" for d, k in node[2].items()) + "]"
        return node[1]
    if t == "neg":
        return "-" + to_text(node[1])
    if t == "bin":
        return f"({to_text(node[2])} {node[1]} {to_text(node[3])})"
    if t == "call":
        return node[1] + "(" + ", ".join(to_text(a) for a in node[2]) + ")"
    return "?"
