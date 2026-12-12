"""把活頁簿公式文字翻成文字資料庫算式（段 2A 搬家用；只支援 Tech_Registry、Calib、Har_In 用到的寫法）。

用法（程式內）：
    tr = Translator(resolve_ref, resolve_name, resolve_index)
    expr = tr.translate("=MAX(1,CEILING(C34*C29/(Serving!$C$10*C48),1))", ctx)

- resolve_ref(sheet, col, row, abs_col, abs_row, ctx) → 算式文字（名稱或 模組.名稱[維度=鍵]）
- resolve_name(defined_name, ctx) → 算式文字（SRC_ 運算元或具名範圍指向的格）
- resolve_index(range_tokens, index_expr_text, ctx) → 算式文字（INDEX 依數值查表 → 巢狀 where）

不支援的函式（EXP、LN、SUMPRODUCT、TEXT…）丟出 Untranslatable，由呼叫端決定留在橋接表或列為未搬。
本檔不含任何參數值。
"""
import re


class Untranslatable(Exception):
    pass


_TOK = re.compile(r"""
    (?P<ws>\s+)
  | (?P<str>"[^"]*")
  | (?P<ref>(?:'?[A-Za-z_][A-Za-z0-9_]*'?!)?\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?(?![A-Za-z0-9_(]))
  | (?P<num>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
  | (?P<name>[A-Za-z_][A-Za-z0-9_.]*)
  | (?P<op><>|<=|>=|[-+*/^&(),<>=:])
""", re.VERBOSE)
REF_PART = re.compile(r"^(?:'?([A-Za-z_][A-Za-z0-9_]*)'?!)?(\$?)([A-Z]{1,3})(\$?)(\d+)$")

# 運算子優先序（數字大者先算）：比較 1、串接 2、加減 3、乘除 4、次方 6；一元負號 5
PREC = {"=": 1, "<>": 1, "<": 1, "<=": 1, ">": 1, ">=": 1, "&": 2, "+": 3, "-": 3, "*": 4, "/": 4, "^": 6}
OUT_OP = {"=": "==", "<>": "!="}


def tokenize(text):
    pos, out = 0, []
    while pos < len(text):
        m = _TOK.match(text, pos)
        if not m:
            raise Untranslatable(f"無法辨識 {text[pos:pos + 10]!r}")
        if m.lastgroup != "ws":
            out.append((m.lastgroup, m.group()))
        pos = m.end()
    out.append(("end", ""))
    return out


def split_ref(tok):
    """'Spec_Rack!$C$35:$G$35' → (sheet, [(abs_c, col, abs_r, row), ...])"""
    sheet = None
    if "!" in tok:
        sheet, tok = tok.split("!")
        sheet = sheet.strip("'")
    parts = []
    for p in tok.split(":"):
        m = REF_PART.match(p)
        parts.append((bool(m.group(2)), m.group(3), bool(m.group(4)), int(m.group(5))))
    return sheet, parts


class _P:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i]

    def take(self, val=None):
        tok = self.t[self.i]
        if val is not None and tok[1] != val:
            raise Untranslatable(f"預期 {val}，看到 {tok[1]}")
        self.i += 1
        return tok

    def expr(self, minp=1):
        left = self.unary()
        while True:
            k, v = self.peek()
            if k == "op" and v in PREC and PREC[v] >= minp:
                self.i += 1
                nxt = PREC[v] + (0 if v == "^" else 1)
                right = self.expr(nxt)
                left = ("bin", v, left, right)
            else:
                return left

    def unary(self):
        k, v = self.peek()
        if k == "op" and v == "-":
            self.i += 1
            return ("neg", self.unary())
        if k == "op" and v == "+":
            self.i += 1
            return self.unary()
        return self.atom()

    def atom(self):
        k, v = self.take()
        if k == "num":
            return ("num", v)
        if k == "str":
            return ("str", v)
        if k == "ref":
            return ("ref", v)
        if k == "op" and v == "(":
            e = self.expr()
            self.take(")")
            return ("paren", e)
        if k == "name":
            if self.peek() == ("op", "("):
                self.i += 1
                args = []
                if self.peek() != ("op", ")"):
                    args.append(self.expr())
                    while self.peek() == ("op", ","):
                        self.i += 1
                        args.append(self.expr())
                self.take(")")
                return ("call", v.upper(), args)
            return ("name", v)
        raise Untranslatable(f"語法：{v!r}")


