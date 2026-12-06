"""4-3 B 段（v14.0）專屬測試：刪除、18 個名稱、Checks V23–V26 與 D104／D140 的『必須能失敗』測試、既有名稱不變。
讀 LibreOffice 重算後的值；不刪除、不放寬任何既有測試。

V23、V24 是結構性恆等式（實際速度＝MIN(SLO 批次, 記憶體批次) 所對應的速度；Cap_In 第 147 列與 L1_MImplied 由同一組輸入算出），
無法只靠改輸入使其失敗；它們的必須失敗測試改寫一個公式格（與 test_v1200_v19 改寫 Tech_Registry K 欄同一做法），這一點寫入報告『待 Project 判斷』。
V25、V26 與 D104／D140 只改輸入。"""
import json
from pathlib import Path

import openpyxl
import pytest
from openpyxl.utils import range_boundaries

from conftest import model_path
from test_v2120 import CHANGED as V2120_CHANGED, REVERT as SB_OLD      # v21.2：AL_SpendBasis 改 1.8 的預期變動名稱（44 個）與舊值輸入
from test_v2130 import CHANGED as _V2130_CHANGED, LABEL_NAMES as _V2130_LABEL, INDEX_NAMES as _V2130_INDEX, REVERT as R213_OLD      # v21.3：機架價低端 7.5／Sol 快取價 0.10 的預期變動名稱與舊值輸入（test_v2130 看守）
V2130_CHANGED = _V2130_CHANGED | _V2130_LABEL | _V2130_INDEX | {"SRC_HW_098", "SRC_HW_099", "SRC_HW_099_Lo", "SRC_HW_099_Hi", "SRC_PRC_049"}      # v21.3：171 個值變動名稱＋Cap_In A47 改名連帶的 2 個文字名稱＋SRC_Index 延伸的 4 個 IDX_Src*＋新 SRC 紀錄 4 個名稱＋SRC_PRC_049（舊值輸入 R213_OLD 把它設回 0.2 的副作用；v21.3 起 Active）
from parity_lib import lo_recalc
from v2110_allow import v218_names

# v19.1：Arch!C17 改值（4224 → 2176，W1 B2）後 Luna 相關值變動；下列檢驗的事前值在 C17 回 4224（SRC_MOD_106＝1024）時仍成立，由 test_v1910 看守兩者的關係
V218_OLD = {"SRC_DC_008": 4, "SRC_PRC_051": 0.3}      # v21.8：設回 Nebius 折舊 4 年、MiniMax 快取以新鮮價 0.3 代入（同 test_parity.py；新值由 test_v2180 看守）
V219_OLD = {"NonNV!B6": 0.6, "NonNV!C6": 0.8, "NonNV!D6": 1.1, "NonNV!B7": 0.3, "NonNV!C7": 0.5, "NonNV!D7": 0.8}      # v21.9：設回 TPU v7／Trainium3 產出比舊值（原生精度口徑的新值由 test_v2190 看守）
C17_OLD = {"SRC_MOD_106": 1024, **SB_OLD, **R213_OLD, **V218_OLD, **V219_OLD}      # v21.2：另把 Alloc_In C23:E23 設回 0.85／0.73／1.17，下列事前值（v14.x–v15.x）仍成立；新值由 test_v2120 看守      # v21.3：另設回 Spec_Rack F11 7.8、SRC_PRC_049 0.2（機架價低端與 Sol 快取價的預期變動由 test_v2130 看守）

