"""
scripts/seed_demo_data.py
Inserta datos de demostración reales para probar CineAgent
sin necesidad de esperar el primer ciclo de scraping.

Uso:
    python scripts/seed_demo_data.py
"""
import asyncio
import sys
import os

# Ajustar path para importaciones
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from backend.database.connection import init_db, AsyncSessionLocal
from loguru import logger

DEMO_MOVIES = [
    {
        "title": "Oppenheimer",
        "slug": "oppenheimer-2023",
        "synopsis": "La historia del físico J. Robert Oppenheimer y su papel en el desarrollo de la primera bomba atómica durante la Segunda Guerra Mundial.",
        "year": 2023,
        "director": "Christopher Nolan",
        "platform": "Universal",
        "imdb_rating": 8.9,
        "rt_score": 93,
        "content_type": "movie",
        "cast": '["Cillian Murphy", "Emily Blunt", "Matt Damon", "Robert Downey Jr."]',
        "poster_url": None,
        "imdb_id": "tt15398776",
        "status": "released",
    },
    {
        "title": "Dune: Part Two",
        "slug": "dune-part-two-2024",
        "synopsis": "Paul Atreides se une a los Fremen y comienza un viaje espiritual para convertirse en Muad'Dib mientras intenta evitar el terrible futuro que solo él puede prever.",
        "year": 2024,
        "director": "Denis Villeneuve",
        "platform": "Max",
        "imdb_rating": 8.5,
        "rt_score": 90,
        "content_type": "movie",
        "cast": '["Timothée Chalamet", "Zendaya", "Rebecca Ferguson", "Austin Butler"]',
        "poster_url": None,
        "imdb_id": "tt15239678",
        "status": "released",
    },
    {
        "title": "Interstellar",
        "slug": "interstellar-2014",
        "synopsis": "Un equipo de exploradores viaja a través de un agujero de gusano en el espacio en un intento de asegurar la supervivencia de la humanidad.",
        "year": 2014,
        "director": "Christopher Nolan",
        "platform": "Paramount+",
        "imdb_rating": 8.7,
        "rt_score": 73,
        "content_type": "movie",
        "cast": '["Matthew McConaughey", "Anne Hathaway", "Jessica Chastain", "Michael Caine"]',
        "poster_url": None,
        "imdb_id": "tt0816692",
        "status": "released",
    },
    {
        "title": "El Padrino",
        "slug": "el-padrino-1972",
        "synopsis": "El patriarca de una familia mafiosa transfiere el control de su imperio clandestino a su hijo más joven.",
        "year": 1972,
        "director": "Francis Ford Coppola",
        "platform": "Paramount+",
        "imdb_rating": 9.2,
        "rt_score": 97,
        "content_type": "movie",
        "cast": '["Marlon Brando", "Al Pacino", "James Caan", "Richard Castellano"]',
        "poster_url": None,
        "imdb_id": "tt0068646",
        "status": "released",
    },
    {
        "title": "Inception",
        "slug": "inception-2010",
        "synopsis": "Un ladrón que roba secretos corporativos a través del uso de tecnología de sueños compartidos es encargado de realizar el trabajo inverso: plantar una idea en la mente de un CEO.",
        "year": 2010,
        "director": "Christopher Nolan",
        "platform": "Netflix",
        "imdb_rating": 8.8,
        "rt_score": 87,
        "content_type": "movie",
        "cast": '["Leonardo DiCaprio", "Joseph Gordon-Levitt", "Ellen Page", "Tom Hardy"]',
        "poster_url": None,
        "imdb_id": "tt1375666",
        "status": "released",
    },
    {
        "title": "Parasite",
        "slug": "parasite-2019",
        "synopsis": "La codiciosa familia Kim se va infiltrando en la vida de la adinerada familia Park hasta que un inesperado incidente pone en peligro su simbiosis.",
        "year": 2019,
        "director": "Bong Joon-ho",
        "platform": "Mubi",
        "imdb_rating": 8.5,
        "rt_score": 98,
        "content_type": "movie",
        "cast": '["Kang-ho Song", "Sun-kyun Lee", "Yeo-jeong Jo", "Woo-sik Choi"]',
        "poster_url": None,
        "imdb_id": "tt6751668",
        "status": "released",
    },
    {
        "title": "The Dark Knight",
        "slug": "the-dark-knight-2008",
        "synopsis": "Batman, el Comisionado Gordon y Harvey Dent comienzan a desmantelar las organizaciones criminales de Gotham. El Joker aparece y provoca el caos, empujando a cada uno de ellos a sus límites.",
        "year": 2008,
        "director": "Christopher Nolan",
        "platform": "Max",
        "imdb_rating": 9.0,
        "rt_score": 94,
        "content_type": "movie",
        "cast": '["Christian Bale", "Heath Ledger", "Aaron Eckhart", "Michael Caine"]',
        "poster_url": None,
        "imdb_id": "tt0468569",
        "status": "released",
    },
    {
        "title": "Poor Things",
        "slug": "poor-things-2023",
        "synopsis": "La increíble evolución de Bella Baxter, una joven que es traída de vuelta a la vida por el excéntrico y poco convencional científico Dr. Godwin Baxter.",
        "year": 2023,
        "director": "Yorgos Lanthimos",
        "platform": "Disney+",
        "imdb_rating": 8.0,
        "rt_score": 92,
        "content_type": "movie",
        "cast": '["Emma Stone", "Mark Ruffalo", "Willem Dafoe", "Ramy Youssef"]',
        "poster_url": None,
        "imdb_id": "tt14230458",
        "status": "released",
    },
    {
        "title": "Your Name",
        "slug": "your-name-2016",
        "synopsis": "Dos adolescentes descubren que están misteriosamente enlazados: sus cuerpos cambian de lugar cada pocos días. Buscan desesperadamente encontrarse.",
        "year": 2016,
        "director": "Makoto Shinkai",
        "platform": "Netflix",
        "imdb_rating": 8.4,
        "rt_score": 97,
        "content_type": "anime",
        "cast": '["Ryunosuke Kamiki", "Mone Kamishiraishi"]',
        "poster_url": None,
        "imdb_id": "tt5311514",
        "status": "released",
    },
    {
        "title": "Spirited Away",
        "slug": "spirited-away-2001",
        "synopsis": "Durante la mudanza de su familia a los suburbios, Chihiro entra accidentalmente en el mundo de los espíritus. Su única forma de regresar es trabajar.",
        "year": 2001,
        "director": "Hayao Miyazaki",
        "platform": "Netflix",
        "imdb_rating": 8.6,
        "rt_score": 97,
        "content_type": "anime",
        "cast": '["Daveigh Chase", "Suzanne Pleshette", "Miyu Irino"]',
        "poster_url": None,
        "imdb_id": "tt0245429",
        "status": "released",
    },
    {
        "title": "Gladiator II",
        "slug": "gladiator-ii-2024",
        "synopsis": "Años después de presenciar la muerte del héroe Maximus, Lucius se ve obligado a entrar en el Coliseo cuando Roma es conquistada por dos tiranos.",
        "year": 2024,
        "director": "Ridley Scott",
        "platform": "Paramount+",
        "imdb_rating": 7.1,
        "rt_score": 68,
        "content_type": "movie",
        "cast": '["Paul Mescal", "Denzel Washington", "Pedro Pascal", "Connie Nielsen"]',
        "poster_url": None,
        "imdb_id": "tt9218128",
        "status": "released",
    },
    {
        "title": "Alien: Romulus",
        "slug": "alien-romulus-2024",
        "synopsis": "Un grupo de jóvenes colonizadores del espacio se enfrentan a la forma de vida más aterradora del universo mientras exploran una estación espacial abandonada.",
        "year": 2024,
        "director": "Fede Álvarez",
        "platform": "Disney+",
        "imdb_rating": 7.3,
        "rt_score": 81,
        "content_type": "movie",
        "cast": '["Cailee Spaeny", "David Jonsson", "Archie Renaux"]',
        "poster_url": None,
        "imdb_id": "tt18412256",
        "status": "released",
    },
]

