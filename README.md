# ASCII EYES — Digital Emotions

Open **run.bat** to start the studio. For a new installation on 64-bit Windows, install Python 3.11 with Tk and the Python launcher, then run **setup.bat**. Setup installs the libraries and an FFmpeg encoder into the local .venv. From an activated environment you can also run `python main.py`.

## First session

Choose **Open Image**, **Open Video**, **Open Folder**, or **Start Webcam**. The folder browser lists supported files in the selected directory. Double-click a name to preview it. Recent Files reopens previous selections. Supported images include JPG, JPEG, WEBP, PNG and BMP. Supported videos include MP4, MOV, AVI, MKV and WEBM, subject to decoder support.

The default composition includes the entire frame. Portrait and landscape artwork fits inside the preview and export canvas with its proportions preserved to the nearest character cell. Original switches between the source and glyph rendering. Cinema fills the screen with artwork.

Open Settings to change the density, glyph set, typography, colors, tone curve and optional filters. The character aspect slider deliberately changes proportions. Original image colors samples each cell's source color. A custom foreground selects the Custom theme. Settings and recent paths are stored locally in config/settings.json. Reset to defaults restores the full-frame composition.

**Eyes only** and **Full face** use MediaPipe landmarks with a smoothed crop. For a missed face, open Settings → Manual crop and drag a rectangle over the source. Clear manual crop resumes tracking. Switching to Entire image or video bypasses every crop. With a photo, enable motion or tonal effects in Settings and press Play. The preview cycles over six seconds.

## Playback and shortcuts

| Key | Action |
| --- | --- |
| O / B | Open file / folder |
| Space | Play or pause |
| F / H | Cinema fullscreen / hide controls |
| Escape | Leave fullscreen or return home |
| R / L | Restart / toggle loop |
| Up / Down | Increase / decrease column count |
| Left / Right | Seek five seconds |
| Comma / period | Previous / next frame |
| S | Save PNG or TXT |
| E | Export animation |

Preview scheduling uses source timestamps and can skip frames when rendering takes longer than one frame interval. Lower the column count or font size to improve playback. Enable Original audio for MP4 audio export. Live preview audio additionally requires ffplay on PATH and uses a companion player restarted at seeks and speed changes. Device and process latency can affect audio alignment.

## Export

Use S for the current ASCII frame. Choose TXT in the save dialog for monospaced text. Use E for MP4 or looping GIF. Choose the original aspect, landscape, square, Reel, or custom even dimensions. Artwork fits the selected canvas with padding. Choose the export FPS, MP4 quality (smaller CRF gives a larger, sharper file), and duration for a photo. Select a destination folder and filename. Export processes the full source at its recorded speed independently of preview speed. Cancel discards the incomplete encode. Webcam supports frame snapshots.

## Troubleshooting

- If setup cannot find the interpreter, check `py -0p` for a 64-bit Python 3.11 installation.
- If a video fails to decode, try an H.264 MP4. If the webcam fails, close other camera applications and check Windows camera access.
- If eyes are too faint, increase contrast, lower gamma, or choose the Classic character ramp. Match the export dimensions to the detail you want to retain.
- If the optional preview audio is silent, check for ffplay with `where ffplay`. The bundled encoder works independently.
- To run the integration checks, activate .venv and run `python -m unittest discover -s tests -v`. Tests use temporary media and create a local Tk window.

# ASCII-image

## Web version (Windows and mobile)

Open the web studio at https://armanraj02.github.io/ASCII-image/ after GitHub Pages is enabled. The browser edition uses Canvas to render images, videos and live camera frames locally. Select a file, choose a color theme, adjust density and tone, or download PNG and TXT. Animation recording uses the browser's supported MP4 or WebM format. Available codecs and camera access depend on the browser. The browser edition supports full-frame and manual crops. The Windows desktop edition includes MediaPipe tracking and FFmpeg export.

