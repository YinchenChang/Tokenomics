"""段 E2：Sens_Train 頁（訓練敏感度）搬成文字模組 sens_train；由 Sens_Perf、Sens_Train 推出的 L1 格就地翻成算式
（搬家用；不改任何數值）。

用法：python3 tools/textdb_extract_e2.py [活頁簿路徑]

一、Sens_Train 的版面：C:AH 共 32 欄＝16 個情境 × 2 個層級（每組左 Sol、右 Astra；世代一律 VR200）。
第 10–129 列與 Training 頁同一列、同一條公式，只有「該情境改動的輸入」不同：
  - 黃底藍字常數（第 13、17、30、64、119 列共 18 格）；
  - 第 8 列的情境倍數（8 格常數），乘在第 53 列（RL rollout token）或第 93 列（合成資料 token）；
  - 第 10 列的 NVFP4 情境改讀 Spec_Rack 第 41 列；第 59–62 列的 FP8 rollout 情境改讀 Perf_Batch 的 W、X 欄。
第 131–133 列是對基準情境（同層級）的比值。
折法：兩個維度 stscn（情境，16 鍵）× sttier（Sol、Astra；對應到 tier、gen=VR200 與 perf_batch_fp8 的 pbx），
每一列折成一條算式：
  - 與 Training 同一條公式的計算列 → `@training.名稱`（沿用 training 的算式文字，名稱在本模組解析）；
  - 連結上游頁的列 → 跨模組引用（training 的 Train_In 輸入、spec_rack、dc_cost、arch、tech_registry、inputs_global、
    perf_batch、perf_batch_fp8）；該列有情境常數時包一層 where(情境, 情境常數, 上游值)；
  - 教師層級、生成層級查表的四列（第 84、85、95、96 列）：training 的同名算式把 pb_ 名稱換成 perf_batch 的名稱
    （這四列在 FP8 情境仍讀 Perf_Batch 的 C:V 欄，所以不能與第 59–62 列共用名稱）。
本頁不讀任何尚未搬家的頁，沒有凍結格。

二、L1 上由敏感度頁推出的格（不另成頁模組；算式跟著來源走）：
  - 模組 sens_perf_l1：L1 第 60 列（VR200 ÷ GB300 的每 GW 產出比：基準、低、高、外部對照）、
    第 98 列（收入持平的年價格變化率）、第 101 列（回本餘裕持平的年價格變化率）。
    這些格同時讀 sens_perf、alloc（不可達文字）、cap_in（世代間隔）、dc_cost、perf；alloc 排在 sens_perf 之後，
    而已經同時讀它們的 cap_in_b、alloc_in_b 本段不得修改，所以另立一個排在最後的小模組（比照 cap_in_px、cap_in_b 的做法）。
  - 模組 sens_train：L1 第 34 列的低、高（1 ÷ 研發倍數情境值）。L1 第 32、33 列的低、高只是轉接 Sens_Train 的格，
    名稱對照工具會一路追到，不用另寫算式。

產出：
  data/inputs/sens_train.csv、data/formulas/sens_train.csv、data/names/sens_train.csv
  data/formulas/sens_perf_l1.csv、data/names/sens_perf_l1.csv、data/inputs/sens_perf_l1.csv（只有欄名，沒有輸入）
  data/dims.csv、data/modules.csv、data/names/_sheet_owner.csv   只在檔尾追加缺少的列
  tests/calc/textdb_e2_cellmap.csv   每一格 → 模組、name、維度鍵、狀態

寫檔前的核對（任何一項不成立就停，不寫檔）：
  1. Sens_Train 每一列每一欄的公式，把自己的欄名換掉後與同列 C 欄逐字相同（常數格與列明的情境格除外）；
  2. 第 10–129 列 C 欄的公式與 Training 頁同列 C 欄逐字相同（僅欄名不同）；
  3. 世代索引（第 6 列）＝VR200 的順序；層級索引（第 7 列）＝Sol、Astra；
  4. L1 各格的公式與本檔列的原算式逐字相同。
本檔只含位址表（列號、名稱、情境鍵）與上游名稱，不含任何參數值；所有數值都從活頁簿讀出。
"""
import csv
import os
import re
import sys

import openpyxl
from openpyxl.utils import get_column_letter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
from textdb_extract_perf import append_dims, clean  # noqa: E402
from textdb_extract_2d2 import set_rows  # noqa: E402
from textdb_extract_sensperf import is_formula, norm, read_rows, write_csv  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER, TODAY, SEG = "v22.6", "2026-12-12", "段 E2"
PAGE, MOD, MOD_L1 = "Sens_Train", "sens_train", "sens_perf_l1"
DIMS = "stscn,sttier"
FIRST_COL, LAST_COL = 3, 34                  # C:AH
TIER_BY_INDEX = {1: "Luna", 2: "Sol", 3: "Astra", 4: "Terra"}   # v22.6 Arch 的層級索引
STTIER = ["Sol", "Astra"]                    # 每組左、右欄
GEN = "VR200"
PBX = {"Sol": "VR200_Sol_fp8", "Astra": "VR200_Astra_fp8"}       # perf_batch_fp8 的維度鍵（段 1F）
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_e2_cellmap.csv")

