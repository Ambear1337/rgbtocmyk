# RGB → CMYK Converter

Accurate image converter from RGB to CMYK with lossless quality, color fidelity, and size preservation.

Uses ICC profiles **sRGB** → **ISO Coated v2 300% (FOGRA39)** — the same profiles used in professional print production.

## Features

- 🎯 **Accurate color reproduction** — Relative Colorimetric + Black Point Compensation (Delta E ≈ 1.0)
- 📐 **Lossless size** — output image has the exact same pixel dimensions as the input
- 💾 **Lossless quality** — saved as uncompressed TIFF
- 🖼 **Drag & drop interface** — drop an image or click to browse
- 🔄 **Before/after slider** — visually compare original and result
- 🖥 **Fullscreen mode** — expand the comparison to fill the window

## How to use

### Option 1: Download .exe (recommended)

Download `RGBtoCMYK.exe` from the [releases page](https://github.com/Ambear1337/rgbtocmyk/releases) and run it.

1. A console and browser window will open with the web interface
2. Drop an image (PNG, JPG, BMP, TIFF) or click "choose file"
3. Click **"Convert to CMYK"**
4. Compare with the slider, click **"Download CMYK (TIFF)"**

### Option 2: Run from source

```bash
pip install Pillow PyInstaller
python rgb_to_cmyk.py
```

### Option 3: Build .exe yourself

```bash
pip install Pillow PyInstaller
python -m PyInstaller --onefile --name "RGBtoCMYK" ^
  --add-data "icc_profiles/sRGB_v4_ICC_preference.icc;." ^
  --add-data "icc_profiles/ISOcoated_v2_300_eci.icc;." ^
  rgb_to_cmyk.py
```

The .exe will be in the `dist/` folder.

## Tech stack

| Component | What's used |
|-----------|-------------|
| Language | Python 3.10+ |
| GUI | Web interface (built-in http.server) + browser |
| Conversion | Pillow + LittleCMS (ImageCms.profileToProfile) |
| Build | PyInstaller --onefile |
| ICC profiles | sRGB built-in → ISO Coated v2 300% (ECI) |

## Project structure

```
rgb_to_cmyk/
├── rgb_to_cmyk.py          # Main script
├── icc_profiles/           # ICC profiles
│   ├── sRGB_v4_ICC_preference.icc
│   └── ISOcoated_v2_300_eci.icc
├── README.md
├── README_EN.md
└── LICENSE
```

## Supported formats

- **Input:** PNG, JPEG, BMP, TIFF (any RGB image)
- **Output:** TIFF (CMYK, uncompressed)

## License

MIT
