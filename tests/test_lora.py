from dataclasses import replace
import unittest

import numpy as np

from src.configuration import load_config
from src.lora_rx import LoRaFrame, demodulate
from src.lora_tx import modulate


class LoRaTests(unittest.TestCase):
    def test_binary_frames_in_both_profiles(self):
        initial = load_config()
        other = replace(initial, profile="portugal_868", frequency_hz=869618750,
                        spreading_factor=7, preamble_symbols=32)
        payload = bytes(range(254)) + b"\xff"
        random = np.random.default_rng(433)
        for settings in (initial, other):
            with self.subTest(profile=settings.profile):
                symbol = settings.modem_sample_rate_hz // settings.bandwidth_hz
                guard = np.zeros(3 * (symbol << settings.spreading_factor), np.complex64)
                samples = np.concatenate((guard, modulate(payload, settings), guard))
                time = np.arange(len(samples)) / settings.modem_sample_rate_hz
                noise = 0.02 * (random.standard_normal(len(samples))
                                + 1j * random.standard_normal(len(samples)))
                samples = (samples * np.exp(2j * np.pi * 600 * time) + noise).astype(np.complex64)
                self.assertEqual(demodulate(samples, settings), [LoRaFrame(payload, True)])

    def test_bad_crc_is_reported_with_its_payload(self):
        import pmt
        from gnuradio import blocks, gr, lora_sdr

        from src.lora_rx import _PayloadSink

        tag = gr.tag_t()
        tag.offset = 0
        tag.key = pmt.intern("frame_info")
        tag.value = pmt.to_pmt({"pay_len": 2, "crc": 1})
        payload = b"\x00\xff"
        source = blocks.vector_source_b([*payload, 0, 0], False, 1, [tag])
        frames = []
        sink = _PayloadSink(frames.append)
        flow = gr.top_block()
        flow.connect(source, lora_sdr.crc_verif(0, False), sink)
        flow.run()
        self.assertEqual(frames, [LoRaFrame(payload, False)])

    def test_hackrf_iq_quantization_preserves_meshcore_frame(self):
        from scipy.signal import resample_poly

        from src.lora_tx import encode_radio_iq
        from src.meshcore_protocol import decode_packet, encode_message

        settings = load_config()
        payload = encode_message("Teste de IQ", "HackRF")
        modem = modulate(payload, settings)
        radio = np.frombuffer(encode_radio_iq(modem, settings), dtype=np.int8).reshape(-1, 2)
        ratio = settings.radio_sample_rate_hz // settings.modem_sample_rate_hz
        self.assertEqual(len(radio), len(modem) * ratio)
        complex_samples = (radio[:, 0].astype(np.float32) + 1j * radio[:, 1]) / 96
        guard = np.zeros(12288, dtype=np.complex64)
        recovered = demodulate(
            np.concatenate((guard, resample_poly(complex_samples, 1, ratio), guard)), settings,
        )
        self.assertEqual(recovered, [LoRaFrame(payload, True)])
        self.assertEqual(decode_packet(recovered[0].payload)["text"], "HackRF: Teste de IQ")
