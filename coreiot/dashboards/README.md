# Smart Home monitoring and control

Open **Dashboards > + Add dashboard > Create new dashboard**. Create **Smart Home**, open it, and click **Edit**. In the editor toolbar open **Entity aliases > Add alias**. Choose **Single entity**, entity type **Device**, and select each device in [the entity recipe](../examples/entities.json). Create the widgets through **Add widget** and assign their data source or target device to the corresponding alias.

| Widget type | Data source | Settings |
|---|---|---|
| Latest values entity table | Both room aliases | Display temperature (°C), humidity (%), online, fan, motion and light (raw ADC) where available |
| Time series line chart | Both rooms | Plot temperature and humidity, use distinct series |
| Latest values card | SmartHomeGateway | children_online, serial_connected, channel, rx_drop, offline_buffer, buffer_dropped |
| RPC control for fan | Either room | Two-way `setFan`; send boolean true/false; read current `fan` telemetry |
| RPC control for LED | Living room | Two-way `setLed`; send boolean true/false; read `led` |
| RGB control | Bedroom | Two-way `setRgb`, for example `{"color":"#0088FF","brightness":60}`; power accepts a boolean |
| Alarm table | Both rooms | Display active alarms and history |
| Latest values or time series | Both rooms | high_temperature, high_humidity, environment_anomaly, anomaly_score |

Add one **Timeseries line chart** for each room alias. Select the telemetry keys `anomaly_score` and `anomaly_threshold`, label them **Standardized distance** and **Learned trigger**, and give both the same unitless axis. Use a recent time window such as 15 minutes and preserve gaps. Add latest-value fields `model_available`, `model_version` and `environment_anomaly` to show inference context. An earlier boolean may remain in the tenant after the model or input goes away. Use the latest packet timestamps and observe the model availability field before interpreting the alarm display. Create model alarms separately from `high_temperature` and `high_humidity` threshold RuleChains. Test this recipe in a draft dashboard before applying to the live tenant.

For tenant builds with a generic RPC widget, use the method and JSON parameters above directly. For a switch widget that requires a getter RPC, point its state display at confirmed latest telemetry and use the generic two-way call for setting. Set RPC wait to at least 3 seconds. A successful call returns `success:true`, command ID and confirmation kind. Treat `success:false` as failed even if the RPC transport returned HTTP success.
Use the dashboard row menu **Export dashboard** and save the sanitized export alongside a chart screenshot and two-way RPC command ID. Use **Import dashboard** to apply a tenant export elsewhere, then remap every alias and verify widget permissions. The checked-in table is the configuration recipe.
