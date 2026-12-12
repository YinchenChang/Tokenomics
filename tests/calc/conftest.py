import os
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

# ---------------------------------------------------------------- 活頁簿只讀一次（測試整理段，2026-12-12）
# 每個測試檔原本各自開啟 model/ 下的活頁簿（值、公式各一次，每次約 5 秒），全套約 40 多次。
# 這裡讓同一次 pytest 執行中，同一個檔、同一種開法只真的讀一次，之後回傳同一個物件。
# 只作用於 model/ 下的檔、只作用於 load_workbook(path) 與 load_workbook(path, data_only=…) 兩種開法；
# 檔案的修改時間或大小變了就重讀。其他開法與其他路徑照原樣每次重讀。
# 安全檢查：測試全部跑完時，重算每個共用活頁簿的指紋（每頁每格的值、具名範圍），
# 必須與剛讀進來時相同——證明沒有任何測試或工具改動共用物件；不同就讓整次執行失敗。
_MODEL_DIR = os.path.join(os.path.realpath(REPO), "model") + os.sep
_WB_CACHE = {}       # key -> (workbook, 指紋)
WB_STATS = {"read": 0, "reused": 0}


def _fingerprint(wb):
    import hashlib
    h = hashlib.sha1()
    for ws in wb.worksheets:
        h.update(repr(ws.title).encode())
        # 只看有內容的格：單純讀一個空格會讓 openpyxl 建立空白格物件（不是改動），不列入指紋
        for (r, c), cell in sorted(ws._cells.items()):
            if cell.value is not None:
                h.update(repr((r, c, cell.value)).encode())
    for name in sorted(wb.defined_names):
        h.update(repr((name, wb.defined_names[name].attr_text)).encode())
    return h.hexdigest()


def _install_workbook_cache():
    try:
        import openpyxl
    except ImportError:
        return
    if getattr(openpyxl.load_workbook, "_shared_by_conftest", False):
        return
    original = openpyxl.load_workbook

    def load_workbook(filename, *args, **kwargs):
        if args or set(kwargs) - {"data_only"} or not isinstance(filename, (str, os.PathLike)):
            return original(filename, *args, **kwargs)
        real = os.path.realpath(os.fspath(filename))
        if not real.startswith(_MODEL_DIR) or not os.path.isfile(real):
            return original(filename, *args, **kwargs)
        st = os.stat(real)
        key = (real, st.st_mtime_ns, st.st_size, bool(kwargs.get("data_only", False)))
        if key not in _WB_CACHE:
            wb = original(filename, **kwargs)
            _WB_CACHE[key] = (wb, _fingerprint(wb))
            WB_STATS["read"] += 1
        else:
            WB_STATS["reused"] += 1
        return _WB_CACHE[key][0]

    load_workbook._shared_by_conftest = True
    load_workbook._original = original
    openpyxl.load_workbook = load_workbook


_install_workbook_cache()


@pytest.fixture(scope="session", autouse=True)
def _shared_workbooks_untouched():
    yield
    changed = [key[0] + ("（值）" if key[3] else "（公式）")
               for key, (wb, fp) in _WB_CACHE.items() if _fingerprint(wb) != fp]
    assert not changed, f"共用的活頁簿物件在測試中被改動：{changed}"
