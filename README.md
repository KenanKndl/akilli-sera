# SAGE

**S**mart **A**utomated **G**reenhouse **E**nvironment: PIC16F87x tabanlı, PC'den izlenen ve kontrol edilen akıllı sera sistemi.
Introduction to Microcomputers, 2026-27 Güz dönem projesi.

![Arayüz](docs/arayuz.png)

## Başlangıç

1. **`install_all.bat`**: gerekli programları kurar. Sürümler ve elle kurulum: [docs/kurulum.md](docs/kurulum.md)
2. **`simulasyon_baslat.bat`**: devre olmadan denemek için sanal devreyi ve arayüzü açar. Hangi portu seçeceğinizi yazar.
3. Gerçek devre: [docs/devre.md](docs/devre.md)

## Klasörler

| Klasör | İçerik |
|---|---|
| `firmware/` | PIC kodu: saf Assembly, MPLAB X projesi ([nasıl çalışır, derleme, simülasyon](firmware/README.md)) |
| `gui/` | Bilgisayar arayüzü: Python ([çalıştırma](gui/README.md)) |
| `docs/` | [Devre ve devreye alma](docs/devre.md), [haberleşme protokolü](docs/protokol.md), [kurulum](docs/kurulum.md) |
| `kurulum/` | `.bat` dosyalarının kullandığı scriptler |

## Çalışma düzeni

- İşe başlamadan önce `git pull` yapın.
- `main` her zaman çalışır durumda kalsın; yeni işi ayrı bir dalda yapıp birleştirin (ör. `gui/seri-port`, `firmware/adc`).
- Pin veya haberleşme paketi değişirse aynı anda `docs/` altını da güncelleyin.

## Tarihler

- **20 Aralık 2026:** kaynak kodlar (ZIP) ve rapor (PDF, en fazla 8 sayfa)
- **23 Aralık 2026:** canlı demo