# 情境鍵（依第 3 列由左到右；標籤從活頁簿讀）
SCN_KEYS = ["base", "mfu018", "mfu035", "nvfp4_peak", "pre_tok_x05", "pre_tok_x167", "rl_tok_x03", "rl_tok_x3",
            "roll_eff060", "roll_eff095", "roll_fp8", "synth_x0", "synth_x3", "rd_mult44", "rd_mult104", "goodput080"]


def hook(h):
    return f"tech_registry.tr_hook_mult[hook={h}]"


# 連結上游頁的列：列號 → 上游值的算式（跨模組引用）。名稱取 tests/calc/training_rowmap.csv（與 training 同名）。
LINK = {
    10: "spec_rack.sr_fp8_pf", 11: hook("H_TPK"), 13: "training.mfu_pre_base", 14: "training.mfu_gen_mult",
    15: hook("H_MFU"), 17: "training.goodput",
    18: "dc_cost.dcc_gpus / inputs_global.ig_ctl_gw",
    19: "dc_cost.dcc_gpu_hr_econ[cost=Base]", 20: "dc_cost.dcc_gpu_hr_acct[cost=Base]",
    22: "arch.ar_active_params * spec_rack.sr_scale_gen",
    23: "arch.ar_attn_flops_per_tok", 24: "arch.ar_full_attn_frac", 25: "arch.ar_full_attn_span",
    26: "arch.ar_other_compress", 27: "arch.ar_other_window", 28: hook("H_FLOP"), 30: hook("H_TOK"),
    32: "training.pre_seq_len", 38: "training.lc_tokens", 39: "training.lc_seq_len",
    45: "training.sft_tokens", 46: "training.sft_seq_len", 50: "training.sft_mfu_coef",
    53: "training.rl_rollout_out_tokens", 54: "training.rl_sample_isl", 55: "training.rl_sample_osl",
    57: "training.grpo_group",
    59: "perf_batch.gpu_s_per_m_decode", 60: "perf_batch.gpu_s_per_m_prefill",
    61: "perf_batch.flops_decode_g", 62: "perf_batch.flops_prefill_g",
    63: hook("H_ROLL"), 64: "training.rollout_eff_base * h_roll",
    71: "training.rl_trainer_mfu_coef", 73: "training.ref_model_fwd",
    81: "training.distill_out_tokens", 82: "training.teacher_tier",
    93: "training.synth_tokens", 94: "training.synth_tier", 99: "training.eval_tokens",
    119: "training.rd_mult",
}
# 情境改讀另一格的列：列號 → {情境鍵: (算式, 活頁簿公式樣式；{c}＝自己的欄、{C}＝同一欄的欄名)}
ALT = {
    10: {"nvfp4_peak": ("spec_rack.sr_nvfp4_train_pf", "=INDEX(Spec_Rack!$C$41:$G$41,{c}$6)")},
    53: {k: ("training.rl_rollout_out_tokens * scn_mult_" + k, "=INDEX(Train_In!$C$34:$F$34,{c}$7)*{c}$8")
         for k in ("rl_tok_x03", "rl_tok_x3")},
    59: {"roll_fp8": ("perf_batch_fp8.gpu_s_per_m_decode", "=Perf_Batch!{C}103")},
    60: {"roll_fp8": ("perf_batch_fp8.gpu_s_per_m_prefill", "=Perf_Batch!{C}101")},
    61: {"roll_fp8": ("perf_batch_fp8.flops_decode_g", "=Perf_Batch!{C}65")},
    62: {"roll_fp8": ("perf_batch_fp8.flops_prefill_g", "=Perf_Batch!{C}67")},
    93: {k: ("training.synth_tokens * scn_mult_" + k, "=INDEX(Train_In!$C$37:$F$37,{c}$7)*{c}$8")
         for k in ("synth_x0", "synth_x3")},
}
FP8_COLS = {"Sol": "W", "Astra": "X"}        # 第 59–62 列 FP8 情境讀 Perf_Batch 的欄（核對用）
# 查表列：training 的同名算式把 pb_ 名稱換成 perf_batch 的名稱（FP8 情境仍讀 Perf_Batch 的 C:V 欄）
LOOKUP = {84: ("pb_gpu_s_per_m_prefill", "perf_batch.gpu_s_per_m_prefill"),
          85: ("pb_flops_prefill_g", "perf_batch.flops_prefill_g"),
          95: ("pb_gpu_s_per_m_decode", "perf_batch.gpu_s_per_m_decode"),
          96: ("pb_flops_decode_g", "perf_batch.flops_decode_g")}
