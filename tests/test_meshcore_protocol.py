import subprocess
import unittest

from src.meshcore_protocol import LOCAL, decode_packet, encode_message


class MeshCoreProtocolTests(unittest.TestCase):
    def test_public_and_hashtag_roundtrip_with_modern_path(self):
        for channel in ("Public", "#teste"):
            with self.subTest(channel=channel):
                frame = encode_message("Olá", "HackRF", channel)
                modern = bytes((frame[0], 0x42)) + bytes.fromhex("12345678") + frame[2:]
                decoded = decode_packet(modern, (channel,))
                self.assertEqual(decoded["hops"], ["1234", "5678"])
                self.assertEqual(decoded["channel"], channel)
                self.assertEqual(decoded["text"], "HackRF: Olá")
                self.assertNotIn("text", decode_packet(modern, ("#different",)))

    def test_invalid_path_and_crc_handling(self):
        from src.lora_rx import LoRaFrame
        from src.meshcore_module import MeshCoreModule

        with self.assertRaises(ValueError):
            decode_packet(bytes.fromhex("1544feed"))
        self.assertIsNone(MeshCoreModule().receive_message(LoRaFrame(b"", False)))

    def test_verified_repeater_advert_with_transport_codes(self):
        script = """
from ed25519_wrapper import ED25519_Wrapper
from identity import AdvertType, SelfIdentity
from packet import MC_Advert_Outgoing
identity = SelfIdentity(ED25519_Wrapper(), name='Repeater test',
                        devicetype=AdvertType.REPEATER)
frame = MC_Advert_Outgoing(identity, flood=True)
frame.recompute()
print(bytes(frame.packet).hex())
"""
        output = subprocess.check_output(
            [str(LOCAL / "meshcore-venv" / "bin" / "python"), "-s", "-c", script],
            cwd=LOCAL / "meshcore-pi",
            text=True,
        )
        frame = bytes.fromhex(output)
        modern = bytes((frame[0] & 0xFC,)) + b"\x01\x02\x03\x04\x81\xaa\xbb\xcc" + frame[2:]
        decoded = decode_packet(modern)
        self.assertEqual(decoded["name"], "Repeater test")
        self.assertEqual(decoded["role"], "repeater")
        self.assertEqual(decoded["hops"], ["aabbcc"])
        self.assertEqual(decoded["transport_codes"], "01020304")
        with self.assertRaises(ValueError):
            decode_packet(modern[:-1] + bytes((modern[-1] ^ 1,)))
