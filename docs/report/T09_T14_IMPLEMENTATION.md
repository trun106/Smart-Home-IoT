# T09 và T14 trong bản phần mềm V3.1.1

## T09. Suy luận bất thường trên Gateway

Mỗi phòng có vector (x=(T,H)) gồm nhiệt độ °C và độ ẩm tương đối %RH. Từ các mẫu normal training, đặt (μ_i = Σx_i/n) và (σ_i = √(Σ(x_i-μ_i)^2/n)). Mỗi độ lệch chuẩn được chặn dưới tại 0,2 theo đơn vị tính của đặc trưng tương ứng. Điểm (d = √(Σ_i[(x_i-μ_i)/max(0,2,σ_i)]^2)). Ngưỡng kích hoạt (τ=max(3,q_{0.98})), trong đó (q_{0.98}) là phần tử thứ ⌊0,98(n−1)⌋ của dãy điểm huấn luyện đã sắp xếp, đánh số từ 0. Sau khi kích hoạt, alarm vẫn nằm ở trạng thái active khi (d>0,8τ) và xóa khi (d≤0,8τ). Báo cáo pointwise dùng (d≥τ) trên từng mẫu. Báo cáo hysteresis chạy các mẫu holdout theo thứ tự timestamp, bắt đầu ở trạng thái chưa báo động.

```mermaid
flowchart LR
    Node["DHT20 tại mỗi phòng"] --> USB["ESP-NOW → USB coordinator"]
    USB --> Gateway["FastAPI và registry"]
    Gateway --> Events["SQLite: bản ghi telemetry"]
    Events --> Capture["CSV và nhãn người vận hành"]
    Capture --> Fit["Fit normal training và đánh giá holdout"]
    Fit --> JSON["Model JSON và hình đánh giá"]
    JSON --> Monitor["Nạp và kiểm tra khi gateway khởi động"]
    Gateway --> Monitor
    Monitor --> Alarm["SQLite: tạo/xóa alarm"]
    Monitor --> UI["Dashboard: điểm, ngưỡng, freshness"]
    Monitor --> MQTT["CoreIOT Gateway MQTT với timestamp"]
```

**Chú thích hình 2.x**. Luồng dữ liệu T09 từ hai phòng đến thống kê offline, bản ghi SQLite và đồ thị CoreIOT.

Các giai đoạn `NOT_TRAINED → TRAINED → VALIDATED → DEPLOYED` biểu diễn thiếu model, đã fit, đã đánh giá holdout và gateway đã kiểm tra model đang dùng. Freshness của dữ liệu độc lập với trạng thái model. Model cũ với center, scale, cutoff, samples được kiểm tra và nhận mã định danh legacy. Model có schema mới ghi rõ thuật toán, units, phòng, provenance, cửa sổ, ngày, thống kê đánh giá và commit nguồn. Model tổng hợp bị từ chối ở chế độ hardware. MQTT gửi `model_available`, `model_version`, `anomaly_threshold` và, khi có dữ liệu mới đầy đủ, `anomaly_score` cùng `environment_anomaly`. Cảnh báo ngưỡng cứng vẫn có loại sự kiện `alert`; model dùng `anomaly`.

| Cách xử lý | Đầu vào | Nơi chạy | Bằng chứng |
|---|---|---|---|
| RuleChain | Telemetry và điều kiện định trước | CoreIOT | Alarm và cơ chế thông báo cần ảnh/event từ tenant |
| Local Environmental AI | Nhiệt độ, độ ẩm và phân bố từng phòng | FastAPI trên PC | So sánh holdout tổng hợp đã xuất; holdout vật lý chờ thu dữ liệu |
| TinyRAG / Cloud LLM | Yêu cầu ngôn ngữ và registry | Parser gateway; provider tùy cấu hình | Bộ corpus offline đã chạy; chưa đo live provider |

