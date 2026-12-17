#pragma once
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <esp_ota_ops.h>
#include <Update.h>
#include <WiFiClientSecure.h>
#include <mbedtls/sha256.h>
#include <atomic>
#include "ota_policy.h"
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
#ifndef SH_OTA_WIFI_SECURITY
#define SH_OTA_WIFI_SECURITY "protected"
#endif

namespace home {
class CoordinatorOta {
public:
    bool enabled() const {
        return strlen(SH_OTA_SSID) && strlen(SH_OTA_SSID) <= 32 && strlen(SH_OTA_TOKEN) &&
               otaWifiConfigurationValid(SH_OTA_WIFI_SECURITY, strlen(SH_OTA_WIFI_PASSWORD)) &&
               strlen(SH_OTA_NTP) &&
               strlen(SH_OTA_CA) && String(SH_OTA_ORIGIN).startsWith("https://");
    }

    bool start(bool pendingCommands, bool bothReady, bool checkOnly = false) {
        if (!otaStartAllowed(enabled(), busy(), pendingCommands, bothReady) || running.exchange(true)) return false;
        this->checkOnly = checkOnly;
        error = "";
        started = millis();
        finished = 0;
        if (pendingBoot && !checkOnly) attemptedConfirmation = true;
        if (xTaskCreate(worker, "coreiot-ota", 12288, this, 1, nullptr) != pdPASS) {
            setState("FAILED", 0, "Could not start OTA task");
            finished = millis();
            running = false;
            return false;
        }
        return true;
    }

    bool busy() const { return running.load(); }
    const char* status() const { return enabled() ? current.load() : "DISABLED"; }
    unsigned progress() const { return percent.load(); }
    bool maintenance() const { return busy() || (pendingBoot && !attemptedConfirmation); }

    void snapshot(JsonDocument& doc) const {
        doc["ota_configured"] = enabled();
        doc["ota_state"] = status();
        doc["ota_progress"] = progress();
        if (error.load()[0]) doc["ota_error"] = error.load();
        if (started.load()) doc["ota_started_uptime_ms"] = started.load();
        if (finished.load()) doc["ota_finished_uptime_ms"] = finished.load();
        const auto assigned = assignedTarget();
        if (assigned) {
            const uint64_t rank = assigned - 1;
            char version[19];
            snprintf(version, sizeof(version), "%u.%u.%u", unsigned(rank / 10000000000ULL % 100000),
                     unsigned(rank / 100000 % 100000), unsigned(rank % 100000));
            doc["ota_target"] = version;
        }
    }

    void confirmOnBoot() {
        if (!enabled()) return;
        Preferences prefs;
        if (!prefs.begin("smarthome-ota", true)) return;
        const String expected = prefs.getString("pending", "");
        pendingBoot = expected.length() != 0;
        if (pendingBoot) {
            setTarget(firmwareRank(expected.c_str()));
            current = "WAITING_FOR_ROOMS";
            bootDeadline = millis() + 45000;
        }
    }

    void observeRooms(bool pendingCommands, bool bothReady, uint32_t living, uint32_t bedroom) {
        livingSeen = living;
        bedroomSeen = bedroom;
        if (busy() || !pendingBoot || attemptedConfirmation) return;
        if (bothReady && !pendingCommands) {
            start(false, true);
        } else if (due(millis(), bootDeadline)) {
            attemptedConfirmation = true;
            setState("RADIO_RECOVERY_FAILED", 100, "Timed out waiting for both ESP-NOW rooms after reboot");
            finished = millis();
        }
    }

private:
    std::atomic<bool> running{false};
    std::atomic<bool> pendingBoot{false};
    bool attemptedConfirmation{false};
    bool checkOnly{false};
    uint32_t bootDeadline{0};
    std::atomic<uint32_t> livingSeen{0}, bedroomSeen{0}, started{0}, finished{0};
    mutable portMUX_TYPE targetLock = portMUX_INITIALIZER_UNLOCKED;
    uint64_t target{0};
    std::atomic<unsigned> percent{0};
    std::atomic<const char*> current{"IDLE"};
    std::atomic<const char*> error{""};
    static constexpr const char* title = SH_COORDINATOR_TITLE;

    uint64_t assignedTarget() const {
        portENTER_CRITICAL(&targetLock);
        const auto result = target;
        portEXIT_CRITICAL(&targetLock);
        return result;
    }

    void setTarget(uint64_t value) {
        portENTER_CRITICAL(&targetLock);
        target = value;
        portEXIT_CRITICAL(&targetLock);
    }

    static void worker(void* argument) {
        auto* ota = static_cast<CoordinatorOta*>(argument);
        const bool keepUplink = ota->run();
        if (!keepUplink && !ota->restoreChannel()) {
            const bool failedBeforeRecovery = ota->error.load()[0];
            ota->setState("RADIO_RECOVERY_FAILED", ota->progress(), failedBeforeRecovery ?
                          ota->error.load() : "ESP-NOW channel could not be restored");
        }
        ota->finished = millis();
        ota->running = false;
        vTaskDelete(nullptr);
    }

