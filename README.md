# Akıllı Sera

PIC16F87x tabanlı, PC'den izlenen ve kontrol edilen akıllı sera sistemi.
Introduction to Microcomputers, 2026-27 Güz dönem projesi.

## Klasörler

| Klasör | İçerik |
|---|---|
| `firmware/` | PIC kodu: saf Assembly, MPLAB X (PIC-AS) projesi |
| `gui/` | Bilgisayar arayüzü: Python |
| `docs/` | Şartname, devre şeması, pin tablosu, haberleşme protokolü, rapor |

## Çalışma düzeni

- İşe başlamadan önce `git pull` yapın.
- `main` her zaman çalışır durumda kalsın; yeni işi ayrı bir dalda yapıp birleştirin (ör. `gui/seri-port`, `firmware/adc`).
- Pin veya haberleşme paketi değişirse aynı anda `docs/` altını da güncelleyin.

## Tarihler

- **20 Aralık 2026:** kaynak kodlar (ZIP) ve rapor (PDF, en fazla 8 sayfa)
- **23 Aralık 2026:** canlı demo

## Kurulum

`install_all.bat` dosyasına çift tıklayın. Sürümler, kaynaklar ve elle kurulum: [docs/kurulum.md](docs/kurulum.md)
