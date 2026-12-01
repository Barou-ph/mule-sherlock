from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import APP_NAME, APP_VERSION, CORS_ORIGINS
from app.api.routes import router
from app.api.routes_analysis import router as analysis_router
from app.api.routes_investigations import router as investigations_router

app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="Evidence-oriented mule-like transaction investigation API."
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(analysis_router)
app.include_router(investigations_router)

@app.get("/")
def root():
    return {"name": APP_NAME, "version": APP_VERSION, "docs": "/docs"}
