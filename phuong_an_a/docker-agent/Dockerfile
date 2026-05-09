FROM ubuntu:22.04

# Chặn tương tác khi cài đặt package
ENV DEBIAN_FRONTEND=noninteractive

# Thêm kiến trúc 32-bit (cần cho Wine) và cài đặt Wine, Xvfb (màn hình ảo)
RUN dpkg --add-architecture i386 && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        wine64 wine32 \
        xvfb \
        winbind \
        cabextract \
        wget \
        && apt-get clean && rm -rf /var/lib/apt/lists/*

# Cấu hình môi trường Wine
ENV WINEPREFIX=/root/.wine
ENV WINEARCH=win64
RUN winecfg && sleep 5

# Copy file cài đặt VNeGP Agent vào container
# Lưu ý: Lúc build Docker, bạn phải để file agent-setup-2.0.0.exe cùng thư mục với Dockerfile này
COPY agent-setup-2.0.0.exe /tmp/setup.exe

# Chạy cài đặt ngầm bằng Xvfb (mô phỏng màn hình). /S là cờ cài đặt im lặng của đa số app Electron.
RUN xvfb-run -a wine /tmp/setup.exe /S || true

# Chuẩn bị file khởi động
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Expose cổng 1234 mà VNeGP Agent sử dụng
EXPOSE 1234

# Thư mục lưu file mặc định của hệ thống Windows nằm ở đây. Ta tạo sẵn.
RUN mkdir -p /root/.wine/drive_c/users/root/Downloads/VNeGP

ENTRYPOINT ["/entrypoint.sh"]
