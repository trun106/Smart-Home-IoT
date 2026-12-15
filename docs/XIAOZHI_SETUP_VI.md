# XiaoZhi desktop cho hệ ba Yolo UNO

Với client đã cài và kích hoạt, đóng XiaoZhi rồi chạy từ thư mục Smart-Home-IoT.

```powershell
.\scripts\setup_xiaozhi.ps1
.\scripts\start_xiaozhi.ps1
```

Nếu phiên đang dùng thư mục dữ liệu khác, truyền cùng tham số `-DataDir` cho cả hai lệnh. Script setup chỉ cập nhật adapter và cờ Wake Word, giữ thông tin kích hoạt. Dùng nút mic thủ công với `WAKE_WORD_OPTIONS.USE_WAKE_WORD=false` để tránh lỗi không tương thích KeywordSpotter API 24 với ONNX Runtime 1.17.1. Quy trình cài mới dưới đây dành cho máy khác.

Dùng desktop py-xiaozhi tại revision `d842a6baee228b274c74b2d90f3167bd637ad19f`. Manifest và hàm đăng ký dùng API plugin v1 của revision này. Trình cài desktop và cấu hình client thiết bị được mô tả ở [XiaoZhi voice setup](setup/XIAOZHI.md).

## Cài đặt và ghép nối trên Windows

Chạy gateway trước. Dùng simulator để thử dòng lệnh, hoặc dùng cổng USB thật và token operator để nghiệm thu. Mở PowerShell tại thư mục gốc Smart-Home-IoT.

```powershell
$SmartHome = (Get-Location).Path
Set-Location ..
git clone https://github.com/huangjunsen0406/py-xiaozhi.git
Set-Location py-xiaozhi
git checkout --detach d842a6baee228b274c74b2d90f3167bd637ad19f
uv sync --locked --extra gui
$env:XIAOZHI_LANG = 'vi_VN'
$env:XIAOZHI_DATA_DIR = Join-Path $SmartHome 'lab-evidence/xiaozhi-desktop-data'
$env:GATEWAY_API_URL = 'http://127.0.0.1:8000'
$env:GATEWAY_MCP_TOKEN = [System.Net.NetworkCredential]::new('', (Read-Host 'Gateway operator token' -AsSecureString)).Password
$Plugins = Join-Path $env:XIAOZHI_DATA_DIR 'mcp_plugins'
New-Item -ItemType Directory -Path $Plugins -Force | Out-Null
Copy-Item (Join-Path $SmartHome 'gateway/xiaozhi_plugin/smart_home_gateway') $Plugins -Recurse
uv run --locked --extra gui python "$SmartHome/scripts/check_xiaozhi_plugin.py" --checkout (Get-Location)
uv run --locked --extra gui python main.py --protocol websocket
```

1. Chọn microphone và loa của máy tính. Mở luồng kích hoạt do client hiển thị, đăng nhập tài khoản XiaoZhi được phép, mở trang quản lý agent/thiết bị mà màn hình kích hoạt chỉ tới và nhập mã hiện trên desktop. Nếu mã hết hạn, dùng mã mới do client cấp. Kiểm tra trạng thái kết nối và danh sách `smarthome.*`. Trong cấu hình agent, chọn giọng hỗ trợ tiếng Việt. Biến `XIAOZHI_LANG` chọn ngôn ngữ giao diện.
2. Dùng plugin desktop hoặc MCP stdio qua hub. Với hub, chạy `python -m app.mcp_server` từ thư mục `gateway` và truyền biến môi trường token và URL ở trên. Mỗi tên tool chỉ cần đăng ký một lần. Khi thoát ứng dụng, dùng `Remove-Item Env:GATEWAY_MCP_TOKEN` để bỏ token khỏi phiên PowerShell.
3. Nói “Bật quạt phòng khách”, sau đó “Turn off the living room fan”. Kiểm tra tool có room/device/action đúng và đầu ra thật khớp ACK. Khi cần thử AI, nói một câu ghép hoặc yêu cầu dạng điều kiện. Tool có tham số ba trường chính đi thẳng gateway; công cụ hỏi bằng văn bản có thể dùng parser hoặc model.
4. Tắt một node, lặp lại câu lệnh điều khiển, rồi xác nhận trợ lý đọc lỗi hoặc chưa từng xác nhận trạng thái. Chụp video từ microphone, giao diện MCP, thiết bị đến loa mà không chụp thông tin đăng nhập.

| Mốc | Cách lấy |
|---|---|
| Bắt đầu nói, kết thúc câu, nhận transcript | Dùng timestamp của client hoặc ghi màn hình nếu client cung cấp |
| Lập kế hoạch | Lấy `trace.timings_ms.routing`, `retrieval`, `llm` khi có |
| MCP request/response | Log client hoặc MCP hub có timestamp |
| ACK | Log gateway cùng command ID và timestamp |
| Bắt đầu âm thanh trả lời | Ghi trong cùng video hoặc đồng hồ đồng bộ |

Ghi số mẫu, ngôn ngữ và P50/P95. Dùng cùng canh thời gian hoặc ghi rõ phép đo từng miền. [MCP plugin host đã ghim](https://github.com/huangjunsen0406/py-xiaozhi/blob/d842a6baee228b274c74b2d90f3167bd637ad19f/src/mcp/plugins/host.py). Các kết quả MCP trên máy hiện tại là kiểm thử tool/gateway. Đo microphone đến loa cần client đang được ghép nối.
Thử “Nhiệt độ phòng ngủ là bao nhiêu?”, “Chạy chế độ ngủ”, rồi “Bật quạt phòng khách” và “Tắt cái thiết bị vừa bật hồi nãy” trong cùng phiên. Phép đo phải giữ tên tool, kết quả sensor còn mới, danh sách ACK của cảnh, phiên hội thoại và thông báo lỗi khi node offline. Với lệnh rõ phòng và thiết bị, kiểm tra gateway dùng API có cấu trúc và không phát sinh lượt gọi LLM ở gateway. Câu mô tả khó chịu cần hỏi lại. Ghi VOICE01 và VOICE02 trong [hồ sơ lab](LAB_VERIFICATION_GUIDE_VI.md). Client desktop đã ghép nối, mic và loa đủ cho thử nghiệm mà không cần mua thêm thiết bị XiaoZhi.

[Hướng dẫn của đúng revision desktop](https://github.com/huangjunsen0406/py-xiaozhi/tree/d842a6baee228b274c74b2d90f3167bd637ad19f)
Trong phiên tiếng Việt, thử lần lượt “Bật quạt phòng khách”, “Tắt đèn phòng khách”, “Nhiệt độ phòng ngủ bao nhiêu?”, “Độ ẩm phòng khách hiện tại thế nào?”, “Đổi đèn phòng ngủ màu xanh dương”, “Đặt đèn phòng ngủ màu tím, độ sáng 30%”, “Tắt hết quạt trong nhà” và “Kích hoạt chế độ đi ngủ”. Chỉ nói đã điều khiển thành công khi công cụ trả ACK firmware. Kiểm tra cả bốn pixel và quay mic → tool → ACK → loa. Khi dùng simulator, tag phiên là kết quả tool mô phỏng.
