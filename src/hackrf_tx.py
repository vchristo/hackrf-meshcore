"""Simulate TX of already-modulated interleaved signed 8-bit IQ."""


class HackRFTX:
    def __init__(self, settings, sink):
        self._settings = settings
        self._sink = sink

    def send(self, iq: bytes):
        if not self._settings.enabled:
            raise PermissionError("TX is disabled")
        if not isinstance(iq, bytes) or len(iq) < 2 or len(iq) % 2:
            raise ValueError("TX requires a non-empty sequence of complete I/Q pairs")
        self._sink(iq)
        return len(iq) // 2