    bool channelMatches() const {
        uint8_t channel = 0;
        wifi_second_chan_t secondary = WIFI_SECOND_CHAN_NONE;
        return esp_wifi_get_channel(&channel, &secondary) == ESP_OK && channel == SH_CHANNEL;
    }

    bool restoreChannel() {
        WiFi.disconnect(false, false);
        for (int retry = 0; retry < 10; ++retry) {
            if (esp_wifi_set_channel(SH_CHANNEL, WIFI_SECOND_CHAN_NONE) == ESP_OK && channelMatches()) return true;
            vTaskDelay(pdMS_TO_TICKS(100));
        }
        return false;
    }

    String endpoint(const char* suffix) const {
        return String(SH_OTA_ORIGIN) + "/api/v1/" + SH_OTA_TOKEN + suffix;
    }

    void setState(const char* state, unsigned progress, const char* detail = "") {
        current = state;
        percent = progress;
        error = detail;
    }

    bool report(WiFiClientSecure& tls, const char* state, unsigned progress = 0, const char* detail = "") {
        if (strcmp(state, "UPDATED")) setState(state, progress, detail);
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
        payload["fw_error"] = detail;
        String body;
        serializeJson(payload, body);
        int code = http.POST(body);
        http.end();
        return code >= 200 && code < 300;
    }

    bool connect() {
        setState("CONNECTING", 0);
        WiFi.setAutoReconnect(false);
        uint8_t bssid[6]{};
        bool found = false;
        int bestSignal = -128;
        const bool open = !strcmp(SH_OTA_WIFI_SECURITY, "open");
        const int matches = WiFi.scanNetworks(false, true, false, 250, SH_CHANNEL, SH_OTA_SSID);
        for (int i = 0; i < matches; ++i) {
            if (WiFi.SSID(i) != SH_OTA_SSID || WiFi.channel(i) != SH_CHANNEL ||
                (WiFi.encryptionType(i) == WIFI_AUTH_OPEN) != open || WiFi.RSSI(i) <= bestSignal) continue;
            memcpy(bssid, WiFi.BSSID(i), sizeof(bssid));
            bestSignal = WiFi.RSSI(i);
            found = true;
        }
        WiFi.scanDelete();
        if (!found) {
            setState("NETWORK_UNAVAILABLE", 0, "No Wi-Fi AP matches the SSID, security mode and ESP-NOW channel");
            return false;
        }
        WiFi.begin(SH_OTA_SSID, open ? nullptr : SH_OTA_WIFI_PASSWORD, SH_CHANNEL, bssid);
        uint32_t limit = millis() + 10000;
        while (WiFi.status() != WL_CONNECTED && !due(millis(), limit)) vTaskDelay(pdMS_TO_TICKS(50));
        if (WiFi.status() != WL_CONNECTED || !channelMatches()) {
            setState("NETWORK_UNAVAILABLE", 0, "Could not join the matching Wi-Fi access point");
            return false;
        }
        configTime(0, 0, SH_OTA_NTP);
        limit = millis() + 10000;
        while (time(nullptr) < 1700000000 && !due(millis(), limit)) vTaskDelay(pdMS_TO_TICKS(100));
        if (time(nullptr) >= 1700000000) return true;
        setState("NETWORK_UNAVAILABLE", 0, "NTP time synchronization failed");
        return false;
    }

    bool readAssignment(WiFiClientSecure& tls, JsonDocument& metadata) {
        HTTPClient http;
        http.useHTTP10(true);
        if (!http.begin(tls, endpoint(
                "/attributes?sharedKeys=fw_title,fw_version,fw_size,fw_checksum,fw_checksum_algorithm"))) return false;
        http.setConnectTimeout(4000);
        http.setTimeout(4000);
        const int code = http.GET();
        const int expected = http.getSize();
        String payload;
        if (code != HTTP_CODE_OK || expected > 4096 || !payload.reserve(4096)) {
            http.end();
            return false;
        }
        WiFiClient* stream = http.getStreamPtr();
        const uint32_t deadline = millis() + 4000;
        while (stream && !due(millis(), deadline)) {
            char chunk[256];
            int available = stream->available();
            if (available <= 0) {
                if (!http.connected() || (expected >= 0 && payload.length() == unsigned(expected))) break;
                vTaskDelay(pdMS_TO_TICKS(10));
                continue;
            }
            const int count = stream->read(reinterpret_cast<uint8_t*>(chunk),
                                           std::min(sizeof(chunk), static_cast<size_t>(available)));
            if (count <= 0 || payload.length() + count > 4096 || !payload.concat(chunk, count)) {
                http.end();
                return false;
            }
            if (expected >= 0 && payload.length() >= unsigned(expected)) break;
        }
        const bool complete = expected >= 0 ? payload.length() == unsigned(expected) :
                              !http.connected() && stream && !stream->available();
        http.end();
        return complete && !deserializeJson(metadata, payload);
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
        if (!otaVerifiedTransfer(received, length, image.complete(), !strcasecmp(expected, actual))) {
            Update.abort();
            return false;
        }
        current = "VERIFIED";
        return true;
    }

