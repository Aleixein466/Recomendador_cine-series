"""
main.py - Aplicación FastAPI principal de CineAgent
"""
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi import Request
from loguru import logger
import sys

from config.settings import settings
from backend.database.connection import init_db, get_db, AsyncSessionLocal
from backend.agents.hermes_agent import hermes_agent
from backend.services.embedding_service import embedding_service
from backend.services.recommendation_service import recommendation_service
from backend.api.routes import router as api_router
from backend.scheduler import start_scheduler


# ─── Logging Setup ───────────────────────────────────────────────────────────
logger.remove()
logger.add(sys.stdout, level=settings.LOG_LEVEL, colorize=True,
           format="<green>{time:HH:mm:ss}</green> | <level>{level}</level> | {message}")
logger.add(settings.LOG_FILE, rotation="10 MB", retention="7 days",
           level="DEBUG", encoding="utf-8")


# ─── Lifespan ────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Inicializa la app y el scheduler al arrancar."""
    logger.info("🎬 Iniciando CineAgent...")

    # Inicializar DB
    await init_db()
    logger.info("✅ Base de datos lista")

    # Verificar Ollama
    from backend.services.ollama_service import ollama_service
    if await ollama_service.is_available():
        models = await ollama_service.list_models()
        logger.info(f"✅ Ollama disponible. Modelos: {models}")
    else:
        logger.warning("⚠️ Ollama no disponible. Las funciones IA estarán deshabilitadas.")

    # Iniciar scheduler
    scheduler = start_scheduler()
    logger.info("✅ Scheduler iniciado")

    # Primer ciclo en background después de 10s
    asyncio.create_task(_delayed_first_run())

    yield

    scheduler.shutdown()
    logger.info("👋 CineAgent detenido")


async def _delayed_first_run():
    """Ejecuta el primer ciclo del agente después de arrancar."""
    await asyncio.sleep(10)
    logger.info("🚀 Ejecutando primer ciclo del agente...")
    await hermes_agent.run_cycle()


# ─── App ─────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="CineAgent",
    description="Agente IA autónomo de Cine & Series",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Archivos estáticos y templates
app.mount("/static", StaticFiles(directory="frontend/static"), name="static")
templates = Jinja2Templates(directory="frontend/templates")

# Rutas API
app.include_router(api_router, prefix="/api")


# ─── Frontend Routes ──────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request):
    return templates.TemplateResponse("chat.html", {"request": request})

@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    return templates.TemplateResponse("admin.html", {"request": request})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG,
        workers=1,  # 1 worker para PC con recursos limitados
    )
