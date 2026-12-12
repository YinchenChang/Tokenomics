"""強化學習算力頁：tools/rl_page_v2_extra.py、tools/rl_report_html.py（2026-12-12 改值後產生 v3；v1、v2 在 _舊版/）、tools/rl_html_check.py。"""
import ast
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAGE = os.path.join(REPO, "docs", "reports", "20261212_強化學習算力_rollout對trainer_v3.html")


def test_extra_results_up_to_date(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import rl_page_v2_extra as t
    monkeypatch.setattr(t, "OUT", str(tmp_path))
    t.main()
    a = open(os.path.join(REPO, "data", "results", "rl_page_v2_extra.csv"), encoding="utf-8").read()
    b = open(os.path.join(tmp_path, "rl_page_v2_extra.csv"), encoding="utf-8").read()
    assert a == b


def test_extra_tool_has_no_numbers():
    tree = ast.parse(open(os.path.join(REPO, "tools", "rl_page_v2_extra.py"), encoding="utf-8").read())
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.Constant) and isinstance(node.value, float)), node.lineno


def test_page_reproducible(tmp_path):
    before = open(PAGE, encoding="utf-8").read()
    try:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "rl_report_html.py")], check=True, cwd=REPO, capture_output=True)
        assert open(PAGE, encoding="utf-8").read() == before
    finally:
        with open(PAGE, "w", encoding="utf-8") as fh:
            fh.write(before)


def test_page_numbers_check():
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "rl_html_check.py")], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-3000:]
    assert "找不到 0" in r.stdout


def test_v1_v2_archived():
    for ver in ("v1", "v2"):
        assert os.path.exists(os.path.join(REPO, "docs", "reports", "_舊版", f"20261212_強化學習算力_rollout對trainer_{ver}.html")), ver
        assert not os.path.exists(os.path.join(REPO, "docs", "reports", f"20261212_強化學習算力_rollout對trainer_{ver}.html")), ver


def test_fix_results_up_to_date(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import rl_page_v2_fix as t
    monkeypatch.setattr(t, "OUT", str(tmp_path))
    t.main()
    a = open(os.path.join(REPO, "data", "results", "rl_page_v2_fix.csv"), encoding="utf-8").read()
    b = open(os.path.join(tmp_path, "rl_page_v2_fix.csv"), encoding="utf-8").read()
    assert a == b


def test_fix_tool_has_no_numbers():
    tree = ast.parse(open(os.path.join(REPO, "tools", "rl_page_v2_fix.py"), encoding="utf-8").read())
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.Constant) and isinstance(node.value, float)), node.lineno


def test_fix_consistency():
    """M4：一致做法不超過未扣重複的上緣；M1：中位數與幾何平均由五列算出。"""
    import csv
    F = {(r["scenario"], r["gen"], r["tier"], r["name"]): float(r["value"])
         for r in csv.DictReader(open(os.path.join(REPO, "data", "results", "rl_page_v2_fix.csv"), encoding="utf-8"))}
    P = {(r["scenario"], r["tier"], r["gen"], r["name"]): r["value"]
         for r in csv.DictReader(open(os.path.join(REPO, "data", "results", "rl_3b_proposal.csv"), encoding="utf-8"))}
    top = float(P[("conc_8_r_mid", "Astra", "VR200", "ratio_occ")])
    for m in ("geomean", "median"):
        for e in ("low", "base", "high"):
            x = F[(f"conc_wait_{m}_{e}", "VR200", "Astra", "ratio_occ")]
            assert float(P[("conc_8", "Astra", "VR200", "ratio_occ")]) < x < top
    r5 = sorted(F[("val", "", "", f"r_roll[{k}]")] for k in ("olmo3_32b", "olmo31_32b", "intellect3", "llamarl405", "rollart8b"))
    assert F[("wait_median", "", "", "r_used")] == r5[2]
