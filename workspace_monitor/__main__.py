"""Console entry point: ``workspace-monitor`` runs the Flask app.

The configured port is a preference, not a demand: probe-bind
upward from it (10 attempts), start on the first free port, and
log the actual URL loudly when it differs. Never fail startup
on a taken port and never kill whatever holds it.
"""

from __future__ import annotations

import socket
import sys

from workspace_monitor import create_app
from workspace_monitor.config import Settings


def find_available_port(preferred: int, attempts: int = 10) -> int:
    for offset in range(attempts):
        port = preferred + offset
        if port > 65535:
            break
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            # Match the server socket: a port in TIME_WAIT after a
            # restart is reusable, not taken.
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError(f"No free port in {preferred}-{min(preferred + attempts - 1, 65535)}.")


def main() -> None:
    settings = Settings.from_env()
    port = find_available_port(settings.port)
    if port != settings.port:
        print(
            f"NOTE: port {settings.port} is taken; using {port} instead.",
            file=sys.stderr,
        )
    print(f"Serving at http://127.0.0.1:{port}/", file=sys.stderr)
    app = create_app(settings)
    app.run(host="127.0.0.1", port=port, debug=False)


if __name__ == "__main__":
    main()
