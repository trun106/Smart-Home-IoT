# Cấu hình CoreIOT cho ba Yolo UNO và thu bằng chứng

1. Mở **Entities > Devices > + Add device**, tạo **SmartHomeGateway** và bật **Is gateway**. Mở **Manage credentials > Access token** và chỉ lưu token thiết bị ở máy gateway. Tạo profile `SmartHomeRoom`. Thiết lập host TLS từ mục hướng dẫn kết nối trên tenant của nhóm.
2. Trong `gateway/.env`, đặt `COREIOT_HOST`, `COREIOT_MQTT_PORT`, `COREIOT_TOKEN`, `COREIOT_DEVICE_PROFILE=SmartHomeRoom` và `COREIOT_TLS=true`. Nếu tenant dùng CA riêng, đặt `COREIOT_CA_FILE` tới CA PEM. `COREIOT_ALLOW_SIMULATION=false` dùng cho buổi nghiệm thu.
3. Sau khi hai node đã kết nối thật, chạy `python scripts/verify_lab.py --mode live-coreiot --port $Coordinator`. Kết quả phải có hai child đã công bố qua gateway. Mở dashboard CoreIOT kiểm tra child `node_living_room` và `node_bedroom`, firmware, telemetry và trạng thái online.
4. Tạo dashboard, alias, biểu đồ và widget RPC theo [mẫu dashboard](../coreiot/dashboards/README.md). Tạo cấu hình RuleChain từ [hướng dẫn và bộ lọc JS](../coreiot/rulechains/README.md), rồi kết nối [kênh thông báo](../coreiot/notifications/README.md).
5. Sau khi dựng trên tenant, dùng **Export dashboard** và **Export rule chain** trên CoreIOT. Khi nhập lại bằng **Import**, chọn profile, sửa entity alias, đặt lại kênh thông báo và xác minh ID theo tenant. Các mẫu trong repo là đặc tả và mã bộ lọc; file export chính thức được lấy từ tenant của nhóm.

| Tiêu chí | Thao tác | Bằng chứng |
|---|---|---|
| T08 | Gửi RPC tới hai child và theo dõi USB → ESP-NOW | RPC ID, command ID, ACK và video đầu ra |
| T11 | Mở dashboard, hiển thị telemetry, dùng widget bật/tắt | Hai phòng trên dashboard, lệnh thành công và export |
| T12 | Tạo nhiệt độ/độ ẩm vượt ngưỡng hợp lệ qua thiết bị, rồi hạ xuống | RuleChain chạy, alarm create/clear; xuất RuleChain |
| T13 | Xác nhận người nhận đã đồng ý, chạy thử một lần vượt ngưỡng | Thông báo nhận được và timestamp so với alarm |
| T15 | Ngắt WAN ngắn; khôi phục; tắt và bật lại một node | Child reconnect, gửi lại dữ liệu có timestamp, RPC hoạt động sau kết nối lại |

Giữ riêng token, CA private key và thông tin người nhận. Dùng [OTA](../coreiot/ota/README.md) cho T14. Tham khảo [MQTT Gateway](https://thingsboard.io/docs/reference/gateway-api/overview/) và [Gateway RPC](https://thingsboard.io/docs/reference/gateway-api/rpc/). Việc tương thích tài liệu của ThingsBoard và test MQTT giả lập đã được đối chiếu. Kết quả tenant CoreIOT thật còn chờ buổi lab.
Đối chiếu tên menu và biến môi trường theo [hướng dẫn tenant](../coreiot/README.md). Ghi CLOUD01–CLOUD04 và RULE01–RULE05 theo [quy trình lab](LAB_VERIFICATION_GUIDE_VI.md).
Phòng khách gửi PIR, ADC ánh sáng 12 bit, DHT20, quạt và LED. Phòng ngủ gửi PIR, DHT20, quạt và màu/độ sáng của module bốn pixel. Dùng **Latest telemetry** để kiểm tra giá trị còn mới. Luồng báo thiếu sáng chỉ bật sau khi đo sáng/tối và cấu hình ngưỡng ADC của phòng khách. Quạt tự động mặc định tắt; chỉ bật thuộc tính cho phép trong phiên có giám sát. [RuleChain và ngưỡng ADC](../coreiot/rulechains/README.md)

## Công tắc V3.1.0

Cho mỗi thiết bị, chọn đúng child trong widget switch. Cặp lệnh là `getFan/setFan`, `getLed/setLed` và `getRgb/setRgb`. Getter nhận null hoặc object rỗng, trả `success`, `state` và `on`. Dùng bộ chuyển đổi `result.success === true && result.on === true` nếu widget hỗ trợ. Có thể đọc trường telemetry `fan`, `led`, hoặc `rgb_led_on` để khởi tạo công tắc. Kiểm tra phản hồi hai chiều thực tế và lưu bản xuất template đã ẩn thông tin riêng. [Chi tiết bản phát hành](FINAL_RELEASE_NOTES.md)
