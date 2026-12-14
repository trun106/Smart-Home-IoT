#pragma once
#include <Wire.h>
#include <Adafruit_NeoPixel.h>
#include "protocol.h"
#if __has_include("tiny_model.local.h")
#include "tiny_model.local.h"
#define SH_TINYML_ENABLED 1
#endif

namespace home {
constexpr uint16_t relativeHumidityCentiPercent(uint32_t raw) {
    return static_cast<uint16_t>((raw * 10000ULL) >> 20U);
}
static_assert(relativeHumidityCentiPercent(786432) == 7500, "DHT20 humidity conversion must preserve 75% RH");

class RoomNode {
public:
    RoomNode(uint8_t node, int fanPin, int ledPin, int pirPin, int lightPin, int rgbPin)
        : node(node), fanPin(fanPin), ledPin(ledPin), pirPin(pirPin), lightPin(lightPin),
          rgbPin(rgbPin), pixel(1, rgbPin, NEO_GRB + NEO_KHZ800) {}

    void begin() {
        Serial.begin(115200);
        Wire.begin(11, 12);
        Wire.setTimeOut(15);
        bind(fanPin, Output::fan, SH_FAN_ACTIVE_LEVEL);
        bind(ledPin, Output::led, SH_LED_ACTIVE_LEVEL);
        if (pirPin >= 0) pinMode(pirPin, INPUT);
        if (lightPin >= 0) pinMode(lightPin, INPUT);
        if (rgbPin >= 0) {
            pixel.begin();
            pixel.clear();
            pixel.show();
            state.configured |= Output::rgb;
        }
        state.node = node;
        state.boot = esp_random();
        snprintf(state.firmware, sizeof(state.firmware), "%s", SH_FW_VERSION);
        bool initialized = initRadio();
        Serial.printf("Station MAC %s, firmware %s\n", WiFi.macAddress().c_str(), SH_FW_VERSION);
        ready = initialized && configurePeer(mac, SH_COORDINATOR_MAC,
                                             node == 1 ? SH_LIVING_KEY : SH_BEDROOM_KEY);
        if (ready) publish(Kind::registration);
        climateNext = millis() + 100;
    }

    void tick() {
        const uint32_t now = millis();
        Message msg;
        if (ready) {
            for (int count = 0; count < 8 && xQueueReceive(queue, &msg, 0) == pdTRUE; ++count) {
                const auto& p = msg.packet;
                if (!memcmp(mac, msg.mac, 6) && p.protocol == version && p.kind == Kind::command &&
                    p.node == node && p.boot == state.boot && validId(p.id)) command(p);
            }
        }
        updateClimate(now);
        if (due(now, nextHeartbeat)) {
            nextHeartbeat = now + 2000;
            if (ready) publish(Kind::heartbeat);
        }
        if (due(now, nextTelemetry)) {
            nextTelemetry = now + 3000;
            if (pirPin >= 0) {
                state.sensors |= Sensor::motion;
                state.occupied = digitalRead(pirPin);
            }
            if (lightPin >= 0) {
                state.sensors |= Sensor::light;
                state.lightRaw = analogRead(lightPin);
            }
#if SH_TINYML_ENABLED
            state.mlAvailable = (state.sensors & Sensor::climate) != 0;
            if (state.mlAvailable) {
                const uint32_t started = micros();
                const float result = mlTemperature * (state.temperature / 100.0f) +
                                     mlHumidity * (state.humidity / 100.0f) + mlIntercept;
                state.mlClass = result >= 0.0f;
                state.mlMicros = micros() - started;
            }
#endif
            if (ready) publish(Kind::telemetry);
        }
    }

private:
    const uint8_t node;
    const int fanPin, ledPin, pirPin, lightPin, rgbPin;
    Adafruit_NeoPixel pixel;
    Packet state{};
    uint8_t mac[6]{};
    Packet cache[16]{};
    size_t cacheIndex{};
    uint32_t seq{}, nextTelemetry{}, nextHeartbeat{}, climateNext{};
    bool ready{}, conversion{};

