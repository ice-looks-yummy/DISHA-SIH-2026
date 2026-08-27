from typing import Dict, Any

import numpy as np


# ============================================================
# SENSOR WEIGHTS
# ============================================================

DEFAULT_WEIGHTS = {
    "OHRC": 0.30,
    "DFSAR": 0.25,
    "TMC": 0.25,
    "LRO": 0.20,
}


# ============================================================
# UTILITY FUNCTIONS
# ============================================================

def clamp(value: float, minimum: float = 0.0, maximum: float = 1.0):
    """Clamp a numeric value to a fixed range."""

    return float(
        np.clip(
            value,
            minimum,
            maximum,
        )
    )


def normalize(
    value: float,
    minimum: float,
    maximum: float,
):
    """
    Normalize a value to the range 0..1.
    """

    if maximum <= minimum:
        return 0.5

    return clamp(
        (value - minimum)
        / (maximum - minimum)
    )


# ============================================================
# SENSOR EVIDENCE
# ============================================================

def calculate_ohrc_evidence(statistics: Dict[str, Any]):
    """
    OHRC evidence.

    Lower optical/elevation values are treated as stronger
    depression evidence because the crater detector operates
    using values below an optimized threshold.
    """

    mean = float(statistics["mean"])
    minimum = float(statistics["minimum"])
    maximum = float(statistics["maximum"])

    normalized = normalize(
        mean,
        minimum,
        maximum,
    )

    depression_evidence = 1.0 - normalized

    return clamp(depression_evidence)


def calculate_dfsar_evidence(statistics: Dict[str, Any]):
    """
    DFSAR evidence.

    Uses the proportion of low-backscatter pixels as an
    anomalous-region indicator.

    Higher low-backscatter percentage contributes stronger
    evidence.
    """

    low_percentage = float(
        statistics.get(
            "low_backscatter_percentage",
            0.0,
        )
    )

    return clamp(
        low_percentage / 50.0
    )


def calculate_tmc_evidence(statistics: Dict[str, Any]):
    """
    TMC terrain evidence.

    Lower terrain hazard is considered more suitable for
    landing/site-selection purposes.

    This produces a suitability score rather than treating
    steep terrain as positive evidence.
    """

    hazard_percentage = float(
        statistics.get(
            "hazard_percentage",
            0.0,
        )
    )

    terrain_suitability = (
        1.0
        - clamp(
            hazard_percentage / 50.0
        )
    )

    return clamp(
        terrain_suitability
    )


def calculate_lro_evidence(statistics: Dict[str, Any]):
    """
    LRO contextual evidence.

    Uses the percentage of low-anomaly pixels as a weak
    contextual indicator.

    LRO has deliberately lower weight because it acts as
    contextual/reference information.
    """

    low_percentage = float(
        statistics.get(
            "low_anomaly_percentage",
            0.0,
        )
    )

    return clamp(
        low_percentage / 50.0
    )


# ============================================================
# RELIABILITY
# ============================================================

def calculate_reliability(
    statistics: Dict[str, Any],
):
    """
    Estimate sensor reliability from raster quality.

    This is an engineering reliability factor, not a
    scientific uncertainty estimate.
    """

    width = int(
        statistics.get(
            "width",
            0,
        )
    )

    height = int(
        statistics.get(
            "height",
            0,
        )
    )

    if width <= 0 or height <= 0:
        return 0.0

    resolution = statistics.get(
        "resolution",
        {},
    )

    resolution_x = float(
        resolution.get(
            "x",
            0,
        )
    )

    resolution_y = float(
        resolution.get(
            "y",
            0,
        )
    )

    # Basic resolution sanity check.
    resolution_score = 1.0

    if (
        resolution_x <= 0
        or resolution_y <= 0
    ):
        resolution_score = 0.5

    # Larger valid rasters receive slightly higher confidence.
    pixel_count = width * height

    coverage_score = clamp(
        np.log10(
            max(pixel_count, 1)
        )
        / 6.0
    )

    reliability = (
        0.7 * resolution_score
        + 0.3 * coverage_score
    )

    return clamp(
        reliability
    )


# ============================================================
# FUSION ENGINE
# ============================================================