def parse(formula):
    p = _P(tokenize(formula.lstrip("=")))
    e = p.expr()
    if p.peek()[0] != "end":
        raise Untranslatable(f"多餘的 {p.peek()[1]!r}")
    return e


class Translator:
    def __init__(self, resolve_ref, resolve_name, resolve_index):
        self.rr, self.rn, self.ri = resolve_ref, resolve_name, resolve_index

    def translate(self, formula, ctx):
        return self.emit(parse(formula), ctx)[0]

    # 回傳 (文字, 優先序)；原子為 9
    def emit(self, n, ctx):
        t = n[0]
        if t == "num":
            return n[1], 9
        if t == "str":
            return n[1], 9
        if t == "paren":
            return self.emit(n[1], ctx)
        if t == "ref":
            sheet, parts = split_ref(n[1])
            if len(parts) != 1:
                raise Untranslatable(f"範圍 {n[1]} 只能出現在 INDEX 內")
            ac, c, ar, r = parts[0]
            return self.rr(sheet or ctx["sheet"], c, r, ac, ar, ctx), 9
        if t == "name":
            return self.rn(n[1], ctx), 9
        if t == "neg":
            s, p = self.emit(n[1], ctx)
            return "-" + (s if p == 9 else f"({s})"), 5
        if t == "bin":
            op = n[1]
            a, pa = self.emit(n[2], ctx)
            b, pb = self.emit(n[3], ctx)
            if op == "&":
                return f"concat({a}, {b})", 9
            p = PREC[op]
            if op == "^":
                a = a if pa == 9 else f"({a})"
                b = b if pb == 9 else f"({b})"
            else:
                if pa < p:
                    a = f"({a})"
                if pb < p or (pb == p and op in ("-", "/")) or (p == 1 and pb == 1):
                    b = f"({b})"
            return f"{a} {OUT_OP.get(op, op)} {b}", p
        if t == "call":
            return self.call(n[1], n[2], ctx), 9
        raise Untranslatable(str(t))

    def call(self, f, args, ctx):
        e = lambda a: self.emit(a, ctx)[0]  # noqa: E731
        if f == "IF":
            if len(args) != 3:
                raise Untranslatable("IF 需要三個參數")
            return f"where({e(args[0])}, {e(args[1])}, {e(args[2])})"
        if f in ("MAX", "MIN", "SQRT", "AND", "OR"):
            return f"{f.lower()}({', '.join(e(a) for a in args)})"
        if f == "ISNUMBER":
            return f"isnum({e(args[0])})"
        if f == "CEILING":
            if len(args) != 2 or args[1] != ("num", "1"):
                raise Untranslatable("CEILING 只支援基數 1")
            return f"ceil({e(args[0])})"
        if f == "CHOOSE":
            idx, opts = args[0], args[1:]
            ix = e(idx)
            s = e(opts[-1])
            for k in range(len(opts) - 1, 0, -1):
                s = f"where({ix} == {k}, {e(opts[k - 1])}, {s})"
            return s
        if f == "INDEX":
            if args[0][0] == "name":
                rng = ("name", args[0][1])
            elif args[0][0] == "ref":
                rng = ("ref", args[0][1])
            else:
                raise Untranslatable("INDEX 第一個參數須為範圍")
            if len(args) == 2:
                ixn = args[1]
            elif len(args) == 3 and args[1] == ("num", "1"):
                ixn = args[2]
            else:
                raise Untranslatable("INDEX 只支援單列範圍")
            return self.ri(rng, ixn, lambda a: e(a), ctx)
        raise Untranslatable(f"計算器沒有對應的函式 {f}()")
