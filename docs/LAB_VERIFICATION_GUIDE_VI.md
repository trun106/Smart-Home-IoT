# Kiểm chứng theo chế độ

Cài Python từ `gateway/requirements.txt`, Node.js/npm và PlatformIO Core 6.1.19. Sử dụng thư mục gốc repo trong PowerShell. Các lần chạy lab lưu JSON vào `lab-evidence/`, thư mục này được bỏ qua bởi Git.

```powershell
python -m pip install -r gateway/requirements.txt
python -m pip install platformio==6.1.19
python -m platformio run -d firmware -e coordinator_wroom -e node_living_room -e node_bedroom -e coordinator_ota_next
.\scripts\verify_lab.ps1 -Mode simulator
python scripts/check_hardware.py
```

Sau khi hoàn thành [lắp ba board](HARDWARE_SETUP_VI.md), nhập cổng thật vào `$Coordinator`. Dừng gateway hoặc monitor đang chiếm cổng. Đặt token gateway riêng trong `gateway/.env`.

```powershell
.\scripts\verify_lab.ps1 -Mode hardware -Port $Coordinator
.\scripts\verify_lab.ps1 -Mode live-coreiot -Port $Coordinator
python scripts/start_gateway.py hardware --serial-port $Coordinator
```

Chế độ simulator chạy kiểm tra HTTP mà không gọi tenant hoặc model. Hardware và live-coreiot đọc thụ động cả hai node trước khi mở gateway, không tự gửi lệnh tới tải. Live-coreiot còn kiểm tra kết nối MQTT và hai child trong lần chạy hiện tại. Sau preflight, theo [CoreIOT](COREIOT_SETUP_VI.md) và [XiaoZhi](XIAOZHI_SETUP_VI.md) để thử từng chức năng thủ công.

Trong terminal thứ hai:

```powershell
cd web-dashboard
npm ci
npm run dev
```

1. Quan sát PIR và DHT20 trước khi bật quạt. Sau đó thử bật/tắt quạt và đèn qua dashboard, qua AP coordinator, qua RPC và qua giọng nói. Ghi command ID, trạng thái ACK và đầu ra thật.
2. Rút WAN trong thời gian ngắn, vẫn giữ USB và nguồn các node. Kiểm tra lệnh tại gateway và AP coordinator, sau đó bật lại WAN và xem child cùng lịch sử telemetry. Tắt một node để đo trạng thái offline và kiểm tra tránh lệnh nhầm.
3. Thử [OTA hai phiên bản](../coreiot/ota/README.md) trên board dự phòng. Ghép timestamp assignment, checksum, trạng thái và version heartbeat sau reboot.
4. Dùng [chỉ mục bằng chứng](evidence/EVIDENCE_INDEX.md) để ghi log và đặt tên file theo ID. Kiểm tra tất cả nội dung đã che token. Thêm vào report thời điểm trong video và hash commit.
