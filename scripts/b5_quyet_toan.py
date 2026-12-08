"""Bước 5 – Quyết toán năm: đối chiếu số liệu cả năm, lọc chi phí không được trừ theo config/cai-dat.yaml mục 5.
Dùng: python scripts/b5_quyet_toan.py <nam>   (vd 2026). Gom kết quả mọi kỳ ket-qua/<nam>* đã chạy bước 2–4.
"""
import re

import pandas as pd

from common import ROOT, BUOC, cfg, lay_ky, load_csv, out_dir, save_csv, save_xlsx, summary

nam = lay_ky()
if not re.fullmatch(r"\d{4}", nam):
    raise SystemExit("Bước 5 chỉ chạy với kỳ là năm, vd: 2026")
ct, qt = cfg("cong-ty"), cfg("chi-phi-loai-tru")
tol = ct["nguong"]["sai_so"]
od = out_dir(nam, 5)
ky_dirs = sorted(d for d in (ROOT / "ket-qua").glob(f"{nam}*") if d.is_dir())
# Nếu đã chạy cả năm (ket-qua/2026/02-...) thì dùng nó, tránh cộng trùng với các kỳ con
if (ROOT / "ket-qua" / nam / BUOC[2]).exists():
    ky_dirs = [ROOT / "ket-qua" / nam]


def gom(buoc, ten, **kw):
    parts = []
    for d in ky_dirs:
        df = load_csv(d / BUOC[buoc] / ten, **kw)
        if df is not None:
            df["ky"] = d.name
            parts.append(df)
    return pd.concat(parts, ignore_index=True) if parts else None


hd = gom(2, "hoa_don_kiem_tra.csv", num=["truoc_thue", "thue", "tong"], boolean=["hop_le", "tien_mat", "ngoai_ky"])
so = gom(3, "so_nkc.csv", num=["so_tien"])
tk = gom(4, "to_khai.csv", num=["gia_tri"])
if hd is None or so is None:
    raise SystemExit(f"Chưa có kết quả bước 2/3 cho kỳ nào của năm {nam}")
hd = hd[~hd["ngoai_ky"]].drop_duplicates("key")
so = so.drop_duplicates(subset=[c for c in so.columns if c not in ("ky", "_file")])

# 1. Đối chiếu năm theo kỳ
ok = hd[hd["hop_le"]]
ky_list = sorted(set(hd["ky"]) | set(so["ky"]) | (set(tk["ky"]) if tk is not None else set()))


def ps(df, prefix, phia):
    return df.loc[df["tk_" + phia].str.startswith(prefix), "so_tien"].sum()


dc = []
for k in ky_list + ["CA_NAM"]:
    h = ok if k == "CA_NAM" else ok[ok["ky"] == k]
    s = so if k == "CA_NAM" else so[so["ky"] == k]
    t = tk if (tk is None or k == "CA_NAM") else tk[tk["ky"] == k]
    tkv = (lambda ma: t.loc[t["ma"] == ma, "gia_tri"].sum()) if t is not None else (lambda ma: None)
    dc.append({"ky": k,
               "dt_bang_ke": h.loc[h["huong"] == "ra", "truoc_thue"].sum(), "dt_so_511": ps(s, "511", "co"), "dt_to_khai_34": tkv("34"),
               "thue_ra_bang_ke": h.loc[h["huong"] == "ra", "thue"].sum(), "thue_ra_so_3331": ps(s, "3331", "co"), "thue_ra_tk_35": tkv("35"),
               "thue_vao_bang_ke": h.loc[h["huong"] == "vao", "thue"].sum(), "thue_vao_so_133": ps(s, "133", "no"), "thue_vao_tk_24": tkv("24")})
dc = pd.DataFrame(dc)
dc["lech_doanh_thu"] = dc["dt_so_511"] - dc["dt_to_khai_34"].fillna(dc["dt_bang_ke"])
save_csv(dc, od / "doi_chieu_nam.csv")

