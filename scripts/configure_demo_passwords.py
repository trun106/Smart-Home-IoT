"""Set the coordinator AP and web passwords in the ignored local header."""

from getpass import GetPassWarning, getpass
import os
import sys
from tempfile import NamedTemporaryFile
import warnings

from configure_ota import set_macro
from setup_hardware import PRIVATE


def main():
    if not sys.stdin.isatty():
        sys.exit("Run this command in your own interactive PowerShell window.")
    if not PRIVATE.is_file():
        sys.exit("The private deployment header is missing.")
    original = PRIVATE.read_bytes()
    # Retain the existing Windows line endings and UTF-8 BOM, when present.
    content = original.decode("utf-8")
    temporary = None
    try:
        updated_lines = content.splitlines(keepends=True)
        chosen = set()
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            for name, label in (("SH_AP_PASSWORD", "Coordinator Wi-Fi"),
                                ("SH_WEB_PASSWORD", "Embedded Web operator")):
                password = getpass(f"{label} password (12 printable ASCII characters): ")
                if len(password) != 12 or any(not 33 <= ord(char) <= 126 for char in password):
                    raise ValueError(f"{label} password must contain 12 printable ASCII characters without spaces.")
                if password != getpass(f"Confirm {label} password: "):
                    raise ValueError(f"The two entries for {label} differ.")
                if password in chosen:
                    raise ValueError("Choose different passwords for Wi-Fi and Embedded Web.")
                chosen.add(password)
                matches = [i for i, line in enumerate(updated_lines) if line.startswith(f"#define {name} ")]
                if len(matches) != 1:
                    raise ValueError(f"Expected one {name} setting in the private header.")
                index = matches[0]
                line = updated_lines[index]
                body = line.rstrip("\r\n")
                updated_lines[index] = set_macro(body, name, password) + line[len(body):]
        with NamedTemporaryFile("wb", dir=PRIVATE.parent, prefix="config.local.h.", suffix=".tmp",
                                delete=False) as staging:
            temporary = staging.name
            staging.write("".join(updated_lines).encode("utf-8"))
        if PRIVATE.read_bytes() != original:
            raise ValueError("The private header changed during input. Run the command again.")
        os.replace(temporary, PRIVATE)
    except (ValueError, OSError, EOFError, GetPassWarning) as error:
        sys.exit(str(error) if isinstance(error, ValueError) else "The local change could not be saved.")
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
    print("Saved both passwords in the private header. Rebuild the coordinator before flashing.")


if __name__ == "__main__":
    main()
