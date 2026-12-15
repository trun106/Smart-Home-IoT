#pragma once
#include <stdint.h>

namespace home {
constexpr uint16_t relativeHumidityCentiPercent(uint32_t raw) {
    return static_cast<uint16_t>((raw * 10000ULL) >> 20U);
}
static_assert(relativeHumidityCentiPercent(786432) == 7500, "DHT20 fixed-point humidity");

inline bool decodeDht20(const uint8_t (&bytes)[7], int16_t& temperature, uint16_t& humidity) {
    if ((bytes[0] & 0x80) || (bytes[0] & 0x18) != 0x18) return false;
    uint8_t crc = 0xFF;
    for (int i = 0; i < 6; ++i) {
        crc ^= bytes[i];
        for (int bit = 0; bit < 8; ++bit) crc = crc & 0x80 ? (crc << 1) ^ 0x31 : crc << 1;
    }
    if (crc != bytes[6]) return false;
    const uint32_t rawHumidity = (uint32_t(bytes[1]) << 12) | (uint32_t(bytes[2]) << 4) | (bytes[3] >> 4);
    const uint32_t rawTemperature = (uint32_t(bytes[3] & 15) << 16) | (uint32_t(bytes[4]) << 8) | bytes[5];
    const int32_t celsius = static_cast<int32_t>(rawTemperature * 20000ULL / 1048576ULL) - 5000;
    if (celsius < -4000 || celsius > 8500) return false;
    temperature = static_cast<int16_t>(celsius);
    humidity = relativeHumidityCentiPercent(rawHumidity);
    return true;
}
}
