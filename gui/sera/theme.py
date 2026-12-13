"""Renkler ve yazı tipleri: ekranın ve sera çiziminin ortak tanımları."""

from pathlib import Path

# Palet: colorhunt.co/palette/364f6b3fc1c9f5f5f5fc5185 + beyaz
NAVY = "#364F6B"
TEAL = "#3FC1C9"
PINK = "#FC5185"
LIGHT = "#F5F5F5"
WHITE = "#FFFFFF"
# Laciverdin beyazla açılmış tonları: ikincil yazı, kapalı düğme ve ince çizgiler
NAVY_SOFT = "#5E7289"
NAVY_LIGHT = "#AFB9C4"
NAVY_FAINT = "#E1E5E9"
TEAL_HOVER = "#79D4D9"

# Renklerin anlamı sabit: lacivert yazı ve yapı, turkuaz çalışan/su, pembe yalnızca uyarı.
SURFACE = WHITE  # ana alan
SIDEBAR = LIGHT  # kontrol ve haberleşme paneli
BORDER = NAVY_FAINT  # bölgeleri ayıran ince çizgiler
TEXT = NAVY
TEXT_MUTED = NAVY_SOFT
TEMPERATURE_COLOR = NAVY
SOIL_COLOR = TEAL
# Bağlantı durumu noktası
IDLE = NAVY_LIGHT
GOOD = TEAL
CRITICAL = PINK

# Yazı ölçeği (piksel; customtkinter Windows ölçeğine göre büyütür). Başka boyut kullanılmaz.
CAPTION = 11  # açıklama, birim, günlük
BODY = 13  # normal yazı, düğmeler
TITLE = 16  # bölüm başlıkları
BRAND = 22  # program adı
VALUE = 32  # ölçülen değerler

# Boşluk birimi: bütün aralıklar bunun katı
SPACE = 8

# Yalnızca sera çiziminde: bitki ve toprak (paletin dışında, doğal renkler)
LEAF_WET = "#5BAA7D"
LEAF_DRY = "#BDB57A"
SOIL_DRY = "#D9C3A5"
SOIL_WET = "#6B4A33"
GLASS_COOL = "#E4F6F7"
GLASS_WARM = "#FDE4EC"

# Yazı tipleri programla birlikte gelir (sera/fonts, ikisi de OFL lisanslı); bilgisayara kurulmaz.
# Server Mono: normal yazılar. Geist Bold: başlıklar ve kalın yazılar.
# Server Mono'da ° yok; ° geçen yazılar Geist ile yazılır.
FONT_DIR = Path(__file__).with_name("fonts")
BODY_FONT_FILE = FONT_DIR / "ServerMono-Regular.otf"
HEADING_FONT_FILE = FONT_DIR / "Geist-Bold.ttf"
BODY_FONT = "Server Mono"
HEADING_FONT = "Geist"


def mix(color_a: str, color_b: str, amount: float) -> str:
    """İki rengin arası: amount 0 ise color_a, 1 ise color_b."""
    amount = min(max(amount, 0.0), 1.0)
    a = [int(color_a[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(color_b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02X}" for x, y in zip(a, b))
