"""
services/recommendation_service.py - Recomendaciones por similitud vectorial
"""
from typing import List, Dict
from loguru import logger
from sqlalchemy import text
from backend.database.connection import AsyncSessionLocal
from config.settings import settings


class RecommendationService:
    """Calcula y sirve recomendaciones usando pgvector."""

    async def compute_all(self) -> int:
        """Recalcula recomendaciones para todo el catálogo."""
        total = 0
        total += await self._compute_for_type("movie")
        total += await self._compute_for_type("series")
        logger.info(f"🎯 Recomendaciones calculadas: {total}")
        return total

    async def _compute_for_type(self, content_type: str) -> int:
        """Calcula recomendaciones para un tipo de contenido."""
        table = "movies" if content_type == "movie" else "series"
        count = 0

        async with AsyncSessionLocal() as session:
            result = await session.execute(text(f"""
                SELECT id FROM {table}
                WHERE embedding IS NOT NULL
                LIMIT 100
            """))
            items = result.fetchall()

        for item in items:
            await self._compute_for_item(item.id, content_type, table)
            count += 1

        return count

    async def _compute_for_item(self, item_id: int, content_type: str, table: str):
        """Calcula las N recomendaciones más similares para un item."""
        async with AsyncSessionLocal() as session:
            # Obtener embedding del item actual
            result = await session.execute(text(f"""
                SELECT embedding FROM {table} WHERE id = :id
            """), {"id": item_id})
            row = result.fetchone()
            if not row or row.embedding is None:
                return

            # Buscar los más similares (excluyendo el mismo)
            similar = await session.execute(text(f"""
                SELECT id,
                       1 - (embedding <=> CAST(:emb AS vector)) as similarity
                FROM {table}
                WHERE id != :id
                  AND embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:emb AS vector)
                LIMIT 5
            """), {"id": item_id, "emb": str(row.embedding)})

            recs = similar.fetchall()

            # Guardar recomendaciones
            for rec in recs:
                if rec.similarity >= settings.SIMILARITY_THRESHOLD:
                    await session.execute(text("""
                        INSERT INTO recommendations
                            (source_id, source_type, target_id, target_type, similarity_score)
                        VALUES (:src_id, :src_type, :tgt_id, :tgt_type, :score)
                        ON CONFLICT (source_id, source_type, target_id, target_type)
                        DO UPDATE SET similarity_score = EXCLUDED.similarity_score
                    """), {
                        "src_id": item_id,
                        "src_type": content_type,
                        "tgt_id": rec.id,
                        "tgt_type": content_type,
                        "score": float(rec.similarity),
                    })

            await session.commit()

    async def get_recommendations(self, item_id: int, content_type: str,
                                   limit: int = 6) -> List[Dict]:
        """Obtiene recomendaciones pre-calculadas para un item."""
        table = "movies" if content_type == "movie" else "series"
        year_col = "year" if content_type == "movie" else "year_start"

        async with AsyncSessionLocal() as session:
            result = await session.execute(text(f"""
                SELECT t.id, t.title, t.{year_col} as year, t.imdb_rating,
                       t.poster_url, t.platform, t.content_type, t.synopsis,
                       r.similarity_score
                FROM recommendations r
                JOIN {table} t ON r.target_id = t.id
                WHERE r.source_id = :id
                  AND r.source_type = :ctype
                ORDER BY r.similarity_score DESC
                LIMIT :lim
            """), {"id": item_id, "ctype": content_type, "lim": limit})
            return [dict(row._mapping) for row in result.fetchall()]

    async def get_trending_recommendations(self, limit: int = 10) -> List[Dict]:
        """Recomendaciones basadas en tendencias (mayor rating + más reciente)."""
        async with AsyncSessionLocal() as session:
            movies = await session.execute(text("""
                SELECT id, title, year, imdb_rating, poster_url, platform,
                       content_type, ai_summary, synopsis, 'movie' as item_type
                FROM movies
                WHERE imdb_rating IS NOT NULL
                ORDER BY imdb_rating DESC, year DESC
                LIMIT :lim
            """), {"lim": limit // 2})

            series = await session.execute(text("""
                SELECT id, title, year_start as year, imdb_rating, poster_url, platform,
                       content_type, ai_summary, synopsis, 'series' as item_type
                FROM series
                WHERE imdb_rating IS NOT NULL
                ORDER BY imdb_rating DESC, year_start DESC
                LIMIT :lim
            """), {"lim": limit // 2})

            result = [dict(r._mapping) for r in movies.fetchall()]
            result += [dict(r._mapping) for r in series.fetchall()]
            result.sort(key=lambda x: (x.get("imdb_rating") or 0), reverse=True)
            return result[:limit]


recommendation_service = RecommendationService()
