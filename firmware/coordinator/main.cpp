#include <ArduinoJson.h>
#include <WebServer.h>
#include "../common/protocol.h"
#include "ota.h"
#include "../common/diagnostics.h"
#if SH_COORDINATOR_STATUS_PIXEL && CONFIG_IDF_TARGET_ESP32S3
#include <Adafruit_NeoPixel.h>
#endif

using namespace home;

struct Peer {
    uint8_t mac[6]{};
    bool configured{}, online{};
    uint32_t seen{}, missed{};
    Packet latest{};
};
struct Command {
    Packet packet{};
    uint32_t next{}, completed{};
    uint8_t attempts{};
    bool active{}, web{};
    const char* error{};
    Packet reply{};
};

Peer peers[2];
Command commands[32];
WebServer server(80);
CoordinatorOta ota;
BoardDiagnostic board;
bool radioReady;
#if SH_COORDINATOR_STATUS_PIXEL && CONFIG_IDF_TARGET_ESP32S3
Adafruit_NeoPixel statusPixel(1, coordinatorStatusPin, NEO_GRB + NEO_KHZ800);
uint32_t lastStatusColor = 0xFFFF00;
#endif
bool webReady;
uint32_t nextHeartbeat, coordinatorBoot;
char serialLine[700];
size_t lineLength;
bool overflow;

void jsonLine(const JsonDocument& doc) {
    if (!Serial) return;
    serializeJson(doc, Serial);
    Serial.println();
}

void envelope(JsonDocument& doc, const char* type, uint8_t node) {
    doc["v"] = version;
    doc["type"] = type;
    doc["room"] = room(node);
    doc["node_id"] = nodeId(node);
}

void outputValue(JsonVariant value, const Packet& p, Device device) {
    bool on = p.outputs & outputBit(device);
    if (device != Device::rgb) {
        value.set(on);
        return;
    }
    char color[8];
    snprintf(color, sizeof(color), "#%06lX", static_cast<unsigned long>(p.color & 0xFFFFFF));
    value["on"] = on;
    value["color"] = color;
    value["brightness"] = p.brightness;
}

void snapshot(JsonDocument& doc, const Peer& peer) {
    const Packet& p = peer.latest;
    doc["online"] = peer.online;
    doc["seq"] = p.seq;
    doc["boot"] = p.boot;
    doc["rx_missed"] = peer.missed;
    if (p.sensors & Sensor::climate) {
        doc["temperature"] = p.temperature / 100.0;
        doc["humidity"] = p.humidity / 100.0;
    }
    if (p.sensors & Sensor::motion) doc["motion"] = bool(p.occupied);
    if (p.sensors & Sensor::light) doc["light"] = p.lightRaw;
    doc["firmware"] = p.firmware;
    if (p.mlAvailable) {
        doc["ml_class"] = p.mlClass;
        doc["ml_inference_us"] = p.mlMicros;
    }
    auto devices = doc["devices"].to<JsonObject>();
    for (Device device : {Device::fan, Device::led, Device::rgb}) {
        if (!(p.configured & outputBit(device))) continue;
        const char* name = deviceName(device);
        devices[name] = nullptr;
        outputValue(devices[name], p, device);
    }
}

void response(JsonDocument& doc, const Command& command) {
    const auto& p = command.packet;
    envelope(doc, command.error ? "error" : "ack", p.node);
    doc["command_id"] = p.id;
    if (p.boot) doc["node_boot"] = p.boot;
    doc["device"] = deviceName(p.device);
    doc["ok"] = !command.error && bool(command.reply.ok);
    if (command.web) doc["origin"] = "embedded_web";
    if (command.error) doc["error"] = command.error;
    else if (command.reply.ok) {
        doc["state"] = nullptr;
        outputValue(doc["state"], command.reply, p.device);
    } else doc["error"] = "node_rejected";
}

void complete(Command& command, const char* error, const Packet& reply = {}) {
    command.active = false;
    command.completed = millis();
    command.error = error;
    command.reply = reply;
    JsonDocument doc;
    response(doc, command);
    jsonLine(doc);
}

