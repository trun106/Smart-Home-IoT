# Hướng dẫn Smart Home IoT V3.0

## Chạy mô phỏng

1. Cài Python 3.10–3.12 và Node.js. Từ thư mục dự án, chạy `python -m venv .venv`.
2. Kích hoạt môi trường. Windows PowerShell dùng `.\.venv\Scripts\Activate.ps1`. macOS hoặc Linux dùng `source .venv/bin/activate`.
3. Chạy `python -m pip install -r gateway/requirements.txt`, sau đó chạy `python scripts/start_gateway.py simulator`.
4. Mở cửa sổ lệnh thứ hai. Vào `web-dashboard`, chạy `npm ci` và `npm run dev`. Mở `http://localhost:3000`.
5. Thử “Bật quạt phòng khách”, “Tắt nó đi” và “Nhiệt độ phòng ngủ bao nhiêu?”. Trang hiển thị chế độ mô phỏng, trạng thái thiết bị và lịch sử sự kiện.

## Chạy với thiết bị thật

1. Nối ba board OhStem Yolo UNO theo [bảng chân cố định](hardware/FINAL_PIN_MAP.md). Một board làm coordinator USB, hai board còn lại là node phòng khách và node phòng ngủ.
2. Chạy `python scripts/setup_hardware.py`, cắm từng board khi được yêu cầu. Sau đó chạy `python scripts/flash_all.py` và xác nhận COM theo nhãn. Xem [cài đặt Windows](HARDWARE_SETUP_VI.md).
3. Cấp nguồn hai node, đợi PIR khởi động và chạy `python scripts/verify_lab.py --mode hardware --port $Coordinator`.
4. Chạy `.\scripts\start_smarthome.ps1`. Nhập token operator từ tệp cấu hình riêng vào **Gateway access** trên dashboard.
5. Chạy thử từng tải có giám sát bằng `python scripts/test_actuators.py`. Đối chiếu ngõ ra vật lý với ACK. “Không phát hiện chuyển động” là kết quả PIR tại thời điểm đo.
6. Khi mất Internet, dùng dashboard cục bộ hoặc Wi-Fi riêng của coordinator. Sau khi có mạng, kiểm tra đồng bộ lại CoreIOT.

Thiết lập thêm theo [CoreIOT](../coreiot/README.md), [XiaoZhi](setup/XIAOZHI.md) và [thu thập dữ liệu AI](../ai/README.md). Ghi bằng chứng theo [kịch bản demo](demo/DEMO_SCRIPT.md).

Trước buổi demo, chạy `python scripts/check_hardware.py` rồi thực hiện [quy trình kiểm chứng lab](LAB_VERIFICATION_GUIDE_VI.md). Xác nhận cách nối [từng thiết bị](HARDWARE_SETUP_VI.md) theo revision đang dùng. Cấu hình và thu bằng chứng theo [CoreIOT tiếng Việt](COREIOT_SETUP_VI.md) và [XiaoZhi tiếng Việt](XIAOZHI_SETUP_VI.md).
