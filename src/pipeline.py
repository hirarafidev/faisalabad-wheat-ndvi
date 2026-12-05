"""Faisalabad wheat season from Sentinel-2: monthly NDVI maps and a green-up curve.

Each numbered step script runs one command here:
    check     test that the Python packages import
    boundary  download the district outline from geoBoundaries
    search    find Sentinel-2 scenes for the season on Planetary Computer
    ndvi      build one cloud-free NDVI map per month and district statistics
    report    draw the curve and the monthly maps, write the headline
"""
from __future__ import annotations

import math
import sys

import numpy as np
import pandas as pd

import geo_common as gc

SETTINGS = "faisalabad.env"
DISTRICT_FILE = gc.DATA / "district.geojson"
SCENES_FILE = gc.DATA / "scenes.json"
TABLE_FILE = gc.OUTPUTS / "ndvi_monthly.csv"


def ndvi_stats(composite: np.ndarray, inside: np.ndarray, green_threshold: float) -> dict:
    """District statistics for one monthly NDVI composite."""
    n_inside = int(inside.sum())
    if n_inside == 0:
        raise ValueError("The district mask is empty.")
    valid = inside & np.isfinite(composite)
    if not valid.any():
        return {"mean_ndvi": np.nan, "median_ndvi": np.nan, "clear_pct": 0.0, "green_pct": np.nan}
    values = composite[valid]
    return {
        "mean_ndvi": round(float(values.mean()), 4),
        "median_ndvi": round(float(np.median(values)), 4),
        "clear_pct": round(100.0 * float(valid.sum()) / n_inside, 1),
        "green_pct": round(100.0 * float((values > green_threshold).mean()), 1),
    }


def read_district():
    import geopandas as gpd

    if not DISTRICT_FILE.exists():
        raise SystemExit("district.geojson not found. Run step 03 first.")
    district = gpd.read_file(DISTRICT_FILE).to_crs(4326)
    lon, lat = district.geometry.iloc[0].centroid.coords[0]
    return district, tuple(district.total_bounds), gc.utm_epsg(lon, lat)


def cmd_check(cfg):
    import geopandas, matplotlib, odc.stac, planetary_computer, pystac_client, rasterio, xarray  # noqa: F401

    gc.say("Python environment ready.")


def cmd_boundary(cfg):
    gc.ensure_dirs()
    units = gc.admin_boundaries(cfg["COUNTRY_ISO3"], cfg["ADMIN_LEVEL"])
    matches = gc.pick_units(units, cfg["DISTRICT"])
    names = ", ".join(matches["shapeName"].astype(str))
    district = matches.dissolve().reset_index(drop=True)[["geometry"]]
    district["name"] = cfg["DISTRICT"]
    district.to_file(DISTRICT_FILE, driver="GeoJSON")
    _, _, epsg = read_district()
    area = district.to_crs(epsg).area.sum() / 1e6
    gc.say(f"District: {names}, {area:,.0f} km2. Working grid: EPSG:{epsg}")


def cmd_search(cfg):
    _, bbox, _ = read_district()
    items = gc.search_pc(
        "sentinel-2-l2a", bbox, cfg["START_DATE"], cfg["END_DATE"],
        query={"eo:cloud_cover": {"lt": float(cfg["MAX_CLOUD"])}},
    )
    if not items:
        raise SystemExit("No scenes found. Raise MAX_CLOUD or change the dates in faisalabad.env.")
    gc.save_items(items, SCENES_FILE)
    table = pd.DataFrame(
        {
            "id": item.id,
            "date": item.datetime.date().isoformat(),
            "cloud_pct": item.properties.get("eo:cloud_cover"),
            "tile": item.properties.get("s2:mgrs_tile"),
            "baseline": item.properties.get("s2:processing_baseline"),
        }
        for item in items
    ).sort_values(["date", "tile"])
    table.to_csv(gc.OUTPUTS / "scenes.csv", index=False)
    gc.say(f"Found {len(table)} scenes on {table['date'].nunique()} dates.")
    per_month = table.assign(month=table["date"].str[:7]).groupby("month")["date"].nunique()
    for month, dates in per_month.items():
        gc.say(f"  {month}: {dates} dates")


