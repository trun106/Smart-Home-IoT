#pragma once
#include <stdint.h>

#ifndef SH_LIVING_FAN_SINGLE_INPUT
#define SH_LIVING_FAN_SINGLE_INPUT 0
#endif
#ifndef SH_BEDROOM_FAN_SINGLE_INPUT
#define SH_BEDROOM_FAN_SINGLE_INPUT 0
#endif
#ifndef SH_LIVING_LED_NEOPIXEL
#define SH_LIVING_LED_NEOPIXEL 0
#endif
#ifndef SH_SINGLE_FAN_ACTIVE_HIGH
#define SH_SINGLE_FAN_ACTIVE_HIGH 1
#endif
#ifndef SH_LIVING_LED_ACTIVE_HIGH
#define SH_LIVING_LED_ACTIVE_HIGH 1
#endif
#ifndef SH_WHITE_LED_BRIGHTNESS
#define SH_WHITE_LED_BRIGHTNESS 25
#endif
#ifndef SH_COORDINATOR_STATUS_PIXEL
#define SH_COORDINATOR_STATUS_PIXEL 0
#endif

namespace home {
struct RoomHardware {
    int pir, light, fanS1, fanS2, led, rgb;
    uint8_t whitePixels, rgbPixels;
};

constexpr int i2cSda = 11;
constexpr int i2cScl = 12;
constexpr uint8_t dht20Address = 0x38;
constexpr int coordinatorStatusPin = 48;
constexpr uint32_t knownFlashMinimum = 4 * 1024 * 1024;
constexpr uint32_t pirWarmupMs = 60000;
constexpr RoomHardware livingHardware{5, 1, 7, SH_LIVING_FAN_SINGLE_INPUT ? -1 : 8,
                                     9, -1, SH_LIVING_LED_NEOPIXEL ? 4 : 0, 0};
constexpr RoomHardware bedroomHardware{5, -1, 7, SH_BEDROOM_FAN_SINGLE_INPUT ? -1 : 8,
                                      -1, 9, 0, 4};

constexpr bool roomPin(int pin) { return pin >= 1 && pin <= 21 && pin != 19 && pin != 20; }
constexpr bool uniquePins(uint32_t) { return true; }
template <typename... Pins>
constexpr bool uniquePins(uint32_t used, int pin, Pins... rest) {
    return pin == -1 ? uniquePins(used, rest...) :
        roomPin(pin) && !(used & (1UL << pin)) && uniquePins(used | (1UL << pin), rest...);
}
constexpr bool validPins(RoomHardware room) {
    return uniquePins(0, i2cSda, i2cScl, room.pir, room.light, room.fanS1, room.fanS2, room.led, room.rgb);
}
constexpr bool binaryOption(int value) { return value == 0 || value == 1; }

static_assert(validPins(livingHardware) && validPins(bedroomHardware), "Room GPIOs conflict or are unavailable");
static_assert(binaryOption(SH_LIVING_FAN_SINGLE_INPUT) && binaryOption(SH_BEDROOM_FAN_SINGLE_INPUT) &&
              binaryOption(SH_LIVING_LED_NEOPIXEL) && binaryOption(SH_SINGLE_FAN_ACTIVE_HIGH) &&
              binaryOption(SH_LIVING_LED_ACTIVE_HIGH) && binaryOption(SH_COORDINATOR_STATUS_PIXEL),
              "Hardware options must be 0 or 1");
static_assert(SH_WHITE_LED_BRIGHTNESS >= 1 && SH_WHITE_LED_BRIGHTNESS <= 100, "Use a white LED brightness of 1–100%");
}
