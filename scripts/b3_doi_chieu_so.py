"""Bước 3 – Đối chiếu sổ sách với bảng kê HĐ, sao kê, bảng lương; đề xuất bút toán + file Excel import.
Dùng: python scripts/b3_doi_chieu_so.py <ky>
"""
import pandas as pd

from common import (cfg, files, ho_so, in_dir, ky_range, lay_ky, load_csv, money, norm_mst, out_dir, require,
                    read_mapped, save_csv, save_xlsx, so_hd, summary, to_date)

ky = lay_ky()
ct, cot, mau = cfg("cong-ty"), cfg("cot-du-lieu"), cfg("mau-import")
tk, tol = ct["tai_khoan"], ct["nguong"]["sai_so"]
tu, den = ky_range(ky)
od = out_dir(ky, 3)
hd = load_csv(in_dir(ky, 2) / "hoa_don_kiem_tra.csv", num=["truoc_thue", "thue", "tong"], boolean=["hop_le", "ngoai_ky"])
require(hd, 2)
sk = load_csv(in_dir(ky, 2) / "sao_ke.csv", num=["ghi_no", "ghi_co"])

# 1. Đọc sổ nhật ký chung
so_files = [p for p in files(ho_so(ky) / "so-sach", exclude=r"^so-quy") if p.suffix.lower() in (".xlsx", ".xls", ".csv")]
if not so_files:
    raise SystemExit("Không có sổ sách trong ho-so/<ky>/so-sach")
so = pd.concat([read_mapped(p, "so_sach") for p in so_files], ignore_index=True)
so["ngay"] = pd.to_datetime(so["ngay"].map(to_date), errors="coerce")
so = so[so["ngay"].between(pd.Timestamp(tu), pd.Timestamp(den))].copy()
so["so_tien"] = so["so_tien"].map(money)
for c in ("tk_no", "tk_co", "so_ct", "dien_giai"):
    so[c] = so[c].fillna("").astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
so["so_hd"] = so["so_hd"].map(so_hd)
so["mst"] = so["mst"].map(norm_mst)
so["ngay"] = so["ngay"].dt.strftime("%Y-%m-%d")
save_csv(so, od / "so_nkc.csv")


def ps(prefix, phia, df=so):
    return df.loc[df["tk_" + phia].str.startswith(prefix), "so_tien"].sum()


cl, bt = [], []  # chênh lệch, bút toán đề xuất


def de_xuat(ngay, dg, no, co, tien, r=None):
    bt.append({"ngay": ngay, "dien_giai": dg, "tk_no": no, "tk_co": co, "so_tien": round(tien),
               "mst": (r or {}).get("doi_tac", ""), "so_hd": (r or {}).get("so_hd", ""),
               "khhd": (r or {}).get("khhd", ""), "ngay_hd": (r or {}).get("ngay", "")})


# 2. Hoá đơn ↔ sổ
ok = hd[hd["hop_le"] & ~hd["ngoai_ky"]]
map_ct = []
for _, r in ok.iterrows():
    m = so[so["so_hd"] == r["so_hd"]]
    if r["doi_tac"] and (m["mst"] != "").any():
        m = m[(m["mst"] == r["doi_tac"]) | (m["mst"] == "")]
    r = r.to_dict()
    if m.empty:
        cl.append({"loai": "HD_CHUA_HACH_TOAN", "tham_chieu": r["key"], "so_tien": r["tong"], "chi_tiet": r.get("ten_ban") if r["huong"] == "vao" else r.get("ten_mua")})
        if r["huong"] == "vao":
            tk_cp = (ct.get("theo_mst") or {}).get(r["doi_tac"], tk["mua_vao_mac_dinh"])
            de_xuat(r["ngay"], f"Mua HĐ {r['so_hd']} - {r['ten_ban']}", tk_cp, tk["phai_tra"], r["truoc_thue"], r)
            if r["thue"]:
                de_xuat(r["ngay"], f"Thuế GTGT HĐ {r['so_hd']}", tk["thue_dau_vao"], tk["phai_tra"], r["thue"], r)
        else:
            de_xuat(r["ngay"], f"Bán hàng HĐ {r['so_hd']} - {r['ten_mua']}", tk["phai_thu"], tk["doanh_thu"], r["truoc_thue"], r)
            if r["thue"]:
                de_xuat(r["ngay"], f"Thuế GTGT đầu ra HĐ {r['so_hd']}", tk["phai_thu"], tk["thue_dau_ra"], r["thue"], r)
        continue
    map_ct.append({"key": r["key"], "so_ct": ";".join(m["so_ct"].unique())})
    thue_so = ps("133", "no", m) if r["huong"] == "vao" else ps("3331", "co", m)
    if abs(thue_so - r["thue"]) > tol:
        cl.append({"loai": "LECH_THUE_HD_SO", "tham_chieu": r["key"], "so_tien": thue_so - r["thue"],
                   "chi_tiet": f"Sổ {thue_so:,.0f} / HĐ {r['thue']:,.0f}"})
    if r["huong"] == "ra":
        dt = ps("511", "co", m)
        if abs(dt - r["truoc_thue"]) > tol:
            cl.append({"loai": "LECH_DOANH_THU_HD_SO", "tham_chieu": r["key"], "so_tien": dt - r["truoc_thue"],
                       "chi_tiet": f"Sổ {dt:,.0f} / HĐ {r['truoc_thue']:,.0f}"})
save_csv(pd.DataFrame(map_ct, columns=["key", "so_ct"]), od / "hd_so_ct.csv")

