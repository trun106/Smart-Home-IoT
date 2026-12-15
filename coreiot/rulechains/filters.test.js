const assert = require("node:assert/strict");
const { test } = require("node:test");
const { lowLight, clearLowLight } = require("./filters");

test("low light requires calibrated living-room ADC and hysteresis", () => {
  const meta = {
    deviceName: "node_living_room",
    ss_lowLightCalibrated: "true",
    ss_lowLightTripAdc: "300",
    ss_lowLightClearAdc: "450",
    ss_lightAdcRisesWithLight: "true",
  };
  assert.equal(lowLight({ light: 200 }, meta), true);
  assert.equal(lowLight({ light: 400 }, meta), false);
  assert.equal(clearLowLight({ light: 400 }, meta), false);
  assert.equal(clearLowLight({ light: 600 }, meta), true);
  assert.equal(lowLight({}, meta), false);
  assert.equal(lowLight({ light: 200 }, { ...meta, deviceName: "node_bedroom" }), false);
  assert.equal(lowLight({ light: 200 }, { ...meta, ss_lowLightCalibrated: "false" }), false);
  assert.equal(lowLight({ light: 200 }, { ...meta, ss_lowLightClearAdc: "250" }), false);
  const inverted = { ...meta, ss_lowLightClearAdc: "250", ss_lightAdcRisesWithLight: "false" };
  assert.equal(lowLight({ light: 400 }, inverted), true);
  assert.equal(clearLowLight({ light: 200 }, inverted), true);
});
