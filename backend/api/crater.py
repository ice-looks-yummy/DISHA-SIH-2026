from pathlib import Path

import numpy as np
import rasterio
from fastapi import APIRouter, HTTPException

from backend.core.threshold_optimizer import optimize_threshold


router = APIRouter(
    prefix="/api/analyze",
    tags=["Crater Analysis"],
)


# ============================================================
# CONFIGURATION
# ============================================================

MIN_REGION_PIXELS = 20

# Do not allow one enormous dark terrain region to become
# a crater. This is only a safety limit; local segmentation
# below attempts to separate individual depressions first.
MAX_REGION_FRACTION = 0.20

# Minimum approximate circularity.
MIN_CIRCULARITY = 0.15

# Local segmentation parameters.
#
# The optimizer may select a threshold that covers a large
# percentage of the lunar surface. To avoid treating the whole
# dark terrain as one crater, we additionally identify local
# low-intensity regions.
LOCAL_WINDOW_SIZE = 15

LOCAL_MIN_CONTRAST_STD = 0.15

# Candidate quality limits.
MIN_ASPECT_RATIO = 0.15

# Maximum number of candidates returned.
MAX_CANDIDATES = 100


# ============================================================
# DIAMETER ESTIMATION
# ============================================================

def estimate_diameter(
    area_pixels: int,
    pixel_width: float,
    pixel_height: float,
):
    """
    Estimate equivalent circular diameter.

    The raster resolution is used to convert pixel area into
    physical area.

    Note:
        If the CRS is EPSG:4326, rasterio.res values are in
        degrees rather than metres. The returned diameter
        therefore follows the raster's native coordinate units.
    """

    pixel_area = abs(
        float(pixel_width)
        * float(pixel_height)
    )

    physical_area = (
        float(area_pixels)
        * pixel_area
    )

    if physical_area <= 0:
        return 0.0

    diameter = (
        2.0
        * np.sqrt(
            physical_area / np.pi
        )
    )

    return float(diameter)


# ============================================================
# CONFIDENCE
# ============================================================

def calculate_confidence(
    area_pixels: int,
    mean_depth: float,
    standard_deviation: float,
    circularity: float,
    local_contrast: float,
):
    """
    Prototype crater confidence score.

    The score combines:

    - depth contrast
    - region size
    - circularity
    - local contrast

    This is a decision-support score and is NOT a
    mission-certified geological confidence.
    """

    if standard_deviation <= 0:
        depth_score = 0.0
    else:
        depth_score = min(
            abs(mean_depth)
            / standard_deviation,
            1.0,
        )

    area_score = min(
        area_pixels / 5000.0,
        1.0,
    )

    circularity_score = np.clip(
        circularity,
        0.0,
        1.0,
    )

    contrast_score = np.clip(
        local_contrast,
        0.0,
        1.0,
    )

    confidence = (
        0.35 * depth_score
        + 0.20 * area_score
        + 0.25 * circularity_score
        + 0.20 * contrast_score
    )

    return round(
        float(
            np.clip(
                confidence * 100.0,
                0.0,
                100.0,
            )
        ),
        2,
    )


# ============================================================
# CONNECTED COMPONENT
# ============================================================

def connected_component(
    candidate_mask,
    start_row,
    start_col,
    visited,
):
    """
    Extract one connected region using 8-connectivity.
    """

    height, width = candidate_mask.shape

    stack = [
        (
            start_row,
            start_col,
        )
    ]

    visited[
        start_row,
        start_col
    ] = True

    pixels = []

    while stack:

        row, col = stack.pop()

        pixels.append(
            (
                row,
                col,
            )
        )

        for dr in (-1, 0, 1):

            for dc in (-1, 0, 1):

                if dr == 0 and dc == 0:
                    continue

                nr = row + dr
                nc = col + dc

                if nr < 0 or nr >= height:
                    continue

                if nc < 0 or nc >= width:
                    continue

                if visited[nr, nc]:
                    continue

                if not candidate_mask[nr, nc]:
                    continue

                visited[nr, nc] = True

                stack.append(
                    (
                        nr,
                        nc,
                    )
                )

    return pixels


