from pathlib import Path

import numpy as np
import rasterio
from fastapi import APIRouter, HTTPException

from backend.services.sensor_fusion import (
    fuse_sensors,
)


router = APIRouter(
    prefix="/api/fusion",
    tags=["Multi-Sensor Fusion"],
)


# ============================================================
# RASTER READER
# ============================================================

def read_raster_statistics(
    file_path: str,
):
    """
    Read raster and return common statistics.
    """

    path = Path(file_path)

    if not path.exists():

        raise HTTPException(
            status_code=404,
            detail=(
                f"Raster file not found: "
                f"{file_path}"
            ),
        )

    try:

        with rasterio.open(path) as dataset:

            data = dataset.read(
                1,
                masked=True,
            )

            values = data.filled(
                np.nan
            )

            valid = values[
                np.isfinite(values)
            ]

            if valid.size == 0:

                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Raster contains no "
                        f"valid pixels: {path.name}"
                    ),
                )

            return {
                "filename": path.name,

                "width": int(
                    dataset.width
                ),

                "height": int(
                    dataset.height
                ),

                "bands": int(
                    dataset.count
                ),

                "crs": str(
                    dataset.crs
                ),

                "resolution": {
                    "x": float(
                        dataset.res[0]
                    ),
                    "y": float(
                        dataset.res[1]
                    ),
                },

                "mean": float(
                    np.mean(valid)
                ),

                "std": float(
                    np.std(valid)
                ),

                "minimum": float(
                    np.min(valid)
                ),

                "maximum": float(
                    np.max(valid)
                ),
            }

    except rasterio.errors.RasterioIOError as exc:

        raise HTTPException(
            status_code=400,
            detail=(
                f"Could not read raster "
                f"{path.name}: {exc}"
            ),
        )


# ============================================================
# SENSOR-SPECIFIC ANALYSIS
# ============================================================

def analyze_dfsar(
    file_path: str,
):
    """
    Calculate DFSAR low/high backscatter evidence.
    """

    stats = read_raster_statistics(
        file_path
    )

    mean = stats["mean"]
    std = stats["std"]

    low_threshold = (
        mean - std
    )

    high_threshold = (
        mean + std
    )

    path = Path(file_path)

    with rasterio.open(path) as dataset:

        data = dataset.read(
            1,
            masked=True,
        )

        values = data.filled(
            np.nan
        )

    valid = values[
        np.isfinite(values)
    ]

    low_count = int(
        np.sum(
            values < low_threshold
        )
    )

    high_count = int(
        np.sum(
            values > high_threshold
        )
    )

    total = int(
        valid.size
    )

    stats[
        "low_backscatter_percentage"
    ] = (
        low_count
        / total
        * 100.0
    )

    stats[
        "high_backscatter_percentage"
    ] = (
        high_count
        / total
        * 100.0
    )

    stats[
        "low_backscatter_pixels"
    ] = low_count

    stats[
        "high_backscatter_pixels"
    ] = high_count

    return stats


def analyze_tmc(
    file_path: str,
):
    """
    Calculate TMC terrain hazard information.
    """

    stats = read_raster_statistics(
        file_path
    )

    path = Path(file_path)

    with rasterio.open(path) as dataset:

        data = dataset.read(
            1,
            masked=True,
        )

        elevation = data.filled(
            np.nan
        )

        gradient_y, gradient_x = np.gradient(
            elevation,
            dataset.res[1],
            dataset.res[0],
        )

    slope_radians = np.arctan(
        np.sqrt(
            gradient_x ** 2
            + gradient_y ** 2
        )
    )

    slope_degrees = np.degrees(
        slope_radians
    )

    valid_slope = slope_degrees[
        np.isfinite(slope_degrees)
    ]

    hazard_threshold = 15.0

    hazard_mask = (
        slope_degrees
        > hazard_threshold
    )

    hazard_pixels = int(
        np.sum(hazard_mask)
    )

    valid_pixels = int(
        valid_slope.size
    )

    hazard_percentage = (
        hazard_pixels
        / valid_pixels
        * 100.0
    )

    stats[
        "mean_slope_degrees"
    ] = float(
        np.mean(valid_slope)
    )

    stats[
        "maximum_slope_degrees"
    ] = float(
        np.max(valid_slope)
    )

    stats[
        "hazard_percentage"
    ] = hazard_percentage

    stats[
        "hazard_pixels"
    ] = hazard_pixels

    return stats