DEMO_SERIES = [
    {
        "title": "Breaking Bad",
        "slug": "breaking-bad-2008",
        "synopsis": "Un profesor de química de secundaria diagnosticado con cáncer de pulmón inoperable se convierte en fabricante de metanfetamina junto con un ex alumno.",
        "year_start": 2008,
        "year_end": 2013,
        "seasons": 5,
        "episodes": 62,
        "creator": "Vince Gilligan",
        "platform": "Netflix",
        "imdb_rating": 9.5,
        "rt_score": 96,
        "content_type": "series",
        "cast": '["Bryan Cranston", "Aaron Paul", "Anna Gunn", "Dean Norris"]',
        "status": "ended",
    },
    {
        "title": "The Last of Us",
        "slug": "the-last-of-us-2023",
        "synopsis": "Joel, un sobreviviente endurecido, es contratado para sacar de contrabando a Ellie, de 14 años, fuera de una zona de cuarentena opresiva. Un viaje que resulta ser mucho más de lo esperado.",
        "year_start": 2023,
        "seasons": 2,
        "episodes": 9,
        "creator": "Craig Mazin, Neil Druckmann",
        "platform": "Max",
        "imdb_rating": 8.8,
        "rt_score": 96,
        "content_type": "series",
        "cast": '["Pedro Pascal", "Bella Ramsey", "Gabriel Luna", "Anna Torv"]',
        "status": "ongoing",
    },
    {
        "title": "House of the Dragon",
        "slug": "house-of-the-dragon-2022",
        "synopsis": "La historia de la Casa Targaryen, que se desarrolla 200 años antes de los eventos de Juego de Tronos.",
        "year_start": 2022,
        "seasons": 2,
        "episodes": 18,
        "creator": "Ryan Condal, George R.R. Martin",
        "platform": "Max",
        "imdb_rating": 8.4,
        "rt_score": 83,
        "content_type": "series",
        "cast": '["Matt Smith", "Emma D Arcy", "Paddy Considine", "Olivia Cooke"]',
        "status": "ongoing",
    },
    {
        "title": "Chernobyl",
        "slug": "chernobyl-2019",
        "synopsis": "Dramatización del accidente nuclear de Chernobyl de 1986 y el esfuerzo de investigación y limpieza sin precedentes.",
        "year_start": 2019,
        "year_end": 2019,
        "seasons": 1,
        "episodes": 5,
        "creator": "Craig Mazin",
        "platform": "Max",
        "imdb_rating": 9.3,
        "rt_score": 96,
        "content_type": "miniseries",
        "cast": '["Jared Harris", "Stellan Skarsgård", "Emily Watson", "Paul Ritter"]',
        "status": "ended",
    },
    {
        "title": "Shōgun",
        "slug": "shogun-2024",
        "synopsis": "En el Japón del año 1600, un navegante inglés llega al país y se convierte en vasallo de un señor feudal en guerra, mientras intenta sobrevivir en una tierra extraña.",
        "year_start": 2024,
        "seasons": 1,
        "episodes": 10,
        "creator": "Rachel Kondo, Caillin Purdey",
        "platform": "Disney+",
        "imdb_rating": 8.9,
        "rt_score": 99,
        "content_type": "series",
        "cast": '["Hiroyuki Sanada", "Cosmo Jarvis", "Anna Sawai"]',
        "status": "ended",
    },
    {
        "title": "Severance",
        "slug": "severance-2022",
        "synopsis": "Mark dirige a un equipo de empleados en Lumon Industries, cuyas memorias han sido quirúrgicamente divididas entre sus vidas laborales y personales.",
        "year_start": 2022,
        "seasons": 2,
        "episodes": 19,
        "creator": "Dan Erickson",
        "platform": "Apple TV+",
        "imdb_rating": 8.7,
        "rt_score": 97,
        "content_type": "series",
        "cast": '["Adam Scott", "Patricia Arquette", "John Turturro", "Britt Lower"]',
        "status": "ongoing",
    },
    {
        "title": "Attack on Titan",
        "slug": "attack-on-titan-2013",
        "synopsis": "En un mundo donde la humanidad vive dentro de ciudades rodeadas de enormes paredes que la protegen de los Titanes, gigantescos humanoides que devoran humanos.",
        "year_start": 2013,
        "year_end": 2023,
        "seasons": 4,
        "episodes": 94,
        "creator": "Hajime Isayama",
        "platform": "Crunchyroll",
        "imdb_rating": 9.0,
        "rt_score": 95,
        "content_type": "anime",
        "cast": '["Yuki Kaji", "Marina Inoue", "Hiroshi Kamiya"]',
        "status": "ended",
    },
    {
        "title": "Frieren: Beyond Journey's End",
        "slug": "frieren-beyond-journeys-end-2023",
        "synopsis": "La maga élfica Frieren viaja por el mundo décadas después de derrotar al Rey Demonio, reflexionando sobre los seres humanos que apenas conoció.",
        "year_start": 2023,
        "seasons": 1,
        "episodes": 28,
        "creator": "Kanehito Yamada",
        "platform": "Crunchyroll",
        "imdb_rating": 8.9,
        "rt_score": 97,
        "content_type": "anime",
        "cast": '["Atsumi Tanezaki", "Yuki Tanaka", "Chiaki Kobayashi"]',
        "status": "ongoing",
    },
    {
        "title": "The Bear",
        "slug": "the-bear-2022",
        "synopsis": "Un joven chef de cocina fina vuelve a Chicago para administrar el restaurante de su familia tras el fallecimiento de su hermano.",
        "year_start": 2022,
        "seasons": 3,
        "episodes": 28,
        "creator": "Christopher Storer",
        "platform": "Disney+",
        "imdb_rating": 8.7,
        "rt_score": 98,
        "content_type": "series",
        "cast": '["Jeremy Allen White", "Ebon Moss-Bachrach", "Ayo Edebiri"]',
        "status": "ongoing",
    },
    {
        "title": "Succession",
        "slug": "succession-2018",
        "synopsis": "La familia Roy, propietaria de un conglomerado de medios multinacional, lucha por el control de la empresa mientras su patriarca considera su jubilación.",
        "year_start": 2018,
        "year_end": 2023,
        "seasons": 4,
        "episodes": 39,
        "creator": "Jesse Armstrong",
        "platform": "Max",
        "imdb_rating": 8.9,
        "rt_score": 96,
        "content_type": "series",
        "cast": '["Brian Cox", "Jeremy Strong", "Sarah Snook", "Kieran Culkin"]',
        "status": "ended",
    },
]

