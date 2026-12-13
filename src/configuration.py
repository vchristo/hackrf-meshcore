"""Load and validate the radio settings before accessing hardware."""

import json
import re
from dataclasses import dataclass
from pathlib import Path


DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "meshcore.json"
PROFILES = {
    "portugal_433": (433375000, 62500, 9, "4:6", 16),
    "portugal_868": (869618750, 62500, 7, "4:6", 32),
}
BASEBAND_FILTERS = (
    1750000, 2500000, 3500000, 5000000, 5500000, 6000000, 7000000,
    8000000, 9000000, 10000000, 12000000, 14000000, 15000000,
    20000000, 24000000, 28000000,
)


@dataclass(frozen=True)
class DeviceSettings:
    enabled: bool
    serial: str
    vga_gain_db: int
    rf_amp_enabled: bool


@dataclass(frozen=True)
class RXSettings(DeviceSettings):
    lna_gain_db: int


@dataclass(frozen=True)
class RadioSettings:
    profile: str
    frequency_hz: int
    bandwidth_hz: int
    spreading_factor: int
    coding_rate: str
    sync_word: int
    preamble_symbols: int
    explicit_header: bool
    payload_crc: bool
    invert_iq: bool
    ldro: bool
    radio_sample_rate_hz: int
    modem_sample_rate_hz: int
    baseband_filter_hz: int
    tx_padding_samples: int
    rx: RXSettings
    tx: DeviceSettings

    @property
    def shared_radio(self):
        return self.rx.serial == self.tx.serial


def _validate_profile(settings):
    values = (
        settings.frequency_hz, settings.bandwidth_hz, settings.spreading_factor,
        settings.coding_rate, settings.preamble_symbols,
    )
    if PROFILES.get(settings.profile) != values:
        raise ValueError("Radio parameters must match the selected Portuguese profile")
    if (settings.sync_word, settings.explicit_header, settings.payload_crc,
            settings.invert_iq, settings.ldro) != (18, True, True, False, False):
        raise ValueError("Unsupported MeshCore PHY settings")
    if not 2000000 <= settings.radio_sample_rate_hz <= 20000000:
        raise ValueError("Invalid HackRF sample rate")
    if (settings.modem_sample_rate_hz < 2 * settings.bandwidth_hz
            or settings.modem_sample_rate_hz % settings.bandwidth_hz
            or settings.radio_sample_rate_hz % settings.modem_sample_rate_hz):
        raise ValueError("Invalid integer sampling ratios")
    if settings.baseband_filter_hz not in BASEBAND_FILTERS or (
        settings.baseband_filter_hz > settings.radio_sample_rate_hz
    ):
        raise ValueError("Invalid HackRF baseband filter")
    if settings.tx_padding_samples < 0:
        raise ValueError("TX padding must be non-negative")


def _fields(cls, data, section):
    field_types = cls.__annotations__
    if cls is RXSettings:
        field_types = {**DeviceSettings.__annotations__, **field_types}
    if not isinstance(data, dict) or data.keys() != field_types.keys():
        raise ValueError(f"{section} has missing or unknown fields")
    for key, expected in field_types.items():
        if expected in (RXSettings, DeviceSettings):
            expected = dict
        if type(data[key]) is not expected:
            raise ValueError(f"{section}.{key} must have type {expected.__name__}")


def load_config(path=DEFAULT_CONFIG):
    with Path(path).open(encoding="utf-8") as file:
        data = json.load(file)
    _fields(RadioSettings, data, "config")
    for name, cls in (("rx", RXSettings), ("tx", DeviceSettings)):
        direction = data[name]
        _fields(cls, direction, name)
        serial = direction["serial"]
        if not re.fullmatch(r"[0-9a-fA-F]{32}", serial):
            raise ValueError(f"{name}.serial must be the full 32-digit hexadecimal serial")
        direction["serial"] = serial.lower()
        data[name] = cls(**direction)
    settings = RadioSettings(**data)
    if settings.rx.lna_gain_db not in range(0, 41, 8):
        raise ValueError("Invalid RX LNA gain")
    if settings.rx.vga_gain_db not in range(0, 63, 2):
        raise ValueError("Invalid RX VGA gain")
    if settings.tx.vga_gain_db not in range(0, 48):
        raise ValueError("Invalid TX VGA gain")
    _validate_profile(settings)
    return settings
