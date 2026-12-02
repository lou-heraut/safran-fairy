# SPDX-FileCopyrightText: 2026 Louis Héraut <louis.heraut@inrae.fr>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Turn the per variable Parquet files into georeferenced NetCDF.

The storage layout is chosen here and inherited by the assembled file, since
ncrcat takes the chunking of its first input.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from pyproj import CRS

from . import __version__
from .report import banner, human_size, line, phase, summary


# Storage layout of the produced NetCDF, in (time, y, x). The spatial tile is
# what matters: with 16 x 16 tiles a basin average over the whole record costs
# 0.17 s instead of 8.70 s. The time depth barely changes those reads, and a
# small one keeps map reads fast, so it is fixed rather than derived from the
# file length: that way the layout of the assembled file does not depend on
# which yearly file comes first. Measured, see dev/decisions.md.
TIME_CHUNK = 128
SPACE_CHUNK = 16

EPSG = 27572  # Lambert II étendu
CONVENTIONS = "CF-1.10"
REFERENCES = ("https://www.data.gouv.fr/datasets/6569b27598256cc583c917a7 ; "
              "https://doi.org/10.57745/BAZ12C")


def read_grid(grid_file):
    """
    Read the reference grid supplied by Météo-France.

    Returns:
        pandas.DataFrame: indexed by (y, x) in metres, columns "lat" and "lon".

    Notes:
        - The file uses semicolons and decimal commas.
        - The coordinates are copied as they are, never reprojected: they are
          the producer's.
    """
    grid = pd.read_csv(grid_file, sep=";", decimal=",")
    grid = grid.rename(columns={"LAMBX (hm)": "x", "LAMBY (hm)": "y",
                                "LAT_DG": "lat", "LON_DG": "lon"})
    grid["x"] *= 100
    grid["y"] *= 100
    return grid.set_index(["y", "x"])[["lat", "lon"]]


def regular_axes(grid_file):
    """
    The complete x and y axes of the SAFRAN grid, at a regular 8 km step.

    The axes come from the reference grid, not from the data present: one
    column of the rectangle holds no point, and rebuilding the axes from the
    data would drop it, making the axis irregular. Measured: in that state GDAL
    refuses to georeference the file and reads it in pixel coordinates. This
    also guarantees that every yearly file shares exactly the same grid, which
    ncrcat needs to concatenate them.
    """
    grid = read_grid(grid_file).reset_index()
    step = 8000
    x = np.arange(grid["x"].min(), grid["x"].max() + step, step)
    y = np.arange(grid["y"].min(), grid["y"].max() + step, step)
    return x, y


def add_lat_lon(ds, grid_file):
    """
    Add latitude and longitude as two dimensional auxiliary variables.

    The file stays in Lambert II étendu: these two arrays are added without
    replacing anything, so that a user can place a point without knowing how
    to reproject. Measured cost: about 150 kB on a 422 MB file.

    They are named "latitude" and "longitude", not "lat" and "lon": the GDAL
    netCDF driver takes the short names for geolocation arrays and then gives
    up the geotransform, which makes the file unreadable as a raster. Checked
    on both forms.
    """
    grid = read_grid(grid_file)
    shape = (ds.sizes["y"], ds.sizes["x"])
    lat = np.full(shape, np.nan)
    lon = np.full(shape, np.nan)
    index_y = {v: i for i, v in enumerate(ds.y.values)}
    index_x = {v: i for i, v in enumerate(ds.x.values)}

    missing = 0
    for (y, x), row in grid.iterrows():
        i, j = index_y.get(y), index_x.get(x)
        if i is None or j is None:
            missing += 1
            continue
        lat[i, j], lon[i, j] = row["lat"], row["lon"]
    if missing:
        line(f"⚠️  {missing} point(s) de la grille hors du domaine du fichier")

    ds = ds.assign(
        latitude=(("y", "x"), lat, {"standard_name": "latitude",
                                    "long_name": "latitude",
                                    "units": "degrees_north"}),
        longitude=(("y", "x"), lon, {"standard_name": "longitude",
                                     "long_name": "longitude",
                                     "units": "degrees_east"}))
    return ds


