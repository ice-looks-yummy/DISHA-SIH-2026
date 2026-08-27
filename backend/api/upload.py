from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

router = APIRouter(prefix="/api/upload", tags=["Data Upload"])

UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Keep this conservative because of the available disk space.
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB

ALLOWED_EXTENSIONS = {
    ".tif",
    ".tiff",
    ".img",
    ".jp2",
    ".png",
    ".jpg",
    ".jpeg",
}


async def save_upload(file: UploadFile, sensor: str):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename provided",
        )

    extension = Path(file.filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {extension}",
        )

    # Read in chunks so we don't unnecessarily load the whole file into RAM.
    safe_filename = Path(file.filename).name
    destination = UPLOAD_DIR / f"{sensor.lower()}_{safe_filename}"

    total_size = 0

    try:
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    output.close()
                    destination.unlink(missing_ok=True)

                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds the 100 MB development limit.",
                    )

                output.write(chunk)

    except HTTPException:
        raise

    except Exception as exc:
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500,
            detail=f"Could not save upload: {exc}",
        )

    return {
        "status": "uploaded",
        "sensor": sensor,
        "filename": safe_filename,
        "size_bytes": total_size,
        "path": str(destination),
    }


@router.post("/ohrc")
async def upload_ohrc(file: UploadFile = File(...)):
    return await save_upload(file, "OHRC")


@router.post("/dfsar")
async def upload_dfsar(file: UploadFile = File(...)):
    return await save_upload(file, "DFSAR")


@router.post("/tmc")
async def upload_tmc(file: UploadFile = File(...)):
    return await save_upload(file, "TMC")


@router.post("/lro")
async def upload_lro(file: UploadFile = File(...)):
    return await save_upload(file, "LRO")