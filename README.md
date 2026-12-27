# Travel Timeline Video Generator

Turns a Google Maps Timeline export into a 1080x1920, 30 FPS MP4 with satellite imagery, animated routes, a distance counter and city labels.

## 1. What you need
- Python 3.10 or newer
- FFmpeg
- Internet connection (for satellite tiles)
- A few GB of free disk space for cached tiles and frames

## 2. Install

### Python and FFmpeg
| System | Commands |
|---|---|
| Windows (PowerShell) | `winget install Python.Python.3.12` then `winget install Gyan.FFmpeg` |
| macOS (Homebrew) | `brew install python ffmpeg` |
| Ubuntu/Debian | `sudo apt update && sudo apt install python3 python3-venv python3-pip ffmpeg` |

Open a new terminal, then check: `ffmpeg -version`

### Project dependencies
Unzip the project and open a terminal inside the `travel-timeline` folder.

Windows (PowerShell):

    py -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

If activation is blocked, first run `Set-ExecutionPolicy -Scope Process RemoteSigned`.

macOS / Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

| Package | Used for |
|---|---|
| numpy | Camera and route maths |
| Pillow | Text and image handling |
| opencv-python-headless | Route lines and marker |
| requests | Downloading map tiles |
| geonamescache | Offline city names |
| basemap-data | Offline preview imagery |

## 3. Export your Timeline
Menu names can differ between phone versions.
- Android: Settings > Location > Location services > Timeline > Export Timeline data

The file must contain a top-level `semanticSegments` list. Exports in other layouts (including some iPhone ones) are not supported.

Copy the file into the project folder and name it `timeline.json`.

## 4. Run
Always run from the project folder, with the virtual environment active.

    python main.py --stills    # 3 test images in output/
    python main.py             # full video: output/travel_timeline.mp4

To use a file elsewhere: `python main.py path/to/file.json`

Rendering can take several minutes or longer. If it stops, run the same command again and it resumes.

## 5. Map imagery
| `MAP_PROVIDER` | Notes |
|---|---|
| `esri` (default) | Esri World Imagery. Check Esri's terms; an ArcGIS account may be required |
| `mapbox` | Needs `MAPBOX_TOKEN` from a Mapbox account; usage limits and charges may apply |
| `preview` | Blurry offline NASA image, for testing only |

macOS / Linux:

    MAP_PROVIDER=mapbox MAPBOX_TOKEN=your_token python main.py

Windows (PowerShell):

    $env:MAP_PROVIDER="mapbox"
    $env:MAPBOX_TOKEN="your_token"
    python main.py

Never commit your token to Git. Keep the on-screen attribution.

## 6. Settings (`config.py`)
| Setting | Controls |
|---|---|
| `START_DATE`, `END_DATE` | Date range, `YYYY-MM-DD`, both inclusive; empty means no limit |
| `TITLE`, `DATE_FMT` | Title and date text |
| `DURATION`, `INTRO`, `OUTRO`, `HOLD`, `FADE` | Timing in seconds (`OUTRO` + `HOLD` is the ending) |
| `MIN_SPAN_DEG`, `PADDING`, `SMOOTH_S` | Zoom and camera motion |
| `ROUTE_COLORS`, `ROUTE_WIDTH`, `MARKER_R` | Route and marker style |
| `FONT_KM`, `FONT_LABEL`, `COUNTER_Y`, `MAX_LABELS` | Text layout |
| `INCLUDE_FLIGHTS` | Show and count flights |
| `OUTPUT` | Output file name |

Background music: set the `MUSIC` environment variable to an audio file path. Use music you have the right to publish.

## 7. Troubleshooting
| Problem | Fix |
|---|---|
| `ffmpeg` not found | Install it and reopen the terminal |
| `ModuleNotFoundError` | Activate `.venv` and reinstall requirements |
| Tile download failed | Check internet, firewall or Mapbox token |
| `KeyError: 'semanticSegments'` | Your export uses an unsupported layout |
| Blurry video | Make sure `MAP_PROVIDER` is not `preview` |
| Old map tiles or disk full | Delete the `cache` folder |

## 8. How it works
    main.py                      camera, animation, encoding
    config.py                    settings
    data/timeline_processor.py   parsing, distance, city names
    mapping/satellite_map.py     map tiles
    assets/                      font

Distance uses Google's recorded value for each movement, or the path length if missing. Routes are approximate.

## Privacy
The video and `timeline.json` reveal where you spend time, possibly your home. Don't share the JSON or commit it to Git, and review the video before posting.