# 上游值或 training 的中間算式（不是 Sens_Train 的一列）：供沿用的 training 算式以同名讀取。(名稱, 維度, 算式, 單位, 說明)
HELPERS = [
    ("pre_tokens_base", "tier", "training.pre_tokens_base", "T", "Train_In 第 25 列（供第 31 列）"),
    ("rl_trainer_idle_frac", "", "training.rl_trainer_idle_frac", "%",
     "trainer 等資料的閒置比例（段 1E 新增的 training 輸入；v22.6 基線＝0；供第 72 列）"),
    ("rl_trainer_gpuh_eff", DIMS, "@training.rl_trainer_gpuh_eff", "GPU-hr",
     "trainer 有效 GPU 小時（training 段 1E 起的中間算式；即 v22.6 第 72 列的算式；供第 72 列）"),
]
# 第 131–133 列：對基準情境（同層級）的比值。列號 → (名稱, 分子名稱)
RATIO = {131: ("final_gpuh_vs_base", "final_gpuh"), 132: ("prog_gpuh_vs_base", "prog_gpuh"),
         133: ("post_share_gpuh_vs_base", "post_share_gpuh")}
RATIO_ROW = {131: 106, 132: 120, 133: 111}
RATIO_XL = '=IF(AND(ISNUMBER({c}{r}),ISNUMBER(${b}${r})),{c}{r}/${b}${r},"SLO 不可達")'
BASE_COL = {"Sol": "C", "Astra": "D"}

# ---------------------------------------------------------------- L1 上的格
U = "alloc.al_unavail_txt"
TG = "perf.tok_gw_year[chip={g}, tier=Sol]"
SP = "sens_perf.tok_gw_year[spscn={s}, hgen={g}]"
HOLD = "dc_cost.dcc_hold_econ_per_gw[gen={g}, cost=Base]"
R, RLO, RHI = "l1_tok_gen_ratio_vr200", "l1_tok_gen_ratio_vr200_lo", "l1_tok_gen_ratio_vr200_hi"
G, GLO, GHI = "cap_in.cap_gengap_vr200", "cap_in.cap_gengap_vr200_lo", "cap_in.cap_gengap_vr200_hi"
HV, HG = HOLD.format(g="VR200"), HOLD.format(g="GB300")


def _ratio(num, den):
    return f"where(isnum({den}), where({den} > 0, {num} / {den}, {U}), {U})"


def _rev(fn):
    return (f"where(and(isnum({RLO}), isnum({RHI}), isnum({GLO}), isnum({GHI})), "
            f"where(and({RLO} > 0, {RHI} > 0, {GLO} > 0, {GHI} > 0), "
            f"{fn}({RLO} ^ (-1 / {GLO}) - 1, {RHI} ^ (-1 / {GHI}) - 1), {U}), {U})")


def _pay(fn):
    return (f"where(and(isnum({RLO}), isnum({RHI}), isnum({GLO}), isnum({GHI}), isnum({HV}), isnum({HG})), "
            f"where(and({RLO} > 0, {RHI} > 0, {GLO} > 0, {GHI} > 0, {HG} > 0), "
            f"{fn}(({HV} / {HG} / {RLO}) ^ (1 / {GLO}) - 1, ({HV} / {HG} / {RHI}) ^ (1 / {GHI}) - 1), {U}), {U})")


_XL_REV = ("=IF(AND(ISNUMBER(L1_TokMW_Gen_ratio_VR200_Lo),ISNUMBER(L1_TokMW_Gen_ratio_VR200_Hi),ISNUMBER(CAP_GenGap_VR200_Lo),"
           "ISNUMBER(CAP_GenGap_VR200_Hi)),IF(AND(L1_TokMW_Gen_ratio_VR200_Lo>0,L1_TokMW_Gen_ratio_VR200_Hi>0,"
           "CAP_GenGap_VR200_Lo>0,CAP_GenGap_VR200_Hi>0),{fn}(L1_TokMW_Gen_ratio_VR200_Lo^(-1/CAP_GenGap_VR200_Lo)-1,"
           "L1_TokMW_Gen_ratio_VR200_Hi^(-1/CAP_GenGap_VR200_Hi)-1),AL_UnavailTxt),AL_UnavailTxt)")
_XL_PAY = ("=IF(AND(ISNUMBER(L1_TokMW_Gen_ratio_VR200_Lo),ISNUMBER(L1_TokMW_Gen_ratio_VR200_Hi),ISNUMBER(CAP_GenGap_VR200_Lo),"
           "ISNUMBER(CAP_GenGap_VR200_Hi),ISNUMBER(L1_HoldEconMW_VR200),ISNUMBER(L1_HoldEconMW_GB300)),"
           "IF(AND(L1_TokMW_Gen_ratio_VR200_Lo>0,L1_TokMW_Gen_ratio_VR200_Hi>0,CAP_GenGap_VR200_Lo>0,CAP_GenGap_VR200_Hi>0,"
           "L1_HoldEconMW_GB300>0),{fn}((L1_HoldEconMW_VR200/L1_HoldEconMW_GB300/L1_TokMW_Gen_ratio_VR200_Lo)^(1/CAP_GenGap_VR200_Lo)-1,"
           "(L1_HoldEconMW_VR200/L1_HoldEconMW_GB300/L1_TokMW_Gen_ratio_VR200_Hi)^(1/CAP_GenGap_VR200_Hi)-1),AL_UnavailTxt),AL_UnavailTxt)")

