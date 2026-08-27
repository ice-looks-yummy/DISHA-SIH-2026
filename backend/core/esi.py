from pathlib import Path

import numpy as np
import rasterio


def calculate_esi(
    ohrc_path: str,
    dfsar_path: str,
    tmc_path: str,
    lro_path: str,
):
    """
    Calculate a simplified Exploration Suitability Index (ESI)
    using the four available lunar sensor datasets.

    OHRC  -> surface/optical suitability
    DFSAR -> radar/subsurface suitability
    TMC   -> terrain/elevation suitability
    LRO   -> supporting lunar observation data

    Also produces an estimated ice-potential score based primarily
    on DFSAR response and supporting sensor information.

    This is a normalized engineering/scoring model for the prototype.
    It is NOT a direct scientific measurement of water ice.
    """

    paths = {
        "OHRC": Path(ohrc_path),
        "DFSAR": Path(dfsar_path),
        "TMC": Path(tmc_path),
        "LRO": Path(lro_path),
    }

    for sensor, path in paths.items():
        if not path.exists():
            raise FileNotFoundError(
                f"{sensor} raster file not found: {path}"
            )

    sensor_stats = {}

    for sensor, path in paths.items():

        with rasterio.open(path) as dataset:

            data = dataset.read(1).astype(np.float32)

            nodata = dataset.nodata

            if nodata is not None:
                data = data[data != nodata]

            data = data[np.isfinite(data)]

            if data.size == 0:
                raise ValueError(
                    f"{sensor} raster contains no valid data."
                )

            sensor_stats[sensor] = {
                "mean": float(np.mean(data)),
                "std": float(np.std(data)),
                "minimum": float(np.min(data)),
                "maximum": float(np.max(data)),
            }

    # ---------------------------------------------------------
    # NORMALIZATION
    # ---------------------------------------------------------

    def normalize(value, minimum, maximum):

        if maximum == minimum:
            return 0.5

        score = (
            (value - minimum)
            / (maximum - minimum)
        )

        return float(
            np.clip(score, 0.0, 1.0)
        )

    # ---------------------------------------------------------
    # SENSOR SCORES
    # ---------------------------------------------------------

    # OHRC:
    # Optical response. Higher normalized mean represents
    # stronger surface-information contribution.

    ohrc_score = normalize(
        sensor_stats["OHRC"]["mean"],
        sensor_stats["OHRC"]["minimum"],
        sensor_stats["OHRC"]["maximum"],
    )


    # DFSAR:
    # Radar response. Used as an indicator for possible
    # subsurface/volatile-related characteristics.

    dfsar_score = normalize(
        sensor_stats["DFSAR"]["mean"],
        sensor_stats["DFSAR"]["minimum"],
        sensor_stats["DFSAR"]["maximum"],
    )


    # TMC:
    # Terrain/elevation contribution.

    tmc_score = normalize(
        sensor_stats["TMC"]["mean"],
        sensor_stats["TMC"]["minimum"],
        sensor_stats["TMC"]["maximum"],
    )


    # LRO:
    # Supporting observation contribution.

    lro_score = normalize(
        sensor_stats["LRO"]["mean"],
        sensor_stats["LRO"]["minimum"],
        sensor_stats["LRO"]["maximum"],
    )


    # ---------------------------------------------------------
    # EXPLORATION SUITABILITY INDEX
    # ---------------------------------------------------------

    weights = {
        "OHRC": 0.25,
        "DFSAR": 0.30,
        "TMC": 0.25,
        "LRO": 0.20,
    }


    esi_score = (
        ohrc_score * weights["OHRC"]
        + dfsar_score * weights["DFSAR"]
        + tmc_score * weights["TMC"]
        + lro_score * weights["LRO"]
    )


    esi_percentage = esi_score * 100.0


    # ---------------------------------------------------------
    # ICE POTENTIAL ESTIMATION
    # ---------------------------------------------------------

    # DFSAR receives the largest contribution because radar
    # information is particularly useful for subsurface
    # characterization.
    #
    # OHRC/TMC/LRO provide supporting environmental context.

    ice_score = (
        dfsar_score * 0.55
        + ohrc_score * 0.15
        + tmc_score * 0.15
        + lro_score * 0.15
    )


    ice_percentage = ice_score * 100.0


    # ---------------------------------------------------------
    # QUALITATIVE CLASSIFICATION
    # ---------------------------------------------------------

    def classify(score):

        if score >= 0.75:
            return "High"

        if score >= 0.50:
            return "Moderate"

        if score >= 0.25:
            return "Low"

        return "Very Low"


    esi_class = classify(esi_score)

    ice_class = classify(ice_score)


    # ---------------------------------------------------------
    # RETURN RESULT
    # ---------------------------------------------------------

    return {
        "status": "success",

        "module": "ESI + Ice Estimation",

        "esi": {
            "score": round(esi_score, 4),
            "percentage": round(esi_percentage, 2),
            "classification": esi_class,
            "weights": weights,
        },

        "ice_estimation": {
            "score": round(ice_score, 4),
            "percentage": round(ice_percentage, 2),
            "classification": ice_class,
            "note": (
                "Prototype ice-potential indicator based on "
                "multi-sensor raster statistics. It is not "
                "a direct measurement of water ice."
            ),
        },

        "sensor_scores": {
            "OHRC": round(ohrc_score, 4),
            "DFSAR": round(dfsar_score, 4),
            "TMC": round(tmc_score, 4),
            "LRO": round(lro_score, 4),
        },

        "sensor_statistics": sensor_stats,
    }