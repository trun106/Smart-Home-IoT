# Smart Home monitoring and control

In **Dashboards**, add **Smart Home** and open edit mode. In **Entity aliases**, create one **Single entity** alias per device in `../examples/entities.json`.

| Widget type | Data source | Settings |
|---|---|---|
| Latest values entity table | Both room aliases | Display temperature (°C), humidity (%), motion, light (raw ADC) and online |
| Time series line chart | Both rooms | Plot temperature and humidity, use distinct series |
| Latest values card | SmartHomeGateway | children_online, serial_connected, channel, rx_drop, offline_buffer, buffer_dropped |
| RPC control for fan | Either room | Two-way `setFan`; send boolean true/false; read current `fan` telemetry |
| RPC control for LED | Living room | Two-way `setLed`; send boolean true/false; read `led` |
| RGB control | Bedroom | Two-way `setRgb`, for example `{"color":"#0088FF","brightness":60}`; power accepts a boolean |
| Alarm table | Both rooms | Display active alarms and history |
| Latest values or time series | Both rooms | high_temperature, high_humidity, environment_anomaly, anomaly_score |

For tenant builds with a generic RPC widget, use the method and JSON parameters above directly. For a switch widget that requires a getter RPC, point its state display at confirmed latest telemetry and use the generic two-way call for setting. Set RPC wait to at least 3 seconds. A successful call returns `success:true`, command ID and confirmation kind. Treat `success:false` as failed even if the RPC transport returned HTTP success.
