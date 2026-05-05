# 🇻🇳 VNeGP Agent — macOS/Linux Alternative

> **Thay thế phần mềm VNeGP Client Agent (Windows-only) để tải file đính kèm từ Hệ thống mạng đấu thầu quốc gia [muasamcong.mpi.gov.vn](https://muasamcong.mpi.gov.vn)**

## Tính năng

- ✅ **Tải file đính kèm** từ hệ thống đấu thầu quốc gia trên macOS/Linux
- ✅ **Giao diện web đẹp** để quản lý và theo dõi download
- ✅ **Tương thích hoàn toàn** — hoạt động như VNeGP Client Agent gốc
- ✅ **Tải đơn và tải nhiều file** (ZIP) đều được hỗ trợ
- ✅ **Nhẹ** — chỉ cần Python 3.10+ và trình duyệt

## Cài đặt & Chạy

### macOS / Linux

```bash
# 1. Clone hoặc tải về
git clone <repo-url> vnegp-agent
cd vnegp-agent

# 2. Chạy
chmod +x start.sh
./start.sh
```

### Windows

```cmd
start.bat
```

### Chạy thủ công

```bash
# Tạo virtual environment
python3 -m venv .venv
source .venv/bin/activate    # macOS/Linux
# .venv\Scripts\activate     # Windows

# Cài đặt dependencies
pip install -r requirements.txt

# Chạy server
python3 server.py --port 1234 --download-dir ~/Downloads/VNeGP
```

## Cách sử dụng

1. **Khởi chạy Agent** — chạy `./start.sh` (hoặc `start.bat` trên Windows)
2. **Mở giao diện quản lý** — truy cập [http://localhost:1234](http://localhost:1234)
3. **Truy cập trang đấu thầu** — mở [muasamcong.mpi.gov.vn](https://muasamcong.mpi.gov.vn) trên trình duyệt
4. **Tìm gói thầu** → vào tab **Hồ sơ mời thầu**
5. **Nhấn tải file** — Agent sẽ tự động nhận yêu cầu và tải file về

## Cấu trúc dự án

```
vnegp/
├── server.py           # Python server (thay thế VNeGP Agent)
├── requirements.txt    # Python dependencies
├── start.sh           # Script khởi chạy (macOS/Linux)
├── start.bat          # Script khởi chạy (Windows)
├── README.md          # Hướng dẫn (file này)
└── web/
    ├── index.html     # Giao diện web
    ├── style.css      # CSS styles
    └── app.js         # Frontend logic
```

## Cách hoạt động

```
┌─────────────────┐     HTTP Request      ┌──────────────────┐
│   Trình duyệt   │ ──────────────────▶  │  VNeGP Agent     │
│   (Chrome/Edge)  │     localhost:1234    │  (Python Server) │
│                  │ ◀──────────────────  │                  │
│ muasamcong.mpi   │     File response    │  Tải file từ     │
│ .gov.vn          │                      │  server e-GP     │
└─────────────────┘                       └──────┬───────────┘
                                                 │
                                                 ▼
                                          ~/Downloads/VNeGP/
```

Website muasamcong.mpi.gov.vn gọi đến `localhost:1234` khi người dùng nhấn tải file. Agent nhận request, tải file từ server e-GP, và lưu vào thư mục Downloads.

## Tuỳ chỉnh

| Biến môi trường | Mô tả | Mặc định |
|---|---|---|
| `VNEGP_PORT` | Port lắng nghe | `1234` |
| `VNEGP_DOWNLOAD_DIR` | Thư mục lưu file | `~/Downloads/VNeGP` |

Hoặc dùng command-line arguments:

```bash
python3 server.py --port 8080 --download-dir /path/to/folder
```

## Yêu cầu hệ thống

- Python 3.10+
- Trình duyệt web hiện đại (Chrome, Firefox, Safari, Edge)
- Kết nối internet

## Lưu ý

- Tool này **chỉ hỗ trợ tải file đính kèm công khai** (không cần đăng nhập)
- Các tính năng yêu cầu chữ ký số (USB Token) **không được hỗ trợ** — cần sử dụng VNeGP gốc trên Windows cho việc ký số
- File tải về lưu tại `~/Downloads/VNeGP` (có thể thay đổi trong cài đặt)

## License

MIT
