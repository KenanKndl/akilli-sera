import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sera import protocol as p
from sera.sources import SimulatedSource

SAMPLE = p.Telemetry(-5, 0xAA, 200, True, False, True, False, True)


def telemetry_reader():
    return p.FrameReader(p.TELEMETRY_START, p.TELEMETRY_LENGTH)


class ProtocolTest(unittest.TestCase):
    def test_round_trip(self):
        frames = telemetry_reader().feed(p.encode_telemetry(SAMPLE))
        self.assertEqual([p.decode_telemetry(f) for f in frames], [SAMPLE])

    def test_byte_by_byte(self):
        reader = telemetry_reader()
        frames = []
        for byte in p.encode_telemetry(SAMPLE):
            frames += reader.feed(bytes([byte]))
        self.assertEqual(len(frames), 1)

    def test_recovers_when_started_mid_packet(self):
        packet = p.encode_telemetry(SAMPLE)
        frames = telemetry_reader().feed(packet[2:] + packet + packet)
        self.assertEqual(frames, [packet, packet])

    def test_corrupt_packet_is_dropped(self):
        good = p.encode_telemetry(SAMPLE)
        bad = bytearray(good)
        bad[3] ^= 0x01
        reader = telemetry_reader()
        self.assertEqual(reader.feed(bytes(bad) + good), [good])
        self.assertGreater(reader.error_count, 0)

    def test_command_bytes(self):
        self.assertEqual(p.encode_command(p.CMD_FAN, 0xFF), bytes([0x55, 0x46, 0xFF, 0x45]))


class SimulationTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.source = SimulatedSource(clock=lambda: self.now)
        self.reader = telemetry_reader()

    def run_for(self, seconds):
        self.now += seconds
        return [p.decode_telemetry(f) for f in self.reader.feed(self.source.read())]

    def test_automatic_mode_uses_fan_and_pump(self):
        states = self.run_for(300)
        self.assertTrue(any(s.fan > 0 for s in states))
        self.assertTrue(any(s.pump_on for s in states))
        self.assertTrue(all(15 < s.temperature < 35 for s in states))

    def test_manual_commands_only_work_in_manual_mode(self):
        self.source.write(p.encode_command(p.CMD_FAN, 123))
        self.assertNotEqual(self.run_for(1)[-1].fan, 123)
        self.source.write(p.encode_command(p.CMD_MODE, 0))
        self.source.write(p.encode_command(p.CMD_FAN, 123))
        self.source.write(p.encode_command(p.CMD_PUMP, 1))
        state = self.run_for(1)[-1]
        self.assertEqual((state.auto, state.fan, state.pump_on), (False, 123, True))

    def test_pump_stops_without_water(self):
        self.source.write(p.encode_command(p.CMD_MODE, 0))
        self.source.write(p.encode_command(p.CMD_PUMP, 1))
        self.source.water_ok = False
        state = self.run_for(1)[-1]
        self.assertFalse(state.pump_on)
        self.assertTrue(state.alarm)

    def test_missing_sensor_raises_alarm_and_runs_fan(self):
        self.source.sensor_ok = False
        state = self.run_for(1)[-1]
        self.assertTrue(state.sensor_error and state.alarm)
        self.assertGreater(state.fan, 0)


if __name__ == "__main__":
    unittest.main()
