# Video Proxy Backup

## Popis projektu

macOS aplikace pro konverzi videí do menších proxy souborů s možností automatického uploadu na Google Drive.

## Tech Stack

- **Python 3.11+**
- **PySide6** - GUI framework (Qt pro Python)
- **FFmpeg** - video konverze (h264_videotoolbox pro HW akceleraci na Apple Silicon)
- **Google Drive API** - upload souborů
- **PyInstaller** - build .app bundle

## Struktura projektu

```
src/video_proxy_backup/
├── main.py              # Entry point, PySide6 aplikace
├── core/
│   ├── converter.py     # FFmpeg konverze + progress tracking
│   ├── zipper.py        # ZIP archivace
│   └── gdrive_uploader.py  # Google Drive upload
├── gui/
│   ├── main_window.py   # Hlavní okno UI
│   └── gdrive_config_dialog.py  # Konfigurace Google Drive
└── utils/
    ├── constants.py     # FFmpeg nastavení, přípony souborů
    └── settings_manager.py  # Ukládání nastavení (JSON)
```

## Důležité soubory

- `app_entry.py` - Entry point pro PyInstaller (řeší importy)
- `build_app.py` - Skript pro vytvoření .app bundle
- `run.py` - Quick dev runner

## Spuštění

### Development
```bash
# Aktivovat venv
source .venv/bin/activate

# Spustit aplikaci
python run.py
```

### Build .app
```bash
python build_app.py
# Výstup: dist/Video Proxy Backup.app
```

## Požadavky

- FFmpeg musí být nainstalovaný: `brew install ffmpeg`
- Pro Google Drive: OAuth credentials v `~/.video-proxy-backup/gdrive_credentials.json`

## Workflow aplikace

1. **Konverze** - FFmpeg převede videa na 1080p/25fps proxy (h264_videotoolbox)
2. **ZIP** (volitelně) - Zabalí konvertované soubory
3. **Upload** (volitelně) - Nahraje ZIP na Google Drive

## Progress tracking

- Progress se sleduje přes Qt Signals (thread-safe)
- ETA se počítá po 60s warm-up periodě
- Každá fáze má vlastní progress dataclass

## Známé issues

- FFmpeg stderr nesmí být PIPE (způsobuje blokování) - použít DEVNULL
