"""The cart command. It passes what you ask on to Claude Terminal, which does it in the side cart (app/drive.py)."""
import base64
import json
import os
import socket
import sys
import tempfile
from pathlib import Path


def main() -> int:
    args = sys.argv[1:]
    if not args or args[0] in ("help", "-h", "--help"):
        print((Path(__file__).parent / "README.md").read_text())
        return 0
    where = os.environ.get("CT_CART")
    if not where:
        print("cart only works in a tab of Claude Terminal.", file=sys.stderr)
        return 1
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(115)
            s.connect(where)
            s.sendall(json.dumps({"id": os.environ.get("CT_CART_ID", ""), "do": args[0], "args": args[1:]}).encode() + b"\n")
            got = b""
            while not got.endswith(b"\n") and (part := s.recv(1 << 16)):
                got += part
        r = json.loads(got)
    except PermissionError:
        print("This sandbox doesn't let cart reach Claude Terminal. Ask for permission to run it outside the sandbox.", file=sys.stderr)
        return 1
    except (OSError, ValueError):
        print("Claude Terminal doesn't answer. Is it still open?", file=sys.stderr)
        return 1
    if "error" in r:
        print(r["error"], file=sys.stderr)
        return 1
    if "png" in r:
        try:
            if args[1:]:
                path = os.path.abspath(args[1])
                if not path.endswith(".png") or os.path.exists(path) and open(path, "rb").read(4) != b"\x89PNG":
                    print("Give a name that ends in .png and isn't another file.", file=sys.stderr)
                    return 1
                with open(path, "wb") as f:
                    f.write(base64.b64decode(r["png"]))
            else:
                fd, path = tempfile.mkstemp(prefix="cart-", suffix=".png", dir=os.path.dirname(where))
                with os.fdopen(fd, "wb") as f:
                    f.write(base64.b64decode(r["png"]))
        except OSError as e:
            print(f"The picture couldn't be saved: {e.strerror}", file=sys.stderr)
            return 1
        print(path)
        return 0
    print(r.get("text", ""))
    return 0


sys.exit(main())
