"""Bước 4 – Lập tờ khai 01/GTGT theo config/chi-tieu-to-khai.yaml, bảng kê kèm theo, kiểm tra chéo.
Dùng: python scripts/b4_to_khai.py <ky>
"""
import re

import pandas as pd

from common import (ROOT, BUOC, cfg, in_dir, ky_truoc, lay_ky, load_csv, out_dir, require, save_csv, save_xlsx,
                    summary)

ky = lay_ky()
ct, ck = cfg("cong-ty"), cfg("chi-tieu-to-khai")
tol = ct["nguong"]["sai_so"]
od = out_dir(ky, 4)
hd = load_csv(in_dir(ky, 2) / "hoa_don_kiem_tra.csv", num=["truoc_thue", "thue", "tong"],
              boolean=["hop_le", "khau_tru", "ngoai_ky"])
ts = load_csv(in_dir(ky, 1) / "thue_suat.csv", num=["thtien", "tthue"])
require(hd, 2)
hd = hd[~hd["ngoai_ky"]].drop_duplicates("key")   # HĐ ngoài kỳ: người dùng quyết định riêng
ts = ts.merge(hd[["key", "hop_le", "khau_tru", "so_hd", "khhd", "ngay", "mst_ban", "mst_mua"]], on="key")
bang = {"vao_ts": ts[ts["huong"] == "vao"], "ra_ts": ts[ts["huong"] == "ra"]}

# Chỉ tiêu nhập tay
nt = {k: (v or 0) for k, v in (ct.get("nhap_tay") or {}).items()}
if (ct.get("nhap_tay") or {}).get("22") is None:
    prev = load_csv(ROOT / "ket-qua" / ky_truoc(ky) / BUOC[4] / "to_khai.csv", num=["gia_tri"])
    nt["22"] = float(prev.loc[prev["ma"] == "43", "gia_tri"].sum()) if prev is not None else 0.0

val, rows, tv = {}, [], []
for c in ck["chi_tieu"]:
    ma = c["ma"]
    if c.get("nhap_tay"):
        v = float(nt.get(ma, 0))
    elif "cong_thuc" in c:
        expr = re.sub(r"\[(\w+)\]", lambda m: repr(val.get(m[1], 0.0)), c["cong_thuc"])
        v = float(eval(expr, {"__builtins__": {}}, {"max": max, "min": min, "abs": abs}))  # noqa: S307
    else:
        df = bang[c["bang"]]
        sel = df.query(c["loc"], engine="python") if len(df) else df
        v = float(sel[c["cot"]].sum()) if len(sel) else 0.0
        tv += [{"chi_tieu": ma, "key": r["key"], "tsuat": r["tsuat"], "gia_tri": r[c["cot"]]} for _, r in sel.iterrows()]
    val[ma] = round(v)
    rows.append({"ma": ma, "ten": c["ten"], "gia_tri": val[ma], "nguon": c.get("cong_thuc") or c.get("loc") or "nhập tay"})
tk = pd.DataFrame(rows)
save_csv(tk, od / "to_khai.csv")
save_csv(pd.DataFrame(tv, columns=["chi_tieu", "key", "tsuat", "gia_tri"]), od / "truy_vet_raw.csv")

# Bảng kê kèm theo (nội bộ) + phụ lục giảm thuế nếu có HĐ 8%
cot_bk = ["ngay", "khhd", "so_hd", "mst_ban", "mst_mua", "tsuat", "thtien", "tthue", "hop_le", "khau_tru"]
bk_vao = bang["vao_ts"][cot_bk].sort_values(["tsuat", "ngay"])
bk_ra = bang["ra_ts"][cot_bk].sort_values(["tsuat", "ngay"])
th = lambda df: df.groupby("tsuat")[["thtien", "tthue"]].sum().reset_index()  # noqa: E731
pl = bk_ra[(bk_ra["tsuat"] == "8%") & bk_ra["hop_le"]].copy()
if len(pl):
    pl["thue_10"] = (pl["thtien"] * 0.10).round()
    pl["thue_giam"] = pl["thue_10"] - pl["tthue"]

# Kiểm tra chéo: tờ khai ↔ sổ ↔ bảng kê
so = load_csv(in_dir(ky, 3) / "so_nkc.csv", num=["so_tien"])
kt = []
for x in ck.get("kiem_tra_cheo", []):
    so_v = so.loc[so["tk_" + x["phia"]].str.startswith(x["tai_khoan"]), "so_tien"].sum() if so is not None else None
    kt.append({"kiem_tra": x["ten"], "to_khai": val.get(x["chi_tieu"], 0), "so_sach": so_v,
               "chenh_lech": None if so_v is None else round(so_v - val.get(x["chi_tieu"], 0))})
kt.append({"kiem_tra": "[24] vs tổng thuế bảng kê vào (gồm HĐ loại)", "to_khai": val.get("24", 0),
           "so_sach": bk_vao["tthue"].sum(), "chenh_lech": round(bk_vao["tthue"].sum() - val.get("24", 0))})
kt.append({"kiem_tra": "[35] vs tổng thuế bảng kê ra (gồm HĐ loại)", "to_khai": val.get("35", 0),
           "so_sach": bk_ra["tthue"].sum(), "chenh_lech": round(bk_ra["tthue"].sum() - val.get("35", 0))})
kt = pd.DataFrame(kt)
kt["khop"] = kt["chenh_lech"].fillna(0).abs() <= tol
save_csv(kt, od / "kiem_tra_cheo.csv")

sheets = {"ToKhai_01GTGT": tk, "BangKe_MuaVao": bk_vao, "TongHop_MuaVao": th(bk_vao),
          "BangKe_BanRa": bk_ra, "TongHop_BanRa": th(bk_ra), "KiemTraCheo": kt}
if len(pl):
    sheets["PL_GiamThue_8pct"] = pl
save_xlsx(sheets, od / f"to_khai_01GTGT_{ky}.xlsx")

summary(od, {
    "buoc": 4, "ky": ky, "chi_tieu": {k: val[k] for k in ("22", "23", "24", "25", "34", "35", "36", "40a", "43") if k in val},
    "co_phu_luc_giam_thue": bool(len(pl)), "kiem_tra_cheo_lech": kt.loc[~kt["khop"], ["kiem_tra", "chenh_lech"]].to_dict("records"),
    "loi_nghiem_trong": bool((~kt["khop"].iloc[:len(ck.get("kiem_tra_cheo", []))]).any()),
    "file": ["to_khai.csv", "kiem_tra_cheo.csv", "truy_vet_raw.csv", f"to_khai_01GTGT_{ky}.xlsx"],
})