# 2. Chi phí không được trừ
cp = so[so["tk_no"].str.match(qt.get("pham_vi_tk_chi_phi", "^6"))].copy()
info = hd[["so_hd", "doi_tac", "hop_le", "tien_mat"]].drop_duplicates(["so_hd", "doi_tac"])
cp = cp.merge(info, left_on=["so_hd", "mst"], right_on=["so_hd", "doi_tac"], how="left")
miss = cp["hop_le"].isna() & (cp["so_hd"] != "")
if miss.any():  # sổ không ghi MST → ghép theo số HĐ
    alt = hd.drop_duplicates("so_hd").set_index("so_hd")
    cp.loc[miss, "hop_le"] = cp.loc[miss, "so_hd"].map(alt["hop_le"])
    cp.loc[miss, "tien_mat"] = cp.loc[miss, "so_hd"].map(alt["tien_mat"])
cp["co_hoa_don"] = cp["hop_le"].notna()
cp["hd_hop_le"] = cp["hop_le"].fillna(False).astype(bool)
cp["tien_mat"] = cp["tien_mat"].fillna(False).astype(bool) | cp["tk_co"].str.startswith("111")
nguong = str(ct["nguong"]["tien_mat_tndn"])
kq, loi_qt = [], []
for q in qt.get("quy_tac", []):
    try:
        sel = cp.query(q["loc"].replace("NGUONG_TIEN_MAT", nguong), engine="python")
    except Exception as e:  # noqa: BLE001
        loi_qt.append(f"{q['ma']}: {e}")
        continue
    kq.append(sel.assign(ma_quy_tac=q["ma"], ten_quy_tac=q["ten"], can_cu=q.get("can_cu", ""), muc_do=q.get("muc_do", "xem_xet")))
cols = ["ma_quy_tac", "ten_quy_tac", "muc_do", "ky", "ngay", "so_ct", "dien_giai", "tk_no", "tk_co", "so_tien", "so_hd", "mst", "can_cu"]
ct_df = pd.concat(kq, ignore_index=True)[cols] if kq else pd.DataFrame(columns=cols)
# Một dòng sổ có thể khớp nhiều quy tắc: tính tổng 1 lần, ưu tiên 'loai_tru'
ct_df["_uu_tien"] = (ct_df["muc_do"] != "loai_tru").astype(int)
duy_nhat = ct_df.sort_values("_uu_tien").drop_duplicates(["ky", "so_ct", "tk_no", "tk_co", "so_tien", "dien_giai"])
th = duy_nhat.groupby(["ma_quy_tac", "ten_quy_tac", "muc_do"], as_index=False).agg(so_dong=("so_tien", "size"), so_tien=("so_tien", "sum"))
ct_df = ct_df.drop(columns="_uu_tien")
save_csv(ct_df, od / "chi_phi_khong_duoc_tru.csv")
save_xlsx({"TongHop": th, "ChiTiet": ct_df, "DoiChieuNam": dc}, od / f"quyet_toan_{nam}.xlsx")

summary(od, {
    "buoc": 5, "nam": nam, "ky_da_gom": [d.name for d in ky_dirs],
    "lech_doanh_thu_ca_nam": round(float(dc.loc[dc["ky"] == "CA_NAM", "lech_doanh_thu"].iloc[0])),
    "ky_lech_doanh_thu": dc.loc[(dc["ky"] != "CA_NAM") & (dc["lech_doanh_thu"].abs() > tol), "ky"].tolist(),
    "cp_loai_tru": round(duy_nhat.loc[duy_nhat["muc_do"] == "loai_tru", "so_tien"].sum()),
    "cp_can_xem_xet": round(duy_nhat.loc[duy_nhat["muc_do"] != "loai_tru", "so_tien"].sum()),
    "theo_quy_tac": th[["ma_quy_tac", "so_dong", "so_tien"]].to_dict("records"), "loi_quy_tac": loi_qt,
    "file": ["doi_chieu_nam.csv", "chi_phi_khong_duoc_tru.csv", f"quyet_toan_{nam}.xlsx"],
})