    bool run() {
        if (pendingBoot && !channelMatches() && !restoreChannel()) {
            setState("RADIO_RECOVERY_FAILED", 100, "Could not restore ESP-NOW channel before boot confirmation");
            return false;
        }
        if (!connect()) return false;
        WiFiClientSecure tls;
        tls.setCACert(SH_OTA_CA);
        tls.setHandshakeTimeout(5);
        Preferences prefs;
        if (!checkOnly && !prefs.begin("smarthome-ota", false)) {
            setState("FAILED", 0, "OTA boot metadata unavailable");
            return false;
        }
        String previous = checkOnly ? String() : prefs.getString("pending", "");
        if (previous.length()) {
            if (previous != SH_FW_VERSION) {
                report(tls, "FAILED", 0, "Booted version differs from assigned package");
                if (prefs.remove("pending")) pendingBoot = false;
                return false;
            }
            setState("WAITING_FOR_ROOMS", 100);
            const uint32_t uplinkReady = millis();
            bool recovered = false;
            while (!due(millis(), uplinkReady + 15000) && channelMatches()) {
                const uint32_t now = millis();
                if (otaRoomRecovered(livingSeen, uplinkReady, now) && otaRoomRecovered(bedroomSeen, uplinkReady, now)) {
                    recovered = true;
                    break;
                }
                vTaskDelay(pdMS_TO_TICKS(50));
            }
            const bool channelReady = channelMatches();
            const char* outcome = otaBootOutcome(true, channelReady, recovered);
            if (strcmp(outcome, "UPDATED")) {
                report(tls, "RADIO_RECOVERY_FAILED", 100, "No fresh packets from both rooms on the OTA uplink channel");
                return false;
            }
            if (!report(tls, outcome, 100)) {
                setState("BOOT_REPORT_FAILED", 100, "CoreIOT did not acknowledge boot confirmation");
                return true;
            }
            const bool cleared = prefs.remove("pending");
            pendingBoot = !cleared;
            setState(outcome, 100, cleared ? "" : "CoreIOT confirmed. Local boot marker cleanup failed");
            // STA stays on the proven ESP-NOW channel. No post-success retune or reconnect.
            return true;
        }

        setTarget(0);
        setState("CHECKING", 0);
        JsonDocument metadata;
        if (!readAssignment(tls, metadata)) {
            setState("FAILED", 0, "Could not read OTA assignment. Check TLS, device token and endpoint");
            return false;
        }
        JsonObjectConst fw = metadata["shared"].as<JsonObjectConst>();
        const char* next = fw["fw_version"] | "";
        const char* checksum = fw["fw_checksum"] | "";
        size_t length = fw["fw_size"].is<size_t>() ? fw["fw_size"].as<size_t>() : 0;
        const esp_partition_t* slot = esp_ota_get_next_update_partition(nullptr);
        const auto assignment = otaAssignment(fw["fw_title"] | "", title, next, SH_FW_VERSION,
                                              fw["fw_checksum_algorithm"] | "", checksum, length,
                                              slot ? slot->size : 0);
        if (assignment == OtaAssignment::invalid || assignment == OtaAssignment::downgrade) {
            const char* detail = assignment == OtaAssignment::downgrade ?
                                 "Firmware downgrade denied" : "Missing or incompatible OTA metadata";
            if (checkOnly) setState("FAILED", 0, detail);
            else report(tls, "FAILED", 0, detail);
            return false;
        }
        setTarget(firmwareRank(next));
        if (checkOnly) {
            setState(assignment == OtaAssignment::upgrade ? "READY_FOR_OTA" : "CURRENT", 0);
            return false;
        }
        if (assignment == OtaAssignment::current) {
            report(tls, "CURRENT", 100);
            return false;
        }
        report(tls, "DOWNLOADING", 0);
        if (!download(tls, next, checksum, length)) {
            report(tls, "FAILED", 0, "Transfer, image target/version, size or SHA-256 check failed");
            return false;
        }
        report(tls, "VERIFIED", 100);
        if (!prefs.putString("pending", next) || !Update.end()) {
            prefs.remove("pending");
            Update.abort();
            report(tls, "FAILED", 100, "Could not activate verified image");
            return false;
        }
        report(tls, "UPDATING", 100);
        ESP.restart();
        return false;
    }
};
}
