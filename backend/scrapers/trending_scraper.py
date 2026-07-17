"""
scrapers/trending_scraper.py - Tendencias de múltiples fuentes
scrapers/rt_scraper.py      - Rotten Tomatoes
"""
import asyncio
import httpx
from bs4 import BeautifulSoup
from loguru import logger
from slugify import slugify
from sqlalchemy import text
from backend.database.connection import AsyncSessionLocal
from config.settings import settings

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9",
}


class RTScraper:
    """Scraper para Rotten Tomatoes."""

    BASE = "https://www.rottentomatoes.com"

    async def _get(self, url: str):
        async with httpx.AsyncClient(headers=HEADERS,
                                     timeout=settings.REQUEST_TIMEOUT,
                                     follow_redirects=True) as client:
            try:
                r = await client.get(url)
                if r.status_code == 200:
                    return BeautifulSoup(r.text, "lxml")
            except Exception as e:
                logger.debug(f"RT error: {e}")
        return None

    async def scrape_trending(self) -> dict:
        """Obtiene películas en tendencia de RT."""
        logger.info("🍅 Scrapeando Rotten Tomatoes trending...")
        soup = await self._get(f"{self.BASE}/browse/movies_in_theaters/")
        if not soup:
            return {"error": "RT no disponible"}

        saved = 0
        items = soup.select("div[data-qa='discovery-media-list-item']")
        for item in items[:settings.MAX_ITEMS_PER_RUN]:
            try:
                title_el = item.select_one("[data-qa='discovery-media-list-item-title']")
                score_el = item.select_one("[data-qa='tomatometer']")
                link_el = item.select_one("a")

                if not title_el:
                    continue

                title = title_el.get_text(strip=True)
                score = None
                if score_el:
                    score_text = score_el.get_text(strip=True).replace("%", "")
                    try:
                        score = int(score_text)
                    except Exception:
                        pass

                url = self.BASE + link_el["href"] if link_el and link_el.get("href") else None
                slug = slugify(title)

                async with AsyncSessionLocal() as session:
                    await session.execute(text("""
                        INSERT INTO movies (title, slug, rt_score, source_url, created_at, updated_at)
                        VALUES (:title, :slug, :score, :url, NOW(), NOW())
                        ON CONFLICT (slug) DO UPDATE SET
                            rt_score = COALESCE(EXCLUDED.rt_score, movies.rt_score),
                            updated_at = NOW()
                    """), {"title": title[:500], "slug": slug[:500],
                           "score": score, "url": url})
                    await session.commit()
                saved += 1
            except Exception as e:
                logger.debug(f"RT parse error: {e}")

            await asyncio.sleep(settings.REQUEST_DELAY_SECONDS)

        return {"saved": saved, "source": "rotten_tomatoes"}


class TrendingScraper:
    """Agrega tendencias de múltiples fuentes."""

    async def scrape_all(self) -> dict:
        """Scrapea múltiples fuentes de tendencias."""
        results = {}

        # Wikipedia - Películas recientes
        wiki_result = await self._scrape_wikipedia_films()
        results["wikipedia"] = wiki_result

        # IMDb Most Popular
        imdb_result = await self._scrape_imdb_popular()
        results["imdb_popular"] = imdb_result

        return results

    async def _scrape_wikipedia_films(self) -> dict:
        """Lista de películas del año en Wikipedia."""
        import datetime
        year = datetime.datetime.now().year
        url = f"https://en.wikipedia.org/wiki/{year}_in_film"

        async with httpx.AsyncClient(headers=HEADERS, timeout=30,
                                     follow_redirects=True) as client:
            try:
                r = await client.get(url)
                soup = BeautifulSoup(r.text, "lxml")
                saved = 0
                tables = soup.select("table.wikitable")
                for table in tables[:2]:
                    rows = table.select("tr")[1:]  # Skip header
                    for row in rows[:10]:
                        cells = row.select("td")
                        if len(cells) >= 2:
                            title_el = cells[0].select_one("a") or cells[0]
                            title = title_el.get_text(strip=True)
                            if title and len(title) > 2:
                                slug = slugify(f"{title}-{year}")
                                async with AsyncSessionLocal() as session:
                                    await session.execute(text("""
                                        INSERT INTO movies (title, slug, year, created_at, updated_at)
                                        VALUES (:t, :s, :y, NOW(), NOW())
                                        ON CONFLICT (slug) DO NOTHING
                                    """), {"t": title[:500], "s": slug[:500], "y": year})
                                    await session.commit()
                                saved += 1
                return {"saved": saved}
            except Exception as e:
                return {"error": str(e)}

    async def _scrape_imdb_popular(self) -> dict:
        """IMDb MostPopular películas y series."""
        sources = [
            ("https://www.imdb.com/chart/moviemeter/", "movie"),
            ("https://www.imdb.com/chart/tvmeter/", "series"),
        ]
        saved = 0
        for url, ctype in sources:
            async with httpx.AsyncClient(headers=HEADERS, timeout=30,
                                          follow_redirects=True) as client:
                try:
                    r = await client.get(url)
                    soup = BeautifulSoup(r.text, "lxml")
                    items = soup.select("li.ipc-metadata-list-summary-item")
                    for item in items[:10]:
                        title_el = item.select_one("h3.ipc-title__text")
                        if not title_el:
                            continue
                        import re
                        title = re.sub(r"^\d+\.\s*", "", title_el.get_text(strip=True))
                        slug = slugify(title)
                        table = "movies" if ctype == "movie" else "series"
                        col = "year" if ctype == "movie" else "year_start"
                        async with AsyncSessionLocal() as session:
                            await session.execute(text(f"""
                                INSERT INTO {table} (title, slug, created_at, updated_at)
                                VALUES (:t, :s, NOW(), NOW())
                                ON CONFLICT (slug) DO NOTHING
                            """), {"t": title[:500], "s": slug[:500]})
                            await session.commit()
                        saved += 1
                except Exception as e:
                    logger.debug(f"Error IMDb popular: {e}")
            await asyncio.sleep(settings.REQUEST_DELAY_SECONDS)

        return {"saved": saved, "source": "imdb_popular"}

    async def detect_and_save_trends(self) -> int:
        """Guarda tendencias en la tabla trends."""
        async with AsyncSessionLocal() as session:
            # Películas más populares recientes
            r = await session.execute(text("""
                SELECT title, content_type, platform, imdb_rating
                FROM movies
                WHERE created_at > NOW() - INTERVAL '7 days'
                ORDER BY imdb_rating DESC NULLS LAST
                LIMIT 10
            """))
            movies = r.fetchall()

            saved = 0
            for rank, m in enumerate(movies, 1):
                await session.execute(text("""
                    INSERT INTO trends (title, content_type, platform, rank, source, trend_date)
                    VALUES (:title, :ctype, :platform, :rank, 'imdb', NOW())
                    ON CONFLICT DO NOTHING
                """), {
                    "title": m.title,
                    "ctype": m.content_type or "movie",
                    "platform": m.platform,
                    "rank": rank,
                })
                saved += 1
            await session.commit()
        return saved
