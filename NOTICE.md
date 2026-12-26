# Third-party notices

CardDeck-specific source is MIT licensed. Third-party code retains its own terms. This is an independent community project.

The ESP32-S3 binary is built from the sources in this repository with [PlatformIO Espressif32 6.12.0](https://github.com/platformio/platform-espressif32/tree/v6.12.0). To modify or relink it, install the source dependencies pinned by platformio.ini and run build.ps1. No signature check or device-specific lock is required by CardDeck.

- [M5Cardputer](https://github.com/m5stack/M5Cardputer) · [MIT](licenses/M5Cardputer.txt); bundled Adafruit TCA8418 driver · [BSD](licenses/Adafruit-TCA8418.txt).
- [M5Unified](https://github.com/m5stack/M5Unified) · [MIT](licenses/M5Unified.txt) and [M5GFX](https://github.com/m5stack/M5GFX) · [MIT](licenses/M5GFX.txt).
- [Arduino-ESP32 2.0.17](https://github.com/espressif/arduino-esp32/tree/2.0.17) · [LGPL 2.1](licenses/Arduino-ESP32.txt). [ESP-IDF 4.4.7](https://github.com/espressif/esp-idf/tree/v4.4.7) · [Apache 2.0](licenses/ESP-IDF.txt); individual components may carry different notices.
- [TinyUSB](https://github.com/hathach/tinyusb) · [MIT](licenses/TinyUSB.txt).

Python dependencies are installed separately using requirements.txt. No Windows fonts, speech model files, training data, or device backups are included. src/art.h stores rasterized UI labels and hand-drawn symbols. The gallery uses fabricated data only.