Command* lookup(const char* id) {
    for (auto& command : commands) {
        if (!strcmp(command.packet.id, id)) return &command;
    }
    return nullptr;
}

bool commandsPending() {
    for (const auto& command : commands) {
        if (command.active) return true;
    }
    return false;
}

const char* queueCommand(Packet& packet, bool web) {
    if (ota.maintenance()) return "ota_in_progress";
    Peer& peer = peers[packet.node - 1];
    if (!peer.online) return "node_offline";
    if (packet.device == Device{} || !(peer.latest.configured & outputBit(packet.device)) || !validAction(packet))
        return "unsupported_output";
    Command* slot = nullptr;
    for (auto& command : commands) {
        if (command.active && command.packet.node == packet.node && command.packet.device == packet.device)
            return "output_busy";
        if (!command.active && (!command.packet.id[0] || millis() - command.completed > 3000)) slot = &command;
    }
    if (!slot) return "queue_full";
    packet.boot = peer.latest.boot;
    *slot = Command{};
    slot->packet = packet;
    slot->active = true;
    slot->next = millis();
    slot->web = web;
    return nullptr;
}

void failPacket(const Packet& packet, const char* error) {
    Command command{};
    command.packet = packet;
    command.error = error;
    JsonDocument responseDoc;
    response(responseDoc, command);
    jsonLine(responseDoc);
}

void handleSerial() {
    JsonDocument doc;
    if (deserializeJson(doc, serialLine)) return;
    if (doc["v"].as<unsigned>() != version || strcmp(doc["type"] | "", "command")) return;
    Packet p{};
    p.kind = Kind::command;
    const char* id = doc["command_id"] | "";
    const char* roomName = doc["room"] | "";
    p.node = !strcmp(roomName, room(1)) ? 1 : !strcmp(roomName, room(2)) ? 2 : 0;
    if (!p.node || strcmp(doc["node_id"] | "", nodeId(p.node)) || !validId(id)) return;
    memcpy(p.id, id, sizeof(p.id));
    if (Command* old = lookup(id)) {
        if (!old->active) {
            JsonDocument previous;
            response(previous, *old);
            jsonLine(previous);
        }
        return;
    }
    p.device = parseDevice(doc["device"] | "");
    p.action = parseAction(doc["action"] | "");
    if (p.action == Action::color) {
        const char* color = doc["params"]["color"] | "";
        if (strlen(color) != 7 || color[0] != '#' || strspn(color + 1, "0123456789ABCDEFabcdef") != 6) {
            failPacket(p, "invalid_color");
            return;
        }
        p.color = strtoul(color + 1, nullptr, 16);
        int level = doc["params"]["brightness"] | int(peers[p.node - 1].latest.brightness);
        if (level < 0 || level > 100) {
            failPacket(p, "invalid_brightness");
            return;
        }
        p.brightness = level;
    }
    if (const char* error = queueCommand(p, false)) failPacket(p, error);
}

void handleRadio() {
    if (!queue) return;
    Message message;
    for (int count = 0; count < 8 && xQueueReceive(queue, &message, 0) == pdTRUE; ++count) {
        Packet& p = message.packet;
        if (p.protocol != version || p.node < 1 || p.node > 2) continue;
        Peer& peer = peers[p.node - 1];
        if (!peer.configured || memcmp(message.mac, peer.mac, 6)) continue;
        if (p.kind != Kind::registration && p.kind != Kind::heartbeat &&
            p.kind != Kind::telemetry && p.kind != Kind::ack) continue;
        if (p.boot == peer.latest.boot && peer.online) {
            const int32_t step = p.seq - peer.latest.seq;
            if (step <= 0) continue;
            peer.missed += step - 1;
        } else if (p.kind == Kind::ack) {
            continue;
        }
        peer.seen = millis();
        peer.online = true;
        if (p.kind == Kind::ack) {
            if (!validId(p.id)) continue;
            Command* c = lookup(p.id);
            if (!c || !c->active || c->packet.node != p.node ||
                c->packet.boot != p.boot || c->packet.device != p.device) continue;
            peer.latest.seq = p.seq;
            if (p.ok) {
                uint8_t mask = outputBit(p.device);
                peer.latest.outputs = (peer.latest.outputs & ~mask) | (p.outputs & mask);
                if (p.device == Device::rgb) {
                    peer.latest.color = p.color;
                    peer.latest.brightness = p.brightness;
                }
            }
            complete(*c, nullptr, p);
            continue;
        }
        p.firmware[sizeof(p.firmware) - 1] = 0;
        peer.latest = p;
        JsonDocument doc;
        const char* type = p.kind == Kind::registration ? "registration" :
                           p.kind == Kind::heartbeat ? "heartbeat" : "telemetry";
        envelope(doc, type, p.node);
        snapshot(doc, peer);
        jsonLine(doc);
    }
}

