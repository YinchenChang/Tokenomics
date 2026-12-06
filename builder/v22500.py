# v22.5 (= 工作單 docs/workorders/20261206_v22.5_承重來源補讀與Epoch改值.md; branch claude/v22-5-loadbearing-reread).
# Module name v22500 (= v22.5.00): same five-digit rule as v22400／v22300.
# Andy's instruction (2026-12-06 17:05「照第 4 節的順序繼續」; v22.4 handover section 7's three questions unanswered -> defaults): (1) re-read the sources of the
# Load_Bearing inputs verbatim, (2) Epoch GPT-6 Astra training compute now reads 9.4e+26 (was 1.0001e+27), (3) register the vLLM Vera Rubin lead, (4) v22.4 text to-dos.
#
# MINOR VERSION (SRC_MOD_055's Active value changes). Only the external-comparison rows move: L1_PretrainFLOP_Astra_Ext and L1_AstraExtTok_180B／400B／800B.
# No IF_／IFW_ name changes, no formula, no defined name, no blue input of the model. Every change is guarded by the old value / old text, so a rebuild from v22.5 is idempotent.
#   A   SRC_MOD_055 value / grade / 出處 / 備註 (原值、原出處、原等級、原備註句 stay verbatim at the end of W); current-text cells (Cap_In A290／G294–G296, L1 C66／C108–C110／U108–U110)
#   B   Load_Bearing sources: SRC_HW_067–070 -> grade 1; SRC_DEM_001／014, SRC_PERF_036／037／041 stay 1 (note only); SRC_DEM_012／PERF_009 untouched
#   C   DB_Evidence E580 (Epoch), E581 (re-read result), E582 (vLLM lead); Decisions SL75-01
#   D   v22.4 text to-dos: SRC_Price W82–W93 sentence, Decisions D360／H361, DB_Evidence P459 (E567)
import re

from common import put, F_CALC

import v22400

VERSION = "20261206_Tokenomics_v22.5"      # single source of the version string: README!B5 and README!A1 (finish.readme); Load_Bearing!C3
DATE = "2026-12-06"
DASH = "—"
V = "v22.5"
WO = "v22.5 工作單：docs/workorders/20261206_v22.5_承重來源補讀與Epoch改值.md（chat 端派工；分支 claude/v22-5-loadbearing-reread）"
EVD = "docs/evidence/20261206_承重來源逐字補讀與Epoch改值/README.md"
DEC_ID = "SL75-01"
DEC_BY = ("Andy 2026-12-06 17:05「照第 4 節的順序繼續」（v22.4 交接第 7 節三題未回應，照預設：(1) 只補讀承重輸入（Load_Bearing 頁）的來源，其餘在規則檔註明「未回溯」；"
          "(2) Argon 候選列保留到下次月度；(3) Astra／Sol 成本側改用 GPT-6.2：等證據，不動）")
READ = "2026-12-06 Claude 桌面版內建瀏覽器逐字讀取（頁內 innerText 或同源 fetch 全檔，非摘要工具）"


def _find(ws, sid):
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == sid:
            return r
    raise KeyError(sid)


# ================================================================== A: Epoch (SRC_MOD_055)
MOD_ID = "SRC_MOD_055"
EP_OLD_VAL, EP_NEW_VAL = 1.0001e27, 9.4e26
EP_URL = "https://epoch.ai/data/frontier_ai_models.csv"
EP_J_NEW = (f"Epoch AI frontier_ai_models.csv（{EP_URL}；Model＝GPT-6 Astra 列；2026-12-06 chat 端以內建瀏覽器於 epoch.ai 同源取回全檔逐字讀取：Training compute (FLOP)＝9.4e+26、"
            "Hardware quantity＝100000、Training hardware＝NVIDIA GB200、Confidence＝Likely）")
EP_SENT_OLD = "This suggests around 1e27 FLOP"
EP_SENT_NEW = "This suggests around 9e26 FLOP"
EP_MARK = f"｜{V}：Epoch 改值"