# ============================================================
# CIRCULARITY / SHAPE
# ============================================================

def calculate_circularity(
    area_pixels,
    rows,
    cols,
):
    """
    Approximate circularity using bounding-box fill ratio.

    A perfect circle does not have a fill ratio of 1 inside
    its bounding box, so this metric is intentionally used as
    a lightweight shape indicator rather than mathematical
    perimeter circularity.
    """

    if area_pixels <= 0:
        return 0.0

    if len(rows) == 0 or len(cols) == 0:
        return 0.0

    height = (
        int(np.max(rows))
        - int(np.min(rows))
        + 1
    )

    width = (
        int(np.max(cols))
        - int(np.min(cols))
        + 1
    )

    bounding_area = (
        height * width
    )

    if bounding_area <= 0:
        return 0.0

    fill_ratio = (
        float(area_pixels)
        / float(bounding_area)
    )

    return float(
        np.clip(
            fill_ratio,
            0.0,
            1.0,
        )
    )


def calculate_aspect_ratio(
    rows,
    cols,
):
    """
    Calculate bounding-box aspect ratio.

    Values close to 1 indicate a more compact region.
    """

    if len(rows) == 0 or len(cols) == 0:
        return 0.0

    height = (
        int(np.max(rows))
        - int(np.min(rows))
        + 1
    )

    width = (
        int(np.max(cols))
        - int(np.min(cols))
        + 1
    )

    if height <= 0 or width <= 0:
        return 0.0

    ratio = (
        min(height, width)
        /
        max(height, width)
    )

    return float(ratio)


# ============================================================
# LOCAL CONTRAST
# ============================================================

def calculate_local_contrast(
    values,
    rows,
    cols,
    global_std,
):
    """
    Estimate how strongly the candidate differs from its
    surrounding terrain.

    The region itself is compared against a small local
    neighbourhood around its bounding box.
    """

    if len(rows) == 0 or len(cols) == 0:
        return 0.0

    height, width = values.shape

    min_row = max(
        0,
        int(np.min(rows))
        - LOCAL_WINDOW_SIZE,
    )

    max_row = min(
        height,
        int(np.max(rows))
        + LOCAL_WINDOW_SIZE
        + 1,
    )

    min_col = max(
        0,
        int(np.min(cols))
        - LOCAL_WINDOW_SIZE,
    )

    max_col = min(
        width,
        int(np.max(cols))
        + LOCAL_WINDOW_SIZE
        + 1,
    )

    local = values[
        min_row:max_row,
        min_col:max_col,
    ]

    local = local[
        np.isfinite(local)
    ]

    if local.size < 2:
        return 0.0

    region_values = values[
        rows,
        cols,
    ]

    region_values = region_values[
        np.isfinite(region_values)
    ]

    if region_values.size == 0:
        return 0.0

    region_mean = float(
        np.mean(region_values)
    )

    local_mean = float(
        np.mean(local)
    )

    denominator = (
        abs(float(global_std))
        + 1e-9
    )

    contrast = (
        abs(
            local_mean
            - region_mean
        )
        /
        denominator
    )

    return float(
        np.clip(
            contrast,
            0.0,
            1.0,
        )
    )


# ============================================================
# LOCAL THRESHOLD MASK
# ============================================================

