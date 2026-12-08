"""Hàm dùng chung cho mọi bước. Không in dữ liệu chi tiết ra stdout – chỉ in tóm tắt JSON."""
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
BUOC = {1: "01-thu-thap", 2: "02-kiem-tra", 3: "03-doi-chieu", 4: "04-to-khai",
        5: "05-quyet-toan", 6: "06-luu-tru"}


# ---------- cấu hình & đường dẫn ----------
def _yaml(p):
    return yaml.safe_load(Path(p).read_text(encoding="utf-8")) or {}


def _cai_dat():
    return _yaml(ROOT / "config" / "cai-dat.yaml")


def _rule_to_loc(q, nguong):
    """Chuyển quy tắc dạng điền ô trong cai-dat.yaml → biểu thức lọc."""
    if q.get("dieu_kien"):  # dành cho người dùng nâng cao
        return q["dieu_kien"]
    p = []
    if q.get("tu_khoa"):
        p.append(f"dien_giai.str.contains({str(q['tu_khoa'])!r}, case=False, na=False)")
    if q.get("tai_khoan"):
        p.append(f"tk_no.str.match({'^(' + str(q['tai_khoan']) + ')'!r})")
    if q.get("khong_co_hoa_don"):
        p.append("not co_hoa_don and not tk_co.str.match('^(334|338|214|242|335)')")
    if q.get("hoa_don_loi"):
        p.append("co_hoa_don and not hd_hop_le")
    if q.get("tra_tien_mat"):
        p.append("tien_mat")
        q.setdefault("tu_so_tien", nguong)
    if q.get("tu_so_tien"):
        p.append(f"so_tien >= {float(q['tu_so_tien'])}")
    return " and ".join(f"({x})" for x in p) or "so_tien != so_tien"


def cfg(name):
    """cong-ty / chi-phi-loai-tru: dựng từ config/cai-dat.yaml. Còn lại: config/nang-cao/<name>.yaml."""
    if name == "cong-ty":
        c = _cai_dat()
        n22 = c.get("chi_tieu_22_khau_tru_ky_truoc")
        return {
            "mst": str(c.get("ma_so_thue") or ""), "ten": c.get("ten_cong_ty"), "ky_ke_khai": c.get("ke_khai_theo", "thang"),
            "nguong": {"tien_mat_gtgt": c.get("tien_mat_toi_da", 5000000), "tien_mat_tndn": c.get("tien_mat_toi_da", 5000000),
                       "can_hop_dong": c.get("hoa_don_can_hop_dong", 20000000), "sai_so": c.get("sai_so_lam_tron", 10),
                       "ngay_ghep_sao_ke": c.get("so_ngay_ghep_thanh_toan", 90)},
            "nhap_tay": {"22": n22, "37": c.get("chi_tieu_37_dieu_chinh_giam") or 0,
                         "38": c.get("chi_tieu_38_dieu_chinh_tang") or 0, "39a": 0,
                         "42": c.get("chi_tieu_42_de_nghi_hoan") or 0},
            "tai_khoan": {k: str(c.get("tk_" + v, d)) for k, v, d in [
                ("mua_vao_mac_dinh", "mua_vao", "642"), ("thue_dau_vao", "thue_dau_vao", "1331"),
                ("phai_tra", "phai_tra", "331"), ("phai_thu", "phai_thu", "131"), ("doanh_thu", "doanh_thu", "5111"),
                ("thue_dau_ra", "thue_dau_ra", "33311"), ("tien_gui", "ngan_hang", "1121"),
                ("tien_mat", "tien_mat", "1111"), ("cho_xu_ly", "cho_xu_ly", "3388")]},
            "theo_mst": {str(k): str(v) for k, v in (c.get("tk_theo_nha_cung_cap") or {}).items()},
        }
    if name == "chi-phi-loai-tru":
        c = _cai_dat()
        ng = c.get("tien_mat_toi_da", 5000000)
        return {"pham_vi_tk_chi_phi": "^(" + str(c.get("tk_chi_phi", "6|8")) + ")",
                "quy_tac": [{"ma": f"LT{i + 1:02d}", "ten": q.get("ten", f"Quy tắc {i + 1}"), "can_cu": q.get("can_cu", ""),
                             "muc_do": q.get("ket_luan", "xem_xet"), "loc": _rule_to_loc(dict(q), ng)}
                            for i, q in enumerate(c.get("quy_tac_loai_tru") or [])]}
    data = _yaml(ROOT / "config" / "nang-cao" / f"{name}.yaml")
    if name == "cot-du-lieu":  # gộp tên cột người dùng thêm ở cai-dat.yaml
        for nhom, cols in (_cai_dat().get("ten_cot_them") or {}).items():
            for k, v in (cols or {}).items():
                data.setdefault(nhom, {}).setdefault(k, [])
                data[nhom][k] += [v] if isinstance(v, str) else list(v or [])
    return data