def epoch(wb):
    ws = wb["SRC_Model"]
    r = _find(ws, MOD_ID)
    log = []
    cur = ws.cell(r, 3).value
    if EP_MARK in str(ws.cell(r, 23).value):
        assert abs(float(cur) - EP_NEW_VAL) < 1, cur                                            # already done (rebuild from v22.5)
        ws.cell(r, 11).value = 1                                                                # v22400.backfill (guarded on the old value 1) put the grade back to 2 first
        return log
    assert abs(float(cur) - EP_OLD_VAL) < 1e15 and cur == EP_OLD_VAL, cur                      # old-value guard
    assert ws.cell(r, 4).value == 5e26 and ws.cell(r, 5).value == 2e27 and ws.cell(r, 11).value == 2
    old_j, old_w, old_k = ws.cell(r, 10).value, str(ws.cell(r, 23).value), ws.cell(r, 11).value
    m = re.search(r"「per OpenAI.*?」", old_w)
    assert m and EP_SENT_OLD in m.group(0), "Epoch notes sentence not found"
    old_quote = m.group(0)
    ws.cell(r, 3).value = EP_NEW_VAL                                                           # D（低 5e26）、E（高 2e27）不變
    ws.cell(r, 11).value = 1
    ws.cell(r, 10).value = EP_J_NEW
    new_quote = old_quote.replace(EP_SENT_OLD, EP_SENT_NEW, 1)
    w = old_w.replace(old_quote, new_quote, 1)
    w += (f" {EP_MARK}（10-07 讀 1.0001e27；改值日期不明——資料集不提供修改紀錄，只能確定在 2026-10-07 與 2026-12-06 之間）：值欄 C 1.0001e+27 → 9.4e+26（−6.0%）；低 5e26、高 2e27 不變；"
          f"來源等級 {old_k} → 1（G0-7a (iv)：{READ}）；Decisions {DEC_ID}；DB_Evidence E580；{EVD} 第 3 節；{WO}"
          f"｜原值、原出處、原等級、原備註句逐字保留如下（修訂九更正例外，工作單明列）：原值 1.0001e+27；原等級 {old_k}；原出處『{old_j}』；原備註句{old_quote}")
    ws.cell(r, 23).value = w
    log.append(f"{V} SRC_Model!C{r}／J{r}／K{r}／W{r} ({MOD_ID})")
    return log


# current-description texts (builder rewrites these from its code default on every rebuild: guard on the marker, replace, keep the old sentence at the end)
ORIG_MARK = "｜原（v22.4）："
TEXT_EDITS = [
    ("Cap_In", ["A290"], [("Epoch 1.0e27", "Epoch 9.4e26")]),
    ("Cap_In", ["G294", "G295", "G296"], [("180B 基準 926T（463–1,852T）、400B 417T、800B 208T", "180B 基準 870T（463–1,852T）、400B 392T、800B 196T")]),
    ("L1", ["C66", "C108", "C109", "C110", "U108", "U109", "U110"], [("Epoch 1.0e27", "Epoch 9.4e26")]),
]


def current_text(wb):
    log = []
    for sh, cells, subs in TEXT_EDITS:
        ws = wb[sh]
        for ref in cells:
            s = ws[ref].value
            assert isinstance(s, str), (sh, ref, s)
            if ORIG_MARK in s:
                continue                                                                        # already done
            new = s
            for a, b in subs:
                assert a in new, (sh, ref, a)
                new = new.replace(a, b)
            ws[ref].value = new + ORIG_MARK + s
            log.append(f"{V} {sh}!{ref}")
    return log


