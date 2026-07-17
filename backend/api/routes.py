"""
api/routes.py - Todos los endpoints REST de CineAgent
"""
from typing import Optional, List
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from pydantic import BaseModel
from sqlalchemy import text
from loguru import logger

from backend.database.connection import AsyncSessionLocal
from backend.agents.hermes_agent import hermes_agent
from backend.services.embedding_service import embedding_service
from backend.services.recommendation_service import recommendation_service

router = APIRouter()


# ─── Schemas ─────────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    question: str
    session_id: str = "default"

class SearchRequest(BaseModel):
    query: str
    content_type: str = "all"  # all, movies, series
    limit: int = 10


# ─── MOVIES ──────────────────────────────────────────────────────────────────
@router.get("/movies")
async def get_movies(
    page: int = 1,
    limit: int = 20,
    genre: Optional[str] = None,
    platform: Optional[str] = None,
    year: Optional[int] = None,
    sort: str = "imdb_rating",
):
    offset = (page - 1) * limit
    filters = ["1=1"]
    params = {"limit": limit, "offset": offset}

    if genre:
        filters.append("EXISTS (SELECT 1 FROM movie_genres mg JOIN genres g ON mg.genre_id = g.id WHERE mg.movie_id = movies.id AND g.slug = :genre)")
        params["genre"] = genre
    if platform:
        filters.append("platform ILIKE :platform")
        params["platform"] = f"%{platform}%"
    if year:
        filters.append("year = :year")
        params["year"] = year

    sort_map = {
        "imdb_rating": "imdb_rating DESC NULLS LAST",
        "year": "year DESC NULLS LAST",
        "title": "title ASC",
        "recent": "created_at DESC",
    }
    order = sort_map.get(sort, "imdb_rating DESC NULLS LAST")

    where = " AND ".join(filters)
    async with AsyncSessionLocal() as session:
        count_r = await session.execute(text(f"SELECT COUNT(*) FROM movies WHERE {where}"), params)
        total = count_r.scalar()

        result = await session.execute(text(f"""
            SELECT id, title, year, imdb_rating, synopsis, ai_summary,
                   poster_url, platform, content_type, status, director, movie_cast as cast
            FROM movies
            WHERE {where}
            ORDER BY {order}
            LIMIT :limit OFFSET :offset
        """), params)
        items = [dict(r._mapping) for r in result.fetchall()]

    return {"total": total, "page": page, "items": items}


@router.get("/movies/{movie_id}")
async def get_movie(movie_id: int):
    async with AsyncSessionLocal() as session:
        r = await session.execute(text("""
            SELECT m.*, array_agg(g.name) as genres
            FROM movies m
            LEFT JOIN movie_genres mg ON mg.movie_id = m.id
            LEFT JOIN genres g ON g.id = mg.genre_id
            WHERE m.id = :id
            GROUP BY m.id
        """), {"id": movie_id})
        row = r.fetchone()
    if not row:
        raise HTTPException(404, "Película no encontrada")
    return dict(row._mapping)


# ─── SERIES ───────────────────────────────────────────────────────────────────
@router.get("/series")
async def get_series(
    page: int = 1,
    limit: int = 20,
    genre: Optional[str] = None,
    platform: Optional[str] = None,
    sort: str = "imdb_rating",
):
    offset = (page - 1) * limit
    filters = ["1=1"]
    params = {"limit": limit, "offset": offset}

    if genre:
        filters.append("EXISTS (SELECT 1 FROM series_genres sg JOIN genres g ON sg.genre_id = g.id WHERE sg.series_id = series.id AND g.slug = :genre)")
        params["genre"] = genre
    if platform:
        filters.append("platform ILIKE :platform")
        params["platform"] = f"%{platform}%"

    sort_map = {
        "imdb_rating": "imdb_rating DESC NULLS LAST",
        "year": "year_start DESC NULLS LAST",
        "title": "title ASC",
    }
    order = sort_map.get(sort, "imdb_rating DESC NULLS LAST")
    where = " AND ".join(filters)

    async with AsyncSessionLocal() as session:
        count_r = await session.execute(text(f"SELECT COUNT(*) FROM series WHERE {where}"), params)
        total = count_r.scalar()
        result = await session.execute(text(f"""
            SELECT id, title, year_start as year, imdb_rating, synopsis, ai_summary,
                   poster_url, platform, content_type, status, seasons, episodes
            FROM series
            WHERE {where}
            ORDER BY {order}
            LIMIT :limit OFFSET :offset
        """), params)
        items = [dict(r._mapping) for r in result.fetchall()]

    return {"total": total, "page": page, "items": items}