def add_time_bounds(ds, bounds):
    """
    Add the bounds of the daily aggregation window.

    Args:
        bounds (str): offsets in hours from midnight UTC of the day the date
                      carries, as "start:end". E.g. "6:30" for ]06UTC-06UTC],
                      "-6:18" for ]18UTC-18UTC].

    Notes:
        - The direction of ]06UTC-06UTC] was established on the data, over
          53 241 days of snowmelt, that of ]18UTC-18UTC] by correlation. See
          dev/decisions.md.
        - Nothing is added for an instantaneous value or an unknown window.
    """
    start_hours, end_hours = (int(v) for v in bounds.split(":"))
    days = pd.DatetimeIndex(ds.time.values)
    bnds = np.stack([days + timedelta(hours=start_hours),
                     days + timedelta(hours=end_hours)], axis=1)
    ds = ds.assign(time_bnds=(("time", "nv"), bnds))
    ds.time.attrs["bounds"] = "time_bnds"
    return ds


def var_title(var, metadata_variables):
    """Human readable name of a variable, falling back on its code."""
    if var in metadata_variables.index:
        return str(metadata_variables.loc[var]["description"])
    return var


def convert_file(parquet_file, convert_dir, variables_file, grid_file) -> Path:
    """
    Convert one Parquet file into a georeferenced NetCDF and return its path.

    The grid always comes from the reference file: without it the axes would
    be read from the data, one column short, and the file could not be
    georeferenced.
    """
    parquet_file = Path(parquet_file)
    metadata_variables = pd.read_csv(variables_file, index_col="variable")

    var = parquet_file.stem.split("_QUOT_SIM2")[0]

    data = pd.read_parquet(parquet_file)
    data = data.rename(columns={"LAMBX": "L2_X", "LAMBY": "L2_Y", "DATE": "time"})
    data["L2_X"] = data["L2_X"] * 100
    data["L2_Y"] = data["L2_Y"] * 100
    # Read as text: pandas announces that it will take the integer 19580801 for
    # an offset from 1970, format or not.
    data["time"] = pd.to_datetime(data["time"].astype(str), format="%Y%m%d")

    ds = (data.set_index(["time", "L2_Y", "L2_X"])
              .to_xarray()
              .rename({"L2_Y": "y", "L2_X": "x"}))

    # Global metadata
    ds.attrs["Conventions"] = CONVENTIONS
    ds.attrs["title"] = f"SIM2 {var} : {var_title(var, metadata_variables)}"
    ds.attrs["history"] = (
        f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} : produit par "
        f"safran-fairy {__version__} depuis {parquet_file.name}")
    ds.attrs["references"] = REFERENCES
    ds.attrs["crs"] = f"EPSG:{EPSG}"
    ds.attrs["grid_mapping_name"] = "lambert_conformal_conic"
    ds.attrs["spatial_resolution"] = "8 km (0.072°)"
    ds.attrs["projection"] = "Lambert II étendu"
    ds.attrs["source"] = "SAFRAN-ISBA-MODCOU (SIM2)"
    ds.attrs["institution"] = "Météo-France"

    # Coordinate metadata
    ds["x"].attrs = {
        "standard_name": "projection_x_coordinate",
        "long_name": "x coordinate of projection (Lambert II étendu)",
        "units": "m",
        "axis": "X"
    }

    ds["y"].attrs = {
        "standard_name": "projection_y_coordinate",
        "long_name": "y coordinate of projection (Lambert II étendu)",
        "units": "m",
        "axis": "Y"
    }

    ds["time"].attrs = {
        "standard_name": "time",
        "long_name": "time",
        "axis": "T"
    }

    # CRS variable
    ds["crs"] = xr.DataArray(
        data=0,
        attrs={
            "grid_mapping_name": "lambert_conformal_conic",
            "longitude_of_central_meridian": 2.337229,
            "latitude_of_projection_origin": 46.8,
            "standard_parallel": [45.898919, 47.696014],
            "false_easting": 600000.0,
            "false_northing": 2200000.0,
            "semi_major_axis": 6378249.2,
            "semi_minor_axis": 6356515.0,
            "inverse_flattening": 293.46602,
            # WKT and not "EPSG:27572": GDAL reads both attributes as WKT, and
            # failed on "missing [" before a string that is not. Without them
            # the file opens with no coordinate system, so it lines up with
            # nothing in a GIS. The WKT comes from the EPSG database rather than
            # being copied here, so that it cannot drift.
            "crs_wkt": CRS.from_epsg(EPSG).to_wkt(),
            "spatial_ref": CRS.from_epsg(EPSG).to_wkt(),
        }
    )

    # Variable metadata, from the CSV
    if var in metadata_variables.index:
        var_meta = metadata_variables.loc[var]
        ds[var].attrs["long_name"] = var_meta["description"]
        # "units" carries the udunits form, which CF requires: "°C" is not
        # parseable, "degC" is. The human readable form stays in long_name.
        ds[var].attrs["units"] = var_meta["unite_cf"]
        for source, target in [("standard_name", "standard_name"),
                               ("cell_methods", "cell_methods")]:
            value = var_meta[source]
            if pd.notna(value) and str(value).strip():
                ds[var].attrs[target] = str(value)
        if pd.notna(var_meta["precision"]):
            ds[var].attrs["precision"] = var_meta["precision"]
        if pd.notna(var_meta["periode_agregation"]):
            ds[var].attrs["aggregation_period"] = var_meta["periode_agregation"]
        ds[var].attrs["grid_mapping"] = "crs"

    # The grid comes from the reference: one column of the rectangle holds no
    # point, and deducing it from the data would drop it.
    x, y = regular_axes(grid_file)
    ds = ds.reindex(x=x, y=y)
    ds = add_lat_lon(ds, grid_file)
    if var in metadata_variables.index:
        bounds = metadata_variables.loc[var]["bornes_h"]
        if pd.notna(bounds) and str(bounds).strip():
            ds = add_time_bounds(ds, str(bounds).strip())

    output_file = Path(convert_dir) / parquet_file.with_suffix(".nc").name
    encoding = {
        var: {"zlib": True, "complevel": 4, "dtype": "float32",
              "chunksizes": (min(TIME_CHUNK, ds.sizes["time"]),
                             min(SPACE_CHUNK, ds.sizes["y"]),
                             min(SPACE_CHUNK, ds.sizes["x"]))},
        "time": {"units": "days since 1970-01-01 00:00:00",
                 "calendar": "standard", "dtype": "float64"},
        "latitude": {"zlib": True, "complevel": 4, "dtype": "float32"},
        "longitude": {"zlib": True, "complevel": 4, "dtype": "float32"},
    }
    if "time_bnds" in ds:
        encoding["time_bnds"] = {"units": "days since 1970-01-01 00:00:00",
                                 "calendar": "standard", "dtype": "float64"}
    encoding = {k: v for k, v in encoding.items() if k in ds.variables}

    ds.to_netcdf(output_file, encoding=encoding, unlimited_dims=["time"])
    return output_file


