from pathlib import Path

import numpy as np
import rasterio
from fastapi import APIRouter, HTTPException

router = APIRouter(
    prefix="/api/analyze",
    tags=["LRO Analysis"],
)


@router.get("/lro")
def analyze_lro(file_path: str):
    """
    Baseline LRO raster analysis.

    Provides raster statistics and identifies
    statistically unusual surface regions that
    can be used as contextual/reference information.
    """

    path = Path(file_path)

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="LRO raster file not found.",
        )

    try:
        with rasterio.open(path) as dataset:

            data = dataset.read(1, masked=True)
            values = data.filled(np.nan)

            valid = values[~np.isnan(values)]

            if valid.size == 0:
                raise HTTPException(
                    status_code=400,
                    detail="LRO raster contains no valid pixels.",
                )

            minimum = float(np.min(valid))
            maximum = float(np.max(valid))
            mean = float(np.mean(valid))
            std = float(np.std(valid))

            # Identify statistically unusual pixels.
            low_threshold = mean - std
            high_threshold = mean + std

            low_count = int(
                np.sum(values < low_threshold)
            )

            high_count = int(
                np.sum(values > high_threshold)
            )

            total_valid = int(valid.size)

            return {
                "status": "success",
                "sensor": "LRO",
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

                "surface_statistics": {
                    "minimum": round(
                        minimum,
                        4,
                    ),
                    "maximum": round(
                        maximum,
                        4,
                    ),
                    "mean": round(
                        mean,
                        4,
                    ),
                    "standard_deviation": round(
                        std,
                        4,
                    ),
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
                    "low_anomaly_pixels": low_count,
                    "high_anomaly_pixels": high_count,
                    "low_anomaly_percentage": round(
                        low_count / total_valid * 100,
                        2,
                    ),
                    "high_anomaly_percentage": round(
                        high_count / total_valid * 100,
                        2,
                    ),
                },
            }

    except rasterio.errors.RasterioIOError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not read LRO raster: {exc}",
        )