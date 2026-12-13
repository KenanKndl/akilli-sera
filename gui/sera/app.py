"""Akıllı sera ekranı."""

import math
import time
import tkinter as tk
from collections import deque
from datetime import datetime

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from . import protocol as p
from .sources import SerialSource, SimulatedSource, SourceError, available_ports

SIMULATION = "Simülasyon"
MODE_AUTO = "Otomatik"
MODE_MANUAL = "Manuel"

POLL_MS = 50
SLIDER_DELAY_MS = 150
DATA_TIMEOUT = 2.0  # saniye; bu süre paket gelmezse kullanıcı uyarılır
COMMAND_HOLD = 1.5  # saniye; komuttan sonra eski telemetri kontrolleri geri almasın
HISTORY_SECONDS = 120
LOG_LINES = 200

BACKGROUND = "#111111"
SURFACE = "#191919"
BORDER = "#2e2e2e"
TEXT = "#efefef"
TEXT_MUTED = "#9c9c9c"
TEMPERATURE_COLOR = "#e76624"
SOIL_COLOR = "#338ced"
GOOD = "#0aac23"
WARNING = "#d28e05"
CRITICAL = "#eb6263"


class ValueCard(ctk.CTkFrame):
    def __init__(self, master, title: str):
        super().__init__(master, fg_color=SURFACE, border_width=1, border_color=BORDER)
        ctk.CTkLabel(self, text=title, text_color=TEXT_MUTED).pack(
            anchor="w", padx=16, pady=(10, 0)
        )
        self._value = ctk.CTkLabel(self, text="--", text_color=TEXT, font=ctk.CTkFont(size=28, weight="bold"))
        self._value.pack(anchor="w", padx=16, pady=(0, 10))

    def show(self, text: str, color: str = TEXT) -> None:
        self._value.configure(text=text, text_color=color)


class HistoryChart(ctk.CTkFrame):
    """Sıcaklık ve nem: birimleri farklı olduğu için alt alta iki ayrı grafik."""

    def __init__(self, master):
        super().__init__(master, fg_color=SURFACE, border_width=1, border_color=BORDER)
        self._samples: deque[tuple[float, float, float]] = deque()
        self._hover_x: float | None = None

        figure = Figure(facecolor=SURFACE, layout="constrained")
        self._temperature_axes, self._soil_axes = figure.subplots(2, 1, sharex=True)
        self._temperature_line = self._prepare(
            self._temperature_axes, "Sıcaklık (°C)", TEMPERATURE_COLOR
        )
        self._soil_line = self._prepare(self._soil_axes, "Toprak nemi (%)", SOIL_COLOR)
        self._temperature_axes.set_ylim(15, 40)
        self._soil_axes.set_ylim(0, 100)
        self._soil_axes.set_xlim(-HISTORY_SECONDS, 0)
        self._soil_axes.tick_params(axis="x", pad=8)
        self._soil_axes.set_xlabel("saniye önce", color=TEXT_MUTED, fontsize=9)
        self._soil_axes.xaxis.set_major_formatter(lambda x, _: f"{abs(x):.0f}")
        self._cursors = [
            axes.axvline(0, color=TEXT_MUTED, linewidth=1, visible=False)
            for axes in (self._temperature_axes, self._soil_axes)
        ]

        self._plot_canvas = FigureCanvasTkAgg(figure, master=self)
        self._plot_canvas.get_tk_widget().configure(background=SURFACE, highlightthickness=0)
        self._plot_canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)
        self._plot_canvas.mpl_connect("motion_notify_event", self._on_hover)
        self._plot_canvas.mpl_connect("axes_leave_event", self._on_leave)
        self._plot_canvas.mpl_connect("figure_leave_event", self._on_leave)

    @staticmethod
    def _prepare(axes, title: str, color: str):
        axes.set_facecolor(SURFACE)
        axes.set_title(title, loc="left", color=TEXT, fontsize=10)
        axes.tick_params(colors=TEXT_MUTED, labelsize=9, length=0)
        axes.grid(axis="y", color=BORDER, linewidth=0.8)
        axes.set_axisbelow(True)
        for spine in axes.spines.values():
            spine.set_visible(False)
        (line,) = axes.plot([], [], color=color, linewidth=2, solid_capstyle="round")
        return line

    def clear(self) -> None:
        self._samples.clear()
        self._redraw()

    def add(self, now: float, temperature: float, soil_percent: float) -> None:
        if self._samples and now - self._samples[-1][0] > DATA_TIMEOUT:
            # Veri kesilmişse arayı çizgiyle birleştirme.
            self._samples.append((now, math.nan, math.nan))
        self._samples.append((now, temperature, soil_percent))
        while now - self._samples[0][0] > HISTORY_SECONDS:
            self._samples.popleft()
        self._redraw()

    def _redraw(self) -> None:
        newest = self._samples[-1][0] if self._samples else 0
        ages = [sample[0] - newest for sample in self._samples]
        temperatures = [sample[1] for sample in self._samples]
        self._temperature_line.set_data(ages, temperatures)
        self._soil_line.set_data(ages, [sample[2] for sample in self._samples])

        valid = [value for value in temperatures if not math.isnan(value)]
        self._temperature_axes.set_ylim(min([15, *(v - 2 for v in valid)]), max([40, *(v + 2 for v in valid)]))
        self._update_hover(ages)
        self._plot_canvas.draw_idle()

    def _update_hover(self, ages: list[float]) -> None:
        index = None
        if self._hover_x is not None and ages:
            index = min(range(len(ages)), key=lambda i: abs(ages[i] - self._hover_x))
            if math.isnan(self._samples[index][2]):
                index = None
        for cursor in self._cursors:
            cursor.set_visible(index is not None)
            if index is not None:
                cursor.set_xdata([ages[index]] * 2)
        texts = ("", "")
        if index is not None:
            _, temperature, soil = self._samples[index]
            age = f"{abs(ages[index]):.0f} sn önce"
            temperature_text = "veri yok" if math.isnan(temperature) else f"{temperature:.0f} °C"
            texts = (f"{age}: {temperature_text}", f"{age}: %{soil:.0f}")
        for axes, text in zip((self._temperature_axes, self._soil_axes), texts):
            axes.set_title(text, loc="right", color=TEXT, fontsize=10)

    def _on_hover(self, event) -> None:
        self._hover_x = event.xdata if event.inaxes else None
        self._redraw()

    def _on_leave(self, _event) -> None:
        self._hover_x = None
        self._redraw()


