# CoreIOT OTA for the Yolo UNO ESP32-S3 coordinator

Use **coordinator_yolouno** for 3.0.0 and **coordinator_yolouno_ota_next** for 3.0.1. Both use the same 4 MB-compatible partition layout with two 1,966,080-byte applications. Their title is **smart-home-coordinator-yolouno** and the manifest reports chip **esp32s3**. The updater checks HTTPS server trust, title, numeric version, reported binary size, running-chip header, coordinator release marker and SHA-256 before selecting the new boot partition.

## Chạy demo OTA có giám sát

### Chuẩn bị tenant và dừng trước khi cài OTA

1. Mở **Devices & assets → Device profiles** (giao diện cũ có thể dùng **Profiles → Device profiles**) và chọn **+ Add device profile**. Đặt tên `SmartHomeCoordinatorYoloOta`, giữ transport **Default** và mục **Assigned firmware** trống. Mở **Devices & assets → Devices → + Add new device**, nhập `SmartHomeCoordinatorYoloOta`, chọn profile vừa tạo, để **Is gateway** tắt rồi lưu. Mở device, dùng **Details → Copy access token** hoặc **Manage credentials → Access token**. Giữ token riêng trên máy.
2. Đối chiếu SSID, chế độ bảo mật và kênh 2,4 GHz của mạng OTA với kênh ESP-NOW hiện tại. Có thể xem BSSID và kênh bằng `netsh wlan show networks mode=bssid` hoặc trong router. Dùng CA gốc công khai đã xác thực. Trình cấu hình kiểm tra hostname bằng TLS 1.2 trước khi lưu. Chọn `open` nếu mạng mở. Lựa chọn này chủ động đặt mật khẩu thành chuỗi rỗng. Chọn `protected` để nhập mật khẩu qua prompt ẩn. Enter ở prompt mật khẩu chỉ giữ mật khẩu cũ khi giữ cùng SSID. Header cũ thiếu `SH_OTA_WIFI_SECURITY` mặc định dùng `protected`. NTP mặc định là `pool.ntp.org`. Mạng phải cho coordinator truy cập HTTPS và NTP trực tiếp. Kiểm tra riêng nếu mạng hiển thị trang đăng nhập web sau khi kết nối.

   ```powershell
   $Py = '.\.venv\Scripts\python.exe'
   & $Py scripts/configure_ota.py --ca 'lab-evidence/ota-t14-preflight/coreiot-root.pem'
   $Channel = [int](Read-Host 'Kênh quan sát được của Wi-Fi dùng cho OTA')
   & $Py scripts/check_ota_config.py --wifi-channel $Channel --check-tenant
   ```

   Nếu tenant, token và CA trong header đã đúng, có thể chỉ đổi sang một SSID mở bằng `& $Py scripts/configure_ota.py --open-ssid '<SSID>'`. Lệnh giữ nguyên các trường tenant. Kết quả `device_token_accepted: true` và `assignment_status: unassigned` xác nhận token dùng được và API chưa trả metadata firmware. Hoàn tất bước 4 rồi kiểm tra lại.

3. Build hai ảnh theo lệnh ở phần dưới sau khi kiểm tra cấu hình đạt. Dừng gateway hoặc monitor đang giữ cổng. Chạy `& $Py scripts/flash_all.py --role coordinator`, chọn COM của coordinator đúng nhãn và nhập `FLASH` khi đã đối chiếu board. Script xác minh MAC rồi nạp baseline **3.0.0**. Giữ nguồn hai node, chứng minh cả hai gửi dữ liệu mới và thử tải có giám sát. Kiểm tra lại dashboard, CoreIOT và XiaoZhi.
4. Mở **Devices & assets → OTA updates → + Add package**. Chọn **Firmware**, profile `SmartHomeCoordinatorYoloOta`, title `smart-home-coordinator-yolouno`, version `3.0.1`, **Upload binary file**, ảnh `firmware/.pio/build/coordinator_yolouno_ota_next/firmware.bin` và SHA-256. Đối chiếu kích thước và checksum. Mở **Devices → SmartHomeCoordinatorYoloOta → Details → Edit → Assigned firmware**, chọn gói **3.0.1** rồi lưu cho riêng device đó. Ảnh chứa cấu hình riêng của lab và chỉ được tải lên tenant riêng đã được phép.
5. So sánh thuộc tính Firmware của device với manifest. Sau đó vào AP **SmartHome-Coordinator**, mở `http://192.168.4.1`, đăng nhập `operator` và chỉ chọn **Verify OTA readiness**. Lượt này kiểm tra Wi-Fi, NTP, TLS và metadata. Trạng thái mong đợi là `READY_FOR_OTA`, target `3.0.1`, phiên bản hiện tại `3.0.0`, hai phòng online. Giữ bước cài cho lúc quay video.

   ```powershell
   & $Py scripts/check_ota_config.py --wifi-channel $Channel --check-tenant --manifest lab-evidence/yolouno-ota-3.0.1.json
   ```