REPO = Path(__file__).resolve().parents[2]
V152_CHANGED = set(__import__("json").load(open(REPO / "tests" / "parity" / "fixtures" / "v152_changed_names.json", encoding="utf-8"))["names"]) | set(__import__("json").load(open(REPO / "tests" / "parity" / "fixtures" / "v153_changed_names.json", encoding="utf-8"))["names"]) | set(__import__("json").load(open(REPO / "tests" / "parity" / "fixtures" / "v191_changed_names.json", encoding="utf-8"))["changed"])      # v19.1：併入 Arch!C17 下游的預期變動名稱； v15.3：另併入 v15.2→v15.3 的預期變動名單（E1／E2／C2／D1；test_v1530 逐名稱釘住）
V131_PREV = REPO / "model" / "archive" / "20261017_Tokenomics_v13.1.xlsx"      # v13.1（LibreOffice 重算存檔）：v14.0 的「既有名稱不得變」對照
CONTRACT_PREFIX = ("IF_", "IFW_", "IFC_", "L1_", "CHK_", "CAP_", "RNG_")
Q4_CHANGED = {"CHK_VerifyTotal", "CHK_VerifyPass"}      # 因新增 V23–V26 而變（v14.1 R2：V23、V24 移出計數後仍與 v13.1 不同，見下方斷言）
R1_CHANGED = {"L1_MFleet_Lo", "L1_PriceRealFleet_Lo", "L1_LReqFleet_Hi"}      # v14.1 R1：L1_MFleet_Lo 改用同欄下限及其依賴鏈；新值由 test_v1410.py 逐一斷言
VERSION_NAMES = {"RNG_Version", "RNG_Current"}
IFC_RANGES = {"IFC_Conf", "IFC_Use", "IFC_Layer", "IFC_Updated"}      # Interface 新增 M 節列，範圍變長
NEW_IF = ["IF_TaskTokMult", "IF_AmortRevShare"] + [f"IF_{p}_{t}" for p in ("TrainFLOP", "TrainInferShare", "GMDefault") for t in ("Luna", "Sol", "Astra")]
NEW_L1 = {"L1_MAPI_Ser": ("Cap_In!$C$206:$F$206", 4), "L1_MSub_Ser": ("Cap_In!$C$207:$F$207", 4), "L1_MSeat_Ser": ("Cap_In!$C$208:$F$208", 4),
          "L1_MImplied_Ser": ("Cap_In!$C$209:$F$209", 4), "L1_MFleet_Ser": ("Cap_In!$C$223:$F$223", 4),
          "L1_MFleet_P25Lo": ("Cap_In!$C$285:$E$285", 3), "L1_MFleet_P25Hi": ("Cap_In!$C$286:$E$286", 3)}
PREWARM = {"test_v1400_q3_floor_row121_unchanged_and_mfleet_lo_is_v141_floor": [C17_OLD], 
    "test_v1400_v25_fails_when_demand_exceeds_ceiling": [{"Alloc_In!C15": 100000}],
    "test_v1400_v26_fails_when_2026_mix_not_100": [{"Cap_In!D214": 0.10}],
    "test_v1400_d104_d140_fail_when_mix_not_100": [{"Alloc_In!C12": 0.2}, {"Alloc_In!C32": 0.2}],
}


@pytest.fixture(scope="module")
def model():
    return model_path()


def _flat(v):
    if isinstance(v, list):
        return [x for r in v for x in _flat(r)]
    return [v]


def _same(a, b):
    a = None if a == "" else a
    b = None if b == "" else b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= 1e-12 or abs(a - b) <= 1e-9 * max(abs(a), abs(b))
    return a == b


def _chk(v, code):
    for r in range(1, 400):
        if v.get("Checks", f"A{r}") == code:
            return r
    raise AssertionError(code)


def _v_row(wb, code):
    ws = wb["Checks"]
    for r in range(1, 400):
        if ws.cell(r, 1).value == code:
            return {"C": ws.cell(r, 3).value, "D": ws.cell(r, 4).value, "E": ws.cell(r, 5).value, "F": ws.cell(r, 6).value}
    raise AssertionError(code)


def _recalc_with_edits(model, tmp_path, edits):
    """複製活頁簿、改寫指定格（含公式格）、以 LibreOffice 重算，回傳唯讀值活頁簿（同 test_parity._recalc_with_edits）。"""
    wb = openpyxl.load_workbook(model)
    for (sh, ref), val in edits.items():
        wb[sh][ref].value = val
    dst = tmp_path / "edit" / model.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dst)
    return openpyxl.load_workbook(lo_recalc(dst, tmp_path / "out"), data_only=True)


