# CoreIOT OTA for the Yolo UNO ESP32-S3 coordinator

Use **coordinator_yolouno** for 3.0.0 and **coordinator_yolouno_ota_next** for 3.0.1. Both use the same 4 MB-compatible partition layout with two 1,966,080-byte applications. Their title is **smart-home-coordinator-yolouno** and the manifest reports chip **esp32s3**. The updater checks HTTPS server trust, title, numeric version, reported binary size, running-chip header, coordinator release marker and SHA-256 before selecting the new boot partition.

1. Verify and provision the physical coordinator using [the hardware guide](../../docs/HARDWARE_SETUP_VI.md). On CoreIOT create a direct-access device such as **SmartHomeCoordinatorYoloOta** with a dedicated **SmartHomeCoordinatorYoloOta** profile. Keep this device separate from the MQTT gateway and its children. Copy `firmware/common/ota.example.h` to the ignored `firmware/common/ota.local.h` and enter the private OTA device token, HTTPS tenant origin, trust anchor and lab Wi-Fi. Use the same 2.4 GHz channel as ESP-NOW and keep the maintenance AP and operator password configured.
2. USB flash the baseline with `python scripts/flash_all.py --role coordinator` using the private OTA settings. Verify it reports **3.0.0**, and both peers have fresh telemetry. Build the candidate with the same private deployment settings.

   ```powershell
   python -m platformio run -d firmware -e coordinator_yolouno -e coordinator_yolouno_ota_next
   python scripts/package_ota.py firmware/.pio/build/coordinator_yolouno/firmware.bin 3.0.0 --output lab-evidence/yolouno-ota-3.0.0.json
   python scripts/package_ota.py firmware/.pio/build/coordinator_yolouno_ota_next/firmware.bin 3.0.1 --output lab-evidence/yolouno-ota-3.0.1.json
   ```
3. Open **OTA updates > Add package**. Create a **Firmware** package for **SmartHomeCoordinatorYoloOta**, title **smart-home-coordinator-yolouno**, version **3.0.1**, file `firmware/.pio/build/coordinator_yolouno_ota_next/firmware.bin`, with SHA-256. Verify checksum and length against the manifest. Assign it to the coordinator's direct-access device.
4. Join **SmartHome-Coordinator** and request the update at 192.168.4.1 using the private operator password. Wait for outstanding loads to finish before starting the OTA. The command prompts for the password.

   ```powershell
   curl.exe --user operator --header "X-Smart-Home: 1" --request POST http://192.168.4.1/ota
   ```
5. Record **DOWNLOADING**, **VERIFIED**, **UPDATING** and the new boot ID with **3.0.1**. With a peer temporarily offline, verify **WAITING_FOR_ROOMS**. Power it on, verify fresh heartbeats from both rooms and **UPDATED** with `current_fw_version=3.0.1`. Then verify fresh sensor values and a supervised ACK in each room. If the tenant report is blocked, restore connectivity and retry the authenticated POST.
6. On a supervised spare-board trial, interrupt Wi-Fi during download before slot activation. Verify the prior version after reboot and that room telemetry/ACKs recover on the configured channel. Check invalid metadata or checksum on a disposable tenant package, then repeat with the valid package. After successful update, assigning 3.0.0 must report a downgrade error without changing the boot ID. Reassign 3.0.1 and confirm **CURRENT** if already installed. Save OTA01/OTA02 evidence.

A transfer failure before activation leaves the current slot selected. The updater verifies the ESP-NOW channel after leaving the OTA network and reports `RADIO_RECOVERY_FAILED` if restoration fails. This Arduino bootloader build does not enable automatic rollback. Recover a failed or boot-looping image over USB with `python scripts/flash_all.py --role coordinator` and bring both peers and the tenant back to clear any persisted version mismatch.

The optional WROOM environments use title **smart-home-coordinator**, a 1,310,720-byte slot and `--chip esp32`. Keep their packages attached only to a WROOM profile. The image checker rejects a mismatched chip, title or embedded release even if a package checksum matches. Keep private firmware builds and deployment keys in the lab.

[ThingsBoard OTA](https://thingsboard.io/docs/user-guide/ota-updates/) · [Espressif S3 image format](https://docs.espressif.com/projects/esp-idf/en/v4.4.5/esp32s3/api-reference/system/app_image_format.html)
