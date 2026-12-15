# Hardware bill of materials

| Quantity | Item | Board / role |
|---:|---|---|
| 3 | OhStem Yolo UNO ESP32-S3, compatible with at least 4 MB of physical flash | Coordinator, living room, bedroom |
| 3 | USB data cables or one cable reused during provisioning plus supplies for both room nodes | Coordinator stays attached to the PC |
| 2 | DHT20 I²C modules and cables | One per room |
| 2 | PIR digital modules and cables | One per room |
| 1 | Analog light module and cable | Living room |
| 2 | Integrated-driver OhStem mini fan modules and 4-wire cables | One per room |
| 1 | Digital single-color LED module and cable | Living room, GPIO18 |
| 1 | OhStem four-pixel WS2812 module and cable | Bedroom, GPIO18 |
| Optional | Second four-pixel WS2812 module | Alternative to the living-room digital LED on the same GPIO18 |
| 1 | Windows laptop with microphone, speakers and Wi-Fi | Gateway, dashboard and desktop voice client |

Use power sources rated for the respective boards and modules. A USB data cable is needed for each board while identifying and uploading it. The coordinator needs no external sensor or actuator. See the [fixed wiring map](FINAL_PIN_MAP.md) for signals and the [Windows quick start](../HARDWARE_SETUP_VI.md) for provisioning.
