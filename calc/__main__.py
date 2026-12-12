"""命令列：python -m calc build|check|cases <模組> [--strict] [--inputs 資料夾]"""
import argparse
import sys
import time

from .expr import CalcError
from .model import load


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m calc")
    ap.add_argument("command", choices=["build", "check", "cases"])
    ap.add_argument("module")
    ap.add_argument("--root", default=None, help="repo 根目錄（預設為 calc/ 的上一層）")
    ap.add_argument("--inputs", default=None, help="輸入資料夾（預設 data/inputs；規格 v0.3 第 6 節）")
    ap.add_argument("--strict", action="store_true", help="警告也視為錯誤")
    a = ap.parse_args(argv)
    t0 = time.time()
    try:
        m = load(a.module, a.root, a.inputs)
        m.compute()
    except CalcError as e:
        print(f"錯誤：\n{e}", file=sys.stderr)
        return 1
    for w in m.warnings:
        print(f"警告：{w}", file=sys.stderr)
    if a.command == "build":
        path = m.write_results()
        n = sum(len(v) for k, v in m.values.items() if k in m.formulas)
        print(f"已寫入 {path}：{len(m.formulas)} 個算式、{n} 格；"
              f"輸入 {len(m.inputs)} 個名稱；警告 {len(m.warnings)}；{time.time() - t0:.2f} 秒")
    elif a.command == "cases":
        path, notes = m.write_cases()
        for x in notes:
            print(f"注意：{x}", file=sys.stderr)
        print(f"已寫入 {path}：情境 low／base／high；情境輸入 {len(m.case_table())} 個名稱")
    else:
        print(f"檢查完成：算式 {len(m.formulas)}、輸入 {len(m.inputs)}、警告 {len(m.warnings)}")
    if a.strict and m.warnings:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
