import hashlib
import hmac
import re
import struct
import time
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import (
    Cipher, algorithms, modes
)

KEY_FILE = (
    Path(__file__).resolve().parents[1]
    / "firmware/lora_rpt/status_key.h"
)

REPEATER_ID = 0xE5
CLIENT_ID = 0xC1

def load_key():
    key = bytes(int(x, 16) for x in re.findall(
        r"0x([0-9A-Fa-f]{2})", KEY_FILE.read_text()
    ))
    if len(key) != 32:
        raise ValueError("Chave invalida")
    return key

def build_request():
    key = load_key()
    timestamp = int(time.time())

    data = struct.pack("<IB", timestamp, 1)
    data = data.ljust(16, b"\x00")

    cipher = Cipher(algorithms.AES(key[:16]), modes.ECB())
    enc = cipher.encryptor()
    encrypted = enc.update(data) + enc.finalize()

    mac = hmac.new(
        key, encrypted, hashlib.sha256
    ).digest()[:2]

    packet = bytes([
        0x01, 0x40, REPEATER_ID, CLIENT_ID
    ]) + mac + encrypted

    return timestamp, packet

if __name__ == "__main__":
    timestamp, packet = build_request()
    print("Pedido gerado:", len(packet), "bytes")
    print("Timestamp:", timestamp)
    print("OK")

def decode_response(packet, expected_timestamp):
    if len(packet) < 22 or packet[0] != 0x21:
        return None

    hash_size = (packet[1] >> 6) + 1
    hops = packet[1] & 0x3F
    offset = 2 + hops * hash_size

    if hash_size > 3 or offset + 20 > len(packet):
        return None

    if packet[offset:offset+2] != bytes([CLIENT_ID, REPEATER_ID]):
        return None

    mac = packet[offset+2:offset+4]
    encrypted = packet[offset+4:]

    if len(encrypted) % 16:
        return None

    key = load_key()

    expected_mac = hmac.new(
        key, encrypted, hashlib.sha256
    ).digest()[:2]

    if not hmac.compare_digest(mac, expected_mac):
        return None

    cipher = Cipher(algorithms.AES(key[:16]), modes.ECB())
    dec = cipher.decryptor()
    data = dec.update(encrypted) + dec.finalize()

    path_size = (data[0] >> 6) + 1
    path_hops = data[0] & 0x3F
    pos = 1 + path_size * path_hops

    if path_size > 3 or len(data) < pos + 61:
        return None

    if data[pos] != 1:
        return None

    timestamp = struct.unpack_from("<I", data, pos+1)[0]

    if timestamp != expected_timestamp:
        return None

    fields = (
        "battery_mv", "queue", "noise_floor", "rssi",
        "rx", "tx", "tx_air_seconds", "uptime",
        "tx_flood", "tx_direct", "rx_flood", "rx_direct",
        "error_flags", "snr_x4", "direct_duplicates",
        "flood_duplicates", "rx_air_seconds", "rx_errors"
    )

    values = struct.unpack_from("<HHhh8IHhHH2I", data, pos+5)
    result = dict(zip(fields, values))

    result["battery_v"] = result["battery_mv"] / 1000
    result["snr"] = result["snr_x4"] / 4
    result["request_hops"] = path_hops
    result["response_hops"] = hops

    return result
