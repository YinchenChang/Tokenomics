"""段 1F 工程修正：tools/textdb_extract_perf.py 重跑時，data/dims.csv 只追加缺少的列、既有列逐字不變。

在暫存目錄放一份現行 dims.csv（含後來追加的 gen、cost、pt 等維度與 map 欄），重跑抽取工具，
比較前後：既有每一列（含欄名列）逐字相同、順序相同；沒有新增列（chip、tier 都已存在）。
另測：檔案只有欄名列時，工具補上 chip 與 tier 八列，欄數與欄名列一致。
"""
import os
import shutil

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")


def _run(tmp_path):
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    import sys
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import textdb_extract_perf
    textdb_extract_perf.main(WB, root=str(tmp_path))


def test_rerun_keeps_existing_dims_rows(tmp_path):
    os.makedirs(tmp_path / "data" / "inputs")
    src = os.path.join(REPO, "data", "dims.csv")
    dst = tmp_path / "data" / "dims.csv"
    shutil.copy(src, dst)
    before = dst.read_text(encoding="utf-8").splitlines()
    _run(tmp_path)
    after = dst.read_text(encoding="utf-8").splitlines()
    assert after[:len(before)] == before
    assert after == before  # chip、tier 都已存在：不追加
    # 工具只寫暫存目錄，不碰 repo 的 dims.csv
    assert open(src, encoding="utf-8").read().splitlines() == before


def test_header_only_file_gets_chip_and_tier(tmp_path):
    os.makedirs(tmp_path / "data" / "inputs")
    hdr = open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8").readline()
    dst = tmp_path / "data" / "dims.csv"
    dst.write_text(hdr, encoding="utf-8")
    _run(tmp_path)
    lines = dst.read_text(encoding="utf-8").splitlines()
    assert lines[0] == hdr.rstrip("\n")
    body = [ln.split(",") for ln in lines[1:]]
    assert [(r[0], r[1]) for r in body] == [
        ("chip", "H100"), ("chip", "GB200"), ("chip", "GB300"), ("chip", "VR200"),
        ("tier", "Luna"), ("tier", "Sol"), ("tier", "Terra"), ("tier", "Astra")]
    assert all(len(r) == len(lines[0].split(",")) for r in body)
