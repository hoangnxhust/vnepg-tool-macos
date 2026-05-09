import os
import json
import asyncio
import urllib.parse
from flask import Flask, render_template_string, request, jsonify
from playwright.async_api import async_playwright
import aiohttp

app = Flask(__name__)

# URL của VNeGP Agent (chạy trên Docker ở cổng 1234)
AGENT_URL = "http://localhost:1234"

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Tool Tự Động Tải File Đấu Thầu</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 40px auto; padding: 20px; }
        input[type="text"] { width: 100%; padding: 10px; margin-bottom: 10px; border: 1px solid #ccc; border-radius: 4px; }
        button { padding: 10px 20px; background-color: #0056b3; color: white; border: none; border-radius: 4px; cursor: pointer; }
        button:hover { background-color: #004494; }
        #log { margin-top: 20px; padding: 10px; background: #f4f4f4; border-radius: 4px; white-space: pre-wrap; font-family: monospace; min-height: 100px; }
    </style>
</head>
<body>
    <h2>Tool Quét và Tải File Mạng Đấu Thầu</h2>
    <p>Dán link trang mạng đấu thầu (Ví dụ: thông báo mời thầu, kế hoạch lựa chọn nhà thầu,...) vào bên dưới:</p>
    <input type="text" id="url" placeholder="https://muasamcong.mpi.gov.vn/web/guest/contractor-selection?p_p_id=...">
    <button onclick="startDownload()">Tiến Hành Quét & Tải Về</button>
    
    <div id="log">Chờ lệnh...</div>

    <script>
        async function startDownload() {
            const url = document.getElementById('url').value;
            const logBox = document.getElementById('log');
            if(!url) return alert('Vui lòng nhập URL!');
            
            logBox.innerText = "Đang mở trình duyệt ảo để quét trang web...\n(Quá trình này có thể mất 10-20 giây để trang load xong dữ liệu)";
            
            try {
                const response = await fetch('/api/scrape_and_download', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ url: url })
                });
                const result = await response.json();
                
                if(response.ok) {
                    logBox.innerText += "\\n\\n✅ Đã tìm thấy " + result.files.length + " file đính kèm.\\n";
                    logBox.innerText += "Đã gửi lệnh cho VNeGP Agent (Docker) tải xuống.\\n";
                    logBox.innerText += "File sẽ được lưu vào thư mục mà bạn đã map lúc chạy Docker.\\n\\n";
                    logBox.innerText += "Danh sách file:\\n" + JSON.stringify(result.files, null, 2);
                } else {
                    logBox.innerText += "\\n\\n❌ Lỗi: " + result.error;
                }
            } catch(e) {
                logBox.innerText += "\\n\\n❌ Lỗi hệ thống: " + e;
            }
        }
    </script>
</body>
</html>
"""

async def extract_files_from_url(url: str):
    """Sử dụng Playwright để vào trang web và bóc tách các link file đính kèm."""
    async with async_playwright() as p:
        # Chạy trình duyệt ẩn (headless)
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        # Mở trang và chờ mạng ổn định (SPA load xong data API)
        await page.goto(url, wait_until="networkidle", timeout=60000)
        
        # Chờ thêm 3s cho chắc chắn UI render xong file đính kèm
        await page.wait_for_timeout(3000)
        
        # Dùng JavaScript tìm tất cả thẻ <a> có chức năng tải file
        # Mạng đấu thầu thường gọi hàm javascript tải file, hoặc gọi API trực tiếp
        # Đây là đoạn logic mẫu: Tìm các Element chứa thông tin fileId
        # Chú ý: Cấu trúc HTML của muasamcong có thể thay đổi, bạn có thể cần F12 để điều chỉnh đoạn querySelector này.
        js_code = """
        () => {
            let files = {};
            // Cách 1: Tìm theo class phổ biến hoặc thẻ có chứa chữ download
            document.querySelectorAll('button, a, span').forEach(el => {
                // Thử bắt event onclick chứa fileId
                let onclick = el.getAttribute('onclick') || '';
                let idMatch = onclick.match(/fileId=([a-f0-9\-]+)/i);
                if(idMatch) {
                    let fileName = el.innerText.trim() || 'File_Dinh_Kem_' + idMatch[1].substring(0,6) + '.pdf';
                    files[idMatch[1]] = fileName;
                }
            });
            return files;
        }
        """
        
        files_dict = await page.evaluate(js_code)
        await browser.close()
        
        return files_dict

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/scrape_and_download', methods=['POST'])
async def scrape_and_download():
    data = request.json
    url = data.get('url')
    if not url:
        return jsonify({"error": "Thiếu URL"}), 400
        
    # 1. Quét URL lấy fileId
    try:
        files = await extract_files_from_url(url)
    except Exception as e:
        return jsonify({"error": f"Lỗi khi quét web: {str(e)}"}), 500
        
    if not files:
        return jsonify({"error": "Không tìm thấy file đính kèm nào trên trang này. Trang web chưa load kịp hoặc HTML đã thay đổi."}), 404

    # 2. Gửi lệnh tải (mapFiles) tới VNeGP Agent ở Docker
    map_files_json = json.dumps(files)
    zip_name = "HoSoMoiThau.zip"
    
    agent_api = f"{AGENT_URL}/api/download/files/browser/public?mapFiles={urllib.parse.quote(map_files_json)}&fileName={zip_name}"
    
    try:
        async with aiohttp.ClientSession() as session:
            # Gửi Request GET kích hoạt việc tải file trên Docker
            async with session.get(agent_api, timeout=10) as resp:
                result = await resp.json()
    except Exception as e:
        return jsonify({"error": f"Không thể kết nối đến VNeGP Agent (cổng 1234). Vui lòng kiểm tra Docker đã chạy chưa. Chi tiết: {str(e)}"}), 500

    return jsonify({
        "status": "success",
        "files_count": len(files),
        "files": files,
        "agent_response": result
    })

if __name__ == '__main__':
    # Chạy Flask ở port 5000
    app.run(host='0.0.0.0', port=5000)
