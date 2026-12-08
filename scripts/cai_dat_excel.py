"""Bảng cài đặt Excel (thong-tin/CAI-DAT.xlsx) ⇄ config/cai-dat.yaml.
Người dùng sửa Excel; công cụ ghi sang YAML (giữ nguyên ghi chú), và ngược lại.
Dùng: python scripts/cai_dat_excel.py tao      → tạo/cập nhật Excel từ YAML
      python scripts/cai_dat_excel.py nhap     → ghi Excel vào YAML
"""
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CAI_DAT = ROOT / "config" / "cai-dat.yaml"
EXCEL = ROOT / "thong-tin" / "CAI-DAT.xlsx"

CO = ("có", "co", "x", "true", "yes", "1", "đúng")
# (khoá, nội dung, kiểu, hướng dẫn)   kiểu: chu | so | tk | chon:a|b | tu_dong
TRUONG = [
    ("#", "1. CÔNG TY", None, ""),
    ("ma_so_thue", "Mã số thuế", "chu", "BẮT BUỘC. 10 số (hoặc 10 số-3 số)"),
    ("ten_cong_ty", "Tên công ty", "chu", "VD: CÔNG TY TNHH ABC"),
    ("ke_khai_theo", "Kê khai theo", "chon:thang|quy", "Chọn: thang hoặc quy"),
    ("#", "2. NGƯỠNG KIỂM TRA (đồng) – tự kiểm tra theo quy định hiện hành", None, ""),
    ("tien_mat_toi_da", "Ngưỡng tiền mặt", "so", "HĐ từ mức này trả tiền mặt → không được khấu trừ/trừ chi phí"),
    ("hoa_don_can_hop_dong", "HĐ phải có hợp đồng từ", "so", ""),
    ("sai_so_lam_tron", "Sai số làm tròn", "so", "Chênh lệch nhỏ hơn mức này coi như khớp"),
    ("so_ngay_ghep_thanh_toan", "Số ngày ghép thanh toán", "so", "Tìm giao dịch NH trong ± bao nhiêu ngày quanh ngày HĐ"),
    ("#", "3. TÀI KHOẢN ĐỀ XUẤT BÚT TOÁN", None, ""),
    ("tk_mua_vao", "TK mua vào (Nợ)", "tk", "642 / 156 / 152 / 211…"),
    ("tk_thue_dau_vao", "TK thuế đầu vào", "tk", ""),
    ("tk_phai_tra", "TK phải trả NCC", "tk", ""),
    ("tk_phai_thu", "TK phải thu KH", "tk", ""),
    ("tk_doanh_thu", "TK doanh thu", "tk", ""),
    ("tk_thue_dau_ra", "TK thuế đầu ra", "tk", ""),
    ("tk_ngan_hang", "TK ngân hàng", "tk", ""),
    ("tk_tien_mat", "TK tiền mặt", "tk", ""),
    ("tk_cho_xu_ly", "TK chờ xử lý", "tk", "Giao dịch chưa rõ ghi tạm TK này"),
    ("tk_chi_phi", "TK được coi là chi phí", "tk", "Cách nhau bằng |   VD: 152|153|156|211|242|6|8"),
    ("#", "4. SỐ NHẬP TAY TỜ KHAI GTGT", None, ""),
    ("chi_tieu_22_khau_tru_ky_truoc", "[22] Thuế còn được khấu trừ kỳ trước", "tu_dong",
     "Ghi 'tự động' → lấy [43] kỳ trước. Kỳ đầu dùng công cụ thì ghi số thật"),
    ("chi_tieu_37_dieu_chinh_giam", "[37] Điều chỉnh giảm", "so", ""),
    ("chi_tieu_38_dieu_chinh_tang", "[38] Điều chỉnh tăng", "so", ""),
    ("chi_tieu_42_de_nghi_hoan", "[42] Đề nghị hoàn", "so", ""),
]
COT_QT = [("ten", "Tên quy tắc"), ("tu_khoa", "Từ khoá (cách nhau |)"), ("tai_khoan", "TK Nợ bắt đầu bằng"),
          ("tu_so_tien", "Từ số tiền"), ("khong_co_hoa_don", "Không có HĐ"), ("hoa_don_loi", "HĐ lỗi"),
          ("tra_tien_mat", "Trả tiền mặt"), ("ket_luan", "Kết luận"), ("can_cu", "Căn cứ pháp lý")]
