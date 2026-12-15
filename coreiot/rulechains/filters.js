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

function calibratedLight(msg, metadata) {
  return metadata.deviceName === "node_living_room" &&
    metadata.ss_lowLightCalibrated === "true" &&
    Number.isInteger(msg.light) && msg.light >= 0 && msg.light <= 4095;
}

function lightThresholds(metadata) {
  const trip = Number(metadata.ss_lowLightTripAdc);
  const clear = Number(metadata.ss_lowLightClearAdc);
  const direction = metadata.ss_lightAdcRisesWithLight;
  if (!metadata.ss_lowLightTripAdc || !metadata.ss_lowLightClearAdc ||
      !Number.isInteger(trip) || !Number.isInteger(clear) ||
      Math.min(trip, clear) < 0 || Math.max(trip, clear) > 4095) return null;
  if (direction === "true" && clear > trip) return { trip, clear, rising: true };
  if (direction === "false" && clear < trip) return { trip, clear, rising: false };
  return null;
}

function lowLight(msg, metadata) {
  const limits = lightThresholds(metadata);
  return calibratedLight(msg, metadata) && limits !== null &&
    (limits.rising ? msg.light <= limits.trip : msg.light >= limits.trip);
}

function clearLowLight(msg, metadata) {
  const limits = lightThresholds(metadata);
  return calibratedLight(msg, metadata) && limits !== null &&
    (limits.rising ? msg.light >= limits.clear : msg.light <= limits.clear);
}

if (typeof module !== "undefined") {
  module.exports = { highTemperature, clearTemperature, highHumidity, clearHumidity, occupiedAndHot, lowLight, clearLowLight };
}
