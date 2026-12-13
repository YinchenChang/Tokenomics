"""區間端點重產（文字資料庫版；取代 tools/gen_ranges.py 的活頁簿重算）。

做法與 v22.6 的 gen_ranges.py 相同，只是計算器換成文字資料庫：
  1. 情境（data/gov/rng_scenarios.csv）：批次口徑 η_d 倍數的端點情境 hi、lo（GB200、Hopper）與 vr200_lo、vr200_hi（VR200），
     情境值讀 data/gov/gov_map.csv 的 low／high 欄（本檔不寫數字）；另有三個交叉角落只作檢查。
  2. 每個情境：把 repo 的 calc、tools、data、model/CURRENT 複製到暫存資料夾，只改情境列出的輸入值，
     在複本裡跑 tools/_rng_eval_worker.py，算出 rng_endpoints.csv 每一格的「基準（即時）」算式（live 欄）。
  3. 每一格的下限、上限＝該名稱兩個端點情境（batch：hi／lo；vr200：vr200_lo／vr200_hi，見 data/gov/rng_names.csv）
     值的較小、較大者。名稱與格的清單不變（契約不變）；新算出的端點寫回 rng_endpoints.csv 的 lo、hi 欄。
  4. 指紋（rng_fingerprint.csv）：有文字資料庫位置的格，recorded 改成現行值；沒有位置的格不動。
  5. rng_meta.csv：rng_version 仍為 model/CURRENT 的檔名主幹；另記 rng_source、rng_base_commit、rng_date。
  6. 下游讀的四個 RNG_ 名稱（RNG_IF_AllocQ1_Lo／_Hi、RNG_IF_AllocRDGW_Lo／_Hi）的值存在 data/inputs/alloc.csv
     （al_rng_*）；同步改成新端點（data/names/_interface_map.csv 的對照）。
data/gov/v22_6/：v22.6 活頁簿產生的端點、指紋、版本（凍結副本，供 --check --baseline 驗證方法）。
另寫 data/results/rng_regen.csv：每格改前、改後、基準值、兩情境值、交叉角落是否在端點內。
用法：python3 tools/textdb_ranges.py [--check]   （--check：重算並與現有檔比對，不寫檔）
"""
import argparse
import csv
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOV = os.path.join(REPO, "data", "gov")
REL_TOL, ABS_TOL = 1e-9, 1e-12


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def fmt(x):
    return repr(float(x)) if num(x) else str(x)


def scenarios():
    _, rows = read_csv(os.path.join(GOV, "rng_scenarios.csv"))
    _, gm = read_csv(os.path.join(GOV, "gov_map.csv"))
    gm = {r["gm_id"]: r for r in gm}
    out = {}
    for r in rows:
        out.setdefault(r["scenario"], {"role": r["role"], "set": []})
        out[r["scenario"]]["set"].append((r["input_file"], r["input_name"], r["input_key"], float(gm[r["gm_id"]][r["gm_field"]])))
    return out


def make_copy(dst):
    for d in ("calc", "tools", "data"):
        shutil.copytree(os.path.join(REPO, d), os.path.join(dst, d), ignore=shutil.ignore_patterns("__pycache__"))
    os.makedirs(os.path.join(dst, "model"))
    shutil.copy(os.path.join(REPO, "model", "CURRENT"), os.path.join(dst, "model", "CURRENT"))
    bl = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
    shutil.copytree(bl, os.path.join(dst, "tests", "calc", "baseline_v22_6"))


def set_input(root, fname, name, key, value):
    path = os.path.join(root, "data", "inputs", fname)
    header, rows = read_csv(path)
    kv = dict(x.split("=", 1) for x in key.split(";") if x)
    hit = [r for r in rows if r["name"] == name and all(r.get(k) == v for k, v in kv.items())]
    if len(hit) != 1:
        raise SystemExit(f"{fname}：{name} 應恰好一列，找到 {len(hit)} 列")
    hit[0]["value"] = repr(value)
    write_csv(path, header, rows)


