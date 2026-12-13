"""（textdb_ranges.py 內部用）在指定的 repo 複本中，以該複本的輸入計算 rng_endpoints.csv 每列的 live 與
rng_fingerprint.csv 每列的 textdb 值，寫成 JSON。用法：python3 tools/_rng_eval_worker.py <out.json> [--baseline]"""
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))

from textdb_gov import Gov, gpath, read_csv  # noqa: E402


def main(out, baseline=False):
    g = Gov(baseline=baseline)
    live, fp = [], []
    for r in read_csv(gpath("rng_endpoints.csv")):
        v, err = g.try_eval(r["live"])
        live.append(v if err is None else f"錯誤：{err}")
    for r in read_csv(gpath("rng_fingerprint.csv")):
        if r["kind"] == "verify_band" or not r["textdb"]:
            fp.append(None)
            continue
        v, err = g.try_eval(r["textdb"])
        fp.append(v if err is None else f"錯誤：{err}")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"live": live, "fp": fp}, f, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1], baseline="--baseline" in sys.argv[2:])
