#pragma once
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <esp_ota_ops.h>
#include <Update.h>
#include <WiFiClientSecure.h>
#include <mbedtls/sha256.h>
#include <atomic>
#include "ota_version.h"
#include "ota_image.h"

#if __has_include("../common/ota.local.h")
#include "../common/ota.local.h"
#elif !defined(SH_OTA_SSID)
#define SH_OTA_SSID ""
#define SH_OTA_WIFI_PASSWORD ""
#define SH_OTA_ORIGIN ""
#define SH_OTA_TOKEN ""
#define SH_OTA_CA ""
#define SH_OTA_NTP "pool.ntp.org"
#endif

namespace home {
class CoordinatorOta {
public:
    bool enabled() const {
        return strlen(SH_OTA_SSID) && strlen(SH_OTA_TOKEN) &&
               strlen(SH_OTA_CA) && String(SH_OTA_ORIGIN).startsWith("https://");
    }

    bool start() {
        if (!enabled() || running.exchange(true)) return false;
        if (xTaskCreate(worker, "coreiot-ota", 12288, this, 1, nullptr) != pdPASS) {
            running = false;
            return false;
        }
        return true;
    }

    bool busy() const { return running.load(); }
    const char* status() const { return current.load(); }
    unsigned progress() const { return percent.load(); }

    void confirmOnBoot() {
        if (!enabled()) return;
        Preferences prefs;
        if (!prefs.begin("smarthome-ota", true)) return;
        pendingBoot = prefs.isKey("pending");
        if (pendingBoot) current = "WAITING_FOR_ROOMS";
    }

    void observeRooms(bool bothReady) {
        if (busy()) return;
        roomHealth = bothReady;
        if (!pendingBoot || attemptedConfirmation || !bothReady) return;
        attemptedConfirmation = start();
    }

private:
    std::atomic<bool> running{false};
    std::atomic<bool> roomHealth{false};
    std::atomic<bool> pendingBoot{false};
    bool attemptedConfirmation{false};
    std::atomic<unsigned> percent{0};
    std::atomic<const char*> current{"IDLE"};
    static constexpr const char* title = SH_COORDINATOR_TITLE;

    static void worker(void* argument) {
        auto* ota = static_cast<CoordinatorOta*>(argument);
        ota->run();
        WiFi.disconnect(false, false);
        bool channelRestored = false;
        for (int retry = 0; retry < 10 && !channelRestored; ++retry) {
            uint8_t channel = 0;
            wifi_second_chan_t secondary = WIFI_SECOND_CHAN_NONE;
            channelRestored = esp_wifi_set_channel(SH_CHANNEL, WIFI_SECOND_CHAN_NONE) == ESP_OK &&
                              esp_wifi_get_channel(&channel, &secondary) == ESP_OK && channel == SH_CHANNEL;
            if (!channelRestored) vTaskDelay(pdMS_TO_TICKS(100));
        }
        if (!channelRestored) ota->current = "RADIO_RECOVERY_FAILED";
        ota->running = false;
        vTaskDelete(nullptr);
    }

    String endpoint(const char* suffix) const {
        return String(SH_OTA_ORIGIN) + "/api/v1/" + SH_OTA_TOKEN + suffix;
    }

    bool report(WiFiClientSecure& tls, const char* state, unsigned progress = 0, const char* error = nullptr) {
        current = state;
        percent = progress;
        HTTPClient http;
        if (!http.begin(tls, endpoint("/telemetry"))) return false;
        http.setConnectTimeout(2500);
        http.setTimeout(2500);
        http.addHeader("Content-Type", "application/json");
        JsonDocument payload;
        payload["fw_state"] = state;
        payload["fw_progress"] = progress;
        payload["current_fw_title"] = title;
        payload["current_fw_version"] = SH_FW_VERSION;
        if (error) payload["fw_error"] = error;
        String body;
        serializeJson(payload, body);
        int code = http.POST(body);
        http.end();
        return code >= 200 && code < 300;
    }

    bool connect() {
        current = "CONNECTING";
        percent = 0;
        WiFi.begin(SH_OTA_SSID, SH_OTA_WIFI_PASSWORD, SH_CHANNEL);
        uint32_t limit = millis() + 10000;
        while (WiFi.status() != WL_CONNECTED && !due(millis(), limit)) vTaskDelay(pdMS_TO_TICKS(50));
        if (WiFi.status() != WL_CONNECTED || WiFi.channel() != SH_CHANNEL) return false;
        configTime(0, 0, SH_OTA_NTP);
        limit = millis() + 10000;
        while (time(nullptr) < 1700000000 && !due(millis(), limit)) vTaskDelay(pdMS_TO_TICKS(100));
        return time(nullptr) >= 1700000000;
    }

