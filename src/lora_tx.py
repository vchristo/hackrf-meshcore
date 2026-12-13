"""Produce LoRa baseband samples using gr-lora_sdr, without a radio sink."""

from threading import Event

import numpy as np
import pmt
from gnuradio import gr, lora_sdr


class _FrameSink(gr.sync_block):
    def __init__(self):
        super().__init__("LoRa IQ collector", in_sig=[np.complex64], out_sig=None)
        self.ready = Event()
        self.samples = None
        self._length = None
        self._parts = []
        self._received = 0

    def work(self, input_items, output_items):
        samples = input_items[0]
        if self._length is None:
            tags = self.get_tags_in_window(0, 0, len(samples), pmt.intern("frame_len"))
            if not tags:
                return len(samples)
            samples = samples[tags[0].offset - self.nitems_read(0):]
            self._length = pmt.to_long(tags[0].value)
        remaining = self._length - self._received
        if remaining:
            part = samples[:remaining].copy()
            self._parts.append(part)
            self._received += len(part)
            if self._received == self._length:
                self.samples = np.concatenate(self._parts)
                self.ready.set()
        return len(input_items[0])


def modulate(payload, settings, *, timeout=5.0):
    """Return one frame as complex64 IQ at the configured modem rate."""
    if not isinstance(payload, bytes) or not 2 <= len(payload) <= 255:
        raise ValueError("LoRa payload must contain 2 to 255 bytes")
    cr = int(settings.coding_rate.split(":")[1]) - 4
    whitening = lora_sdr.whitening(True, False, ",", "packet_len")
    sink = _FrameSink()
    flow = gr.top_block()
    flow.connect(
        whitening,
        lora_sdr.header(not settings.explicit_header, settings.payload_crc, cr),
        lora_sdr.add_crc(settings.payload_crc),
        lora_sdr.hamming_enc(cr, settings.spreading_factor),
        lora_sdr.interleaver(cr, settings.spreading_factor, int(settings.ldro),
                            settings.bandwidth_hz),
        lora_sdr.gray_demap(settings.spreading_factor),
        lora_sdr.modulate(settings.spreading_factor, settings.modem_sample_rate_hz,
                          settings.bandwidth_hz, [settings.sync_word],
                          settings.tx_padding_samples, settings.preamble_symbols),
        sink,
    )
    flow.start()
    try:
        # Hex is the upstream whitening block's binary-safe PMT input mode.
        whitening.to_basic_block()._post(pmt.intern("msg"), pmt.intern(payload.hex()))
        if not sink.ready.wait(timeout):
            raise TimeoutError("gr-lora_sdr did not complete the IQ frame")
        return sink.samples
    finally:
        flow.stop()
        flow.wait()


def encode_radio_iq(samples, settings):
    """Interpolate modem IQ and quantize for the HackRF signed I/Q format."""
    from scipy.signal import resample_poly

    ratio = settings.radio_sample_rate_hz // settings.modem_sample_rate_hz
    interpolated = resample_poly(samples, ratio, 1)
    iq = np.empty((len(interpolated), 2), dtype=np.int8)
    iq[:, 0] = np.clip(np.rint(interpolated.real * 96), -128, 127)
    iq[:, 1] = np.clip(np.rint(interpolated.imag * 96), -128, 127)
    return iq.tobytes()
