# Hardware wiring and flashing

| Quantity | Part | Role |
|---:|---|---|
| 1 | ESP32-WROOM development board | USB coordinator and maintenance web server |
| 2 | OhStem YoloUNO ESP32-S3 | Room nodes |
| 2 | DHT20 I2C modules | Temperature and humidity |
| As available | 3.3 V-compatible PIR, analog light sensor | Occupancy and light ADC |
| As available | Low-voltage LED, NeoPixel and fan with rated driver | Demo outputs |

The OhStem variant maps I2C SDA to GPIO11 and SCL to GPIO12. Confirm the MCU marking, flash size and board revision before upload. The room configuration uses an 8 MB ESP32-S3 Arduino target with USB CDC and no PSRAM dependency. External signal pins and RGB pin default to disabled. The manufacturer examples and board revisions differ on onboard NeoPixel wiring; check the local schematic and continuity before setting its pin.

```mermaid
flowchart LR
  PC[PC USB] --- W[ESP32-WROOM]
  W <-->|Same channel| L[YoloUNO living room]
  W <-->|Same channel| B[YoloUNO bedroom]
  L ---|GPIO11 SDA / GPIO12 SCL| D1[DHT20]
  B ---|GPIO11 SDA / GPIO12 SCL| D2[DHT20]
  L ---|Verified 3.3 V-compatible inputs| P[PIR and analog light]
  L ---|Configured output and rated driver| F[Low-voltage LED and fan]
  B ---|Configured output and rated driver| R[NeoPixel and low-voltage fan]
```

Each node shares signal ground with its sensors and output-driver supply. Use a 3.3 V-compatible I2C bus and sensor output levels. Power a motor or relay from its rated supply through a driver with flyback suppression where required. Verify the inactive polarity with the load disconnected before connecting the low-voltage demo actuator. Use an appropriate level shifter for a 5 V NeoPixel data input if required. The light value is a raw ADC count.

1. Install PlatformIO Core 6.1.19. From the repository root, run `pio run -d firmware`.
2. Attach one board at a time and run `pio device list`. Confirm USB and chip identity. The first unconfigured build can print its station MAC over USB at 115200 baud.
3. Copy `firmware/common/config.example.h` to `config.local.h` in the same directory. Fill the three station MACs, a common 2.4 GHz channel, unique 16-character link keys and 16-character primary key, verified pins and active levels. Choose distinct maintenance access and web passwords of at least 12 characters. Keep this file private.
4. Run `pio run -d firmware -e coordinator_wroom -t upload --upload-port <PORT>`, then repeat with `node_living_room` and `node_bedroom` and their ports. FastAPI should be stopped while flashing and while using a serial monitor.
5. Open `pio device monitor -p <PORT> -b 115200` on the WROOM. Check its heartbeat, both registered room IDs, sensor frames and sequences. Close the monitor and configure `SERIAL_PORT` in the gateway. Open the local gateway dashboard after startup.
6. For T07, join **SmartHome-Coordinator**, browse to `http://192.168.4.1` and sign in as `operator`. Verify a changed output and a firmware ACK, then check the same state on the PC dashboard. Repeat with the Internet disconnected. The USB and embedded paths meet at the coordinator.

[OhStem YoloUNO variant](https://github.com/AITT-VN/orc_hub_arduino_examples/blob/main/variants/yolo_uno/pins_arduino.h) · [Espressif ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/v4.4.8/esp32/api-reference/network/esp_now.html)
