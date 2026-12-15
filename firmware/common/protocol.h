#pragma once
#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

#if __has_include("config.local.h")
#include "config.local.h"
#else
#include "config.example.h"
#endif

#include "hardware_profile.h"

#ifndef SH_FW_VERSION
#define SH_FW_VERSION "3.0.0"
#endif

#ifdef SH_RELEASE_VERSION
#undef SH_FW_VERSION
#define SH_FW_VERSION SH_RELEASE_VERSION
#endif

namespace home {
static_assert(SH_CHANNEL >= 1 && SH_CHANNEL <= 11, "Choose a common 2.4 GHz channel from 1 to 11");
constexpr uint8_t version = 1;
enum class Kind : uint8_t { registration = 1, heartbeat, telemetry, command, ack };
enum class Device : uint8_t { fan = 1, led, rgb };
enum class Action : uint8_t { on = 1, off, color };
enum Sensor : uint8_t { climate = 1, motion = 2, light = 4 };
enum Output : uint8_t { fan = 1, led = 2, rgb = 4 };

struct __attribute__((packed)) Packet {
    uint8_t protocol = version;
    Kind kind{};
    uint8_t node{};
    uint32_t boot{};
    uint32_t seq{};
    char id[33]{};
    Device device{};
    Action action{};
    uint8_t ok{};
    uint8_t sensors{};
    int16_t temperature{};
    uint16_t humidity{};
    uint16_t lightRaw{};
    uint8_t occupied{};
    uint8_t mlAvailable{};
    uint8_t mlClass{};
    uint32_t mlMicros{};
    uint8_t configured{};
    uint8_t outputs{};
    uint32_t color{0xFFFFFF};
    uint8_t brightness{100};
    char firmware[20]{};
};
static_assert(sizeof(Packet) <= ESP_NOW_MAX_DATA_LEN, "ESP-NOW frame exceeds v1 limit");

struct Message {
    uint8_t mac[6];
    Packet packet;
};
static QueueHandle_t queue;
static volatile uint32_t dropped;

inline const char* room(uint8_t node) { return node == 1 ? "living_room" : "bedroom"; }
inline const char* nodeId(uint8_t node) { return node == 1 ? "node_living_room" : "node_bedroom"; }
inline const char* deviceName(Device device) {
    switch (device) {
        case Device::fan: return "fan";
        case Device::led: return "led";
        case Device::rgb: return "rgb_led";
    }
    return "";
}
inline Device parseDevice(const char* value) {
    for (Device device : {Device::fan, Device::led, Device::rgb}) {
        if (!strcmp(value, deviceName(device))) return device;
    }
    return Device{};
}
inline uint8_t outputBit(Device device) {
    return device == Device{} ? 0 : 1U << (static_cast<uint8_t>(device) - 1);
}
inline bool validId(const char* value) {
    if (strnlen(value, 33) != 32) return false;
    for (size_t i = 0; i < 32; ++i) if (!isxdigit(static_cast<unsigned char>(value[i]))) return false;
    return true;
}
inline Action parseAction(const char* value) {
    if (!strcmp(value, "on")) return Action::on;
    if (!strcmp(value, "off")) return Action::off;
    if (!strcmp(value, "color")) return Action::color;
    return Action{};
}
inline bool validAction(const Packet& p) {
    return (p.action == Action::on || p.action == Action::off ||
           (p.action == Action::color && p.device == Device::rgb &&
            p.brightness <= 100 && p.color <= 0xFFFFFF));
}

inline void receive(const uint8_t* mac, const uint8_t* data, int length) {
    if (length != sizeof(Packet)) return;
    Message message{};
    memcpy(message.mac, mac, 6);
    memcpy(&message.packet, data, sizeof(Packet));
    if (xQueueSend(queue, &message, 0) != pdTRUE) ++dropped;
}
inline bool initRadio() {
    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    if (sizeof(SH_PRIMARY_KEY) != ESP_NOW_KEY_LEN + 1 ||
        esp_wifi_set_channel(SH_CHANNEL, WIFI_SECOND_CHAN_NONE) != ESP_OK ||
        esp_now_init() != ESP_OK) return false;
    queue = xQueueCreate(12, sizeof(Message));
    return queue &&
        esp_now_set_pmk(reinterpret_cast<const uint8_t*>(SH_PRIMARY_KEY)) == ESP_OK &&
        esp_now_register_recv_cb(receive) == ESP_OK;
}
template <size_t Size>
inline bool configurePeer(uint8_t* mac, const char* address, const char (&key)[Size]) {
    unsigned int bytes[6]{};
    if (Size != ESP_NOW_KEY_LEN + 1 ||
        sscanf(address, "%2x:%2x:%2x:%2x:%2x:%2x", &bytes[0], &bytes[1], &bytes[2],
               &bytes[3], &bytes[4], &bytes[5]) != 6) return false;
    for (size_t i = 0; i < 6; ++i) mac[i] = bytes[i];
    if ((mac[0] & 1U) || !(mac[0] | mac[1] | mac[2] | mac[3] | mac[4] | mac[5])) return false;
    esp_now_peer_info_t peer{};
    memcpy(peer.peer_addr, mac, 6);
    memcpy(peer.lmk, key, ESP_NOW_KEY_LEN);
    peer.channel = SH_CHANNEL;
    peer.ifidx = WIFI_IF_STA;
    peer.encrypt = true;
    return esp_now_add_peer(&peer) == ESP_OK;
}
inline void send(const uint8_t* mac, const Packet& packet) {
    esp_now_send(mac, reinterpret_cast<const uint8_t*>(&packet), sizeof(packet));
}
inline bool due(uint32_t now, uint32_t time) { return static_cast<int32_t>(now - time) >= 0; }
}