# ── 名稱與標籤 ──
def test_v1400_new_names_exist_with_tier_and_token_type(model, lo):
    """18 個新名稱：位置、欄數、值皆為數字；Interface M 節每列的標籤帶『層級』與 token 類型（Luna／Sol／Astra 不得稱『世代』）。"""
    v = lo.view({})
    wb = openpyxl.load_workbook(model)
    ws = wb["Interface"]
    for n in NEW_IF:
        assert n in v.names, n
        sh, ref = v.names[n].split("!")
        assert sh == "Interface"
        row = int(ref.replace("$", "").split(":")[0][1:])
        label = str(ws.cell(row, 1).value)
        assert f"[{n}]" in label, (n, label)
        vals = [x for x in _flat(v.get_name(n)) if isinstance(x, (int, float))]
        assert len(vals) == (5 if n == "IF_TaskTokMult" else 15), (n, len(vals))
        for t in ("Luna", "Sol", "Astra"):
            if n.endswith("_" + t):
                assert f"{t}層級" in label and "世代" not in label.split("；")[0], (n, label)
        if n.startswith("IF_GMDefault"):
            assert "付費 token" in label, label
        if n.startswith(("IF_TrainFLOP", "IF_TrainInferShare")):
            assert "訓練側，無 token 類型" in label, label
        if n in ("IF_TaskTokMult", "IF_AmortRevShare"):
            assert "混合" in label, label
    for n, (ref, k) in NEW_L1.items():
        assert v.names[n] == ref, (n, v.names[n])
        assert len([x for x in _flat(v.get_name(n)) if isinstance(x, (int, float))]) == k, n
    ci = wb["Cap_In"]
    pc = next(c for c in range(3, ci.max_column + 2) if ci.cell(3, c).value == "用途")
    assert "v14.1 正式定義" in str(ci.cell(121, pc).value) and "待定義" not in str(ci.cell(121, pc).value).split("原標記")[0]      # v14.1 R1：Cap_In 121 用途標記由『待定義』改為正式定義