BOOL_QT = {"khong_co_hoa_don", "hoa_don_loi", "tra_tien_mat"}
NHOM_COT = "sao_ke, so_sach, hop_dong, bang_luong, so_quy"


def doc_yaml():
    return yaml.safe_load(CAI_DAT.read_text(encoding="utf-8")) or {}


# ---------------- YAML → Excel ----------------
def tao_excel(c=None):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    c = doc_yaml() if c is None else c
    wb = Workbook()
    dam, nen_muc = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
    nen_o = PatternFill("solid", fgColor="FFF2CC")

    def dau(ws, tieu_de, cot, rong):
        ws.append([tieu_de])
        ws["A1"].font = Font(bold=True, size=13)
        ws.append(cot)
        for i, w in enumerate(rong):
            ws.cell(2, i + 1).font = dam
            ws.column_dimensions[chr(65 + i)].width = w
        ws.freeze_panes = "A3"

    # Sheet 1
    ws = wb.active
    ws.title = "Cài đặt"
    dau(ws, "CÀI ĐẶT – chỉ sửa ô màu vàng (cột C). Lưu file (Ctrl+S) là xong.",
        ["Mã (đừng sửa)", "Nội dung", "Giá trị", "Hướng dẫn"], [30, 38, 26, 70])
    dv_kk = DataValidation(type="list", formula1='"thang,quy"', allow_blank=False)
    ws.add_data_validation(dv_kk)
    for k, ten, kieu, hd in TRUONG:
        if k == "#":
            ws.append(["", ten])
            r = ws.max_row
            for col in range(1, 5):
                ws.cell(r, col).fill = nen_muc
            ws.cell(r, 2).font = dam
            continue
        v = c.get(k)
        if kieu == "tu_dong" and v in (None, ""):
            v = "tự động"
        ws.append([k, ten, "" if v is None else (str(v) if kieu in ("chu", "tk") else v), hd])
        o = ws.cell(ws.max_row, 3)
        o.fill = nen_o
        if kieu in ("chu", "tk"):
            o.number_format = "@"
        elif kieu == "so":
            o.number_format = "#,##0"
        if kieu.startswith("chon"):
            dv_kk.add(o)
        ws.cell(ws.max_row, 1).font = Font(color="999999")

    # Sheet 2
    ws = wb.create_sheet("Loại trừ chi phí")
    dau(ws, "QUY TẮC LOẠI TRỪ CHI PHÍ (quyết toán năm). Mỗi dòng 1 quy tắc; khoản chi khớp TẤT CẢ ô đã điền sẽ bị liệt kê.",
        [t for _, t in COT_QT], [30, 28, 20, 14, 13, 10, 13, 12, 40])
    dv_b = DataValidation(type="list", formula1='"có"', allow_blank=True)
    dv_kl = DataValidation(type="list", formula1='"loai_tru,xem_xet"', allow_blank=True)
    ws.add_data_validation(dv_b)
    ws.add_data_validation(dv_kl)
    qts = c.get("quy_tac_loai_tru") or []
    for q in qts:
        ws.append([("có" if q.get(k) else "") if k in BOOL_QT else q.get(k, "") for k, _ in COT_QT])
    for r in range(3, max(len(qts) + 3, 3) + 30):
        for i, (k, _) in enumerate(COT_QT, 1):
            o = ws.cell(r, i)
            o.fill = nen_o
            if k in BOOL_QT:
                dv_b.add(o)
            elif k == "ket_luan":
                dv_kl.add(o)
            elif k == "tai_khoan":
                o.number_format = "@"
    ws.append([])
    ws.append(["Kết luận: loai_tru = chắc chắn không được trừ · xem_xet = cần bạn duyệt. "
               "Ô 'Không có HĐ / HĐ lỗi / Trả tiền mặt': chọn 'có' hoặc để trống."])

    # Sheet 3
    ws = wb.create_sheet("TK theo NCC")
    dau(ws, "NHÀ CUNG CẤP HẠCH TOÁN TK RIÊNG (tuỳ chọn)", ["MST nhà cung cấp", "TK ghi Nợ", "Ghi chú"], [22, 14, 40])
    for mst, tk in (c.get("tk_theo_nha_cung_cap") or {}).items():
        ws.append([str(mst), str(tk)])
    for r in range(3, ws.max_row + 30):
        for col in (1, 2):
            ws.cell(r, col).number_format = "@"
            ws.cell(r, col).fill = nen_o

    # Sheet 4
    ws = wb.create_sheet("Tên cột riêng")
    dau(ws, f"CHỈ ĐIỀN KHI CÔNG CỤ BÁO 'không tìm thấy cột'. Nhóm: {NHOM_COT}",
        ["Nhóm file", "Tên cột chuẩn", "Tên cột trong file của bạn"], [16, 18, 36])
    for nhom, cols in (c.get("ten_cot_them") or {}).items():
        for chuan, rieng in (cols or {}).items():
            ws.append([nhom, chuan, rieng if isinstance(rieng, str) else ", ".join(map(str, rieng or []))])
    for r in range(3, ws.max_row + 20):
        for col in (1, 2, 3):
            ws.cell(r, col).fill = nen_o
    ws.append([])
    ws.append(["VD: sao_ke | ghi_no | PS Nợ      ·  so_sach | so_hd | Số HĐ GTGT"])
    for w in wb.worksheets:
        for row in w.iter_rows(min_row=3):
            for o in row:
                o.alignment = Alignment(vertical="top")
    EXCEL.parent.mkdir(exist_ok=True)
    wb.save(EXCEL)


