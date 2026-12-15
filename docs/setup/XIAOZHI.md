# XiaoZhi voice setup

The desktop adapter targets the external MCP plugin API v1 in py-xiaozhi revision `d842a6baee228b274c74b2d90f3167bd637ad19f`. Its manifest names `plugin:register`; registration uses `host.tool(name, description, props)`. The gateway also provides standard stdio MCP with `python -m app.mcp_server` from `gateway`.

1. Install and start the gateway in the desired mode. Set an operator token for hardware. Start the voice client with `GATEWAY_API_URL=http://127.0.0.1:8000` and `GATEWAY_MCP_TOKEN` set to that operator token. The desktop plugin reads its environment from the client's process.
2. In a separate directory, clone https://github.com/huangjunsen0406/py-xiaozhi and check out the revision above. Install its desktop dependencies with `uv sync --locked --extra gui`. Follow the [Vietnamese Windows commands and pairing procedure](../XIAOZHI_SETUP_VI.md).
3. Import the `gateway/xiaozhi_plugin/smart_home_gateway` folder into the `mcp_plugins` directory under `XIAOZHI_DATA_DIR` and enable it. Restart and confirm that `smarthome.*` tools appear. See the pinned [plugin loader](https://github.com/huangjunsen0406/py-xiaozhi/blob/d842a6baee228b274c74b2d90f3167bd637ad19f/src/mcp/plugins/loader.py) for the API and app data path.
4. Pair the client with your XiaoZhi account. In your agent configuration choose Vietnamese or English speech and instruct it to use structured tools when the room, device and action are explicit. Require the agent to report clarification or failure when the tool returns it. An underspecified fan request requires a room when multiple targets exist. Sensor queries use the freshness-checked endpoint, and saved scenes report each command ID and outcome.
5. For a separately paired XiaoZhi hardware client, a [XiaoZhi MCP hub](https://github.com/huangjunsen0406/xiaozhi-mcphub) can bridge the stdio server into the account's MCP endpoint. Configure the executable as the gateway's Python binary, arguments `-m app.mcp_server`, working directory `gateway` and credentials via process environment. Keep the account endpoint secret. Verify with an actual paired device.

| Trial | Say or call | Expected evidence |
|---|---|---|
| English control | Turn the living room fan on | Native tool, gateway ACK ID, working fan, audible confirmation |
| Vietnamese control | Tắt quạt phòng khách | Same evidence and output turns off |
| Context | Turn it off, after enabling a known output in the same session | Scope and target match the preceding command |
| RGB | Set the bedroom light to blue at sixty percent | Confirmed RGB state, matching visible color |
| Sensor | Nhiệt độ phòng ngủ là bao nhiêu? | Fresh sensor value in voice and gateway |
| Group | Turn off all fans | Each room result or explicit partial failure |
| Scene | Run sleep mode | Confirmed results for all available outputs |
| Alert | Ask for recent temperature alerts | Saved event and matching timestamp |
| Failure | Power down a node, then ask for its fan | Explicit failure and no recorded ACK |
| Offline | Disconnect WAN, use the local browser | Confirmed local action; paired cloud voice availability is tested separately |

Record microphone start, tool receipt, ACK and audible response where available. Avoid speaking or displaying credentials.
