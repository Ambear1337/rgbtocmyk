# RGB → CMYK Converter

Точный конвертер изображений из RGB в CMYK с сохранением качества, цветопередачи и размера.

Использует ICC-профили **sRGB** → **ISO Coated v2 300% (FOGRA39)** — такие же профили применяются в профессиональной типографской печати.

## Возможности

- 🎯 **Точная цветопередача** — Relative Colorimetric + Black Point Compensation (Delta E ≈ 1.0)
- 📐 **Без потери размера** — выходное изображение имеет те же пиксельные размеры, что и входное
- 💾 **Без потери качества** — сохранение в TIFF без сжатия
- 🖼 **Drag & drop интерфейс** — перетащите изображение или выберите через диалог
- 🔄 **Слайдер сравнения** — наглядно сравните оригинал и результат до/после
- 🖥 **Полноэкранный режим** — разверните сравнение на весь экран для детального рассмотрения

## Как использовать

### Вариант 1: Готовый .exe (рекомендуется)

Скачайте `RGBtoCMYK.exe` из [релизов](https://github.com/ваш-username/rgbtocmyk/releases) и запустите.

1. Откроется консоль и браузер с веб-интерфейсом
2. Перетащите изображение (PNG, JPG, BMP, TIFF) или нажмите «выберите файл»
3. Нажмите **«Конвертировать в CMYK»**
4. Сравните результат со слайдером, нажмите **«Скачать CMYK (TIFF)»**

### Вариант 2: Запуск из исходников

```bash
pip install Pillow PyInstaller
python rgb_to_cmyk.py
```

### Вариант 3: Сборка .exe самостоятельно

```bash
pip install Pillow PyInstaller
python -m PyInstaller --onefile --name "RGBtoCMYK" ^
  --add-data "icc_profiles/sRGB_v4_ICC_preference.icc;." ^
  --add-data "icc_profiles/ISOcoated_v2_300_eci.icc;." ^
  rgb_to_cmyk.py
```

Готовый .exe появится в папке `dist/`.

## Технологии

| Компонент | Что используется |
|-----------|-----------------|
| Язык | Python 3.10+ |
| GUI | Веб-интерфейс (встроенный http.server) + браузер |
| Конвертация | Pillow + LittleCMS (ImageCms.profileToProfile) |
| Сборка | PyInstaller --onefile |
| ICC-профили | sRGB built-in → ISO Coated v2 300% (ECI) |

## Структура проекта

```
rgb_to_cmyk/
├── rgb_to_cmyk.py          # Основной скрипт
├── icc_profiles/           # ICC-профили
│   ├── sRGB_v4_ICC_preference.icc
│   └── ISOcoated_v2_300_eci.icc
├── dist/
│   └── RGBtoCMYK.exe       # Готовый исполняемый файл
├── README.md
└── AGENTS.md
```

## Поддерживаемые форматы

- **Вход:** PNG, JPEG, BMP, TIFF (любые RGB-изображения)
- **Выход:** TIFF (CMYK, без сжатия)

## Лицензия

MIT