# Bút toán thuế trong sổ có số HĐ không có trong bảng kê
thue_rows = so[(so["tk_no"].str.startswith("133") | so["tk_co"].str.startswith("3331")) & (so["so_hd"] != "")]
for _, r in thue_rows[~thue_rows["so_hd"].isin(hd["so_hd"])].iterrows():
    cl.append({"loai": "SO_CO_HD_KHONG_TRONG_BANG_KE", "tham_chieu": f"{r['so_ct']}|HĐ {r['so_hd']}",
               "so_tien": r["so_tien"], "chi_tiet": r["dien_giai"][:80]})

# 3. Ngân hàng ↔ sổ (TK 112)
nh = so[so["tk_no"].str.startswith("112") | so["tk_co"].str.startswith("112")].copy()
nh["vao"] = nh["tk_no"].str.startswith("112")
nh["dung"] = False
hd_by_key = hd.drop_duplicates("key").set_index("key").to_dict("index") if len(hd) else {}
for _, g in (sk.iterrows() if sk is not None else []):
    thu = g["ghi_co"] > 0
    tien = g["ghi_co"] if thu else g["ghi_no"]
    c = nh[(~nh["dung"]) & (nh["vao"] == thu) & ((nh["so_tien"] - tien).abs() <= tol)]
    if not c.empty:
        d = (pd.to_datetime(c["ngay"]) - pd.to_datetime(g["ngay"])).dt.days.abs()
        j = d.idxmin()
        if d[j] <= 5:
            nh.at[j, "dung"] = True
            continue
    cl.append({"loai": "NH_CHUA_HACH_TOAN", "tham_chieu": g["id_gd"], "so_tien": tien if thu else -tien,
               "chi_tiet": str(g["noi_dung"])[:80]})
    keys = [k for k in str(g.get("key_hd", "")).split(";") if k]
    r0 = hd_by_key.get(keys[0], {}) if keys else {}
    r0 = {**r0, "so_hd": ",".join(hd_by_key[k]["so_hd"] for k in keys if k in hd_by_key)} if keys else {}
    if thu:
        de_xuat(g["ngay"], f"Thu tiền {g['noi_dung'][:50]}", tk["tien_gui"], tk["phai_thu"] if keys else tk["cho_xu_ly"], tien, r0)
    else:
        de_xuat(g["ngay"], f"Chi tiền {g['noi_dung'][:50]}", tk["phai_tra"] if keys else tk["cho_xu_ly"], tk["tien_gui"], tien, r0)
for _, r in nh[~nh["dung"]].iterrows():
    cl.append({"loai": "SO_NH_KHONG_CO_SAO_KE", "tham_chieu": r["so_ct"], "so_tien": r["so_tien"], "chi_tiet": r["dien_giai"][:80]})

# 4. Đối chiếu tổng
tong = [
    ("Thuế GTGT đầu vào", ok.loc[ok["huong"] == "vao", "thue"].sum(), ps("133", "no")),
    ("Thuế GTGT đầu ra", ok.loc[ok["huong"] == "ra", "thue"].sum(), ps("3331", "co")),
    ("Doanh thu", ok.loc[ok["huong"] == "ra", "truoc_thue"].sum(), ps("511", "co")),
]
if sk is not None:
    tong += [("Tiền vào NH", sk["ghi_co"].sum(), ps("112", "no")), ("Tiền ra NH", sk["ghi_no"].sum(), ps("112", "co"))]
bl = [read_mapped(p, "bang_luong") for p in files(ho_so(ky) / "bang-luong") if p.suffix.lower() in (".xlsx", ".xls", ".csv")]
if bl:
    bl = pd.concat(bl, ignore_index=True)
    bl = bl[bl["ho_ten"].notna()]
    tong += [("Tổng lương", bl["tong_luong"].map(money).sum(), ps("334", "co")),
             ("Thuế TNCN khấu trừ", bl["thue_tncn"].map(money).sum(), ps("3335", "co"))]
tong = pd.DataFrame(tong, columns=["noi_dung", "chung_tu", "so_sach"])
tong["chenh_lech"] = tong["so_sach"] - tong["chung_tu"]
tong["khop"] = tong["chenh_lech"].abs() <= tol
save_csv(tong, od / "doi_chieu_tong.csv")

cl = pd.DataFrame(cl, columns=["loai", "tham_chieu", "so_tien", "chi_tiet"])
save_csv(cl, od / "chenh_lech.csv")
bt = pd.DataFrame(bt, columns=["ngay", "dien_giai", "tk_no", "tk_co", "so_tien", "mst", "so_hd", "khhd", "ngay_hd"])
bt.insert(1, "so_ct", [f"{mau.get('tien_to_so_ct', 'DX')}{ky}-{i + 1:04d}" for i in range(len(bt))])
save_csv(bt, od / "but_toan_de_xuat.csv")
imp = pd.DataFrame({ten: bt[f] if f in bt else "" for ten, f in mau["cot"].items()})
save_xlsx({mau.get("ten_sheet", "ButToan"): imp, "ChenhLech": cl, "DoiChieuTong": tong}, od / f"but_toan_import_{ky}.xlsx")

summary(od, {
    "buoc": 3, "ky": ky, "dong_so": len(so), "chenh_lech_theo_loai": cl["loai"].value_counts().to_dict(),
    "tong_chenh_lech": round(cl["so_tien"].abs().sum()), "so_but_toan_de_xuat": len(bt),
    "doi_chieu_tong_khong_khop": tong.loc[~tong["khop"], "noi_dung"].tolist(),
    "file": ["chenh_lech.csv", "doi_chieu_tong.csv", "but_toan_de_xuat.csv", f"but_toan_import_{ky}.xlsx", "so_nkc.csv"],
})
