"""Receive interleaved signed 8-bit IQ from a HackRF selected by serial.

The ctypes transfer structure, callback and device calls were adapted from
hf-radio-pc/hackrf_controller.py with the project owner's authorization.
"""

import ctypes
import ctypes.util
from queue import Empty, Full, Queue
from threading import RLock


class HackRFTransfer(ctypes.Structure):
    _fields_ = [
        ("device", ctypes.c_void_p),
        ("buffer", ctypes.POINTER(ctypes.c_uint8)),
        ("buffer_length", ctypes.c_int),
        ("valid_length", ctypes.c_int),
        ("rx_ctx", ctypes.c_void_p),
        ("tx_ctx", ctypes.c_void_p),
    ]


RXCallback = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(HackRFTransfer))
_HANDLE = ctypes.c_void_p
_UINT32 = ctypes.c_uint32


class HackRFError(RuntimeError):
    pass


class HackRFRX:
    _library_lock = RLock()
    _open_serials = set()

    def __init__(self, settings):
        self._settings = settings
        self._serial = settings.rx.serial
        self._lib = None
        self._device = _HANDLE()
        self._callback = None
        self._queue = None
        self.dropped_blocks = 0

    @property
    def running(self):
        return bool(self._device)

    def start(self):
        with self._library_lock:
            if self.running or not self._settings.rx.enabled:
                return
            if self._serial in self._open_serials:
                raise HackRFError(f"HackRF {self._serial} already in use by this process")
            self._bind()
            if not self._open_serials:
                self._call("hackrf_init")
            self._open_serials.add(self._serial)
            self._queue = Queue(maxsize=8)
            self.dropped_blocks = 0
            try:
                self._call("hackrf_open_by_serial", self._serial.encode("ascii"),
                           ctypes.byref(self._device))
                settings = self._settings
                self._call("hackrf_set_freq", self._device, settings.frequency_hz)
                self._call("hackrf_set_sample_rate", self._device, settings.radio_sample_rate_hz)
                self._call("hackrf_set_baseband_filter_bandwidth", self._device,
                           settings.baseband_filter_hz)
                self._call("hackrf_set_lna_gain", self._device, settings.rx.lna_gain_db)
                self._call("hackrf_set_vga_gain", self._device, settings.rx.vga_gain_db)
                self._call("hackrf_set_amp_enable", self._device, settings.rx.rf_amp_enabled)
                self._callback = RXCallback(self._receive)
                self._call("hackrf_start_rx", self._device, self._callback, None)
            except BaseException:
                self._close()
                raise

    def stop(self):
        with self._library_lock:
            if self.running:
                try:
                    self._call("hackrf_stop_rx", self._device)
                finally:
                    self._close()

    def _close(self):
        try:
            if self._device:
                self._call("hackrf_close", self._device)
        finally:
            self._device = _HANDLE()
            self._callback = None
            self._queue = None
            self._open_serials.remove(self._serial)
            if not self._open_serials:
                self._call("hackrf_exit")

    def read_iq(self, timeout=1.0):
        """Return one IQ block, or None after timeout or while stopped."""
        queue = self._queue
        if queue is not None:
            try:
                data = queue.get(timeout=timeout)
            except Empty:
                return None
            if queue is self._queue:
                return data
        return None

    def _receive(self, transfer_pointer):
        transfer = transfer_pointer.contents
        size = min(transfer.valid_length, transfer.buffer_length) & ~1
        if size > 0 and transfer.buffer:
            try:
                self._queue.put_nowait(ctypes.string_at(transfer.buffer, size))
            except Full:
                self.dropped_blocks += 1
        return 0

    def _bind(self):
        self._lib = ctypes.CDLL(ctypes.util.find_library("hackrf") or "libhackrf.so.0")
        signatures = {
            "hackrf_init": [],
            "hackrf_exit": [],
            "hackrf_open_by_serial": [ctypes.c_char_p, ctypes.POINTER(_HANDLE)],
            "hackrf_close": [_HANDLE],
            "hackrf_set_freq": [_HANDLE, ctypes.c_uint64],
            "hackrf_set_sample_rate": [_HANDLE, ctypes.c_double],
            "hackrf_set_baseband_filter_bandwidth": [_HANDLE, _UINT32],
            "hackrf_set_lna_gain": [_HANDLE, _UINT32],
            "hackrf_set_vga_gain": [_HANDLE, _UINT32],
            "hackrf_set_amp_enable": [_HANDLE, ctypes.c_uint8],
            "hackrf_start_rx": [_HANDLE, RXCallback, _HANDLE],
            "hackrf_stop_rx": [_HANDLE],
        }
        for name, arguments in signatures.items():
            function = getattr(self._lib, name)
            function.argtypes = arguments
            function.restype = ctypes.c_int
        self._lib.hackrf_error_name.argtypes = [ctypes.c_int]
        self._lib.hackrf_error_name.restype = ctypes.c_char_p

    def _call(self, name, *args):
        result = getattr(self._lib, name)(*args)
        if result:
            error = self._lib.hackrf_error_name(result) or b"unknown"
            raise HackRFError(f"{name}: {error.decode('ascii', errors='replace')} ({result})")
