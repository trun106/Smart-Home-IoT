# Device profiles

| Profile | Entities | Transport and properties |
|---|---|---|
| SmartHomeRoom | node_living_room, node_bedroom | MQTT Gateway children. Configure a 15-second activity timeout when supported. Select the Smart Home Alarms RuleChain. |
| SmartHomeCoordinatorOta | Optional coordinator OTA registration | Direct HTTPS Device API. Assign coordinator firmware to this profile. |

Child identity comes from `node_id` in the YAML registry. Use device aliases for the dashboard and keep physical IDs stable for RPC routing. The cloud gateway device has **Is gateway** enabled. Its own telemetry is published using the MQTT Device API.