    void bind(int pin, uint8_t flag, int active) {
        if (pin < 0) return;
        digitalWrite(pin, !active);
        pinMode(pin, OUTPUT);
        digitalWrite(pin, !active);
        state.configured |= flag;
    }

    void publish(Kind kind) {
        Packet packet = state;
        packet.kind = kind;
        packet.seq = ++seq;
        send(mac, packet);
    }

    void command(const Packet& packet) {
        for (const auto& old : cache) {
            if (old.id[0] && !memcmp(old.id, packet.id, sizeof(old.id))) {
                Packet reply = old;
                reply.seq = ++seq;
                send(mac, reply);
                return;
            }
        }
        const uint8_t flag = outputBit(packet.device);
        const bool accepted = (flag & state.configured) && validAction(packet);
        if (accepted) {
            const bool on = packet.action != Action::off;
            if (on) state.outputs |= flag;
            else state.outputs &= ~flag;
            if (packet.device == Device::fan) digitalWrite(fanPin, on ? SH_FAN_ACTIVE_LEVEL : !SH_FAN_ACTIVE_LEVEL);
            if (packet.device == Device::led) digitalWrite(ledPin, on ? SH_LED_ACTIVE_LEVEL : !SH_LED_ACTIVE_LEVEL);
            if (packet.device == Device::rgb) {
                if (packet.action == Action::color) {
                    state.color = packet.color;
                    state.brightness = packet.brightness;
                }
                pixel.setBrightness(static_cast<uint8_t>(state.brightness * 255 / 100));
                pixel.setPixelColor(0, on ? state.color : 0);
                pixel.show();
            }
        }
        Packet reply = state;
        reply.kind = Kind::ack;
        reply.seq = ++seq;
        reply.ok = accepted;
        reply.device = packet.device;
        memcpy(reply.id, packet.id, sizeof(reply.id));
        cache[cacheIndex++ % 16] = reply;
        send(mac, reply);
    }

    void updateClimate(uint32_t now) {
        if (!due(now, climateNext)) return;
        constexpr uint8_t address = 0x38;
        if (!conversion) {
            Wire.beginTransmission(address);
            const uint8_t trigger[]{0xAC, 0x33, 0};
            Wire.write(trigger, sizeof(trigger));
            conversion = Wire.endTransmission() == 0;
            if (!conversion) state.sensors &= ~Sensor::climate;
            climateNext = now + (conversion ? 85 : 3000);
            return;
        }
        conversion = false;
        climateNext = now + 2915;
        state.sensors &= ~Sensor::climate;
        if (Wire.requestFrom(address, static_cast<uint8_t>(7)) != 7) return;
        uint8_t bytes[7]{};
        for (auto& value : bytes) value = Wire.read();
        if ((bytes[0] & 0x80) || !(bytes[0] & 0x08)) return;
        uint8_t crc = 0xFF;
        for (size_t i = 0; i < 6; ++i) {
            crc ^= bytes[i];
            for (int bitIndex = 0; bitIndex < 8; ++bitIndex)
                crc = crc & 0x80 ? (crc << 1) ^ 0x31 : crc << 1;
        }
        if (crc != bytes[6]) return;
        uint32_t humidity = (uint32_t(bytes[1]) << 12) | (uint32_t(bytes[2]) << 4) | (bytes[3] >> 4);
        uint32_t temperature = (uint32_t(bytes[3] & 15) << 16) | (uint32_t(bytes[4]) << 8) | bytes[5];
        int32_t celsius = static_cast<int32_t>(temperature * 20000ULL / 1048576ULL) - 5000;
        if (celsius < -4000 || celsius > 8500) return;
        state.temperature = celsius;
        state.humidity = relativeHumidityCentiPercent(humidity);
        state.sensors |= Sensor::climate;
    }
};
}
