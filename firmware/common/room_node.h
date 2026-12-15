#pragma once
#include <Wire.h>
#include <Adafruit_NeoPixel.h>
#include "diagnostics.h"
#include "dht20.h"
#include "room_outputs.h"
#if __has_include("tiny_model.local.h")
#include "tiny_model.local.h"
#define SH_TINYML_ENABLED 1
#endif

namespace home {
struct ArduinoPins {
    void write(int pin, bool high) { digitalWrite(pin, high ? HIGH : LOW); }
    void output(int pin) { pinMode(pin, OUTPUT); }
};

class RoomNode {
public:
    RoomNode(uint8_t node, RoomHardware hardware)
        : node(node), hardware(hardware), fan(hardware.fanS1, hardware.fanS2, SH_SINGLE_FAN_ACTIVE_HIGH),
          white(hardware.whitePixels, hardware.led, NEO_GRB + NEO_KHZ800),
          rgb(hardware.rgbPixels, hardware.rgb, NEO_GRB + NEO_KHZ800) {}

    void begin() {
        Serial.begin(115200);
        fan.begin(pins);
        state.configured |= Output::fan;
        if (hardware.led >= 0) {
            if (hardware.whitePixels) {
                white.begin();
                applyPixels(white, 0xFFFFFF, SH_WHITE_LED_BRIGHTNESS, false);
            } else bindInactive(pins, hardware.led, !SH_LIVING_LED_ACTIVE_HIGH);
            state.configured |= Output::led;
        }
        if (hardware.rgbPixels) {
            rgb.begin();
            applyPixels(rgb, state.color, state.brightness, false);
            state.configured |= Output::rgb;
        }

        pinMode(hardware.pir, INPUT);
        pirReady = millis() + pirWarmupMs;
        if (hardware.light >= 0) {
            pinMode(hardware.light, INPUT);
            analogReadResolution(12);
        }
        climate.begin();
        board.begin();

        state.node = node;
        state.boot = esp_random();
        snprintf(state.firmware, sizeof(state.firmware), "%s", SH_FW_VERSION);
        ready = initRadio() && (node == 1 ? configurePeer(mac, SH_COORDINATOR_MAC, SH_LIVING_KEY)
                                          : configurePeer(mac, SH_COORDINATOR_MAC, SH_BEDROOM_KEY));
        if (ready) publish(Kind::registration);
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
        climate.tick(now, state);
        if (due(now, nextHeartbeat)) {
            nextHeartbeat = now + 2000;
            if (ready) publish(Kind::heartbeat);
            board.serialReport(nodeId(node), ready);
        }
        if (due(now, nextTelemetry)) {
            nextTelemetry = now + 3000;
            if (due(now, pirReady)) {
                state.sensors |= Sensor::motion;
                state.occupied = digitalRead(hardware.pir);
            }
            if (hardware.light >= 0) {
                const int raw = analogRead(hardware.light);
                if (raw >= 0 && raw <= 4095) {
                    state.sensors |= Sensor::light;
                    state.lightRaw = raw;
                } else state.sensors &= ~Sensor::light;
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
    const RoomHardware hardware;
    const FanOutput fan;
    ArduinoPins pins;
    Adafruit_NeoPixel white, rgb;
    BoardDiagnostic board;
    Dht20 climate;
    Packet state{};
    uint8_t mac[6]{};
    Packet cache[16]{};
    size_t cacheIndex{};
    uint32_t seq{}, nextTelemetry{}, nextHeartbeat{}, pirReady{};
    bool ready{};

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
            if (packet.device == Device::fan) fan.apply(pins, on);
            if (packet.device == Device::led)
                applyRoomLight(pins, white, hardware.led, SH_LIVING_LED_ACTIVE_HIGH, SH_WHITE_LED_BRIGHTNESS, on);
            if (packet.device == Device::rgb) {
                if (packet.action == Action::color) {
                    state.color = packet.color;
                    state.brightness = packet.brightness;
                }
                applyPixels(rgb, state.color, state.brightness, on);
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

};
}
