# PC - PIC haberleşme protokolü

9600 baud, 8N1. Paketler sabit uzunlukta ve ikilidir (binary).
Karşılıkları: `gui/sera/protocol.py` ve `firmware/sera.X/usart.asm`. Burası değişirse onlar da değişmeli.

## Telemetri: PIC -> PC (6 byte, 500 ms'de bir)

| Byte | Alan | Açıklama |
|---|---|---|
| 0 | `0xAA` | Başlangıç |
| 1 | Sıcaklık | İşaretli tam sayı, °C (LM75'in ilk byte'ı) |
| 2 | Toprak nemi | ADC üst 8 biti (`ADRESH`, sola yaslı), 0-255 |
| 3 | Fan | PWM değeri (`CCPR1L`, `PR2 = 255`), 0-255 |
| 4 | Durum bitleri | Aşağıda |
| 5 | Sağlama | 1-4. byte'ların toplamının alt 8 biti |

Durum bitleri: `bit0` depoda su var, `bit1` pompa açık, `bit2` otomatik mod, `bit3` alarm (su yok veya sensör hatası), `bit4` sıcaklık sensörü okunamıyor. Diğerleri 0.
`bit4` 1 iken sıcaklık alanı son geçerli değerdir.

## Komut: PC -> PIC (4 byte)

| Byte | Alan | Açıklama |
|---|---|---|
| 0 | `0x55` | Başlangıç |
| 1 | Komut | ASCII harf |
| 2 | Değer | 0-255 |
| 3 | Sağlama | 1. ve 2. byte'ın toplamının alt 8 biti |

| Komut | Değer |
|---|---|
| `M` (mod) | 0 manuel, 1 otomatik |
| `F` (fan) | 0-255 PWM |
| `P` (pompa) | 0 kapalı, 1 açık |

## Kurallar

- Sağlaması tutmayan paket yok sayılır. Yarım kalan komut 150-200 ms sonra atılır.
- Ayrı bir onay paketi yok: PIC komutu uygular, yeni durum sonraki telemetride görünür.
- `F` ve `P` yalnızca manuel modda geçerlidir.
- Sensör okunamıyorsa otomatik modda fan güvenlik için çalışır.
- Depoda su yoksa pompa hiçbir modda çalışmaz ve alarm biti 1 olur.
