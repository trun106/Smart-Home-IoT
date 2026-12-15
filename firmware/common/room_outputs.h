#pragma once
#include <stdint.h>

namespace home {
template <typename Pins>
void bindInactive(Pins& io, int pin, bool inactive) {
    io.write(pin, inactive);
    io.output(pin);
    io.write(pin, inactive);
}

class FanOutput {
public:
    constexpr FanOutput(int s1, int s2, bool active) : s1(s1), s2(s2), active(active) {}

    template <typename Pins>
    void begin(Pins& io) const {
        if (s2 >= 0) bindInactive(io, s2, false);
        bindInactive(io, s1, s2 >= 0 ? false : !active);
    }

    template <typename Pins>
    void apply(Pins& io, bool on) const {
        if (s2 >= 0) io.write(s2, false);
        io.write(s1, s2 >= 0 ? on : (on == active));
    }

private:
    const int s1, s2;
    const bool active;
};

template <typename Pixels>
void applyPixels(Pixels& pixels, uint32_t color, unsigned brightness, bool on) {
    pixels.setBrightness(static_cast<uint8_t>(brightness * 255 / 100));
    for (uint16_t index = 0; index < pixels.numPixels(); ++index) {
        pixels.setPixelColor(index, on ? color : 0);
    }
    pixels.show();
}

template <typename Pins, typename Pixels>
void applyRoomLight(Pins& io, Pixels& white, int led, bool active, unsigned brightness, bool on) {
    if (white.numPixels()) applyPixels(white, 0xFFFFFF, brightness, on);
    else io.write(led, on == active);
}
}
