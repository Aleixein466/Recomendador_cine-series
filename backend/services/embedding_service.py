"""
services/embedding_service.py - Generación de embeddings con Ollama + pgvector
"""
import asyncio
from typing import Optional, List
from loguru import logger
from sqlalchemy import text

from backend.services.ollama_service import ollama_service
from backend.database.connection import AsyncSessionLocal


class EmbeddingService:
    """Genera y almacena embeddings vectoriales para películas y series."""

    def _build_embedding_text(self, item: dict, content_type: str) -> str:
        """Construye texto rico para embedding (mejora calidad semántica)."""
        parts = []

        title = item.get("title", "")
        parts.append(f"Título: {title}")

        if content_type == "movie":
            if item.get("year"):
                parts.append(f"Año: {item['year']}")
            if item.get("director"):
                parts.append(f"Director: {item['director']}")
        else:
            if item.get("year_start"):
                parts.append(f"Año: {item['year_start']}")
            if item.get("creator"):
                parts.append(f"Creador: {item['creator']}")

        if item.get("platform"):
            parts.append(f"Plataforma: {item['platform']}")

        if item.get("ai_summary"):
            parts.append(f"Análisis: {item['ai_summary']}")
        elif item.get("synopsis"):
            parts.append(f"Sinopsis: {item['synopsis'][:500]}")

        if item.get("cast") and isinstance(item["cast"], list):
            cast_str = ", ".join(item["cast"][:5])
            parts.append(f"Reparto: {cast_str}")

        return " | ".join(parts)

    async def generate_pending_embeddings(self, batch_size: int = 5) -> int:
        """Genera embeddings para items que aún no tienen."""
        total = 0

        # Procesar películas sin embedding
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("""
                SELECT id, title, synopsis, ai_summary, year, director,
                       platform, movie_cast as cast
                FROM movies
                WHERE embedding IS NULL
                   OR is_processed = false
                LIMIT :batch
            """), {"batch": batch_size})
            movies = result.fetchall()

        for movie in movies:
            movie_dict = dict(movie._mapping)
            text_for_embedding = self._build_embedding_text(movie_dict, "movie")

            try:
                embedding = await ollama_service.embed(text_for_embedding)
                async with AsyncSessionLocal() as session:
                    await session.execute(text("""
                        UPDATE movies SET
                            embedding = CAST(:emb AS vector),
                            embedding_text = :etxt,
                            is_processed = true,
                            updated_at = NOW()
                        WHERE id = :id
                    """), {
                        "emb": str(embedding),
                        "etxt": text_for_embedding[:2000],
                        "id": movie_dict["id"],
                    })
                    await session.commit()
                total += 1
                logger.debug(f"✅ Embedding película: {movie_dict['title']}")
            except Exception as e:
                logger.error(f"❌ Error embedding película {movie_dict['id']}: {e}")

            await asyncio.sleep(0.5)  # Respetar recursos CPU

        # Procesar series sin embedding
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("""
                SELECT id, title, synopsis, ai_summary, year_start, creator,
                       platform, movie_cast as cast
                FROM series
                WHERE embedding IS NULL
                   OR is_processed = false
                LIMIT :batch
            """), {"batch": batch_size})
            series_list = result.fetchall()

        for series in series_list:
            series_dict = dict(series._mapping)
            text_for_embedding = self._build_embedding_text(series_dict, "series")

            try:
                embedding = await ollama_service.embed(text_for_embedding)
                async with AsyncSessionLocal() as session:
                    await session.execute(text("""
                        UPDATE series SET
                            embedding = CAST(:emb AS vector),
                            embedding_text = :etxt,
                            is_processed = true,
                            updated_at = NOW()
                        WHERE id = :id
                    """), {
                        "emb": str(embedding),
                        "etxt": text_for_embedding[:2000],
                        "id": series_dict["id"],
                    })
                    await session.commit()
                total += 1
                logger.debug(f"✅ Embedding serie: {series_dict['title']}")
            except Exception as e:
                logger.error(f"❌ Error embedding serie {series_dict['id']}: {e}")

            await asyncio.sleep(0.5)

        logger.info(f"📐 Embeddings generados: {total}")
        return total

    async def analyze_pending_content(self, batch_size: int = 3) -> int:
        """Analiza con LLM el contenido que aún no tiene resumen IA."""
        total = 0

        # Películas sin análisis
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("""
                SELECT id, title, synopsis, year, director
                FROM movies
                WHERE (ai_summary IS NULL OR ai_summary = '')
                  AND synopsis IS NOT NULL
                LIMIT :batch
            """), {"batch": batch_size})
            movies = result.fetchall()

        for m in movies:
            try:
                summary = await ollama_service.summarize_movie(
                    m.title, m.synopsis or "", m.year or 0, m.director or "Desconocido"
                )
                genres = await ollama_service.classify_genre(m.title, m.synopsis or "")

                async with AsyncSessionLocal() as session:
                    await session.execute(text("""
                        UPDATE movies SET ai_summary = :summary, updated_at = NOW()
                        WHERE id = :id
                    """), {"summary": summary, "id": m.id})
                    await session.commit()

                # Asignar géneros
                await self._assign_genres(m.id, "movie", genres)
                total += 1
                logger.debug(f"🤖 Analizada película: {m.title}")
            except Exception as e:
                logger.error(f"❌ Error analizando película {m.id}: {e}")

            await asyncio.sleep(1)

        # Series sin análisis
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("""
                SELECT id, title, synopsis, seasons, platform
                FROM series
                WHERE (ai_summary IS NULL OR ai_summary = '')
                  AND synopsis IS NOT NULL
                LIMIT :batch
            """), {"batch": batch_size})
            series_list = result.fetchall()

        for s in series_list:
            try:
                summary = await ollama_service.summarize_series(
                    s.title, s.synopsis or "", s.seasons or 1, s.platform or "Desconocida"
                )
                async with AsyncSessionLocal() as session:
                    await session.execute(text("""
                        UPDATE series SET ai_summary = :summary, updated_at = NOW()
                        WHERE id = :id
                    """), {"summary": summary, "id": s.id})
                    await session.commit()
                total += 1
            except Exception as e:
                logger.error(f"❌ Error analizando serie {s.id}: {e}")

            await asyncio.sleep(1)

        return total

    async def _assign_genres(self, content_id: int, content_type: str, genre_slugs: List[str]):
        """Asigna géneros a una película o serie."""
        if not genre_slugs:
            return

        async with AsyncSessionLocal() as session:
            for slug in genre_slugs:
                genre_result = await session.execute(
                    text("SELECT id FROM genres WHERE slug = :slug"), {"slug": slug}
                )
                genre = genre_result.fetchone()
                if not genre:
                    continue

                table = "movie_genres" if content_type == "movie" else "series_genres"
                id_col = "movie_id" if content_type == "movie" else "series_id"
                await session.execute(text(f"""
                    INSERT INTO {table} ({id_col}, genre_id)
                    VALUES (:cid, :gid)
                    ON CONFLICT DO NOTHING
                """), {"cid": content_id, "gid": genre.id})
            await session.commit()

    async def semantic_search(self, query: str, limit: int = 10,
                               content_filter: str = "all") -> List[dict]:
        """Búsqueda semántica usando pgvector."""
        query_embedding = await ollama_service.embed(query)
        emb_str = str(query_embedding)
        results = []

        async with AsyncSessionLocal() as session:
            if content_filter in ("all", "movies"):
                r = await session.execute(text("""
                    SELECT id, title, year, imdb_rating, synopsis, ai_summary,
                           poster_url, platform, content_type,
                           1 - (embedding <=> CAST(:emb AS vector)) as score
                    FROM movies
                    WHERE embedding IS NOT NULL
                    ORDER BY embedding <=> CAST(:emb AS vector)
                    LIMIT :lim
                """), {"emb": emb_str, "lim": limit})
                for row in r.fetchall():
                    results.append({**dict(row._mapping), "item_type": "movie"})

            if content_filter in ("all", "series"):
                r = await session.execute(text("""
                    SELECT id, title, year_start as year, imdb_rating, synopsis, ai_summary,
                           poster_url, platform, content_type,
                           1 - (embedding <=> CAST(:emb AS vector)) as score
                    FROM series
                    WHERE embedding IS NOT NULL
                    ORDER BY embedding <=> CAST(:emb AS vector)
                    LIMIT :lim
                """), {"emb": emb_str, "lim": limit})
                for row in r.fetchall():
                    results.append({**dict(row._mapping), "item_type": "series"})

        # Ordenar por score descendente
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]


embedding_service = EmbeddingService()
