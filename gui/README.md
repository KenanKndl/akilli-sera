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
| `sera/app.py` | Ekran |

Testler: `python -m unittest discover tests`
