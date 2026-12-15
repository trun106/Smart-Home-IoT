#pragma once
#include <Wire.h>
#include "dht20_sample.h"
#include "protocol.h"

namespace home {
class Dht20 {
public:
    void begin() {
        Wire.begin(i2cSda, i2cScl);
        Wire.setTimeOut(15);
        next = millis() + 100;
    }

    void tick(uint32_t now, Packet& state) {
        if (!due(now, next)) return;
        if (!measuring) {
            triggered = now;
            if (ready() && send(0xAC, 0x33, 0)) {
                measuring = true;
                next = now + 85;
            } else {
                state.sensors &= ~Sensor::climate;
                next = now + 3000;
            }
            return;
        }

        if (Wire.requestFrom(dht20Address, static_cast<uint8_t>(7)) == 7) {
            uint8_t sample[7]{};
            for (auto& value : sample) value = Wire.read();
            if ((sample[0] & 0x80) && now - triggered < 150) {
                next = now + 10;
                return;
            }
            int16_t temperature;
            uint16_t humidity;
            if (decodeDht20(sample, temperature, humidity)) {
                state.temperature = temperature;
                state.humidity = humidity;
                state.sensors |= Sensor::climate;
                finish();
                return;
            }
        }
        state.sensors &= ~Sensor::climate;
        finish();
    }

private:
    bool measuring{};
    uint32_t triggered{}, next{}, recoverAfter{};

    void finish() {
        measuring = false;
        next = triggered + 3000;
    }

    bool send(uint8_t command, uint8_t first, uint8_t second) {
        Wire.beginTransmission(dht20Address);
        Wire.write(command);
        Wire.write(first);
        Wire.write(second);
        return Wire.endTransmission() == 0;
    }

    int status() {
        // 0x71 is the I2C read-address byte for device 0x38.
        if (Wire.requestFrom(dht20Address, static_cast<uint8_t>(1)) != 1) return -1;
        return Wire.read();
    }

    bool ready() {
        const int value = status();
        if (value < 0 || (value & 0x80)) return false;
        if ((value & 0x18) == 0x18) return true;
        if (!due(millis(), recoverAfter)) return false;
        recoverAfter = millis() + 10000;
        // Aosong startup recovery for registers 0x1B, 0x1C and 0x1E.
        for (uint8_t reg : {0x1B, 0x1C, 0x1E}) {
            if (!send(reg, 0, 0)) return false;
            delay(5);
            if (Wire.requestFrom(dht20Address, static_cast<uint8_t>(3)) != 3) return false;
            Wire.read();
            const uint8_t first = Wire.read();
            const uint8_t second = Wire.read();
            if (!send(0xB0 | reg, first, second)) return false;
            delay(5);
        }
        const int after = status();
        return after >= 0 && (after & 0x98) == 0x18;
    }
};
}