BASELINE = False


def run(item):
    scen, spec = item
    tmp = tempfile.mkdtemp(prefix=f"rng_{scen}_")
    try:
        make_copy(tmp)
        for fname, name, key, v in spec["set"] if spec else []:
            set_input(tmp, fname, name, key, v)
        out = os.path.join(tmp, "out.json")
        env = dict(os.environ, CALC_LOAD_CACHE="0")
        subprocess.run([sys.executable, os.path.join(tmp, "tools", "_rng_eval_worker.py"), out] + (["--baseline"] if BASELINE else []), cwd=tmp, env=env,
                       check=True, capture_output=True)
        with open(out, encoding="utf-8") as f:
            return scen, json.load(f)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def inside(x, lo, hi):
    return num(x) and lo - REL_TOL * abs(lo) - ABS_TOL <= x <= hi + REL_TOL * abs(hi) + ABS_TOL


def compute():
    sc = scenarios()
    jobs = [("base", None)] + list(sc.items())
    # 現行輸入下每個情境約 2–3 GB 記憶體；預設一次一個（TEXTDB_RANGES_WORKERS 可調）
    with ThreadPoolExecutor(max_workers=int(os.environ.get("TEXTDB_RANGES_WORKERS", "1"))) as ex:
        res = dict(ex.map(run, jobs))
    eh, ends = read_csv(os.path.join(GOV, "rng_endpoints.csv"))
    _, names = read_csv(os.path.join(GOV, "rng_names.csv"))
    src = {r["name"]: r["source"] for r in names}
    pair = {"batch": ("hi", "lo"), "vr200": ("vr200_lo", "vr200_hi")}
    checks = [s for s, v in sc.items() if v["role"] == "check"]
    new_ends, detail, problems = [], [], []
    for i, r in enumerate(ends):
        a, b = pair[src[r["name"]]]
        va, vb, base = res[a]["live"][i], res[b]["live"][i], res["base"]["live"][i]
        if not (num(va) and num(vb)):
            problems.append(f"{r['name']} {r['cell']}：端點情境不是數字（{va!r}、{vb!r}）；端點沿用改前")
            lo, hi = float(r["lo"]), float(r["hi"])
        else:
            lo, hi = min(va, vb), max(va, vb)
        cin = {s: inside(res[s]["live"][i], lo, hi) for s in checks}
        nr = dict(r)
        nr["lo"] = r["lo"] if float(r["lo"]) == lo else fmt(lo)
        nr["hi"] = r["hi"] if float(r["hi"]) == hi else fmt(hi)
        new_ends.append(nr)
        detail.append({"name": r["name"], "col": r["col"], "cell": r["cell"], "source": src[r["name"]],
                       "lo_before": r["lo"], "hi_before": r["hi"], "lo": fmt(lo), "hi": fmt(hi),
                       "base": fmt(base), "scen_a": fmt(va), "scen_b": fmt(vb),
                       "base_inside": str(inside(base, lo, hi)),
                       "corners_inside": ";".join(f"{s}={v}" for s, v in cin.items())})
    fh, fps = read_csv(os.path.join(GOV, "rng_fingerprint.csv"))
    new_fps = []
    for i, r in enumerate(fps):
        nr = dict(r)
        v = res["base"]["fp"][i]
        if v is not None:
            if not num(v):
                problems.append(f"指紋 {r['sheet']}!{r['cell']}：現值不是數字（{v!r}）；沿用記錄值")
            elif float(r["recorded"]) != v:      # 值相同時保留原寫法（例 "1" 不改寫成 "1.0"），差異檔才看得出真正變動的格
                nr["recorded"] = fmt(v)
        new_fps.append(nr)
    return (eh, new_ends), (fh, new_fps), detail, problems


