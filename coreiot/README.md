# CoreIOT tenant setup

The adapter implements the ThingsBoard-compatible MQTT Gateway transport. Its wire behavior is tested with a fake client. Verify the endpoint and capabilities in your CoreIOT tenant through its device connectivity panel. The examples in this directory describe tenant configuration and can be recreated in the UI.

1. Create a device profile called **SmartHomeRoom** and load the alarms or RuleChain below. In **Entities > Devices** create **SmartHomeGateway**, enable **Is gateway**, and copy that device's access token into `gateway/.env` as `COREIOT_TOKEN`.
2. Set the host and TLS port shown by that tenant. Keep `COREIOT_TLS=true` and supply `COREIOT_CA_FILE` if the tenant uses a private CA. The token is the MQTT username. No tenant administrator credentials are used by the running gateway.
3. Start the local gateway in hardware mode and bring both peers online. Check that child devices `node_living_room` and `node_bedroom` appear with profile **SmartHomeRoom**. On each, inspect client attributes and latest telemetry. On **SmartHomeGateway**, check `children_online`, `channel`, `serial_connected` and `buffer_dropped`.
4. Follow the [dashboard](dashboards/README.md), [RuleChain](rulechains/README.md), and [notification](notifications/README.md) recipes. Save the finished tenant dashboard and RuleChain with **Export** in their respective UI menus and include sanitized exported JSON in the evidence package.
5. Operate LED or fan through a two-way RPC, compare the returned command ID to the gateway event feed, then power down one node. Confirm child disconnect and restored registration after power-up. Disconnect the Internet briefly and verify bounded buffered telemetry replay after reconnect.

Simulation can publish only when explicitly enabled through `COREIOT_ALLOW_SIMULATION=true`; use a separate test tenant or device names/profile. Shared credentials, certificate private keys and recipient data stay local.

- [Gateway MQTT protocol](https://thingsboard.io/docs/reference/gateway-api/overview/)
- [Gateway RPC](https://thingsboard.io/docs/reference/gateway-api/rpc/)
- [OTA procedure](ota/README.md)
