"""Verify registration with the pinned py-xiaozhi loader without desktop pairing."""

import argparse
import json
from pathlib import Path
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
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip()
    if revision != PIN:
        parser.error(f"Check out pinned py-xiaozhi revision {PIN}")
    sys.path.insert(0, str(checkout))
    from src.mcp.plugins import McpHost, PluginLoader, PluginRuntime

    tools = []
    runtime = PluginRuntime(tools.extend, lambda names: 0)
    loader = PluginLoader(McpHost(tools.append), runtime=runtime,
                          plugins_dir=ROOT / "gateway/xiaozhi_plugin", enforce_prefix=True)
    loaded = loader.load_all()
    names = {tool.name for tool in tools}
    if len(loaded) != 1 or loaded[0].error or names != EXPECTED or len(tools) != len(names):
        parser.error(f"Unexpected plugin registrations: {loaded!r}")
    print(json.dumps({"revision": revision, "mode": "loader-only", "tools": sorted(names)}, indent=2))


if __name__ == "__main__":
    main()
