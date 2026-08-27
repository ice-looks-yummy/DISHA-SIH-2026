from pathlib import Path

import numpy as np
import rasterio
from fastapi import APIRouter, HTTPException

router = APIRouter(
    prefix="/api/analyze",
    tags=["DFSAR Analysis"],
)


@router.get("/dfsar")
def analyze_dfsar(file_path: str):
    """
    Perform baseline DFSAR raster analysis.

    This analyzes SAR backscatter values and identifies
    statistically unusual regions that may warrant further
    scientific investigation.

    This is a baseline engineering model, not a final
    scientific subsurface classification algorithm.
    """

    path = Path(file_path)

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="DFSAR raster file not found.",
        )

    try:
        with rasterio.open(path) as dataset:

            data = dataset.read(1, masked=True)
            values = data.filled(np.nan)

            valid = values[~np.isnan(values)]

            if valid.size == 0:
                raise HTTPException(
                    status_code=400,
                    detail="DFSAR raster contains no valid pixels.",
                )

            mean = float(np.mean(valid))
            std = float(np.std(valid))
            minimum = float(np.min(valid))
            maximum = float(np.max(valid))

            # Statistical thresholds
            low_threshold = mean - std
            high_threshold = mean + std

            low_mask = values < low_threshold
            high_mask = values > high_threshold

            low_count = int(np.sum(low_mask))
            high_count = int(np.sum(high_mask))

            total_valid = int(valid.size)

            low_percentage = (
                low_count / total_valid * 100
            )

            high_percentage = (
                high_count / total_valid * 100
            )

            return {
                "status": "success",
                "sensor": "DFSAR",
                "filename": path.name,

                "raster": {
                    "width": dataset.width,
                    "height": dataset.height,
                    "bands": dataset.count,
                    "resolution": {
                        "x": float(dataset.res[0]),
                        "y": float(dataset.res[1]),
                    },
                    "crs": str(dataset.crs),
                },

                "backscatter": {
                    "minimum": round(minimum, 4),
                    "maximum": round(maximum, 4),
                    "mean": round(mean, 4),
                    "standard_deviation": round(std, 4),
                },

                "anomaly_detection": {
                    "low_threshold": round(
                        low_threshold,
                        4,
                    ),
                    "high_threshold": round(
                        high_threshold,
                        4,
                    ),
                    "low_backscatter_pixels": low_count,
                    "high_backscatter_pixels": high_count,
                    "low_backscatter_percentage": round(
                        low_percentage,
                        2,
                    ),
                    "high_backscatter_percentage": round(
                        high_percentage,
                        2,
                    ),
                },

                "interpretation": {
                    "low_backscatter_regions":
                        "Potential anomalous regions requiring further investigation.",
                    "high_backscatter_regions":
                        "Potential high-return regions requiring further investigation.",
                },
            }

    except rasterio.errors.RasterioIOError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not read DFSAR raster: {exc}",
        )