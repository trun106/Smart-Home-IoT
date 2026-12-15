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

## Nạp model

Sau khi xem `evaluation.json`, dừng gateway đang chạy từ cửa sổ quản lý. Trỏ `ANOMALY_MODEL` đến đường dẫn cục bộ do người quản trị kiểm soát và khởi động lại từ cửa sổ có biến môi trường đó.

```powershell
$env:ANOMALY_MODEL = (Resolve-Path (Join-Path $Experiment 'evaluation/models.json')).Path
.\scripts\start_smarthome.ps1
```

Mở **Environmental AI** bằng phiên dashboard đã xác thực. Kiểm tra mỗi phòng báo `DEPLOYED`, đúng mã model và có `FRESH INFERENCE`. Ghi ảnh chart điểm/ngưỡng, mốc bắt đầu/xóa cảnh báo và bản ghi CoreIOT có cùng timestamp gateway. Khi thử model tổng hợp, trỏ đến file tương ứng và chạy gateway với tham số `-Mode simulator`. Khi bỏ model thử, gỡ biến `ANOMALY_MODEL` rồi khởi động lại để dùng đường dẫn mặc định `gateway/data/anomaly_model.json`.
