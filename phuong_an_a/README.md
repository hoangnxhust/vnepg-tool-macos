# Phương Án A: VNeGP Docker (Linux + Wine) & Tool Quét Link

Giải pháp này gồm 2 thành phần hoạt động song song để đáp ứng yêu cầu: bọc file cài gốc `.exe` vào Docker (chạy trên MacOS qua giả lập Wine) và xây dựng 1 Tool dán link để tự động tải file.

## 1. Thành phần Docker (VNeGP Agent qua Wine)

Thư mục: `docker-agent/`

### Cách build và chạy trên MacOS:

1. Bạn phải chép file `agent-setup-2.0.0.exe` vào trong thư mục `docker-agent`.
2. Mở Terminal tại thư mục `docker-agent` và build image:
   ```bash
   docker build -t vnegp-wine-agent .
   ```
3. Chạy container và **Map thư mục Downloads** của Mac vào container:
   ```bash
   docker run -d \
     -p 1234:1234 \
     -v ~/Downloads/VNeGP:/root/.wine/drive_c/users/root/Downloads/VNeGP \
     --name vnegp-agent-container \
     vnegp-wine-agent
   ```

*Giải thích: Khi chạy lệnh trên, Docker sẽ chạy Agent qua màn hình ảo Xvfb. Agent mở cổng 1234. File tải về sẽ lưu thẳng ra thư mục `~/Downloads/VNeGP` trên MacOS của bạn.*

## 2. Thành phần Tool Quét Link (Python Web App)

Thư mục: `tool-quet-link/`

Đây là Tool độc lập, bạn chạy bằng Python trên MacOS (bên ngoài Docker).

### Cách cài đặt và chạy:

1. Mở Terminal tại thư mục `tool-quet-link`.
2. Tạo môi trường và cài đặt thư viện:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   playwright install chromium
   ```
3. Chạy Tool:
   ```bash
   python3 app.py
   ```
4. Mở trình duyệt web truy cập: [http://localhost:5000](http://localhost:5000)

### Cách sử dụng:
1. Đảm bảo Docker Container (cổng 1234) đang chạy.
2. Dán link gói thầu trên hệ thống muasamcong vào giao diện web (port 5000) và nhấn nút **Tải Về**.
3. Tool sẽ mô phỏng một trình duyệt ảo Chromium, truy cập link bạn đưa, đọc mã HTML để bắt tất cả các `fileId`.
4. Sau đó Tool gửi danh sách `fileId` sang cho Docker (cổng 1234) để Agent gốc tiến hành tải và nén thành file ZIP lưu ra thư mục bạn đã map ở bước 1.
