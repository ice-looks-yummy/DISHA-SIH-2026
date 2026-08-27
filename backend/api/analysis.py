from pathlib import Path

import rasterio
from fastapi import APIRouter, HTTPException

router = APIRouter(
    prefix="/api/analyze",
    tags=["Analysis"],
)


@router.get("/metadata")
def get_metadata(file_path: str):
    """
    Read a raster file and return basic geospatial metadata.
    """

    path = Path(file_path)

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="Raster file not found.",
        )

    try:
        with rasterio.open(path) as dataset:

            bounds = dataset.bounds

            return {
                "status": "success",
                "filename": path.name,
                "driver": dataset.driver,
                "width": dataset.width,
                "height": dataset.height,
                "bands": dataset.count,
                "data_type": dataset.dtypes[0],
                "crs": str(dataset.crs),
                "resolution": {
                    "x": dataset.res[0],
                    "y": dataset.res[1],
                },
                "bounds": {
                    "left": bounds.left,
                    "bottom": bounds.bottom,
                    "right": bounds.right,
                    "top": bounds.top,
                },
                "nodata": dataset.nodata,
            }

    except rasterio.errors.RasterioIOError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not read raster: {exc}",
        )