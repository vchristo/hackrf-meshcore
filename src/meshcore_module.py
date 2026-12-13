"""Coordinate independent MeshCore radio and protocol components."""

from threading import RLock

from .configuration import DEFAULT_CONFIG, load_config
from .hackrf_rx import HackRFRX
from .hackrf_tx import HackRFTX, PHYSICAL_TX_SERIAL, PhysicalHackRFTX


class MeshCoreModule:
    def __init__(self, config_path=DEFAULT_CONFIG, *, simulated_rx=None, simulated_tx=None):
        self.settings = load_config(config_path)
        self._rx = HackRFRX(self.settings) if simulated_rx is None else simulated_rx
        self._tx = None
        self._physical_tx = PhysicalHackRFTX(self.settings)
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
                return self._physical_tx.send(iq)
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

    def send_message(self, text, sender, channel="Public"):
        with self._lock:
            if self._tx is None:
                self._physical_tx.check_enabled()

            from .lora_tx import encode_radio_iq, modulate
            from .meshcore_protocol import encode_message

            payload = encode_message(text, sender, channel)
            iq = encode_radio_iq(modulate(payload, self.settings), self.settings)
            return self.send_iq(iq)

    def receive_message(self, frame, channels=("Public",)):
        from .meshcore_protocol import decode_packet

        if frame.crc_valid is not True:
            return None
        return decode_packet(frame.payload, channels)

    def get_status(self):
        with self._lock:
            return {
                "started": self._started,
                "rx_running": self._rx.running,
                "shared_radio": self.settings.shared_radio,
                "tx_enabled": self.settings.tx.enabled,
                "tx_simulated": self._tx is not None,
                "physical_tx_available": (
                    self._tx is None and self.settings.tx.enabled
                    and self.settings.tx.serial == PHYSICAL_TX_SERIAL
                    and not self.settings.shared_radio
                ),
            }
