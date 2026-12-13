"""Veri kaynakları. Hepsi aynı üç metodu sunar: read, write, close.

Simülasyon da gerçek PIC gibi byte üretir; böylece arayüz ikisini ayırt etmez.
"""

import random
import time

import serial
from serial.tools import list_ports

from . import protocol as p

BAUD_RATE = 9600
TELEMETRY_PERIOD = 0.5


class SourceError(Exception):
    """Kullanıcıya gösterilecek bağlantı hatası."""


def available_ports() -> dict[str, str]:
    """Ekranda görünen ad -> port adı (ör. 'COM3 - USB-SERIAL CH340' -> 'COM3')."""
    return {
        f"{port.device} - {port.description}": port.device
        for port in sorted(list_ports.comports())
    }


class SerialSource:
    def __init__(self, port: str):
        try:
            self._serial = serial.Serial(port, BAUD_RATE, timeout=0, write_timeout=0.5)
        except (serial.SerialException, OSError, ValueError) as error:
            raise SourceError(
                f"{port} açılamadı. Kablo takılı mı, portu başka program kullanıyor mu?"
            ) from error

    def read(self) -> bytes:
        try:
            return self._serial.read(self._serial.in_waiting)
        except (serial.SerialException, OSError) as error:
            raise SourceError("Bağlantı koptu. USB kablosunu kontrol edin.") from error

    def write(self, data: bytes) -> None:
        try:
            self._serial.write(data)
        except (serial.SerialException, OSError) as error:
            raise SourceError("Komut gönderilemedi, bağlantı koptu.") from error

    def close(self) -> None:
        try:
            self._serial.close()
        except (serial.SerialException, OSError):
            pass  # Kablo çekilmişse kapatılacak bir şey kalmamıştır.


class SimulatedSource:
    """PIC'in yerine geçer: sera koşullarını ve PIC'teki karar mantığını taklit eder."""

    FAN_ON_TEMPERATURE = 28
    FAN_OFF_TEMPERATURE = 26
    PUMP_ON_SOIL = 90  # yaklaşık %35
    PUMP_OFF_SOIL = 155  # yaklaşık %60

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._next_packet = clock()
        self._commands = p.FrameReader(p.COMMAND_START, p.COMMAND_LENGTH)
        self._temperature = 25.0
        self._soil = 125.0
        self._fan = 0
        self._pump = False
        self._auto = True
        self.water_ok = True
        self.sensor_ok = True

    def read(self) -> bytes:
        now = self._clock()
        output = b""
        while self._next_packet <= now:
            self._next_packet += TELEMETRY_PERIOD
            self._step()
            output += p.encode_telemetry(self._state())
        return output

    def write(self, data: bytes) -> None:
        for _, command, value, _ in self._commands.feed(data):
            if command == p.CMD_MODE:
                self._auto = bool(value)
            elif command == p.CMD_FAN and not self._auto:
                self._fan = value
            elif command == p.CMD_PUMP and not self._auto:
                self._pump = bool(value)

    def close(self) -> None:
        pass

    def _step(self) -> None:
        if self._auto:
            if not self.sensor_ok or self._temperature >= self.FAN_ON_TEMPERATURE:
                self._fan = 200
            elif self._temperature <= self.FAN_OFF_TEMPERATURE:
                self._fan = 0
            if self._soil <= self.PUMP_ON_SOIL:
                self._pump = True
            elif self._soil >= self.PUMP_OFF_SOIL:
                self._pump = False
        if not self.water_ok:
            self._pump = False

        # Dışarısı 33 °C; tam güçte fan içeriyi 21 °C'ye doğru çeker.
        target = 33 - 12 * self._fan / 255
        self._temperature += (target - self._temperature) * 0.03 + random.uniform(-0.1, 0.1)
        self._soil += (3.0 if self._pump else -0.8) + random.uniform(-0.4, 0.4)
        self._soil = min(max(self._soil, 0), 255)

    def _state(self) -> p.Telemetry:
        return p.Telemetry(
            temperature=round(self._temperature),
            soil=round(self._soil),
            fan=self._fan,
            water_ok=self.water_ok,
            pump_on=self._pump,
            auto=self._auto,
            alarm=not self.water_ok or not self.sensor_ok,
            sensor_error=not self.sensor_ok,
        )
