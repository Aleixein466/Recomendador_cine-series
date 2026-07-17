"""
scripts/cli.py — Herramienta de línea de comandos para CineAgent
Permite gestionar el agente sin abrir el navegador.

Uso:
    python scripts/cli.py status
    python scripts/cli.py run-cycle
    python scripts/cli.py embed
    python scripts/cli.py seed
    python scripts/cli.py stats
    python scripts/cli.py search "interstellar ciencia ficción"
    python scripts/cli.py chat
"""
import asyncio
import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def cmd_status():
    """Muestra estado del sistema."""
    from backend.services.ollama_service import ollama_service
    from backend.database.connection import init_db, AsyncSessionLocal
    from sqlalchemy import text

    print("\n── CineAgent Status ──────────────────────")

    # Ollama
    available = await ollama_service.is_available()
    print(f"  Ollama:      {'✅ OK' if available else '❌ No disponible'}")
    if available:
        models = await ollama_service.list_models()
        print(f"  Modelos:     {', '.join(models[:4]) if models else 'ninguno'}")

    # DB
    try:
        await init_db()
        async with AsyncSessionLocal() as session:
            movies = (await session.execute(text("SELECT COUNT(*) FROM movies"))).scalar()
            series = (await session.execute(text("SELECT COUNT(*) FROM series"))).scalar()
            emb_m = (await session.execute(text("SELECT COUNT(*) FROM movies WHERE embedding IS NOT NULL"))).scalar()
            emb_s = (await session.execute(text("SELECT COUNT(*) FROM series WHERE embedding IS NOT NULL"))).scalar()
            recs = (await session.execute(text("SELECT COUNT(*) FROM recommendations"))).scalar()
        print(f"  PostgreSQL:  ✅ Conectado")
        print(f"  Películas:   {movies} ({emb_m} con embedding)")
        print(f"  Series:      {series} ({emb_s} con embedding)")
        print(f"  Recomend.:   {recs} calculadas")
    except Exception as e:
        print(f"  PostgreSQL:  ❌ Error: {e}")

    print("─────────────────────────────────────────\n")


async def cmd_run_cycle():
    """Ejecuta un ciclo completo del agente."""
    await _init()
    from backend.agents.hermes_agent import hermes_agent
    print("\n🚀 Ejecutando ciclo del Agente Hermes...")
    result = await hermes_agent.run_cycle()
    print(f"✅ Ciclo completado en {result.get('duration_seconds', '?')}s")
    print(f"   Herramientas: {result.get('tools_executed', 0)} ejecutadas, "
          f"{result.get('tools_successful', 0)} exitosas\n")


async def cmd_embed():
    """Genera embeddings para contenido pendiente."""
    await _init()
    from backend.services.embedding_service import embedding_service
    print("\n📐 Generando embeddings...")
    count = await embedding_service.generate_pending_embeddings(batch_size=10)
    print(f"✅ {count} embeddings generados\n")


async def cmd_analyze():
    """Analiza contenido pendiente con el LLM."""
    await _init()
    from backend.services.embedding_service import embedding_service
    print("\n🤖 Analizando contenido con LLM...")
    count = await embedding_service.analyze_pending_content(batch_size=5)
    print(f"✅ {count} items analizados\n")


async def cmd_recommendations():
    """Recalcula todas las recomendaciones."""
    await _init()
    from backend.services.recommendation_service import recommendation_service
    print("\n🎯 Calculando recomendaciones...")
    count = await recommendation_service.compute_all()
    print(f"✅ {count} recomendaciones calculadas\n")


async def cmd_seed():
    """Inserta datos de demostración."""
    print("\n🌱 Insertando datos de demostración...")
    from scripts.seed_demo_data import seed
    await seed()


async def cmd_stats():
    """Muestra estadísticas detalladas."""
    await _init()
    from backend.database.connection import AsyncSessionLocal
    from sqlalchemy import text

    async with AsyncSessionLocal() as session:
        # Top películas
        movies = await session.execute(text("""
            SELECT title, year, imdb_rating, platform
            FROM movies ORDER BY imdb_rating DESC NULLS LAST LIMIT 5
        """))
        # Top series
        series = await session.execute(text("""
            SELECT title, year_start, imdb_rating, platform
            FROM series ORDER BY imdb_rating DESC NULLS LAST LIMIT 5
        """))
        # Géneros
        genres = await session.execute(text("""
            SELECT g.name, COUNT(*) as c
            FROM genres g
            LEFT JOIN movie_genres mg ON mg.genre_id = g.id
            GROUP BY g.name ORDER BY c DESC LIMIT 8
        """))

    print("\n── Top Películas ─────────────────────────")
    for m in movies.fetchall():
        print(f"  ★{m.imdb_rating or '?':4}  {m.title} ({m.year}) — {m.platform or 'N/A'}")

    print("\n── Top Series ────────────────────────────")
    for s in series.fetchall():
        print(f"  ★{s.imdb_rating or '?':4}  {s.title} ({s.year_start}) — {s.platform or 'N/A'}")

    print("\n── Géneros ───────────────────────────────")
    for g in genres.fetchall():
        bar = "█" * min(g.c, 20)
        print(f"  {g.name:20} {bar} {g.c}")
    print()