# ================================================================== B: Load_Bearing sources
# (sheet, SRC_ID, new grade or None for 'stays', J addition, W note)
HW_READ = {
    "SRC_HW_067": ("NVIDIA 頁 https://www.nvidia.com/en-us/data-center/h200/ 規格表「GPU Memory 141GB 141GB」（SXM、NVL 兩欄）；內文「141 gigabytes (GB) of HBM3e memory at 4.8 terabytes per second (TB/s)」"),
    "SRC_HW_068": ("NVIDIA 頁 https://www.nvidia.com/en-us/data-center/h200/ 規格表「GPU Memory Bandwidth 4.8TB/s 4.8TB/s」"),
    "SRC_HW_069": ("Lenovo 頁 https://lenovopress.lenovo.com/lp1944-nvidia-h200-141gb-gpu 規格表「GPU Memory 141 GB HBM3e 141 GB HBM3e」；頁首「Updated 7 Nov 2025」"),
    "SRC_HW_070": ("Lenovo 頁 https://lenovopress.lenovo.com/lp1944-nvidia-h200-141gb-gpu 規格表「GPU Memory Bandwidth 4.8 TB/s 4.8 TB/s」；頁首「Updated 7 Nov 2025」"),
}
J_ADD = "2026-12-06 內建瀏覽器逐字讀取相符"
KEEP1 = [
    ("SRC_Demand", "SRC_DEM_001", "epoch.ai/gradient-updates/r-and-d-vs-training-compute：「final training runs account for a small fraction of total R&D compute spending: 9.6% for OpenAI, 22.6% for MiniMax, and 12.3% for Z.ai」"),
    ("SRC_Demand", "SRC_DEM_014", "arxiv.org/html/2601.10088v1 第 4.3 節：「Average prompt tokens per request have increased roughly fourfold from around 1.5K to over 6K」；資料期間「November 3, 2024 – November 30, 2025」"),
    ("SRC_Perf", "SRC_PERF_036", "arxiv.org/html/2407.21783v3 Table 4：8,192 GPU 43%、16,384（DP 128）41%、16,384（CP 16）38%"),
    ("SRC_Perf", "SRC_PERF_037", "arxiv.org/html/2407.21783v3：「we achieved higher than 90% effective training time」"),
    ("SRC_Perf", "SRC_PERF_041", "github.com/deepseek-ai/open-infra-index …day_6…md：「Each H800 node delivers an average throughput of ~73.7k tokens/s input (including cache hits) during prefilling」"),
]


def load_bearing_sources(wb, append_text):
    done = []
    ws = wb["SRC_HW"]
    for sid, quote in HW_READ.items():
        r = _find(ws, sid)
        cur = ws.cell(r, 11).value
        if J_ADD in str(ws.cell(r, 10).value):
            ws.cell(r, 11).value = 1                                                            # already done (rebuild from v22.5); v22400.backfill put the grade back to 2 first
            continue
        assert cur == 2, (sid, cur)
        ws.cell(r, 11).value = 1
        ws.cell(r, 10).value = f"{ws.cell(r, 10).value}｜{J_ADD}"
        append_text(ws.cell(r, 23), f" ｜{V}：來源等級 2 → 1（G0-7a (iv)：{READ}；{quote}；值相符；原等級 2 與 v22.4 回溯註記保留於上；Decisions {DEC_ID}；DB_Evidence E581；{EVD} 第 2 節；{WO}）")
        done.append(sid)
    for sh, sid, quote in KEEP1:
        w = wb[sh]
        r = _find(w, sid)
        assert w.cell(r, 11).value == 1, (sid, w.cell(r, 11).value)
        if append_text(w.cell(r, 23), f" ｜{V}：2026-12-06 內建瀏覽器逐字複核相符（原句：{quote}）；等級維持 1；Decisions {DEC_ID}；DB_Evidence E581；{EVD} 第 2 節"):
            done.append(sid)
    return done


# ================================================================== C: DB_Evidence, Decisions
def _ev(eid, claim, src, tag, param, then, new, verdict, note, status, sids, affected, grade, stance, d15):
    return [eid, DATE, claim, src, tag, param, then, new, verdict, V, note + "｜" + WO, status, sids, DASH, affected, grade, stance, d15]


