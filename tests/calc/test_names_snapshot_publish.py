"""下游讀的名稱快照（tools/textdb_snapshot.py --publish）必須與現行文字資料庫一致。

data/results/names_snapshot.json（現行）與 names_snapshot_v22_6.json（v22.6 基線）重產後，除了 source.commit、
source.extractedAt 兩欄（產生當下的 commit 與日期）外逐字相同。任何改值 PR 都要重跑 --publish，否則本測試失敗。
"""
import json
import os
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools"))

import textdb_snapshot as S  # noqa: E402


def _strip(d):
    d = json.loads(json.dumps(d))
    for k in ("commit", "extractedAt"):
        d["source"].pop(k, None)
    return d


@pytest.mark.parametrize("path,baseline", [(S.PUBLISH_LIVE, False), (S.PUBLISH_BASE, True)])
def test_published_snapshot_up_to_date(path, baseline):
    with open(os.path.join(REPO, path), encoding="utf-8") as f:
        committed = json.load(f)
    assert _strip(S.build_snapshot(None, set(), baseline, publish_tables=True)) == _strip(committed), f"{path} 過期：請跑 python3 tools/textdb_snapshot.py --publish"


def test_rng_units_follow_target():
    with open(os.path.join(REPO, S.PUBLISH_LIVE), encoding="utf-8") as f:
        it = json.load(f)["items"]
    assert it["RNG_IF_AllocQ1_Lo"]["unit"] == it["IF_AllocQ1"]["unit"] == "%"
    assert it["RNG_IF_AllocRDGW_Hi"]["unit"] == it["IF_AllocRDGW"]["unit"]