def alloc_updates(new_ends):
    """四個下游 RNG_ 名稱 → alloc.csv 的輸入名稱 → 新端點值。"""
    _, imap = read_csv(os.path.join(REPO, "data", "names", "_interface_map.csv"))
    by = {(r["name"], r["col"]): r for r in new_ends}
    ups = {}
    for r in imap:
        n = r["ext_name"]
        if r["prefix"] != "RNG" or n == "RNG_StaleFlag":
            continue
        base, side = n[4:].rsplit("_", 1)
        inp = r["textdb_names"].split(".", 1)[1]
        ups[inp] = by[(base, "1")]["lo" if side == "Lo" else "hi"]
    return ups


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--baseline", action="store_true", help="以 v22.6 基線輸入重算（驗證方法：應重現 v22.6 端點）；只能與 --check 併用")
    a = ap.parse_args(argv)
    global BASELINE
    BASELINE = a.baseline
    if a.baseline and not a.check:
        raise SystemExit("--baseline 只能與 --check 併用")
    (eh, ends), (fh, fps), detail, problems = compute()
    ups = alloc_updates(ends)
    if a.check:
        # --baseline：與 v22.6 活頁簿產生的端點（data/gov/v22_6/ 凍結副本）比；否則與現行檔比
        _, cur = read_csv(os.path.join(GOV, "v22_6" if a.baseline else "", "rng_endpoints.csv"))
        def close(x, y):
            x, y = float(x), float(y)
            return abs(x - y) <= REL_TOL * max(abs(x), abs(y)) + ABS_TOL
        bad = [(x["name"], x["cell"], x["lo"], y["lo"], x["hi"], y["hi"]) for x, y in zip(cur, ends)
               if not (close(x["lo"], y["lo"]) and close(x["hi"], y["hi"]))]
        print(f"端點與現有檔不同 {len(bad)} 格（相對誤差 1e-9）；問題 {len(problems)}")
        for b in bad[:15]:
            print("  ", b)
        for p in problems[:10]:
            print("  " + p)
        return 1 if bad else 0
    write_csv(os.path.join(GOV, "rng_endpoints.csv"), eh, ends)
    write_csv(os.path.join(GOV, "rng_fingerprint.csv"), fh, fps)
    mh, meta = read_csv(os.path.join(GOV, "rng_meta.csv"))
    cur = open(os.path.join(REPO, "model", "CURRENT"), encoding="utf-8").read().strip()
    cur = cur[:-5] if cur.endswith(".xlsx") else cur
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    keep = {r["key"]: r for r in meta}
    keep["rng_version"]["value"] = cur
    keep["rng_version"]["note_zh"] = ("區間端點產生時 model/CURRENT 的檔名主幹（v22.6 時＝活頁簿版本 Alloc!C177，RNG_Version）；與 model/CURRENT 不同＝區間過期。"
                                      "2026-12-13 起活頁簿不再換版，過期改靠「基準落在區間外」與指紋兩項偵測（指紋 925 格中 686 格可比）")
    for k, v, note in (("rng_source", "textdb", "端點由 tools/textdb_ranges.py 以文字資料庫重算（不是活頁簿）"),
                       ("rng_base_commit", commit, "重算時 repo 的 commit（重算前）"),
                       ("rng_date", datetime.date.today().isoformat(), "重算日期")):
        keep[k] = {"key": k, "value": v, "note_zh": note}
    write_csv(os.path.join(GOV, "rng_meta.csv"), mh, list(keep.values()))
    ah, arows = read_csv(os.path.join(REPO, "data", "inputs", "alloc.csv"))
    for r in arows:
        if r["name"] in ups:
            r["value"] = ups[r["name"]]
    write_csv(os.path.join(REPO, "data", "inputs", "alloc.csv"), ah, arows)
    dh = list(detail[0].keys())
    write_csv(os.path.join(REPO, "data", "results", "rng_regen.csv"), dh, detail)
    print(f"端點 {len(ends)} 格、指紋 {len(fps)} 格；alloc 輸入 {len(ups)} 個；問題 {len(problems)}")
    for p in problems:
        print("  " + p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
