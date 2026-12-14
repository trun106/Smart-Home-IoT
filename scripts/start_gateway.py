"""Start the local FastAPI gateway in simulator or hardware mode."""

import argparse
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("simulator", "hardware"))
    parser.add_argument("--serial-port")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.mode == "simulator" and args.serial_port:
        parser.error("--serial-port is only used in hardware mode")
    os.environ["MOCK_SERIAL"] = "true" if args.mode == "simulator" else "false"
    if args.serial_port:
        os.environ["SERIAL_PORT"] = args.serial_port
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
