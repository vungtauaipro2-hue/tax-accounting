"""Bước 6 – Đặt tên & sắp xếp chứng từ, bảng truy vết chỉ tiêu → HĐ → giao dịch, dữ liệu cho văn bản giải trình.
Dùng: python scripts/b6_luu_ho_so.py <ky> [--thuc-hien]
  Mặc định chỉ lập kế hoạch (không sao chép). --thuc-hien: SAO CHÉP sang luu-tru/<ky>/ (không bao giờ xoá/di chuyển file gốc).
"""
import json
import re
import shutil
import sys
from pathlib import Path

import pandas as pd

from common import ROOT, files, ho_so, in_dir, lay_ky, load_csv, out_dir, require, save_csv, save_xlsx, summary

ky = lay_ky()
thuc_hien = "--thuc-hien" in sys.argv
od = out_dir(ky, 6)
dst_root = ROOT / "luu-tru" / ky
hd = load_csv(in_dir(ky, 2) / "hoa_don_kiem_tra.csv", num=["truoc_thue", "thue", "tong"])
require(hd, 2)
hd = hd.drop_duplicates("key")
safe = lambda s: re.sub(r"[^\w.-]", "", str(s))[:30]  # noqa: E731

# 1. Kế hoạch đặt tên
ke_hoach, by_file = [], {}
for _, r in hd.iterrows():
    goc = ROOT / r["file"]
    loai = "HDV" if r["huong"] == "vao" else "HDR"
    ten = f"{r['ngay'].replace('-', '')}_{loai}_{safe(r['khhd'])}_{int(r['so_hd'] or 0):08d}_{safe(r['doi_tac'])}"
    thu_muc = "hoa-don-vao" if r["huong"] == "vao" else "hoa-don-ra"
    pdf = next((goc.with_suffix(e) for e in (".pdf", ".PDF") if goc.with_suffix(e).exists()), None)
    for p in [goc] + ([pdf] if pdf else []):
        by_file[str(p)] = r["key"]
        ke_hoach.append({"goc": str(p.relative_to(ROOT)), "moi": f"luu-tru/{ky}/{thu_muc}/{ten}{p.suffix.lower()}", "key": r["key"]})
for p in files(ho_so(ky)):
    if str(p) in by_file or p.suffix.lower() == ".xml":
        continue
    loai = p.relative_to(ho_so(ky)).parts[0]
    ke_hoach.append({"goc": str(p.relative_to(ROOT)), "moi": f"luu-tru/{ky}/{loai}/{ky}_{p.name}", "key": ""})
kh = pd.DataFrame(ke_hoach, columns=["goc", "moi", "key"])
kh["trung_ten_dich"] = kh.duplicated("moi", keep=False)
da_chep = 0
if thuc_hien:
    for _, r in kh[~kh["trung_ten_dich"]].iterrows():
        d = ROOT / r["moi"]
        if d.exists() and d.stat().st_size == (ROOT / r["goc"]).stat().st_size:
            continue
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / r["goc"], d)
        da_chep += 1
save_csv(kh, od / "ke_hoach_luu_tru.csv")

# 2. Bảng truy vết chỉ tiêu → HĐ → thanh toán → chứng từ sổ → file lưu trữ
tv = load_csv(in_dir(ky, 4) / "truy_vet_raw.csv", num=["gia_tri"])
tk = load_csv(in_dir(ky, 4) / "to_khai.csv", num=["gia_tri"])
sct = load_csv(in_dir(ky, 3) / "hd_so_ct.csv")
sk = load_csv(in_dir(ky, 2) / "sao_ke.csv", num=["ghi_no", "ghi_co"])
bang, tong = pd.DataFrame(), pd.DataFrame()
if tv is not None:
    bang = tv.merge(hd[["key", "ngay", "khhd", "so_hd", "doi_tac", "ten_ban", "ten_mua", "tong", "tt_hinh_thuc", "tt_id", "tt_ngay", "loi", "canh_bao"]], on="key", how="left")
    if sct is not None:
        bang = bang.merge(sct, on="key", how="left")
    if sk is not None and len(sk):
        bang = bang.merge(sk[["id_gd", "noi_dung"]].rename(columns={"id_gd": "tt_id", "noi_dung": "nd_sao_ke"}), on="tt_id", how="left")
    xml = kh[kh["moi"].str.endswith(".xml")][["key", "moi"]].rename(columns={"moi": "file_luu_tru"})
    bang = bang.merge(xml, on="key", how="left")
    tong = tv.groupby("chi_tieu", as_index=False).agg(so_hd=("key", "nunique"), tong_truy_vet=("gia_tri", "sum"))
    tong = tk[["ma", "ten", "gia_tri"]].merge(tong, left_on="ma", right_on="chi_tieu", how="left").drop(columns="chi_tieu")
    tong["khop"] = (tong["tong_truy_vet"].isna()) | ((tong["gia_tri"] - tong["tong_truy_vet"].round()).abs() <= 1)
    save_xlsx({"TongHop": tong, "TruyVet": bang}, od / f"truy_vet_{ky}.xlsx")

# 3. Dữ liệu rút gọn cho văn bản giải trình (agent đọc file này, không đọc dữ liệu thô)
def sm(b):
    p = ROOT / "ket-qua" / ky / b / "_summary.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


cl = load_csv(in_dir(ky, 3) / "chenh_lech.csv", num=["so_tien"])
gt = {"ky": ky, "buoc1": sm("01-thu-thap"), "buoc2": sm("02-kiem-tra"), "buoc3": sm("03-doi-chieu"),
      "buoc4": sm("04-to-khai"), "buoc5": sm("05-quyet-toan") if len(ky) == 4 else None,
      "top_chenh_lech": cl.reindex(cl["so_tien"].abs().sort_values(ascending=False).index).head(15).to_dict("records") if cl is not None else [],
      "hd_loi_top": hd[hd["loi"] != ""].nlargest(15, "tong")[["key", "tong", "loi"]].to_dict("records")}
Path(od, "du_lieu_giai_trinh.json").write_text(json.dumps(gt, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

summary(od, {
    "buoc": 6, "ky": ky, "che_do": "thuc_hien" if thuc_hien else "ke_hoach", "so_file": len(kh), "da_chep": da_chep,
    "trung_ten_dich": int(kh["trung_ten_dich"].sum()), "dong_truy_vet": len(bang),
    "chi_tieu_khong_khop_truy_vet": tong.loc[~tong["khop"], "ma"].tolist() if len(tong) else [],
    "file": ["ke_hoach_luu_tru.csv", f"truy_vet_{ky}.xlsx", "du_lieu_giai_trinh.json"],
})
