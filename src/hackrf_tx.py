"""Independent simulated and dedicated physical HackRF TX backends."""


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


PHYSICAL_TX_SERIAL = "000000000000000015a863dc2661bc87"


class PhysicalHackRFTX:
    """Submit one finite IQ burst to the dedicated HackRF via hackrf_transfer."""

    def __init__(self, settings):
        self._settings = settings

    def check_enabled(self):
        settings = self._settings
        if not settings.tx.enabled:
            raise PermissionError("Physical TX is disabled in the JSON configuration (tx.enabled)")
        if settings.tx.serial != PHYSICAL_TX_SERIAL or settings.tx.serial == settings.rx.serial:
            raise PermissionError("Physical TX is restricted to the dedicated HackRF ending 61bc87")

    def send(self, iq):
        self.check_enabled()
        if not isinstance(iq, bytes) or len(iq) < 2 or len(iq) % 2:
            raise ValueError("TX requires a non-empty sequence of complete I/Q pairs")

        from pathlib import Path
        import subprocess
        from tempfile import TemporaryDirectory

        settings = self._settings
        with TemporaryDirectory(prefix="meshcore-tx-") as directory:
            path = Path(directory) / "frame.iq"
            path.write_bytes(iq)
            subprocess.run(
                ["/usr/bin/hackrf_transfer", "-d", PHYSICAL_TX_SERIAL,
                 "-t", str(path), "-n", str(len(iq) // 2),
                 "-f", str(settings.frequency_hz), "-s", str(settings.radio_sample_rate_hz),
                 "-b", str(settings.baseband_filter_hz), "-p", "0",
                 "-a", str(int(settings.tx.rf_amp_enabled)), "-x", str(settings.tx.vga_gain_db)],
                check=True,
                timeout=10,
            )
        return len(iq) // 2