def build_local_candidate_mask(
    values,
    global_threshold,
):
    """
    Build a more conservative crater mask.

    The global optimizer gives us the primary threshold.

    Instead of blindly accepting every pixel below that
    threshold, we calculate a local threshold from nearby
    terrain.

    A pixel is considered a candidate when:

        value < global threshold

    AND

        value is sufficiently dark relative to the local
        terrain.

    This prevents a large uniformly dark region from becoming
    one enormous crater.
    """

    height, width = values.shape

    valid_mask = np.isfinite(values)

    # Global mask.
    global_mask = (
        valid_mask
        &
        (
            values
            < global_threshold
        )
    )

    # If scipy is available, use a Gaussian/local filter.
    #
    # SciPy is commonly installed with scientific Python
    # environments. If unavailable, fall back to a simple
    # block-based approximation.
    try:

        from scipy.ndimage import (
            gaussian_filter,
        )

        safe_values = np.where(
            valid_mask,
            values,
            np.nanmedian(
                values[valid_mask]
            ),
        )

        local_mean = gaussian_filter(
            safe_values.astype(
                np.float64
            ),
            sigma=max(
                1.0,
                LOCAL_WINDOW_SIZE / 3.0,
            ),
        )

    except ImportError:

        # Fallback without scipy.
        #
        # This is intentionally lightweight.
        local_mean = np.full_like(
            values,
            np.nanmean(
                values[valid_mask]
            ),
            dtype=np.float64,
        )

        step = max(
            3,
            LOCAL_WINDOW_SIZE,
        )

        for row in range(
            0,
            height,
            step,
        ):

            for col in range(
                0,
                width,
                step,
            ):

                r1 = row
                r2 = min(
                    height,
                    row + step,
                )

                c1 = col
                c2 = min(
                    width,
                    col + step,
                )

                block = values[
                    r1:r2,
                    c1:c2,
                ]

                block = block[
                    np.isfinite(block)
                ]

                if block.size:

                    local_mean[
                        r1:r2,
                        c1:c2
                    ] = np.mean(
                        block
                    )

    global_std = float(
        np.std(
            values[
                valid_mask
            ]
        )
    )

    # Local depression requirement.
    #
    # 0.15 standard deviation is intentionally conservative
    # for the prototype.
    local_difference = (
        local_mean
        - values
    )

    local_depression = (
        local_difference
        >
        (
            global_std
            * LOCAL_MIN_CONTRAST_STD
        )
    )

    candidate_mask = (
        global_mask
        &
        local_depression
    )

    return candidate_mask


# ============================================================
# REGION EXTRACTION
# ============================================================

def extract_regions(
    candidate_mask,
    min_area,
    max_area,
):
    """
    Extract connected candidate regions.
    """

    height, width = (
        candidate_mask.shape
    )

    visited = np.zeros(
        (
            height,
            width,
        ),
        dtype=bool,
    )

    regions = []

    for row in range(height):

        for col in range(width):

            if not candidate_mask[
                row,
                col
            ]:
                continue

            if visited[
                row,
                col
            ]:
                continue

            pixels = connected_component(
                candidate_mask,
                row,
                col,
                visited,
            )

            area = len(
                pixels
            )

            if area < min_area:
                continue

            if area > max_area:
                continue

            regions.append(
                pixels
            )

    return regions


# ============================================================
# CANDIDATE ANALYSIS
# ============================================================

def analyze_region(
    pixels,
    values,
    dataset,
    global_mean,
    global_std,
):
    """
    Convert one connected region into a crater candidate.
    """

    if not pixels:
        return None

    rows = np.array(
        [
            pixel[0]
            for pixel in pixels
        ],
        dtype=np.int32,
    )

    cols = np.array(
        [
            pixel[1]
            for pixel in pixels
        ],
        dtype=np.int32,
    )

    area = len(
        pixels
    )

    region_values = values[
        rows,
        cols,
    ]

    region_values = region_values[
        np.isfinite(
            region_values
        )
    ]

    if region_values.size == 0:
        return None

    region_mean = float(
        np.mean(
            region_values
        )
    )

    region_std = float(
        np.std(
            region_values
        )
    )

    mean_depth = (
        global_mean
        - region_mean
    )

    circularity = calculate_circularity(
        area,
        rows,
        cols,
    )

    aspect_ratio = calculate_aspect_ratio(
        rows,
        cols,
    )

    if circularity < MIN_CIRCULARITY:
        return None

    if aspect_ratio < MIN_ASPECT_RATIO:
        return None

    local_contrast = calculate_local_contrast(
        values,
        rows,
        cols,
        global_std,
    )

    confidence = calculate_confidence(
        area_pixels=area,
        mean_depth=mean_depth,
        standard_deviation=global_std,
        circularity=circularity,
        local_contrast=local_contrast,
    )

    centroid_row = float(
        np.mean(rows)
    )

    centroid_col = float(
        np.mean(cols)
    )

    x, y = rasterio.transform.xy(
        dataset.transform,
        centroid_row,
        centroid_col,
    )

    diameter = estimate_diameter(
        area,
        dataset.res[0],
        dataset.res[1],
    )

    return {
        "centroid": {
            "x": float(x),
            "y": float(y),
        },

        "area_pixels": int(area),

        "estimated_diameter": round(
            diameter,
            2,
        ),

        "mean_depth_proxy": round(
            mean_depth,
            2,
        ),

        "region_std": round(
            region_std,
            2,
        ),

        "circularity": round(
            circularity,
            4,
        ),

        "aspect_ratio": round(
            aspect_ratio,
            4,
        ),

        "local_contrast": round(
            local_contrast,
            4,
        ),

        "confidence": round(
            confidence,
            2,
        ),
    }


