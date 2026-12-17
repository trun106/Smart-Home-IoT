# Khởi động nhanh trên Windows

Dùng ba board **OhStem Yolo UNO ESP32-S3**. Dán nhãn **Coordinator**, **Phòng khách**, **Phòng ngủ**. Dùng cáp USB có dữ liệu để nhận dạng và nạp từng board.

| Board | Cắm module khi đã ngắt nguồn |
|---|---|
| Coordinator | Nối USB với laptop. Board không cần cảm biến hoặc tải ngoài. |
| Phòng khách | DHT20 vào I²C, PIR vào D5-D6, ánh sáng analog vào A0, quạt mini hai tín hiệu vào D7-D8, LED đơn vào D9-D10. |
| Phòng ngủ | DHT20 vào I²C, PIR vào D5-D6, quạt mini hai tín hiệu vào D7-D8, RGB NeoPixel bốn bóng vào D9-D10. |

Đối chiếu GPIO và mức tín hiệu với [bảng chân cố định](hardware/FINAL_PIN_MAP.md). Kiểm tra nhãn board, revision, đầu Grove và nguồn từng module. S1/S2 dành cho module quạt có driver tích hợp. Dùng driver phù hợp nếu là motor rời.

## Nhận dạng và nạp

Mở PowerShell tại thư mục gốc dự án. Dùng Python 3.10 và Node.js 24. Cài gateway vào `.venv` và công cụ nạp vào `firmware/.venv` vì PlatformIO 6.1.19 yêu cầu Uvicorn dưới 0.41 còn gateway dùng 0.54.0. Nếu Python 3.10 được uv quản lý và lệnh `python` chưa có trong PATH, dùng `uv venv --python 3.10 --seed .venv` và `uv venv --python 3.10 --seed firmware/.venv` để tạo hai môi trường.

```powershell
python -m venv .venv
python -m venv firmware/.venv
& .\.venv\Scripts\python.exe -m pip install -r gateway/requirements.txt
& .\firmware\.venv\Scripts\python.exe -m pip install -r firmware/requirements.txt
$GatewayPython = '.\.venv\Scripts\python.exe'
npm.cmd --prefix web-dashboard ci
npm.cmd --prefix web-dashboard run build
& $GatewayPython scripts/check_hardware.py
& $GatewayPython scripts/setup_hardware.py
& $GatewayPython scripts/flash_all.py
```

- Khi được nhắc, cắm một board, chọn COM Espressif hiện ra và xác nhận đúng nhãn. Công cụ đọc MAC station, chip và flash qua ROM; mỗi MAC chỉ được dùng một lần. Nếu chỉ thấy Bluetooth hoặc chưa có COM, đổi cáp dữ liệu và xem **Device Manager > Ports**.
- Cấu hình tự sinh khóa ESP-NOW, mật khẩu AP/web và các cặp MAC trong `firmware/common/config.local.h`, cùng bảng vai trò/COM trong `firmware/deployment.local.json`. Kênh mặc định 6. Dùng `--channel N` khi Wi-Fi OTA 2,4 GHz dùng kênh khác trong 1–11. Dùng `--living-led neopixel` nếu phòng khách gắn module bốn LED, `--active-low-led` nếu dùng LED đơn mức thấp. Chọn `--single-input-fans` cho driver đầu vào đơn tương thích trên S1.
- Chạy nạp, chọn đúng board đã lưu và gõ **FLASH**. Công cụ kiểm tra lại MAC trước khi ghi. Nó dò COM sau khi USB CDC đổi cổng và xác minh firmware đúng vai trò. `flash_all.py --role node_bedroom` là ví dụ nạp lại riêng một board.
- Nếu gặp lỗi kết nối, giữ **BOOT**, nhấn/thả **RESET**, thả **BOOT** rồi dò COM mới và chạy lại vai trò đó. Sau nạp nhấn **RESET** một lần nếu board còn ở chế độ nạp. Có thể đọc bản tin khởi động bằng `& .\firmware\.venv\Scripts\python.exe -m platformio device monitor --port $Coordinator --baud 115200`, rồi đóng monitor trước preflight. Dừng dashboard/gateway hoặc monitor đang chiếm COM trước khi nạp.

## Khởi động ba board và dịch vụ

Bật nguồn hai node, giữ coordinator cắm laptop, chờ PIR ổn định 60 giây. `flash_all.py` cập nhật COM và chuẩn bị token operator trong `gateway/.env`. Đọc riêng token khi nhập vào dashboard. Đặt `$Coordinator` bằng cổng thật sau nạp.

```powershell
$Coordinator = Read-Host 'COM coordinator sau nạp'
& .\.venv\Scripts\python.exe scripts/check_hardware.py --port $Coordinator
& .\.venv\Scripts\python.exe scripts/verify_lab.py --mode hardware --port $Coordinator
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\start_smarthome.ps1
```

Dashboard tại **127.0.0.1:3000**, gateway tại **127.0.0.1:8000**. Nếu PowerShell chặn chạy tệp `.ps1`, mở hai cửa sổ chạy `python scripts/start_gateway.py hardware` và `npm.cmd --prefix web-dashboard run start -- --hostname 127.0.0.1`. Phần kiểm tra thụ động chỉ đọc dữ liệu. Từ cửa sổ PowerShell thứ hai, chạy `python scripts/test_actuators.py` sau khi kiểm tra dây và sẵn sàng quan sát từng tải.

1. Mở [CoreIOT](COREIOT_SETUP_VI.md) để đặt MQTT TLS, xem hai child, dashboard, RPC, RuleChain và thông báo.
2. Thêm nhà cung cấp vào [cấu hình Cloud LLM](setup/CLOUD_LLM.md) nếu có tài khoản. Gateway vẫn dùng Fast Path khi mất Internet.
3. Làm theo [XiaoZhi desktop](XIAOZHI_SETUP_VI.md) để dùng mic/loa laptop và kiểm tra giọng nói tiếng Việt.
4. Dùng [quy trình nghiệm thu](LAB_VERIFICATION_GUIDE_VI.md), `python scripts/collect_environment.py` và `python scripts/lab_records.py summarize` để lưu cảm biến thật, ACK, ảnh và video. [Quy trình OTA Yolo UNO](../coreiot/ota/README.md) dùng gói riêng cho ESP32-S3.

Giữ file local, token, mật khẩu và firmware đã nhúng cấu hình ở máy của nhóm.