GENRE_MAP = {
    "oppenheimer-2023": ["drama", "historico", "thriller"],
    "dune-part-two-2024": ["ciencia-ficcion", "aventura", "accion"],
    "interstellar-2014": ["ciencia-ficcion", "drama", "aventura"],
    "el-padrino-1972": ["crimen", "drama"],
    "inception-2010": ["ciencia-ficcion", "thriller", "accion"],
    "parasite-2019": ["thriller", "drama", "crimen"],
    "the-dark-knight-2008": ["accion", "crimen", "thriller"],
    "poor-things-2023": ["drama", "romance", "comedia"],
    "your-name-2016": ["anime", "romance", "fantasia"],
    "spirited-away-2001": ["anime", "fantasia", "aventura"],
    "gladiator-ii-2024": ["accion", "historico", "aventura"],
    "alien-romulus-2024": ["ciencia-ficcion", "terror", "accion"],
    "breaking-bad-2008": ["crimen", "drama", "thriller"],
    "the-last-of-us-2023": ["drama", "terror", "ciencia-ficcion"],
    "house-of-the-dragon-2022": ["fantasia", "drama", "historico"],
    "chernobyl-2019": ["drama", "historico"],
    "shogun-2024": ["drama", "historico", "accion"],
    "severance-2022": ["ciencia-ficcion", "thriller", "drama"],
    "attack-on-titan-2013": ["anime", "accion", "fantasia"],
    "frieren-beyond-journeys-end-2023": ["anime", "fantasia", "aventura"],
    "the-bear-2022": ["drama", "comedia"],
    "succession-2018": ["drama", "comedia"],
}


