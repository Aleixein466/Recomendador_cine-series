"""
agents/hermes_agent.py - Agente Hermes: orquestador central del sistema
Inspirado en Hermes (NousResearch) - función-calling y razonamiento estructurado
"""
import asyncio
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from backend.services.ollama_service import ollama_service
from backend.scrapers.imdb_scraper import IMDBScraper
from backend.scrapers.rt_scraper import RTScraper
from backend.scrapers.trending_scraper import TrendingScraper
from backend.services.embedding_service import EmbeddingService
from backend.services.recommendation_service import RecommendationService


class HermesAgent:
    """
    Agente autónomo principal (estilo Hermes).
    Orquesta: scraping → análisis LLM → embeddings → recomendaciones.
    """

    TOOLS = {
        "scrape_imdb_movies": "Extrae películas populares de IMDb",
        "scrape_rt_trending": "Obtiene tendencias de Rotten Tomatoes",
        "scrape_streaming_news": "Busca novedades en plataformas streaming",
        "analyze_content_llm": "Analiza y resume contenido con LLM local",
        "generate_embeddings": "Genera embeddings vectoriales para búsqueda semántica",
        "compute_recommendations": "Calcula recomendaciones por similitud vectorial",
        "detect_trends": "Detecta tendencias actuales",
        "update_database": "Actualiza la base de datos con nueva información",
    }

    def __init__(self):
        self.imdb_scraper = IMDBScraper()
        self.rt_scraper = RTScraper()
        self.trending_scraper = TrendingScraper()
        self.embedding_service = EmbeddingService()
        self.recommendation_service = RecommendationService()
        self.is_running = False
        self.last_run = None
        self.run_count = 0

    async def think_and_plan(self) -> List[str]:
        """
        El agente razona qué herramientas ejecutar en este ciclo.
        Simula el razonamiento ReAct de Hermes.
        """
        system = (
            "Eres un agente de IA especializado en cine y series. "
            "Tu trabajo es decidir qué tareas ejecutar en el ciclo actual. "
            "Responde SOLO con JSON."
        )
        context = f"""
        Hora actual: {datetime.now().strftime('%H:%M')}
        Último ciclo: {self.last_run or 'Nunca'}
        Ciclos completados: {self.run_count}
        Herramientas disponibles: {list(self.TOOLS.keys())}
        """
        prompt = (
            f"{context}\n\n"
            "Decide qué herramientas ejecutar ahora. Considera:\n"
            "- Si es el primer ciclo, ejecuta todo\n"
            "- Alterna scraping con procesamiento\n"
            "- Siempre genera embeddings después de scraping\n"
            "Responde: {\"plan\": [\"tool1\", \"tool2\"], \"reason\": \"...\"}"
        )

        try:
            response = await ollama_service.generate(prompt, system, temperature=0.2)
            start = response.find("{")
            end = response.rfind("}") + 1
            data = json.loads(response[start:end])
            logger.info(f"🧠 Hermes planificó: {data.get('reason', '')}")
            return data.get("plan", list(self.TOOLS.keys()))
        except Exception:
            # Plan por defecto si el LLM falla
            return list(self.TOOLS.keys())

    async def execute_tool(self, tool_name: str) -> Dict[str, Any]:
        """Ejecuta una herramienta específica y retorna resultado."""
        logger.info(f"🔧 Ejecutando herramienta: {tool_name}")
        result = {"tool": tool_name, "success": False, "data": {}}

        try:
            if tool_name == "scrape_imdb_movies":
                data = await self.imdb_scraper.scrape_top_movies()
                result["data"] = data
                result["success"] = True

            elif tool_name == "scrape_rt_trending":
                data = await self.rt_scraper.scrape_trending()
                result["data"] = data
                result["success"] = True

            elif tool_name == "scrape_streaming_news":
                data = await self.trending_scraper.scrape_all()
                result["data"] = data
                result["success"] = True

            elif tool_name == "analyze_content_llm":
                count = await self.embedding_service.analyze_pending_content()
                result["data"] = {"analyzed": count}
                result["success"] = True

            elif tool_name == "generate_embeddings":
                count = await self.embedding_service.generate_pending_embeddings()
                result["data"] = {"embedded": count}
                result["success"] = True

            elif tool_name == "compute_recommendations":
                count = await self.recommendation_service.compute_all()
                result["data"] = {"recommendations": count}
                result["success"] = True

            elif tool_name == "detect_trends":
                trends = await self.trending_scraper.detect_and_save_trends()
                result["data"] = {"trends_found": trends}
                result["success"] = True

        except Exception as e:
            logger.error(f"❌ Error en {tool_name}: {e}")
            result["error"] = str(e)

        return result

    async def run_cycle(self) -> Dict[str, Any]:
        """
        Ejecuta un ciclo completo del agente.
        Think → Plan → Act → Observe.
        """
        if self.is_running:
            logger.warning("⚠️ El agente ya está ejecutando un ciclo")
            return {"status": "already_running"}

        self.is_running = True
        cycle_start = datetime.now()
        results = []

        logger.info("🚀 Iniciando ciclo del Agente Hermes...")

        try:
            # THINK: Planificar qué hacer
            plan = await self.think_and_plan()
            logger.info(f"📋 Plan: {plan}")

            # ACT: Ejecutar herramientas en orden
            for tool in plan:
                if tool in self.TOOLS:
                    result = await self.execute_tool(tool)
                    results.append(result)
                    # Pequeña pausa entre herramientas
                    await asyncio.sleep(1)

            # OBSERVE: Registrar resultados
            duration = (datetime.now() - cycle_start).total_seconds()
            self.last_run = datetime.now().isoformat()
            self.run_count += 1

            summary = {
                "cycle": self.run_count,
                "duration_seconds": round(duration, 2),
                "tools_executed": len(results),
                "tools_successful": sum(1 for r in results if r.get("success")),
                "results": results,
            }

            logger.info(f"✅ Ciclo {self.run_count} completado en {duration:.1f}s")
            return summary

        except Exception as e:
            logger.error(f"💥 Error en ciclo del agente: {e}")
            return {"status": "error", "message": str(e)}
        finally:
            self.is_running = False

    async def answer_query(self, question: str, session_id: str = "default") -> str:
        """
        Responde preguntas del usuario usando RAG (Retrieval + Generation).
        Busca contexto relevante en pgvector y genera respuesta con LLM.
        """
        from backend.database.connection import AsyncSessionLocal
        from sqlalchemy import text

        # 1. Generar embedding de la pregunta
        q_embedding = await ollama_service.embed(question)

        # 2. Buscar contenido similar en pgvector
        async with AsyncSessionLocal() as session:
            # Buscar en películas
            movies_result = await session.execute(text("""
                SELECT title, synopsis, ai_summary, year, imdb_rating,
                       1 - (embedding <=> CAST(:emb AS vector)) as similarity
                FROM movies
                WHERE embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:emb AS vector)
                LIMIT 5
            """), {"emb": str(q_embedding)})

            # Buscar en series
            series_result = await session.execute(text("""
                SELECT title, synopsis, ai_summary, year_start, imdb_rating,
                       1 - (embedding <=> CAST(:emb AS vector)) as similarity
                FROM series
                WHERE embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:emb AS vector)
                LIMIT 5
            """), {"emb": str(q_embedding)})

            movies = movies_result.fetchall()
            series = series_result.fetchall()

        # 3. Construir contexto
        context_parts = []
        for m in movies:
            if m.similarity > 0.3:
                context_parts.append(
                    f"PELÍCULA: {m.title} ({m.year}) - Rating: {m.imdb_rating}\n"
                    f"Resumen: {m.ai_summary or m.synopsis or 'N/A'}"
                )
        for s in series:
            if s.similarity > 0.3:
                context_parts.append(
                    f"SERIE: {s.title} ({s.year_start}) - Rating: {s.imdb_rating}\n"
                    f"Resumen: {s.ai_summary or s.synopsis or 'N/A'}"
                )

        context = "\n\n".join(context_parts) if context_parts else "No hay datos relevantes en la base de datos aún."

        # 4. Obtener historial de conversación
        async with AsyncSessionLocal() as session:
            history_result = await session.execute(text("""
                SELECT role, content FROM chat_history
                WHERE session_id = :sid
                ORDER BY created_at DESC LIMIT 10
            """), {"sid": session_id})
            history = [{"role": r.role, "content": r.content}
                       for r in reversed(history_result.fetchall())]

        # 5. Generar respuesta
        answer = await ollama_service.chat_answer(question, context, history)

        # 6. Guardar en historial
        async with AsyncSessionLocal() as session:
            await session.execute(text("""
                INSERT INTO chat_history (session_id, role, content, created_at)
                VALUES (:sid, 'user', :q, NOW()),
                       (:sid, 'assistant', :a, NOW())
            """), {"sid": session_id, "q": question, "a": answer})
            await session.commit()

        return answer

    def get_status(self) -> Dict[str, Any]:
        """Estado actual del agente."""
        return {
            "is_running": self.is_running,
            "last_run": self.last_run,
            "run_count": self.run_count,
            "available_tools": self.TOOLS,
        }


# Singleton global
hermes_agent = HermesAgent()