void maintain(uint32_t now) {
    for (uint8_t node = 1; node <= 2; ++node) {
        Peer& peer = peers[node - 1];
        if (peer.online && now - peer.seen >= 10000) {
            peer.online = false;
            JsonDocument doc;
            envelope(doc, "offline", node);
            jsonLine(doc);
        }
    }
    for (auto& c : commands) {
        if (!c.active || !due(now, c.next)) continue;
        Peer& peer = peers[c.packet.node - 1];
        if (!peer.online || c.packet.boot != peer.latest.boot) complete(c, "node_offline");
        else if (c.attempts == 3) complete(c, "node_ack_timeout");
        else {
            send(peer.mac, c.packet);
            ++c.attempts;
            c.next = now + 110;
        }
    }
    static const char* lastOtaState = "";
    if (due(now, nextHeartbeat) || strcmp(lastOtaState, ota.status())) {
        nextHeartbeat = now + 3000;
        JsonDocument doc;
        doc["v"] = version;
        doc["type"] = "heartbeat";
        doc["node_id"] = "coordinator";
        doc["boot"] = coordinatorBoot;
        doc["firmware"] = SH_FW_VERSION;
        doc["ota_release"] = coordinatorRelease;
        doc["channel"] = SH_CHANNEL;
        doc["rx_drop"] = dropped;
        ota.snapshot(doc);
        lastOtaState = ota.status();
        auto roomStatus = doc["ota_rooms"].to<JsonObject>();
        for (uint8_t node = 1; node <= 2; ++node) roomStatus[room(node)] = peers[node - 1].online;
        jsonLine(doc);
        board.serialReport("coordinator", peers[0].configured && peers[1].configured);
    }
}

