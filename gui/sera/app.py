"""SAGE (Smart Automated Greenhouse Environment) ekranı.

Yerleşim: üstte bağlantı çubuğu; solda iki sekme: "Sera" (çizim, değer şeridi, son 2 dakikanın
zaman çizelgesi) ve "Haberleşme" (link_page.py); sağda durum (bağlantı ve uyarılar tek yerde),
kontrol ve simülasyon. Bölgeler kutularla değil boşluk ve ince çizgilerle ayrılır. Yazı boyutları
ve boşluklar theme.py'deki ölçekten gelir.
"""

import math
import time
import tkinter as tk

import customtkinter as ctk

from . import protocol as p
from .link_page import LinkPage
from .scene import GreenhouseScene
from .sources import SerialSource, SimulatedSource, SourceError, available_ports
from .timeline import Timeline
from .theme import (
    BODY,
    BRAND,
    CAPTION,
    CRITICAL,
    GOOD,
    IDLE,
    LIGHT,
    NAVY,
    NAVY_FAINT,
    NAVY_LIGHT,
    NAVY_SOFT,
    PINK,
    SIDEBAR,
    SPACE,
    SURFACE,
    TEAL,
    TEXT,
    TEXT_MUTED,
    TITLE,
    WHITE,
)
from .widgets import CONTROL_HEIGHT, EMPTY, RADIUS, Picker, Readout, body_font, hairline, heading_font, label, load_fonts

APP_NAME = "SAGE"  # Smart Automated Greenhouse Environment
SIMULATION = "Simülasyon"
MODE_AUTO = "Otomatik"
MODE_MANUAL = "Manuel"

POLL_MS = 50
SLIDER_DELAY_MS = 150
DATA_TIMEOUT = 2.0  # saniye; bu süre paket gelmezse kullanıcı uyarılır
COMMAND_HOLD = 1.5  # saniye; komuttan sonra eski telemetri kontrolleri geri almasın

SIDEBAR_WIDTH = 320
# Pencere sabit boyutlu; ilki ekrana sığmazsa ikincisi.
WINDOW_SIZES = ((1280, 800), (1120, 720))
TAB_GREENHOUSE = "Sera"
TAB_LINK = "Haberleşme"
TABS = (TAB_GREENHOUSE, TAB_LINK)

# Durum bloğunun ikinci satırı, canlı veri yokken: ne olduğu ve ne yapılacağı
DETAIL_DISCONNECTED = "Port seçip Bağlan'a basın."
DETAIL_WAITING = "Değerler PIC'in ilk paketiyle gelir."
DETAIL_NO_DATA = "Kabloyu, portu ve PIC'in çalıştığını kontrol edin."

PUMP_ON_PERCENT = p.soil_percent(p.PUMP_ON_SOIL)
PUMP_OFF_PERCENT = p.soil_percent(p.PUMP_OFF_SOIL)

SWITCH_COLORS = {
    "progress_color": TEAL,
    "fg_color": NAVY_LIGHT,
    "button_color": WHITE,
    "button_hover_color": WHITE,
    "text_color": TEXT,
    "text_color_disabled": NAVY_LIGHT,
}


