"""強化學習算力頁 v2：tools/rl_page_v2_extra.py、tools/rl_report_html.py（v2）、tools/rl_html_check.py。"""
import ast
import os
import subprocess
import sys


REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAGE = os.path.join(REPO, "docs", "reports", "20261212_強化學習算力_rollout對trainer_v2.html")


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


def test_v1_archived():
    assert os.path.exists(os.path.join(REPO, "docs", "reports", "_舊版", "20261212_強化學習算力_rollout對trainer_v1.html"))
    assert not os.path.exists(os.path.join(REPO, "docs", "reports", "20261212_強化學習算力_rollout對trainer_v1.html"))