def test_v1400_existing_contract_names_unchanged(lo):
    """v13.1 既有的契約前綴名稱（IF_／IFW_／L1_／CHK_／CAP_／RNG_）逐格值與 v13.1 相同（容差 1e-9；以名稱比較，不比座標）。
    例外只有：CHK_VerifyTotal／Pass（新增 V23–V26）、IFC_*（Interface 新增列，範圍變長）、RNG_Version／Current（版本字串）。"""
    prev = openpyxl.load_workbook(V131_PREV, data_only=True)
    v = lo.view({})
    keep = [n for n in prev.defined_names if n.startswith(CONTRACT_PREFIX) and not n.startswith("RNG_") and n not in Q4_CHANGED | VERSION_NAMES | IFC_RANGES | R1_CHANGED | V152_CHANGED | V2120_CHANGED | V2130_CHANGED | v218_names()]      # v21.8：扣除 v21.7→v21.8 值改變的名稱（test_v2180 看守）      # v21.2：+44 個 AL_SpendBasis 預期變動名稱      # v21.3：+171 個機架價低端／Sol 快取價預期變動名稱（test_v2130 看守）
    assert len(keep) >= 222, len(keep)      # v22.5：227 → 222（Epoch 外部對照列 5 個 L1 名稱值改變而移出比較；test_v22500 看守）； v21.8：扣除 v218_names 後實測 240，下限 250 → 230（同 test_parity v1300）      # v21.3：扣除 171 個機架價低端／Sol 快取價預期變動名稱後的比較數下修（原 ≥ 300）      # v19.1：扣除 Arch!C17 下游預期變動名稱後 ≥ 300（原 ≥ 340）； v15.2：同上；原 ≥ 700
    for n in keep:
        sh, rg = prev.defined_names[n].attr_text.rsplit("!", 1)
        c1, r1, c2, r2 = range_boundaries(rg.replace("$", ""))
        want = [prev[sh.strip("'")].cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
        got = _flat(v.get_name(n))
        assert len(want) == len(got) and all(_same(a, b) for a, b in zip(want, got)), n
    assert (v.get_name("CHK_VerifyFail"), v.get_name("CHK_VerifyWarn")) == (7, 1)
    assert (v.get_name("CHK_VerifyTotal"), v.get_name("CHK_VerifyPass")) == (21, 13)      # v15.0 O9：V16 移出計數（22／14 → 21／13）； v14.1 R2：V23、V24 移出計數（24／16 → 22／14；v13.1 為 20／12）
    assert v.get_name("RNG_Version") == model_path().name[: -len(".xlsx")] == v.get_name("RNG_Current")


def test_v1400_deleted_cells_empty_and_names_removed(model, lo):
    """Q1：A 段明細處置＝刪除的 72 列＋Har_In 44 的全部數值格為空（514 格）；各列『用途』欄有刪除註記；B5_TaskTok、B5_SelVendor 已移除。"""
    data = json.loads((REPO / "builder" / "v1400_data.json").read_text(encoding="utf-8"))
    assert len(data["delete"]) == 73
    wb = openpyxl.load_workbook(model)
    n = 0
    for e in data["delete"]:
        ws = wb[e["sheet"]]
        c1, r1, c2, r2 = range_boundaries(e["range"])
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                assert ws.cell(r, c).value is None, (e["sheet"], ws.cell(r, c).coordinate)
                n += 1
        pc = next(c for c in range(3, ws.max_column + 2) if ws.cell(3, c).value == "用途")
        assert str(ws.cell(e["row"], pc).value).startswith("已刪除（v14.0"), (e["sheet"], e["row"])
    assert n == 514
    v = lo.view({})
    assert "B5_TaskTok" not in v.names and "B5_SelVendor" not in v.names
    assert "供應商專屬" not in str(wb["Harness"]["A157"].value)


# ── Checks V23–V26（每條都能失敗） ──
def test_v1400_new_checks_pass_on_base(lo):
    v = lo.view({})
    for code in ("V23", "V24"):      # v14.1 R2：恆等式（非驗證），F 欄為文字
        r = _chk(v, code)
        assert v.get("Checks", f"G{r}") == "恆等式（非驗證）" and v.get("Checks", f"F{r}") == "恆等式（非驗證）", (code, v.get("Checks", f"F{r}"))
    for code in ("V25", "V26"):
        r = _chk(v, code)
        assert v.get("Checks", f"G{r}") == "驗證" and v.get("Checks", f"F{r}") == 1, (code, v.get("Checks", f"F{r}"))
    r = _chk(v, "V23")
    assert v.get("Checks", f"D{r}") == 42 and v.get("Checks", f"C{r}") == 0      # v22.0：Terra 納入（tiers.NT_LIVE＝4）：可達欄 42（Perf 20＋Perf_Batch 22）      # 可達欄 32（Perf 15＋Perf_Batch 17）、低於 SLO 的欄數 0
    assert abs(v.get("Checks", f"E{_chk(v, 'V25')}") - 0.322541070274425) < 1e-9      # v21.2：0.2177 → 0.3225（AL_SpendBasis 0.85 → 1.8）； v19.1：V25 0.2237 → 0.2177（Arch!C17 改值）
    assert v.get("Checks", f"E{_chk(v, 'V24')}") == 0 and v.get("Checks", f"E{_chk(v, 'V26')}") == 0


@pytest.mark.parametrize("sheet", ["Perf", "Perf_Batch"])
def test_v1400_v23_fails_when_actual_speed_below_slo(model, tmp_path, sheet):
    """V23 必須能失敗：把 C87（採用批次 B*）放大 1000 倍，實際速度遠低於 SLO。無法只靠改輸入（B* 的定義使實際速度恆 ≥ SLO），故改寫公式格。"""
    old = openpyxl.load_workbook(model)[sheet]["C87"].value
    assert old == "=MAX(0,MIN(C85,C86))", old
    wb = _recalc_with_edits(model, tmp_path, {(sheet, "C87"): "=MAX(0,MIN(C85,C86))*1000"})
    r = _v_row(wb, "V23")
    assert r["C"] >= 1 and r["E"] >= 1 and r["F"] == "恆等式不成立", r      # v14.1 R2：恆等式不成立（原判失敗 0）
    d = wb.defined_names["CHK_VerifyFail"]
    sh, ref = d.attr_text.rsplit("!", 1)
    assert wb[sh.strip("'")][ref.replace("$", "")].value == 7      # 恆等式不計入驗證失敗數（v14.0 為 8）


def test_v1400_v23_not_vacuous_when_some_columns_unreachable(lo):
    """V23 不因『不可達欄』而空轉或誤判：Train_In!E31＝100（Perf_Batch 部分欄 SLO 不可達）時，可達欄數少於 32 但仍 > 0，V23 仍成立（v14.1 R2：F 欄＝「恆等式（非驗證）」，而非「恆等式不成立」）。"""
    v = lo.view({"Train_In!E31": 100})
    r = _chk(v, "V23")
    assert 0 < v.get("Checks", f"D{r}") < 42 and v.get("Checks", f"F{r}") == "恆等式（非驗證）", (v.get("Checks", f"D{r}"), v.get("Checks", f"F{r}"))      # v14.1 R2：V23 改標恆等式，F 欄為文字；可達欄數 > 0 與 < 32 仍斷言（防空轉）


def test_v1400_v24_fails_when_cap_in_147_differs_from_l1_mimplied(model, tmp_path):
    """V24 必須能失敗：Cap_In!C147 的公式乘 1.01（模擬分子或分母漏項）。無法只靠改輸入（兩條路徑由同一組輸入算出），故改寫公式格。"""
    old = openpyxl.load_workbook(model)["Cap_In"]["C147"].value
    assert old == "=(C135+C136+C137)*1000000000/((C140+C141+C142)*CAP_Price25Mix)", old
    wb = _recalc_with_edits(model, tmp_path, {("Cap_In", "C147"): old + "*1.01"})
    r = _v_row(wb, "V24")
    assert r["E"] > 1e-9 and r["F"] == "恆等式不成立", r      # v14.1 R2：原判失敗 0
    assert abs(r["E"] - 0.01 * 2.51354667422089) < 1e-6      # 差 1% × 2025 年度 m_整體 2.0335


def test_v1400_v25_fails_when_demand_exceeds_ceiling(lo):
    """V25 必須能失敗：每則提示 token 數（Alloc_In!C15）由 4,000 調到 100,000，需求路線超過上限路線（比值 > 1）。"""
    v = lo.view({"Alloc_In!C15": 100000})
    r = _chk(v, "V25")
    assert v.get("Checks", f"E{r}") > 1 and v.get("Checks", f"F{r}") == 0, (v.get("Checks", f"E{r}"), v.get("Checks", f"F{r}"))
    assert v.get_name("CHK_VerifyFail") >= 8


def test_v1400_v26_fails_when_2026_mix_not_100(lo):
    """V26 必須能失敗：Cap_In!D214（2026 Q1 欄 VR200 組合）由 0.05 改 0.10，該欄合計 105%。"""
    v = lo.view({"Cap_In!D214": 0.10})
    r = _chk(v, "V26")
    assert abs(v.get("Checks", f"E{r}") - 0.05) < 1e-9 and v.get("Checks", f"F{r}") == 0
    assert v.get_name("GOV_Errors") == 0      # 驗證失敗不進 GOV_Errors（與 H1 並列，H1 讀 2025 欄）


def test_v1400_d104_d140_read_alloc_in_and_fail_when_mix_not_100(model, lo):
    """Q4：Checks D104、D140 改讀 Alloc_In C18／C33（單一定義）；服務組合 Alloc_In!C12＝0.2（合計 120%）使 H1 觸發，研發組合 C32＝0.2 使 Z2 觸發。"""
    ws = openpyxl.load_workbook(model)["Checks"]
    assert "Alloc_In!$C$18" in ws["D104"].value and "Alloc_In!$C$33" in ws["D140"].value
    base = lo.view({})
    assert base.get("Checks", f"D{_chk(base, 'H1')}") == 0 and base.get("Checks", f"D{_chk(base, 'Z2')}") == 0 and base.get_name("GOV_Errors") == 0
    a = lo.view({"Alloc_In!C12": 0.2})
    assert a.get("Checks", f"D{_chk(a, 'H1')}") == 1 and a.get("Checks", f"D{_chk(a, 'Z2')}") == 0 and a.get_name("GOV_Errors") >= 1
    b = lo.view({"Alloc_In!C32": 0.2})
    assert b.get("Checks", f"D{_chk(b, 'Z2')}") == 1 and b.get("Checks", f"D{_chk(b, 'H1')}") == 0 and b.get_name("GOV_Errors") >= 1


# ── Q3：只查明，不改數值 ──
def test_v1400_q3_floor_row121_unchanged_and_mfleet_lo_is_v141_floor(lo):
    """Q3→v14.1 R1：Cap_In 第 121 列（m 同欄下限）數值不變（0.301／0.215／0.637）；L1_MFleet 區間由 [0.184, 0.407, 1.179] 改為 [0.215, 0.407, 1.179]（低端下限截斷，基準與高端不變）。"""
    v = lo.view(C17_OLD)
    want = {"C": 0.339147884513574, "D": 0.242723485975401, "E": 0.718195520146393}      # v15.2：隨 B2（Astra 單價 7.174 → 4.5）與 B3 改變；舊值 0.301／0.215／0.637
    for c, w in want.items():
        assert abs(v.get("Cap_In", f"{c}121") - w) < 1e-12, c
    assert abs(v.get_name("L1_MFleet") - 0.460003106109943) < 1e-12 and abs(v.get_name("L1_MFleet_Lo") - 0.242723485975401) < 1e-12      # v14.1 R1：0.184 → 0.215（＝D121）
    assert abs(v.get_name("L1_MFleet_Hi") - 1.33130310709466) < 1e-12
    assert "L1_MFleetFloor" not in v.names      # 不升級
