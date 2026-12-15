#include <Arduino.h>
#include <Adafruit_NeoPixel.h>
#include <esp_mac.h>
#include "../common/hardware_profile.h"
#include "../common/room_outputs.h"

namespace {
constexpr int fanS1 = home::yoloD7, fanS2 = home::yoloD8, light = home::yoloD9;
constexpr uint8_t pwmChannel = 0;
constexpr unsigned long trialMs = 3000;
Adafruit_NeoPixel pixels(4, light, NEO_GRB + NEO_KHZ800);
enum class Trial { idle, fan, pwm, rgb, led };
Trial trial = Trial::idle;
unsigned long started;
unsigned colorIndex;
char input[32];
size_t used;
bool overflow;

void lowOutput(int pin) {
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
}

void stopOutputs() {
    if (trial == Trial::pwm) {
        ledcWrite(pwmChannel, 0);
        ledcDetachPin(fanS1);
    }
    lowOutput(fanS2);
    lowOutput(fanS1);
    if (trial == Trial::rgb) home::applyPixels(pixels, 0, 20, false);
    lowOutput(light);
    trial = Trial::idle;
}

void info() {
    uint8_t mac[6]{};
    if (esp_read_mac(mac, ESP_MAC_WIFI_STA) == ESP_OK) {
        Serial.printf("Station MAC %02X:%02X:%02X:%02X:%02X:%02X\n",
                      mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    }
    Serial.printf("GPIO%d fan S1=%s; GPIO%d fan S2=LOW; GPIO%d light=%s. Logical commands only.\n",
                  fanS1, trial == Trial::pwm ? "75% PWM" : trial == Trial::fan ? "HIGH" : "LOW",
                  fanS2, light, trial == Trial::rgb ? "NeoPixel data" : trial == Trial::led ? "HIGH" : "LOW");
}

void command(const char* line) {
    if (!strcmp(line, "OFF")) {
        stopOutputs();
        Serial.println("OFF commanded on GPIO10, GPIO17 and GPIO18.");
        return;
    }
    if (!strcmp(line, "INFO")) {
        info();
        return;
    }
    if (!strcmp(line, "?")) {
        Serial.println("Yolo UNO actuator diagnostic 3.0.0-diag; connect only the module under test.");
        Serial.println("Commands: OFF, INFO, RUN FAN, RUN PWM, RUN RGB, RUN DIGITAL (active-high digital LED only).");
        Serial.println("Trials stop after 3 s. Type OFF to stop early.");
        return;
    }
    if (trial != Trial::idle) {
        Serial.println("Trial active. Wait or type OFF.");
        return;
    }
    if (!strcmp(line, "RUN FAN")) {
        Serial.println("GPIO10 HIGH, GPIO17 LOW for 3 s. Observe the fan.");
        digitalWrite(fanS1, HIGH);
        trial = Trial::fan;
    } else if (!strcmp(line, "RUN PWM")) {
        if (!ledcSetup(pwmChannel, 1000, 8)) {
            Serial.println("PWM setup failed. Outputs remain low.");
            return;
        }
        Serial.println("GPIO10 1 kHz, 75% PWM; GPIO17 LOW for 3 s. Observe the fan.");
        ledcWrite(pwmChannel, 0);
        ledcAttachPin(fanS1, pwmChannel);
        ledcWrite(pwmChannel, 192);
        trial = Trial::pwm;
    } else if (!strcmp(line, "RUN RGB")) {
        Serial.println("GPIO18 four WS2812 pixels at 20%. Observe all four change red, green, blue.");
        pixels.begin();
        colorIndex = 0;
        home::applyPixels(pixels, 0xFF0000, 20, true);
        trial = Trial::rgb;
    } else if (!strcmp(line, "RUN DIGITAL")) {
        Serial.println("GPIO18 HIGH for 3 s. Observe the active-high digital LED.");
        digitalWrite(light, HIGH);
        trial = Trial::led;
    } else {
        Serial.println("Unknown input. Type ? for the menu.");
        return;
    }
    started = millis();
}
}

void setup() {
    stopOutputs();
    Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT && ARDUINO_USB_MODE
    Serial.setTxTimeoutMs(5);
#endif
}

void loop() {
    const auto elapsed = millis() - started;
    if (trial != Trial::idle && elapsed >= trialMs) {
        stopOutputs();
        if (Serial) Serial.println("Trial complete. OFF commanded.");
    } else if (trial == Trial::rgb && elapsed / 1000 != colorIndex) {
        colorIndex = elapsed / 1000;
        home::applyPixels(pixels, colorIndex == 1 ? 0x00FF00 : 0x0000FF, 20, true);
    }
    for (unsigned budget = 0; budget < 32 && Serial.available(); ++budget) {
        const char c = Serial.read();
        if (c == '\r' || c == '\n') {
            if (used && !overflow) {
                input[used] = 0;
                command(input);
            }
            used = 0;
            overflow = false;
        } else if (used < sizeof(input) - 1 && !overflow) {
            input[used++] = c;
        } else {
            overflow = true;
        }
    }
    delay(1);
}