### Build và tạo manifest

```powershell
if (Test-Path firmware/.pio/core-v2) {
    $env:PLATFORMIO_CORE_DIR = (Resolve-Path firmware/.pio/core-v2).Path
}
& .\firmware\.venv\Scripts\python.exe -m platformio run -d firmware -e coordinator_yolouno -e coordinator_yolouno_ota_next
& $Py scripts/package_ota.py firmware/.pio/build/coordinator_yolouno/firmware.bin 3.0.0 --output lab-evidence/yolouno-ota-3.0.0.json
& $Py scripts/package_ota.py firmware/.pio/build/coordinator_yolouno_ota_next/firmware.bin 3.0.1 --output lab-evidence/yolouno-ota-3.0.1.json
```

### Đổi kênh ESP-NOW trên bộ ba board đã ghép

1. Sao lưu riêng `firmware/common/config.local.h` và `firmware/deployment.local.json`. Chỉ đổi `SH_CHANNEL` và trường JSON `channel` sang kênh 2,4 GHz đã đo. Giữ MAC, khóa ESP-NOW, mật khẩu, vai trò và tùy chọn phần cứng. Dùng `flash_all.py` với hồ sơ đã lưu để nạp.
2. Build cả `coordinator_yolouno`, `node_living_room`, `node_bedroom` và `coordinator_yolouno_ota_next`. Dừng gateway hoặc monitor đang giữ COM. Nạp USB một board mỗi lượt bằng `flash_all.py --role node_living_room`, rồi `--role node_bedroom`, rồi `--role coordinator`. Chờ công cụ xác nhận MAC, vai trò và firmware của từng board. Hai node có thể mất liên lạc tạm thời cho tới khi coordinator chạy cùng kênh. Cấp nguồn cả hai node, kiểm tra coordinator **3.0.0**, kênh mới và dữ liệu mới từ hai phòng.
3. Tạo lại hai manifest coordinator. Nếu đã có gói **3.0.1**, lưu bản cũ trong lab để phục hồi, gỡ gán ở device hoặc profile đang dùng rồi xóa mục OTA cũ sau khi đã kiểm tra các nơi sử dụng. Tải lên lại với cùng title và version, dùng bản candidate mới và đối chiếu SHA-256 trước khi gán riêng cho coordinator. Chạy validator với `--check-tenant --manifest` và manifest mới.
4. Chạy kiểm thử tải có người quan sát, kiểm tra kết nối CoreIOT và chọn **Verify OTA readiness** trên AP riêng. Điểm dừng là coordinator **3.0.0**, target **3.0.1**, `READY_FOR_OTA` và hai phòng online. Dành nút cài firmware cho lúc quay.

### Ghi hình và phục hồi USB

Chỉ chọn **Check and install assigned firmware** khi đã bắt đầu phiên quay và người vận hành đã xác nhận. Ghi tiến độ, thời gian và boot ID trước/sau khi reboot. Đối chiếu **3.0.1**, hai phòng lại online, trạng thái **UPDATED** tại CoreIOT và tải thật có ACK trong mỗi phòng.

Nếu coordinator không boot, nhả cổng COM, cắm riêng coordinator đúng nhãn và vào ROM bằng **BOOT + RESET** khi cần. Chạy `& $Py scripts/flash_all.py --role coordinator`, xác nhận MAC rồi ghi baseline **3.0.0**. Giữ ảnh baseline và manifest trong lab để phục hồi. Tránh **Erase Flash** để giữ NVS. Xác nhận lại hai phòng, tải có ACK và kết nối CoreIOT.

## Thử lỗi trên phần cứng dự phòng

Với board dự phòng và package thử riêng đã được người vận hành cho phép, thử mất Wi-Fi khi đang tải trước bước kích hoạt slot, sai checksum, thiếu node sau boot hoặc giao bản thấp hơn. Sau thử mất Wi-Fi, kiểm tra version cũ, kênh, dữ liệu và ACK. Ghi thành công vào OTA01 và lỗi vào OTA02. Sau khi cập nhật, gateway chỉ xác nhận thành công khi đúng version và nhận gói mới từ hai phòng trên kênh dùng cho phiên báo cáo. Xem lỗi **RADIO_RECOVERY_FAILED** hoặc **BOOT_REPORT_FAILED** tại dashboard và tenant khi còn kết nối.

The optional WROOM environments use title **smart-home-coordinator**, a 1,310,720-byte slot and `--chip esp32`. Keep their packages attached only to a WROOM profile. The image checker rejects a mismatched chip, title or embedded release even if a package checksum matches. Keep private firmware builds and deployment keys in the lab.

[ThingsBoard OTA](https://thingsboard.io/docs/user-guide/ota-updates/) · [Espressif S3 image format](https://docs.espressif.com/projects/esp-idf/en/v4.4.5/esp32s3/api-reference/system/app_image_format.html)
