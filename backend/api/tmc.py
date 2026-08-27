from pathlib import Path

import numpy as np
import rasterio
from fastapi import APIRouter, HTTPException

router = APIRouter(
    prefix="/api/analyze",
    tags=["TMC Analysis"],
)


@router.get("/tmc")
def analyze_tmc(file_path: str):
    """
    Baseline TMC DEM terrain analysis.

    Calculates elevation statistics and derives
    terrain slope/hazard information.
    """

    path = Path(file_path)

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="TMC raster file not found.",
        )

    try:
        with rasterio.open(path) as dataset:

            data = dataset.read(1, masked=True)
            elevation = data.filled(np.nan)

            valid = elevation[~np.isnan(elevation)]

            if valid.size == 0:
                raise HTTPException(
                    status_code=400,
                    detail="TMC raster contains no valid pixels.",
                )

            # Elevation statistics
            minimum = float(np.min(valid))
            maximum = float(np.max(valid))
            mean = float(np.mean(valid))
            std = float(np.std(valid))

            # Calculate terrain gradients
            gradient_y, gradient_x = np.gradient(
                elevation,
                dataset.res[1],
                dataset.res[0],
            )

            slope_radians = np.arctan(
                np.sqrt(
                    gradient_x ** 2 +
                    gradient_y ** 2
                )
            )

            slope_degrees = np.degrees(
                slope_radians
            )

            valid_slope = slope_degrees[
                ~np.isnan(slope_degrees)
            ]

            mean_slope = float(
                np.mean(valid_slope)
            )

            maximum_slope = float(
                np.max(valid_slope)
            )

            # Terrain hazard threshold
            hazard_threshold = 15.0

            hazard_mask = (
                slope_degrees > hazard_threshold
            )

            hazard_pixels = int(
                np.sum(hazard_mask)
            )

            valid_pixels = int(
                valid_slope.size
            )

            hazard_percentage = (
                hazard_pixels /
                valid_pixels *
                100
            )

            return {
                "status": "success",
                "sensor": "TMC",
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

                "elevation": {
                    "minimum": round(
                        minimum,
                        3,
                    ),
                    "maximum": round(
                        maximum,
                        3,
                    ),
                    "mean": round(
                        mean,
                        3,
                    ),
                    "standard_deviation": round(
                        std,
                        3,
                    ),
                },

                "slope": {
                    "mean_degrees": round(
                        mean_slope,
                        3,
                    ),
                    "maximum_degrees": round(
                        maximum_slope,
                        3,
                    ),
                },

                "terrain_hazard": {
                    "slope_threshold_degrees":
                        hazard_threshold,
                    "hazard_pixels":
                        hazard_pixels,
                    "hazard_percentage":
                        round(
                            hazard_percentage,
                            2,
                        ),
                },
            }

    except rasterio.errors.RasterioIOError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not read TMC raster: {exc}",
        )