def cmd_ndvi(cfg):
    district, bbox, epsg = read_district()
    items = gc.read_items(SCENES_FILE)
    resolution = float(cfg["RESOLUTION"])
    threshold = float(cfg["GREEN_NDVI"])

    by_month: dict[str, list] = {}
    for item in items:
        by_month.setdefault(item.datetime.strftime("%Y-%m"), []).append(item)

    rows, inside = [], None
    for month in sorted(by_month):
        group = by_month[month]
        gc.say(f"{month}: {len(group)} scenes ...")
        ds = gc.load_s2(group, ["B04", "B08", "SCL"], bbox, epsg, resolution)
        usable = ~ds["SCL"].isin(gc.SCL_UNUSABLE)
        ndvi = gc.normalized_difference(ds["B08"], ds["B04"]).where(usable)
        composite = gc.median_over_time(ndvi)

        gbox = ds.odc.geobox
        crs, transform = str(gbox.crs), gbox.transform
        if inside is None:
            inside = gc.polygon_mask(district, crs, transform, composite.shape)
        composite[~inside] = np.nan
        gc.write_geotiff(gc.RASTERS / f"ndvi_{month}.tif", composite, crs, transform, nodata=np.nan)

        stats = ndvi_stats(composite, inside, threshold)
        rows.append({"month": month, "scenes": len(group), **stats})
        gc.say(
            f"  mean NDVI {stats['mean_ndvi']:.3f} | clear view {stats['clear_pct']:.0f}% "
            f"| green {stats['green_pct']:.0f}%"
        )

    pd.DataFrame(rows).to_csv(TABLE_FILE, index=False)
    gc.say(f"Saved {TABLE_FILE.relative_to(gc.ROOT)} and {len(rows)} GeoTIFFs in outputs/rasters/")


def cmd_report(cfg):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    if not TABLE_FILE.exists():
        raise SystemExit("ndvi_monthly.csv not found. Run step 05 first.")
    table = pd.read_csv(TABLE_FILE)
    district, _, _ = read_district()
    threshold = float(cfg["GREEN_NDVI"])
    name = cfg["DISTRICT"]
    months = pd.to_datetime(table["month"])

    # 1. Green-up curve
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(months, table["green_pct"], width=20, color="#c7e9c0", label=f"Share of district with NDVI > {threshold}")
    ax.set_ylabel("% of district green")
    ax.set_ylim(0, 100)
    ax2 = ax.twinx()
    ax2.plot(months, table["mean_ndvi"], color="#238b45", marker="o", linewidth=2, label="Mean NDVI")
    ax2.set_ylabel("Mean NDVI")
    ax2.set_ylim(0, 1)
    ax.set_title(f"{name} district: crop greenness by month (Sentinel-2)")
    handles = ax.get_legend_handles_labels()[0] + ax2.get_legend_handles_labels()[0]
    labels = ax.get_legend_handles_labels()[1] + ax2.get_legend_handles_labels()[1]
    ax.legend(handles, labels, loc="upper left", frameon=False)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.tight_layout()
    fig.savefig(gc.OUTPUTS / "ndvi_curve.png", dpi=150)
    plt.close(fig)

    # 2. One NDVI map per month
    count = len(table)
    cols = min(3, count)
    rows = math.ceil(count / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(4.2 * cols, 4.2 * rows), squeeze=False)
    image = None
    for ax, month in zip(axes.flat, table["month"]):
        arr, crs, transform, _ = gc.read_geotiff(gc.RASTERS / f"ndvi_{month}.tif")
        extent = gc.raster_extent(transform, arr.shape)
        image = ax.imshow(gc.decimate(arr), cmap="RdYlGn", vmin=0, vmax=0.9, extent=extent)
        district.to_crs(crs).boundary.plot(ax=ax, color="black", linewidth=0.6)
        ax.set_title(pd.Timestamp(month).strftime("%B %Y"))
        ax.set_axis_off()
    for ax in axes.flat[count:]:
        ax.set_axis_off()
    if image is not None:
        fig.colorbar(image, ax=axes.ravel().tolist(), shrink=0.6, label="NDVI")
    fig.suptitle(f"{name} district: monthly cloud-free NDVI", fontsize=14)
    fig.savefig(gc.OUTPUTS / "ndvi_maps.png", dpi=130, bbox_inches="tight")
    plt.close(fig)

    # 3. Headline for the README and the repo's About box
    ranked = table.dropna(subset=["mean_ndvi"])
    if ranked.empty:
        raise SystemExit("No month had a clear view of the district.")
    peak = ranked.loc[ranked["mean_ndvi"].idxmax()]
    headline = (
        f"Peak greenness in {pd.Timestamp(peak['month']):%B %Y}: mean NDVI {peak['mean_ndvi']:.2f}, "
        f"with {peak['green_pct']:.0f}% of {name} district above NDVI {threshold}."
    )
    (gc.OUTPUTS / "headline.txt").write_text(headline + "\n", encoding="utf-8")
    gc.say("Saved outputs/ndvi_curve.png and outputs/ndvi_maps.png")
    gc.say(headline)


COMMANDS = {
    "check": cmd_check,
    "boundary": cmd_boundary,
    "search": cmd_search,
    "ndvi": cmd_ndvi,
    "report": cmd_report,
}


def main(argv: list[str]) -> None:
    if len(argv) != 2 or argv[1] not in COMMANDS:
        raise SystemExit(f"usage: python src/pipeline.py [{'|'.join(COMMANDS)}]")
    gc.ensure_dirs()
    COMMANDS[argv[1]](gc.load_env(SETTINGS))


if __name__ == "__main__":
    main(sys.argv)