class SeraApp(ctk.CTk):
    def __init__(self):
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        load_fonts()
        super().__init__(fg_color=SURFACE)
        self.title(APP_NAME)
        self._place_window()

        self._source = None
        self._reader = None
        self._ports: dict[str, str] = {}
        self._connected_to = ""
        self._last_packet = 0.0
        self._hold_until = 0.0
        self._fan_job = None
        self._waiting_for_data = False
        self._water_ok = True
        self._rx_count = 0
        self._tx_count = 0

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._build_header()
        hairline(self).grid(row=1, column=0, sticky="ew")
        body = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0)
        body.grid(row=2, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)
        self._build_main(body)
        hairline(body).grid(row=0, column=1, sticky="ns")
        self._build_sidebar(body)

        self._refresh_ports()
        self._update_counters()
        self._show_disconnected("Bağlı değil")
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_job = self.after(POLL_MS, self._poll)

    # --- Ekranın kurulması ---

    def _place_window(self) -> None:
        """Pencere sabit boyutludur: tasarım tek bir ölçüye göre yapıldı. Ekrana sığmazsa
        küçük ölçü kullanılır. Ekranın ortasına konur."""
        scaling = ctk.ScalingTracker.get_window_scaling(self)
        screen_width, screen_height = self.winfo_screenwidth(), self.winfo_screenheight()
        for width, height in WINDOW_SIZES:
            # Görev çubuğu ve pencere başlığı için pay
            if width * scaling <= screen_width and height * scaling + 120 <= screen_height:
                break
        x = max(0, int((screen_width - width * scaling) / 2))
        y = max(0, int((screen_height - height * scaling) / 2) - 20)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.resizable(False, False)

    def _build_header(self) -> None:
        bar = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0)
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_columnconfigure(2, weight=1)

        brand = ctk.CTkFrame(bar, fg_color="transparent")
        brand.grid(row=0, column=0, padx=(4 * SPACE, 5 * SPACE), pady=2 * SPACE)
        label(brand, APP_NAME, BRAND, TEXT, heading=True).pack(side="left")

        common = {"height": CONTROL_HEIGHT, "corner_radius": RADIUS, "font": body_font()}
        self._port_menu = Picker(bar, [SIMULATION], width=280, **common)
        self._port_menu.grid(row=0, column=3, padx=(0, SPACE))
        self._refresh_button = ctk.CTkButton(
            bar,
            text="Yenile",
            width=88,
            fg_color="transparent",
            hover_color=LIGHT,
            border_width=1,
            border_color=NAVY_FAINT,
            text_color=TEXT,
            text_color_disabled=NAVY_LIGHT,
            command=self._refresh_ports,
            **common,
        )
        self._refresh_button.grid(row=0, column=4, padx=(0, SPACE))
        self._connect_button = ctk.CTkButton(
            bar,
            text="Bağlan",
            width=148,
            fg_color=NAVY,
            hover_color=NAVY_SOFT,
            text_color=WHITE,
            command=self._toggle_connection,
            **{**common, "font": heading_font(BODY)},
        )
        self._connect_button.grid(row=0, column=5, padx=(0, 4 * SPACE))

    def _build_main(self, body) -> None:
        main = ctk.CTkFrame(body, fg_color="transparent")
        main.grid(row=0, column=0, sticky="nsew", padx=4 * SPACE, pady=(SPACE, 2 * SPACE))
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        self._build_tabs(main)
        self._link = LinkPage(main)
        self._pages = {TAB_GREENHOUSE: self._build_greenhouse_page(main), TAB_LINK: self._link}
        for page in self._pages.values():
            page.grid(row=1, column=0, sticky="nsew", pady=(3 * SPACE, 0))
        self._show_tab(TAB_GREENHOUSE)

    def _build_tabs(self, main) -> None:
        """Yazı hâlinde sekmeler; seçilinin altında lacivert çizgi."""
        bar = ctk.CTkFrame(main, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_columnconfigure(len(TABS), weight=1)
        self._tabs = {}
        for column, name in enumerate(TABS):
            button = ctk.CTkButton(
                bar, text=name, width=1, height=CONTROL_HEIGHT, corner_radius=0, border_spacing=0,
                fg_color="transparent", hover_color=SURFACE, text_color=TEXT_MUTED, font=heading_font(BODY),
                command=lambda tab=name: self._show_tab(tab),
            )
            button.grid(row=0, column=column, sticky="w", padx=(0, 4 * SPACE))
            marker = tk.Frame(bar, background=SURFACE, height=2)
            marker.grid(row=1, column=column, sticky="ew", padx=(0, 4 * SPACE))
            self._tabs[name] = (button, marker)
        hairline(bar).grid(row=2, column=0, columnspan=len(TABS) + 1, sticky="ew")

    def _show_tab(self, name: str) -> None:
        for tab, (button, marker) in self._tabs.items():
            active = tab == name
            button.configure(text_color=TEXT if active else TEXT_MUTED)
            marker.configure(background=NAVY if active else SURFACE)
            if active:
                self._pages[tab].grid()
            else:
                self._pages[tab].grid_remove()

    def _build_greenhouse_page(self, main) -> ctk.CTkFrame:
        page = ctk.CTkFrame(main, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)
        # uniform: çizim ve grafik, içeriklerinin istediği boyuta bakılmadan bu oranla paylaşılır.
        page.grid_rowconfigure(1, weight=4, uniform="main")
        page.grid_rowconfigure(4, weight=5, uniform="main")

        self._scene = GreenhouseScene(page, background=SURFACE)
        self._scene.grid(row=1, column=0, sticky="nsew", pady=(0, 2 * SPACE))

        strip = ctk.CTkFrame(page, fg_color="transparent")
        strip.grid(row=2, column=0, sticky="ew")
        self._temperature = Readout(strip, "Sıcaklık", f"fan eşiği {p.FAN_ON_TEMPERATURE} °C", first=True)
        self._soil = Readout(strip, "Toprak nemi", f"pompa eşiği %{PUMP_ON_PERCENT}")
        self._fan = Readout(strip, "Fan")
        self._pump = Readout(strip, "Pompa")
        self._tank = Readout(strip, "Su deposu")
        self._readouts = (self._temperature, self._soil, self._fan, self._pump, self._tank)
        for column, readout in enumerate(self._readouts):
            strip.grid_columnconfigure(column, weight=1, uniform="readouts")
            readout.grid(row=0, column=column, sticky="nsew")

        history = ctk.CTkFrame(page, fg_color="transparent")
        history.grid(row=3, column=0, sticky="ew", pady=(4 * SPACE, 0))
        label(history, "Son 2 dakika", TITLE, TEXT, heading=True).pack(side="left")
        label(history, "imleci bir ana getirin: sağdaki değerler o anı gösterir", CAPTION).pack(
            side="right", pady=(SPACE // 2, 0)
        )
        self._chart = Timeline(page)
        self._chart.grid(row=4, column=0, sticky="nsew", pady=(SPACE, 0))
        return page

    def _build_sidebar(self, body) -> None:
        side = ctk.CTkFrame(body, width=SIDEBAR_WIDTH, fg_color=SIDEBAR, corner_radius=0)
        side.grid(row=0, column=2, sticky="ns")
        side.grid_propagate(False)
        side.grid_columnconfigure(0, weight=1)
        pad = 3 * SPACE
        inner = SIDEBAR_WIDTH - 2 * pad

        self._build_status(side, pad, inner)
        hairline(side).grid(row=1, column=0, sticky="ew")

        # Kontrol
        label(side, "Kontrol", TITLE, TEXT, heading=True).grid(row=2, column=0, sticky="w", padx=pad, pady=(pad, 2 * SPACE))
        self._mode = ctk.CTkSegmentedButton(
            side,
            values=[MODE_AUTO, MODE_MANUAL],
            height=CONTROL_HEIGHT,
            corner_radius=RADIUS,
            font=body_font(),
            fg_color=NAVY_FAINT,
            selected_color=WHITE,
            selected_hover_color=WHITE,
            unselected_color=NAVY_FAINT,
            unselected_hover_color=LIGHT,
            text_color=NAVY,
            text_color_disabled=NAVY_LIGHT,
            command=self._on_mode_changed,
        )
        self._mode.grid(row=3, column=0, sticky="ew", padx=pad)

        fan_row = ctk.CTkFrame(side, fg_color="transparent")
        fan_row.grid(row=4, column=0, sticky="ew", padx=pad, pady=(3 * SPACE, SPACE))
        label(fan_row, "Fan hızı", BODY, TEXT).pack(side="left")
        self._fan_value = label(fan_row, EMPTY, BODY, TEXT, heading=True)
        self._fan_value.pack(side="right")
        self._fan_slider = ctk.CTkSlider(
            side,
            from_=0,
            to=255,
            number_of_steps=255,
            height=18,
            fg_color=NAVY_FAINT,
            progress_color=TEAL,
            button_color=NAVY,
            button_hover_color=NAVY_SOFT,
            command=self._on_fan_moved,
        )
        self._fan_slider.grid(row=5, column=0, sticky="ew", padx=pad - 6)

        self._pump_value = tk.BooleanVar(self, False)
        self._pump_switch = ctk.CTkSwitch(
            side,
            text="Sulama pompası",
            font=body_font(),
            variable=self._pump_value,
            command=self._on_pump_changed,
            **SWITCH_COLORS,
        )
        self._pump_switch.grid(row=6, column=0, sticky="w", padx=pad, pady=(3 * SPACE, 0))
        self._hint = label(side, "", CAPTION, justify="left", wraplength=inner)
        self._hint.grid(row=7, column=0, sticky="ew", padx=pad, pady=(2 * SPACE, 0))

        # Simülasyon: yalnızca simülasyona bağlıyken görünür; su anahtarının ve sensörün yerine geçer.
        self._sim_section = ctk.CTkFrame(side, fg_color="transparent")
        self._sim_section.grid(row=8, column=0, sticky="ew", pady=(pad, 0))
        hairline(self._sim_section).pack(fill="x")
        label(self._sim_section, "Simülasyon", TITLE, TEXT, heading=True).pack(anchor="w", padx=pad, pady=(pad, SPACE))
        label(self._sim_section, "Devredeki anahtarların yerine geçer.", CAPTION).pack(anchor="w", padx=pad)
        self._sim_water_value = tk.BooleanVar(self, True)
        ctk.CTkSwitch(
            self._sim_section,
            text="Depoda su var",
            font=body_font(),
            variable=self._sim_water_value,
            command=self._on_sim_changed,
            **SWITCH_COLORS,
        ).pack(anchor="w", padx=pad, pady=(2 * SPACE, SPACE))
        self._sim_sensor_value = tk.BooleanVar(self, True)
        ctk.CTkSwitch(
            self._sim_section,
            text="Sıcaklık sensörü bağlı",
            font=body_font(),
            variable=self._sim_sensor_value,
            command=self._on_sim_changed,
            **SWITCH_COLORS,
        ).pack(anchor="w", padx=pad)

    def _build_status(self, side, pad: int, inner: int) -> None:
        """Durum: bağlantı, hattın sağlığı ve (yalnızca varsa) sorunlar. Ekranda tek yerde durur."""
        block = ctk.CTkFrame(side, fg_color="transparent")
        block.grid(row=0, column=0, sticky="ew", padx=pad, pady=pad)
        top = ctk.CTkFrame(block, fg_color="transparent")
        top.pack(fill="x")
        self._status_dot = label(top, "●", CAPTION)
        self._status_dot.pack(side="left", padx=(0, SPACE))
        self._status = label(top, "", TITLE, TEXT, heading=True, justify="left", wraplength=inner - 100)
        self._status.pack(side="left")
        ctk.CTkButton(
            top, text="Paketler →", width=1, height=24, border_spacing=0, corner_radius=0,
            fg_color="transparent", hover_color=SIDEBAR, text_color=TEXT_MUTED, font=body_font(CAPTION),
            command=lambda: self._show_tab(TAB_LINK),
        ).pack(side="right")
        self._status_detail = label(block, "", CAPTION, justify="left", wraplength=inner)
        self._status_detail.pack(anchor="w", pady=(SPACE // 2, 0))
        self._alert = label(block, "", BODY, PINK, heading=True, justify="left", wraplength=inner)
        self._detail_text = None  # None: ikinci satır canlı paket bilgisini gösterir

    # --- Bağlantı ---

    def _refresh_ports(self) -> None:
        self._ports = available_ports()
        names = [SIMULATION, *self._ports]
        self._port_menu.set_values(names)

    def _toggle_connection(self) -> None:
        if self._source is None:
            self._connect()
        else:
            self._disconnect("Bağlı değil")

    def _connect(self) -> None:
        name = self._port_menu.get()
        try:
            self._source = SimulatedSource() if name == SIMULATION else SerialSource(self._ports[name])
        except SourceError as error:
            self._show_disconnected(str(error), CRITICAL)
            self._log(f"HATA {error}")
            return
        self._reader = p.FrameReader(p.TELEMETRY_START, p.TELEMETRY_LENGTH)
        self._last_packet = time.monotonic()
        self._hold_until = 0.0
        self._waiting_for_data = False
        self._rx_count = self._tx_count = 0
        self._update_counters()
        self._chart.clear()
        self._link.reset()
        self._connected_to = self._ports.get(name, name)
        self._set_status(f"Bağlı · {self._connected_to}", GOOD, DETAIL_WAITING)
        self._clear_values()
        self._connect_button.configure(text="Bağlantıyı kes")
        self._port_menu.set_state("disabled")
        self._refresh_button.configure(state="disabled")
        if name == SIMULATION:
            self._sim_water_value.set(True)
            self._sim_sensor_value.set(True)
            self._sim_section.grid()
        self._log(f"Bağlandı: {name}")

    def _disconnect(self, message: str, color: str = IDLE) -> None:
        self._cancel_fan_job()
        self._source.close()
        self._source = None
        self._show_disconnected(message, color)
        self._log(message if color == IDLE else f"HATA {message}")

    def _show_disconnected(self, message: str, color: str = IDLE) -> None:
        self._set_status(message, color, DETAIL_DISCONNECTED)
        self._connect_button.configure(text="Bağlan")
        self._port_menu.set_state("normal")
        self._refresh_button.configure(state="normal")
        self._sim_section.grid_remove()
        self._clear_values()

    def _clear_values(self) -> None:
        """Eski değerler canlıymış gibi ekranda kalmasın."""
        self._scene.show(None)
        for readout in self._readouts:
            readout.clear()
        self._show_alert([])
        self._fan_value.configure(text=EMPTY)
        self._fan_slider.set(0)
        self._pump_value.set(False)
        self._mode.configure(state="disabled")
        self._fan_slider.configure(state="disabled", button_color=NAVY_LIGHT, progress_color=NAVY_FAINT)
        self._pump_switch.configure(state="disabled")
        self._hint.configure(text="Kontroller veri gelince açılır.")

    def _set_status(self, text: str, color: str, detail: str | None = None) -> None:
        """detail verilmezse ikinci satır canlı paket bilgisini gösterir (_show_link_health)."""
        self._status_dot.configure(text_color=color)
        self._status.configure(text=text)
        self._detail_text = detail
        if detail is not None:
            self._status_detail.configure(text=detail)

    def _show_link_health(self) -> None:
        if self._detail_text is not None or self._source is None:
            return
        errors = self._reader.error_count if self._reader is not None else 0
        age = f"{time.monotonic() - self._last_packet:.1f}".replace(".", ",")
        text = f"{self._rx_count} paket · {errors} bozuk · {age} sn önce"
        if self._status_detail.cget("text") != text:
            self._status_detail.configure(text=text)

    # --- Gelen veri ---

    def _poll(self) -> None:
        if self._source is not None:
            try:
                self._receive()
            except SourceError as error:
                self._disconnect(str(error), CRITICAL)
        has_packet = self._source is not None and self._rx_count > 0
        self._link.set_age(time.monotonic() - self._last_packet if has_packet else None)
        self._show_link_health()
        self._poll_job = self.after(POLL_MS, self._poll)

    def _receive(self) -> None:
        errors_before = self._reader.error_count
        frames = self._reader.feed(self._source.read())
        if self._reader.error_count > errors_before:
            self._log("HATA Bozuk veri atlandı")

        now = time.monotonic()
        if frames:
            self._rx_count += len(frames)
            for frame in frames:
                self._link.telemetry(frame, p.decode_telemetry(frame))
            self._last_packet = now
            # İlk paket ya da kesintiden sonraki paket: ikinci satır canlı bilgiye döner.
            if self._waiting_for_data or self._detail_text is not None:
                self._waiting_for_data = False
                self._set_status(f"Bağlı · {self._connected_to}", GOOD)
            self._show_telemetry(now, p.decode_telemetry(frames[-1]))
        elif now - self._last_packet > DATA_TIMEOUT and not self._waiting_for_data:
            self._waiting_for_data = True
            self._set_status("Veri gelmiyor", CRITICAL, DETAIL_NO_DATA)
            self._clear_values()
            self._log("HATA Veri gelmiyor")
        self._update_counters()

    def _show_telemetry(self, now: float, t: p.Telemetry) -> None:
        self._scene.show(t)
        self._chart.add(now, math.nan if t.sensor_error else t.temperature, t.soil_percent, t.fan, t.pump_on)
        self._water_ok = t.water_ok
        self._show_readouts(t)
        problems = []
        if not t.water_ok:
            problems.append("Depoda su yok")
        if t.sensor_error:
            problems.append("Sıcaklık okunamıyor")
        if t.alarm and not problems:
            problems.append("Alarm")
        self._show_alert(problems)

        if now < self._hold_until:
            return
        self._mode.configure(state="normal")
        self._mode.set(MODE_AUTO if t.auto else MODE_MANUAL)
        self._fan_slider.set(t.fan)
        self._fan_value.configure(text=f"%{t.fan_percent}")
        self._pump_value.set(t.pump_on)
        self._set_manual_controls(not t.auto)

    def _show_readouts(self, t: p.Telemetry) -> None:
        if t.sensor_error:
            self._temperature.show("Yok", PINK, "sensör okunamıyor", PINK)
        else:
            self._temperature.show(f"{t.temperature} °C")
        self._soil.show(f"%{t.soil_percent}")
        self._fan.show(f"%{t.fan_percent}", TEAL if t.fan else TEXT, "dönüyor" if t.fan else "duruyor")
        if not t.water_ok:
            self._pump.show("Kapalı", TEXT, "depo boş", PINK)
        else:
            self._pump.show("Açık" if t.pump_on else "Kapalı", TEAL if t.pump_on else TEXT, "sulanıyor" if t.pump_on else "")
        self._tank.show("Dolu" if t.water_ok else "Boş", TEXT if t.water_ok else PINK,
                        "seviye anahtarı" if t.water_ok else "alarm", TEXT_MUTED if t.water_ok else PINK)

    def _show_alert(self, problems: list[str]) -> None:
        """Sorun yoksa satır hiç görünmez; varsa Durum bloğunda pembe yazılır."""
        text = "\n".join(f"●  {problem}" for problem in problems)
        if text == self._alert.cget("text"):
            return
        self._alert.configure(text=text)
        if problems:
            self._alert.pack(anchor="w", pady=(SPACE, 0))
        else:
            self._alert.pack_forget()

    def _set_manual_controls(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self._fan_slider.configure(
            state=state,
            button_color=NAVY if enabled else NAVY_LIGHT,
            progress_color=TEAL if enabled else NAVY_LIGHT,
        )
        self._pump_switch.configure(state=state)
        if not enabled:
            hint = "Otomatik modda PIC karar verir. Elle yönetmek için Manuel'i seçin."
        elif not self._water_ok:
            hint = "Depoda su yok: PIC pompayı çalıştırmaz."
        else:
            hint = "Komut PIC'e gider; sonucu bir sonraki pakette görürsünüz."
        self._hint.configure(text=hint)

    # --- Kullanıcının verdiği komutlar ---

    def _send(self, command: int, value: int) -> None:
        if self._source is None:
            return
        packet = p.encode_command(command, value)
        self._hold_until = time.monotonic() + COMMAND_HOLD
        try:
            self._source.write(packet)
        except SourceError as error:
            self._disconnect(str(error), CRITICAL)
            return
        self._tx_count += 1
        self._update_counters()
        self._link.command(packet)

    def _on_mode_changed(self, mode: str) -> None:
        self._cancel_fan_job()
        self._set_manual_controls(mode == MODE_MANUAL)
        self._send(p.CMD_MODE, int(mode == MODE_AUTO))

    def _on_fan_moved(self, value: float) -> None:
        # Sürüklerken her adımı gönderip hattı doldurma; durunca gönder.
        self._hold_until = time.monotonic() + COMMAND_HOLD
        self._fan_value.configure(text=f"%{round(value * 100 / 255)}")
        self._cancel_fan_job()
        self._fan_job = self.after(SLIDER_DELAY_MS, self._send_fan)

    def _send_fan(self) -> None:
        self._fan_job = None
        self._send(p.CMD_FAN, round(self._fan_slider.get()))

    def _cancel_fan_job(self) -> None:
        if self._fan_job is not None:
            self.after_cancel(self._fan_job)
            self._fan_job = None

    def _on_pump_changed(self) -> None:
        self._send(p.CMD_PUMP, int(self._pump_value.get()))

    def _on_sim_changed(self) -> None:
        if isinstance(self._source, SimulatedSource):
            self._source.water_ok = self._sim_water_value.get()
            self._source.sensor_ok = self._sim_sensor_value.get()

    # --- Diğer ---

    def _update_counters(self) -> None:
        errors = self._reader.error_count if self._reader is not None else 0
        self._link.set_counters(self._rx_count, self._tx_count, errors)

    def _log(self, text: str) -> None:
        """Bağlantı olayları paket akışına yazılır; "HATA " ile başlayanlar uyarı rengindedir."""
        if text.startswith("HATA "):
            self._link.error(text.removeprefix("HATA "))
        else:
            self._link.info(text)

    def _on_close(self) -> None:
        self.after_cancel(self._poll_job)
        self._cancel_fan_job()
        self._scene.stop()
        if self._source is not None:
            self._source.close()
        self.destroy()
