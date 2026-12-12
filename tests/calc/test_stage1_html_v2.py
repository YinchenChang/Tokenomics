"""各晶片產出頁 v2：tools/stage1_html.py 可重現、tools/stage1_html_check.py 全部對到、v1 已移到 _舊版。"""
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAGE = os.path.join(REPO, "docs", "reports", "20261212_第1階段_各晶片產出_v2.html")


def test_page_reproducible():
    before = open(PAGE, encoding="utf-8").read()
    try:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "stage1_html.py")], check=True, cwd=REPO, capture_output=True)
        assert open(PAGE, encoding="utf-8").read() == before, "請跑 python3 tools/stage1_html.py"
    finally:
        with open(PAGE, "w", encoding="utf-8") as fh:
            fh.write(before)


def test_page_numbers_check():
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "stage1_html_check.py")], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-3000:]
    assert "找不到 0" in r.stdout and "缺 0 項" in r.stdout


def test_v1_archived():
    assert os.path.exists(os.path.join(REPO, "docs", "reports", "_舊版", "20261212_第1階段_各晶片產出_v1.html"))
    assert not os.path.exists(os.path.join(REPO, "docs", "reports", "20261212_第1階段_各晶片產出_v1.html"))
