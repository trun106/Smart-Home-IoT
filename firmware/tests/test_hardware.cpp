#include <assert.h>
#include <utility>
#include <vector>
#include "../common/hardware_profile.h"
#include "../common/room_outputs.h"
#include "../common/dht20_sample.h"
#include "../coordinator/ota_policy.h"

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

void testOtaPolicy() {
    constexpr char title[] = "smart-home-coordinator-yolouno";
    const char hash[] = "1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef";
    const size_t slot = 0x1e0000;
    assert(otaAssignment(title, title, "3.0.1", "3.0.0", "SHA256", hash, slot, slot) == OtaAssignment::upgrade);
    assert(otaAssignment(title, title, "3.0.0", "3.0.0", "SHA256", hash, slot, slot) == OtaAssignment::current);
    assert(otaAssignment(title, title, "2.9.9", "3.0.0", "SHA256", hash, slot, slot) == OtaAssignment::downgrade);
    assert(otaAssignment(title, title, "3..1", "3.0.0", "SHA256", hash, slot, slot) == OtaAssignment::invalid);
    assert(otaAssignment("other", title, "3.0.1", "3.0.0", "SHA256", hash, slot, slot) == OtaAssignment::invalid);
    assert(otaAssignment(title, title, "3.0.1", "3.0.0", "SHA256", "bad", slot, slot) == OtaAssignment::invalid);
    assert(otaAssignment(title, title, "3.0.1", "3.0.0", "SHA256", hash, slot + 1, slot) == OtaAssignment::invalid);
    assert(otaWifiConfigurationValid("open", 0));
    assert(!otaWifiConfigurationValid("open", 8));
    assert(otaWifiConfigurationValid("protected", 8));
    assert(otaWifiConfigurationValid("protected", 63));
    assert(!otaWifiConfigurationValid("protected", 0));
    assert(!otaWifiConfigurationValid("protected", 64));
    assert(!otaWifiConfigurationValid("auto", 0));
    assert(!otaVerifiedTransfer(slot - 1, slot, true, true));
    assert(!otaVerifiedTransfer(slot, slot, true, false));
    assert(!otaVerifiedTransfer(slot, slot, false, true));
    assert(otaVerifiedTransfer(slot, slot, true, true));
    assert(!otaStartAllowed(false, false, false, true));
    assert(!otaStartAllowed(true, true, false, true));
    assert(!otaStartAllowed(true, false, true, true));
    assert(!otaStartAllowed(true, false, false, false));
    assert(otaStartAllowed(true, false, false, true));
    assert(!otaRoomRecovered(40, 80, 100));
    assert(otaRoomRecovered(90, 80, 100));
    assert(!otaRoomRecovered(90, 80, 10100));
    assert(otaRoomRecovered(4, UINT32_MAX - 10, 7));
    assert(!strcmp(otaBootOutcome(false, true, true), "FAILED"));
    assert(!strcmp(otaBootOutcome(true, false, true), "RADIO_RECOVERY_FAILED"));
    assert(!strcmp(otaBootOutcome(true, true, false), "WAITING_FOR_ROOMS"));
    assert(!strcmp(otaBootOutcome(true, true, true), "UPDATED"));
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
    testOtaPolicy();
}
