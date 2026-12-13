"""Sayfaların ortak küçük parçaları: yazı tipleri, etiket, ince çizgi, değer sütunu, seçme kutusu."""

import tkinter as tk

import customtkinter as ctk
from customtkinter.windows.widgets.core_widget_classes import DropdownMenu
from matplotlib import font_manager
from PIL import Image, ImageDraw

from .theme import (
    BODY,
    BODY_FONT,
    BODY_FONT_FILE,
    BORDER,
    CAPTION,
    HEADING_FONT,
    HEADING_FONT_FILE,
    LIGHT,
    NAVY_LIGHT,
    SPACE,
    TEXT,
    TEXT_MUTED,
    VALUE,
    WHITE,
)

CONTROL_HEIGHT = 36
RADIUS = 8
EMPTY = "—"


def load_fonts() -> None:
    for path in (BODY_FONT_FILE, HEADING_FONT_FILE):
        ctk.FontManager.load_font(str(path))  # Tk için, yalnızca bu programa görünür
        font_manager.fontManager.addfont(str(path))  # matplotlib için
    ctk.ThemeManager.theme["CTkFont"]["family"] = BODY_FONT


def body_font(size: int = BODY) -> ctk.CTkFont:
    return ctk.CTkFont(family=BODY_FONT, size=size)


def heading_font(size: int) -> ctk.CTkFont:
    return ctk.CTkFont(family=HEADING_FONT, size=size, weight="bold")


def points(pixels: int) -> float:
    """Ölçekteki piksel boyutunu matplotlib puntosuna çevirir (figür 100 dpi'da)."""
    return pixels * 72 / 100


def label(master, text="", size=BODY, color=TEXT_MUTED, heading=False, **kwargs) -> ctk.CTkLabel:
    font = heading_font(size) if heading else body_font(size)
    return ctk.CTkLabel(master, text=text, text_color=color, font=font, height=0, anchor="w", **kwargs)


def hairline(master) -> tk.Frame:
    """1 piksellik ayırıcı. Uzunluğunu yerleştirildiği yer belirler (fill / sticky).
    Düz Tk çerçevesi: CTkFrame bu boyutta kendini çizmiyor."""
    return tk.Frame(master, background=BORDER, width=1, height=1, borderwidth=0, highlightthickness=0)


class Readout(ctk.CTkFrame):
    """Değer şeridinin bir sütunu: ad, değer ve kısa bir bağlam notu."""

    def __init__(self, master, caption: str, note: str = "", first: bool = False):
        super().__init__(master, fg_color="transparent")
        self._default_note = note
        inset = 0 if first else 3 * SPACE
        if not first:
            hairline(self).pack(side="left", fill="y", pady=SPACE // 2)
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(side="left", fill="both", expand=True, padx=(inset, SPACE))
        label(content, caption).pack(anchor="w")
        self._value = label(content, EMPTY, VALUE, TEXT, heading=True)
        self._value.pack(anchor="w", pady=(SPACE // 2, 0))
        self._note = label(content, note, CAPTION)
        self._note.pack(anchor="w", pady=(SPACE // 2, 0))

    def show(self, value: str, color: str = TEXT, note: str | None = None, note_color: str = TEXT_MUTED) -> None:
        self._value.configure(text=value, text_color=color)
        self._note.configure(text=self._default_note if note is None else note, text_color=note_color)

    def clear(self) -> None:
        self.show(EMPTY, NAVY_LIGHT)


def _chevron(color: str) -> ctk.CTkImage:
    """İnce, aşağı bakan ok. Büyük çizilip küçültülür ki kenarları yumuşak olsun."""
    width, height, scale = 10, 6, 8
    image = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    stroke = int(1.6 * scale)
    inset = stroke // 2 + 1
    ImageDraw.Draw(image).line(
        [(inset, inset), (width * scale // 2, height * scale - inset), (width * scale - inset, inset)],
        fill=color, width=stroke, joint="curve",
    )
    image = image.resize((width * 4, height * 4), Image.LANCZOS)
    return ctk.CTkImage(image, size=(width, height))


class Picker(ctk.CTkButton):
    """Sade seçme kutusu: solda seçili değer, sağda ince bir ok; tıklanınca liste açılır."""

    def __init__(self, master, values: list[str], width: int, **kwargs):
        super().__init__(
            master, text=values[0], width=width, anchor="w", hover=False, fg_color=LIGHT,
            text_color=TEXT, text_color_disabled=NAVY_LIGHT, command=self._open, **kwargs,
        )
        self._arrows = {"normal": _chevron(TEXT_MUTED), "disabled": _chevron(NAVY_LIGHT)}
        self._arrow = ctk.CTkLabel(self, text="", image=self._arrows["normal"], fg_color=LIGHT, width=10, height=6)
        self._arrow.place(relx=1, rely=0.5, x=-2 * SPACE, anchor="e")
        self._arrow.bind("<Button-1>", lambda _event: self._open())
        self._menu = DropdownMenu(
            self, values=values, command=self.set, fg_color=WHITE, hover_color=LIGHT, text_color=TEXT,
            font=body_font(),
        )
        self._values = list(values)
        self._state = "normal"

    def get(self) -> str:
        return self.cget("text")

    def set(self, value: str) -> None:
        self.configure(text=value)

    def set_values(self, values: list[str]) -> None:
        self._values = list(values)
        self._menu.configure(values=self._values)
        if self.get() not in self._values:
            self.set(self._values[0])

    def set_state(self, state: str) -> None:
        self._state = state
        self.configure(state=state)
        self._arrow.configure(image=self._arrows[state])

    def _open(self) -> None:
        if self._state == "normal":
            self._menu.open(self.winfo_rootx(), self.winfo_rooty() + self.winfo_height())
