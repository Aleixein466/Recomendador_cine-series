@echo off
REM ============================================================
REM  CineAgent - Script de Instalación para Windows
REM  Ejecutar como Administrador
REM ============================================================

echo.
echo  ██████╗██╗███╗   ██╗███████╗ █████╗  ██████╗ ███████╗███╗   ██╗████████╗
echo ██╔════╝██║████╗  ██║██╔════╝██╔══██╗██╔════╝ ██╔════╝████╗  ██║╚══██╔══╝
echo ██║     ██║██╔██╗ ██║█████╗  ███████║██║  ███╗█████╗  ██╔██╗ ██║   ██║
echo ██║     ██║██║╚██╗██║██╔══╝  ██╔══██║██║   ██║██╔══╝  ██║╚██╗██║   ██║
echo ╚██████╗██║██║ ╚████║███████╗██║  ██║╚██████╔╝███████╗██║ ╚████║   ██║
echo  ╚═════╝╚═╝╚═╝  ╚═══╝╚══════╝╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝
echo.
echo  Agente IA autonomo de Cine y Series
echo  ============================================
echo.

REM Verificar Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python no encontrado. Instala Python 3.10+ desde python.org
    pause
    exit /b 1
)
echo [OK] Python encontrado

REM Verificar Docker (para PostgreSQL)
docker --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [AVISO] Docker no encontrado.
    echo         Opcion 1: Instala Docker Desktop desde docker.com
    echo         Opcion 2: Instala PostgreSQL directamente desde postgresql.org
    echo         y habilita la extension pgvector manualmente.
    echo.
) else (
    echo [OK] Docker encontrado
)

REM Verificar Ollama
ollama --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [AVISO] Ollama no encontrado.
    echo         Descarga desde: https://ollama.com/download
    echo         Despues ejecuta: ollama pull llama3
    echo                          ollama pull nomic-embed-text
    echo.
) else (
    echo [OK] Ollama encontrado
)

REM Crear entorno virtual
echo.
echo [1/5] Creando entorno virtual Python...
python -m venv venv
call venv\Scripts\activate.bat

REM Instalar dependencias
echo [2/5] Instalando dependencias...
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo [OK] Dependencias instaladas

REM Configurar .env
echo [3/5] Configurando variables de entorno...
if not exist .env (
    copy .env.example .env >nul 2>&1
    echo [OK] Archivo .env creado. Edita las credenciales si es necesario.
) else (
    echo [OK] .env ya existe
)

REM Iniciar PostgreSQL con Docker
echo [4/5] Iniciando PostgreSQL con Docker...
docker --version >nul 2>&1
if %errorlevel% equ 0 (
    cd docker
    docker-compose up -d postgres
    cd ..
    echo [OK] PostgreSQL iniciado
    echo Esperando 5 segundos para que arranque...
    timeout /t 5 /nobreak >nul
) else (
    echo [SKIP] Docker no disponible - asegurate de tener PostgreSQL corriendo manualmente
)

REM Inicializar base de datos
echo [5/5] Inicializando base de datos...
python -c "import asyncio; from backend.database.connection import init_db; asyncio.run(init_db())"
if %errorlevel% equ 0 (
    echo [OK] Base de datos inicializada con tablas y generos
) else (
    echo [ERROR] No se pudo inicializar la DB. Verifica que PostgreSQL este corriendo.
)

echo.
echo ============================================================
echo  INSTALACION COMPLETADA
echo ============================================================
echo.
echo  PROXIMOS PASOS:
echo.
echo  1. Descargar modelos Ollama (si no lo hiciste):
echo     ollama pull nomic-embed-text   (embeddings - rapido)
echo     ollama pull llama3             (chat IA - mas lento)
echo.
echo  2. Iniciar el servidor:
echo     python main.py
echo.
echo  3. Abrir en el navegador:
echo     http://localhost:8000
echo.
echo  4. Panel de administracion:
echo     http://localhost:8000/admin
echo.
echo  5. Chat IA:
echo     http://localhost:8000/chat
echo.
echo ============================================================
pause
