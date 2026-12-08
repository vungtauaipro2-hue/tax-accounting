"""Đọc file người dùng chép vào thong-tin/ → tự điền config/cai-dat.yaml.
Dùng: python scripts/doc_thong_tin.py [--ghi-de]
  Nguồn đọc được:
  - Tờ khai thuế XML (HTKK/eTax): MST, tên, kê khai tháng/quý, số liệu tờ khai (lưu làm "kỳ trước" để tự lấy [22])
  - Giấy ĐKKD / file thông tin công ty: PDF có chữ, DOCX, XLSX, TXT
  - Hoá đơn XML trong ho-so/ (dự phòng): MST + tên công ty xuất hiện nhiều nhất
  Mặc định chỉ điền ô đang trống; --ghi-de: ghi đè giá trị cũ.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

from common import BUOC, ROOT, files, mst_hop_le, norm_mst, save_csv

import pandas as pd

TT = ROOT / "thong-tin"
CAI_DAT = ROOT / "config" / "cai-dat.yaml"
ghi_de = "--ghi-de" in sys.argv
TT.mkdir(exist_ok=True)
tim = {"ma_so_thue": [], "ten_cong_ty": [], "ke_khai_theo": []}   # (giá trị, nguồn)
khac, khong_doc = [], []


def local(tag):
    return tag.split("}", 1)[-1].lower() if isinstance(tag, str) else ""


# ---------- 1. Tờ khai XML ----------
def doc_to_khai(p):
    root = ET.parse(p).getroot()
    el = {}
    for e in root.iter():
        t = local(e.tag)
        if t not in el and e.text and e.text.strip():
            el[t] = e.text.strip()
    if "mst" not in el or not any(re.fullmatch(r"ct\d+\w?", k) for k in el):
        return False
    src = f"tờ khai {p.name}"
    tim["ma_so_thue"].append((norm_mst(el["mst"]), src))
    if el.get("tennnt"):
        tim["ten_cong_ty"].append((el["tennnt"], src))
    kieu = (el.get("kieuky") or "").upper()
    if kieu in ("M", "Q"):
        tim["ke_khai_theo"].append(("thang" if kieu == "M" else "quy", src))
    m = re.match(r"(\d{1,2})/(\d{4})", el.get("kykkhai", ""))
    if m:
        ky = f"{m[2]}-Q{int(m[1])}" if kieu == "Q" else f"{m[2]}-{int(m[1]):02d}"
        ct = [{"ma": k[2:], "ten": "", "gia_tri": float(v), "nguon": f"tờ khai đã nộp: {p.name}"}
              for k, v in el.items() if re.fullmatch(r"ct\d+\w?", k) and re.fullmatch(r"-?[\d.]+", v)]
        d = ROOT / "ket-qua" / ky / BUOC[4]
        if not (d / "to_khai.csv").exists() or ghi_de:
            d.mkdir(parents=True, exist_ok=True)
            save_csv(pd.DataFrame(ct), d / "to_khai.csv")
            khac.append(f"Đã lưu số liệu tờ khai kỳ {ky} ({len(ct)} chỉ tiêu) → kỳ sau tự lấy [22] = [43] = "
                        f"{next((c['gia_tri'] for c in ct if c['ma'] == '43'), 0):,.0f}")
    return True


# ---------- 2. Văn bản (ĐKKD, thông tin công ty) ----------
def text_of(p):
    s = p.suffix.lower()
    if s == ".pdf":
        import pdfplumber
        with pdfplumber.open(p) as pdf:
            return "\n".join((pg.extract_text() or "") for pg in pdf.pages[:5])
    if s == ".docx":
        with zipfile.ZipFile(p) as z:
            x = z.read("word/document.xml").decode("utf-8", "ignore")
        return re.sub(r"<[^>]+>", " ", re.sub(r"</w:p>", "\n", x))
    if s in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        return "\n".join(" : ".join(str(c) for c in row if c is not None)
                         for ws in wb.worksheets for row in ws.iter_rows(max_row=200, values_only=True))
    if s in (".txt", ".csv", ".md"):
        return p.read_text(encoding="utf-8", errors="ignore")
    return None


RE_MST = re.compile(r"(?:mã\s*số\s*(?:thuế|doanh\s*nghiệp)|\bMST\b|\bMSDN\b)\D{0,15}?(\d{10}(?:\s*-\s*\d{3})?)", re.I)
RE_TEN = re.compile(r"tên\s*(?:công\s*ty|doanh\s*nghiệp|người\s*nộp\s*thuế|đơn\s*vị)(?:\s*viết\s*bằng\s*tiếng\s*việt)?\s*[:：]\s*([^\n:]{5,150})", re.I)


def doc_van_ban(p):
    t = text_of(p)
    if t is None:
        return False
    if len(t.strip()) < 20:
        khong_doc.append(f"{p.name}: không có chữ (ảnh scan) → nhờ Claude đọc trực tiếp hoặc tự điền")
        return True
    for m in RE_MST.finditer(t):
        v = norm_mst(m[1].replace(" ", ""))
        if mst_hop_le(v):
            tim["ma_so_thue"].append((v, p.name))
            break
    m = RE_TEN.search(t)
    if m:
        tim["ten_cong_ty"].append((re.sub(r"\s+", " ", m[1]).strip(" .;"), p.name))
    if re.search(r"kê\s*khai\s*theo\s*quý", t, re.I):
        tim["ke_khai_theo"].append(("quy", p.name))
    return True


for p in sorted(files(TT), key=lambda x: x.suffix.lower() != ".xml"):  # tờ khai XML ưu tiên trước
    if p.name.startswith(("_", "~$")) or p.name.lower() in ("doc-toi.txt", "cai-dat.xlsx"):
        continue
    try:
        ok = doc_to_khai(p) if p.suffix.lower() == ".xml" else doc_van_ban(p)
        if not ok:
            khong_doc.append(f"{p.name}: không nhận dạng được nội dung")
    except Exception as e:  # noqa: BLE001
        khong_doc.append(f"{p.name}: lỗi đọc ({str(e)[:80]})")

# ---------- 3. Dự phòng: suy ra từ hoá đơn trong ho-so/ ----------
if not tim["ma_so_thue"]:
    dem, ten = Counter(), {}
    for p in files(ROOT / "ho-so", "*.xml")[:300]:
        muc = "nban" if "hoa-don-ra" in p.parts else "nmua" if "hoa-don-vao" in p.parts else None
        if not muc:
            continue
        try:
            for e in ET.parse(p).getroot().iter():
                if local(e.tag) == muc:
                    m_ = next((c.text for c in e if local(c.tag) == "mst"), "")
                    t_ = next((c.text for c in e if local(c.tag) == "ten"), "")
                    if m_:
                        dem[norm_mst(m_)] += 1
                        ten[norm_mst(m_)] = (t_ or "").strip()
        except Exception:  # noqa: BLE001
            continue
    if dem:
        v, n = dem.most_common(1)[0]
        tim["ma_so_thue"].append((v, f"{n} hoá đơn trong ho-so/"))
        if ten.get(v):
            tim["ten_cong_ty"].append((ten[v], f"hoá đơn trong ho-so/"))

# ---------- 4. Ghi vào cai-dat.yaml (giữ nguyên ghi chú) ----------
txt = CAI_DAT.read_text(encoding="utf-8")
ket_qua, xung_dot = {}, {}
for k, ds in tim.items():
    vals = list(dict.fromkeys(v for v, _ in ds if v))
    if not vals:
        continue
    if len(vals) > 1:
        xung_dot[k] = [f"{v} ({s})" for v, s in ds]
    v, nguon = ds[0]  # ưu tiên nguồn đọc trước: tờ khai > văn bản > hoá đơn
    cur = re.search(rf"^{k}:[ \t]*\"?([^\"#\n]*)\"?", txt, re.M)
    hien_tai = (cur[1].strip() if cur else "")
    if hien_tai and not ghi_de and k != "ke_khai_theo":
        ket_qua[k] = f"giữ nguyên '{hien_tai}' (tìm thấy '{v}' từ {nguon}; dùng --ghi-de để thay)"
        continue
    val = v if k == "ke_khai_theo" else f'"{v}"'
    txt = re.sub(rf"^{k}:[ \t]*(\"[^\"]*\"|[^\s#]*)", lambda _m: f"{k}: {val}", txt, count=1, flags=re.M)
    ket_qua[k] = f"{v}  ← {nguon}"
CAI_DAT.write_text(txt, encoding="utf-8", newline="\n")

kq = {"da_dien": ket_qua, "xung_dot": xung_dot, "thong_tin_khac": khac, "khong_doc_duoc": khong_doc,
      "con_trong": [k for k in tim if k not in ket_qua]}
(TT / "_ket_qua_doc.json").write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(kq, ensure_ascii=False))