async def cmd_search(query: str):
    """Búsqueda semántica desde terminal."""
    await _init()
    from backend.services.embedding_service import embedding_service
    from backend.services.ollama_service import ollama_service

    if not await ollama_service.is_available():
        print("❌ Ollama no disponible. Prueba con búsqueda de texto.")
        # Fallback búsqueda texto
        from backend.database.connection import AsyncSessionLocal
        from sqlalchemy import text
        async with AsyncSessionLocal() as session:
            r = await session.execute(text("""
                SELECT title, year, imdb_rating, 'movie' as type
                FROM movies WHERE title ILIKE :q LIMIT 5
                UNION ALL
                SELECT title, year_start, imdb_rating, 'series' as type
                FROM series WHERE title ILIKE :q LIMIT 5
            """), {"q": f"%{query}%"})
            results = r.fetchall()
        for item in results:
            print(f"  [{item.type}] {item.title} ({item.year}) ★{item.imdb_rating or '?'}")
        return

    print(f"\n🔍 Búsqueda semántica: '{query}'")
    results = await embedding_service.semantic_search(query, limit=8)
    if not results:
        print("  Sin resultados. ¿Hay embeddings generados? Ejecuta: python scripts/cli.py embed\n")
        return
    for r in results:
        score = r.get("score", 0)
        print(f"  {score:.0%} [{r.get('item_type','?')}] {r['title']} ({r.get('year','?')}) ★{r.get('imdb_rating','?')}")
    print()


async def cmd_chat():
    """Chat interactivo desde terminal."""
    await _init()
    from backend.agents.hermes_agent import hermes_agent
    from backend.services.ollama_service import ollama_service

    if not await ollama_service.is_available():
        print("❌ Ollama no disponible. Asegúrate de que Ollama esté corriendo.")
        return

    print("\n💬 CineAgent Chat (escribe 'salir' para terminar)")
    print("─" * 45)
    session_id = "cli_session"
    while True:
        try:
            question = input("\n  Tú: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Hasta luego.")
            break
        if not question or question.lower() in ("salir", "exit", "quit"):
            print("👋 Hasta luego.")
            break
        print("  CineAgent: ", end="", flush=True)
        answer = await hermes_agent.answer_query(question, session_id)
        print(answer)
    print()


async def _init():
    """Inicializa DB antes de cada comando."""
    from backend.database.connection import init_db
    await init_db()


def main():
    parser = argparse.ArgumentParser(
        description="CineAgent CLI — Gestión desde terminal",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Comandos disponibles:
  status        Estado de Ollama, PostgreSQL y estadísticas
  run-cycle     Ciclo completo: scraping + análisis + embeddings
  embed         Genera embeddings para contenido sin vectorizar
  analyze       Analiza contenido con LLM (resúmenes, géneros)
  recommend     Recalcula recomendaciones por similitud vectorial
  seed          Inserta 22 películas/series de demostración
  stats         Estadísticas detalladas del catálogo
  search QUERY  Búsqueda semántica desde terminal
  chat          Chat interactivo con el agente IA
        """
    )
    parser.add_argument("command", help="Comando a ejecutar")
    parser.add_argument("args", nargs="*", help="Argumentos opcionales")
    args = parser.parse_args()

    cmd = args.command.lower()

    dispatch = {
        "status": cmd_status,
        "run-cycle": cmd_run_cycle,
        "embed": cmd_embed,
        "analyze": cmd_analyze,
        "recommend": cmd_recommendations,
        "seed": cmd_seed,
        "stats": cmd_stats,
        "chat": cmd_chat,
    }

    if cmd == "search":
        if not args.args:
            print("❌ Uso: python scripts/cli.py search 'tu consulta'")
            sys.exit(1)
        asyncio.run(cmd_search(" ".join(args.args)))
    elif cmd in dispatch:
        asyncio.run(dispatch[cmd]())
    else:
        parser.print_help()
        print(f"\n❌ Comando desconocido: '{cmd}'")
        sys.exit(1)


if __name__ == "__main__":
    main()
