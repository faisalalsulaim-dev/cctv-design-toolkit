# CCTV Design Toolkit

[![Tests](https://github.com/faisalalsulaim-dev/cctv-design-toolkit/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/faisalalsulaim-dev/cctv-design-toolkit/actions/workflows/tests.yml)

A browser-based calculator for preliminary CCTV design and tender schedules. Enter camera stream specifications, lens coverage, recording assumptions and PoE assignments to size the design and export an Excel workbook.

## Example output

![CCTV calculator showing the warehouse project's camera schedule, recording storage, and PoE budgets](docs/images/calculator.png)

The exported workbook includes a bill of quantities for the five cameras, two PoE switches and the required recording capacity. [Download the example workbook](examples/warehouse-site.xlsx).

![Bill of Quantities worksheet from the sample Excel export](docs/images/excel-bill-of-quantities.png)

## Run locally

Python 3.11 or later is required. Run these commands from the project folder.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn cctv.main:app
```

**macOS and Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn cctv.main:app
```

Open [the calculator](http://127.0.0.1:8000/) or [the API documentation](http://127.0.0.1:8000/docs). The sample loads at startup. Set the recording assumptions and switch budgets, edit the camera entries, then select **Calculate design** and **Export Excel**. The form lives in the open browser tab. Export before closing or refreshing it to keep a result.

## Inputs and calculations

### Horizontal coverage and DORI

Use the **horizontal** field of view for the selected lens, crop and recording resolution. The target distance is measured along the optical axis to a plane perpendicular to that axis.

```text
scene_width_m = 2 × distance_m × tan(HFOV_deg × pi / 360)
pixel_density_px_m = horizontal_stream_pixels / scene_width_m
```

The result is the highest threshold reached. The optional target checks whether the specified level is met at that distance.

| DORI level | Minimum density |
| --- | ---: |
| Detection | 25 px/m |
| Observation | 62.5 px/m |
| Recognition | 125 px/m |
| Identification | 250 px/m |

The four levels follow the DORI scheme of IEC 62676-4:2014. The 2025 edition uses a revised classification. The calculator covers these pixel-density thresholds for planning purposes. Verify the chosen camera and view with on-site footage under representative day and night conditions.

### Recording bandwidth and storage

Supply the recording stream's average bitrate when you have a manufacturer estimate, an encoder setting representative of the planned stream, or a measurement. Leave the override blank to use the encoded bits-per-pixel-per-frame assumption. The default **0.08** is an editable scenario input. Codec, encoder settings, motion, scene detail and lighting can change the bitrate substantially.

```text
estimated_Mbps = width_px × height_px × fps × bits_per_pixel_frame / 1,000,000
recorded_seconds = retention_days × recording_hours_per_day × 3,600
raw_storage_TB = sum(recording_stream_Mbps) × recorded_seconds / 8,000,000
planned_usable_TB = raw_storage_TB × (1 + storage_margin_percent / 100)
```

Mbps and TB use decimal units. A continuous 1 Mbps stream uses 10.8 GB/day. Hours per day affect retention storage. Aggregate Mbps assumes all configured recording streams are active together. Provision network links using expected peaks and allow for overhead, viewing streams and other traffic. The storage result is required **usable** capacity. Determine disk count separately from recorder limits, RAID layout and filesystem overhead.

### PoE

Enter the power the switch must make available to each camera at the switch port, using a vendor-specified maximum or the allocated power where available. Account for cable losses when converting a camera-side rating to a switch-side allowance. The switch checks the number of assigned ports, total wattage and each camera's draw against the specified per-port limit. Use the switch's available PoE budget for its actual power supply and operating conditions. These calculations express power in watts and support preliminary sizing. Verify IEEE PoE class, negotiation and compatibility for the selected hardware.

### Model limits

- The coverage formula assumes rectilinear optics and an on-axis target plane. Tilt, lens distortion, cropping, occlusion and stitching can affect local density and coverage.
- Pixel density is one input to image usability. Lighting, shutter speed, motion blur, camera angle, focus and compression influence what an operator can see.
- The workbook groups camera quantities by the entered model and switch quantities by model and rated capacities. It includes a calculated usable-storage requirement. Cable lengths, mounts, recorders, disks and installation materials require separate site inputs.

## Sample design and verification

[Al Wadi Logistics Yard](examples/warehouse-site.md) includes a gate, two warehouse loading areas and two perimeter views. It documents the hand calculations and equipment quantities. [The JSON inputs](examples/warehouse-site.json) are the same ones the interface loads.

```text
python -m pytest -q
```

Use the virtual environment's Python, as in the setup commands. The suite runs the three hand-calculated cases through the API and checks DORI boundaries, project totals, PoE overloads, input validation and the generated Excel workbook.

GitHub Actions runs the suite on pushes and pull requests targeting `main`. It also opens the warehouse example in Chromium and checks that the Excel workbook downloads with the expected sheets.

## API

| Method | Route | Result |
| --- | --- | --- |
| GET | `/api/example` | Sample design inputs |
| POST | `/api/calculate` | Per-camera results, per-switch checks and project totals |
| POST | `/api/export` | Excel workbook with Design Summary, Camera Schedule, Bill of Quantities and PoE Budget |

Both POST endpoints accept the same JSON design. The frontend is served by FastAPI and uses these endpoints.

## References

- [IEC 62676-4:2014](https://webstore.iec.ch/en/publication/7353)
- [IEC 62676-4:2025](https://webstore.iec.ch/en/publication/83425)
- [Axis white paper on pixel density under IEC 62676-4:2014](https://whitepapers.axis.com/en-us/pixel-density-based-on-iec-62676-4-2014)

## License

[MIT](LICENSE)
