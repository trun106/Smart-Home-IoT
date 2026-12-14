# CoreIOT OTA for the ESP32-WROOM coordinator

The coordinator can fetch a tenant-assigned package using the HTTPS Device API. It verifies the server certificate, package title, version, declared size and SHA-256 before changing the boot partition. OTA is opt-in. Room node firmware is deployed over USB.

1. Create a direct-access coordinator device with the **SmartHomeCoordinatorOta** profile. Copy `firmware/common/ota.example.h` to `firmware/common/ota.local.h`. Set the HTTPS origin, device access token, server trust anchor and a lab Wi-Fi network fixed to the same 2.4 GHz channel as ESP-NOW. Enable the coordinator's maintenance AP in `config.local.h`.
2. Use the default `SH_FW_VERSION` of `2.1.0`, build `coordinator_wroom` and USB-flash it. If you copied an older local configuration, update its version to `2.1.0` first. Confirm the version in its web status.
3. Build `coordinator_ota_next` with the same private hardware and OTA settings. This target overrides the release version to `2.1.1`. Choose **OTA updates > Add package**, type **Firmware**, title **smart-home-coordinator**, version **2.0.1**, profile **SmartHomeCoordinatorOta**, upload `firmware/.pio/build/coordinator_ota_next/firmware.bin`, and choose **SHA-256**. Open the coordinator device and assign the package.
   ```powershell
   pio run -d firmware -e coordinator_wroom -e coordinator_ota_next
   python scripts/package_ota.py firmware/.pio/build/coordinator_wroom/firmware.bin 2.1.0 --output lab-evidence/ota-2.1.0.json
   python scripts/package_ota.py firmware/.pio/build/coordinator_ota_next/firmware.bin 2.1.1 --output lab-evidence/ota-2.1.1.json
   ```
4. On the maintenance AP, POST to `http://192.168.4.1/ota` with Basic Auth user `operator` and header `X-Smart-Home: 1`. For example, `curl --user operator --header "X-Smart-Home: 1" --request POST http://192.168.4.1/ota` prompts for the web password.
5. Capture **DOWNLOADING**, **VERIFIED** and **UPDATING** telemetry. After reboot, capture `2.1.1` on the serial heartbeat or web status. The coordinator reports **UPDATED** with the booted version when it can reconnect. Reissue step 4 if network access was unavailable during boot. Confirm room telemetry has resumed.
6. On a spare lab unit, interrupt the Wi-Fi connection before verification or use a rejected checksum/package. Confirm that the prior slot remains active and repeat with a valid package. Keep the previous binary and USB recovery cable available. A boot-loop on the newly activated slot requires USB recovery under this Arduino build.

The firmware downloads an image with a bounded Content-Length over the tenant's authenticated channel. Signing/secure boot and bootloader rollback need release keys and a matching production bootloader configuration. Keep all build artifacts containing local credentials private.

[ThingsBoard OTA workflow](https://thingsboard.io/docs/user-guide/ota-updates/) · [HTTP Device API](https://thingsboard.io/docs/reference/http-api/)
