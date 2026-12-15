#pragma once

#include <ArduinoJson.h>
#include <esp_flash.h>
#include <esp_mac.h>
#include "protocol.h"

namespace home {
struct BoardDiagnostic {
    char mac[18]{};
    uint32_t flashBytes{};

    void begin() {
        uint8_t address[6]{};
        if (esp_read_mac(address, ESP_MAC_WIFI_STA) == ESP_OK) {
            snprintf(mac, sizeof(mac), "%02X:%02X:%02X:%02X:%02X:%02X",
                     address[0], address[1], address[2], address[3], address[4], address[5]);
        }
        if (esp_flash_get_physical_size(nullptr, &flashBytes) != ESP_OK) flashBytes = 0;
    }

    void serialReport(const char* role, bool encryptedPeers = false) const {
        if (!Serial) return;
        JsonDocument doc;
        doc["v"] = version;
        doc["type"] = "diagnostic";
        doc["role"] = role;
        doc["firmware"] = SH_FW_VERSION;
        doc["station_mac"] = mac;
        doc["chip"] = ESP.getChipModel();
        doc["chip_revision"] = ESP.getChipRevision();
        doc["flash_bytes"] = flashBytes;
        doc["psram_bytes_available"] = ESP.getPsramSize();
#if ARDUINO_USB_CDC_ON_BOOT
        doc["native_usb_cdc"] = true;
#else
        doc["native_usb_cdc"] = false;
#endif
        doc["encrypted_peers"] = encryptedPeers;
        serializeJson(doc, Serial);
        Serial.println();
    }
};
}
