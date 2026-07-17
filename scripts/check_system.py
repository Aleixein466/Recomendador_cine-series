"""
scripts/check_system.py — Verificación pre-lanzamiento de CineAgent
Comprueba que todos los servicios y dependencias están listos.

Uso:
    python scripts/check_system.py
"""
import asyncio
import sys
import os
import subprocess

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

OK    = "  ✅"
WARN  = "  ⚠️ "
ERROR = "  ❌"
INFO  = "  ℹ️ "

def print_header():
    print()
    print("  ╔══════════════════════════════════════════╗")
    print("  ║      CineAgent — Verificación Sistema    ║")
    print("  ╚══════════════════════════════════════════╝")
    print()

def check_python():
    print("── Python ────────────────────────────────")
    v = sys.version_info
    if v >= (3, 10):
        print(f"{OK} Python {v.major}.{v.minor}.{v.micro}")
    else:
        print(f"{ERROR} Python {v.major}.{v.minor} — Se requiere 3.10+")
        return False
    return True

def check_packages():
    print("\n── Paquetes Python ───────────────────────")
    required = [
        ("fastapi", "fastapi"),
        ("uvicorn", "uvicorn"),
        ("sqlalchemy", "sqlalchemy"),
        ("pgvector", "pgvector"),
        ("httpx", "httpx"),
        ("bs4", "beautifulsoup4"),
        ("apscheduler", "apscheduler"),
        ("pydantic_settings", "pydantic-settings"),
        ("loguru", "loguru"),
        ("tenacity", "tenacity"),
        ("slugify", "python-slugify"),
        ("jinja2", "jinja2"),
        ("aiofiles", "aiofiles"),
    ]
    all_ok = True
    for module, package in required:
        try:
            __import__(module)
            print(f"{OK} {package}")
        except ImportError:
            print(f"{ERROR} {package} — ejecuta: pip install {package}")
            all_ok = False
    return all_ok

async def check_ollama():
    print("\n── Ollama ────────────────────────────────")
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            r = await client.get("http://localhost:11434/api/tags", timeout=5)
            if r.status_code == 200:
                data = r.json()
                models = [m["name"] for m in data.get("models", [])]
                print(f"{OK} Ollama corriendo en puerto 11434")
                if models:
                    print(f"{INFO} Modelos instalados: {', '.join(models)}")
                    # Verificar modelos necesarios
                    has_embed = any("nomic-embed-text" in m for m in models)
                    has_llm = any(any(x in m for x in ["llama3", "phi3", "mistral", "gemma"]) for m in models)
                    if has_embed:
                        print(f"{OK} nomic-embed-text disponible (embeddings)")
                    else:
                        print(f"{WARN} nomic-embed-text no instalado → ollama pull nomic-embed-text")
                    if has_llm:
                        print(f"{OK} Modelo LLM disponible")
                    else:
                        print(f"{WARN} Sin modelo LLM → ollama pull phi3  (recomendado para 8GB)")
                    return True
                else:
                    print(f"{WARN} Ollama OK pero sin modelos instalados")
                    print(f"{INFO} Ejecuta: ollama pull nomic-embed-text && ollama pull phi3")
                    return False
    except Exception:
        pass

    # Verificar si ollama está instalado pero no corriendo
    try:
        result = subprocess.run(["ollama", "--version"], capture_output=True, timeout=3)
        if result.returncode == 0:
            print(f"{WARN} Ollama instalado pero NO corriendo")
            print(f"{INFO} Inicia Ollama: ollama serve")
            return False
    except (subprocess.TimeoutExpired, FileNotFoundError):
        print(f"{ERROR} Ollama no encontrado")
        print(f"{INFO} Descarga desde: https://ollama.com/download")
        return False

