# XiaoZhi và nghiệm thu giọng nói

Dùng desktop py-xiaozhi tại revision `d842a6baee228b274c74b2d90f3167bd637ad19f`. Manifest và hàm đăng ký dùng API plugin v1 của revision này. Trình cài desktop và cấu hình client thiết bị được mô tả ở [XiaoZhi voice setup](setup/XIAOZHI.md).

1. Chạy gateway phần cứng. Đặt `GATEWAY_API_URL=http://127.0.0.1:8000` và truyền `GATEWAY_MCP_TOKEN` cho tiến trình XiaoZhi bằng token operator.
2. Nhập folder `gateway/xiaozhi_plugin/smart_home_gateway` vào desktop plugin hoặc dùng MCP hub với server stdio `python -m app.mcp_server` từ thư mục `gateway`. Khởi động lại client, kiểm tra danh sách tool và chọn giọng tiếng Việt hoặc tiếng Anh.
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