def analyze_lro(
    file_path: str,
):
    """
    Calculate LRO contextual anomaly information.
    """

    stats = read_raster_statistics(
        file_path
    )

    low_threshold = (
        stats["mean"]
        - stats["std"]
    )

    high_threshold = (
        stats["mean"]
        + stats["std"]
    )

    path = Path(file_path)

    with rasterio.open(path) as dataset:

        data = dataset.read(
            1,
            masked=True,
        )

        values = data.filled(
            np.nan
        )

    valid = values[
        np.isfinite(values)
    ]

    low_count = int(
        np.sum(
            values < low_threshold
        )
    )

    high_count = int(
        np.sum(
            values > high_threshold
        )
    )

    total = int(
        valid.size
    )

    stats[
        "low_anomaly_percentage"
    ] = (
        low_count
        / total
        * 100.0
    )

    stats[
        "high_anomaly_percentage"
    ] = (
        high_count
        / total
        * 100.0
    )

    stats[
        "low_anomaly_pixels"
    ] = low_count

    stats[
        "high_anomaly_pixels"
    ] = high_count

    return stats


# ============================================================
# MULTI-SENSOR FUSION
# ============================================================

@router.get("/analyze")
def analyze_multisensor(
    ohrc_path: str,
    dfsar_path: str,
    tmc_path: str,
    lro_path: str,
):
    """
    Perform reliability-adjusted multi-sensor fusion.
    """

    try:

        # ----------------------------------------------------
        # Read/analyze sensors
        # ----------------------------------------------------

        ohrc = read_raster_statistics(
            ohrc_path
        )

        dfsar = analyze_dfsar(
            dfsar_path
        )

        tmc = analyze_tmc(
            tmc_path
        )

        lro = analyze_lro(
            lro_path
        )

        # ----------------------------------------------------
        # Fusion
        # ----------------------------------------------------

        sensor_statistics = {

            "OHRC": ohrc,

            "DFSAR": dfsar,

            "TMC": tmc,

            "LRO": lro,
        }

        fusion = fuse_sensors(
            sensor_statistics
        )

        # ----------------------------------------------------
        # Response
        # ----------------------------------------------------

        return {

            "status":
                "success",

            "module":
                "Multi-Sensor Fusion",

            "method":
                "Reliability-adjusted weighted evidence fusion",

            "sensors": {

                "OHRC": {
                    "filename":
                        ohrc["filename"],

                    "evidence_score":
                        fusion[
                            "evidence_scores"
                        ]["OHRC"],

                    "weight":
                        fusion[
                            "weights"
                        ]["OHRC"],

                    "effective_weight":
                        fusion[
                            "effective_weights"
                        ]["OHRC"],

                    "reliability":
                        fusion[
                            "reliability_scores"
                        ]["OHRC"],

                    "contribution":
                        fusion[
                            "contributions"
                        ]["OHRC"],
                },

                "DFSAR": {
                    "filename":
                        dfsar["filename"],

                    "evidence_score":
                        fusion[
                            "evidence_scores"
                        ]["DFSAR"],

                    "weight":
                        fusion[
                            "weights"
                        ]["DFSAR"],

                    "effective_weight":
                        fusion[
                            "effective_weights"
                        ]["DFSAR"],

                    "reliability":
                        fusion[
                            "reliability_scores"
                        ]["DFSAR"],

                    "contribution":
                        fusion[
                            "contributions"
                        ]["DFSAR"],
                },

                "TMC": {
                    "filename":
                        tmc["filename"],

                    "evidence_score":
                        fusion[
                            "evidence_scores"
                        ]["TMC"],

                    "weight":
                        fusion[
                            "weights"
                        ]["TMC"],

                    "effective_weight":
                        fusion[
                            "effective_weights"
                        ]["TMC"],

                    "reliability":
                        fusion[
                            "reliability_scores"
                        ]["TMC"],

                    "contribution":
                        fusion[
                            "contributions"
                        ]["TMC"],
                },

                "LRO": {
                    "filename":
                        lro["filename"],

                    "evidence_score":
                        fusion[
                            "evidence_scores"
                        ]["LRO"],

                    "weight":
                        fusion[
                            "weights"
                        ]["LRO"],

                    "effective_weight":
                        fusion[
                            "effective_weights"
                        ]["LRO"],

                    "reliability":
                        fusion[
                            "reliability_scores"
                        ]["LRO"],

                    "contribution":
                        fusion[
                            "contributions"
                        ]["LRO"],
                },
            },

            "fusion": fusion,

            "raster_metadata": {

                "OHRC":
                    ohrc,

                "DFSAR":
                    dfsar,

                "TMC":
                    tmc,

                "LRO":
                    lro,
            },
        }

    except HTTPException:
        raise

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                f"Multi-sensor fusion failed: "
                f"{exc}"
            ),
        )