# (模組, 名稱, 算式, [L1 的格…], 活頁簿原算式, 說明)
L1_FORMULAS = [
    (MOD_L1, R, _ratio(TG.format(g="VR200"), TG.format(g="GB300")), ["D60"],
     "=IF(ISNUMBER(INDEX(IF_TokGW_Sol,1,8)),IF(INDEX(IF_TokGW_Sol,1,8)>0,INDEX(IF_TokGW_Sol,1,11)/INDEX(IF_TokGW_Sol,1,8),AL_UnavailTxt),AL_UnavailTxt)",
     "相鄰世代每 GW 總產出比 VR200 ÷ GB300（Sol）的基準：讀 perf 的每 GW 年產出（基準成本欄；與 alloc 的 GB200、GB300 兩列同一寫法）"),
    (MOD_L1, RLO, _ratio(SP.format(s="vr_etad_x05", g="VR200"), SP.format(s="vr_etad_x05", g="GB300")), ["E60"],
     "=IF(ISNUMBER(Sens_Perf!$F$98),IF(Sens_Perf!$F$98>0,Sens_Perf!$E$98/Sens_Perf!$F$98,AL_UnavailTxt),AL_UnavailTxt)",
     "同上的低端：Sens_Perf「VR η_d ×0.5」情境的 VR200 ÷ GB300"),
    (MOD_L1, RHI, _ratio(SP.format(s="vr_etad_x15", g="VR200"), SP.format(s="vr_etad_x15", g="GB300")), ["F60"],
     "=IF(ISNUMBER(Sens_Perf!$H$98),IF(Sens_Perf!$H$98>0,Sens_Perf!$G$98/Sens_Perf!$H$98,AL_UnavailTxt),AL_UnavailTxt)",
     "同上的高端：Sens_Perf「VR η_d ×1.5」情境的 VR200 ÷ GB300"),
    (MOD_L1, "l1_tok_gen_ratio_vr200_ext",
     "calib_v22.cal_src_perf_027 / calib_v22.cal_src_perf_028 * (dc_cost.dcc_racks[gen=VR200] / inputs_global.ig_ctl_gw)"
     " / (dc_cost.dcc_racks[gen=GB300] / inputs_global.ig_ctl_gw)", ["M60", "N60"],
     "=SRC_PERF_027/SRC_PERF_028*INDEX(IF_RacksPerGW,1,11)/INDEX(IF_RacksPerGW,1,8)",
     "同上的外部對照（外部低、外部高同一條公式）：兩個 MLPerf 提交值的比 × 每 GW 機架數比；SRC_PERF_027、028 讀 calib_v22 輸入表已有的同一格，"
     "每 GW 機架數的寫法同 alloc.l1_tok_gen_ratio_gb300_ext"),
    (MOD_L1, "l1_gen_px_thr_rev_vr200",
     f"where(and(isnum({R}), isnum({G})), where(and({R} > 0, {G} > 0), {R} ^ (-1 / {G}) - 1, {U}), {U})", ["D98"],
     "=IF(AND(ISNUMBER(L1_TokMW_Gen_ratio_VR200),ISNUMBER(CAP_GenGap_VR200)),IF(AND(L1_TokMW_Gen_ratio_VR200>0,CAP_GenGap_VR200>0),"
     "L1_TokMW_Gen_ratio_VR200^(-1/CAP_GenGap_VR200)-1,AL_UnavailTxt),AL_UnavailTxt)",
     "世代每 MW 收入持平所需的年價格變化率（GB300→VR200）＝產出比 ^（−1 ÷ 世代間隔年數）− 1"),
    (MOD_L1, "l1_gen_px_thr_rev_vr200_lo", _rev("min"), ["E98"], _XL_REV.format(fn="MIN"),
     "同上的低端：兩個端點組合（產出比低端＋間隔低端、產出比高端＋間隔高端）中較小者"),
    (MOD_L1, "l1_gen_px_thr_rev_vr200_hi", _rev("max"), ["F98"], _XL_REV.format(fn="MAX"),
     "同上的高端：兩個端點組合中較大者"),
    (MOD_L1, "l1_gen_px_thr_pay_vr200",
     f"where(and(isnum({R}), isnum({G}), isnum({HV}), isnum({HG})), where(and({R} > 0, {G} > 0, {HG} > 0), "
     f"({HV} / {HG} / {R}) ^ (1 / {G}) - 1, {U}), {U})", ["D101"],
     "=IF(AND(ISNUMBER(L1_TokMW_Gen_ratio_VR200),ISNUMBER(CAP_GenGap_VR200),ISNUMBER(L1_HoldEconMW_VR200),ISNUMBER(L1_HoldEconMW_GB300)),"
     "IF(AND(L1_TokMW_Gen_ratio_VR200>0,CAP_GenGap_VR200>0,L1_HoldEconMW_GB300>0),"
     "(L1_HoldEconMW_VR200/L1_HoldEconMW_GB300/L1_TokMW_Gen_ratio_VR200)^(1/CAP_GenGap_VR200)-1,AL_UnavailTxt),AL_UnavailTxt)",
     "世代回本餘裕持平所需的年價格變化率（GB300→VR200）＝（持有成本比 ÷ 產出比）^（1 ÷ 世代間隔年數）− 1；持有成本取基準成本情境"),
    (MOD_L1, "l1_gen_px_thr_pay_vr200_lo", _pay("min"), ["E101"], _XL_PAY.format(fn="MIN"),
     "同上的低端：兩個端點組合中較小者（持有成本比取基準）"),
    (MOD_L1, "l1_gen_px_thr_pay_vr200_hi", _pay("max"), ["F101"], _XL_PAY.format(fn="MAX"),
     "同上的高端：兩個端點組合中較大者（持有成本比取基準）"),
    (MOD, "l1_final_train_share_lo", "1 / rd_mult[stscn=rd_mult104, sttier=Sol]", ["E34"], "=1/Sens_Train!$AE$119",
     "L1 最終訓練占研發計畫的低端＝1 ÷「研發倍數 10.4」情境值（L1_FinalTrainShare 不在下游名稱清單）"),
    (MOD, "l1_final_train_share_hi", "1 / rd_mult[stscn=rd_mult44, sttier=Sol]", ["F34"], "=1/Sens_Train!$AC$119",
     "L1 最終訓練占研發計畫的高端＝1 ÷「研發倍數 4.4」情境值（L1_FinalTrainShare 不在下游名稱清單）"),
]
L1_NONE = ["M98", "N98", "M101", "N101"]       # 文字常數「—」（沒有外部對照）→ cap_in_px.l1_ext_none（段 A 的文字常值）
EXT_NONE = ("cap_in_px", "l1_ext_none")
L1_NAMES = [   # 下游名稱 → sens_perf_l1 的名稱
    ("L1_TokMW_Gen_ratio_VR200", R, "D60"), ("L1_TokMW_Gen_ratio_VR200_Lo", RLO, "E60"),
    ("L1_TokMW_Gen_ratio_VR200_Hi", RHI, "F60"),
    ("L1_GenPxThr_Rev_VR200", "l1_gen_px_thr_rev_vr200", "D98"),
    ("L1_GenPxThr_Rev_VR200_Lo", "l1_gen_px_thr_rev_vr200_lo", "E98"),
    ("L1_GenPxThr_Rev_VR200_Hi", "l1_gen_px_thr_rev_vr200_hi", "F98"),
    ("L1_GenPxThr_Pay_VR200", "l1_gen_px_thr_pay_vr200", "D101"),
    ("L1_GenPxThr_Pay_VR200_Lo", "l1_gen_px_thr_pay_vr200_lo", "E101"),
    ("L1_GenPxThr_Pay_VR200_Hi", "l1_gen_px_thr_pay_vr200_hi", "F101"),
]

