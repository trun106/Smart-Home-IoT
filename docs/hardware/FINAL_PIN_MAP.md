# Final GPIO and connector map

All three boards are OhStem Yolo UNO ESP32-S3. Numbers are raw ESP32-S3 GPIOs. Match Grove markings against the [official board diagram](https://ohstem.vn/wp-content/uploads/2023/12/pinout-mach-yolo-uno.png) and reconnect modules with power disconnected. The independent `yolouno_actuator_diagnostic` build uses the same connector mapping. Leave the proven firmware installed during regular acceptance.

| Module | Living room | Bedroom | Header and behavior |
|---|---|---|---|
| DHT20 | SDA **11**, SCL **12** | SDA **11**, SCL **12** | I²C, address `0x38`, approximately 3 s sampling |
| PIR signal | **8** | **8** | D5-D6. Warm up for 60 s. LOW means no motion was detected in that sample |
| Analog light | **1** | — | A0. Raw 12-bit ADC, 0–4095. Calibrate with bright and dark observations |
| Fan S1 (forward) | **10** | **10** | D7-D8. LOW when off, HIGH when commanded on |
| Fan S2 (reverse input) | **17** | **17** | D7-D8. Held LOW in both states |
| Room light | **18** | **18** | D9-D10. Living room uses digital LED by default, or four white pixels with the alternative profile. Bedroom uses four WS2812 pixels at GRB/800 kHz |
| USB serial | CDC for setup | CDC for setup | Coordinator stays connected to the laptop. Role diagnostics and gateway serial use 115200 |
| Coordinator onboard status | — | — | Board 1 only, disabled by default. Verify the board revision first |

The fixed signal map is in [hardware_profile.h](../../firmware/common/hardware_profile.h). Choose `--living-led neopixel` for a living-room four-pixel light. Both configurations keep device ID `led` and its on/off contract. Choose `--single-input-fans` only for compatible active-high external drivers connected to S1. Keep private MACs, link keys and maintenance passwords in the generated local configuration.

The documented fan has an integrated driver and expects S1 for forward and S2 for reverse. The official modules list 3.3 V; check your sensor/module label, supply capability, hookup and common ground on each room board. Power a bare motor through a compatible driver and supply. Check the module manufacturer's current requirements before running all four LEDs at full intensity. [OhStem pin variant](https://github.com/AITT-VN/orc_hub_arduino_examples/blob/main/variants/yolo_uno/pins_arduino.h) · [Mini fan](https://wiki.ohstem.vn/dong-co/quat-mini) · [Four-pixel module](https://wiki.ohstem.vn/hien-thi/led-rgb) · [Light sensor](https://wiki.ohstem.vn/yolo_uno/arduino_yolo_uno/cb_anh_sang)
