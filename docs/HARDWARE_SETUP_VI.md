# Kiểm tra và nối phần cứng trên Windows

## Tìm đúng cổng USB

1. Rút tất cả board, mở **Device Manager > Ports (COM & LPT)** rồi cắm từng board bằng cáp USB **có dữ liệu**. Ghi đúng cổng mới xuất hiện. Nếu bảng chỉ có Bluetooth, thử cáp, cổng USB khác và xem **Universal Serial Bus devices** hoặc **Other devices**.
2. Mở **Properties > Details > Hardware Ids**. Ví dụ mã hãng `303A` thường là Espressif, `10C4` là Silicon Labs, `1A86` là WCH và `0403` là FTDI. Cài driver phù hợp mã thiết bị từ [Silicon Labs](https://www.silabs.com/developer-tools/usb-to-uart-bridge-vcp-drivers), [WCH](https://www.wch-ic.com/downloads/CH341SER_EXE.html) hoặc [FTDI](https://ftdichip.com/drivers/vcp-drivers/). Xác nhận cổng lại sau khi nạp bootloader vì USB CDC có thể đổi tên cổng.
3. Đóng Dashboard serial monitor, Arduino IDE và gateway trước khi nạp hoặc đọc USB. Nếu upload thất bại và board có nút **BOOT** và **EN/RST**, giữ BOOT, nhấn/thả EN/RST, thả BOOT rồi chọn lại cổng. Với Yolo UNO xem [hướng dẫn OhStem](https://docs.ohstem.vn/en/latest/yolo_uno/arduino_yolo_uno/upload_code.html). [Espressif boot mode](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/boot-mode-selection.html)

```powershell
python scripts/check_hardware.py
pio device list
```

## Kết nối

| Kết nối | Dây và cấu hình |
|---|---|
| PC ↔ Coordinator | USB dữ liệu, cổng COM đã xác nhận, 115200 baud |
| Hai Yolo UNO ↔ Coordinator | ESP-NOW, cùng kênh 2,4 GHz, MAC station và khóa cấu hình riêng |
| DHT20 từng phòng | SDA GPIO11, SCL GPIO12 và GND chung, theo đầu cắm I²C OhStem. Xác nhận chân và nguồn 3,3 V tương thích module. |
| PIR và ADC ánh sáng | Dùng GPIO đã xác nhận, tín hiệu tương thích 3,3 V, GND chung. Bật chân tương ứng trong `config.local.h`. |
| LED phòng khách | Dùng điện trở giới hạn dòng cho LED đơn hoặc mạch driver phù hợp. Khai báo chân và mức kích hoạt. |
| Quạt từng phòng | Dùng nguồn thấp áp đúng định mức và driver phù hợp, chung GND tín hiệu. Kiểm tra cực tính khi chưa gắn tải. |
| NeoPixel phòng ngủ | Dùng GPIO đã xác nhận theo đúng phiên bản board. Nguồn và mức logic theo module, dùng mạch chuyển mức nếu cần. |

Coordinator dùng PlatformIO `esp32dev`. Hai room node dùng `esp32-s3-devkitc-1`, partition 8 MB, native USB CDC và chạy không cần PSRAM. Xác nhận nhãn SoC, dung lượng flash thực tế tối thiểu 8 MB và sơ đồ phiên bản OhStem trước khi nạp. Các GPIO ngoài I²C mặc định là `-1` cho tới khi nhóm xác nhận cách nối. [Cấu hình Yolo UNO của OhStem](https://wiki.ohstem.vn/orc_bot/arduino_platformio/cau_hinh_project)

## Nạp và kiểm chứng

1. Sao chép `firmware/common/config.example.h` sang `firmware/common/config.local.h`. Nạp bản mặc định để đọc MAC nếu cần. Điền ba MAC station, khóa cặp ESP-NOW 16 ký tự, kênh radio, mật khẩu AP/web và GPIO đã xác nhận vào bản local. Giữ file cấu hình và firmware đã gắn khóa trong máy.
2. Dùng các biến PowerShell bên dưới từ kết quả Device Manager, ví dụ khai báo `$Coordinator`, `$Living`, `$Bedroom` bằng các cổng thực tế đã xác nhận.
3. Sau khi nạp cả ba board, rút dây các room node khỏi PC nếu dùng nguồn riêng phù hợp và giữ coordinator nối USB với gateway.

```powershell
pio run -d firmware
pio run -d firmware -e coordinator_wroom -t upload --upload-port $Coordinator
pio run -d firmware -e node_living_room -t upload --upload-port $Living
pio run -d firmware -e node_bedroom -t upload --upload-port $Bedroom
pio device monitor --port $Coordinator --baud 115200
# Ctrl+C để đóng monitor, sau đó chạy kiểm tra thụ động
python scripts/check_hardware.py --port $Coordinator --output lab-evidence/hardware.json
```

Một phiên đạt preflight phải có heartbeat coordinator v1, cả hai node online, đầu ra firmware và dữ liệu cảm biến tương ứng thiết bị đã gắn. Mỗi lệnh demo cần thêm quan sát tải chạy thật. Xem [quy trình lab](LAB_VERIFICATION_GUIDE_VI.md) để thu hình và đối chiếu ACK.
