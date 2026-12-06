"""D15 B 段（v13.1）專屬測試：區間時效指紋（P2-2）、既有契約名稱不變（P1 驗收）。
讀 LibreOffice 重算後的值；不刪除、不放寬任何既有測試。"""
import json
from pathlib import Path

import openpyxl
from openpyxl.utils import range_boundaries

from conftest import model_path
from v2110_allow import v218_names      # v21.8：高成本欄與治理連帶的名稱（test_v2180 看守）
from test_v2120 import CHANGED as V2120_CHANGED, REVERT as SB_OLD      # v21.2：AL_SpendBasis 改 1.8 的預期變動名稱（44 個）與舊值輸入
from test_v2130 import CHANGED as _V2130_CHANGED, LABEL_NAMES as _V2130_LABEL, INDEX_NAMES as _V2130_INDEX, REVERT as R213_OLD      # v21.3：機架價低端 7.5／Sol 快取價 0.10 的預期變動名稱與舊值輸入（test_v2130 看守）
V2130_CHANGED = _V2130_CHANGED | _V2130_LABEL | _V2130_INDEX | {"SRC_HW_098", "SRC_HW_099", "SRC_HW_099_Lo", "SRC_HW_099_Hi", "SRC_PRC_049"}      # v21.3：171 個值變動名稱＋Cap_In A47 改名連帶的 2 個文字名稱＋SRC_Index 延伸的 4 個 IDX_Src*＋新 SRC 紀錄 4 個名稱＋SRC_PRC_049（舊值輸入 R213_OLD 把它設回 0.2 的副作用；v21.3 起 Active）
import deadcells_lib

REPO = Path(__file__).resolve().parents[2]
V152_CHANGED = set(__import__("json").load(open(REPO / "tests" / "parity" / "fixtures" / "v152_changed_names.json", encoding="utf-8"))["names"]) | set(__import__("json").load(open(REPO / "tests" / "parity" / "fixtures" / "v153_changed_names.json", encoding="utf-8"))["names"]) | set(__import__("json").load(open(Path(__file__).resolve().parent / "fixtures" / "v172_changed_names.json", encoding="utf-8"))["changed"]) | set(__import__("json").load(open(Path(__file__).resolve().parent / "fixtures" / "v191_changed_names.json", encoding="utf-8"))["changed"])      # v15.3：另併入 v15.2→v15.3 的預期變動名單（E1／E2／C2／D1；test_v1530 逐名稱釘住）；v17.2：併入 v17.1→v17.2 預期變動名稱（GOV 計數、IFC_Updated 審查日、IDX_ 範圍；test_v1720 與契約快照看守）
V130_PREV = REPO / "model" / "archive" / "20261017_Tokenomics_v13.0.xlsx"      # v13.0（LibreOffice 重算存檔）：v13.1 的「既有名稱不得變」對照
CONTRACT_PREFIX = ("IF_", "IFW_", "IFC_", "L1_", "CHK_", "CAP_", "RNG_")
NEW_IN_V131 = {"RNG_Version", "RNG_Current"}      # 版本字串，隨版本改變
Q4_VERIFY_CHANGED = {"CHK_VerifyTotal", "CHK_VerifyPass", "L1_MFleet_Lo", "L1_PriceRealFleet_Lo", "L1_LReqFleet_Hi"}      # v14.1：加入 R1 受影響的三個名稱（L1_MFleet_Lo 同欄下限截斷及其依賴鏈；新值由 test_v1410.py 逐一斷言）；CHK_Verify* 另受 R2 影響（V23、V24 移出計數，24/16 → 22/14）
#      # v14.0（4-3B Q4）：新增 Checks V23–V26（20/12 → 24/16）；CHK_VerifyFail／Warn 仍須與 v13.0 相同
PREWARM = {}


def _flat(v):
    if isinstance(v, list):
        return [x for r in v for x in _flat(r)]
    return [v]