def lay_ky():
    if len(sys.argv) < 2:
        sys.exit("Thiếu tham số kỳ. Ví dụ: 2026-11 | 2026-Q4 | 2026")
    return sys.argv[1].strip()


def ho_so(ky):
    return ROOT / "ho-so" / ky


def out_dir(ky, buoc):
    d = ROOT / "ket-qua" / ky / BUOC[buoc]
    d.mkdir(parents=True, exist_ok=True)
    return d


def in_dir(ky, buoc):
    return ROOT / "ket-qua" / ky / BUOC[buoc]


def ky_range(ky):
    if re.fullmatch(r"\d{4}", ky):
        y = int(ky)
        return date(y, 1, 1), date(y, 12, 31)
    m = re.fullmatch(r"(\d{4})-Q([1-4])", ky, re.I)
    if m:
        y, q = int(m[1]), int(m[2])
        s = date(y, 3 * q - 2, 1)
        e = (pd.Timestamp(y, 3 * q, 1) + pd.offsets.MonthEnd(0)).date()
        return s, e
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", ky)
    if m:
        y, mo = int(m[1]), int(m[2])
        return date(y, mo, 1), (pd.Timestamp(y, mo, 1) + pd.offsets.MonthEnd(0)).date()
    sys.exit(f"Kỳ không hợp lệ: {ky}")


def ky_truoc(ky):
    s, _ = ky_range(ky)
    p = pd.Timestamp(s) - pd.Timedelta(days=1)
    if re.fullmatch(r"\d{4}-Q\d", ky, re.I):
        return f"{p.year}-Q{(p.month - 1) // 3 + 1}"
    if re.fullmatch(r"\d{4}", ky):
        return str(p.year)
    return f"{p.year}-{p.month:02d}"


