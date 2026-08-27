from fastapi import APIRouter, HTTPException, Query
import rasterio

from backend.core.threshold_optimizer import optimize_threshold


router = APIRouter(
    prefix="/api/threshold",
    tags=["Threshold Optimization"]
)


@router.get("/optimize")
def optimize_raster_threshold(
    file_path: str = Query(
        ...,
        description="Path of the uploaded lunar raster file"
    ),
    iterations: int = Query(
        6,
        ge=1,
        le=20,
        description="Number of optimization iterations"
    )
):

    try:

        # ---------------------------------------------
        # Open raster
        # ---------------------------------------------

        with rasterio.open(file_path) as src:

            raster = src.read(1)

        # ---------------------------------------------
        # Run adaptive optimization
        # ---------------------------------------------

        result = optimize_threshold(
            raster,
            iterations=iterations
        )

        # ---------------------------------------------
        # Add raster information
        # ---------------------------------------------

        result["raster"] = {
            "width": int(src.width),
            "height": int(src.height),
            "crs": str(src.crs) if src.crs else None
        }

        return {
            "status": "success",
            "module": "Automated Polarimetric Threshold Optimization",
            **result
        }

    except FileNotFoundError:

        raise HTTPException(
            status_code=404,
            detail=f"Raster file not found: {file_path}"
        )

    except Exception as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )