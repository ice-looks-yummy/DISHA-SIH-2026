from fastapi import APIRouter, HTTPException

from backend.core.esi import calculate_esi


router = APIRouter(
    prefix="/api/esi",
    tags=["ESI + Ice Estimation"],
)


@router.get("/calculate")
def calculate_esi_api(
    ohrc_path: str,
    dfsar_path: str,
    tmc_path: str,
    lro_path: str,
):
    """
    Calculate Exploration Suitability Index (ESI)
    and prototype ice-potential estimation using
    OHRC, DFSAR, TMC and LRO raster datasets.
    """

    try:

        result = calculate_esi(
            ohrc_path=ohrc_path,
            dfsar_path=dfsar_path,
            tmc_path=tmc_path,
            lro_path=lro_path,
        )

        return result

    except FileNotFoundError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"ESI calculation failed: {exc}",
        )