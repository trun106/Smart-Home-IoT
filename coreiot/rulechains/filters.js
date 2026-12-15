function highTemperature(msg) {
  return typeof msg.temperature === "number" && msg.temperature >= 35;
}

function clearTemperature(msg) {
  return typeof msg.temperature === "number" && msg.temperature <= 33;
}

function highHumidity(msg) {
  return typeof msg.humidity === "number" && msg.humidity >= 80;
}

function clearHumidity(msg) {
  return typeof msg.humidity === "number" && msg.humidity <= 75;
}

function occupiedAndHot(msg) {
  return msg.online !== false && msg.motion === true &&
    typeof msg.temperature === "number" && msg.temperature >= 33;
}

if (typeof module !== "undefined") {
  module.exports = { highTemperature, clearTemperature, highHumidity, clearHumidity, occupiedAndHot };
}
