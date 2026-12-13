"""Haberleşme sayfası: paket sayaçları, paket yapısı (son paket byte byte) ve paket akışı.

Paket biçimi docs/protokol.md ile aynıdır. Buradaki amaç, PC ile PIC arasında ne gidip
geldiğini çözülmüş hâliyle göstermek: her byte'ın adı, değeri ve anlamı.
"""

from datetime import datetime

import customtkinter as ctk

from . import protocol as p
from .theme import (
    BODY,
    CAPTION,
    LIGHT,
    NAVY,
    NAVY_FAINT,
    NAVY_LIGHT,
    NAVY_SOFT,
    PINK,
    SPACE,
    TEAL,
    TEXT,
    TEXT_MUTED,
    TITLE,
    WHITE,
)
from .widgets import RADIUS, Readout, body_font, label

LOG_LINES = 200
HEX_WIDTH = len("AA AA AA AA AA AA")

TELEMETRY_FIELDS = ("başlangıç", "sıcaklık", "nem", "fan", "durum", "sağlama")
COMMAND_FIELDS = ("başlangıç", "komut", "değer", "sağlama")
STATUS_BITS = (
    (p.FLAG_WATER, "su var"),
    (p.FLAG_PUMP, "pompa"),
    (p.FLAG_AUTO, "otomatik"),
    (p.FLAG_ALARM, "alarm"),
    (p.FLAG_SENSOR_ERROR, "sensör yok"),
)
COMMAND_NAMES = {p.CMD_MODE: "mod", p.CMD_FAN: "fan hızı", p.CMD_PUMP: "pompa"}


def describe_telemetry(t: p.Telemetry) -> str:
    temperature = "sensör yok" if t.sensor_error else f"{t.temperature} °C"
    parts = [temperature, f"nem %{t.soil_percent}", f"fan %{t.fan_percent}",
             "pompa açık" if t.pump_on else "pompa kapalı",
             "su var" if t.water_ok else "su yok",
             "oto" if t.auto else "manuel"]
    if t.alarm:
        parts.append("ALARM")
    return " · ".join(parts)


def describe_command(command: int, value: int) -> str:
    if command == p.CMD_MODE:
        return "otomatik" if value else "manuel"
    if command == p.CMD_FAN:
        return f"%{round(value * 100 / 255)}"
    if command == p.CMD_PUMP:
        return "aç" if value else "kapat"
    return str(value)


class ByteCell(ctk.CTkFrame):
    """Paketin bir byte'ı: sırası ve adı, hex değeri, anlamı."""

    def __init__(self, master, index: int, name: str):
        super().__init__(master, fg_color=LIGHT, corner_radius=RADIUS)
        inset = SPACE + SPACE // 2
        label(self, f"{index} · {name}", CAPTION).pack(anchor="w", padx=inset, pady=(inset, 0))
        self._hex = label(self, "--", 22, NAVY_LIGHT, heading=True)
        self._hex.pack(anchor="w", padx=inset, pady=(2, 0))
        self._meaning = label(self, " ", CAPTION)
        self._meaning.pack(anchor="w", padx=inset, pady=(2, inset))

    def show(self, byte: int | None, meaning: str = "", color: str = TEXT_MUTED) -> None:
        if byte is None:
            self._hex.configure(text="--", text_color=NAVY_LIGHT)
            self._meaning.configure(text=" ", text_color=TEXT_MUTED)
        else:
            self._hex.configure(text=f"{byte:02X}", text_color=NAVY)
            self._meaning.configure(text=meaning or " ", text_color=color)


class LinkPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(6, weight=1)

        # Sayaçlar
        strip = ctk.CTkFrame(self, fg_color="transparent")
        strip.grid(row=0, column=0, sticky="ew")
        self._received = Readout(strip, "Alınan paket", "telemetri, 500 ms'de bir", first=True)
        self._sent = Readout(strip, "Gönderilen komut", "kontrol panelinden")
        self._bad = Readout(strip, "Bozuk paket", "sağlaması tutmayan")
        self._age = Readout(strip, "Son paket", "önce geldi")
        self._readouts = (self._received, self._sent, self._bad, self._age)
        for column, readout in enumerate(self._readouts):
            strip.grid_columnconfigure(column, weight=1, uniform="counters")
            readout.grid(row=0, column=column, sticky="nsew")

        # Paket yapısı
        heading = ctk.CTkFrame(self, fg_color="transparent")
        heading.grid(row=1, column=0, sticky="ew", pady=(4 * SPACE, 2 * SPACE))
        label(heading, "Paket yapısı", TITLE, TEXT, heading=True).pack(side="left")
        label(heading, "9600 baud, 8N1 · sağlama: başlangıç hariç byte'ların toplamının alt 8 biti",
              CAPTION).pack(side="right", pady=(SPACE // 2, 0))

        self._telemetry_cells = self._packet_row(2, "Telemetri", "PIC → PC · 6 byte · 500 ms'de bir", TELEMETRY_FIELDS)
        self._bits = self._bit_row(3)
        self._command_cells = self._packet_row(4, "Komut", "PC → PIC · 4 byte · son gönderilen", COMMAND_FIELDS)

        # Paket akışı
        flow = ctk.CTkFrame(self, fg_color="transparent")
        flow.grid(row=5, column=0, sticky="ew", pady=(2 * SPACE, SPACE))
        label(flow, "Paket akışı", TITLE, TEXT, heading=True).pack(side="left")
        label(flow, f"son {LOG_LINES} satır · RX gelen, TX giden", CAPTION).pack(side="right", pady=(SPACE // 2, 0))

        box = ctk.CTkFrame(self, fg_color=WHITE, border_width=1, border_color=NAVY_FAINT, corner_radius=RADIUS)
        box.grid(row=6, column=0, sticky="nsew")
        header = f"{'saat':<10}{'yön':<5}{'byte':<{HEX_WIDTH + 3}}anlamı"
        label(box, header, CAPTION, NAVY_LIGHT).pack(anchor="w", padx=2 * SPACE - 2, pady=(SPACE + 4, 0))
        self._log = ctk.CTkTextbox(
            box,
            fg_color=WHITE,
            border_width=0,
            corner_radius=RADIUS,
            text_color=TEXT_MUTED,
            scrollbar_button_color=NAVY_FAINT,
            scrollbar_button_hover_color=NAVY_LIGHT,
            font=body_font(CAPTION),
            wrap="none",
            state="disabled",
        )
        self._log.pack(fill="both", expand=True, padx=SPACE // 2, pady=(0, SPACE // 2))
        self._log.tag_config("rx", foreground=NAVY_SOFT)
        self._log.tag_config("tx", foreground=NAVY)
        self._log.tag_config("error", foreground=PINK)
        self._log.tag_config("info", foreground=NAVY_LIGHT)

    def _packet_row(self, row: int, name: str, detail: str, fields) -> list[ByteCell]:
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 2 * SPACE))
        title = ctk.CTkFrame(frame, fg_color="transparent")
        title.grid(row=0, column=0, columnspan=len(TELEMETRY_FIELDS), sticky="w", pady=(0, SPACE))
        label(title, name, BODY, TEXT, heading=True).pack(side="left")
        label(title, detail, CAPTION).pack(side="left", padx=(SPACE + SPACE // 2, 0), pady=(2, 0))
        cells = []
        # Komut satırı da 6 sütunluk ızgarayı kullanır: kutular telemetrininkilerle hizalı durur.
        for column in range(len(TELEMETRY_FIELDS)):
            frame.grid_columnconfigure(column, weight=1, uniform="bytes")
        for column, field in enumerate(fields):
            cell = ByteCell(frame, column, field)
            cell.grid(row=1, column=column, sticky="ew", padx=(0 if column == 0 else SPACE, 0))
            cells.append(cell)
        return cells

    def _bit_row(self, row: int) -> list[ctk.CTkLabel]:
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.grid(row=row, column=0, sticky="w", pady=(0, 2 * SPACE))
        label(frame, "durum byte'ı:", CAPTION).pack(side="left", padx=(0, 2 * SPACE))
        bits = []
        for mask, name in STATUS_BITS:
            bit = mask.bit_length() - 1
            item = label(frame, f"○ bit{bit} {name}", CAPTION, NAVY_LIGHT)
            item.pack(side="left", padx=(0, 3 * SPACE))
            bits.append(item)
        return bits

    # --- Dışarıdan çağrılanlar ---

    def reset(self) -> None:
        for cell in self._telemetry_cells + self._command_cells:
            cell.show(None)
        for item, (mask, name) in zip(self._bits, STATUS_BITS):
            item.configure(text=f"○ bit{mask.bit_length() - 1} {name}", text_color=NAVY_LIGHT)
        for readout in self._readouts:
            readout.clear()

    def set_counters(self, received: int, sent: int, bad: int) -> None:
        self._received.show(str(received))
        self._sent.show(str(sent))
        self._bad.show(str(bad), PINK if bad else TEXT)

    def set_age(self, seconds: float | None) -> None:
        if seconds is None:
            self._age.clear()
        else:
            late = seconds > 1.0
            self._age.show(f"{seconds:.1f} sn".replace(".", ","), PINK if late else TEXT)

    def telemetry(self, frame: bytes, t: p.Telemetry) -> None:
        start, temperature, soil, fan, flags, check = frame
        cells = self._telemetry_cells
        cells[0].show(start, "sabit")
        if t.sensor_error:
            cells[1].show(temperature, "eski değer", PINK)
        else:
            cells[1].show(temperature, f"{t.temperature} °C")
        cells[2].show(soil, f"%{t.soil_percent}")
        cells[3].show(fan, f"%{t.fan_percent}")
        cells[4].show(flags, f"{flags:08b}"[:4] + " " + f"{flags:08b}"[4:])
        cells[5].show(check, "doğru", TEAL)
        for item, (mask, name) in zip(self._bits, STATUS_BITS):
            on = bool(flags & mask)
            alarm_bit = mask in (p.FLAG_ALARM, p.FLAG_SENSOR_ERROR)
            color = (PINK if alarm_bit else TEAL) if on else NAVY_LIGHT
            item.configure(text=f"{'●' if on else '○'} bit{mask.bit_length() - 1} {name}", text_color=color)
        self._write("RX", frame, describe_telemetry(t), "rx")

    def command(self, packet: bytes) -> None:
        start, command, value, check = packet
        cells = self._command_cells
        cells[0].show(start, "sabit")
        cells[1].show(command, f"'{chr(command)}' · {COMMAND_NAMES.get(command, '?')}")
        cells[2].show(value, describe_command(command, value))
        cells[3].show(check, "doğru", TEAL)
        name = COMMAND_NAMES.get(command, chr(command))
        self._write("TX", packet, f"{name} → {describe_command(command, value)}", "tx")

    def error(self, text: str) -> None:
        self._write("!!", b"", text, "error")

    def info(self, text: str) -> None:
        self._write("--", b"", text, "info")

    def _write(self, direction: str, data: bytes, meaning: str, tag: str) -> None:
        line = f"{datetime.now():%H:%M:%S}  {direction:<5}{data.hex(' ').upper():<{HEX_WIDTH + 3}}{meaning}\n"
        self._log.configure(state="normal")
        self._log.insert("end", line, tag)
        extra = int(self._log.index("end-1c").split(".")[0]) - 1 - LOG_LINES
        if extra > 0:
            self._log.delete("1.0", f"{extra + 1}.0")
        self._log.configure(state="disabled")
        self._log.see("end")
