"""Bước 2 – Kiểm tra chứng từ: trùng, sai MST, lệch tiền, ghép hợp đồng & sao kê, tiền mặt vượt ngưỡng.
Dùng: python scripts/b2_kiem_tra.py <ky>
"""
import re

import pandas as pd

from common import (cfg, files, ho_so, in_dir, lay_ky, load_csv, money, mst_hop_le, norm_mst, out_dir, require,
                    read_mapped, save_csv, save_xlsx, summary, to_date)

ky = lay_ky()
ct, cot = cfg("cong-ty"), cfg("cot-du-lieu")
ng = ct["nguong"]
tol = ng["sai_so"]
od = out_dir(ky, 2)
hd = load_csv(in_dir(ky, 1) / "hoa_don.csv", num=["truoc_thue", "thue", "tong"], boolean=["ngoai_ky"])
require(hd, 1)
ts = load_csv(in_dir(ky, 1) / "thue_suat.csv", num=["thtien", "tthue"])
hd["ngay_dt"] = pd.to_datetime(hd["ngay"], errors="coerce")
hd["doi_tac"] = hd["mst_ban"].where(hd["huong"] == "vao", hd["mst_mua"])
loi = {i: [] for i in hd.index}
cb = {i: [] for i in hd.index}

# 1. Trùng lặp
dup = hd.duplicated("key", keep="first")
for i in hd.index[dup]:
    loi[i].append("TRUNG")
for i in hd.index[hd.duplicated("key", keep=False) & ~dup]:
    cb[i].append("CO_BAN_TRUNG")

# 2. MST
for i, r in hd.iterrows():
    if not mst_hop_le(r["mst_ban"]):
        loi[i].append("MST_BAN_SAI")
    if r["mst_mua"] and not mst_hop_le(r["mst_mua"]):
        loi[i].append("MST_MUA_SAI")
    if r["huong"] == "vao" and not r["mst_mua"]:
        loi[i].append("HD_VAO_THIEU_MST_MUA")

# 3. Lệch số tiền
sum_ts = ts.groupby("key")[["thtien", "tthue"]].sum() if ts is not None and len(ts) else pd.DataFrame()
for i, r in hd.iterrows():
    if abs(r["truoc_thue"] + r["thue"] - r["tong"]) > tol:
        loi[i].append("LECH_TONG")
    if r["key"] in sum_ts.index:
        s = sum_ts.loc[r["key"]]
        if abs(s["thtien"] - r["truoc_thue"]) > tol or abs(s["tthue"] - r["thue"]) > tol:
            loi[i].append("LECH_THUE_SUAT")
if ts is not None:
    rate = ts["tsuat"].str.extract(r"^([\d.]+)%$")[0].astype(float) / 100
    bad = ts[rate.notna() & ((ts["thtien"] * rate - ts["tthue"]).abs() > max(tol, 1) + ts["thtien"] * 0.0005)]
    for i in hd.index[hd["key"].isin(bad["key"])]:
        loi[i].append("THUE_SAI_THUE_SUAT")
for i in hd.index[hd["ngoai_ky"]]:
    cb[i].append("NGOAI_KY")
for i in hd.index[hd["mccqt"].eq("")]:
    cb[i].append("KHONG_MA_CQT")

# 4. Hợp đồng
hop_dong_files = files(ho_so(ky) / "hop-dong", "so-hop-dong.*")
co_hd_file = bool(hop_dong_files)
if co_hd_file:
    hdg = pd.concat([read_mapped(p, "hop_dong") for p in hop_dong_files], ignore_index=True)
    hdg["mst"] = hdg["mst"].map(norm_mst)
    hdg["tu"] = pd.to_datetime(hdg["ngay_ky"].map(to_date), errors="coerce")
    hdg["den"] = pd.to_datetime(hdg["ngay_het_han"].map(to_date), errors="coerce")
    for i, r in hd[hd["tong"] >= ng["can_hop_dong"]].iterrows():
        m = hdg[(hdg["mst"] == r["doi_tac"]) & ~(hdg["tu"] > r["ngay_dt"]) & ~(hdg["den"] < r["ngay_dt"])]
        if m.empty:
            loi[i].append("THIEU_HOP_DONG")
        else:
            hd.loc[i, "so_hop_dong"] =", ".join(m["so_hop_dong"].astype(str).unique()[:3])

# 5. Sao kê ngân hàng
sk = [read_mapped(p, "sao_ke") for p in files(ho_so(ky) / "sao-ke") if p.suffix.lower() in (".xlsx", ".xls", ".csv")]
sk = pd.concat(sk, ignore_index=True) if sk else pd.DataFrame(columns=["ngay", "ghi_no", "ghi_co", "noi_dung", "so_tham_chieu", "_file"])
sk["ngay"] = pd.to_datetime(sk["ngay"].map(to_date), errors="coerce")
sk["ghi_no"] = sk["ghi_no"].map(money).abs()
sk["ghi_co"] = sk["ghi_co"].map(money).abs()
sk = sk[(sk["ghi_no"] > 0) | (sk["ghi_co"] > 0)].reset_index(drop=True)
sk["id_gd"] = [f"NH{i + 1:05d}" for i in range(len(sk))]
sk["noi_dung"] = sk["noi_dung"].fillna("").astype(str)
sk["key_hd"] = ""
max_ngay = ng["ngay_ghep_sao_ke"]

hd["tt_hinh_thuc"], hd["tt_id"], hd["tt_ngay"] = "", "", ""