EVID = [
    _ev("E580", "Epoch GPT-6 Astra 訓練算力改值：frontier_ai_models.csv 現值 Training compute (FLOP)＝9.4e+26，notes 由「This suggests around 1e27 FLOP」改為「This suggests around 9e26 FLOP」；2026-10-07 模型讀到 1.0001e+27",
        f"{EP_URL}（Model＝GPT-6 Astra 列；2026-12-06 chat 端以內建瀏覽器於 epoch.ai 同源 fetch 取回全檔 373,493 字元逐字讀取）；證據檔 {EVD} 第 3 節",
        "Verified（中立一手）", "SRC_Model 第 59 列 SRC_MOD_055（C 值欄）；L1 第 66 列 L1_PretrainFLOP_Astra_Ext；Cap_In 第 294–296 列（經 L1 第 108–110 列 L1_AstraExtTok_180B／400B／800B）",
        "1.0001e27 FLOP（低 5e26、高 2e27）", "9.4e26 FLOP（低 5e26、高 2e27 不變；Hardware quantity＝100000、Training hardware＝NVIDIA GB200、Confidence＝Likely；notes 區間 CI ~[5e26, 2e27] 原句未變）",
        "採納：SRC_MOD_055 值改 9.4e26；只影響外部對照列，J8 缺口約 0.068 → 0.073，方向不變",
        "改值日期不明：資料集不提供修改紀錄（HEAD 無 last-modified），只能確定在 2026-10-07 與 2026-12-06 之間。值 −6.0%。"
        "影響（v22.4 實算）：L1_PretrainFLOP_Astra_Ext 1.0001e27 → 9.4e26；L1_AstraExtTok_180B／400B／800B 926.0／416.7／208.4 → 約 870.4／391.7／195.8 T；"
        "這幾個名稱不在下游契約，company-models 全庫無讀取（GitHub 程式碼搜尋 0 筆）；所有 IF_／IFW_ 名稱與 bottom-up 的 L1_PretrainFLOP_Astra（6.84e25）不變。"
        "歷史紀錄不改（README B5、Gov_Map N 欄、Decisions D116／D195、DB_Evidence E006／E248 等保留原文）；SRC_MOD_055 原值、原出處、原等級、原備註句逐字保留在 W 欄格末（修訂九更正例外）",
        "已處理", MOD_ID, "L1_PretrainFLOP_Astra_Ext、L1_AstraExtTok_180B／400B／800B（外部對照列；非契約名稱）", 1, "中立", "採納｜v22.5 新增列"),
    _ev("E581", "承重輸入來源逐字補讀（Load_Bearing 頁連到 SRC 的 7 筆＋v22.4 交接列為「等級理由偏弱」的 SRC_MOD_055、SRC_HW_067–070，共 12 筆）：4 筆升 1、5 筆維持 1、1 筆改值、2 筆不動",
        f"2026-12-06 chat 端以內建瀏覽器逐字讀取（頁內 innerText 或同源 fetch）；各頁網址見各 SRC 列；證據檔 {EVD} 第 1–2 節",
        "Verified（中立一手與官方頁逐字讀取）", "SRC_HW_067–070；SRC_DEM_001／014；SRC_PERF_036／037／041；SRC_MOD_055；SRC_DEM_012；SRC_PERF_009",
        "SRC_HW_067–070 等級 2（v22.4 回溯）；其餘如各 SRC 列", "12 筆結果：SRC_HW_067–070 值相符 → 等級 2 → 1；SRC_DEM_001／014、SRC_PERF_036／037／041 值相符 → 維持 1（W 欄補逐字複核句）；SRC_MOD_055 值不符 → 改值 9.4e26（E580）；SRC_DEM_012、SRC_PERF_009 不動",
        "紀錄",
        "Load_Bearing 頁 57 格中，Gov_Map 連到 SRC 的只有 7 筆（SRC_DEM_014、SRC_PERF_041、SRC_PERF_009、SRC_PERF_036、SRC_PERF_037、SRC_DEM_001、SRC_DEM_012）；其餘 50 格是 Assumed，沒有外部來源可讀。"
        "SRC_DEM_012（ChatGPT 每日 2.5B 提示）維持 2：未開原報導，多家媒體一致轉述「OpenAI 告知 Axios」，本質是公司經媒體轉述（二手），補讀原報導也不會到 1。"
        "SRC_PERF_009（InferenceX GB300 9,342.1）維持 2：值是 chat 端由原始資料內插的 Derived 值，網頁是互動圖表，補讀不改等級；缺第二來源（W1）照舊。"
        "範圍限制：其餘約 255 筆未寫讀取方式的等級 1 紀錄與 6 筆二手標 1 紀錄（SRC_HW_014、SRC_DC_003、SRC_DC_004、SRC_PERF_088、SRC_PRC_001、SRC_DEM_011）未回溯，不得說成全庫已回溯",
        "已處理", "SRC_HW_067–070；SRC_DEM_001／014；SRC_PERF_036／037／041；SRC_MOD_055", DASH, 1, "中立", "紀錄｜v22.5 新增列"),
    _ev("E582", "vLLM 部落格 2026-11-12《DeepSeek-V4.1-Flash on Vera Rubin NVL72》：一架 Vera Rubin NVL72（vLLM、P/D 分離＋Wide-EP）在 SemiAnalysis AgentX 上每 GPU 1.7M tokens/s、每用戶 387 tokens/s，為 GB300 NVL72 的 58 倍；"
        "峰值吞吐 2.52M；單用戶 1,810 tokens/s；吞吐「counts cached input, uncached input and output tokens」，前綴命中率 96.5–97%；同頁相關文（2026-10-23）GB300 NVL72 同模型 954K tokens/s per GPU、P90 196 tokens/s per user",
        f"https://vllm.ai/blog/2026-11-12-deepseek-v41-flash-vera-rubin（Inferact and the vLLM Team，2026-11-12；內建瀏覽器讀全文）；證據檔 {EVD} 第 4 節",
        "Interested-party（vLLM／Inferact 軟體方一手；NVIDIA 提供早期機台並參與優化）", "不連結任何模型格（對照：IF_TokRack_*、IF_TokGW_*）",
        "TK 每架總 tok/s：Luna VR200 9.62M 對 GB300 3.99M＝2.41 倍", "vLLM 兩文約 1.8 倍（1.7M ÷ 954K；互動性 387 對 196 不同、token 口徑不同）；58 倍是在每用戶 387 tok/s 的比較點",
        "只登錄、不採用、不連結任何模型格",
        "口徑：(a) 吞吐含快取輸入，命中率約 97%，大部分 token 不需 prefill 計算；TK 的 IF_TokRack_*、IF_TokGW_* 是參考任務 P:D 下的總 token，口徑不同。"
        "(b) 58 倍是在每用戶 387 tok/s 的比較點，GB300 在該互動性已接近曲線尾端；兩文在各自報告點的比值約 1.8 倍，但互動性不同。"
        "(c) 立場：vLLM／Inferact 為軟體方，NVIDIA 提供早期機台並參與優化——利害關係方。"
        "與 TK 對照：方向一致、無法換算成 TK 口徑。58 倍不可用於 VR200 吞吐基準。等 SemiAnalysis AgentX 或 InferenceX 公開同互動性的 VR200／GB300 曲線時再做對帳。不新增 SRC 紀錄",
        "已處理", DASH, DASH, 1, "利害關係方", "只登錄（不採用）｜v22.5 新增列"),
]


