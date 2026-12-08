"""Bước 1 – Thu thập chứng từ: quét thư mục, đọc HĐĐT XML, lập bảng kê vào/ra, liệt kê hồ sơ thiếu.
Dùng: python scripts/b1_thu_thap.py <ky>
"""
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

from common import (ROOT, cfg, files, ho_so, ky_range, lay_ky, money, norm_mst, norm_tsuat, out_dir,
                    save_csv, save_xlsx, so_hd, summary, to_date)

LOAI = {"hoa-don-vao": "hd_vao", "hoa-don-ra": "hd_ra", "sao-ke": "sao_ke", "bang-luong": "bang_luong",
        "hop-dong": "hop_dong", "so-sach": "so_sach", "bao-cao": "bao_cao"}


def strip_ns(root):
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def txt(root, path):
    el = root.find(path)
    return (el.text or "").strip() if el is not None and el.text else ""


def doc_xml(p, mst_cty):
    root = strip_ns(ET.parse(p).getroot())
    hd = root if root.tag == "HDon" else root.find(".//HDon")
    if hd is None:
        raise ValueError("Không phải HĐĐT (thiếu thẻ HDon)")
    tt, nd, tto = "./DLHDon/TTChung/", "./DLHDon/NDHDon/", "./DLHDon/NDHDon/TToan/"
    r = {
        "mau_so": txt(hd, tt + "KHMSHDon"), "khhd": txt(hd, tt + "KHHDon"), "so_hd": so_hd(txt(hd, tt + "SHDon")),
        "ngay": to_date(txt(hd, tt + "NLap")), "httt": txt(hd, tt + "HTTToan"), "tchd": txt(hd, tt + "TCHDon"),
        "mst_ban": norm_mst(txt(hd, nd + "NBan/MST")), "ten_ban": txt(hd, nd + "NBan/Ten"),
        "mst_mua": norm_mst(txt(hd, nd + "NMua/MST")), "ten_mua": txt(hd, nd + "NMua/Ten"),
        "truoc_thue": money(txt(hd, tto + "TgTCThue")), "thue": money(txt(hd, tto + "TgTThue")),
        "tong": money(txt(hd, tto + "TgTTTBSo")), "mccqt": txt(hd, ".//MCCQT"),
    }
    # Chi tiết theo thuế suất
    ts = [{"tsuat": norm_tsuat(txt(x, "TSuat")), "thtien": money(txt(x, "ThTien")), "tthue": money(txt(x, "TThue"))}
          for x in hd.findall(tto + "THTTLTSuat/LTSuat")]
    if not ts:  # dự phòng: cộng từ dòng hàng
        tmp = {}
        for x in hd.findall("./DLHDon/NDHDon/DSHHDVu/HHDVu"):
            k = norm_tsuat(txt(x, "TSuat"))
            tmp.setdefault(k, [0.0, 0.0])
            tmp[k][0] += money(txt(x, "ThTien"))
            tmp[k][1] += money(txt(x, "TThue"))
        ts = [{"tsuat": k, "thtien": v[0], "tthue": v[1]} for k, v in tmp.items()]
    folder = p.relative_to(ho_so_dir).parts[0]
    if r["mst_ban"] == mst_cty:
        r["huong"] = "ra"
    elif r["mst_mua"] == mst_cty:
        r["huong"] = "vao"
    else:
        r["huong"] = {"hd_vao": "vao", "hd_ra": "ra"}.get(LOAI.get(folder), "khong_ro")
        r["canh_bao_huong"] = "MST công ty không có trên HĐ – xác định theo thư mục"
    r["key"] = f"{r['mst_ban']}|{r['khhd']}|{r['so_hd']}"
    r["file"] = str(p.relative_to(ROOT))
    return r, ts


ky = lay_ky()
ho_so_dir = ho_so(ky)
if not ho_so_dir.exists():
    raise SystemExit(f"Không có thư mục ho-so/{ky}. Chạy: python scripts/init_ky.py {ky}")
ct, dm = cfg("cong-ty"), cfg("danh-muc-ho-so")
mst_cty = norm_mst(ct["mst"])
tu, den = ky_range(ky)
od = out_dir(ky, 1)

# 1. Kiểm kê file
inv = []
for p in files(ho_so_dir):
    rel = p.relative_to(ho_so_dir)
    inv.append({"file": str(p.relative_to(ROOT)), "loai": LOAI.get(rel.parts[0], "khac"),
                "ext": p.suffix.lower(), "kb": round(p.stat().st_size / 1024, 1)})
inv = pd.DataFrame(inv, columns=["file", "loai", "ext", "kb"])
save_csv(inv, od / "kiem_ke_file.csv")

