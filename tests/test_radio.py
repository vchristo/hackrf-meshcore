import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.configuration import DEFAULT_CONFIG, load_config
from src.meshcore_module import MeshCoreModule


class SimulatedRX:
    def __init__(self, events):
        self.events = events
        self.running = False

    def start(self):
        if not self.running:
            self.events.append("rx start")
            self.running = True

    def stop(self):
        if self.running:
            self.events.append("rx stop")
            self.running = False


class RadioTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "radio.json"
        self.data = json.loads(DEFAULT_CONFIG.read_text())
        self.events = []
        self.rx = SimulatedRX(self.events)

    def save(self):
        self.path.write_text(json.dumps(self.data))
        return self.path

    def simulation(self, sink=None):
        return MeshCoreModule(
            self.save(),
            simulated_rx=self.rx,
            simulated_tx=self.events.append if sink is None else sink,
        )

    def test_default_tx_disabled_leaves_rx_running(self):
        radio = self.simulation()
        radio.start()
        with self.assertRaises(PermissionError):
            radio.send_iq(b"\x00\x01")
        self.assertEqual(self.events, ["rx start"])

    def test_disabled_config_blocks_physical_tx(self):
        self.data["rx"]["enabled"] = False
        radio = MeshCoreModule(self.save())
        radio.start()
        with self.assertRaises(PermissionError):
            radio.send_iq(b"\x00\x01")
        self.assertFalse(radio.get_status()["physical_tx_available"])
        self.assertFalse(radio.get_status()["rx_running"])
        radio.stop()

    def test_rx_serial_cannot_transmit_even_when_tx_enabled(self):
        self.data["tx"].update(enabled=True, serial=self.data["rx"]["serial"])
        radio = MeshCoreModule(self.save())
        with patch("subprocess.run") as process:
            with self.assertRaises(PermissionError):
                radio.send_iq(b"\x00\x01")
            process.assert_not_called()

    def test_enabled_physical_tx_selects_only_the_full_dedicated_serial(self):
        self.data["tx"]["enabled"] = True
        radio = MeshCoreModule(self.save())
        with patch("subprocess.run") as process:
            self.assertEqual(radio.send_iq(b"\x00\x01"), 1)
            command = process.call_args.args[0]
            self.assertEqual(command[:3], ["/usr/bin/hackrf_transfer", "-d",
                                           "000000000000000015a863dc2661bc87"])
            self.assertIn("-n", command)
            self.assertNotIn(self.data["rx"]["serial"], command)

    def test_shared_serial_pauses_rx_and_restores_it(self):
        self.data["tx"].update(enabled=True, serial=self.data["rx"]["serial"])
        radio = self.simulation()
        radio.start()
        self.assertEqual(radio.send_iq(b"\x00\x01"), 1)
        self.assertEqual(self.events, ["rx start", "rx stop", b"\x00\x01", "rx start"])
        radio.stop()
        self.assertFalse(radio.get_status()["rx_running"])

    def test_shared_serial_restores_rx_after_failed_send(self):
        def fail(_):
            raise OSError("simulated failure")

        self.data["tx"].update(enabled=True, serial=self.data["rx"]["serial"])
        radio = self.simulation(fail)
        radio.start()
        with self.assertRaises(OSError):
            radio.send_iq(b"\x00\x01")
        self.assertTrue(radio.get_status()["rx_running"])

    def test_distinct_serials_leave_simulated_rx_running(self):
        self.data["tx"]["enabled"] = True
        radio = self.simulation()
        radio.start()
        radio.send_iq(b"\x00\x01")
        self.assertEqual(self.events, ["rx start", b"\x00\x01"])

    def test_868_profile(self):
        self.data.update(
            profile="portugal_868", frequency_hz=869618750,
            spreading_factor=7, preamble_symbols=32,
        )
        self.assertEqual(load_config(self.save()).preamble_symbols, 32)
        self.data["preamble_symbols"] = 16
        with self.assertRaises(ValueError):
            load_config(self.save())

    def test_rejects_short_serial_and_non_boolean_switch(self):
        self.data["tx"]["serial"] = "0"
        with self.assertRaises(ValueError):
            load_config(self.save())
        self.data["tx"].update(serial="0" * 32, enabled=1)
        with self.assertRaises(ValueError):
            load_config(self.save())


if __name__ == "__main__":
    unittest.main()
