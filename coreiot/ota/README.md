# CoreIOT OTA for the Yolo UNO ESP32-S3 coordinator

Use **coordinator_yolouno** for 3.0.0 and **coordinator_yolouno_ota_next** for 3.0.1. Both use the same 4 MB-compatible partition layout with two 1,966,080-byte applications. Their title is **smart-home-coordinator-yolouno** and the manifest reports chip **esp32s3**. The updater checks HTTPS server trust, title, numeric version, reported binary size, running-chip header, coordinator release marker and SHA-256 before selecting the new boot partition.

## Chạy demo OTA có giám sát

1. Trong CoreIOT, tạo **Device Profile** dành riêng cho OTA. Tạo device coordinator truy cập trực tiếp thuộc profile đó, ví dụ `SmartHomeCoordinatorYoloOta`. Từ device coordinator lấy access token OTA của chính device.
2. Dùng bản cục bộ của `firmware/common/ota.example.h` tại `firmware/common/ota.local.h`. Điền SSID, mật khẩu Wi-Fi, HTTPS origin của tenant (không có đường dẫn), CA PEM, token ở bước 1 và máy chủ NTP. Dùng lại các thiết lập ESP-NOW hiện hành của board được phép thử. Kiểm tra kênh 2,4 GHz của Wi-Fi trùng kênh ESP-NOW đã cấu hình.

   ```powershell
   $Channel = [int](Read-Host 'Kênh 2.4 GHz thực tế của Wi-Fi dùng cho OTA')
   python scripts/check_ota_config.py --wifi-channel $Channel
   ```

3. Chọn và xác minh board theo [hướng dẫn phần cứng](../../docs/HARDWARE_SETUP_VI.md). Chỉ nạp baseline qua USB khi chủ thiết bị chấp thuận. `python scripts/flash_all.py --role coordinator` nạp bản **3.0.0**. Kiểm tra boot ID, phiên bản và telemetry mới từ cả hai phòng. Build riêng ảnh candidate với cùng cấu hình cục bộ:

   ```powershell
   python -m platformio run -d firmware -e coordinator_yolouno -e coordinator_yolouno_ota_next
   python scripts/package_ota.py firmware/.pio/build/coordinator_yolouno/firmware.bin 3.0.0 --output lab-evidence/yolouno-ota-3.0.0.json
   python scripts/package_ota.py firmware/.pio/build/coordinator_yolouno_ota_next/firmware.bin 3.0.1 --output lab-evidence/yolouno-ota-3.0.1.json
   ```
4. Trong **OTA updates > Add package**, tạo package loại **Firmware**, title `smart-home-coordinator-yolouno`, version `3.0.1`, file `firmware/.pio/build/coordinator_yolouno_ota_next/firmware.bin`, SHA-256. Đối chiếu độ dài và checksum theo manifest rồi giao package cho coordinator trực tiếp ở bước 1.
5. Kết nối Wi-Fi riêng `SmartHome-Coordinator`. Mở `http://192.168.4.1`, xác thực bằng user `operator` và mật khẩu đã cấu hình. Chờ mọi lệnh hoàn tất và cả hai phòng online. Bắt đầu bấm giờ, chọn **Check and install assigned firmware** và xác nhận. Nếu dùng PowerShell, `curl.exe` hỏi mật khẩu qua prompt:

   ```powershell
   curl.exe --user operator --header "X-Smart-Home: 1" --request POST "http://192.168.4.1/ota?confirm=install"
   ```
6. Lưu phần trăm tải, timestamp và các trạng thái **DOWNLOADING**, **VERIFIED**, **UPDATING**. Xác nhận boot ID đổi và phiên bản thành **3.0.1**. Đợi hai node có gói mới ở kênh đúng và tenant nhận **UPDATED**. Dừng bấm giờ sau khi xác nhận trạng thái cuối. Ghi thời gian tải và reboot/phục hồi nếu tách được. Thử một lệnh có giám sát mỗi phòng, lưu ACK và quan sát thực tế. Nếu báo **BOOT_REPORT_FAILED**, kiểm tra kết nối trước khi thử lại bằng nút OTA đã xác thực.
7. Nếu coordinator không boot, dùng USB và ảnh baseline gốc trên đúng thiết bị đã xác minh. Lưu thời điểm lỗi và kết quả phục hồi. Bootloader của dự án dùng phục hồi USB.

## Thử lỗi trên phần cứng dự phòng

Với board dự phòng và package thử riêng đã được người vận hành cho phép, thử mất Wi-Fi khi đang tải trước bước kích hoạt slot, sai checksum, thiếu node sau boot hoặc giao bản thấp hơn. Sau thử mất Wi-Fi, kiểm tra version cũ, kênh, dữ liệu và ACK. Ghi thành công vào OTA01 và lỗi vào OTA02. Sau khi cập nhật, gateway chỉ xác nhận thành công khi đúng version và nhận gói mới từ hai phòng trên kênh dùng cho phiên báo cáo. Xem lỗi **RADIO_RECOVERY_FAILED** hoặc **BOOT_REPORT_FAILED** tại dashboard và tenant khi còn kết nối.

The optional WROOM environments use title **smart-home-coordinator**, a 1,310,720-byte slot and `--chip esp32`. Keep their packages attached only to a WROOM profile. The image checker rejects a mismatched chip, title or embedded release even if a package checksum matches. Keep private firmware builds and deployment keys in the lab.

[ThingsBoard OTA](https://thingsboard.io/docs/user-guide/ota-updates/) · [Espressif S3 image format](https://docs.espressif.com/projects/esp-idf/en/v4.4.5/esp32s3/api-reference/system/app_image_format.html)