# ============================================================
# CRATER ANALYSIS
# ============================================================

@router.get("/craters")
def detect_craters(
    file_path: str,
):

    path = Path(
        file_path
    )

    # ========================================================
    # FILE CHECK
    # ========================================================

    if not path.exists():

        raise HTTPException(
            status_code=404,
            detail=(
                f"Raster file not found: "
                f"{file_path}"
            ),
        )

    try:

        # ====================================================
        # OPEN RASTER
        # ====================================================

        with rasterio.open(path) as dataset:

            data = dataset.read(
                1,
                masked=True,
            )

            values = data.filled(
                np.nan
            )

            valid_mask = np.isfinite(
                values
            )

            valid = values[
                valid_mask
            ]

            if valid.size == 0:

                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Raster contains "
                        "no valid pixels."
                    ),
                )

            # =================================================
            # BASIC STATISTICS
            # =================================================

            mean = float(
                np.mean(valid)
            )

            std = float(
                np.std(valid)
            )

            minimum = float(
                np.min(valid)
            )

            maximum = float(
                np.max(valid)
            )

            # =================================================
            # AUTOMATIC THRESHOLD OPTIMIZATION
            # =================================================

            optimization = optimize_threshold(
                valid,
                iterations=6,
            )

            optimized_threshold = float(
                optimization[
                    "optimized_threshold"
                ]
            )

            # =================================================
            # LOCAL CANDIDATE MASK
            # =================================================
            #
            # IMPORTANT:
            #
            # We no longer directly use:
            #
            # values < optimized_threshold
            #
            # because your previous raster produced ~50%
            # detected pixels and one enormous connected region.
            #
            # Instead we combine the optimized global threshold
            # with local depression detection.
            #

            candidate_mask = (
                build_local_candidate_mask(
                    values,
                    optimized_threshold,
                )
            )

            # =================================================
            # IMAGE DIMENSIONS
            # =================================================

            height, width = (
                values.shape
            )

            # =================================================
            # REGION FILTERS
            # =================================================

            min_area = (
                MIN_REGION_PIXELS
            )

            max_area = max(
                min_area + 1,
                int(
                    valid.size
                    * MAX_REGION_FRACTION
                ),
            )

            # =================================================
            # CONNECTED COMPONENTS
            # =================================================

            regions = extract_regions(
                candidate_mask,
                min_area=min_area,
                max_area=max_area,
            )

            candidates = []

            # =================================================
            # ANALYZE EACH REGION
            # =================================================

            for pixels in regions:

                candidate = analyze_region(
                    pixels=pixels,
                    values=values,
                    dataset=dataset,
                    global_mean=mean,
                    global_std=std,
                )

                if candidate is None:
                    continue

                candidates.append(
                    candidate
                )

            # =================================================
            # FALLBACK
            # =================================================
            #
            # If local segmentation finds nothing, perform a
            # second, more conservative threshold search around
            # the optimized threshold.
            #
            # This prevents the API from silently returning zero
            # candidates simply because the local terrain filter
            # was too strict for a particular raster.
            #

            fallback_used = False

            if len(candidates) == 0:

                fallback_used = True

                fallback_threshold = float(
                    np.percentile(
                        valid,
                        35,
                    )
                )

                fallback_mask = (
                    np.isfinite(values)
                    &
                    (
                        values
                        < fallback_threshold
                    )
                )

                fallback_regions = (
                    extract_regions(
                        fallback_mask,
                        min_area=min_area,
                        max_area=max_area,
                    )
                )

                for pixels in fallback_regions:

                    candidate = analyze_region(
                        pixels=pixels,
                        values=values,
                        dataset=dataset,
                        global_mean=mean,
                        global_std=std,
                    )

                    if candidate is None:
                        continue

                    candidates.append(
                        candidate
                    )

            # =================================================
            # SORT
            # =================================================

            candidates.sort(
                key=lambda item:
                    item["confidence"],
                reverse=True,
            )

            # =================================================
            # LIMIT
            # =================================================

            candidates = candidates[
                :MAX_CANDIDATES
            ]

            # =================================================
            # NUMBER
            # =================================================

            for index, candidate in enumerate(
                candidates,
                start=1,
            ):

                candidate["id"] = (
                    f"CRATER-{index}"
                )

            # =================================================
            # DETECTED PIXELS
            # =================================================

            detected_pixels = int(
                np.sum(
                    candidate_mask
                )
            )

            detection_percentage = (
                detected_pixels
                /
                valid.size
            ) * 100.0

            # =================================================
            # RESPONSE
            # =================================================

            return {

                "status":
                    "success",

                "filename":
                    path.name,

                # =============================================
                # RASTER
                # =============================================

                "raster": {

                    "width":
                        int(width),

                    "height":
                        int(height),

                    "resolution": {

                        "x":
                            float(
                                dataset.res[0]
                            ),

                        "y":
                            float(
                                dataset.res[1]
                            ),
                    },

                    "crs":
                        str(
                            dataset.crs
                        ),
                },

                # =============================================
                # THRESHOLD OPTIMIZATION
                # =============================================

                "threshold_optimization": {

                    "enabled":
                        True,

                    "optimized_threshold":
                        optimized_threshold,

                    "optimization_score":
                        float(
                            optimization[
                                "optimization_score"
                            ]
                        ),

                    "iterations":
                        int(
                            optimization[
                                "iterations"
                            ]
                        ),

                    "valid_pixels":
                        int(
                            optimization[
                                "valid_pixels"
                            ]
                        ),

                    "detected_pixels":
                        int(
                            detected_pixels
                        ),

                    "detection_percentage":
                        float(
                            detection_percentage
                        ),

                    "search_range":
                        optimization[
                            "search_range"
                        ],

                    "history":
                        optimization[
                            "history"
                        ],
                },

                # =============================================
                # SEGMENTATION
                # =============================================

                "segmentation": {

                    "method":
                        "global_threshold_plus_local_depression",

                    "local_window_size":
                        LOCAL_WINDOW_SIZE,

                    "local_min_contrast_std":
                        LOCAL_MIN_CONTRAST_STD,

                    "fallback_used":
                        fallback_used,
                },

                # =============================================
                # DETECTION
                # =============================================

                "detection": {

                    "threshold":
                        optimized_threshold,

                    "minimum_region_pixels":
                        min_area,

                    "maximum_region_pixels":
                        max_area,

                    "candidate_count":
                        len(
                            candidates
                        ),
                },

                # =============================================
                # STATISTICS
                # =============================================

                "statistics": {

                    "mean":
                        mean,

                    "std":
                        std,

                    "minimum":
                        minimum,

                    "maximum":
                        maximum,
                },

                # =============================================
                # CANDIDATES
                # =============================================

                "candidates":
                    candidates,
            }

    # ========================================================
    # RASTERIO ERROR
    # ========================================================

    except rasterio.errors.RasterioIOError as exc:

        raise HTTPException(
            status_code=400,
            detail=(
                f"Could not read raster: "
                f"{exc}"
            ),
        )

    # ========================================================
    # VALUE ERROR
    # ========================================================

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    # ========================================================
    # FASTAPI ERROR
    # ========================================================

    except HTTPException:

        raise

    # ========================================================
    # UNKNOWN ERROR
    # ========================================================

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                f"Crater analysis failed: "
                f"{exc}"
            ),
        )