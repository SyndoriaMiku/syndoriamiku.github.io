# Story Studio

Bộ công cụ desktop (Qt) để **dịch truyện Trung → Việt**, **quét tên riêng**, **biên tập thư viện truyện**, và xuất bản trang đọc tĩnh trên GitHub Pages. Xử lý chạy trên máy; truyện được đồng bộ lên **Cloudflare R2** sau mỗi lần lưu.

## Tính năng

- **Dịch theo đợt** qua API SangTacViet; cửa sổ Review sửa từng câu, kiểm tra lỗi, tự lưu nháp.
- **Từ điển tên** (`name.cfg`), name tạm cho từng lượt dịch, sửa tên hàng loạt.
- **Quét tên**: MoxhiMT-30-Tag (mặc định) + BERT (fallback), gợi ý Hán-Việt/dịch, bám cụm tên bằng `names.json`.
- **Biên tập thư viện**: thêm/xoá truyện-chương, phân chương bằng regex, tìm–thay trong cả truyện, sao lưu trước khi ghi.
- **Lưu an toàn**: ghi JSON atomic, backup `list.json`, đồng bộ R2 (nén, manifest, chống xoá hàng loạt, khôi phục).
- **Trang đọc**: GitHub Pages giữ khung HTML/JS; dữ liệu chương đọc qua Worker từ R2 — không cần deploy lại khi thêm truyện.

## Kiến trúc

```
studio.py (vỏ Qt, sidebar, chân R2)
├── builder.py  (TranslatorWindow) ─┐
├── editor.py   (EditorWindow) ─────┤→ translator_core.py / editor_core.py  (logic, không UI)
└── qt_widgets.py                   └→ library_store.py  (ghi file atomic, catalog)
                                       r2_store.py       (đồng bộ Cloudflare R2)
                                       gpu_name_scanner.py / moxhi_scanner.py  (quét tên)
                                       name_glossary.py, han_viet.py, name_suggestions.py
```

- `library/`, `stories/` là bản chính trên máy (**gitignored**) rồi được đẩy lên R2.
- `names.json` (từ điển tên khai thác) được commit; `name.cfg`, `editor_config.json`, `models/` chỉ có trên máy.
- Chi tiết luồng dữ liệu: `docs/STORAGE.md`.

## Cài đặt

Khuyến nghị Python 3.10 (env conda `p310`):

```bash
conda activate p310
pip install -r requirements-gui.txt -r requirements-scanner.txt

# tuỳ chọn: BERT fallback cho quét tên
pip install -r requirements-scanner-gpu.txt
```

- Lần quét tên đầu tiên tải **MoxhiMT-30-Tag** (~141 MB) vào `models/` (gitignored).
- BERT fallback thêm ~388 MB model; exe chỉ cần numpy + sentencepiece.

## Chạy

```bash
python studio.py      # cả hai tab
python builder.py     # riêng trang Dịch
python editor.py      # riêng trang Biên tập
```

### Cấu hình R2

Mở **☁ R2** trong builder, dán Account ID / Access Key ID / Secret Access Key / Bucket → **Lưu & kiểm tra**. Khoá lưu ở `%APPDATA%\StoryStudio\r2.json` (không nằm trong repo). Có thể dùng biến môi trường `STV_R2_ACCOUNT_ID`, `STV_R2_ACCESS_KEY_ID`, `STV_R2_SECRET_ACCESS_KEY`, `STV_R2_BUCKET`.

CLI:

```bash
python r2_store.py --check     # thử khoá API (ghi + xoá một file nhỏ)
python r2_store.py             # đồng bộ ngay
python r2_store.py --restore   # tải truyện từ R2 về (không ghi đè file đã có)
```

## Kiểm thử

```bash
python -m unittest discover -s tests
QT_QPA_PLATFORM=offscreen python -m unittest tests.test_qt_smoke
```

CI: `.github/workflows/tests.yml` chạy `py_compile` + toàn bộ test + smoke Qt ở chế độ `offscreen`.

## Bố cục chính

| Đường dẫn | Vai trò |
|---|---|
| `studio.py` | Cửa sổ chính, sidebar 2 trang, trạng thái R2 |
| `builder.py` | UI dịch, Review, Scan Names, lưu thư viện, cấu hình R2 |
| `editor.py` | UI biên tập thư viện, phân chương |
| `translator_core.py`, `editor_core.py` | Logic không phụ thuộc UI (test được) |
| `qt_widgets.py` | Widget dùng chung (theme, combobox tìm, dialog) |
| `library_store.py` | Ghi catalog/chương atomic, backup, tách chương |
| `r2_store.py` | Đồng bộ R2, SigV4, nén, manifest, restore |
| `moxhi_scanner.py`, `gpu_name_scanner.py` | Quét tên (Moxhi mặc định, BERT fallback) |
| `names.json` | Từ điển tên khai thác (bám cụm tên) |
| `docs/STORAGE.md` | Kiến trúc lưu trữ và vận hành R2 |
| `SCAN_NAMES.md` | Cài đặt/kiến trúc quét tên |

## Giới hạn đã biết

- Worker R2 miễn phí: ~100.000 lượt đọc/ngày; R2 miễn phí 10 GB.
- Tên phiên âm ngoại quốc (`爱丽丝 → Alice`) chưa được xử lý riêng.
- BERT fallback nặng (torch + 388 MB); chỉ dùng khi cần so sánh/độ chính xác cao hơn.
