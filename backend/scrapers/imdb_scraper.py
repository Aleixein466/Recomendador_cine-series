"""
scrapers/imdb_scraper.py - Scraper de IMDb (Top 250, estrenos, tendencias)
"""
import asyncio
import re
import json
from typing import List, Dict, Optional
from datetime import datetime
import httpx
from bs4 import BeautifulSoup
from loguru import logger
from slugify import slugify
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings
from backend.database.connection import AsyncSessionLocal
from sqlalchemy import text


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}


class IMDBScraper:
    """Extrae información de IMDb sin API key."""

    BASE_URL = "https://www.imdb.com"

    def __init__(self):
        self.delay = settings.REQUEST_DELAY_SECONDS
        self.max_items = settings.MAX_ITEMS_PER_RUN
        self.timeout = httpx.Timeout(settings.REQUEST_TIMEOUT)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=8))
    async def _get(self, url: str) -> Optional[BeautifulSoup]:
        """Realiza request y retorna BeautifulSoup."""
        async with httpx.AsyncClient(headers=HEADERS, timeout=self.timeout,
                                     follow_redirects=True) as client:
            r = await client.get(url)
            if r.status_code == 200:
                return BeautifulSoup(r.text, "lxml")
            logger.warning(f"⚠️ IMDb status {r.status_code}: {url}")
            return None

    async def scrape_top_movies(self) -> Dict:
        """Scrapea IMDb Top 250 películas."""
        logger.info("🎬 Scrapeando IMDb Top 250...")
        soup = await self._get(f"{self.BASE_URL}/chart/top/")
        if not soup:
            return {"error": "No se pudo conectar a IMDb"}

        saved = 0
        skipped = 0
        movies_data = []

        # Extraer datos del JSON-LD embebido (más estable que HTML scraping)
        script_tags = soup.find_all("script", type="application/ld+json")
        for script in script_tags:
            try:
                import json
                data = json.loads(script.string)
                if isinstance(data, list):
                    movies_data = data
                    break
            except Exception:
                pass

        # Fallback: scraping HTML
        if not movies_data:
            rows = soup.select("li.ipc-metadata-list-summary-item")
            for row in rows[:self.max_items]:
                try:
                    title_el = row.select_one("h3.ipc-title__text")
                    rating_el = row.select_one("span.ipc-rating-star--imdb")
                    year_el = row.select_one("span.sc-b0901df4-8")
                    link_el = row.select_one("a.ipc-title-link-wrapper")

                    if not title_el:
                        continue

                    title_text = title_el.get_text(strip=True)
                    # Remover número del ranking "1. The Shawshank..."
                    title = re.sub(r"^\d+\.\s*", "", title_text)

                    movie_info = {
                        "title": title,
                        "year": int(year_el.get_text(strip=True)) if year_el else None,
                        "imdb_rating": float(rating_el.get_text(strip=True)[:3]) if rating_el else None,
                        "imdb_url": self.BASE_URL + link_el["href"] if link_el else None,
                        "content_type": "movie",
                    }
                    await self._save_movie(movie_info)
                    saved += 1
                    await asyncio.sleep(0.1)
                except Exception as e:
                    logger.debug(f"Error parseando fila: {e}")
                    skipped += 1

        # Scraping de detalles individuales para items nuevos
        await self._enrich_recent_movies()

        return {"saved": saved, "skipped": skipped, "source": "imdb_top250"}

    async def scrape_upcoming(self) -> Dict:
        """Scrapea próximos estrenos de IMDb."""
        logger.info("📅 Scrapeando estrenos próximos IMDb...")
        soup = await self._get(f"{self.BASE_URL}/movies-coming-soon/")
        if not soup:
            return {"error": "Sin conexión"}

        saved = 0
        items = soup.select("div.list_item")
        for item in items[:self.max_items]:
            try:
                title_el = item.select_one("h4 a")
                if not title_el:
                    continue
                title = title_el.get_text(strip=True)
                url = self.BASE_URL + title_el.get("href", "")
                await self._save_movie({
                    "title": title,
                    "imdb_url": url,
                    "status": "upcoming",
                    "content_type": "movie",
                })
                saved += 1
            except Exception as e:
                logger.debug(f"Error en upcoming: {e}")

        return {"saved": saved, "source": "imdb_upcoming"}

    async def scrape_top_series(self) -> Dict:
        """Scrapea mejores series de IMDb."""
        logger.info("📺 Scrapeando IMDb Top Series...")
        soup = await self._get(f"{self.BASE_URL}/chart/toptv/")
        if not soup:
            return {"error": "Sin conexión"}

        saved = 0
        rows = soup.select("li.ipc-metadata-list-summary-item")
        for row in rows[:self.max_items]:
            try:
                title_el = row.select_one("h3.ipc-title__text")
                rating_el = row.select_one("span.ipc-rating-star--imdb")
                year_el = row.select_one("span.sc-b0901df4-8")
                link_el = row.select_one("a.ipc-title-link-wrapper")

                if not title_el:
                    continue

                title = re.sub(r"^\d+\.\s*", "", title_el.get_text(strip=True))
                await self._save_series({
                    "title": title,
                    "year_start": int(year_el.get_text(strip=True)[:4]) if year_el else None,
                    "imdb_rating": float(rating_el.get_text(strip=True)[:3]) if rating_el else None,
                    "imdb_url": self.BASE_URL + link_el["href"] if link_el else None,
                    "content_type": "series",
                })
                saved += 1
            except Exception as e:
                logger.debug(f"Error en series row: {e}")

        return {"saved": saved, "source": "imdb_top_series"}

    async def _enrich_recent_movies(self):
        """Enriquece películas recientes sin sinopsis o sin carátula."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("""
                SELECT id, title, imdb_url FROM movies
                WHERE (synopsis IS NULL OR poster_url IS NULL) AND imdb_url IS NOT NULL
                LIMIT 15
            """))
            movies = result.fetchall()

        for movie in movies:
            if not movie.imdb_url:
                continue
            await self._fetch_movie_details(movie.id, movie.imdb_url)
            await asyncio.sleep(self.delay)

    async def _fetch_movie_details(self, movie_id: int, url: str):
        """Obtiene detalles de una página de película en IMDb."""
        soup = await self._get(url)
        if not soup:
            return

        try:
            synopsis_el = soup.select_one("[data-testid='plot-xs_to_m'] span")
            synopsis = synopsis_el.get_text(strip=True) if synopsis_el else None

            director_el = soup.select_one("[data-testid='title-pc-principal-credit'] a")
            director = director_el.get_text(strip=True) if director_el else None

            cast_els = soup.select("[data-testid='title-cast-item__actor']")
            cast = [el.get_text(strip=True) for el in cast_els[:8]]

            poster_el = soup.select_one("img.ipc-image")
            poster_url = poster_el.get("src") if poster_el else None

            async with AsyncSessionLocal() as session:
                await session.execute(text("""
                    UPDATE movies SET
                        synopsis = COALESCE(:synopsis, synopsis),
                        director = COALESCE(:director, director),
                        movie_cast = COALESCE(CAST(:cast AS json), movie_cast),
                        poster_url = COALESCE(:poster, poster_url),
                        updated_at = NOW()
                    WHERE id = :id
                """), {
                    "id": movie_id,
                    "synopsis": synopsis,
                    "director": director,
                    "cast": json.dumps(cast) if cast else None,
                    "poster": poster_url,
                })
                await session.commit()
        except Exception as e:
            logger.error(f"Error enriqueciendo película {movie_id}: {e}")

    async def _save_movie(self, data: dict) -> Optional[int]:
        """Guarda o actualiza película en la DB."""
        title = data.get("title", "")
        if not title:
            return None

        slug = slugify(f"{title}-{data.get('year', '')}")
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("""
                INSERT INTO movies (title, slug, year, imdb_rating, imdb_url,
                                    content_type, status, created_at, updated_at)
                VALUES (:title, :slug, :year, :rating, :url, :ctype, :status, NOW(), NOW())
                ON CONFLICT (slug) DO UPDATE SET
                    imdb_rating = COALESCE(EXCLUDED.imdb_rating, movies.imdb_rating),
                    imdb_url = COALESCE(EXCLUDED.imdb_url, movies.imdb_url),
                    updated_at = NOW()
                RETURNING id
            """), {
                "title": title[:500],
                "slug": slug[:500],
                "year": data.get("year"),
                "rating": data.get("imdb_rating"),
                "url": data.get("imdb_url", "")[:500],
                "ctype": data.get("content_type", "movie"),
                "status": data.get("status", "released"),
            })
            await session.commit()
            row = result.fetchone()
            return row.id if row else None

    async def _save_series(self, data: dict) -> Optional[int]:
        """Guarda o actualiza serie en la DB."""
        title = data.get("title", "")
        if not title:
            return None

        slug = slugify(f"{title}-{data.get('year_start', '')}")
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("""
                INSERT INTO series (title, slug, year_start, imdb_rating, imdb_url,
                                     content_type, created_at, updated_at)
                VALUES (:title, :slug, :year, :rating, :url, :ctype, NOW(), NOW())
                ON CONFLICT (slug) DO UPDATE SET
                    imdb_rating = COALESCE(EXCLUDED.imdb_rating, series.imdb_rating),
                    updated_at = NOW()
                RETURNING id
            """), {
                "title": title[:500],
                "slug": slug[:500],
                "year": data.get("year_start"),
                "rating": data.get("imdb_rating"),
                "url": data.get("imdb_url", "")[:500],
                "ctype": data.get("content_type", "series"),
            })
            await session.commit()
            row = result.fetchone()
            return row.id if row else None
