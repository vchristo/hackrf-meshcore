"""Coordinate the independent radio components for Phase 2."""

from threading import RLock

from .configuration import DEFAULT_CONFIG, load_config
from .hackrf_rx import HackRFRX
from .hackrf_tx import HackRFTX


class MeshCoreModule:
    def __init__(self, config_path=DEFAULT_CONFIG, *, simulated_rx=None, simulated_tx=None):
        self.settings = load_config(config_path)
        self._rx = HackRFRX(self.settings) if simulated_rx is None else simulated_rx
        self._tx = None
        if simulated_tx is not None:
            if simulated_rx is None:
                raise ValueError("TX simulation requires a simulated RX device")
            self._tx = HackRFTX(self.settings.tx, simulated_tx)
        self._lock = RLock()
        self._started = False

    def start(self):
        with self._lock:
            if self.settings.rx.enabled:
                self._rx.start()
            self._started = True

    def stop(self):
        with self._lock:
            self._started = False
            if self.settings.rx.enabled:
                self._rx.stop()

    def read_iq(self, timeout=1.0):
        return self._rx.read_iq(timeout) if self.settings.rx.enabled else None

    def send_iq(self, iq):
        with self._lock:
            if self._tx is None:
                raise PermissionError("Physical TX is blocked. Use an explicit simulation.")
            if not self.settings.tx.enabled:
                raise PermissionError("TX is disabled")
            if not self._started:
                raise RuntimeError("Start the module before sending")
            if self.settings.shared_radio and self._rx.running:
                try:
                    self._rx.stop()
                    return self._tx.send(iq)
                finally:
                    self._rx.start()
            return self._tx.send(iq)

    def get_status(self):
        with self._lock:
            return {
                "started": self._started,
                "rx_running": self._rx.running,
                "shared_radio": self.settings.shared_radio,
                "tx_enabled": self.settings.tx.enabled,
                "tx_simulated": self._tx is not None,
                "physical_tx_available": False,
            }
