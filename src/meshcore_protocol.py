"""Check the isolated protocol runtime via private subprocess pipes."""

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"


def check_protocol_runtime():
    """Probe the Python 3.11 worker without starting a MeshCore node."""
    result = subprocess.run(
        [
            str(LOCAL / "meshcore-venv" / "bin" / "python"),
            "-I", str(Path(__file__).resolve()), str(LOCAL / "meshcore-pi"),
        ],
        input='{"operation":"status"}\n',
        cwd=LOCAL / "meshcore-pi",
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    return json.loads(result.stdout)


if __name__ == "__main__":
    import sys

    if json.loads(sys.stdin.readline()) != {"operation": "status"}:
        raise SystemExit("Unsupported protocol operation")

    sys.path.insert(0, sys.argv[1])
    from basicmesh import BasicMesh
    from companionradio import CompanionRadio
    from dispatch import Dispatch
    from interfaces.interface import Interface
    from packet import MC_Packet

    print(json.dumps({
        "python": sys.version.split()[0],
        "available": [
            component.__name__
            for component in (BasicMesh, CompanionRadio, Dispatch, Interface, MC_Packet)
        ],
    }))
