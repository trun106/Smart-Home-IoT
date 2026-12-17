# Thu dữ liệu và triển khai AI môi trường trên Windows

Gateway chấm điểm nhiệt độ và độ ẩm riêng cho từng phòng. Khi model thiếu hoặc sai định dạng, dashboard hiển thị `NOT TRAINED` hoặc `INVALID MODEL`. Các cảnh báo ngưỡng nhiệt độ và độ ẩm vẫn hoạt động. Model tổng hợp chỉ được nạp vào gateway mô phỏng.

## Thu ba phiên độc lập

Kết nối lại ba board, xác nhận cả hai phòng có dữ liệu mới và chạy gateway chế độ hardware theo [hướng dẫn lab](../LAB_VERIFICATION_GUIDE_VI.md). Chạy các lệnh dưới đây từ thư mục repo trong cửa sổ PowerShell thứ hai.

```powershell
python scripts/collect_environment.py --summary
$Experiment = (python scripts/collect_environment.py --new-experiment).Trim()
# Duy trì điều kiện bình thường, đại diện cho cả hai phòng.
python scripts/collect_environment.py --experiment $Experiment --session normal_training --seconds 900
# Chờ một phiên bình thường độc lập, sau đó bắt đầu lượt đo khác.
python scripts/collect_environment.py --experiment $Experiment --session normal_test --seconds 300
# Bắt đầu khi điều kiện khác thường đã được quan sát và xác nhận ở cả hai phòng.
python scripts/collect_environment.py --experiment $Experiment --session anomaly_test --seconds 300
python ai/training/fit_environment.py --experiment $Experiment --artifacts (Join-Path $Experiment 'evaluation')
```

Mỗi phiên lưu `samples.csv` và `session.json` riêng, gồm nhãn do người vận hành chọn, UTC bắt đầu/kết thúc và số cặp nhiệt độ–độ ẩm mỗi phòng. Ghi mô tả điều kiện, thay đổi thực tế và lý do gán nhãn vào nhật ký thí nghiệm. Tránh gán nhãn toàn phiên nếu điều kiện còn đang chuyển tiếp. Mô hình yêu cầu tối thiểu 30 mẫu huấn luyện hợp lệ mỗi phòng. Khuyến nghị ít nhất 300 mẫu huấn luyện và 100 mẫu cho mỗi lớp kiểm định ở mỗi phòng, qua các điều kiện đại diện. Tăng thời gian hoặc chạy lại bằng mã thí nghiệm mới nếu cảm biến báo thiếu. Đừng suy ra nhãn của dữ liệu lịch sử chỉ từ timestamp hoặc kết quả dự đoán.

Thư mục đánh giá ghi model, thống kê, dự đoán CSV và ba loại hình cho từng phòng. `VALIDATED` xác nhận đã đo trên hai phiên holdout độc lập. Xem vẫn còn bao nhiêu báo nhầm và bỏ sót trước khi quyết định dùng trong demo. Để thử tổng hợp với cùng pipeline:

```powershell
python ai/training/fit_environment.py --synthetic ai/datasets/environment.synthetic.json --artifacts lab-evidence/env-synthetic-run
```

## Thu mẫu TinyML và xác nhận suy luận trên board

Thu các phiên vật lý độc lập cho ba split `train`, `validation`, `test`. Mỗi split cần hai điều kiện đã quan sát là **Normal** và **Warm**, với ít nhất 10 mẫu DHT20 hợp lệ mỗi lớp. Dùng không khí phòng ổn định cho Normal và một vị trí có không khí ấm hơn cho Warm. Giữ board khô, tránh nguồn nhiệt trực tiếp và chờ số đo ổn định sau khi di chuyển. Tách các phiên bằng thay đổi điều kiện rồi ổn định lại. Hai phòng có thể ghi cùng lúc trong một split.

Đặt `ai/datasets/windows.local.csv` theo mẫu CSV hiện có. Với mỗi phòng ghi `session,split,room,start,end,label`. Dùng giờ ISO có múi giờ, cửa sổ `[start,end)`, nhãn `0` cho Normal và `1` cho Warm. Chỉ tham chiếu phiên T09 khi nhật ký đã xác nhận đúng điều kiện vật lý và toàn bộ cửa sổ nằm trong cùng một split. Một phiên hoặc khoảng thời gian ghi đồng thời không được đi qua hai split.

```powershell
& .\.venv\Scripts\python.exe ai/training/tinyml.py gateway/data/events.sqlite3 ai/datasets/windows.local.csv firmware/common/tiny_model.local.h --report lab-evidence/tinyml-evaluation.json
$env:PLATFORMIO_CORE_DIR = (Resolve-Path firmware/.pio/core-v2).Path
& .\firmware\.venv\Scripts\python.exe -m platformio run -d firmware -e node_living_room -e node_bedroom
```

Đọc ma trận nhầm lẫn validation/test, precision, recall, F1 và mốc đa số trong JSON. Ghi flash/RAM từ log build. Khi người vận hành sẵn sàng, dùng `scripts/flash_all.py --role node_living_room` và `--role node_bedroom` cho đúng board đã ghép. Chờ telemetry mới sau mỗi lượt. Kiểm tra **On-device TinyML** trên dashboard, cặp `ml_class` và `ml_inference_us` trong SQLite và hai child CoreIOT. Đối chiếu với phiên điều kiện Normal/Warm thực tế. Giữ header, dữ liệu thô và bảng thời gian gán nhãn trong lab.

## Nạp model T09

Sau khi xem `evaluation.json`, dừng gateway đang chạy từ cửa sổ quản lý. Trỏ `ANOMALY_MODEL` đến đường dẫn cục bộ do người quản trị kiểm soát và khởi động lại từ cửa sổ có biến môi trường đó.

```powershell
$env:ANOMALY_MODEL = (Resolve-Path (Join-Path $Experiment 'evaluation/models.json')).Path
.\scripts\start_smarthome.ps1
```

Mở **Environmental AI** bằng phiên dashboard đã xác thực. Kiểm tra mỗi phòng báo `DEPLOYED`, đúng mã model và có `FRESH INFERENCE`. Ghi ảnh chart điểm/ngưỡng, mốc bắt đầu/xóa cảnh báo và bản ghi CoreIOT có cùng timestamp gateway. Khi thử model tổng hợp, trỏ đến file tương ứng và chạy gateway với tham số `-Mode simulator`. Khi bỏ model thử, gỡ biến `ANOMALY_MODEL` rồi khởi động lại để dùng đường dẫn mặc định `gateway/data/anomaly_model.json`.
