# Arayüz

Python 3.10 veya üstü gerekir. Bu klasörde:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Devre yokken port listesinden **Simülasyon** seçip **Bağlan**'a basın.

| Dosya | Görevi |
|---|---|
| `main.py` | Programı başlatır |
| `sera/protocol.py` | Paketleme ve ayrıştırma (`docs/protokol.md`) |
| `sera/sources.py` | Veri kaynakları: gerçek COM portu ve simülasyon |
| `sera/app.py` | Ekran: bağlantı çubuğu, Sera sekmesi, kontrol paneli |
| `sera/timeline.py` | Son 2 dakikanın zaman çizelgesi: sıcaklık, nem, fan, pompa |
| `sera/link_page.py` | Haberleşme sekmesi: sayaçlar, paket yapısı, paket akışı |
| `sera/widgets.py` | Sayfaların ortak parçaları |
| `sera/scene.py` | Seranın canlı çizimi (fan, pompa, depo, toprak, sıcaklık) |
| `sera/theme.py` | Renkler ve yazı tipleri |
| `sera/fonts/` | Yazı tipleri: Server Mono (normal yazı), Geist Bold (başlıklar). İkisi de OFL lisanslı, kurulum gerektirmez |

Testler: `python -m unittest discover tests`
