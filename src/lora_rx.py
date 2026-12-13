"""Decode LoRa PHY frames from GNU Radio complex streams."""

from dataclasses import dataclass

import numpy as np
import pmt
from gnuradio import blocks, gr, lora_sdr


@dataclass(frozen=True)
class LoRaFrame:
    payload: bytes
    crc_valid: bool | None


class _PayloadSink(gr.sync_block):
    def __init__(self, on_frame):
        super().__init__("LoRa payload collector", in_sig=[np.uint8], out_sig=None)
        self._on_frame = on_frame
        self._payload = bytearray()
        self._length = 0
        self._crc_valid = None

    def _append(self, data):
        if self._length:
            self._payload.extend(data[:self._length - len(self._payload)].tobytes())
            if len(self._payload) == self._length:
                self._on_frame(LoRaFrame(bytes(self._payload), self._crc_valid))
                self._length = 0

    def work(self, input_items, output_items):
        data = input_items[0]
        tags = self.get_tags_in_window(0, 0, len(data), pmt.intern("frame_info"))
        position = 0
        for tag in tags:
            offset = tag.offset - self.nitems_read(0)
            self._append(data[position:offset])
            info = pmt.to_python(tag.value)
            self._payload.clear()
            self._length = int(info["pay_len"])
            self._crc_valid = info.get("crc_valid") if info["crc"] else None
            position = offset
        self._append(data[position:])
        return len(data)


def connect_decoder(flow, source, settings, on_frame):
    """Attach the LoRa receiver. Keep the returned Python sink alive while running."""
    implicit = not settings.explicit_header
    cr = int(settings.coding_rate.split(":")[1]) - 4
    sync = lora_sdr.frame_sync(
        settings.frequency_hz, settings.bandwidth_hz, settings.spreading_factor,
        implicit, [settings.sync_word],
        settings.modem_sample_rate_hz // settings.bandwidth_hz,
        settings.preamble_symbols,
    )
    header = lora_sdr.header_decoder(implicit, cr, 255, settings.payload_crc,
                                     int(settings.ldro), False)
    sink = _PayloadSink(on_frame)
    flow.connect(
        source, sync, lora_sdr.fft_demod(False, True), lora_sdr.gray_mapping(False),
        lora_sdr.deinterleaver(False), lora_sdr.hamming_dec(False), header,
        lora_sdr.dewhitening(), lora_sdr.crc_verif(0, False),
        sink,
    )
    flow.msg_connect((header, "frame_info"), (sync, "frame_info"))
    return sink


def demodulate(samples, settings):
    """Decode a finite array of baseband samples at the configured modem rate."""
    frames = []
    flow = gr.top_block()
    # GNU Radio 3.10.1 needs a Python reference to the custom block during run().
    sink = connect_decoder(flow, blocks.vector_source_c(samples, False), settings, frames.append)
    flow.run()
    return frames