const char webPage[] PROGMEM = R"html(
<!doctype html><html lang="en"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Smart Home Coordinator</title>
<style>body{max-width:48rem;margin:2rem auto;padding:0 1rem;font:16px system-ui;color:#243333}
button{margin:.3rem;padding:.65rem} pre{white-space:pre-wrap;background:#eef5f2;padding:1rem}</style>
<h1>Smart Home Coordinator</h1><p id="result" role="status"></p>
<section><h2>Firmware maintenance</h2><button id="ota-check" disabled>Verify OTA readiness</button>
<button id="ota" disabled>Check and install assigned firmware</button></section>
<section id="controls"></section><pre id="status"></pre>
<script>
const result = document.getElementById('result');
const ota = document.getElementById('ota');
const otaCheck = document.getElementById('ota-check');
otaCheck.onclick = async () => {
  otaCheck.disabled = ota.disabled = true;
  try {
    const response = await fetch('/ota/check', {method:'POST', headers:{'X-Smart-Home':'1'}});
    result.textContent = await response.text();
  } catch(error) { result.textContent = error.message; }
};
ota.onclick = async () => {
  if (!confirm('Start OTA maintenance now? Install the assigned firmware and reboot if a newer release is available.')) return;
  ota.disabled = true;
  try {
    const response = await fetch('/ota?confirm=install', {method:'POST', headers:{'X-Smart-Home':'1'}});
    result.textContent = await response.text();
  } catch(error) { result.textContent = error.message; }
};
for (const [room, label, devices] of [[1,'Living room',['fan','led']], [2,'Bedroom',['fan','rgb_led']]]) {
  const group = document.createElement('fieldset');
  const title = document.createElement('legend'); title.textContent = label; group.append(title);
  for (const device of devices) for (const action of ['on','off']) {
    const button = document.createElement('button'); button.textContent = device + ' ' + action;
    button.onclick = async () => {
      button.disabled = true;
      try {
        const res = await fetch('/control?room='+room+'&device='+device+'&action='+action,
          {method:'POST',headers:{'X-Smart-Home':'1'}});
        if (!res.ok) throw new Error(await res.text());
        const {command_id} = await res.json();
        for (let attempt=0; attempt<10; attempt++) {
          await new Promise(resolve=>setTimeout(resolve,150));
          const status = await fetch('/result?id='+command_id);
          if(status.status===202) continue;
          if(!status.ok) throw new Error('Result unavailable');
          const reply = await status.json();
          if(!reply.ok) throw new Error(reply.error);
          result.textContent='Firmware confirmed '+reply.device; return;
        }
        throw new Error('Confirmation timed out');
      } catch(error) { result.textContent=error.message; }
      finally { button.disabled=false; }
    };
    group.append(button);
  }
  document.getElementById('controls').append(group);
}
async function refresh() {
  try {
    const response=await fetch('/status');
    if(response.ok) {
      const status = await response.json();
      document.getElementById('status').textContent=JSON.stringify(status,null,2);
      otaCheck.disabled = ota.disabled = !status.ota_can_start;
    }
  } finally { setTimeout(refresh,2000); }
}
refresh();
</script></html>)html";

bool auth() {
    if (server.client().localIP() != WiFi.softAPIP()) {
        server.send(403, "text/plain", "Maintenance access requires the coordinator AP");
        return false;
    }
    if (server.authenticate("operator", SH_WEB_PASSWORD)) return true;
    server.requestAuthentication();
    return false;
}

void sendJson(const JsonDocument& doc, int code = 200) {
    String body;
    serializeJson(doc, body);
    server.sendHeader("Cache-Control", "no-store");
    server.send(code, "application/json", body);
}

void startWeb() {
    if (strlen(SH_AP_PASSWORD) < 12 || strlen(SH_WEB_PASSWORD) < 12 ||
        !WiFi.softAP("SmartHome-Coordinator", SH_AP_PASSWORD, SH_CHANNEL, false, 2)) return;
    const char* headers[]{"X-Smart-Home"};
    server.collectHeaders(headers, 1);
    server.on("/", HTTP_GET, [] {
        if (auth()) server.send_P(200, "text/html; charset=utf-8", webPage);
    });
    server.on("/status", HTTP_GET, [] {
        if (!auth()) return;
        JsonDocument doc;
        doc["firmware"] = SH_FW_VERSION;
        doc["boot"] = coordinatorBoot;
        doc["ota_release"] = coordinatorRelease;
        ota.snapshot(doc);
        doc["ota_can_start"] = otaStartAllowed(ota.enabled(), ota.busy(), commandsPending(),
                                              peers[0].online && peers[1].online);
        doc["channel"] = SH_CHANNEL;
        doc["rx_drop"] = dropped;
        for (uint8_t node = 1; node <= 2; ++node) {
            JsonDocument values;
            snapshot(values, peers[node - 1]);
            doc[room(node)].set(values.as<JsonObject>());
        }
        sendJson(doc);
    });
    server.on("/ota/check", HTTP_POST, [] {
        if (!auth()) return;
        if (server.header("X-Smart-Home") != "1") {
            server.send(403, "text/plain", "Required control header");
            return;
        }
        if (!ota.start(commandsPending(), peers[0].online && peers[1].online, true)) {
            server.send(409, "text/plain", "Check OTA configuration, pending commands and both room connections");
            return;
        }
        server.send(202, "text/plain", "Checking Wi-Fi, TLS and assigned firmware metadata");
    });
    server.on("/ota", HTTP_POST, [] {
        if (!auth()) return;
        if (server.header("X-Smart-Home") != "1") {
            server.send(403, "text/plain", "Required control header");
            return;
        }
        if (server.arg("confirm") != "install") {
            server.send(422, "text/plain", "Explicit OTA confirmation required");
            return;
        }
        if (!ota.start(commandsPending(), peers[0].online && peers[1].online)) {
            server.send(409, "text/plain", "Check OTA configuration, pending commands and both room connections");
            return;
        }
        server.send(202, "text/plain", "Checking for assigned firmware");
    });
    server.on("/control", HTTP_POST, [] {
        if (!auth()) return;
        if (server.header("X-Smart-Home") != "1") {
            server.send(403, "text/plain", "Required control header");
            return;
        }
        Packet p{};
        p.kind = Kind::command;
        const int node = server.arg("room").toInt();
        p.device = parseDevice(server.arg("device").c_str());
        p.action = parseAction(server.arg("action").c_str());
        if (node < 1 || node > 2 || (p.action != Action::on && p.action != Action::off)) {
            server.send(422, "text/plain", "Unsupported control");
            return;
        }
        p.node = node;
        snprintf(p.id, sizeof(p.id), "%08lx%08lx%08lx%08lx",
                 (unsigned long)esp_random(), (unsigned long)esp_random(),
                 (unsigned long)esp_random(), (unsigned long)esp_random());
        if (const char* error = queueCommand(p, true)) {
            server.send(409, "text/plain", error);
            return;
        }
        JsonDocument result;
        result["command_id"] = p.id;
        sendJson(result, 202);
    });
    server.on("/result", HTTP_GET, [] {
        if (!auth()) return;
        const String id = server.arg("id");
        const Command* c = validId(id.c_str()) ? lookup(id.c_str()) : nullptr;
        if (!c || !c->web) {
            server.send(404, "text/plain", "Unknown command");
            return;
        }
        JsonDocument doc;
        if (!c->active) response(doc, *c);
        sendJson(doc, c->active ? 202 : 200);
    });
    server.begin();
    webReady = true;
}

void setup() {
    Serial.begin(115200);
    coordinatorBoot = esp_random();
#if ARDUINO_USB_CDC_ON_BOOT && ARDUINO_USB_MODE
    Serial.setTxTimeoutMs(5);
#endif
    board.begin();
#if SH_COORDINATOR_STATUS_PIXEL && CONFIG_IDF_TARGET_ESP32S3
    statusPixel.begin();
    statusPixel.setBrightness(16);
    statusPixel.setPixelColor(0, lastStatusColor);
    statusPixel.show();
#endif
    radioReady = initRadio();
    if (radioReady) {
        peers[0].configured = configurePeer(peers[0].mac, SH_LIVING_MAC, SH_LIVING_KEY);
        peers[1].configured = configurePeer(peers[1].mac, SH_BEDROOM_MAC, SH_BEDROOM_KEY);
        startWeb();
        ota.confirmOnBoot();
    }
}

void loop() {
    for (unsigned budget = 0; Serial.available() && budget < 256; ++budget) {
        int byte = Serial.read();
        if (byte == '\n') {
            if (!overflow && lineLength) {
                serialLine[lineLength] = 0;
                handleSerial();
            }
            lineLength = 0;
            overflow = false;
        } else if (!overflow && lineLength < sizeof(serialLine) - 1) serialLine[lineLength++] = byte;
        else overflow = true;
    }
    handleRadio();
    maintain(millis());
    ota.observeRooms(commandsPending(), peers[0].online && peers[1].online, peers[0].seen, peers[1].seen);
    if (webReady) server.handleClient();
#if SH_COORDINATOR_STATUS_PIXEL && CONFIG_IDF_TARGET_ESP32S3
    const bool radiosOk = radioReady && peers[0].configured && peers[1].configured &&
                          strcmp(ota.status(), "RADIO_RECOVERY_FAILED") != 0;
    const uint32_t color = ota.busy() ? 0x0000FF : !radiosOk ? 0xFF0000 :
                          peers[0].online && peers[1].online ? 0x00FF00 : 0xFF6900;
    if (color != lastStatusColor) {
        statusPixel.setPixelColor(0, color);
        statusPixel.show();
        lastStatusColor = color;
    }
#endif
    delay(1);
}
