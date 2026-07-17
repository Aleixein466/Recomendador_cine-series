"""
database/models.py - Modelos SQLAlchemy + pgvector
"""
from datetime import datetime
from typing import List, Optional
from sqlalchemy import (
    Column, Integer, String, Text, Float, DateTime,
    Boolean, ForeignKey, JSON, UniqueConstraint, Index
)
from sqlalchemy.orm import DeclarativeBase, relationship
from pgvector.sqlalchemy import Vector
from config.settings import settings


class Base(DeclarativeBase):
    pass


class Genre(Base):
    __tablename__ = "genres"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    movies = relationship("Movie", secondary="movie_genres", back_populates="genres")
    series = relationship("Series", secondary="series_genres", back_populates="genres")


class Person(Base):
    """Actores, directores, etc."""
    __tablename__ = "persons"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    slug = Column(String(200), unique=True, nullable=False)
    role = Column(String(50))  # actor, director, writer
    bio = Column(Text)
    imdb_id = Column(String(20))
    created_at = Column(DateTime, default=datetime.utcnow)


class Movie(Base):
    __tablename__ = "movies"

    id = Column(Integer, primary_key=True)
    title = Column(String(500), nullable=False)
    original_title = Column(String(500))
    slug = Column(String(500), unique=True, nullable=False)
    synopsis = Column(Text)
    ai_summary = Column(Text)           # Resumen generado por LLM
    ai_analysis = Column(Text)          # Análisis detallado
    year = Column(Integer)
    duration_min = Column(Integer)
    director = Column(String(300))
    cast = Column("movie_cast", JSON)   # Lista de actores
    platform = Column(String(100))      # Netflix, HBO, etc.
    imdb_rating = Column(Float)
    rt_score = Column(Integer)          # Rotten Tomatoes %
    metacritic_score = Column(Integer)
    imdb_id = Column(String(20), unique=True)
    imdb_url = Column(String(500))
    trailer_url = Column(String(500))
    poster_url = Column(String(500))
    country = Column(String(100))
    language = Column(String(50))
    content_type = Column(String(20), default="movie")  # movie, anime, documentary
    status = Column(String(50), default="released")     # released, upcoming
    release_date = Column(DateTime)
    embedding = Column(Vector(768))     # pgvector - nomic-embed-text
    embedding_text = Column(Text)       # Texto usado para generar embedding
    is_processed = Column(Boolean, default=False)  # ¿Ya tiene embedding?
    source_url = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    genres = relationship("Genre", secondary="movie_genres", back_populates="movies")

    __table_args__ = (
        Index("idx_movies_year", "year"),
        Index("idx_movies_platform", "platform"),
        Index("idx_movies_content_type", "content_type"),
    )


class Series(Base):
    __tablename__ = "series"

    id = Column(Integer, primary_key=True)
    title = Column(String(500), nullable=False)
    original_title = Column(String(500))
    slug = Column(String(500), unique=True, nullable=False)
    synopsis = Column(Text)
    ai_summary = Column(Text)
    ai_analysis = Column(Text)
    year_start = Column(Integer)
    year_end = Column(Integer)
    seasons = Column(Integer)
    episodes = Column(Integer)
    creator = Column(String(300))
    cast = Column("movie_cast", JSON)
    platform = Column(String(100))
    imdb_rating = Column(Float)
    rt_score = Column(Integer)
    imdb_id = Column(String(20), unique=True)
    imdb_url = Column(String(500))
    trailer_url = Column(String(500))
    poster_url = Column(String(500))
    country = Column(String(100))
    language = Column(String(50))
    content_type = Column(String(20), default="series")  # series, anime, miniseries
    status = Column(String(50), default="ongoing")       # ongoing, ended, upcoming
    embedding = Column(Vector(768))
    embedding_text = Column(Text)
    is_processed = Column(Boolean, default=False)
    source_url = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    genres = relationship("Genre", secondary="series_genres", back_populates="series")


# Tablas de relación
class MovieGenre(Base):
    __tablename__ = "movie_genres"
    movie_id = Column(Integer, ForeignKey("movies.id", ondelete="CASCADE"), primary_key=True)
    genre_id = Column(Integer, ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True)


class SeriesGenre(Base):
    __tablename__ = "series_genres"
    series_id = Column(Integer, ForeignKey("series.id", ondelete="CASCADE"), primary_key=True)
    genre_id = Column(Integer, ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True)


class Recommendation(Base):
    """Recomendaciones calculadas por similitud vectorial"""
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True)
    source_id = Column(Integer, nullable=False)
    source_type = Column(String(20))    # movie / series
    target_id = Column(Integer, nullable=False)
    target_type = Column(String(20))
    similarity_score = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("source_id", "source_type", "target_id", "target_type"),
    )


class ChatHistory(Base):
    """Historial del chat IA"""
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True)
    session_id = Column(String(100), nullable=False)
    role = Column(String(20))           # user / assistant
    content = Column(Text, nullable=False)
    context_ids = Column(JSON)          # IDs de películas/series usadas como contexto
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (Index("idx_chat_session", "session_id"),)


class ScraperLog(Base):
    """Logs de scraping para monitoreo"""
    __tablename__ = "scraper_logs"

    id = Column(Integer, primary_key=True)
    source = Column(String(100))        # imdb, rt, etc.
    status = Column(String(20))         # success, error, skipped
    items_found = Column(Integer, default=0)
    items_new = Column(Integer, default=0)
    items_updated = Column(Integer, default=0)
    error_message = Column(Text)
    duration_seconds = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)


class Trend(Base):
    """Tendencias detectadas"""
    __tablename__ = "trends"

    id = Column(Integer, primary_key=True)
    title = Column(String(500), nullable=False)
    content_type = Column(String(20))   # movie / series / anime
    platform = Column(String(100))
    rank = Column(Integer)
    trend_date = Column(DateTime, default=datetime.utcnow)
    source = Column(String(100))
    url = Column(String(500))
    trend_metadata = Column("metadata", JSON)
