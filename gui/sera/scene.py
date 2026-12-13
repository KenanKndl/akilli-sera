"""Seranın canlı çizimi: PIC'ten gelen her değer çizimde bir şeyi değiştirir.

Sıcaklık camın rengini ve termometreyi, nem toprağın rengini ve bitkileri, fan PWM'i
pervanenin dönüş hızını, pompa borudaki akışı ve damlaları, su anahtarı depoyu belirler.
Çizimde yazı yoktur; değerler altındaki şeritte yazılır (app.py).

Çizim Pillow ile yapılır (Tk'nın kendi çizgileri kenar yumuşatmaz). İki katman var:
sabit katman yalnızca veri veya boyut değişince yeniden çizilir; pervane, damlalar ve
borudaki akış her karede onun üstüne eklenir.
"""

import math
import time
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

from . import protocol as p
from .theme import (
    GLASS_COOL,
    GLASS_WARM,
    LEAF_DRY,
    LEAF_WET,
    LIGHT,
    NAVY,
    NAVY_FAINT,
    NAVY_LIGHT,
    PINK,
    SOIL_DRY,
    SOIL_WET,
    SURFACE,
    TEAL,
    WHITE,
    mix,
)

# Çizim bu boyutta tasarlandı; alana oranı bozulmadan sığdırılır. Geniş ve alçak:
# ekranda yer alan bant da öyle.
DESIGN_WIDTH, DESIGN_HEIGHT = 900, 300
SUPERSAMPLE = 2  # sabit katman 2 kat büyük çizilip küçültülür: kenarlar yumuşak olur
FRAME_MS = 40
RESIZE_DELAY_MS = 60
MAX_FAN_TURNS_PER_SECOND = 2.0
DROP_FALL_SECONDS = 0.7
FLOW_SPEED = 60  # tasarım pikseli / saniye

GROUND_Y = 272
WALL_LEFT, WALL_RIGHT, EAVE_Y, ROOF_PEAK = 190, 800, 112, (495, 38)
MULLION_XS = (342, 495, 648)
BED = (206, 230, 784, GROUND_Y)
PLANT_XS = (250, 320, 390, 460, 530, 600, 670, 740)
PLANT_SCALE = 0.8
PIPE_Y = 186
TANK = (40, 150, 120, GROUND_Y)
PUMP = (152, 252, 13)  # merkez ve yarıçap
FAN = (WALL_RIGHT, 158, 32)
THERMOMETER_X, THERMOMETER_TOP, THERMOMETER_BOTTOM = 228, 122, 162
THERMOMETER_RANGE = (10, 40)  # °C, termometrenin boş ve dolu hâli
PIPE_PATH = ((TANK[2], PUMP[1]), (PUMP[0], PUMP[1]), (PUMP[0], PIPE_Y), (PLANT_XS[-1], PIPE_Y))


class _Transform:
    """Tasarım koordinatlarını resim piksellerine çevirir."""

    def __init__(self, width: int, height: int, factor: int):
        self.scale = min(width / DESIGN_WIDTH, height / DESIGN_HEIGHT)
        self.left = (width - DESIGN_WIDTH * self.scale) / 2
        self.top = (height - DESIGN_HEIGHT * self.scale) / 2
        self.factor = factor

    def point(self, x: float, y: float) -> tuple[float, float]:
        return ((self.left + x * self.scale) * self.factor, (self.top + y * self.scale) * self.factor)

    def length(self, value: float) -> float:
        return value * self.scale * self.factor

    def box(self, x0, y0, x1, y1) -> tuple[float, float, float, float]:
        return (*self.point(x0, y0), *self.point(x1, y1))


class _Painter:
    """Tasarım koordinatlarıyla çizim kolaylıkları."""

    def __init__(self, image: Image.Image, transform: _Transform):
        self.draw = ImageDraw.Draw(image)
        self.t = transform

    def _width(self, value: float) -> int:
        return max(1, round(self.t.length(value))) if value else 0

    def line(self, points, color, width) -> None:
        self.draw.line([self.t.point(*pt) for pt in points], fill=color, width=self._width(width), joint="curve")

    def polygon(self, points, fill=None, outline=None, width=0) -> None:
        self.draw.polygon([self.t.point(*pt) for pt in points], fill=fill, outline=outline, width=self._width(width))

    def rounded(self, box, radius, fill=None, outline=None, width=0) -> None:
        self.draw.rounded_rectangle(
            self.t.box(*box), radius=self.t.length(radius), fill=fill, outline=outline, width=self._width(width)
        )

    def circle(self, x, y, r, fill=None, outline=None, width=0) -> None:
        self.draw.ellipse(self.t.box(x - r, y - r, x + r, y + r), fill=fill, outline=outline, width=self._width(width))


