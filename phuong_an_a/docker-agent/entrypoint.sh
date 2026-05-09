#!/bin/bash

# Khởi động màn hình ảo Xvfb ở display :99
Xvfb :99 -screen 0 1024x768x16 &
export DISPLAY=:99

echo "Đang tìm file VNeGP Agent.exe đã được cài đặt..."
# Tìm đường dẫn file exe (thường nằm ở AppData/Local/Programs hoặc Program Files)
AGENT_EXE=$(find /root/.wine/drive_c -type f -iname "VNeGP*.exe" | grep -v "Uninstall" | head -n 1)

if [ -z "$AGENT_EXE" ]; then
    echo "⚠️ Không tìm thấy file chạy. Khả năng cài đặt ngầm bị lỗi hoặc đây là bản Portable."
    echo "Thử chạy trực tiếp file setup..."
    AGENT_EXE="/tmp/setup.exe"
else
    echo "✅ Đã tìm thấy: $AGENT_EXE"
fi

echo "🚀 Đang khởi động VNeGP Agent qua Wine..."
# Chạy agent và giữ container hoạt động
wine "$AGENT_EXE"
