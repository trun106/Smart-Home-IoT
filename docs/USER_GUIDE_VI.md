# Hướng dẫn Smart Home IoT V2.1

## Chạy mô phỏng

1. Cài Python 3.10–3.12 và Node.js. Từ thư mục dự án, chạy `python -m venv .venv`.
2. Kích hoạt môi trường. Windows PowerShell dùng `.\.venv\Scripts\Activate.ps1`. macOS hoặc Linux dùng `source .venv/bin/activate`.
3. Chạy `python -m pip install -r gateway/requirements.txt`, sau đó chạy `python scripts/start_gateway.py simulator`.
4. Mở cửa sổ lệnh thứ hai. Vào `web-dashboard`, chạy `npm ci` và `npm run dev`. Mở `http://localhost:3000`.
5. Thử “Bật quạt phòng khách”, “Tắt nó đi” và “Nhiệt độ phòng ngủ bao nhiêu?”. Trang hiển thị chế độ mô phỏng, trạng thái thiết bị và lịch sử sự kiện.

## Chạy với thiết bị thật

1. Xác định chân GPIO, MAC, kênh Wi-Fi và cổng USB. Làm theo [hướng dẫn nối dây](hardware/WIRING_AND_FLASH.md).
2. Biên dịch ba firmware bằng `pio run -d firmware`. Nạp từng board theo đúng môi trường PlatformIO.
3. Sao chép `gateway/.env.example` thành `gateway/.env`. Khai báo cổng USB và token vận hành dài ít nhất 24 ký tự.
4. Chạy `python scripts/start_gateway.py hardware`. Nhập token trong mục **Gateway access**.
5. Kiểm tra từng phòng: dữ liệu mới, trạng thái online và phản hồi ACK. ACK xác nhận ngõ ra firmware. Quan sát quạt hoặc đèn để kiểm tra phần cứng thực tế.
6. Khi mất Internet, dùng dashboard cục bộ hoặc Wi-Fi riêng của coordinator. Sau khi có mạng, kiểm tra đồng bộ lại CoreIOT.

Thiết lập thêm theo [CoreIOT](../coreiot/README.md), [XiaoZhi](setup/XIAOZHI.md) và [thu thập dữ liệu AI](../ai/README.md). Ghi bằng chứng theo [kịch bản demo](demo/DEMO_SCRIPT.md).

Trước buổi demo, chạy `python scripts/check_hardware.py` rồi thực hiện [quy trình kiểm chứng lab](LAB_VERIFICATION_GUIDE_VI.md). Xác nhận cách nối [từng thiết bị](HARDWARE_SETUP_VI.md) theo revision đang dùng. Cấu hình và thu bằng chứng theo [CoreIOT tiếng Việt](COREIOT_SETUP_VI.md) và [XiaoZhi tiếng Việt](XIAOZHI_SETUP_VI.md).
