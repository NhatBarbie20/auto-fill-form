import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import uvicorn

import sys
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

# Load Environment Configuration
load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Preload all AI models into memory
    print("\n" + "="*70)
    print("[STARTUP] Dang nap truoc cac mo hinh AI...")
    print("="*70)
    
    # 0. Initialize SQLite Database & Seeds
    try:
        from src.services.db_manager import init_db
        init_db()
        print("[Startup] CSDL SQLite (mediai.db) da duoc khoi tao thanh cong!")
    except Exception as e:
        print(f"[Startup] DB init notice: {e}")

    # Preload AI Models in background thread so server starts instantly (< 1s)
    import threading
    def background_preload():
        # 1. Preload Diarization Model (NeMo Sortformer)
        try:
            from src.services.diarization_service import preload_diar_model
            preload_diar_model()
        except Exception as e:
            print(f"[Startup] Diarization preload notice: {e}")

        # 2. Preload ASR Model (Sherpa Zipformer-30M)
        try:
            from src.services.asr_service import preload_asr_model
            preload_asr_model()
        except Exception as e:
            print(f"[Startup] ASR preload notice: {e}")

        print("\n" + "="*70)
        print("[STARTUP] Toàn bộ Mô hình AI đã sẵn sàng phục vụ!")
        print("="*70 + "\n")

    threading.Thread(target=background_preload, daemon=True).start()
    yield

# App Initialization
app = FastAPI(
    title="MediAI Auto-Fill Form & Doctor Portal",
    description="Hệ thống Bàn Khám Bác Sĩ & Tự Động Điền Bệnh Án Đau 19 Trang Vinmec (Standalone Project)",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Base Directories
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "src" / "static"
OUTPUTS_DIR = BASE_DIR / "outputs"

# Ensure output directories exist
(OUTPUTS_DIR / "docx").mkdir(parents=True, exist_ok=True)
(OUTPUTS_DIR / "json").mkdir(parents=True, exist_ok=True)
(OUTPUTS_DIR / "recordings").mkdir(parents=True, exist_ok=True)

# Mount Static Files & Output Downloads
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

if OUTPUTS_DIR.exists():
    app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")

# Include Routers
from src.routers.web_router import router as web_router
from src.routers.pain_record_router import router as pain_record_router
from src.routers.pipeline_router import router as pipeline_router
from src.routers.patients_router import router as patients_router
from src.routers.encounters_router import router as encounters_router
from src.routers.queue_router import router as queue_router
from src.routers.appointments_router import router as appointments_router
from src.routers.doctor_stream_router import router as doctor_stream_router
from src.routers.settings_router import router as settings_router
from src.routers.auth_router import router as auth_router
from src.routers.forms_router import router as forms_router

app.include_router(web_router)
app.include_router(auth_router)
app.include_router(pain_record_router)
app.include_router(pipeline_router)
app.include_router(patients_router)
app.include_router(encounters_router)
app.include_router(queue_router)
app.include_router(appointments_router)
app.include_router(doctor_stream_router)
app.include_router(settings_router)
app.include_router(forms_router)

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    print(f"\n[FASTAPI 422 VALIDATION ERROR] URL: {request.method} {request.url}")
    for err in errors:
        loc = " -> ".join(str(x) for x in err.get("loc", []))
        msg = err.get("msg", "")
        print(f"  [X] Trường '{loc}': {msg}")
    return JSONResponse(status_code=422, content={"detail": errors})

@app.get("/api/image/{image_name}", summary="Phục vụ ảnh y khoa trực tiếp")
async def get_root_medical_image(image_name: str):
    for candidate in [
        STATIC_DIR / "assets" / "medical_images" / f"{image_name}.png.png",
        STATIC_DIR / "assets" / "medical_images" / f"{image_name}.png",
        STATIC_DIR / "assets" / "medical_images" / f"{image_name}",
        BASE_DIR / "test_pdf_preview" / "assets" / f"{image_name}.png.png",
        BASE_DIR / "test_pdf_preview" / "assets" / f"{image_name}.png",
        BASE_DIR / "test_pdf_preview" / "assets" / f"{image_name}",
    ]:
        if candidate.exists():
            return FileResponse(path=str(candidate), media_type="image/png")
    raise HTTPException(status_code=404, detail=f"Không tìm thấy ảnh: {image_name}")


if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8005"))
    print("\n" + "="*70)
    print(f"[STARTING] MediAI Auto-Fill Form Server on port {port}...")
    print(f"Doctor Portal URL    : http://localhost:{port}/")
    print(f"Swagger API Docs     : http://localhost:{port}/docs")
    print("="*70 + "\n")
    uvicorn.run("main:app", host=host, port=port, reload=True)