def _same(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= 1e-12 or abs(a - b) <= 1e-9 * max(abs(a), abs(b))
    return (a in (None, "") and b in (None, "")) or a == b


def _chk_row(v, code):
    for r in range(1, 400):
        if v.get("Checks", f"A{r}") == code:
            return r
    raise AssertionError(code)


def _fp():
    return json.loads((REPO / "builder" / "v1310_fingerprint.json").read_text(encoding="utf-8"))


def _pick_leaf(fp):
    """Inputs 頁中第一個非零數值葉格（改動後模型仍可重算）。"""
    for s, a, v in fp["leaves"]:
        if s == "Inputs" and isinstance(v, (int, float)) and v != 0:
            return s, a, v
    raise AssertionError("指紋中沒有 Inputs 頁葉格")


PREWARM["test_v1310_fingerprint_flag_fires"] = [{f"{_pick_leaf(_fp())[0]}!{_pick_leaf(_fp())[1]}": _pick_leaf(_fp())[2] * 1.01}]


def test_v1310_fingerprint_file_matches_workbook(lo):
    """builder/v1310_fingerprint.json（tools/gen_fingerprint.py 的輸出）與現行 Excel 的上游數值常數格逐格相同；版本字串等於現行版本；
    基準時效旗標『一致』、Checks RG3 為 0；GOV_Warnings 280。"""
    rng = json.loads((REPO / "builder" / "v1300_ranges.json").read_text(encoding="utf-8"))
    leaves = deadcells_lib.upstream_numeric_leaves(model_path(), sorted(rng["names"]))
    fp = _fp()
    assert fp["version"] == model_path().name[: -len(".xlsx")] == rng["version"]
    assert [(s, a) for s, a, _ in fp["leaves"]] == [(s, a) for s, a, _ in leaves], "葉格集合不同"
    bad = [(s, a, v, w) for (s, a, v), (_, _, w) in zip(fp["leaves"], leaves) if not _same(v, w)]
    assert bad == [], (len(bad), bad[:8])
    assert len(fp["leaves"]) == 925      # v21.12（v22.0 B2，R10）：895 → 925（+30＝Cap_In Terra 輸入 F6:F8、F22、F31:F32、R 節 C352:F353 與 C354 共 15，Fleet_1GW 第 6 列世代索引 15：Terra 區以本頁世代索引取 Perf／Training）； v21.11（v22.0 B1，R10）：833 → 895（+62＝新座標 66 − 舊座標 4：Terra 輸入格 Arch 14、Train_In 14、Serving 4，Perf 10、Perf_Batch 14、Training 10 為重排後的世代／層級索引格（Perf_Batch 另有 4 個舊座標 R／S 第 6–7 列不再是葉格）；依賴圖以整列範圍為上游，INDEX 讀整列；tools/gen_fingerprint.py 重產）； v19.1：629 → 833（指紋根名稱 + CHK_VerifyFail／CHK_VerifyPass，且 Arch!C17 改連 SRC_MOD_106 後上游常數格增加；tools/gen_fingerprint.py 重產）； v15.3：604 → 629（Alloc P 節新增 25 列：D156 變公式後區間情境多 25 格上游常數）； v15.0 T3-2：591 → 604（12 個 VR200 區間名稱新增 13 個上游常數格）； v14.0（4-3B）：579 → 591（新增 6 個區間名稱的上游常數格）
    base = getattr(lo, "base", lo).view({})      # v22.0：時效看守讀 v22.0 原值（V22_REVERT 下端點必然過期）
    assert base.get_name("RNG_StaleFlag") == "一致" and base.get("Checks", f"D{_chk_row(base, 'RG3')}") == 0
    assert base.get("Checks", f"D{_chk_row(base, 'RG1')}") == 0 and base.get("Checks", f"D{_chk_row(base, 'RG2')}") == 0
    assert (base.get_name("GOV_Errors"), base.get_name("GOV_Warnings")) == (0, 136)      # v22.0：W1 +3、P1 +1（v22.0 原值）      # v21.8：134 → 129； v21.1: +2 (SRC_DEM_089/090 W1)
    #      # v19.1：133 → 132（SRC_MOD_018 填 C1 免除標記）； v17.2：W1 278 → 131（W1 第二來源 B1：A 86、C1 53、Q11 8 離開；預期變動）


def test_v1310_fingerprint_flag_fires(lo):
    """P2-2：只改上游一個輸入（Inputs 的第一個數值葉格 ×1.01），不重新產生端點與指紋——基準仍可能在 Lo／Hi 之內，
    但 RNG_StaleFlag 必須顯示『區間過期』，Checks RG3 觸發（舊的兩道檢查——版本字串、基準出區間——抓不到這種情況）。"""
    s, a, v = _pick_leaf(_fp())
    edited = getattr(lo, "base", lo).view({f"{s}!{a}": v * 1.01})
    assert edited.get_name("RNG_StaleFlag") == "區間過期"
    assert edited.get("Checks", f"D{_chk_row(edited, 'RG3')}") == 1
    assert edited.get_name("RNG_Version") == edited.get_name("RNG_Current")      # 版本字串仍相符：只有指紋抓到
    base = getattr(lo, "base", lo).view({})
    assert base.get_name("RNG_StaleFlag") == "一致"


def test_v1310_existing_contract_names_unchanged(lo):
    """D15 B 段驗收：v13.0 既有的 IF_／IFW_／IFC_／L1_／CHK_／CAP_／RNG_ 名稱，值與 v13.0 逐格相同（容差 1e-9）；
    只有 RNG_Version／RNG_Current 兩個版本字串可以不同（隨版本更新）。"""
    prev = openpyxl.load_workbook(V130_PREV, data_only=True)
    v = lo.view({})
    keep = [n for n in prev.defined_names if n.startswith(CONTRACT_PREFIX) and not n.startswith("RNG_") and n not in v218_names() and n not in NEW_IN_V131 and n not in Q4_VERIFY_CHANGED and n not in V152_CHANGED and n not in V2120_CHANGED and n not in V2130_CHANGED]      # v21.2：+44 個 AL_SpendBasis 預期變動名稱      # v21.3：+171 個機架價低端／Sol 快取價預期變動名稱（test_v2130 看守）
    assert len(keep) >= 222, len(keep)      # v22.5：227 → 222（Epoch 外部對照列 5 個 L1 名稱值改變而移出比較；test_v22500 看守）； v21.8：再扣除 v21.8 值改變名稱（實測 241）； v21.3：扣除 171 個機架價低端／Sol 快取價預期變動名稱後的比較數下修（原 ≥ 300）      # v19.1：扣除 Arch!C17 下游預期變動名稱後 ≥ 300； v15.3：345（再扣除 v15.3 預期變動名單）； v15.2：扣除 B2／B3 預期變動名單（V152_CHANGED）後的比較數；原 ≥ 600
    for n in keep:
        sh, rg = prev.defined_names[n].attr_text.rsplit("!", 1)
        c1, r1, c2, r2 = range_boundaries(rg.replace("$", ""))
        want = [prev[sh.strip("'")].cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
        got = _flat(v.get_name(n))
        if n.startswith("IFC_"):      # v14.0（4-3B Q2）：Interface 新增 M 節（第 330 列起），IFC_ 欄範圍向後延長；原有的前段逐格須相同
            skip = {193 - r1}      # v15.0：Interface 第 193 列新增（IF_FrontSuccVRQual 的 IFC_ 中繼資料）；舊版該列為空，其餘逐格須相同
            assert len(got) >= len(want) and all(_same(a, b) for i, (a, b) in enumerate(zip(want, got)) if i not in skip) and all(want[i] in (None, "") for i in skip), n
            continue
        assert len(want) == len(got) and all(_same(a, b) for a, b in zip(want, got)), n
    assert v.get_name("RNG_Version") == model_path().name[: -len(".xlsx")]
    assert (v.get_name("CHK_VerifyTotal"), v.get_name("CHK_VerifyPass"), v.get_name("CHK_VerifyFail"), v.get_name("CHK_VerifyWarn")) == (21, 13, 7, 1)      # v15.0 O9：V16 移出計數（22/14 → 21/13）； v14.0（4-3B Q4）：只因新增 V23–V26 而變（20/12/7/1 → 24/16/7/1）