    bool download(WiFiClientSecure& tls, const char* version, const char* expected, size_t length) {
        HTTPClient http;
        String url = endpoint("/firmware?title=") + title + "&version=" + version;
        if (!http.begin(tls, url)) return false;
        http.setConnectTimeout(4000);
        http.setTimeout(4000);
        if (http.GET() != HTTP_CODE_OK || http.getSize() != static_cast<int>(length) ||
            !Update.begin(length, U_FLASH)) {
            http.end();
            return false;
        }
        mbedtls_sha256_context digest;
        mbedtls_sha256_init(&digest);
        mbedtls_sha256_starts_ret(&digest, 0);
        uint8_t chunk[1024];
        size_t received = 0;
        OtaImageCheck image(version);
        uint32_t deadline = millis() + 90000;
        WiFiClient* stream = http.getStreamPtr();
        while (stream && received < length && !due(millis(), deadline)) {
            unsigned available = stream->available();
            if (!available) {
                if (!http.connected()) break;
                vTaskDelay(pdMS_TO_TICKS(10));
                continue;
            }
            const size_t maximum = std::min(sizeof(chunk), length - received);
            int count = stream->read(chunk, std::min(static_cast<size_t>(available), maximum));
            if (count <= 0 || !image.feed(chunk, count) || Update.write(chunk, count) != static_cast<size_t>(count)) break;
            mbedtls_sha256_update_ret(&digest, chunk, count);
            received += count;
            percent = static_cast<unsigned>((100ULL * received) / length);
        }
        uint8_t raw[32]{};
        mbedtls_sha256_finish_ret(&digest, raw);
        mbedtls_sha256_free(&digest);
        http.end();
        char actual[65]{};
        for (size_t i = 0; i < sizeof(raw); ++i) snprintf(actual + 2 * i, 3, "%02x", raw[i]);
        if (received != length || !image.complete() || strcasecmp(expected, actual)) {
            Update.abort();
            return false;
        }
        current = "VERIFIED";
        return true;
    }

    void run() {
        const bool healthBeforeUplink = roomHealth.load();
        if (pendingBoot && !healthBeforeUplink) {
            current = "WAITING_FOR_ROOMS";
            return;
        }
        if (!connect()) {
            current = "NETWORK_UNAVAILABLE";
            return;
        }
        WiFiClientSecure tls;
        tls.setCACert(SH_OTA_CA);
        tls.setHandshakeTimeout(5);
        Preferences prefs;
        if (!prefs.begin("smarthome-ota", false)) {
            current = "METADATA_UNAVAILABLE";
            return;
        }
        String previous = prefs.getString("pending", "");
        if (previous.length()) {
            bool reported = previous == SH_FW_VERSION ? report(tls, "UPDATED", 100) :
                report(tls, "FAILED", 0, "Booted version differs from assigned package");
            if (reported && prefs.remove("pending")) pendingBoot = false;
            if (!reported) current = "BOOT_REPORT_FAILED";
            return;
        }

        HTTPClient http;
        if (!http.begin(tls, endpoint(
                "/attributes?sharedKeys=fw_title,fw_version,fw_size,fw_checksum,fw_checksum_algorithm"
            ))) return;
        http.setConnectTimeout(4000);
        http.setTimeout(4000);
        JsonDocument metadata;
        bool parsed = http.GET() == HTTP_CODE_OK && http.getSize() >= 0 && http.getSize() <= 4096 &&
                      !deserializeJson(metadata, http.getString());
        http.end();
        JsonObjectConst fw = metadata["shared"].as<JsonObjectConst>();
        const char* next = fw["fw_version"] | "";
        const char* checksum = fw["fw_checksum"] | "";
        size_t length = fw["fw_size"] | 0;
        const esp_partition_t* slot = esp_ota_get_next_update_partition(nullptr);
        if (!parsed || strcmp(fw["fw_title"] | "", title) || !strlen(next) || strlen(next) > 18 ||
            strspn(next, "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-") != strlen(next) ||
            strcmp(fw["fw_checksum_algorithm"] | "", "SHA256") || strlen(checksum) != 64 ||
            strspn(checksum, "abcdefABCDEF0123456789") != 64 || length == 0 || !slot || length > slot->size) {
            report(tls, "FAILED", 0, "Missing or incompatible OTA metadata");
            return;
        }
        const auto candidate = firmwareRank(next);
        const auto installed = firmwareRank(SH_FW_VERSION);
        if (!candidate || !installed || candidate < installed) {
            report(tls, "FAILED", 0, "Invalid release version or downgrade denied");
            return;
        }
        if (candidate == installed) {
            report(tls, "CURRENT", 100);
            return;
        }
        report(tls, "DOWNLOADING", 0);
        if (!download(tls, next, checksum, length)) {
            report(tls, "FAILED", 0, "Transfer, image target/version, size or SHA-256 check failed");
            return;
        }
        report(tls, "VERIFIED", 100);
        if (!prefs.putString("pending", next) || !Update.end()) {
            prefs.remove("pending");
            Update.abort();
            report(tls, "FAILED", 100, "Could not activate verified image");
            return;
        }
        report(tls, "UPDATING", 100);
        ESP.restart();
    }
};
}
