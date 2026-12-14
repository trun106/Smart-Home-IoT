# CoreIOT RuleChain and alarm recipe

Create **Smart Home Alarms** and select it in the **SmartHomeRoom** profile. Make a separate RuleChain with an Input and a **Message Type Switch**. Connect the Input to the switch. Preserve the tenant's root/default RuleChain when configuring other profiles.

- **Post telemetry** → **Save timeseries**. Fan out the same relation to four Script Filter nodes. Paste the return expression from the matching helper in [filters.js](filters.js) into each node. Connect `True` from each high filter to **Create alarm** with a stable alarm type and `True` from each clear filter to **Clear alarm** with that same type. Use **High temperature** and **High humidity** as types. Set severity **Warning**. Keep `False` disconnected. CoreIOT's one active alarm per originator and type deduplicates repeats; the clear threshold adds hysteresis.
- **Inactivity Event** → Create alarm **Node offline**. On **Activity Event**, clear **Node offline**. Check the event names offered by the tenant's Message Type Switch and enable inactivity events for the device profile when necessary. Also show the adapter's explicit `online` telemetry in the dashboard.
- Add a Script Filter for **occupiedAndHot** on Post telemetry and a Create Alarm node with type **Occupied and hot**. Add the complementary clear condition `msg.motion === false || (typeof msg.temperature === "number" && msg.temperature <= 31)`. This scenario requests occupant attention. It does not issue an actuator command.
- Verify that the record originator is the child device. Observe an input above the threshold, a duplicate, one inside the hysteresis band and one below the clear threshold. Open the rule-engine debug output during the trial. Turn off debug logging afterwards.

RuleChains are executed by CoreIOT. The gateway also detects its own local threshold and model events during outages. Capture tenant debug output for T12 rather than the local event listing.
