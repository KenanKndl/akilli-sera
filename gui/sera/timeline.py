"""Son 2 dakikanın zaman çizelgesi: dört şerit, alt alta, tek zaman ekseni.

Sıcaklık ve toprak nemi çizgi; fan (PWM yüksekliğiyle) ve pompa (açık/kapalı) ince şerit.
Şeritler aynı zaman eksenini paylaştığı için sebep ve sonuç dikey olarak hizalı okunur:
nem pompa eşiğine iner, pompa şeridi başlar, nem yükselir. Otomatik modun eşikleri iki
çizgi değil bir bant: çizgi banttan çıkınca bir şey olur, bant içindeyken hiçbir şey değişmez.

Fare bir ana gelince dikey çizgi dört şeridi keser ve sağdaki değerler o anı gösterir.
"""

import math
from collections import deque

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FixedLocator

from . import protocol as p
from .theme import (
    BODY,
    BODY_FONT,
    CAPTION,
    HEADING_FONT,
    LIGHT,
    NAVY,
    NAVY_FAINT,
    NAVY_LIGHT,
    PINK,
    SURFACE,
    TEAL,
    TEXT,
    TEXT_MUTED,
)
from .widgets import EMPTY, points

HISTORY_SECONDS = 120
GAP_SECONDS = 2.0  # bu kadar paket gelmezse çizgi kopuk çizilir

# Yerleşim, piksel (Windows ölçeğiyle çarpılır)
LEFT, RIGHT, TOP, BOTTOM = 64, 84, 4, 28
TITLE_HEIGHT = 26  # çizgi şeritlerinin üstündeki başlık satırı
TRACK_GAP = 14
LANE_HEIGHT = 18
LANE_GAP = 8

TIME_TICKS = (-120, -90, -60, -30, 0)
TIME_LABELS = ("2 dk önce", "90 sn", "1 dk önce", "30 sn", "şimdi")

PUMP_ON_PERCENT = p.soil_percent(p.PUMP_ON_SOIL)
PUMP_OFF_PERCENT = p.soil_percent(p.PUMP_OFF_SOIL)


def _age_text(seconds: float) -> str:
    seconds = round(abs(seconds))
    return "şimdi" if seconds == 0 else f"{seconds} sn önce"


