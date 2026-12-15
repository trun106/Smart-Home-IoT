#include <assert.h>
#include <utility>
#include <vector>
#include "../common/hardware_profile.h"
#include "../common/room_outputs.h"
#include "../common/dht20_sample.h"

using namespace home;
static_assert(i2cSda == 11 && i2cScl == 12 && dht20Address == 0x38, "DHT20 wiring");
static_assert(livingHardware.pir == 8 && livingHardware.light == 1 && livingHardware.led == 18 &&
              bedroomHardware.pir == 8 && bedroomHardware.light == -1 && bedroomHardware.rgb == 18,
              "Sensor and light wiring");
static_assert(livingHardware.fanS1 == 10 && bedroomHardware.fanS1 == 10 &&
              livingHardware.fanS2 == 17 && bedroomHardware.fanS2 == 17, "Two-input fan wiring");
static_assert(bedroomHardware.rgbPixels == 4 && coordinatorStatusPin == 48, "Separate pixel strips");
static_assert(!uniquePins(0, 9, 9) && !uniquePins(0, 19), "Reject repeated pins and native USB pins");

struct Pins {
    // -1 for output-enable, 0/1 for writes.
    std::vector<std::pair<int, int>> events;
    void write(int pin, bool high) { events.emplace_back(pin, high); }
    void output(int pin) { events.emplace_back(pin, -1); }
};

struct Pixels {
    uint16_t count;
    std::vector<std::pair<int, uint32_t>> writes;
    uint8_t brightness = 0;
    int shown = 0;
    explicit Pixels(uint16_t count) : count(count) {}
    uint16_t numPixels() const { return count; }
    void setBrightness(uint8_t value) { brightness = value; }
    void setPixelColor(uint16_t index, uint32_t color) { writes.emplace_back(index, color); }
    void show() { ++shown; }
};

void testFan(const RoomHardware& spec) {
    Pins io;
    const FanOutput fan(spec.fanS1, spec.fanS2, true);
    fan.begin(io);
    fan.apply(io, true);
    fan.apply(io, false);
    const std::vector<std::pair<int, int>> expected{
        {17, 0}, {17, -1}, {17, 0}, {10, 0}, {10, -1}, {10, 0},
        {17, 0}, {10, 1}, {17, 0}, {10, 0},
    };
    assert(io.events == expected);
}

void testLights() {
    Pins io;
    Pixels digital(0);
    bindInactive(io, 18, true);
    applyRoomLight(io, digital, 18, false, 25, true);
    applyRoomLight(io, digital, 18, false, 25, false);
    const std::vector<std::pair<int, int>> activeLow{{18, 1}, {18, -1}, {18, 1}, {18, 0}, {18, 1}};
    assert(io.events == activeLow);
    Pins unused;
    Pixels white(4), bedroom(4);
    applyRoomLight(unused, white, 18, true, 25, true);
    applyRoomLight(unused, white, 18, true, 25, false);
    applyPixels(bedroom, 0x0088FF, 30, true);
    applyPixels(bedroom, 0x0088FF, 30, false);
    applyPixels(bedroom, 0x0088FF, 30, true);
    assert(unused.events.empty() && white.shown == 2 && white.brightness == 63);
    assert(white.writes.size() == 8 && bedroom.writes.size() == 12);
    assert(bedroom.shown == 3 && bedroom.brightness == 76);
    for (int index = 0; index < 4; ++index) {
        assert(white.writes[index] == std::make_pair(index, uint32_t(0xFFFFFF)));
        assert(white.writes[index + 4] == std::make_pair(index, uint32_t(0)));
        assert(bedroom.writes[index] == std::make_pair(index, uint32_t(0x0088FF)));
        assert(bedroom.writes[index + 4] == std::make_pair(index, uint32_t(0)));
        assert(bedroom.writes[index + 8] == bedroom.writes[index]);
    }
}

void testClimateValidity() {
    uint8_t valid[7]{0x18, 0xC0, 0, 6, 0, 0, 226};
    int16_t temp;
    uint16_t humidity;
    assert(decodeDht20(valid, temp, humidity) && temp == 2500 && humidity == 7500);
    valid[0] = 0x98;
    assert(!decodeDht20(valid, temp, humidity));
    valid[0] = 0x00;
    assert(!decodeDht20(valid, temp, humidity));
    valid[0] = 0x18;
    valid[6] ^= 1;
    assert(!decodeDht20(valid, temp, humidity));
}

int main() {
    testFan(livingHardware);
    testFan(bedroomHardware);
    Pins io;
    const FanOutput single(10, -1, false);
    single.begin(io);
    single.apply(io, true);
    single.apply(io, false);
    const std::vector<std::pair<int, int>> activeLow{{10, 1}, {10, -1}, {10, 1}, {10, 0}, {10, 1}};
    assert(io.events == activeLow);
    testLights();
    testClimateValidity();
}
