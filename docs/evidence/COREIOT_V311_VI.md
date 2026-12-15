# Bằng chứng CoreIOT và thông báo

Chủ hệ thống đã xác nhận dashboard, telemetry và RuleChain alarm hoạt động. Mục dưới ghi những gì cần xuất từ tenant trong lượt có người giám sát, với thời gian UTC và ID đã che nếu cần.

| Lượt | Bằng chứng cần ghi |
|---|---|
| Tạo alarm | Ảnh giá trị đầu vào vượt ngưỡng, telemetry timestamp và alarm ID/timestamp của đúng room/device. |
| Dedup | Giữ điều kiện active qua vài lần gửi. Đối chiếu cùng alarm ID còn active và một thông báo tạo cho phiên đó. |
| Xóa | Đưa giá trị về dưới ngưỡng clear. Giữ cùng ID, trạng thái cleared và timestamp trong lịch sử. Nếu dashboard dùng threshold thường, ghi rõ điều kiện tương ứng. |
| T13 | Dùng người nhận được ủy quyền. Lưu ảnh thông báo thực sự nhận được (che địa chỉ nếu cần), timestamp và alarm ID khớp. |
| Dashboard và RuleChain | Xuất JSON bằng menu entity trên tenant. Lưu bản gốc cục bộ. Kiểm tra và gỡ token, dữ liệu đăng nhập, tenant/device IDs nhạy cảm và URLs riêng trước khi gửi. Remap alias khi nhập ở tenant khác. |
| Đồng bộ hai chiều | Ghi lệnh dashboard CoreIOT → ACK và quan sát tải → local UI, rồi lệnh local → telemetry đã xác nhận → widget CoreIOT. |
| Node offline/reconnect | Ghi node offline và lệnh bị từ chối, sau đó gói mới và trạng thái dashboard khi kết nối lại. |
| WAN/buffer | Giữ gateway và USB hoạt động, ngắt WAN trong một phiên đã được phép, ghi hoạt động local và số mẫu buffer/drop. Khôi phục kết nối và kiểm tra các mẫu đến tenant với timestamp nguồn đã lưu. |

Chụp ảnh cả giai đoạn thành công và lỗi. Dùng [hướng dẫn lab](../LAB_VERIFICATION_GUIDE_VI.md) để gắn mã CLOUD01–04 và RULE01–05. Bản đính kèm nộp chỉ chứa bằng chứng đã được người vận hành kiểm tra và cho phép chia sẻ.