# ---------------- Excel → YAML ----------------
def _str(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _so(v, ten, loi):
    s = _str(v).replace(",", "").replace(".", "").replace(" ", "") if not isinstance(v, (int, float)) else v
    try:
        return int(s) if not isinstance(s, float) else (int(s) if s.is_integer() else s)
    except (TypeError, ValueError):
        loi.append(f"'{ten}': '{v}' không phải số")
        return None


def doc_excel():
    """Trả về (giá trị mới, lỗi)."""
    from openpyxl import load_workbook
    wb = load_workbook(EXCEL, data_only=True)
    moi, loi = {}, []
    kieu_cua = {k: (ten, kieu) for k, ten, kieu, _ in TRUONG if k != "#"}

    for row in wb["Cài đặt"].iter_rows(min_row=3, values_only=True):
        k = _str(row[0]) if row else ""
        if k not in kieu_cua:
            continue
        ten, kieu = kieu_cua[k]
        v = row[2] if len(row) > 2 else None
        s = _str(v)
        if kieu == "tu_dong":
            moi[k] = None if s.lower() in ("", "tự động", "tu dong", "auto") else _so(v, ten, loi)
        elif kieu == "so":
            moi[k] = 0 if s == "" else _so(v, ten, loi)
        elif kieu.startswith("chon"):
            ds = kieu[5:].split("|")
            if s.lower() not in ds:
                loi.append(f"'{ten}': phải là {' hoặc '.join(ds)} (đang là '{s}')")
            else:
                moi[k] = s.lower()
        elif k == "ma_so_thue" and s:
            s = re.sub(r"\s", "", s)
            if s.isdigit() and len(s) < 10:
                s = s.zfill(10)  # Excel làm mất số 0 đầu
            if not re.fullmatch(r"\d{10}(-\d{3})?", s):
                loi.append(f"'Mã số thuế': '{s}' không đúng dạng 10 số")
            moi[k] = s
        else:
            moi[k] = s
        if moi.get(k, 0) is None and kieu != "tu_dong":
            moi.pop(k)

    qts = []
    for i, row in enumerate(wb["Loại trừ chi phí"].iter_rows(min_row=3, values_only=True), 3):
        d = dict(zip([k for k, _ in COT_QT], row))
        if not _str(d.get("ten")):
            if any(_str(x) for x in row[1:len(COT_QT)]):
                loi.append(f"Loại trừ chi phí dòng {i}: thiếu tên quy tắc")
            continue
        if _str(d["ten"]).startswith("Kết luận:"):
            continue
        q = {"ten": _str(d["ten"])}
        for k, _ in COT_QT[1:]:
            s = _str(d.get(k))
            if not s:
                continue
            if k in BOOL_QT:
                if s.lower() in CO:
                    q[k] = True
            elif k == "tu_so_tien":
                q[k] = _so(d[k], f"dòng {i} – Từ số tiền", loi)
            elif k == "ket_luan" and s not in ("loai_tru", "xem_xet"):
                loi.append(f"Loại trừ chi phí dòng {i}: Kết luận phải là loai_tru hoặc xem_xet")
            else:
                q[k] = s
        q.setdefault("ket_luan", "xem_xet")
        qts.append(q)
    moi["quy_tac_loai_tru"] = qts

    ncc = {}
    for i, row in enumerate(wb["TK theo NCC"].iter_rows(min_row=3, values_only=True), 3):
        mst, tk = _str(row[0]), _str(row[1] if len(row) > 1 else "")
        if mst and tk:
            ncc[mst.zfill(10) if mst.isdigit() else mst] = tk
        elif mst or tk:
            loi.append(f"TK theo NCC dòng {i}: cần đủ MST và TK")
    moi["tk_theo_nha_cung_cap"] = ncc

    cot = {}
    for row in wb["Tên cột riêng"].iter_rows(min_row=3, values_only=True):
        n, chuan, rieng = (_str(x) for x in (list(row) + [None] * 3)[:3])
        if n and chuan and rieng and not n.startswith("VD:"):
            cot.setdefault(n, {})[chuan] = rieng
    moi["ten_cot_them"] = cot
    return moi, loi


def _scalar(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return json.dumps(v, ensure_ascii=False)  # chuỗi trong ngoặc kép, hợp lệ YAML


def _thay_khoi(txt, k, obj):
    """Thay khối lồng nhau dưới 'k:' (các dòng thụt lề) bằng obj."""
    m = re.search(rf"^{k}:.*\n((?:[ \t]+.*\n|[ \t]*\n)*)", txt, re.M)
    body = yaml.safe_dump(obj, allow_unicode=True, sort_keys=False, default_flow_style=False, width=200) if obj else ""
    if k == "quy_tac_loai_tru":
        body = body.replace("\n- ", "\n\n- ")
    moi = f"{k}:" + ("\n" + "".join(("  " + ln if ln.strip() else "") + "\n" for ln in body.splitlines()) if obj else "\n")
    if not m:
        return txt.rstrip("\n") + "\n\n" + moi
    dong = m[1].split("\n")[:-1]
    so_dong_trong = len(dong) - len("\n".join(dong).rstrip().split("\n")) if "".join(dong).strip() else len(dong)
    return txt[:m.start()] + moi + "\n" * so_dong_trong + txt[m.end():]


def nhap_excel():
    """Ghi Excel vào YAML. Trả về dict tóm tắt."""
    moi, loi = doc_excel()
    if loi:
        return {"loi_excel": loi, "da_ghi": False}
    txt = CAI_DAT.read_text(encoding="utf-8")
    cu = yaml.safe_load(txt) or {}
    doi = []
    for k, v in moi.items():
        if k in ("quy_tac_loai_tru", "tk_theo_nha_cung_cap", "ten_cot_them"):
            if (cu.get(k) or ([] if k == "quy_tac_loai_tru" else {})) != v:
                txt = _thay_khoi(txt, k, v)
                doi.append(k)
            continue
        if str(cu.get(k) if cu.get(k) is not None else "") == str(v if v is not None else ""):
            continue
        txt, n = re.subn(rf"^{k}:[ \t]*(\"(?:[^\"\\]|\\.)*\"|[^\s#]*)", lambda _m: f"{k}: {_scalar(v)}",
                         txt, count=1, flags=re.M)
        if n:
            doi.append(f"{k}: {cu.get(k)!r} → {v!r}")
    if not doi:
        return {"da_ghi": False, "thay_doi": []}
    try:
        yaml.safe_load(txt)
    except yaml.YAMLError as e:
        return {"loi_excel": [f"Không ghi được (lỗi nội bộ): {e}"], "da_ghi": False}
    CAI_DAT.write_text(txt, encoding="utf-8", newline="\n")
    return {"da_ghi": True, "thay_doi": doi}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    lenh = sys.argv[1] if len(sys.argv) > 1 else "tao"
    if lenh == "nhap":
        print(json.dumps(nhap_excel(), ensure_ascii=False))
    else:
        tao_excel()
        print(f"Đã tạo {EXCEL.relative_to(ROOT)}")