async def seed():
    """Inserta todos los datos de demostración."""
    await init_db()
    logger.info("🌱 Iniciando seed de datos de demostración...")

    async with AsyncSessionLocal() as session:

        # ── Películas ────────────────────────────────────────────────────────
        movies_inserted = 0
        for m in DEMO_MOVIES:
            movie_payload = {
                **m,
                "imdb_url": f"https://www.imdb.com/title/{m['imdb_id']}/" if m.get("imdb_id") else None,
            }
            result = await session.execute(text("""
                INSERT INTO movies (
                    title, slug, synopsis, year, director, platform,
                    imdb_rating, rt_score, content_type, movie_cast,
                    poster_url, imdb_id, imdb_url, status, created_at, updated_at
                ) VALUES (
                    :title, :slug, :synopsis, :year, :director, :platform,
                    :imdb_rating, :rt_score, :content_type, CAST(:cast AS json),
                    :poster_url, :imdb_id, :imdb_url, :status, NOW(), NOW()
                )
                ON CONFLICT (slug) DO UPDATE SET
                    synopsis = COALESCE(EXCLUDED.synopsis, movies.synopsis),
                    imdb_rating = COALESCE(EXCLUDED.imdb_rating, movies.imdb_rating),
                    imdb_url = COALESCE(EXCLUDED.imdb_url, movies.imdb_url),
                    updated_at = NOW()
                RETURNING id, slug
            """), movie_payload)
            row = result.fetchone()
            if row:
                movies_inserted += 1
                # Asignar géneros
                genres = GENRE_MAP.get(row.slug, [])
                for g_slug in genres:
                    gr = await session.execute(
                        text("SELECT id FROM genres WHERE slug = :s"), {"s": g_slug}
                    )
                    genre = gr.fetchone()
                    if genre:
                        await session.execute(text("""
                            INSERT INTO movie_genres (movie_id, genre_id)
                            VALUES (:mid, :gid)
                            ON CONFLICT DO NOTHING
                        """), {"mid": row.id, "gid": genre.id})

        await session.commit()
        logger.info(f"✅ {movies_inserted} películas insertadas")

        # ── Series ───────────────────────────────────────────────────────────
        series_inserted = 0
        for s in DEMO_SERIES:
            result = await session.execute(text("""
                INSERT INTO series (
                    title, slug, synopsis, year_start, year_end, seasons, episodes,
                    creator, platform, imdb_rating, rt_score, content_type,
                    movie_cast, status, created_at, updated_at
                ) VALUES (
                    :title, :slug, :synopsis, :year_start, :year_end, :seasons, :episodes,
                    :creator, :platform, :imdb_rating, :rt_score, :content_type,
                    CAST(:cast AS json), :status, NOW(), NOW()
                )
                ON CONFLICT (slug) DO UPDATE SET
                    synopsis = COALESCE(EXCLUDED.synopsis, series.synopsis),
                    imdb_rating = COALESCE(EXCLUDED.imdb_rating, series.imdb_rating),
                    updated_at = NOW()
                RETURNING id, slug
            """), {
                **s,
                "year_end": s.get("year_end"),
            })
            row = result.fetchone()
            if row:
                series_inserted += 1
                genres = GENRE_MAP.get(row.slug, [])
                for g_slug in genres:
                    gr = await session.execute(
                        text("SELECT id FROM genres WHERE slug = :s"), {"s": g_slug}
                    )
                    genre = gr.fetchone()
                    if genre:
                        await session.execute(text("""
                            INSERT INTO series_genres (series_id, genre_id)
                            VALUES (:sid, :gid)
                            ON CONFLICT DO NOTHING
                        """), {"sid": row.id, "gid": genre.id})

        await session.commit()
        logger.info(f"✅ {series_inserted} series insertadas")

    logger.info("🎉 Seed completado. Ahora ejecuta el agente para generar embeddings:")
    logger.info("   python main.py   →  Admin  →  Generar embeddings")


if __name__ == "__main__":
    asyncio.run(seed())