class Timeline(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        # (zaman, sıcaklık, nem %, fan PWM, pompa açık)
        self._samples: deque[tuple[float, float, float, int, bool]] = deque()
        self._hover_x: float | None = None
        self._fills = []

        # Tk Windows ölçeğine göre büyür; grafik de aynı oranda büyüsün.
        self._scaling = ctk.ScalingTracker.get_widget_scaling(self)
        self._figure = Figure(facecolor=SURFACE, dpi=100 * self._scaling)
        self._temperature_axes = self._figure.add_axes((0, 0, 1, 1))
        share = {"sharex": self._temperature_axes}
        self._soil_axes = self._figure.add_axes((0, 0, 1, 1), **share)
        self._fan_axes = self._figure.add_axes((0, 0, 1, 1), **share)
        self._pump_axes = self._figure.add_axes((0, 0, 1, 1), **share)
        self._all_axes = (self._temperature_axes, self._soil_axes, self._fan_axes, self._pump_axes)
        for axes in self._all_axes:
            self._prepare(axes)
        self._temperature_axes.set_xlim(-HISTORY_SECONDS, 0)
        self._pump_axes.tick_params(labelbottom=True)

        self._temperature_line, self._temperature_dot, self._temperature_value = self._value_track(
            self._temperature_axes, "Sıcaklık, °C", NAVY, (p.FAN_OFF_TEMPERATURE, p.FAN_ON_TEMPERATURE),
            f"fan {p.FAN_ON_TEMPERATURE} °C'de açılır, {p.FAN_OFF_TEMPERATURE} °C'de durur",
        )
        self._soil_line, self._soil_dot, self._soil_value = self._value_track(
            self._soil_axes, "Toprak nemi, %", TEAL, (PUMP_ON_PERCENT, PUMP_OFF_PERCENT),
            f"pompa %{PUMP_ON_PERCENT}'te açılır, %{PUMP_OFF_PERCENT}'de durur",
        )
        self._soil_axes.set_ylim(0, 100)
        self._soil_axes.yaxis.set_major_locator(FixedLocator([PUMP_ON_PERCENT, PUMP_OFF_PERCENT]))
        self._fan_value = self._lane(self._fan_axes, "Fan")
        self._pump_value = self._lane(self._pump_axes, "Pompa")

        self._cursors = [axes.axvline(0, color=NAVY_LIGHT, linewidth=1, visible=False, zorder=4)
                         for axes in self._all_axes]
        self._cursor_time = self._pump_axes.annotate(
            "", xy=(0, 0), xycoords=("data", "axes fraction"), xytext=(0, -6), textcoords="offset points",
            ha="center", va="top", color=TEXT, fontsize=points(CAPTION), fontfamily=HEADING_FONT,
            fontweight="bold", visible=False,
            bbox={"boxstyle": "round,pad=0.35", "facecolor": SURFACE, "edgecolor": "none"},
        )

        self._plot = FigureCanvasTkAgg(self._figure, master=self)
        widget = self._plot.get_tk_widget()
        widget.configure(background=SURFACE, highlightthickness=0, width=1, height=1)
        widget.pack(fill="both", expand=True)
        self._plot.mpl_connect("resize_event", lambda _event: self._layout())
        self._plot.mpl_connect("motion_notify_event", self._on_hover)
        self._plot.mpl_connect("axes_leave_event", self._on_leave)
        self._plot.mpl_connect("figure_leave_event", self._on_leave)
        self._layout()
        self._redraw()

    # --- Kurulum ---

    @staticmethod
    def _prepare(axes) -> None:
        axes.set_facecolor(SURFACE)
        for spine in axes.spines.values():
            spine.set_visible(False)
        axes.tick_params(colors=TEXT_MUTED, labelsize=points(CAPTION), length=0, pad=6,
                         labelfontfamily=BODY_FONT, labelbottom=False)
        axes.xaxis.set_major_locator(FixedLocator(TIME_TICKS))
        axes.xaxis.set_major_formatter(lambda x, _: dict(zip(TIME_TICKS, TIME_LABELS)).get(round(x), ""))
        axes.grid(axis="x", color=NAVY_FAINT, linewidth=0.8)
        axes.set_axisbelow(True)

    @staticmethod
    def _title(axes, text: str, xy, ha: str, size: int, color: str, offset_x: float = 0):
        return axes.annotate(
            text, xy=xy, xycoords="axes fraction", xytext=(offset_x, 7), textcoords="offset points",
            ha=ha, va="bottom", color=color, fontsize=points(size), fontfamily=HEADING_FONT, fontweight="bold",
        )

    def _value_track(self, axes, name: str, color: str, band: tuple[float, float], rule: str):
        axes.grid(axis="y", color=NAVY_FAINT, linewidth=0.8)
        axes.yaxis.set_major_locator(FixedLocator([]))
        # Eşik bandı: otomatik modda bu aralıkta hiçbir şey değişmez.
        axes.axhspan(*band, color=color, alpha=0.08, linewidth=0, zorder=0)
        for edge in band:
            axes.axhline(edge, color=color, alpha=0.35, linewidth=0.8, zorder=1)
        self._title(axes, name, (0, 1), "left", BODY, TEXT)
        # Server Mono'da ° yok: eşik açıklaması Geist ile.
        self._title(axes, rule, (1, 1), "right", CAPTION, TEXT_MUTED)
        (line,) = axes.plot([], [], color=color, linewidth=2.2, solid_capstyle="round", zorder=3)
        (dot,) = axes.plot([], [], "o", color=color, markersize=6, markeredgecolor=SURFACE,
                           markeredgewidth=1.5, zorder=5)
        value = axes.annotate(
            EMPTY, xy=(1, 0), xycoords=("axes fraction", "data"), xytext=(10, 0), textcoords="offset points",
            ha="left", va="center", color=color, fontsize=points(BODY + 3), fontfamily=HEADING_FONT,
            fontweight="bold", annotation_clip=False,
        )
        return line, dot, value

    def _lane(self, axes, name: str):
        axes.set_facecolor(LIGHT)
        axes.set_ylim(0, 1)
        axes.set_yticks([])
        axes.grid(axis="x", color=SURFACE, linewidth=1)
        axes.annotate(name, xy=(0, 0.5), xycoords="axes fraction", xytext=(-10, 0), textcoords="offset points",
                      ha="right", va="center", color=TEXT, fontsize=points(CAPTION + 1), fontfamily=HEADING_FONT,
                      fontweight="bold")
        return axes.annotate(
            EMPTY, xy=(1, 0.5), xycoords="axes fraction", xytext=(10, 0), textcoords="offset points",
            ha="left", va="center", color=TEXT_MUTED, fontsize=points(CAPTION + 1), fontfamily=HEADING_FONT,
            fontweight="bold",
        )

    def _layout(self) -> None:
        """Şeritleri piksel ölçüsüyle yerleştirir: fan ve pompa ince ve sabit, kalan yükseklik
        sıcaklık ve nem arasında eşit paylaşılır."""
        width, height = self._figure.get_size_inches() * self._figure.dpi
        if width < 10 or height < 10:
            return
        s = self._scaling
        left, right, top, bottom = LEFT * s, RIGHT * s, TOP * s, BOTTOM * s
        title, gap, lane, lane_gap = TITLE_HEIGHT * s, TRACK_GAP * s, LANE_HEIGHT * s, LANE_GAP * s
        track = max(20.0, (height - top - bottom - 2 * title - 2 * gap - 2 * lane - lane_gap) / 2)
        plot_width = max(10.0, width - left - right)

        def place(axes, y_top: float, size: float) -> float:
            axes.set_position((left / width, 1 - (y_top + size) / height, plot_width / width, size / height))
            return y_top + size

        y = top + title
        y = place(self._temperature_axes, y, track) + gap + title
        y = place(self._soil_axes, y, track) + gap
        y = place(self._fan_axes, y, lane) + lane_gap
        place(self._pump_axes, y, lane)

    # --- Veri ---

    def clear(self) -> None:
        self._samples.clear()
        self._redraw()

    def add(self, now: float, temperature: float, soil_percent: float, fan: int, pump_on: bool) -> None:
        if self._samples and now - self._samples[-1][0] > GAP_SECONDS:
            # Veri kesilmişse arayı çizgiyle birleştirme.
            self._samples.append((now, math.nan, math.nan, 0, False))
        self._samples.append((now, temperature, soil_percent, fan, pump_on))
        while now - self._samples[0][0] > HISTORY_SECONDS:
            self._samples.popleft()
        self._redraw()

    def _redraw(self) -> None:
        newest = self._samples[-1][0] if self._samples else 0
        ages = [sample[0] - newest for sample in self._samples]
        temperatures = [sample[1] for sample in self._samples]
        soils = [sample[2] for sample in self._samples]
        self._temperature_line.set_data(ages, temperatures)
        self._soil_line.set_data(ages, soils)

        valid = [value for value in temperatures if not math.isnan(value)]
        low = math.floor(min([p.FAN_OFF_TEMPERATURE - 2, *(v - 1 for v in valid)]))
        high = math.ceil(max([p.FAN_ON_TEMPERATURE + 2, *(v + 1 for v in valid)]))
        self._temperature_axes.set_ylim(low, high)
        # Eksende yalnızca eşikler: anlamı olan iki sayı. Anlık değer zaten sağda yazıyor.
        self._temperature_axes.yaxis.set_major_locator(
            FixedLocator([p.FAN_OFF_TEMPERATURE, p.FAN_ON_TEMPERATURE])
        )

        for fill in self._fills:
            fill.remove()
        self._fills = []
        if ages:
            # step="post": her örnek bir sonrakine kadar geçerli
            extended = [*ages, 0.5]
            fans = [sample[3] / 255 for sample in self._samples]
            pumps = [sample[4] for sample in self._samples]
            self._fills.append(self._fan_axes.fill_between(
                extended, 0, [*fans, fans[-1]], step="post", color=TEAL, alpha=0.9, linewidth=0, zorder=2))
            self._fills.append(self._pump_axes.fill_between(
                extended, 0, 1, where=[*pumps, pumps[-1]], step="post", color=TEAL, alpha=0.9, linewidth=0,
                zorder=2))

        self._show_values(ages)
        self._plot.draw_idle()

    def _show_values(self, ages: list[float]) -> None:
        """Sağdaki değerler ve noktalar: fare çizelgedeyse o anı, değilse şimdiyi gösterir."""
        index = None
        if ages:
            index = len(ages) - 1
            if self._hover_x is not None:
                index = min(range(len(ages)), key=lambda i: abs(ages[i] - self._hover_x))
        hovering = self._hover_x is not None and index is not None
        for cursor in self._cursors:
            cursor.set_visible(hovering)
            if hovering:
                cursor.set_xdata([ages[index]] * 2)
        self._cursor_time.set_visible(hovering)
        self._pump_axes.tick_params(labelbottom=not hovering)
        if hovering:
            self._cursor_time.xy = (ages[index], 0)
            self._cursor_time.set_text(_age_text(ages[index]))

        if index is None:
            for dot in (self._temperature_dot, self._soil_dot):
                dot.set_data([], [])
            # Veri yokken sağ taraf boş kalır: çizgisiz bir değerin yeri yok.
            for value in (self._temperature_value, self._soil_value, self._fan_value, self._pump_value):
                value.set_text("")
            return

        _, temperature, soil, fan, pump = self._samples[index]
        age = ages[index]
        self._place_value(self._temperature_dot, self._temperature_value, age, temperature,
                          lambda v: f"{v:.0f} °C", self._temperature_axes)
        self._place_value(self._soil_dot, self._soil_value, age, soil, lambda v: f"%{v:.0f}", self._soil_axes)
        gap = math.isnan(soil)
        self._fan_value.set_text(EMPTY if gap else (f"%{round(fan * 100 / 255)}" if fan else "durdu"))
        self._fan_value.set_color(TEAL if fan else TEXT_MUTED)
        self._pump_value.set_text(EMPTY if gap else ("açık" if pump else "kapalı"))
        self._pump_value.set_color(TEAL if pump else TEXT_MUTED)

    @staticmethod
    def _place_value(dot, value, age: float, y: float, text, axes) -> None:
        if math.isnan(y):
            dot.set_data([], [])
            value.set_text(EMPTY)
            value.set_color(PINK)
            low, high = axes.get_ylim()
            value.xy = (1, (low + high) / 2)
            return
        dot.set_data([age], [y])
        value.set_text(text(y))
        value.set_color(dot.get_color())
        value.xy = (1, y)

    def _on_hover(self, event) -> None:
        self._hover_x = event.xdata if event.inaxes in self._all_axes else None
        self._redraw()

    def _on_leave(self, _event) -> None:
        self._hover_x = None
        self._redraw()