class SeraApp(ctk.CTk):
    def __init__(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        super().__init__(fg_color=BACKGROUND)
        self.title("Akıllı Sera")
        self.geometry("1120x720")
        self.minsize(960, 640)

        self._source = None
        self._reader = None
        self._ports: dict[str, str] = {}
        self._connected_to = ""
        self._last_packet = 0.0
        self._hold_until = 0.0
        self._fan_job = None
        self._waiting_for_data = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._build_connection_bar()
        self._build_cards()
        self._build_main()
        self._build_log()

        self._refresh_ports()
        self._show_disconnected("Bağlı değil")
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_job = self.after(POLL_MS, self._poll)

    # --- Ekranın kurulması ---

    def _build_connection_bar(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        bar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(bar, text="Akıllı Sera", font=ctk.CTkFont(size=22, weight="bold")).grid(
            row=0, column=0, padx=(0, 24)
        )
        self._status = ctk.CTkLabel(bar, text="", anchor="w")
        self._status.grid(row=0, column=1, sticky="ew")
        self._port_menu = ctk.CTkOptionMenu(bar, width=280, dynamic_resizing=False, values=[SIMULATION])
        self._port_menu.grid(row=0, column=2, padx=8)
        self._refresh_button = ctk.CTkButton(
            bar, text="Yenile", width=80, fg_color=BORDER, hover_color="#3d3d3d", command=self._refresh_ports
        )
        self._refresh_button.grid(row=0, column=3, padx=(0, 8))
        self._connect_button = ctk.CTkButton(bar, text="Bağlan", width=120, command=self._toggle_connection)
        self._connect_button.grid(row=0, column=4)

    def _build_cards(self) -> None:
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.grid(row=1, column=0, sticky="ew", padx=8, pady=8)
        self._temperature_card = ValueCard(row, "Sıcaklık")
        self._soil_card = ValueCard(row, "Toprak nemi")
        self._water_card = ValueCard(row, "Su deposu")
        self._alarm_card = ValueCard(row, "Sistem")
        self._cards = (self._temperature_card, self._soil_card, self._water_card, self._alarm_card)
        for column, card in enumerate(self._cards):
            row.grid_columnconfigure(column, weight=1, uniform="cards")
            card.grid(row=0, column=column, sticky="ew", padx=8)

    def _build_main(self) -> None:
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=2, column=0, sticky="nsew", padx=16, pady=8)
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(0, weight=1)
        self._chart = HistoryChart(main)
        self._chart.grid(row=0, column=0, sticky="nsew", padx=(0, 16))

        panel = ctk.CTkFrame(main, width=280, fg_color=SURFACE, border_width=1, border_color=BORDER)
        panel.grid(row=0, column=1, sticky="ns")
        panel.grid_propagate(False)
        panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(panel, text="Çalışma modu", text_color=TEXT_MUTED).grid(
            row=0, column=0, sticky="w", padx=16, pady=(12, 4)
        )
        self._mode = ctk.CTkSegmentedButton(
            panel, values=[MODE_AUTO, MODE_MANUAL], command=self._on_mode_changed
        )
        self._mode.grid(row=1, column=0, sticky="ew", padx=16)

        self._fan_label = ctk.CTkLabel(panel, text="Fan hızı: --", text_color=TEXT)
        self._fan_label.grid(row=2, column=0, sticky="w", padx=16, pady=(20, 4))
        self._fan_slider = ctk.CTkSlider(panel, from_=0, to=255, number_of_steps=255, command=self._on_fan_moved)
        self._fan_slider.grid(row=3, column=0, sticky="ew", padx=12)

        self._pump_value = tk.BooleanVar(self, False)
        self._pump_switch = ctk.CTkSwitch(
            panel, text="Sulama pompası", variable=self._pump_value, command=self._on_pump_changed
        )
        self._pump_switch.grid(row=4, column=0, sticky="w", padx=16, pady=(20, 4))
        self._hint = ctk.CTkLabel(panel, text="", text_color=TEXT_MUTED, justify="left", wraplength=240)
        self._hint.grid(row=5, column=0, sticky="w", padx=16, pady=(8, 0))

        # Yalnızca simülasyonda görünür: su seviye anahtarının ve sensör kablosunun yerine geçer.
        self._sim_water_value = tk.BooleanVar(self, True)
        self._sim_water_switch = ctk.CTkSwitch(
            panel, text="Simülasyon: depoda su var", variable=self._sim_water_value, command=self._on_sim_changed
        )
        self._sim_water_switch.grid(row=6, column=0, sticky="w", padx=16, pady=(20, 4))
        self._sim_sensor_value = tk.BooleanVar(self, True)
        self._sim_sensor_switch = ctk.CTkSwitch(
            panel, text="Simülasyon: sensör bağlı", variable=self._sim_sensor_value, command=self._on_sim_changed
        )
        self._sim_sensor_switch.grid(row=7, column=0, sticky="w", padx=16, pady=(4, 12))

    def _build_log(self) -> None:
        self._log_box = ctk.CTkTextbox(
            self,
            height=110,
            fg_color=SURFACE,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(family="Consolas", size=12),
            state="disabled",
        )
        self._log_box.grid(row=3, column=0, sticky="ew", padx=16, pady=(8, 16))

    # --- Bağlantı ---

    def _refresh_ports(self) -> None:
        self._ports = available_ports()
        names = [SIMULATION, *self._ports]
        self._port_menu.configure(values=names)
        if self._port_menu.get() not in names:
            self._port_menu.set(SIMULATION)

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
        self._chart.clear()
        self._connected_to = self._ports.get(name, name)
        self._set_status(f"Bağlı: {self._connected_to}", GOOD)
        self._connect_button.configure(text="Bağlantıyı kes")
        self._port_menu.configure(state="disabled")
        self._refresh_button.configure(state="disabled")
        if name == SIMULATION:
            self._sim_water_value.set(True)
            self._sim_sensor_value.set(True)
            self._sim_water_switch.grid()
            self._sim_sensor_switch.grid()
        self._log(f"Bağlandı: {name}")

    def _disconnect(self, message: str, color: str = TEXT_MUTED) -> None:
        self._cancel_fan_job()
        self._source.close()
        self._source = None
        self._show_disconnected(message, color)
        self._log(message if color == TEXT_MUTED else f"HATA {message}")

    def _show_disconnected(self, message: str, color: str = TEXT_MUTED) -> None:
        self._set_status(message, color)
        self._connect_button.configure(text="Bağlan")
        self._port_menu.configure(state="normal")
        self._refresh_button.configure(state="normal")
        self._sim_water_switch.grid_remove()
        self._sim_sensor_switch.grid_remove()
        self._clear_values()

    def _clear_values(self) -> None:
        """Eski değerler canlıymış gibi ekranda kalmasın."""
        for card in self._cards:
            card.show("--", TEXT_MUTED)
        self._fan_label.configure(text="Fan hızı: --")
        self._mode.configure(state="disabled")
        self._fan_slider.configure(state="disabled")
        self._pump_switch.configure(state="disabled")
        self._hint.configure(text="Kontroller veri gelince açılır.")

    def _set_status(self, text: str, color: str) -> None:
        self._status.configure(text=f"●  {text}", text_color=color)

    # --- Gelen veri ---

    def _poll(self) -> None:
        if self._source is not None:
            try:
                self._receive()
            except SourceError as error:
                self._disconnect(str(error), CRITICAL)
        self._poll_job = self.after(POLL_MS, self._poll)

    def _receive(self) -> None:
        errors_before = self._reader.error_count
        frames = self._reader.feed(self._source.read())
        if self._reader.error_count > errors_before:
            self._log("HATA Bozuk veri atlandı")

        now = time.monotonic()
        if frames:
            for frame in frames:
                self._log(f"RX  {frame.hex(' ').upper()}")
            self._last_packet = now
            if self._waiting_for_data:
                self._waiting_for_data = False
                self._set_status(f"Bağlı: {self._connected_to}", GOOD)
            self._show_telemetry(now, p.decode_telemetry(frames[-1]))
        elif now - self._last_packet > DATA_TIMEOUT and not self._waiting_for_data:
            self._waiting_for_data = True
            self._set_status("Port açık ama veri gelmiyor", WARNING)
            self._clear_values()
            self._log("HATA Veri gelmiyor")

    def _show_telemetry(self, now: float, t: p.Telemetry) -> None:
        if t.sensor_error:
            self._temperature_card.show("⚠ Sensör yok", CRITICAL)
        else:
            self._temperature_card.show(f"{t.temperature} °C")
        self._soil_card.show(f"%{t.soil_percent}")
        self._water_card.show("✓ Su var" if t.water_ok else "⚠ Boş", TEXT if t.water_ok else CRITICAL)
        self._alarm_card.show("⚠ Alarm" if t.alarm else "✓ Normal", CRITICAL if t.alarm else GOOD)
        self._chart.add(now, math.nan if t.sensor_error else t.temperature, t.soil_percent)

        if now < self._hold_until:
            return
        self._mode.configure(state="normal")
        self._mode.set(MODE_AUTO if t.auto else MODE_MANUAL)
        self._fan_slider.set(t.fan)
        self._fan_label.configure(text=f"Fan hızı: %{t.fan_percent}")
        self._pump_value.set(t.pump_on)
        self._set_manual_controls(not t.auto)

    def _set_manual_controls(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self._fan_slider.configure(state=state)
        self._pump_switch.configure(state=state)
        self._hint.configure(
            text="Fan ve pompayı siz yönetiyorsunuz." if enabled
            else "Fan ve pompayı PIC yönetiyor. Elle kontrol için Manuel'i seçin."
        )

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
        self._log(f"TX  {packet.hex(' ').upper()}   {chr(command)}={value}")

    def _on_mode_changed(self, mode: str) -> None:
        self._cancel_fan_job()
        self._set_manual_controls(mode == MODE_MANUAL)
        self._send(p.CMD_MODE, int(mode == MODE_AUTO))

    def _on_fan_moved(self, value: float) -> None:
        # Sürüklerken her adımı gönderip hattı doldurma; durunca gönder.
        self._hold_until = time.monotonic() + COMMAND_HOLD
        self._fan_label.configure(text=f"Fan hızı: %{round(value * 100 / 255)}")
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

    def _log(self, text: str) -> None:
        self._log_box.configure(state="normal")
        self._log_box.insert("end", f"{datetime.now():%H:%M:%S}  {text}\n")
        extra = int(self._log_box.index("end-1c").split(".")[0]) - 1 - LOG_LINES
        if extra > 0:
            self._log_box.delete("1.0", f"{extra + 1}.0")
        self._log_box.configure(state="disabled")
        self._log_box.see("end")

    def _on_close(self) -> None:
        self.after_cancel(self._poll_job)
        self._cancel_fan_job()
        if self._source is not None:
            self._source.close()
        self.destroy()