def fuse_sensors(
    sensor_statistics: Dict[str, Dict[str, Any]],
    weights: Dict[str, float] | None = None,
):
    """
    Perform reliability-adjusted multi-sensor fusion.

    Parameters
    ----------
    sensor_statistics:
        Dictionary containing statistics for OHRC, DFSAR,
        TMC and LRO.

    weights:
        Optional custom sensor weights.

    Returns
    -------
    Dictionary containing:
        - evidence scores
        - reliability scores
        - effective weights
        - contributions
        - unified score
        - unified percentage
        - agreement score
        - fusion confidence
    """

    if weights is None:
        weights = DEFAULT_WEIGHTS.copy()

    # --------------------------------------------------------
    # Validate weights
    # --------------------------------------------------------

    available_sensors = [
        sensor
        for sensor in weights
        if sensor in sensor_statistics
    ]

    if not available_sensors:
        raise ValueError(
            "No supported sensors available for fusion."
        )

    total_weight = sum(
        float(weights[sensor])
        for sensor in available_sensors
    )

    if total_weight <= 0:
        raise ValueError(
            "Sensor weights must have a positive total."
        )

    normalized_weights = {
        sensor:
            float(weights[sensor])
            / total_weight
        for sensor in available_sensors
    }

    # --------------------------------------------------------
    # Calculate evidence
    # --------------------------------------------------------

    evidence = {}

    if "OHRC" in sensor_statistics:
        evidence["OHRC"] = calculate_ohrc_evidence(
            sensor_statistics["OHRC"]
        )

    if "DFSAR" in sensor_statistics:
        evidence["DFSAR"] = calculate_dfsar_evidence(
            sensor_statistics["DFSAR"]
        )

    if "TMC" in sensor_statistics:
        evidence["TMC"] = calculate_tmc_evidence(
            sensor_statistics["TMC"]
        )

    if "LRO" in sensor_statistics:
        evidence["LRO"] = calculate_lro_evidence(
            sensor_statistics["LRO"]
        )

    # --------------------------------------------------------
    # Reliability
    # --------------------------------------------------------

    reliability = {}

    for sensor in available_sensors:
        reliability[sensor] = calculate_reliability(
            sensor_statistics[sensor]
        )

    # --------------------------------------------------------
    # Reliability-adjusted weights
    # --------------------------------------------------------

    effective_weight_values = {}

    for sensor in available_sensors:

        effective_weight_values[sensor] = (
            normalized_weights[sensor]
            * reliability[sensor]
        )

    effective_weight_total = sum(
        effective_weight_values.values()
    )

    if effective_weight_total <= 0:

        effective_weights = {
            sensor:
                normalized_weights[sensor]
            for sensor in available_sensors
        }

    else:

        effective_weights = {
            sensor:
                effective_weight_values[sensor]
                / effective_weight_total
            for sensor in available_sensors
        }

    # --------------------------------------------------------
    # Weighted fusion
    # --------------------------------------------------------

    unified_score = 0.0

    contributions = {}

    for sensor in available_sensors:

        contribution = (
            evidence[sensor]
            * effective_weights[sensor]
        )

        contributions[sensor] = contribution

        unified_score += contribution

    unified_score = clamp(
        unified_score
    )

    # --------------------------------------------------------
    # Sensor agreement
    # --------------------------------------------------------

    evidence_values = np.array(
        [
            evidence[sensor]
            for sensor in available_sensors
        ],
        dtype=float,
    )

    if evidence_values.size <= 1:

        agreement_score = 1.0

    else:

        disagreement = float(
            np.std(
                evidence_values
            )
        )

        agreement_score = clamp(
            1.0
            - disagreement
        )

    # --------------------------------------------------------
    # Fusion confidence
    # --------------------------------------------------------

    average_reliability = float(
        np.mean(
            [
                reliability[sensor]
                for sensor in available_sensors
            ]
        )
    )

    fusion_confidence = clamp(
        0.6 * average_reliability
        + 0.4 * agreement_score
    )

    # --------------------------------------------------------
    # Result
    # --------------------------------------------------------

    return {
        "weights": {
            sensor:
                round(
                    normalized_weights[sensor],
                    4,
                )
            for sensor in available_sensors
        },

        "effective_weights": {
            sensor:
                round(
                    effective_weights[sensor],
                    4,
                )
            for sensor in available_sensors
        },

        "evidence_scores": {
            sensor:
                round(
                    evidence[sensor],
                    4,
                )
            for sensor in available_sensors
        },

        "reliability_scores": {
            sensor:
                round(
                    reliability[sensor],
                    4,
                )
            for sensor in available_sensors
        },

        "contributions": {
            sensor:
                round(
                    contributions[sensor],
                    4,
                )
            for sensor in available_sensors
        },

        "unified_score": round(
            unified_score,
            4,
        ),

        "unified_percentage": round(
            unified_score * 100.0,
            2,
        ),

        "sensor_agreement": round(
            agreement_score,
            4,
        ),

        "fusion_confidence": round(
            fusion_confidence,
            4,
        ),

        "fusion_confidence_percentage": round(
            fusion_confidence * 100.0,
            2,
        ),
    }