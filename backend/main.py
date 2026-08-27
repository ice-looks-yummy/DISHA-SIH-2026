from fastapi import FastAPI

from backend.api.analysis import router as analysis_router
from backend.api.upload import router as upload_router
from backend.api.crater import router as crater_router
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api.dfsar import router as dfsar_router
from backend.api.tmc import router as tmc_router
from backend.api.lro import router as lro_router
from backend.api.fusion import router as fusion_router
from backend.api.esi import router as esi_router
from backend.api.site_intelligence import router as site_intelligence_router
from backend.api.threshold import router as threshold_router

app = FastAPI(
    title="DISHA Core Intelligence API",
    description=(
        "Data-driven Integration & Site-selection "
        "for Habitability & Astro-exploration"
    ),
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(upload_router)
app.include_router(analysis_router)
app.include_router(crater_router)
app.include_router(dfsar_router)
app.include_router(tmc_router)
app.include_router(lro_router)
app.include_router(fusion_router)
app.include_router(esi_router)
app.include_router(site_intelligence_router)
app.include_router(threshold_router)

@app.get("/")
def root():
    return {
        "project": "DISHA",
        "module": "Core Intelligence Engine",
        "status": "online",
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "service": "DISHA Core Intelligence API",
    }