def ghep(i, r):
    cot_tien = "ghi_no" if r["huong"] == "vao" else "ghi_co"
    c = sk[(sk["key_hd"] == "") & ((sk[cot_tien] - r["tong"]).abs() <= tol)]
    if pd.notna(r["ngay_dt"]):
        lech = (c["ngay"] - r["ngay_dt"]).dt.days
        c = c[lech.between(-max_ngay, max_ngay)]
    if c.empty:
        return False
    pat = rf"\b0*{re.escape(r['so_hd'])}\b" + (f"|{re.escape(r['doi_tac'])}" if r["doi_tac"] else "")
    diem = c["noi_dung"].str.contains(pat, regex=True).astype(int)
    j = diem.sort_values(ascending=False).index[0]
    sk.at[j, "key_hd"] = r["key"]
    hd.loc[i, ["tt_hinh_thuc", "tt_id", "tt_ngay"]] = ["CK", sk.at[j, "id_gd"], str(sk.at[j, "ngay"])[:10]]
    return True


for i, r in hd[~hd.index.isin([k for k, v in loi.items() if "TRUNG" in v])].sort_values("ngay_dt").iterrows():
    ghep(i, r)
# Thanh toán gộp nhiều HĐ cùng đối tác
for (huong, dt), g in hd[(hd["tt_id"] == "") & (hd["doi_tac"] != "")].groupby(["huong", "doi_tac"]):
    if len(g) < 2:
        continue
    cot_tien = "ghi_no" if huong == "vao" else "ghi_co"
    c = sk[(sk["key_hd"] == "") & ((sk[cot_tien] - g["tong"].sum()).abs() <= tol)]
    if not c.empty:
        j = c.index[0]
        sk.at[j, "key_hd"] = ";".join(g["key"])
        hd.loc[g.index, ["tt_hinh_thuc", "tt_id", "tt_ngay"]] = ["CK_GOP", sk.at[j, "id_gd"], str(sk.at[j, "ngay"])[:10]]

# 6. Tiền mặt (sổ quỹ hoặc hình thức TT trên HĐ)
quy = [read_mapped(p, "so_quy") for p in files(ho_so(ky) / "so-sach", "so-quy*")]
quy = pd.concat(quy, ignore_index=True) if quy else pd.DataFrame(columns=["chi", "thu"])
quy_chi = quy["chi"].map(money).tolist() if len(quy) else []
quy_thu = quy["thu"].map(money).tolist() if len(quy) else []
for i, r in hd[hd["tt_id"] == ""].iterrows():
    pool = quy_chi if r["huong"] == "vao" else quy_thu
    hit = next((k for k, v in enumerate(pool) if abs(v - r["tong"]) <= tol), None)
    if hit is not None:
        pool.pop(hit)
        hd.at[i, "tt_hinh_thuc"] = "TM"
    elif re.fullmatch(r"\s*(TM|tiền mặt)\s*", r["httt"] or "", re.I):
        hd.at[i, "tt_hinh_thuc"] = "TM?"
    else:
        cb[i].append("CHUA_THANH_TOAN")
hd["tien_mat"] = hd["tt_hinh_thuc"].isin(["TM", "TM?"])
for i in hd.index[hd["tien_mat"] & (hd["tong"] >= ng["tien_mat_gtgt"])]:
    loi[i].append("TIEN_MAT_VUOT_NGUONG")

# 7. Kết luận
NANG = {"TRUNG", "MST_BAN_SAI", "LECH_TONG", "LECH_THUE_SUAT", "THUE_SAI_THUE_SUAT", "HD_VAO_THIEU_MST_MUA"}
hd["loi"] = [";".join(loi[i]) for i in hd.index]
hd["canh_bao"] = [";".join(cb[i]) for i in hd.index]
hd["hop_le"] = [not (set(loi[i]) & NANG) for i in hd.index]
hd["khau_tru"] = hd["hop_le"] & (hd["huong"] == "vao") & ~hd["loi"].str.contains("TIEN_MAT_VUOT_NGUONG")
hd = hd.drop(columns=["ngay_dt"])
save_csv(hd, od / "hoa_don_kiem_tra.csv")
save_csv(hd[(hd["loi"] != "") | (hd["canh_bao"] != "")], od / "loi.csv")
sk["ngay"] = sk["ngay"].astype(str).str[:10]
save_csv(sk, od / "sao_ke.csv")

dem = pd.Series(";".join(hd["loi"] + ";" + hd["canh_bao"]).split(";")).replace("", pd.NA).dropna().value_counts()
sheets = {"TatCaLoi": hd[hd["loi"] != ""]}
for ma in ["TRUNG", "MST_BAN_SAI", "LECH_TONG", "THIEU_HOP_DONG", "TIEN_MAT_VUOT_NGUONG"]:
    sheets[ma] = hd[hd["loi"].str.contains(ma)]
sheets["ChuaThanhToan"] = hd[hd["canh_bao"].str.contains("CHUA_THANH_TOAN")]
sheets["SaoKeChuaGhep"] = sk[sk["key_hd"] == ""]
save_xlsx(sheets, od / f"danh_dau_chung_tu_{ky}.xlsx")

summary(od, {
    "buoc": 2, "ky": ky, "tong_hd": len(hd), "hd_hop_le": int(hd["hop_le"].sum()),
    "hd_vao_duoc_khau_tru": int(hd["khau_tru"].sum()), "dem_theo_ma": dem.to_dict(),
    "gd_sao_ke": len(sk), "gd_sao_ke_chua_ghep": int((sk["key_hd"] == "").sum()),
    "co_so_hop_dong": co_hd_file,
    "file": ["hoa_don_kiem_tra.csv", "loi.csv", "sao_ke.csv", f"danh_dau_chung_tu_{ky}.xlsx"],
})