# ─── BÚSQUEDA SEMÁNTICA ───────────────────────────────────────────────────────
@router.post("/search/semantic")
async def semantic_search(req: SearchRequest):
    """Búsqueda semántica usando pgvector."""
    try:
        results = await embedding_service.semantic_search(
            req.query, req.limit, req.content_type
        )
        return {"query": req.query, "results": results}
    except Exception as e:
        raise HTTPException(500, f"Error en búsqueda: {str(e)}")


@router.get("/search")
async def text_search(q: str, limit: int = 20):
    """Búsqueda por texto simple."""
    async with AsyncSessionLocal() as session:
        movies = await session.execute(text("""
            SELECT m.id, m.title, m.year, m.imdb_rating, m.poster_url, m.platform,
                   m.content_type, m.synopsis, m.ai_summary, m.imdb_url,
                   COALESCE(array_remove(array_agg(DISTINCT g.name), NULL), '{}') as genres,
                   'movie' as item_type
            FROM movies m
            LEFT JOIN movie_genres mg ON mg.movie_id = m.id
            LEFT JOIN genres g ON g.id = mg.genre_id
            WHERE m.title ILIKE :q OR m.synopsis ILIKE :q OR m.director ILIKE :q
            GROUP BY m.id
            LIMIT :lim
        """), {"q": f"%{q}%", "lim": limit // 2})

        series = await session.execute(text("""
            SELECT s.id, s.title, s.year_start as year, s.imdb_rating, s.poster_url, s.platform,
                   s.content_type, s.synopsis, s.ai_summary, s.imdb_url,
                   COALESCE(array_remove(array_agg(DISTINCT g.name), NULL), '{}') as genres,
                   'series' as item_type
            FROM series s
            LEFT JOIN series_genres sg ON sg.series_id = s.id
            LEFT JOIN genres g ON g.id = sg.genre_id
            WHERE s.title ILIKE :q OR s.synopsis ILIKE :q
            GROUP BY s.id
            LIMIT :lim
        """), {"q": f"%{q}%", "lim": limit // 2})

        results = [dict(r._mapping) for r in movies.fetchall()]
        results += [dict(r._mapping) for r in series.fetchall()]

    return {"query": q, "results": results}


# ─── RECOMENDACIONES ─────────────────────────────────────────────────────────
@router.get("/recommendations/{content_type}/{item_id}")
async def get_recommendations(content_type: str, item_id: int, limit: int = 6):
    if content_type not in ("movie", "series"):
        raise HTTPException(400, "content_type debe ser 'movie' o 'series'")
    recs = await recommendation_service.get_recommendations(item_id, content_type, limit)
    return {"recommendations": recs}


@router.get("/recommendations/trending")
async def trending_recommendations(limit: int = 10):
    recs = await recommendation_service.get_trending_recommendations(limit)
    return {"recommendations": recs}


# ─── CHAT IA ─────────────────────────────────────────────────────────────────
@router.post("/chat")
async def chat(req: ChatRequest):
    """Chat inteligente con contexto de pgvector."""
    try:
        answer = await hermes_agent.answer_query(req.question, req.session_id)
        return {"answer": answer, "session_id": req.session_id}
    except Exception as e:
        raise HTTPException(500, f"Error en chat: {str(e)}")


@router.get("/chat/history/{session_id}")
async def chat_history(session_id: str, limit: int = 20):
    async with AsyncSessionLocal() as session:
        r = await session.execute(text("""
            SELECT role, content, created_at
            FROM chat_history
            WHERE session_id = :sid
            ORDER BY created_at DESC
            LIMIT :lim
        """), {"sid": session_id, "lim": limit})
        history = [dict(row._mapping) for row in reversed(r.fetchall())]
    return {"session_id": session_id, "history": history}


# ─── TENDENCIAS ──────────────────────────────────────────────────────────────
@router.get("/trends")
async def get_trends(limit: int = 20):
    async with AsyncSessionLocal() as session:
        r = await session.execute(text("""
            SELECT * FROM trends
            ORDER BY trend_date DESC
            LIMIT :lim
        """), {"lim": limit})
        return {"trends": [dict(row._mapping) for row in r.fetchall()]}


# ─── ESTADÍSTICAS ────────────────────────────────────────────────────────────
@router.get("/stats")
async def get_stats():
    async with AsyncSessionLocal() as session:
        movies_total = (await session.execute(text("SELECT COUNT(*) FROM movies"))).scalar()
        series_total = (await session.execute(text("SELECT COUNT(*) FROM series"))).scalar()
        embedded_movies = (await session.execute(text("SELECT COUNT(*) FROM movies WHERE embedding IS NOT NULL"))).scalar()
        embedded_series = (await session.execute(text("SELECT COUNT(*) FROM series WHERE embedding IS NOT NULL"))).scalar()
        recommendations_total = (await session.execute(text("SELECT COUNT(*) FROM recommendations"))).scalar()

        # Top géneros
        genres_r = await session.execute(text("""
            SELECT g.name, COUNT(*) as count
            FROM genres g
            LEFT JOIN movie_genres mg ON mg.genre_id = g.id
            GROUP BY g.name ORDER BY count DESC LIMIT 10
        """))
        genres = [dict(r._mapping) for r in genres_r.fetchall()]

        # Top plataformas
        platforms_r = await session.execute(text("""
            SELECT platform, COUNT(*) as count FROM movies
            WHERE platform IS NOT NULL GROUP BY platform ORDER BY count DESC LIMIT 5
        """))
        platforms = [dict(r._mapping) for r in platforms_r.fetchall()]

    return {
        "movies": {"total": movies_total, "embedded": embedded_movies},
        "series": {"total": series_total, "embedded": embedded_series},
        "recommendations": recommendations_total,
        "top_genres": genres,
        "top_platforms": platforms,
        "agent": hermes_agent.get_status(),
    }


# ─── ADMIN / CONTROL ─────────────────────────────────────────────────────────
@router.post("/admin/run-cycle")
async def run_cycle(background_tasks: BackgroundTasks):
    """Dispara manualmente un ciclo del agente."""
    if hermes_agent.is_running:
        raise HTTPException(409, "El agente ya está ejecutando un ciclo")
    background_tasks.add_task(hermes_agent.run_cycle)
    return {"status": "started", "message": "Ciclo del agente iniciado en background"}

@router.post("/admin/generate-embeddings")
async def trigger_embeddings(background_tasks: BackgroundTasks):
    background_tasks.add_task(embedding_service.generate_pending_embeddings, 10)
    return {"status": "started"}

@router.post("/admin/compute-recommendations")
async def trigger_recommendations(background_tasks: BackgroundTasks):
    background_tasks.add_task(recommendation_service.compute_all)
    return {"status": "started"}

@router.get("/admin/agent-status")
async def agent_status():
    return hermes_agent.get_status()

@router.get("/admin/logs")
async def get_logs(limit: int = 50):
    async with AsyncSessionLocal() as session:
        r = await session.execute(text("""
            SELECT * FROM scraper_logs ORDER BY created_at DESC LIMIT :lim
        """), {"lim": limit})
        return {"logs": [dict(row._mapping) for row in r.fetchall()]}

@router.get("/genres")
async def get_genres():
    async with AsyncSessionLocal() as session:
        r = await session.execute(text("SELECT id, name, slug FROM genres ORDER BY name"))
        return {"genres": [dict(row._mapping) for row in r.fetchall()]}