# ---------- chuẩn hoá giá trị ----------
def money(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return 0.0
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace(" ", "")
    if not s or s.lower() in ("nan", "none", "-"):
        return 0.0
    neg = (s.startswith("(") and s.endswith(")")) or s.startswith("-")
    s = re.sub(r"[^\d.,]", "", s)
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif s.count(".") > 1 or (s.count(".") == 1 and len(s.split(".")[1]) == 3):
        s = s.replace(".", "")
    elif s.count(",") > 1 or (s.count(",") == 1 and len(s.split(",")[1]) == 3):
        s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    v = float(s) if s else 0.0
    return -v if neg else v


def to_date(x):
    if x is None or str(x).strip() in ("", "nan", "NaT", "None"):
        return pd.NaT
    s = str(x).strip()
    if re.match(r"\d{4}-\d{2}-\d{2}", s):
        return pd.to_datetime(s[:10], errors="coerce")
    return pd.to_datetime(s, dayfirst=True, errors="coerce")


def so_hd(x):
    """Chuẩn hoá số hoá đơn: bỏ số 0 đầu."""
    s = re.sub(r"\D", "", str(x or ""))
    return str(int(s)) if s else ""


def norm_mst(s):
    s = str(s or "").strip()
    if s.lower() == "nan":
        return ""
    return re.sub(r"[^0-9-]", "", s)


_W = [31, 29, 23, 19, 17, 13, 7, 5, 3]


def mst_hop_le(s):
    s = norm_mst(s)
    if not s:
        return False
    parts = s.split("-")
    base = parts[0]
    if len(parts) > 1 and not re.fullmatch(r"\d{3}", parts[1]):
        return False
    if len(base) == 12 and base.isdigit():      # số định danh cá nhân dùng làm MST
        return True
    if len(base) != 10 or not base.isdigit():
        return False
    return 10 - sum(int(d) * w for d, w in zip(base[:9], _W)) % 11 == int(base[9])


def to_bool(series):
    return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes", "x"])


def norm_tsuat(t):
    t = str(t or "").strip().upper().replace(" ", "")
    if t in ("", "NAN"):
        return "KHAC"
    if t.startswith("KHAC"):
        return "KHAC"
    if t in ("KCT", "KKKNT"):
        return t
    m = re.match(r"^(\d+(?:[.,]\d+)?)%?$", t)
    if m:
        v = float(m[1].replace(",", "."))
        v = v * 100 if v < 1 and v != 0 else v
        return f"{v:g}%"
    return t


# ---------- đọc / ghi bảng ----------
COT_THIEU = []      # cảnh báo cột không tìm thấy → in trong _summary.json
COT_BAT_BUOC = {"sao_ke": ["ngay", "ghi_no", "ghi_co", "noi_dung"],
                "so_sach": ["ngay", "so_ct", "dien_giai", "tk_no", "tk_co", "so_tien", "so_hd"],
                "hop_dong": ["so_hop_dong", "mst"], "bang_luong": ["ho_ten", "tong_luong"], "so_quy": ["chi", "thu"]}


def read_mapped(path, nhom):
    """Đọc xlsx/csv của nhóm (sao_ke, so_sach...), tự dò dòng tiêu đề, trả DataFrame với tên cột chuẩn."""
    mapping = cfg("cot-du-lieu")[nhom]
    path = Path(path)
    if path.suffix.lower() in (".csv", ".txt"):
        raw = pd.read_csv(path, header=None, dtype=str, encoding="utf-8-sig", sep=None, engine="python")
    else:
        raw = pd.read_excel(path, header=None, dtype=str)
    alias = {k: [a.lower() for a in v] for k, v in mapping.items() if isinstance(v, list)}
    hdr_i = mapping.get("dong_tieu_de", "auto")
    if hdr_i == "auto":
        best, hdr_i = -1, 0
        for i in range(min(40, len(raw))):
            cells = {str(c).strip().lower() for c in raw.iloc[i]}
            n = sum(bool(cells & set(al)) for al in alias.values())
            if n > best:
                best, hdr_i = n, i
    hdr = [str(c).strip().lower() for c in raw.iloc[hdr_i]]
    body = raw.iloc[hdr_i + 1:].reset_index(drop=True)
    cols = {}
    for k, al in alias.items():
        j = next((j for j, c in enumerate(hdr) if c in al), None)
        cols[k] = body.iloc[:, j].values if j is not None else [None] * len(body)
        if j is None and k in COT_BAT_BUOC.get(nhom, []):
            COT_THIEU.append(f"{path.name}: không thấy cột '{k}' → thêm tên cột vào cai-dat.yaml mục 6, nhóm {nhom}")
    df = pd.DataFrame(cols).dropna(how="all")
    df["_file"] = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
    return df


def files(folder, pattern="*", exclude=None):
    folder = Path(folder)
    if not folder.exists():
        return []
    out = [p for p in folder.rglob(pattern) if p.is_file() and not p.name.startswith(("~$", "."))]
    if exclude:
        out = [p for p in out if not re.search(exclude, p.name, re.I)]
    return sorted(out)


def save_csv(df, path):
    df.to_csv(path, index=False, encoding="utf-8-sig")


def load_csv(path, num=(), boolean=()):
    path = Path(path)
    if not path.exists():
        return None
    df = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    for c in num:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    for c in boolean:
        if c in df:
            df[c] = to_bool(df[c])
    return df


def save_xlsx(sheets, path):
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        for name, df in sheets.items():
            df.to_excel(w, sheet_name=name[:31], index=False)
            ws = w.sheets[name[:31]]
            ws.freeze_panes = "A2"
            for col in ws.columns:
                width = max((len(str(c.value)) for c in col[:200] if c.value is not None), default=8)
                ws.column_dimensions[col[0].column_letter].width = min(max(width + 2, 8), 50)


def summary(d, data):
    """Ghi _summary.json và in bản rút gọn – đây là thứ duy nhất agent cần đọc."""
    if COT_THIEU:
        data["cot_khong_tim_thay"] = sorted(set(COT_THIEU))[:10]
    Path(d, "_summary.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str),
                                        encoding="utf-8")
    print(json.dumps(data, ensure_ascii=False, default=str))


def require(path, buoc_truoc):
    if path is None or (isinstance(path, Path) and not path.exists()):
        sys.exit(f"Thiếu kết quả bước {buoc_truoc}. Chạy bước {buoc_truoc} trước.")