def evidence_append(wb):
    ws = wb["DB_Evidence"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    n = 0
    for row in EVID:
        if row[0] in have:
            continue
        r = max(rr for rr in range(5, ws.max_row + 1) if ws.cell(rr, 1).value not in (None, "")) + 1
        for i, v in enumerate(row):
            put(ws, f"{chr(65 + i)}{r}", v, F_CALC, wrap=i in (2, 3, 4, 5, 6, 7, 8, 10, 14, 17))
        n += 1
    return n


def _decisions():
    return [[DEC_ID, V, "v22.5：承重輸入來源逐字補讀、Epoch GPT-6 Astra 改值 9.4e26、vLLM Vera Rubin 線索登錄、v22.4 文字待辦（不動任何 IF_／IFW_ 名稱）",
             "依據：" + DEC_BY + "。(1) Epoch：SRC_MOD_055 值欄 1.0001e27 → 9.4e26（Epoch 資料集現值；低 5e26、高 2e27 不變；等級 2 → 1；改值日期不明，在 10-07 與 12-06 之間）；原值、原出處、原等級、原備註句逐字留在 W 欄格末；"
             "現行說明文字（Cap_In A290／G294–G296、L1 C66／C108–C110／U108–U110）只改數字，原句留在格末；歷史紀錄（README B5、Gov_Map N 欄、Decisions D116／D195、DB_Evidence E006／E248）不改。"
             "影響只有外部對照列：L1_PretrainFLOP_Astra_Ext 1.0001e27 → 9.4e26；L1_AstraExtTok_180B／400B／800B 926.0／416.7／208.4 → 約 870.4／391.7／195.8 T；J8 缺口約 0.068 → 0.073，方向不變（E580）。"
             "(2) 承重輸入來源逐字補讀（12 筆，E581）：SRC_HW_067–070 等級 2 → 1（NVIDIA、Lenovo 頁規格表逐字相符）；SRC_DEM_001／014、SRC_PERF_036／037／041 維持 1，W 欄補逐字複核句；SRC_DEM_012、SRC_PERF_009 不動（二手轉述；Derived 內插值）。"
             "(3) vLLM 2026-11-12 Vera Rubin NVL72 文只登錄（E582），不採用、不連結任何模型格、不新增 SRC 紀錄。"
             "(4) v22.4 文字待辦：SRC_Price W82–W93 刪去與 N 欄已改相矛盾的「原一手／二手欄（N）未改；」；Decisions SL73-01 的 081–089／090–092 句改寫為分項句（原句留在格末）；DB_Evidence E567 來源等級欄 2 → 1（與 E577 一致；原值留在說明欄）；SL74-01 影響位置補列。"
             "(5) 限制：Epoch 改值日期不明；vLLM 不採用；其餘約 255 筆未寫讀取方式的等級 1 紀錄與 6 筆二手標 1 紀錄未回溯（docs/stage2_source_check_rules.md G0-7a 末句）。"
             "(6) 不動：全部 IF_／IFW_ 名稱；除上列 5 個 L1_ 名稱外的全部 L1_ 名稱；Calib、Spec_Rack、Price_Frontier、Interface 所有數值格。",
             DATE, DEC_BY, "v22.5 已建",
             "SRC_Model C59／J59／K59／W59（SRC_MOD_055）；SRC_HW K／J／W（067–070）；SRC_Demand W（001／014）、SRC_Perf W（036／037／041）；SRC_Price W82–W93；Cap_In A290／G294–G296；L1 C66／C108–C110／U108–U110；"
             "DB_Evidence E580–E582、P459（E567）；Decisions D360（SL73-01）、H361（SL74-01）、SL75-01；README；Load_Bearing!C3；docs/stage2_source_check_rules.md",
             WO, "否"]]


def decisions_append(wb):
    import v1410
    ws = wb["Decisions"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    return v1410.decisions_append(wb, [x for x in _decisions() if x[0] not in have])


# ================================================================== D: v22.4 text to-dos
PRC_SENT = "原一手／二手欄（N）未改；"
SL73_OLD = "其餘 SRC_CAP_024–042、SRC_PRC_081–089 於 v22.4 升 1、090–092 於 v22.4 改 2"
SL73_NEW = "其餘 SRC_CAP_024–042 不變；SRC_PRC_081–089 於 v22.4 升 1；090–092 於 v22.4 改 2"
SL73_MARK = "｜原句（v22.4）："
SL74_ADD = "；SRC_Price N／S 欄；SRC_DC、SRC_Perf J／N 欄；DB_Evidence E567"
E567_MARK = f"｜{V} 來源等級欄（P）2 → 1"


def v224_todos(wb):
    log = []
    ws = wb["SRC_Price"]
    for i in range(78, 90):
        r = _find(ws, f"SRC_PRC_{i:03d}")
        s = str(ws.cell(r, 23).value)
        if PRC_SENT in s:
            assert s.count(PRC_SENT) == 1, (i, s.count(PRC_SENT))
            ws.cell(r, 23).value = s.replace(PRC_SENT, "", 1)
            log.append(f"{V} SRC_Price!W{r} (SRC_PRC_{i:03d})")
    d = wb["Decisions"]
    for r in range(5, d.max_row + 1):
        if d.cell(r, 1).value == "SL73-01":
            s = str(d.cell(r, 4).value)
            if SL73_OLD in s and SL73_MARK not in s:
                d.cell(r, 4).value = s.replace(SL73_OLD, SL73_NEW, 1) + SL73_MARK + "「" + SL73_OLD + "」"
                log.append(f"{V} Decisions!D{r} (SL73-01)")
        if d.cell(r, 1).value == "SL74-01":
            s = str(d.cell(r, 8).value)
            if SL74_ADD not in s:
                d.cell(r, 8).value = s + SL74_ADD
                log.append(f"{V} Decisions!H{r} (SL74-01)")
    db = wb["DB_Evidence"]
    for r in range(5, db.max_row + 1):
        if db.cell(r, 1).value == "E567" and db.cell(r, 16).value == 2:
            db.cell(r, 16).value = 1
            db.cell(r, 11).value = str(db.cell(r, 11).value) + f"{E567_MARK}（官方定價頁 2026-12-06 逐字讀取，與 E577 一致；原值 2 保留於此；Decisions {DEC_ID}）"
            log.append(f"{V} DB_Evidence!P{r} (E567)")
    return log


def apply(wb, append_text):
    log = {"epoch": epoch(wb), "current_text": current_text(wb), "load_bearing_sources": load_bearing_sources(wb, append_text)}
    log["v224_todos"] = v224_todos(wb)
    log["evidence"] = evidence_append(wb)
    log["decisions"] = decisions_append(wb)
    return log


# ================================================================== Load_Bearing!C3, README
def load_bearing_date(wb):
    ws = wb["Load_Bearing"]
    assert str(ws["A3"].value).startswith("建置日"), ws["A3"].value
    d = VERSION.split("_", 1)[0]
    put(ws, "C3", f"{d[:4]}-{d[4:6]}-{d[6:]}", F_CALC)


_prev = v22400.README_VERSION.split("_Tokenomics_", 1)[1]
README_VERSION = (VERSION + "（次版，底版 v22.4：" + WO + "——v22.5：承重輸入來源 2026-12-06 內建瀏覽器逐字補讀（SRC_HW_067–070 → 1 級；SRC_DEM_001／014、SRC_PERF_036／037／041 維持 1 並補複核句）；"
                  "Epoch GPT-6 Astra 訓練算力改值 SRC_MOD_055 1.0001e27 → 9.4e26（等級 1；原值留在備註欄；只影響外部對照列 L1_PretrainFLOP_Astra_Ext 與 L1_AstraExtTok_180B／400B／800B，"
                  "全部 IF_／IFW_ 名稱 0 變動）；vLLM Vera Rubin 線索 E582（只登錄）；v22.4 文字待辦；DB_Evidence E580–E582；Decisions SL75-01。）以下為 " + _prev)
README_TITLE = V + v22400.README_TITLE[len(v22400.V):]
