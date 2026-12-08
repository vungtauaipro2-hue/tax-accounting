"""Tạo lại file Excel import từ but_toan_de_xuat.csv (sau khi người dùng/agent sửa CSV).
Dùng: python scripts/xuat_import.py <ky>
"""
import pandas as pd

from common import cfg, in_dir, lay_ky, load_csv, require, save_xlsx

ky = lay_ky()
mau = cfg("mau-import")
d = in_dir(ky, 3)
bt = load_csv(d / "but_toan_de_xuat.csv", num=["so_tien"])
require(bt, 3)
imp = pd.DataFrame({ten: bt[f] if f in bt else "" for ten, f in mau["cot"].items()})
save_xlsx({mau.get("ten_sheet", "ButToan"): imp}, d / f"but_toan_import_{ky}_da_duyet.xlsx")
print(f"OK {len(imp)} dòng → {d.name}/but_toan_import_{ky}_da_duyet.xlsx")
