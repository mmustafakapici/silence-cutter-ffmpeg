# Audio Analyzer GUI

Basit bir PyQt tabanlı GUI. Mevcut `audio_analyzer.py` script'ini arka planda çalıştırır ve çıktılarını gösterir. Ayrıca videoyu oynatmayı sağlar.

Kurulum

1. Sanal ortam oluştur ve etkinleştir (opsiyonel ama önerilir):

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
```

2. Gerekli paketleri yükle:

```powershell
pip install -r requirements.txt
```

Not: PyAV ve sistem FFmpeg kütüphaneleri Windows'ta ek adımlar gerektirebilir. PyAV için önceden derlenmiş tekerlekler veya uygun FFmpeg DLL'lerini yüklemeniz gerekebilir.

Çalıştırma

```powershell
python audio_analyzer_gui.py
```

## Lisans

Bu proje MIT Lisansı ile lisanslanmıştır. Detaylar için proje kökündeki `LICENSE` dosyasına bakınız.
