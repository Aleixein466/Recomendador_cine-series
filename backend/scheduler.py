"""
backend/scheduler.py - Automatización con APScheduler
"""
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from loguru import logger
from config.settings import settings


def start_scheduler() -> AsyncIOScheduler:
    """Configura y arranca el scheduler de tareas automáticas."""
    scheduler = AsyncIOScheduler(timezone="UTC")

    # ── Ciclo principal del agente (scraping + análisis) ─────────────────────
    scheduler.add_job(
        _run_agent_cycle,
        trigger=IntervalTrigger(minutes=settings.SCRAPE_INTERVAL_MINUTES),
        id="agent_main_cycle",
        name="Ciclo principal Hermes Agent",
        replace_existing=True,
        misfire_grace_time=300,
    )

    # ── Generación de embeddings pendientes ──────────────────────────────────
    scheduler.add_job(
        _generate_embeddings,
        trigger=IntervalTrigger(minutes=settings.EMBED_INTERVAL_MINUTES),
        id="embedding_job",
        name="Generación de embeddings",
        replace_existing=True,
        misfire_grace_time=120,
    )

    # ── Cálculo de recomendaciones ────────────────────────────────────────────
    scheduler.add_job(
        _compute_recommendations,
        trigger=IntervalTrigger(hours=2),
        id="recommendations_job",
        name="Cálculo de recomendaciones",
        replace_existing=True,
        misfire_grace_time=600,
    )

    # ── Limpieza de logs antiguos ─────────────────────────────────────────────
    scheduler.add_job(
        _cleanup_logs,
        trigger=IntervalTrigger(hours=settings.CLEANUP_INTERVAL_HOURS),
        id="cleanup_job",
        name="Limpieza de logs",
        replace_existing=True,
    )

    scheduler.start()
    logger.info(
        f"⏰ Scheduler iniciado: "
        f"Scraping cada {settings.SCRAPE_INTERVAL_MINUTES}min | "
        f"Embeddings cada {settings.EMBED_INTERVAL_MINUTES}min"
    )
    return scheduler


async def _run_agent_cycle():
    """Wrapper async para el ciclo del agente."""
    from backend.agents.hermes_agent import hermes_agent
    try:
        logger.info("⏰ [Scheduler] Iniciando ciclo automático...")
        await hermes_agent.run_cycle()
    except Exception as e:
        logger.error(f"❌ [Scheduler] Error en ciclo: {e}")


async def _generate_embeddings():
    """Wrapper para generación de embeddings."""
    from backend.services.embedding_service import embedding_service
    try:
        count = await embedding_service.generate_pending_embeddings(batch_size=10)
        if count > 0:
            logger.info(f"⏰ [Scheduler] Embeddings generados: {count}")
    except Exception as e:
        logger.error(f"❌ [Scheduler] Error en embeddings: {e}")


async def _compute_recommendations():
    """Wrapper para cálculo de recomendaciones."""
    from backend.services.recommendation_service import recommendation_service
    try:
        count = await recommendation_service.compute_all()
        logger.info(f"⏰ [Scheduler] Recomendaciones calculadas: {count}")
    except Exception as e:
        logger.error(f"❌ [Scheduler] Error en recomendaciones: {e}")


async def _cleanup_logs():
    """Limpia logs de scraping de más de 7 días."""
    from backend.database.connection import AsyncSessionLocal
    from sqlalchemy import text
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("""
                DELETE FROM scraper_logs
                WHERE created_at < NOW() - INTERVAL '7 days'
            """))
            await session.commit()
            logger.info(f"🧹 [Scheduler] Logs limpiados")
    except Exception as e:
        logger.error(f"❌ [Scheduler] Error limpiando logs: {e}")
