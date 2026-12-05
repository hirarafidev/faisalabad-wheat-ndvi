# Faisalabad wheat season from space

Monthly NDVI maps of Faisalabad district through one Rabi (wheat) season, built from free Sentinel-2 imagery on a laptop. Clouds are masked with the Sentinel-2 scene classification, each month becomes one cloud-free median composite, and a curve shows the district greening up after sowing and browning at harvest.

## Scripts to reproduce the Faisalabad run

One file per step, in the order they run. Files with `windows` in the name run in PowerShell; files with `ubuntu` in the name run in the Ubuntu (WSL) window.

| Step | File | Run in | What it does |
|---|---|---|---|
| 1 | `01-windows-install-ubuntu-wsl.ps1` | PowerShell as Administrator | Installs Ubuntu 24.04 under WSL2 (skips if it is already there) |
| 2 | `02-ubuntu-install-python-env.sh` | Ubuntu | Creates a Python environment and installs the packages in `requirements.txt` |
| 3 | `03-ubuntu-download-district.sh` | Ubuntu | Downloads the Faisalabad district outline from geoBoundaries |
| 4 | `04-ubuntu-search-scenes.sh` | Ubuntu | Finds the season's Sentinel-2 scenes on Microsoft Planetary Computer |
| 5 | `05-ubuntu-build-monthly-ndvi.sh` | Ubuntu | Masks clouds, builds one median NDVI map per month and the district statistics |
| 6 | `06-ubuntu-make-chart-and-maps.sh` | Ubuntu | Draws the green-up curve and the monthly maps, prints the headline |
| 7 | `07-windows-open-results.ps1` | PowerShell | Shows the headline and opens the `outputs` folder |

`faisalabad.env` holds the run's inputs: district, season dates, cloud limit, pixel size and the NDVI value that counts as green. Edit it to try another district or season.

## Running the PowerShell scripts

Windows blocks PowerShell scripts by default, so start each one like this from the repo folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\01-windows-install-ubuntu-wsl.ps1
```

## Running the Ubuntu scripts

In the Ubuntu window, go to the repo folder and run each file with `bash`. Windows drives appear under `/mnt/c/...`:

```bash
cd /mnt/c/Users/<you>/Documents/GitHub/faisalabad-wheat-ndvi
bash 02-ubuntu-install-python-env.sh
bash 03-ubuntu-download-district.sh
```

## What you get

| File | Contents |
|---|---|
| `outputs/ndvi_monthly.csv` | Mean and median NDVI, clear-view share and green share for each month |
| `outputs/ndvi_curve.png` | Mean NDVI and the share of the district above the green threshold |
| `outputs/ndvi_maps.png` | One NDVI map per month |
| `outputs/scenes.csv` | Every Sentinel-2 scene used, with date, tile and cloud cover |
| `outputs/rasters/ndvi_YYYY-MM.tif` | Monthly NDVI GeoTIFFs for QGIS or ArcGIS (not committed) |

## Results

_Run the steps, then replace this line with the headline from `outputs/headline.txt`._

![Green-up curve](outputs/ndvi_curve.png)

![Monthly NDVI maps](outputs/ndvi_maps.png)

## How it works

- **Scenes:** Sentinel-2 Level-2A surface reflectance, filtered by scene cloud cover.
- **Offset fix:** scenes processed since 25 January 2022 store reflectance + 1000. The loader groups scenes by processing baseline and puts them back on one scale before computing NDVI.
- **Cloud mask:** pixels classed as no data, saturated, cloud, cloud shadow, cirrus or snow in the scene classification band (SCL) are dropped.
- **Composite:** NDVI = (NIR − Red) / (NIR + Red) from bands B08 and B04, then the per-pixel median of all clear views in each month.
- **Statistics:** computed only inside the district outline. "Clear view" is the share of the district with at least one cloud-free pixel that month.

## Limits

NDVI shows all green vegetation, not wheat alone; orchards, fodder and trees count too. The default 40 m pixel blends small fields; set `RESOLUTION=10` for field-level maps (slower, more downloading). A month with heavy cloud can have a low clear-view share, so check that column before reading its NDVI.

## Data and credits

- Contains modified Copernicus Sentinel data, accessed through [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a).
- District boundary: [geoBoundaries](https://www.geoboundaries.org) (CC BY 4.0).