async def check_postgres():
    print("\n── PostgreSQL + pgvector ─────────────────")
    try:
        # Cargar settings
        from config.settings import settings
        import asyncpg
        conn = await asyncpg.connect(
            host=settings.POSTGRES_HOST,
            port=settings.POSTGRES_PORT,
            database=settings.POSTGRES_DB,
            user=settings.POSTGRES_USER,
            password=settings.POSTGRES_PASSWORD,
            timeout=5,
        )
        # Verificar extensión pgvector
        result = await conn.fetchrow(
            "SELECT extname, extversion FROM pg_extension WHERE extname = 'vector'"
        )
        await conn.close()

        print(f"{OK} PostgreSQL conectado ({settings.POSTGRES_HOST}:{settings.POSTGRES_PORT})")
        if result:
            print(f"{OK} pgvector v{result['extversion']} instalado")
            return True
        else:
            print(f"{WARN} pgvector NO instalado en la DB")
            print(f"{INFO} Ejecuta: psql -U {settings.POSTGRES_USER} -d {settings.POSTGRES_DB} -c 'CREATE EXTENSION vector;'")
            return False

    except ImportError:
        print(f"{ERROR} asyncpg no instalado → pip install asyncpg")
        return False
    except Exception as e:
        print(f"{ERROR} No se puede conectar a PostgreSQL: {e}")
        print(f"{INFO} ¿Está corriendo? Inicia con: cd docker && docker-compose up -d")
        return False

def check_env():
    print("\n── Configuración (.env) ──────────────────")
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    if os.path.exists(env_path):
        print(f"{OK} Archivo .env encontrado")
    else:
        print(f"{WARN} Archivo .env no encontrado")
        print(f"{INFO} Crea uno copiando: cp .env.example .env")
        return False

    try:
        from config.settings import settings
        print(f"{OK} Configuración cargada")
        print(f"{INFO} DB: {settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}")
        print(f"{INFO} LLM: {settings.OLLAMA_LLM_MODEL} | Embed: {settings.OLLAMA_EMBED_MODEL}")
        print(f"{INFO} Puerto API: {settings.APP_PORT}")
        return True
    except Exception as e:
        print(f"{ERROR} Error en .env: {e}")
        return False

def check_docker():
    print("\n── Docker (opcional) ─────────────────────")
    try:
        result = subprocess.run(["docker", "--version"], capture_output=True, timeout=3)
        if result.returncode == 0:
            version = result.stdout.decode().strip()
            print(f"{OK} {version}")
            # Verificar si el contenedor está corriendo
            ps = subprocess.run(
                ["docker", "ps", "--filter", "name=cineagent_postgres", "--format", "{{.Status}}"],
                capture_output=True, timeout=5
            )
            status = ps.stdout.decode().strip()
            if status:
                print(f"{OK} Contenedor PostgreSQL: {status}")
            else:
                print(f"{WARN} Contenedor PostgreSQL no está corriendo")
                print(f"{INFO} Inicia: cd docker && docker-compose up -d")
        else:
            print(f"{WARN} Docker instalado pero con problemas")
    except (FileNotFoundError, subprocess.TimeoutExpired):
        print(f"{INFO} Docker no disponible (opcional si PostgreSQL está instalado directamente)")

def print_summary(results: dict):
    print("\n── Resumen ───────────────────────────────")
    all_critical_ok = results.get("python") and results.get("packages") and \
                      results.get("postgres") and results.get("env")

    if all_critical_ok and results.get("ollama"):
        print(f"{OK} Todo listo. Ejecuta: python main.py")
    elif all_critical_ok:
        print(f"{WARN} Sistema listo pero Ollama no disponible.")
        print(f"     Las funciones IA estarán desactivadas.")
        print(f"     Inicia Ollama y ejecuta: python main.py")
    else:
        print(f"{ERROR} Hay problemas que resolver antes de continuar.")
        print(f"     Revisa los errores anteriores.")

    print("\n  URLs cuando el servidor esté listo:")
    print("  → Dashboard:  http://localhost:8000")
    print("  → Chat IA:    http://localhost:8000/chat")
    print("  → Admin:      http://localhost:8000/admin")
    print("  → API Docs:   http://localhost:8000/docs")
    print()


async def main():
    print_header()
    results = {}
    results["python"]   = check_python()
    results["packages"] = check_packages()
    results["env"]      = check_env()
    check_docker()
    results["postgres"] = await check_postgres()
    results["ollama"]   = await check_ollama()
    print_summary(results)


if __name__ == "__main__":
    asyncio.run(main())
