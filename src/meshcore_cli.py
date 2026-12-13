"""Send or receive public MeshCore channel messages in the terminal."""

import argparse
import json
from pathlib import Path
import subprocess

from .configuration import DEFAULT_CONFIG
from .meshcore_module import MeshCoreModule
from .meshcore_protocol import decode_packet, encode_message


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    commands = parser.add_subparsers(dest="command", required=True)
    receive = commands.add_parser("rx", aliases=["receive"], help="Receive messages and signed adverts over RF")
    receive.add_argument("--seconds", type=float, default=120)
    replay = commands.add_parser("replay", help="Decode captured JSONL packets with valid CRC")
    replay.add_argument("file", type=Path)
    for command in (receive, replay):
        command.add_argument("--channel", action="append", default=["Public"])
    send = commands.add_parser("tx", aliases=["send"], help="Send one public channel message")
    send.add_argument("--sender", required=True)
    send.add_argument("--channel", default="Public")
    send.add_argument("--simulate", action="store_true")
    send.add_argument("text")
    args = parser.parse_args()
    radio = MeshCoreModule(args.config)

    def show(payload):
        if payload and payload["kind"] in ("channel", "advert"):
            print(json.dumps(payload, ensure_ascii=False), flush=True)

    def decode(payload):
        try:
            return decode_packet(payload, args.channel)
        except ValueError as error:
            print(json.dumps({"invalid_packet": str(error)}), flush=True)
            return None

    try:
        if args.command == "replay":
            with args.file.open(encoding="utf-8") as file:
                for line in file:
                    if line.startswith("{"):
                        row = json.loads(line)
                        if row.get("crc") == "valid":
                            show(decode(bytes.fromhex(row["payload_hex"])))
        elif args.command in ("rx", "receive"):
            from .lora_listen import listen

            def on_frame(frame):
                if frame.crc_valid is True:
                    show(decode(frame.payload))

            received, dropped = listen(radio.settings, args.seconds, on_frame)
            print(json.dumps({"iq_bytes": received, "dropped_iq_blocks": dropped}))
        elif args.simulate:
            import numpy as np
            from .lora_rx import demodulate
            from .lora_tx import modulate

            payload = encode_message(args.text, args.sender, args.channel)
            guard = np.zeros(3 * (radio.settings.modem_sample_rate_hz
                                  // radio.settings.bandwidth_hz
                                  << radio.settings.spreading_factor), dtype=np.complex64)
            frames = demodulate(np.concatenate((guard, modulate(payload, radio.settings), guard)),
                                radio.settings)
            if len(frames) != 1 or not frames[0].crc_valid:
                raise RuntimeError("LoRa simulation did not recover a valid frame")
            show(radio.receive_message(frames[0], (args.channel,)))
        else:
            samples = radio.send_message(args.text, args.sender, args.channel)
            print(json.dumps({"submitted_iq_samples": samples}))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
