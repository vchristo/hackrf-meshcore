"""Exchange MeshCore packet data with the isolated Python 3.11 worker."""

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"


def _request(operation, **fields):
    result = subprocess.run(
        [str(LOCAL / "meshcore-venv" / "bin" / "python"), "-I",
         str(Path(__file__).resolve()), str(LOCAL / "meshcore-pi")],
        input=json.dumps({"operation": operation, **fields}) + "\n",
        cwd=LOCAL / "meshcore-pi",
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    response = json.loads(result.stdout)
    if "error" in response:
        raise ValueError(response["error"])
    return response


def check_protocol_runtime():
    return _request("status")


def decode_packet(payload, channels=("Public",)):
    return _request("decode", payload=payload.hex(), channels=channels)


def encode_message(text, sender, channel="Public"):
    return bytes.fromhex(_request("encode", text=text, sender=sender, channel=channel)["payload"])


def _channel(name):
    from groupchannel import Channel, PUBLIC_CHANNEL_KEY

    if name == "Public":
        return Channel(PUBLIC_CHANNEL_KEY, name=name)
    if name.startswith("#") and len(name) > 1:
        return Channel(name=name)
    raise ValueError("Use Public or a non-empty MeshCore hashtag channel")


def _decode(raw, channels):
    from packet import MC_Advert, MC_GroupText, MC_Packet

    if not 2 <= len(raw) <= 255:
        raise ValueError("Invalid MeshCore frame size")
    header = raw[0]
    route = header & 3
    kind = (header >> 2) & 15
    # Current firmware encodes hash width in the top two bits of path_len.
    # Transport routes include two 16-bit codes between header and path_len.
    path_offset = 5 if route in (0, 3) else 1
    if len(raw) <= path_offset or header >> 6:
        raise ValueError("Unsupported MeshCore header")
    path_code = raw[path_offset]
    width = (path_code >> 6) + 1
    count = path_code & 63
    end = path_offset + 1 + width * count
    if width == 4 or width * count > 64 or end >= len(raw):
        raise ValueError("Invalid MeshCore path")

    hops = [raw[i:i + width].hex() for i in range(path_offset + 1, end, width)]
    # The upstream group and advert handlers need only the payload. Pass a
    # zero-hop view and keep the original route and path in the result.
    normalized = bytes((header, 0)) + raw[end:]
    result = {
        "type": kind, "route": route, "hops": hops, "hash_bytes": width,
        "transport_codes": raw[1:5].hex() if path_offset == 5 else None,
    }
    if kind == MC_Packet.TYPE_GRP_TXT:
        packet = MC_GroupText(normalized, channels)
        result["kind"] = "channel"
        if packet.channel is not None:
            result.update(channel=packet.channel.strname,
                          text=packet.message.message.decode("utf-8", errors="replace"),
                          timestamp=packet.message.timestamp)
    elif kind == MC_Packet.TYPE_ADVERT:
        advert = MC_Advert(normalized).advert
        if not advert.validate():
            raise ValueError("Invalid advert signature")
        result.update(
            kind="advert", role=advert.adv_type.name.lower(),
            name=advert.name, public_key=bytes(advert.identity).hex(),
            timestamp=advert.timestamp,
        )
    else:
        result["kind"] = "other"
    return result


def _handle(request):
    import sys

    from packet import MC_GroupText_Outgoing

    operation = request["operation"]
    if operation == "status":
        from basicmesh import BasicMesh
        from companionradio import CompanionRadio
        from dispatch import Dispatch
        from interfaces.interface import Interface
        from packet import MC_Packet

        return {
            "python": sys.version.split()[0],
            "available": [cls.__name__ for cls in
                          (BasicMesh, CompanionRadio, Dispatch, Interface, MC_Packet)],
        }
    if operation == "decode":
        return _decode(bytes.fromhex(request["payload"]),
                       [_channel(name) for name in request["channels"]])
    if operation == "encode":
        sender, text = request["sender"].strip(), request["text"]
        if not sender or ":" in sender or not text.strip() or "\0" in sender + text:
            raise ValueError("A sender label and non-empty text are required")
        message = f"{sender}: {text}".encode("utf-8")
        packet = MC_GroupText_Outgoing(_channel(request["channel"]), message)
        packet.recompute()
        raw = bytearray(packet.packet)
        raw[1] = 0x40
        return {"payload": raw.hex()}
    raise ValueError("Unsupported protocol operation")


if __name__ == "__main__":
    import struct
    import sys

    sys.path.insert(0, sys.argv[1])
    from exceptions import InvalidMeshcorePacket

    try:
        response = _handle(json.loads(sys.stdin.readline()))
    except (ValueError, InvalidMeshcorePacket, struct.error, IndexError) as error:
        response = {"error": str(error)}
    print(json.dumps(response))