MOD_NOTE = ("v22.6 Sens_Train 頁搬家（段 E2）：訓練敏感度，16 個情境 × Sol、Astra（VR200；維度 stscn × sttier）；"
            "與 Training 同一條公式的列以 @training.名稱 沿用算式，上游以跨模組引用讀取 training（Train_In 輸入）、spec_rack、dc_cost、"
            "arch、tech_registry、inputs_global、perf_batch、perf_batch_fp8（FP8 rollout 情境）；情境改動的常數在 sens_train.csv；"
            "另含 L1 第 34 列低、高兩格；不讀橋接檔")
MOD_L1_NOTE = ("v22.6 L1 頁上由 Sens_Perf 推出的格（段 E2）：VR200 ÷ GB300 每 GW 產出比（第 60 列）與世代價格門檻（第 98、101 列）；"
               "讀 sens_perf、perf、alloc（不可達文字）、cap_in（世代間隔）、dc_cost、calib_v22（SRC 值）、inputs_global；"
               "排在 alloc 與 sens_perf 之後，所以不放 sens_perf；沒有輸入與橋接檔")
OWNER_NOTE = "段 E2（C:AH 共 32 欄＝16 情境 × Sol、Astra，VR200；沒有凍結格）"
INPUT_HDR = ["name", "sttier", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
FORMULA_HDR = ["name", "dims", "expr", "unit", "note_zh"]
NAMES_HDR = ["ext_name", "name", "select", "note_zh"]
CELLMAP_HDR = ["module", "sheet", "cell", "name", "coords", "status", "note_zh"]


def build(wb_path):
    wbf = openpyxl.load_workbook(wb_path)
    ws, tr, l1 = wbf[PAGE], wbf["Training"], wbf["L1"]
    rowmap = {int(r["training_row"]): r["name"] for r in read_rows(os.path.join(REPO, "tests", "calc", "training_rowmap.csv"))
              if r["kind"] == "data"}
    tform = {r["name"]: r for r in read_rows(os.path.join(REPO, "data", "formulas", "training.csv"))}
    dims = read_rows(os.path.join(REPO, "data", "dims.csv"))
    gen_order = {r["key"]: int(float(r["order"])) for r in dims if r["dim"] == "gen"}
    errs = []

    # ---------------- 欄 → (情境, 層級)
    cols, scn_label = {}, {}
    assert (LAST_COL - FIRST_COL + 1) == 2 * len(SCN_KEYS)
    for i, key in enumerate(SCN_KEYS):
        left = FIRST_COL + 2 * i
        scn_label[key] = clean(ws.cell(3, left).value)
        if not scn_label[key]:
            errs.append(f"第 3 列 {get_column_letter(left)} 欄沒有情境標籤")
        for j, t in enumerate(STTIER):
            c = left + j
            cols[c] = (key, t)
            if ws.cell(6, c).value != gen_order[GEN]:
                errs.append(f"{get_column_letter(c)}6 世代索引 {ws.cell(6, c).value} ≠ {GEN} 的順序 {gen_order[GEN]}")
            if TIER_BY_INDEX.get(ws.cell(7, c).value) != t:
                errs.append(f"{get_column_letter(c)}7 層級索引 {ws.cell(7, c).value} 不是 {t}")

    def coords(c):
        k, t = cols[c]
        return f"stscn={k};sttier={t}"

    def scn_const(name, row, unit, short, link_note):
        """該列的常數格 → 輸入列與對照；回傳 {情境鍵: 輸入名稱}。"""
        by_scn = {}
        for c in cols:
            v = ws.cell(row, c).value
            if v is None or is_formula(v) or isinstance(v, str):
                continue
            by_scn.setdefault(cols[c][0], {})[cols[c][1]] = (c, v)
        out = {}
        for k in [k for k in SCN_KEYS if k in by_scn]:
            cells = by_scn[k]
            if len(cells) != len(STTIER):
                errs.append(f"第 {row} 列情境 {k} 只改了一欄")
            iname = f"{name}_{k}"
            out[k] = iname
            for t, (c, v) in cells.items():
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    errs.append(f"{get_column_letter(c)}{row} 不是數值常數：{v!r}")
                inputs.append([iname, t, repr(float(v)), unit, "", "", "", f"{VER} 活頁簿 {PAGE}!{get_column_letter(c)}{row}", "",
                               f"情境「{scn_label[k]}」改動的輸入（黃底藍字常數；{short}）；{link_note}；Sens_Train 沒有標記欄，tag 留空"])
                cellmap.append([MOD, PAGE, f"{get_column_letter(c)}{row}", iname, f"sttier={t}", "input", coords(c)])
        return out

    inputs, formulas, cellmap = [], [], []

    # ---------------- 表頭與索引列
    for c in cols:
        L = get_column_letter(c)
        k, t = cols[c]
        cellmap.append([MOD, PAGE, f"{L}4", "", coords(c), "label", f"dims:gen:{GEN}"])
        cellmap.append([MOD, PAGE, f"{L}5", "", coords(c), "label", f"dims:tier:{t}"])
        cellmap.append([MOD, PAGE, f"{L}6", "", coords(c), "index", "gen_order"])
        cellmap.append([MOD, PAGE, f"{L}7", "", coords(c), "index", "tier_index"])
        if t == STTIER[0]:
            cellmap.append([MOD, PAGE, f"{L}3", "", f"stscn={k}", "label", f"dims:stscn:{k}"])

    # ---------------- 第 8 列：情境倍數（常數 8 格；其餘是文字「—」）
    mult = scn_const("scn_mult", 8, clean(ws.cell(8, 2).value), "情境倍數",
                     "乘在該情境改動的量上（第 53 列 RL rollout token 或第 93 列合成資料 token）")
    for c in cols:
        v = ws.cell(8, c).value
        if (cols[c][0] in mult) != (not isinstance(v, str)) or (isinstance(v, str) and v != "—"):
            errs.append(f"{get_column_letter(c)}8 不是預期的情境倍數或「—」：{v!r}")

    for name, hd, expr, unit, note in HELPERS:
        formulas.append([name, hd, expr, unit, f"上游值或中間算式（{note}），供沿用的 training 算式以同名讀取；不是 Sens_Train 的一列"])

    # ---------------- 第 10–129 列
    n_reuse = 0
    for row in range(10, 130):
        present = [c for c in cols if ws.cell(row, c).value is not None]
        if not present:
            continue
        if len(present) != len(cols):
            errs.append(f"第 {row} 列只有部分欄有值")
            continue
        name = rowmap.get(row)
        if name is None:
            errs.append(f"第 {row} 列在 training_rowmap.csv 找不到名稱")
            continue
        label, unit = clean(ws.cell(row, 1).value), clean(ws.cell(row, 2).value)
        short = re.split(r"[（(]", label)[0].strip() or label
        base_f = norm(ws.cell(row, FIRST_COL).value, "C")
        tr_c = tr.cell(row, 3).value
        if not (is_formula(tr_c) and norm(tr_c, "C") == base_f):
            errs.append(f"第 {row} 列 C 欄公式與 Training 同列不同：{base_f} vs {tr_c}")
        const = {c for c in cols if not is_formula(ws.cell(row, c).value)}
        alt = {c: ws.cell(row, c).value for c in cols if c not in const
               and norm(ws.cell(row, c).value, get_column_letter(c)) != base_f}
        # 情境改讀另一格：核對樣式
        want_alt = {}
        for k, (_, xl) in ALT.get(row, {}).items():
            for c in cols:
                if cols[c][0] == k:
                    want_alt[c] = xl.format(c=get_column_letter(c), C=get_column_letter(c))
                    if row in (59, 60, 61, 62) and get_column_letter(c) != FP8_COLS[cols[c][1]]:
                        errs.append(f"第 {row} 列 FP8 情境的 {cols[c][1]} 欄不是 {FP8_COLS[cols[c][1]]}")
        if alt != want_alt:
            errs.append(f"第 {row} 列的情境格與預期不符：{alt} vs {want_alt}")

        if row in LINK:
            expr = LINK[row]
            ov = scn_const(f"ov_{name}", row, unit, short, f"其他情境此列讀 {LINK[row]}") if const else {}
            scn_expr = dict(ov)
            scn_expr.update({k: e for k, (e, _) in ALT.get(row, {}).items()})
            for k in reversed([k for k in SCN_KEYS if k in scn_expr]):
                expr = f'where(stscn == "{k}", {scn_expr[k]}, {expr})'
            note = f"{short}。{VER} Sens_Train 第 {row} 列；連結上游（與 Training 同列同一條公式）"
            if ov:
                note += "；情境常數：" + "、".join(scn_label[k] for k in SCN_KEYS if k in ov)
            if row in ALT:
                note += "；情境改讀另一格：" + "、".join(scn_label[k] for k in ALT[row])
            if row in (53, 93):
                note += "（×第 8 列的情境倍數）"
            formulas.append([name, DIMS, expr, unit, note])
        elif row in LOOKUP:
            if const or alt:
                errs.append(f"第 {row} 列（查表列）有常數或不同公式的格")
            old, new = LOOKUP[row]
            src = tform[name]["expr"]
            if old not in src:
                errs.append(f"第 {row} 列 training.{name} 的算式沒有 {old}")
            formulas.append([name, DIMS, src.replace(old, new), unit,
                             f"{short}。{VER} Sens_Train 第 {row} 列；算式同 training.{name}，只把 {old} 換成 {new}"
                             "（依教師／生成層級索引查 Perf_Batch 的 C:V 欄；FP8 情境也讀 C:V 欄，所以不與第 59–62 列共用名稱）"])
        else:
            if const or alt:
                errs.append(f"第 {row} 列（沿用 training）有常數或不同公式的格")
            if name not in tform:
                errs.append(f"第 {row} 列 {name} 不是 training 的算式")
            n_reuse += 1
            formulas.append([name, DIMS, f"@training.{name}", unit,
                             f"{short}。{VER} Sens_Train 第 {row} 列；算式沿用 training.{name}（32 欄公式與 Training 同列逐字相同，僅欄名不同）"])
        for c in cols:
            if c not in const:
                cellmap.append([MOD, PAGE, f"{get_column_letter(c)}{row}", name, coords(c), "ok", ""])

    # ---------------- 第 131–133 列（對基準情境的比值）
    for row, (name, num) in RATIO.items():
        label, unit = clean(ws.cell(row, 1).value), clean(ws.cell(row, 2).value)
        for c in cols:
            L = get_column_letter(c)
            want = RATIO_XL.format(c=L, r=RATIO_ROW[row], b=BASE_COL[cols[c][1]])
            if ws.cell(row, c).value != want:
                errs.append(f"{L}{row} 公式與預期樣式不符：{ws.cell(row, c).value}")
            cellmap.append([MOD, PAGE, f"{L}{row}", name, coords(c), "ok", ""])
        if rowmap.get(RATIO_ROW[row]) != num:
            errs.append(f"第 {row} 列的分子列 {RATIO_ROW[row]} 不是 {num}")
        formulas.append([name, DIMS,
                         f'where(and(isnum({num}), isnum({num}[stscn=base])), {num} / {num}[stscn=base], "SLO 不可達")',
                         unit, f"{label}（同層級、對基準情境）。{VER} Sens_Train 第 {row} 列"])

    # ---------------- 沒對到的數值或公式格
    mapped = {r[2] for r in cellmap}
    for rw in ws.iter_rows():
        for cell in rw:
            v = cell.value
            if ((isinstance(v, (int, float)) and not isinstance(v, bool)) or is_formula(v)) and cell.coordinate not in mapped:
                errs.append(f"{cell.coordinate} 有數值或公式但沒有對應：{v!r}")

    # ---------------- L1 上的格
    l1_formulas = {MOD: [], MOD_L1: []}
    for mod, name, expr, cells, xl, what in L1_FORMULAS:
        for cell in cells:
            if l1[cell].value != xl:
                errs.append(f"L1!{cell} 公式與預期不符：{l1[cell].value}")
            first = cell == cells[0]
            cellmap.append([mod, "L1", cell, name, "", "face",
                            f"L1 上另有運算的格：公式已就地翻成 {mod}.{name}，算出的值須等於此格" if first
                            else f"重複格：內容同 {cells[0]}，同樣對到 {mod}.{name}"])
        r = int(re.sub(r"\D", "", cells[0]))
        l1_formulas[mod].append([name, "", expr, clean(l1[f"G{r}"].value),
                                 f"{VER} L1 {'、'.join(cells)}（L1 頁上另有運算的格，公式就地翻成算式，{SEG}）：{what}；原算式：{xl}"])
    for cell in L1_NONE:
        if l1[cell].value != "—":
            errs.append(f"L1!{cell} 不是文字常數「—」：{l1[cell].value!r}")
        cellmap.append([EXT_NONE[0], "L1", cell, EXT_NONE[1], "", "face",
                        f"L1 的文字常數格「—」（該列沒有外部對照）：對到 {EXT_NONE[0]}.{EXT_NONE[1]}（段 A 的文字常值），須逐字相同"])
    if errs:
        raise SystemExit("核對失敗，未寫檔：\n" + "\n".join(errs))

    formulas += l1_formulas[MOD]
    names = [[n, name, "", f"L1!{cell}（1 格；L1 頁上另有運算，公式已就地翻成算式，{SEG}）"] for n, name, cell in L1_NAMES]
    new_dims = [["stscn", k, i, scn_label[k],
                 f"{VER} Sens_Train 第 3 列 {get_column_letter(FIRST_COL + 2 * (i - 1))} 欄起兩欄（左 Sol、右 Astra；世代 VR200）", ""]
                for i, k in enumerate(SCN_KEYS, 1)]
    new_dims += [["sttier", t, i, next(r["label_zh"] for r in dims if r["dim"] == "tier" and r["key"] == t),
                  f"{VER} Sens_Train 每個情境的{'左' if i == 1 else '右'}欄（{t}；世代索引 {gen_order[GEN]}＝{GEN}）",
                  f"tier={t};gen={GEN};pbx={PBX[t]}"] for i, t in enumerate(STTIER, 1)]
    return dict(inputs=inputs, formulas=formulas, l1_formulas=l1_formulas[MOD_L1], names=names, cellmap=cellmap,
                dims=new_dims, n_reuse=n_reuse)


def main(argv):
    wb = argv[0] if argv else DEFAULT_WB
    out = build(wb)
    append_dims(os.path.join(REPO, "data", "dims.csv"), out["dims"])
    write_csv(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"), INPUT_HDR, out["inputs"])
    write_csv(os.path.join(REPO, "data", "formulas", f"{MOD}.csv"), FORMULA_HDR, out["formulas"])
    write_csv(os.path.join(REPO, "data", "names", f"{MOD}.csv"), NAMES_HDR, [])
    write_csv(os.path.join(REPO, "data", "inputs", f"{MOD_L1}.csv"), [h for h in INPUT_HDR if h != "sttier"], [])
    write_csv(os.path.join(REPO, "data", "formulas", f"{MOD_L1}.csv"), FORMULA_HDR, out["l1_formulas"])
    write_csv(os.path.join(REPO, "data", "names", f"{MOD_L1}.csv"), NAMES_HDR, sorted(out["names"]))
    write_csv(CELLMAP, CELLMAP_HDR, out["cellmap"])
    set_rows(os.path.join(REPO, "data", "modules.csv"), [(MOD, "", "", MOD_NOTE), (MOD_L1, "", "", MOD_L1_NOTE)], lambda r: r[0])
    set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"), [(PAGE, MOD, OWNER_NOTE)], lambda r: (r[0], r[1]))
    st = {}
    for r in out["cellmap"]:
        st[(r[1], r[5])] = st.get((r[1], r[5]), 0) + 1
    print(f"sens_train 算式 {len(out['formulas'])} 條（沿用 training {out['n_reuse']} 條）；情境常數 {len(out['inputs'])} 格；"
          f"sens_perf_l1 算式 {len(out['l1_formulas'])} 條、下游名稱 {len(out['names'])} 個；對照表 {st}")


if __name__ == "__main__":
    main(sys.argv[1:])