def convert(split_dir, convert_dir, files=None, *, variables_file, grid_file,
            verbose: bool = True) -> list[Path]:
    """
    Convert the Parquet files into georeferenced NetCDF files.

    Args:
        split_dir (str | Path):      folder of the Parquet files.
        convert_dir (str | Path):    output folder, created if missing.
        files (list[Path], optional): Parquet files to convert. If None, every
                                     *.parquet of split_dir.
        variables_file (str | Path): table of the variables, for the metadata.
        grid_file (str | Path):      reference grid.
        verbose (bool):              False when the caller reports by itself,
                                     as the processing loop does.

    Returns:
        list[Path]: the NetCDF files written, e.g. convert_dir/T_QUOT_SIM2_1958.nc

    Notes:
        - CRS: EPSG:27572 (Lambert II étendu).
        - Compression: zlib level 4, variables in float32, time in float64.
    """
    Path(convert_dir).mkdir(parents=True, exist_ok=True)
    if files is None:
        files = sorted(Path(split_dir).glob("*.parquet"))

    if verbose:
        banner("convert")
        phase("CONVERSION", f"{len(files)} fichier(s)")

    converted_files = []
    for i, file in enumerate(files, 1):
        output_file = convert_file(file, convert_dir, variables_file, grid_file)
        converted_files.append(output_file)
        if verbose:
            line(f"[{i}/{len(files)}] {output_file.name}")

    if verbose:
        summary({"NetCDF": len(converted_files),
                 "volume": human_size(sum(f.stat().st_size for f in converted_files))})
    return converted_files
