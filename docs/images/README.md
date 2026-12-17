# Images

Photos and screenshots for the README and docs go in this folder. They are
referenced from the docs with commented-out image tags, so nothing renders as
a broken image until the file exists. After adding a file, uncomment its tag.

| File name | Suggested shot | Used in |
|---|---|---|
| `setup.jpg` | The assembled setup: plants, sensors in the pots, Pico W, pump and tubing in one frame | README (top) |
| `wiring.jpg` | Close-up of the sensor wiring: multiplexer, Pico W and sensor cables | README (Hardware), docs/hardware.md |
| `pico-w.jpg` | The Pico W board with the status LEDs, ideally with Wi-Fi / data-sent LEDs lit | README (Hardware) |
| `dashboard.png` | A Databricks dashboard screenshot showing moisture and light over time | README (Architecture) |

Tips

- Landscape, around 1600 px wide, is plenty; keep each file under ~1 MB.
- Check backgrounds and screenshots for anything private (addresses,
  workspace URLs, Wi-Fi names, account names) before committing.
- Strip EXIF location data from phone photos, for example with
  `exiftool -all= setup.jpg`.
