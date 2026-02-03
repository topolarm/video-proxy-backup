# Video Proxy Backup - Summary

## Co aplikace dělá

Převádí videa na menší "proxy" verze vhodné pro zálohování do cloudu. Výstupní soubory jsou výrazně menší při zachování dobré kvality pro náhled.

## Hlavní funkce

- **Batch konverze** - Zpracuje celou složku videí najednou
- **Hardware akcelerace** - Využívá Apple VideoToolbox (h264_videotoolbox) na Apple Silicon
- **Progress tracking** - Real-time progress bar, ETA, rychlost konverze
- **Google Drive integrace** - Automatický upload ZIP archivu na Drive
- **Zachování struktury** - Výstupní složka zachovává strukturu původní složky

## Technické detaily

### Výstupní formát
- Rozlišení: 1920x1080
- Framerate: 25 fps
- Codec: H.264 (VideoToolbox HW encoder)
- Audio: AAC 128kbps
- Kontejner: MP4

### Architektura
- GUI: PySide6 (Qt)
- Konverze běží v background threadu
- UI updates přes Qt Signals (thread-safe)
- Nastavení uložena v `~/.video-proxy-backup/`

## Použití

1. Spustit aplikaci (double-click na .app)
2. Vybrat složku s videi
3. (Volitelně) Zapnout Google Drive upload
4. Kliknout "Start Conversion"
5. Počkat na dokončení

## Build

```bash
python build_app.py
# Vytvoří: dist/Video Proxy Backup.app
```

## Závislosti

- Python 3.11+
- PySide6
- FFmpeg (brew install ffmpeg)
- Google API Python Client (pro Drive upload)