# 2. Đọc HĐĐT XML
hds, tss, loi = [], [], []
for p in files(ho_so_dir, "*.xml"):
    try:
        r, ts = doc_xml(p, mst_cty)
        if r["key"] not in {h["key"] for h in hds}:  # HĐ trùng: không cộng thuế suất 2 lần
            tss += [{"key": r["key"], "huong": r["huong"], **t} for t in ts]
        hds.append(r)
    except Exception as e:  # noqa: BLE001
        loi.append({"file": str(p.relative_to(ROOT)), "loi": str(e)[:200]})
hd = pd.DataFrame(hds)
if not hd.empty:
    d = pd.to_datetime(hd["ngay"], errors="coerce")
    hd["ngoai_ky"] = ~((d >= pd.Timestamp(tu)) & (d <= pd.Timestamp(den)))
    hd["ngay"] = d.dt.strftime("%Y-%m-%d")
cols = ["key", "huong", "ngay", "mau_so", "khhd", "so_hd", "mst_ban", "ten_ban", "mst_mua", "ten_mua",
        "truoc_thue", "thue", "tong", "httt", "tchd", "mccqt", "ngoai_ky", "canh_bao_huong", "file"]
hd = hd.reindex(columns=cols)
save_csv(hd, od / "hoa_don.csv")
save_csv(pd.DataFrame(tss, columns=["key", "huong", "tsuat", "thtien", "tthue"]), od / "thue_suat.csv")
save_csv(pd.DataFrame(loi, columns=["file", "loi"]), od / "loi_doc.csv")

# 3. Bảng kê cho người dùng
ten_cot = {"ngay": "Ngày HĐ", "mau_so": "Mẫu số", "khhd": "Ký hiệu", "so_hd": "Số HĐ", "mst_ban": "MST người bán",
           "ten_ban": "Người bán", "mst_mua": "MST người mua", "ten_mua": "Người mua", "truoc_thue": "Tiền trước thuế",
           "thue": "Thuế GTGT", "tong": "Tổng thanh toán", "ngoai_ky": "Ngoài kỳ", "file": "File gốc"}
bk = {}
for h, ten in (("vao", "MuaVao"), ("ra", "BanRa")):
    x = hd[hd["huong"] == h].sort_values(["ngay", "so_hd"])[list(ten_cot)].rename(columns=ten_cot)
    bk[ten] = x
save_xlsx(bk, od / f"bang_ke_hoa_don_{ky}.xlsx")

# 4. Đối chiếu danh mục hồ sơ
la_nam = len(ky) == 4
thieu = []
for m in dm.get("ho_so", []):
    if m.get("ap_dung") == "nam" and not la_nam:
        continue
    n = len(list(ho_so_dir.glob(m["mau"])))
    if n < m.get("toi_thieu", 1):
        thieu.append({"ma": m["ma"], "ten": m["ten"], "mau": m["mau"], "co": n, "can": m.get("toi_thieu", 1)})
pdf_stems = {Path(f).stem for f in inv.loc[inv["ext"] == ".pdf", "file"]}
xml_stems = {Path(f).stem for f in hd["file"].dropna()}
if dm.get("can_pdf_kem_xml"):
    thieu += [{"ma": "PDF-HD", "ten": "Thiếu PDF kèm XML", "mau": s, "co": 0, "can": 1} for s in xml_stems - pdf_stems]
pdf_le = inv[(inv["ext"] == ".pdf") & inv["loai"].isin(["hd_vao", "hd_ra"])]
pdf_le = pdf_le[~pdf_le["file"].map(lambda f: Path(f).stem).isin(xml_stems)]
save_csv(pd.DataFrame(thieu, columns=["ma", "ten", "mau", "co", "can"]), od / "ho_so_thieu.csv")
save_csv(pdf_le, od / "pdf_khong_co_xml.csv")

summary(od, {
    "buoc": 1, "ky": ky, "tong_file": len(inv), "theo_loai": inv["loai"].value_counts().to_dict(),
    "hd_vao": int((hd["huong"] == "vao").sum()), "hd_ra": int((hd["huong"] == "ra").sum()),
    "hd_khong_ro_huong": int((hd["huong"] == "khong_ro").sum()),
    "hd_ngoai_ky": int(hd["ngoai_ky"].fillna(False).astype(bool).sum()),
    "xml_loi_doc": len(loi), "pdf_khong_co_xml": len(pdf_le),
    "ho_so_thieu": [t["ma"] for t in thieu][:20], "so_ho_so_thieu": len(thieu),
    "file": ["hoa_don.csv", "thue_suat.csv", f"bang_ke_hoa_don_{ky}.xlsx", "ho_so_thieu.csv",
             "pdf_khong_co_xml.csv", "loi_doc.csv"],
})
