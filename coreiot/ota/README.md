# CoreIOT OTA for the ESP32-WROOM coordinator

The coordinator can fetch a tenant-assigned package using the HTTPS Device API. It verifies the server certificate, package title, version, declared size and SHA-256 before changing the boot partition. OTA is opt-in. Room node firmware is deployed over USB.

1. Create a direct-access coordinator device with the **SmartHomeCoordinatorOta** profile. Copy `firmware/common/ota.example.h` to `firmware/common/ota.local.h`. Set the HTTPS origin, device access token, server trust anchor and a lab Wi-Fi network fixed to the same 2.4 GHz channel as ESP-NOW. Enable the coordinator's maintenance AP in `config.local.h`.
2. Use the default `SH_FW_VERSION` of `2.1.0`, build `coordinator_wroom` and USB-flash it. If you copied an older local configuration, update its version to `2.1.0` first. Confirm the version in its web status.
3. Build `coordinator_ota_next` with the same private hardware and OTA settings. This target overrides the release version to `2.1.1`. Choose **OTA updates > Add package**, type **Firmware**, title **smart-home-coordinator**, version **2.1.1**, profile **SmartHomeCoordinatorOta**, upload `firmware/.pio/build/coordinator_ota_next/firmware.bin`, and choose **SHA-256**. Open the coordinator device and assign the package.
   ```powershell
   pio run -d firmware -e coordinator_wroom -e coordinator_ota_next
   python scripts/package_ota.py firmware/.pio/build/coordinator_wroom/firmware.bin 2.1.0 --output lab-evidence/ota-2.1.0.json
   python scripts/package_ota.py firmware/.pio/build/coordinator_ota_next/firmware.bin 2.1.1 --output lab-evidence/ota-2.1.1.json
   ```
4. On the maintenance AP, POST to `http://192.168.4.1/ota` with Basic Auth user `operator` and header `X-Smart-Home: 1`. For example, `curl --user operator --header "X-Smart-Home: 1" --request POST http://192.168.4.1/ota` prompts for the web password.
5. Capture serial state and OTA telemetry through **DOWNLOADING**, **VERIFIED**, and **UPDATING**. After reboot, confirm the boot ID changed and serial and web report **2.1.1**. With one room powered off, confirm the coordinator stays at **WAITING_FOR_ROOMS**. Power that node on. Confirm both peers report fresh heartbeats, then look for **UPDATED** on the tenant with `current_fw_version=2.1.1`. Verify room readings and run one supervised command per room. Save the ACK IDs.
6. Before the successful upgrade on a spare unit, interrupt Wi-Fi during **DOWNLOADING**, before activation. Repeat with invalid checksum metadata on a disposable OTA device if the tenant permits. Confirm **FAILED** or **NETWORK_UNAVAILABLE** and that firmware stays on **2.1.0** after reboot. Confirm room telemetry and a supervised ACK after channel restoration. Restore the valid package and retry. After booting **2.1.1**, temporarily assign **2.1.0** and confirm **FAILED** with the downgrade error and the same boot ID. Restore the intended assignment.
7. Prevent tenant access after boot while leaving both peers online to exercise the retained pending record. Restore connectivity and retry confirmation with the authenticated OTA POST. A failed report retains pending state. Reposting the installed package after confirmation reports **CURRENT**.

An interruption before boot-slot selection keeps the old slot selected. Application confirmation after activation requires two fresh peers and a successful tenant report. Automatic bootloader rollback is disabled in this Arduino build. If a reboot and verified Wi-Fi settings do not recover the radio, or the new image boot-loops, recover by USB with `python -m platformio run -d firmware -e coordinator_wroom -t upload --upload-port $Coordinator`. USB restore may leave the pending record in NVS. Boot with both peers and tenant access to deliver and clear the version mismatch report, then repeat the update from the known working release.

The firmware downloads an image with a bounded Content-Length over the tenant's authenticated channel. Signing/secure boot and bootloader rollback need release keys and a matching production bootloader configuration. Keep all build artifacts containing local credentials private.

[ThingsBoard OTA workflow](https://thingsboard.io/docs/user-guide/ota-updates/) · [HTTP Device API](https://thingsboard.io/docs/reference/http-api/)
