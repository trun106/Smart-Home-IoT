# CoreIOT tenant setup

The adapter implements the ThingsBoard-compatible MQTT Gateway transport. Its wire behavior is tested with a fake client. Verify the endpoint and capabilities in your CoreIOT tenant through its device connectivity panel. The examples in this directory describe tenant configuration and can be recreated in the UI.

1. Open **Profiles > Device profiles > + Add** and create **SmartHomeRoom** with the default transport. In **Entities > Devices > + Add device**, create **SmartHomeGateway** and enable **Is gateway**. Open **Manage credentials > Access token** and copy that device token into the private `gateway/.env`.
2. Open **Check connectivity > MQTT** on the gateway device and use the displayed TLS host and port. This is an example for deployments using the default host. Administrators configure the UI and the running gateway authenticates with its device token.

   ```dotenv
   COREIOT_HOST=app.coreiot.io
   COREIOT_MQTT_PORT=8883
   COREIOT_TLS=true
   COREIOT_TOKEN=
   COREIOT_DEVICE_PROFILE=SmartHomeRoom
   COREIOT_CA_FILE=
   COREIOT_ALLOW_SIMULATION=false
   COREIOT_ALLOW_PLAINTEXT=false
   ```

   Set `COREIOT_CA_FILE` to a trusted PEM root when required. The gateway registers child names automatically. If the tenant has an earlier device with the same name, verify its assigned profile in the UI.
3. Start the local gateway in hardware mode and bring both peers online. Check that child devices `node_living_room` and `node_bedroom` appear with profile **SmartHomeRoom**. On each, open **Attributes > Client attributes** and check `room`, `node_id`, `simulation=false` and `firmware`. Match **Latest telemetry** against [the entity recipe](examples/entities.json). On **SmartHomeGateway**, check `children_online`, `channel`, `serial_connected` and `buffer_dropped`.
4. Follow the [dashboard](dashboards/README.md), [RuleChain](rulechains/README.md), and [notification](notifications/README.md) recipes. Save the finished tenant dashboard and RuleChain with **Export** in their respective UI menus and include sanitized exported JSON in the evidence package.
5. Operate LED or fan through a two-way RPC, compare the returned command ID to the gateway event feed, then power down one node. Confirm child disconnect and restored registration after power-up. Disconnect Internet while keeping USB and room radios running. Verify local operation. After restoring WAN, verify child re-announcement, buffered telemetry with original timestamps, and current confirmed output state. Repeat a two-way RPC and correlate its new command ID. Save CLOUD01–CLOUD04 evidence.

Simulation can publish only when explicitly enabled through `COREIOT_ALLOW_SIMULATION=true`; use a separate test tenant or device names/profile. Shared credentials, certificate private keys and recipient data stay local.

- [Gateway MQTT protocol](https://thingsboard.io/docs/reference/gateway-api/overview/)
- [Gateway RPC](https://thingsboard.io/docs/reference/gateway-api/rpc/)
- [OTA procedure](ota/README.md)
