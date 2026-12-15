"""Verify registration with the pinned py-xiaozhi loader without desktop pairing."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PIN = "d842a6baee228b274c74b2d90f3167bd637ad19f"
EXPECTED = {
    "smarthome.get_status", "smarthome.control_device", "smarthome.set_bedroom_rgb",
    "smarthome.ask_tinyrag", "smarthome.query_sensor", "smarthome.execute_scene",
    "smarthome.query_events",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, help="Existing desktop data directory")
    parser.add_argument("--install", action="store_true", help="Update only the Smart Home adapter and disable wake word")
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    revision = subprocess.check_output(
        ["git", "-c", f"safe.directory={checkout.as_posix()}", "rev-parse", "HEAD"],
        cwd=checkout, text=True,
    ).strip()
    if revision != PIN:
        parser.error(f"Check out pinned py-xiaozhi revision {PIN}")
    sys.path.insert(0, str(checkout))
    if args.data_dir:
        os.environ["XIAOZHI_DATA_DIR"] = str(args.data_dir.resolve())
    from src.mcp.plugins import McpHost, PluginLoader, PluginRuntime
    from src.utils.resource_finder import get_user_data_dir

    source = ROOT / "gateway/xiaozhi_plugin"
    plugins_dir = source
    if args.install:
        data_dir = get_user_data_dir()
        config_path = data_dir / "config/config.json"
        config = json.loads(config_path.read_text(encoding="utf-8-sig")) if config_path.exists() else {}
        plugin_config = config.get("MCP_PLUGINS", {})
        if (plugin_config.get("ENABLED") is False
                or "smart_home_gateway" in plugin_config.get("DISABLED_IDS", [])):
            parser.error("Enable the Smart Home adapter in the existing desktop plugin settings")
        plugins_dir = Path(plugin_config.get("DIR") or data_dir / "mcp_plugins").expanduser().resolve()
        destination = plugins_dir / "smart_home_gateway"
        destination.mkdir(parents=True, exist_ok=True)
        for name in ("manifest.json", "plugin.py"):
            original = source / "smart_home_gateway" / name
            target = destination / name
            if not target.exists() or original.read_bytes() != target.read_bytes():
                shutil.copyfile(original, target)
        wake = config.setdefault("WAKE_WORD_OPTIONS", {})
        if wake.get("USE_WAKE_WORD") is not False:
            wake["USE_WAKE_WORD"] = False
            config_path.parent.mkdir(parents=True, exist_ok=True)
            staging = config_path.with_suffix(".json.smarthome.tmp")
            staging.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            staging.replace(config_path)

    tools = []
    runtime = PluginRuntime(tools.extend, lambda names: 0)
    loader = PluginLoader(McpHost(tools.append), runtime=runtime,
                          plugins_dir=plugins_dir, enforce_prefix=True, enabled_ids=["smart_home_gateway"])
    loaded = loader.load_all()
    names = {tool.name for tool in tools if tool.name.startswith("smarthome.")}
    if not loaded or names != EXPECTED or len(tools) != len(names):
        parser.error("Smart Home adapter did not register the expected seven tools")
    print(json.dumps({"revision": revision, "mode": "loader-only", "tools": sorted(names)}, indent=2))


if __name__ == "__main__":
    main()
