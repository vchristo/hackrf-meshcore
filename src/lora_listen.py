"""Listen for LoRa frames using only the configured HackRF RX."""

import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
from time import monotonic

import numpy as np
from gnuradio import filter, gr
from gnuradio.fft import window
from gnuradio.filter import firdes

from .configuration import DEFAULT_CONFIG, load_config
from .hackrf_rx import HackRFRX
from .lora_rx import connect_decoder


class _HackRFSource(gr.sync_block):
    def __init__(self, radio, seconds):
        super().__init__("HackRF RX IQ", in_sig=None, out_sig=[np.complex64])
        self.radio = radio
        self.deadline = monotonic() + seconds
        self.pending = np.empty(0, dtype=np.int8)
        self.received_bytes = 0

    def work(self, input_items, output_items):
        if not len(self.pending):
            while monotonic() < self.deadline:
                data = self.radio.read_iq(timeout=0.1)
                if data:
                    self.pending = np.frombuffer(data, dtype=np.int8)
                    self.received_bytes += len(data)
                    break
            else:
                return -1
        output = output_items[0]
        size = min(len(output), len(self.pending) // 2)
        output[:size].real = self.pending[:size * 2:2] / np.float32(128)
        output[:size].imag = self.pending[1:size * 2:2] / np.float32(128)
        self.pending = self.pending[size * 2:]
        return size


def listen(settings, seconds, on_frame):
    if not settings.rx.enabled:
        raise ValueError("RX is disabled in the configuration")
    if not 0 < seconds < float("inf"):
        raise ValueError("Duration must be positive and finite")

    # Keep the wanted channel away from the HackRF DC spur.
    offset_hz = settings.modem_sample_rate_hz // 2
    radio = HackRFRX(replace(settings, frequency_hz=settings.frequency_hz - offset_hz))
    flow = gr.top_block()
    source = _HackRFSource(radio, seconds)
    decimation = settings.radio_sample_rate_hz // settings.modem_sample_rate_hz
    taps = firdes.low_pass(1, settings.radio_sample_rate_hz,
                           settings.bandwidth_hz * 0.75, settings.bandwidth_hz * 0.25,
                           window.WIN_HAMMING)
    channel = filter.freq_xlating_fir_filter_ccc(
        decimation, taps, offset_hz, settings.radio_sample_rate_hz,
    )
    flow.connect(source, channel)
    sink = connect_decoder(flow, channel, settings, on_frame)
    radio.start()
    try:
        source.deadline = monotonic() + seconds
        flow.run()
    finally:
        radio.stop()
    return source.received_bytes, radio.dropped_blocks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=str, default=DEFAULT_CONFIG)
    parser.add_argument("--seconds", type=float, default=120)
    args = parser.parse_args()
    settings = load_config(args.config)
    counts = {"valid": 0, "invalid": 0, "absent": 0}

    def show(frame):
        crc = {True: "valid", False: "invalid", None: "absent"}[frame.crc_valid]
        counts[crc] += 1
        print(json.dumps({
            "utc": datetime.now(timezone.utc).isoformat(),
            "payload_hex": frame.payload.hex(),
            "crc": crc,
            "rssi_dbm": None,
            "snr_db": None,
        }), flush=True)

    print(json.dumps({
        "profile": settings.profile, "frequency_hz": settings.frequency_hz,
        "duration_s": args.seconds, "rx_serial": settings.rx.serial,
    }), flush=True)
    received, dropped = listen(settings, args.seconds, show)
    print(json.dumps({
        "counts": counts, "iq_bytes": received, "dropped_iq_blocks": dropped,
    }), flush=True)


if __name__ == "__main__":
    main()