Nguồn triển khai gồm [monitor](../../gateway/app/ai/environment.py), [training](../../ai/training/fit_environment.py), [thu phiên](../../scripts/collect_environment.py), [UI](../../web-dashboard/src/components/MaintenancePanels.tsx) và [kiểm thử](../../gateway/tests/test_v311.py).

## T14. Cập nhật firmware coordinator

```mermaid
flowchart LR
    AP["AP riêng, xác thực operator và xác nhận OTA"] --> Gate["Kiểm tra hai phòng online, không còn lệnh pending"]
    Gate --> HTTPS["HTTPS: profile và package được giao"]
    HTTPS --> Validate["Title, version, kích thước, chip, marker, SHA-256"]
    Validate --> Inactive["Ghi app slot không hoạt động"]
    Inactive --> Boot["Chọn slot và reboot"]
    Boot --> Confirm["Đúng 3.0.1 + kênh đúng + gói mới từ cả hai phòng"]
    Confirm --> Report["CoreIOT chấp nhận → UPDATED ở gateway"]
    Boot --> USB["Nếu boot lỗi: phục hồi USB có giám sát"]
```

**Chú thích hình 3.x**. ESP32-S3 có `ota_0` và `ota_1` cùng cỡ 1.966.080 byte. `otadata` chọn slot khởi động sau khi dữ liệu tải xuống đã được xác minh. [Tài liệu Espressif](https://docs.espressif.com/projects/esp-idf/en/v4.4.5/esp32s3/api-reference/system/ota.html)

Coordinator từ chối downgrade, metadata sai hoặc ảnh ngắt giữa chừng trước khi kích hoạt. Sau reboot, nó chờ hai node rồi xác nhận nhận gói mới từ cả hai phòng trên chính kênh ESP-NOW khi Wi-Fi OTA đã kết nối. Cùng phiên Wi-Fi được giữ sau báo cáo thành công. Gateway lưu các chuyển tiếp trạng thái thực sự nhận qua USB cùng boot ID/timestamp máy PC. Tiến độ ngắn hơn chu kỳ heartbeat có thể chỉ xuất hiện trong log tenant. Người vận hành đối chiếu thời lượng ngoài thiết bị khi reboot làm thay đổi uptime. USB là phương án phục hồi của dự án.

Nguồn triển khai gồm [OTA worker](../../firmware/coordinator/ota.h), [bảng phân vùng](../../firmware/partitions/yolouno_ota.csv), [quy tắc OTA thuần C++](../../firmware/coordinator/ota_policy.h), [kiểm tra ảnh](../../firmware/coordinator/ota_image.h), [manifest](../../scripts/package_ota.py) và [runbook](../../coreiot/ota/README.md).

## Số liệu điền vào chương 4

| Phép đo | Dữ liệu hiện có | Cần bổ sung sau khi kết nối board |
|---|---|---|
| T09 | Holdout tổng hợp: 60 mẫu huấn luyện, 18 normal test và 18 anomaly test mỗi phòng. TP 15, TN 17, FP 1 và FN 3 mỗi phòng ở cả hai cách chấm. | Mã phiên, cửa sổ đo vật lý, confusion matrix, latency PC, ảnh alarm tạo/xóa và bản ghi CoreIOT |
| T14 | Hai bản S3 3.0.0/3.0.1, build và kiểm tra metadata/manifest; slot và gate mô phỏng bằng kiểm thử | Phiên 3.0.0 → 3.0.1, hai boot ID, thời gian tải/reboot/phục hồi, trạng thái hai phòng, ACK và quan sát thực tế |

**Chú thích hình 4.x**. Ma trận nhầm lẫn và phân bố điểm của mẫu tổng hợp T09. Mỗi phòng có 36 mẫu holdout được gắn nhãn trong fixture. Đường trigger/clear lần lượt là (τ) và (0,8τ). Đính kèm [hình và CSV đã tạo](../../benchmarks/results/v311_environment_synthetic/).
