from pathlib import Path

import numpy as np
import rasterio
from fastapi import APIRouter, HTTPException


router = APIRouter(
    prefix="/api/site-intelligence",
    tags=["Site Intelligence"],
)


def classify_site(score: float) -> str:
    if score >= 0.75:
        return "Highly Suitable"
    elif score >= 0.60:
        return "Suitable"
    elif score >= 0.45:
        return "Moderate"
    elif score >= 0.30:
        return "Low Suitability"
    else:
        return "Unsuitable"


def normalize(value: float, minimum: float, maximum: float) -> float:
    if maximum <= minimum:
        return 0.5

    result = (value - minimum) / (maximum - minimum)

    return float(np.clip(result, 0.0, 1.0))


@router.get("/rank")
def rank_site(
    ohrc_path: str,
    dfsar_path: str,
    tmc_path: str,
    lro_path: str,
):
    """
    Generate a prototype lunar site suitability score
    using statistics from all four sensor rasters.
    """

    paths = {
        "OHRC": Path(ohrc_path),
        "DFSAR": Path(dfsar_path),
        "TMC": Path(tmc_path),
        "LRO": Path(lro_path),
    }

    for sensor, path in paths.items():

        if not path.exists():

            raise HTTPException(
                status_code=404,
                detail=(
                    f"{sensor} raster file not found: "
                    f"{path}"
                ),
            )

    statistics = {}

    try:

        for sensor, path in paths.items():

            with rasterio.open(path) as dataset:

                data = dataset.read(1).astype(
                    np.float32
                )

                nodata = dataset.nodata

                if nodata is not None:

                    data = data[
                        data != nodata
                    ]

                data = data[
                    np.isfinite(data)
                ]

                if data.size == 0:

                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"{sensor} raster contains "
                            "no valid pixels."
                        ),
                    )

                statistics[sensor] = {
                    "mean": float(np.mean(data)),
                    "std": float(np.std(data)),
                    "minimum": float(np.min(data)),
                    "maximum": float(np.max(data)),
                }


    except rasterio.errors.RasterioIOError as exc:

        raise HTTPException(
            status_code=400,
            detail=f"Could not read raster: {exc}",
        )


    # -----------------------------------------------------
    # SENSOR SUITABILITY COMPONENTS
    # -----------------------------------------------------

    ohrc = statistics["OHRC"]
    dfsar = statistics["DFSAR"]
    tmc = statistics["TMC"]
    lro = statistics["LRO"]


    optical_quality = normalize(
        ohrc["mean"],
        ohrc["minimum"],
        ohrc["maximum"],
    )


    radar_response = normalize(
        dfsar["mean"],
        dfsar["minimum"],
        dfsar["maximum"],
    )


    terrain_quality = normalize(
        tmc["mean"],
        tmc["minimum"],
        tmc["maximum"],
    )


    lunar_reference = normalize(
        lro["mean"],
        lro["minimum"],
        lro["maximum"],
    )


    # -----------------------------------------------------
    # SITE SUITABILITY SCORE
    # -----------------------------------------------------

    weights = {
        "OHRC": 0.25,
        "DFSAR": 0.30,
        "TMC": 0.25,
        "LRO": 0.20,
    }


    sensor_scores = {
        "OHRC": optical_quality,
        "DFSAR": radar_response,
        "TMC": terrain_quality,
        "LRO": lunar_reference,
    }


    unified_score = (
        sensor_scores["OHRC"] * weights["OHRC"]
        + sensor_scores["DFSAR"] * weights["DFSAR"]
        + sensor_scores["TMC"] * weights["TMC"]
        + sensor_scores["LRO"] * weights["LRO"]
    )


    unified_score = float(
        np.clip(unified_score, 0.0, 1.0)
    )


    percentage = unified_score * 100.0


    classification = classify_site(
        unified_score
    )


    # -----------------------------------------------------
    # SITE RANKING COMPONENTS
    # -----------------------------------------------------

    ranking_components = {

        "optical_surface": round(
            optical_quality,
            4,
        ),

        "radar_terrain": round(
            radar_response,
            4,
        ),

        "terrain_mapping": round(
            terrain_quality,
            4,
        ),

        "lunar_reference": round(
            lunar_reference,
            4,
        ),
    }


    return {

        "status": "success",

        "module": "Site Intelligence",

        "site_suitability": {

            "score": round(
                unified_score,
                4,
            ),

            "percentage": round(
                percentage,
                2,
            ),

            "classification":
                classification,
        },

        "ranking_components":
            ranking_components,

        "sensor_scores": {
            sensor: round(
                score,
                4,
            )
            for sensor, score
            in sensor_scores.items()
        },

        "weights": weights,

        "sensor_statistics": statistics,

        "recommendation": (
            "High-priority candidate for further "
            "scientific validation."
            if unified_score >= 0.60
            else
            "Candidate requires additional validation "
            "before mission prioritization."
        ),

        "note": (
            "Prototype site-intelligence score derived "
            "from multi-sensor raster statistics. "
            "It is a decision-support indicator and "
            "not a direct geological or mission-certified "
            "site assessment."
        ),
    }