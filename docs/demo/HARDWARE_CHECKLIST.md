# Hardware checklist

- [ ] Identify the three Yolo UNO ESP32-S3 boards by USB device and chip label.
- [ ] Confirm observed flash size, Arduino target, MACs and fixed radio channel.
- [ ] Connect DHT20 to verified I2C pins. Verify PIR and light ranges.
- [ ] Verify output polarity without loads. Use rated low-voltage drivers and common ground.
- [ ] Flash all three builds and record version and port. Move private configurations outside evidence captures.
- [ ] Check serial boot, registration, physical readings and actual output changes.
- [ ] Check embedded AP, USB control, reconnect and Internet-off behavior.
- [ ] Confirm OTA power and recovery access on a spare device before the interrupted trial.
