"""
database/connection.py - Conexión asíncrona a PostgreSQL
"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import text
from loguru import logger
from config.settings import settings
from backend.database.models import Base


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db():
    """Dependencia FastAPI para obtener sesión DB."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """Inicializa la base de datos: instala pgvector y crea tablas."""
    async with engine.begin() as conn:
        # Habilitar extensión pgvector
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        logger.info("✅ Extensión pgvector habilitada")

        # Crear tablas
        await conn.run_sync(Base.metadata.create_all)
        logger.info("✅ Tablas creadas correctamente")

        # Crear índices IVFFlat para búsqueda vectorial eficiente
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_movies_embedding
            ON movies USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 50);
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_series_embedding
            ON series USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 50);
        """))
        logger.info("✅ Índices vectoriales creados")

    await seed_genres()


async def seed_genres():
    """Inserta géneros base si no existen."""
    genres = [
        ("Acción", "accion"), ("Drama", "drama"), ("Comedia", "comedia"),
        ("Terror", "terror"), ("Ciencia Ficción", "ciencia-ficcion"),
        ("Fantasía", "fantasia"), ("Thriller", "thriller"),
        ("Romance", "romance"), ("Animación", "animacion"),
        ("Anime", "anime"), ("Documental", "documental"),
        ("Aventura", "aventura"), ("Crimen", "crimen"),
        ("Misterio", "misterio"), ("Suspenso", "suspenso"),
        ("Histórico", "historico"), ("Bélico", "belico"),
        ("Musical", "musical"), ("Deportes", "deportes"),
        ("Familiar", "familiar"),
    ]
    async with AsyncSessionLocal() as session:
        for name, slug in genres:
            await session.execute(text("""
                INSERT INTO genres (name, slug)
                VALUES (:name, :slug)
                ON CONFLICT (slug) DO NOTHING;
            """), {"name": name, "slug": slug})
        await session.commit()
    logger.info("✅ Géneros base insertados")
