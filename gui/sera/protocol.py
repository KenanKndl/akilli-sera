"""PC - PIC paketleri. Tanımı: docs/protokol.md"""

from dataclasses import dataclass

TELEMETRY_START = 0xAA
TELEMETRY_LENGTH = 6
COMMAND_START = 0x55
COMMAND_LENGTH = 4

CMD_MODE = ord("M")
CMD_FAN = ord("F")
CMD_PUMP = ord("P")

FLAG_WATER = 0x01
FLAG_PUMP = 0x02
FLAG_AUTO = 0x04
FLAG_ALARM = 0x08
FLAG_SENSOR_ERROR = 0x10

# PIC'in otomatik mod eşikleri. Paketle gelmezler: firmware/sera.X/sera.inc ile aynı tutulmalı.
FAN_ON_TEMPERATURE = 28  # °C, bu değer ve üstünde fan çalışır
FAN_OFF_TEMPERATURE = 26  # °C, bu değer ve altında fan durur
AUTO_FAN_SPEED = 200  # PWM
PUMP_ON_SOIL = 90  # ham ADC, bu değer ve altında pompa çalışır (~%35)
PUMP_OFF_SOIL = 155  # ham ADC, bu değer ve üstünde pompa durur (~%61)


def soil_percent(raw: int) -> int:
    return round(raw * 100 / 255)


@dataclass(frozen=True)
class Telemetry:
    temperature: int  # °C, -128..127
    soil: int  # ham ADC, 0..255
    fan: int  # PWM, 0..255
    water_ok: bool
    pump_on: bool
    auto: bool
    alarm: bool
    sensor_error: bool = False  # True ise temperature eski değerdir

    @property
    def soil_percent(self) -> int:
        return soil_percent(self.soil)

    @property
    def fan_percent(self) -> int:
        return round(self.fan * 100 / 255)


def checksum(data: bytes) -> int:
    return sum(data) & 0xFF


def encode_telemetry(t: Telemetry) -> bytes:
    flags = (
        FLAG_WATER * t.water_ok
        | FLAG_PUMP * t.pump_on
        | FLAG_AUTO * t.auto
        | FLAG_ALARM * t.alarm
        | FLAG_SENSOR_ERROR * t.sensor_error
    )
    body = bytes([t.temperature & 0xFF, t.soil, t.fan, flags])
    return bytes([TELEMETRY_START]) + body + bytes([checksum(body)])


def encode_command(command: int, value: int) -> bytes:
    body = bytes([command, value])
    return bytes([COMMAND_START]) + body + bytes([checksum(body)])


class FrameReader:
    """Parça parça gelen byte'lardan sağlaması tutan paketleri çıkarır."""

    def __init__(self, start: int, length: int):
        self._start = start
        self._length = length
        self._buffer = bytearray()
        self.error_count = 0

    def feed(self, data: bytes) -> list[bytes]:
        self._buffer += data
        frames = []
        while True:
            index = self._buffer.find(self._start)
            if index < 0:
                self._buffer.clear()
                return frames
            del self._buffer[:index]
            if len(self._buffer) < self._length:
                return frames
            frame = bytes(self._buffer[: self._length])
            if checksum(frame[1:-1]) == frame[-1]:
                frames.append(frame)
                del self._buffer[: self._length]
            else:
                # Başlangıç byte'ı veri içinde de geçebilir: bir byte atla, yeniden ara.
                self.error_count += 1
                del self._buffer[0]


def decode_telemetry(frame: bytes) -> Telemetry:
    _, temperature, soil, fan, flags, _ = frame
    return Telemetry(
        temperature=temperature - 256 if temperature > 127 else temperature,
        soil=soil,
        fan=fan,
        water_ok=bool(flags & FLAG_WATER),
        pump_on=bool(flags & FLAG_PUMP),
        auto=bool(flags & FLAG_AUTO),
        alarm=bool(flags & FLAG_ALARM),
        sensor_error=bool(flags & FLAG_SENSOR_ERROR),
    )