def _leaf(base, angle, length, width) -> list[tuple[float, float]]:
    """Mercek biçiminde yaprak: base'den angle yönüne uzanır."""
    dx, dy = math.cos(angle), math.sin(angle)
    steps = 12
    upper, lower = [], []
    for i in range(steps + 1):
        t = i / steps
        cx, cy = base[0] + dx * length * t, base[1] + dy * length * t
        offset = width / 2 * math.sin(math.pi * t)
        upper.append((cx - dy * offset, cy + dx * offset))
        lower.append((cx + dy * offset, cy - dx * offset))
    return upper + lower[::-1]


class GreenhouseScene(tk.Canvas):
    def __init__(self, master, background: str = SURFACE):
        # Boyutu çizim değil, yerleşim belirlesin: küçük başlangıç boyutu.
        super().__init__(master, width=1, height=1, background=background, highlightthickness=0)
        self._background = background
        self._telemetry: p.Telemetry | None = None
        self._static: Image.Image | None = None
        self._static_key = None
        self._rotor: Image.Image | None = None
        self._drop: Image.Image | None = None
        self._transform: _Transform | None = None
        self._photo: ImageTk.PhotoImage | None = None
        self._image_item = self.create_image(0, 0, anchor="nw")
        self._fan_angle = 0.0
        self._last_frame = time.monotonic()
        self._frame_job = None
        self._resize_job = None
        self.bind("<Configure>", self._on_resize)

    # --- Dışarıdan çağrılanlar ---

    def show(self, telemetry: p.Telemetry | None) -> None:
        """telemetry None ise (bağlantı ya da veri yok) çizim soluk gösterilir."""
        self._telemetry = telemetry
        self._render()

    def stop(self) -> None:
        for job in (self._frame_job, self._resize_job):
            if job is not None:
                self.after_cancel(job)
        self._frame_job = self._resize_job = None

    # --- Çizim ---

    def _on_resize(self, _event) -> None:
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(RESIZE_DELAY_MS, self._after_resize)

    def _after_resize(self) -> None:
        self._resize_job = None
        self._render()

    def _animating(self) -> bool:
        t = self._telemetry
        return t is not None and (t.fan > 0 or t.pump_on)

    def _render(self) -> None:
        width, height = self.winfo_width(), self.winfo_height()
        if width < 50 or height < 50:
            return
        key = (width, height, self._telemetry)
        if key != self._static_key:
            self._static_key = key
            self._static = self._draw_static(width, height)
            self._transform = _Transform(width, height, 1)
            self._rotor = self._draw_rotor()
            self._drop = self._draw_drop()
        self._frame()
        if self._animating() and self._frame_job is None:
            self._last_frame = time.monotonic()
            self._frame_job = self.after(FRAME_MS, self._tick)

    def _tick(self) -> None:
        self._frame_job = None
        if not self._animating():
            return
        self._frame()
        self._frame_job = self.after(FRAME_MS, self._tick)

    def _frame(self) -> None:
        now = time.monotonic()
        elapsed, self._last_frame = now - self._last_frame, now
        image = self._static.copy()
        t = self._telemetry
        tr = self._transform
        if t is not None:
            if t.pump_on:
                self._draw_flow(image, now)
            self._fan_angle = (self._fan_angle + 360 * MAX_FAN_TURNS_PER_SECOND * t.fan / 255 * elapsed) % 360
        rotor = self._rotor.rotate(-self._fan_angle, resample=Image.BICUBIC)
        fx, fy = tr.point(FAN[0], FAN[1])
        image.paste(rotor, (round(fx - rotor.width / 2), round(fy - rotor.height / 2)), rotor)

        if self._photo is None or self._photo.width() != image.width or self._photo.height() != image.height:
            self._photo = ImageTk.PhotoImage(image)
            self.itemconfigure(self._image_item, image=self._photo)
        else:
            self._photo.paste(image)

    def _draw_flow(self, image: Image.Image, now: float) -> None:
        """Pompa açıkken: boruda ilerleyen çizgiler ve damlalar."""
        draw = ImageDraw.Draw(image)
        tr = self._transform
        dash, gap = 8, 12
        offset = (now * FLOW_SPEED) % (dash + gap)
        walked = 0.0
        for (x0, y0), (x1, y1) in zip(PIPE_PATH, PIPE_PATH[1:]):
            length = math.dist((x0, y0), (x1, y1))
            position = (offset - walked) % (dash + gap) - (dash + gap)
            while position < length:
                start, end = max(position, 0), min(position + dash, length)
                if end > start:
                    a = (x0 + (x1 - x0) * start / length, y0 + (y1 - y0) * start / length)
                    b = (x0 + (x1 - x0) * end / length, y0 + (y1 - y0) * end / length)
                    draw.line([tr.point(*a), tr.point(*b)], fill=WHITE, width=max(1, round(tr.length(2))))
                position += dash + gap
            walked += length

        top, bottom = PIPE_Y + 6, BED[1] - 3
        for index, x in enumerate(PLANT_XS):
            phase = ((now / DROP_FALL_SECONDS) + index * 0.37) % 1
            dx, dy = tr.point(x, top + (bottom - top) * phase ** 1.6)
            image.paste(self._drop, (round(dx - self._drop.width / 2), round(dy)), self._drop)

    def _draw_rotor(self) -> Image.Image:
        """Pervane: ayrı bir resim, her karede döndürülür."""
        radius = self._transform.length(FAN[2] - 6)
        factor = 4
        size = max(8, math.ceil(radius * 2 * factor))
        image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        center = size / 2
        running = self._telemetry is not None and self._telemetry.fan > 0
        color = TEAL if running else NAVY_LIGHT
        for blade in range(4):
            angle = blade * math.pi / 2
            # Kanat uca doğru hafifçe kıvrılır: her nokta merkeze uzaklığıyla orantılı döndürülür.
            bent = []
            for x, y in _leaf((center, center), angle, center * 0.98, center * 0.55):
                r = math.dist((x, y), (center, center))
                a = math.atan2(y - center, x - center) + 0.35 * r / center
                bent.append((center + r * math.cos(a), center + r * math.sin(a)))
            draw.polygon(bent, fill=color)
        hub = center * 0.22
        draw.ellipse((center - hub, center - hub, center + hub, center + hub), fill=NAVY)
        final = max(4, round(radius * 2))
        return image.resize((final, final), Image.LANCZOS)

    def _draw_drop(self) -> Image.Image:
        tr = self._transform
        width, height = max(3, round(tr.length(6))), max(4, round(tr.length(9)))
        factor = 4
        image = Image.new("RGBA", (width * factor, height * factor), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        w, h = image.size
        draw.ellipse((0, h - w, w, h), fill=TEAL)
        draw.polygon([(w / 2, 0), (w * 0.1, h - w / 2), (w * 0.9, h - w / 2)], fill=TEAL)
        return image.resize((width, height), Image.LANCZOS)

    def _draw_static(self, width: int, height: int) -> Image.Image:
        image = Image.new("RGB", (width * SUPERSAMPLE, height * SUPERSAMPLE), self._background)
        g = _Painter(image, _Transform(width, height, SUPERSAMPLE))
        t = self._telemetry
        live = t is not None

        # Değerlerden renkler
        if live and not t.sensor_error:
            glass = mix(GLASS_COOL, GLASS_WARM, (t.temperature - 22) / 10)
        else:
            glass = LIGHT
        dryness = min(max((45 - t.soil_percent) / 30, 0), 1) if live else 0
        soil = mix(SOIL_DRY, SOIL_WET, t.soil_percent / 100) if live else NAVY_FAINT
        leaf = mix(LEAF_WET, LEAF_DRY, dryness) if live else NAVY_LIGHT
        frame = NAVY if live else NAVY_LIGHT
        pump_on = live and t.pump_on
        pipe = TEAL if pump_on else NAVY_LIGHT
        inner_line = mix(frame, glass, 0.65)

        # Zemin
        g.line([(10, GROUND_Y), (890, GROUND_Y)], NAVY_FAINT, 2)

        # Su deposu: anahtar yalnızca var/yok söyler, bu yüzden dolu ya da boş çizilir.
        g.rounded(TANK, 8, fill=WHITE)
        if live and t.water_ok:
            g.rounded((TANK[0] + 4, TANK[1] + 26, TANK[2] - 4, TANK[3] - 4), 5, fill=mix(TEAL, WHITE, 0.45))
        g.rounded(TANK, 8, outline=PINK if live and not t.water_ok else frame, width=2.5)
        g.line([(TANK[0] + 22, TANK[1] - 6), (TANK[2] - 22, TANK[1] - 6)], frame, 3)  # kapak

        # Boru ve pompa (teknik çizimdeki pompa simgesi: daire ve akış yönünde üçgen)
        g.line(PIPE_PATH[:3], pipe, 6)
        px, py, pr = PUMP
        g.circle(px, py, pr, fill=TEAL if pump_on else WHITE, outline=frame, width=2.5)
        g.polygon([(px, py - pr + 3), (px - pr + 4, py + pr * 0.45), (px + pr - 4, py + pr * 0.45)],
                  fill=WHITE if pump_on else frame)

        # Sera gövdesi
        body = [(WALL_LEFT, GROUND_Y), (WALL_LEFT, EAVE_Y), ROOF_PEAK, (WALL_RIGHT, EAVE_Y), (WALL_RIGHT, GROUND_Y)]
        g.polygon(body, fill=glass)

        def roof_y(x: float) -> float:
            peak_x, peak_y = ROOF_PEAK
            side = WALL_LEFT if x <= peak_x else WALL_RIGHT
            return EAVE_Y + (peak_y - EAVE_Y) * (1 - abs(x - peak_x) / abs(side - peak_x))

        for x in MULLION_XS:
            g.line([(x, GROUND_Y), (x, roof_y(x))], inner_line, 1.5)
        g.line([(WALL_LEFT, EAVE_Y), (WALL_RIGHT, EAVE_Y)], inner_line, 1.5)

        # Toprak ve bitkiler: nem azaldıkça toprak açılır, yapraklar solar ve sarkar.
        g.rounded(BED, 5, fill=soil)
        droop = 0.45 * dryness
        s = PLANT_SCALE
        for x in PLANT_XS:
            g.line([(x, BED[1] + 2), (x, BED[1] - 32 * s)], leaf, 2.5)
            for height_, side, size in ((10, -1, 22), (20, 1, 20), (28, -1, 16)):
                angle = -math.pi / 2 + side * (0.95 + droop)
                g.polygon(_leaf((x, BED[1] - height_ * s), angle, size * s, size * s * 0.5), fill=leaf)
            g.polygon(_leaf((x, BED[1] - 32 * s), -math.pi / 2, 14 * s, 8 * s), fill=leaf)

        # Damlama borusu bitkilerin üstünden geçer
        g.line(PIPE_PATH[2:], pipe, 6)
        for x in PLANT_XS:
            g.line([(x, PIPE_Y), (x, PIPE_Y + 6)], pipe, 2.5)

        # Fan yuvası (pervane her karede ayrıca çizilir)
        fx, fy, fr = FAN
        g.circle(fx, fy, fr, fill=WHITE, outline=frame, width=3)

        # Sera çerçevesi en üste
        g.polygon(body, outline=frame, width=3)

        # Termometre
        tx, top, bottom = THERMOMETER_X, THERMOMETER_TOP, THERMOMETER_BOTTOM
        g.rounded((tx - 5, top, tx + 5, bottom), 5, fill=WHITE, outline=frame, width=1.5)
        g.circle(tx, bottom + 5, 9, fill=WHITE, outline=frame, width=1.5)
        if live and not t.sensor_error:
            low, high = THERMOMETER_RANGE
            level = min(max((t.temperature - low) / (high - low), 0), 1)
            mercury = mix(TEAL, PINK, (t.temperature - 22) / 10)
            fill_top = bottom - (bottom - top - 6) * level
            g.rounded((tx - 2.5, fill_top, tx + 2.5, bottom + 2), 2.5, fill=mercury)
            g.circle(tx, bottom + 5, 6, fill=mercury)

        return image.resize((width, height), Image.LANCZOS)
