# Kiểm chứng theo chế độ

Ba board OhStem Yolo UNO dùng cùng bản đồ chân và kênh radio. Dùng [hướng dẫn nối, nhận dạng và nạp](HARDWARE_SETUP_VI.md) trước. Cài Python từ `gateway/requirements.txt`, Node.js/npm và PlatformIO Core 6.1.19. Sử dụng thư mục gốc repo trong PowerShell. Các lần chạy lab lưu JSON vào `lab-evidence/`, thư mục này được bỏ qua bởi Git.

```powershell
python -m pip install -r gateway/requirements.txt
python -m pip install platformio==6.1.19
python -m platformio run -d firmware -e coordinator_yolouno -e node_living_room -e node_bedroom -e coordinator_yolouno_ota_next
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

1. Đợi PIR 60 giây; đọc DHT20, PIR và ADC thô trước khi bật quạt. Dùng `python scripts/test_actuators.py` khi người vận hành nhìn được cả bốn tải. Công cụ xin duyệt cho từng tải, trả về OFF sau mỗi lượt và ghi ACK riêng với quan sát. Sau đó thử bật/tắt quạt và đèn qua dashboard, qua AP coordinator, qua RPC và qua giọng nói. Ghi command ID, trạng thái ACK và đầu ra thật.
2. Rút WAN trong thời gian ngắn, vẫn giữ USB và nguồn các node. Kiểm tra lệnh tại gateway và AP coordinator, sau đó bật lại WAN và xem child cùng lịch sử telemetry. Tắt một node để đo trạng thái offline và kiểm tra tránh lệnh nhầm.
3. Thu nhiều phiên môi trường thật bằng `python scripts/collect_environment.py --session normal-fit --seconds 900 --output lab-evidence/normal-fit.csv`. Giữ các phiên kiểm tra tách khỏi huấn luyện. Thử [OTA hai phiên bản](../coreiot/ota/README.md) trên board dự phòng. Ghép timestamp assignment, checksum, trạng thái và version heartbeat sau reboot.
4. Dùng [chỉ mục bằng chứng](evidence/EVIDENCE_INDEX.md) để ghi log và đặt tên file theo ID. Kiểm tra tất cả nội dung đã che token. Thêm vào report thời điểm trong video và hash commit.
## Mười giai đoạn nghiệm thu và chỉ mục chạy

| Giai đoạn | ID kiểm thử | Bằng chứng cần lưu |
|---|---|---|
| 1. Khám phá USB và handshake | USB01 | COM đã xác minh, heartbeat coordinator v1 |
| 2. Đăng ký node và telemetry | NODE01 | Cả hai phòng online và các giá trị cảm biến còn mới |
| 3. Tải vật lý có giám sát | LOAD01, LOAD02 | LED, quạt, RGB, thử node offline và đối chiếu ACK |
| 4. Dashboard và web nhúng | WEB01, WEB02 | Ảnh dashboard, AP coordinator và video điều khiển |
| 5. CoreIOT telemetry, RPC và đồng bộ | CLOUD01–CLOUD04 | TLS, child, chart, RPC, ngắt và nối lại |
| 6. RuleChain và thông báo | RULE01–RULE05 | Alarm tạo/xóa, không trùng, thông báo và tự động hóa đã cho phép |
| 7. Cloud LLM | LLM01, LLM02 | JSON/tool tương thích, benchmark và thử mất WAN |
| 8. Giọng nói XiaoZhi | VOICE01, VOICE02 | Tiếng Việt từ mic đến loa, ACK và lỗi offline |
| 9. OTA | OTA01, OTA02 | Nâng 3.0.0 → 3.0.1, thử lỗi và khôi phục |
| 10. AI cục bộ và đo kiểm | AI01, AI02, PERF01 | Dữ liệu thật, mô hình, đánh giá và timing |

Mỗi preflight ghi vào thư mục có timestamp UTC và mã ngẫu nhiên, kể cả khi dùng `--output` để lưu thêm một bản. Máy kiểm tra chỉ gửi GET. Khi nghiệm thu với tải, người vận hành phải chủ động bật/tắt và xác nhận quan sát trực tiếp. Tạo thư mục thử chức năng hoặc dùng mã thư mục của preflight tương ứng.

```powershell
python scripts/lab_records.py new --mode hardware
$Run = Read-Host 'Mã thư mục lab vừa tạo'
# Chép video đã rà soát vào lab-evidence/$Run/load01.mp4 trước khi ghi.
$Ack = Read-Host 'Command ID từ ACK'
python scripts/lab_records.py record --run $Run --test LOAD01 --status PASS --observed 'Quạt và đèn đổi trạng thái theo lệnh đã giám sát' --command-id $Ack --firmware 3.0.0 --evidence load01.mp4 --operator-confirmed
python scripts/lab_records.py summarize
```

Dùng `--mode live-coreiot`, `cloud-llm` hoặc `xiaozhi-desktop` khi tạo phiên tương ứng. Ghi PASS, FAIL, SKIPPED hoặc BLOCKED cho từng thử nghiệm. Giữ record cũ khi thử lại. Công cụ tổng hợp hiển thị kết quả mới nhất theo ID và chế độ cùng danh sách bằng chứng triển khai còn thiếu. Xóa hoặc che dữ liệu cá nhân trước khi đưa tệp vào thư mục. Giữ thông tin đăng nhập, token, URL riêng và video chưa rà soát ở nơi khác.

## Nghiệm thu lại trước khi quay V3.1.0

Giữ firmware đang chạy. Đọc lại COM và đối chiếu MAC với hồ sơ triển khai trước khi thử USB. Chạy preflight chỉ đọc và xác nhận đủ bảy trường cảm biến. Mở gateway, chạy `python scripts/test_actuators.py` khi có người quan sát, xác nhận đủ bốn tải và để tất cả ở OFF sau thử. Lưu kết quả PASS và FAIL theo phiên. ACK firmware ghi nhận lệnh tại ngõ ra; kết quả chạy thực tế cần quan sát riêng. Xem [bằng chứng hiện có](evidence/EVIDENCE_INDEX.md).
