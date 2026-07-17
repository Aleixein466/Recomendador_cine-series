# CineAgent - Recomendador de cine y series con IA local

CineAgent es una aplicacion local hecha con FastAPI, PostgreSQL + pgvector y Ollama. Recolecta contenido de cine y series, genera embeddings, calcula recomendaciones y expone una interfaz web con dashboard, chat y panel administrativo.

## Que incluye

- API REST con FastAPI.
- Dashboard web en `http://localhost:8000`.
- Chat local con IA en `http://localhost:8000/chat`.
- Panel admin en `http://localhost:8000/admin`.
- Busqueda semantica y recomendaciones con `pgvector`.
- Integracion con modelos locales de Ollama.
- Scripts para validacion, seed de datos y operaciones por CLI.

## Stack

- Python 3.10 o superior
- FastAPI + Uvicorn
- PostgreSQL 16 con extension `pgvector`
- Ollama
- Docker Desktop opcional para levantar Postgres

## Requisitos previos

Instala esto antes de correr el proyecto:

1. Python 3.10+
2. `pip`
3. Docker Desktop
   Si no quieres usar Docker, puedes usar PostgreSQL 16 instalado localmente, pero debes crear la base y habilitar `pgvector`.
4. Ollama
   Descarga: `https://ollama.com/download`

## Instalacion

### 1. Clonar el repositorio

```bash
git clone https://github.com/Aleixein466/Recomendador_cine-series.git
cd Recomendador_cine-series
```

### 2. Crear y activar entorno virtual

Windows PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Windows CMD:

```bat
python -m venv venv
venv\Scripts\activate.bat
```

Linux / macOS:

```bash
python -m venv venv
source venv/bin/activate
```

### 3. Instalar dependencias Python

```bash
pip install -r requirements.txt
```

### 4. Configurar variables de entorno

```bash
cp .env.example .env
```

En Windows PowerShell, si `cp` no funciona:

```powershell
Copy-Item .env.example .env
```

La configuracion por defecto ya apunta a:

- Base de datos `cineagent`
- Usuario `postgres`
- Password `cineagent123`
- App en puerto `8000`
- Ollama en `http://localhost:11434`

### 5. Levantar PostgreSQL

Opcion recomendada con Docker:

```bash
cd docker
docker compose up -d postgres
cd ..
```

Si tu instalacion usa el binario viejo de Docker Compose:

```bash
cd docker
docker-compose up -d postgres
cd ..
```

### 6. Instalar modelos de Ollama

Modelo obligatorio para embeddings:

```bash
ollama pull nomic-embed-text
```

Modelo recomendado para chat:

```bash
ollama pull phi3
```

Tambien puedes usar:

```bash
ollama pull llama3
```

Si cambias el modelo, actualiza `OLLAMA_LLM_MODEL` en `.env`.

## Verificacion previa

Antes de iniciar el servidor puedes validar el entorno:

```bash
python scripts/check_system.py
```

Ese script revisa:

- version de Python
- dependencias instaladas
- archivo `.env`
- conexion a PostgreSQL
- disponibilidad de Ollama

## Ejecutar el proyecto

```bash
python main.py
```

Cuando levante, abre:

- Dashboard: `http://localhost:8000`
- Chat: `http://localhost:8000/chat`
- Admin: `http://localhost:8000/admin`
- Docs API: `http://localhost:8000/docs`

## Comandos utiles

Estado general:

```bash
python scripts/cli.py status
```

Insertar datos demo:

```bash
python scripts/cli.py seed
```

Ejecutar un ciclo del agente:

```bash
python scripts/cli.py run-cycle
```

Generar embeddings pendientes:

```bash
python scripts/cli.py embed
```

Recalcular recomendaciones:

```bash
python scripts/cli.py recommend
```

Busqueda semantica desde terminal:

```bash
python scripts/cli.py search "peliculas como interstellar"
```

Chat en consola:

```bash
python scripts/cli.py chat
```

## Estructura principal

```text
.
|-- backend/
|   |-- agents/
|   |-- api/
|   |-- database/
|   |-- scrapers/
|   `-- services/
|-- config/
|-- docker/
|-- frontend/
|   |-- static/
|   `-- templates/
|-- logs/
|-- scripts/
|-- main.py
|-- requirements.txt
`-- .env.example
```

## Solucion de problemas

### Ollama no responde

Verifica que este corriendo:

```bash
ollama list
```

Si no esta activo, inicia el servicio de Ollama y vuelve a probar.

### PostgreSQL no conecta

Si usas Docker:

```bash
docker ps
```

Debes ver el contenedor `cineagent_postgres` arriba.

### El dashboard abre pero no hay contenido

Prueba alguna de estas opciones:

```bash
python scripts/cli.py seed
```

o ejecuta un ciclo completo:

```bash
python scripts/cli.py run-cycle
```

### La busqueda semantica no devuelve resultados

Normalmente significa que faltan embeddings:

```bash
python scripts/cli.py embed
```

Y confirma que exista el modelo:

```bash
ollama list
```

## Notas

- `.env` no debe subirse al repositorio.
- `venv/` tampoco debe versionarse.
- El proyecto esta pensado para correr localmente.
- Si solo quieres probar la interfaz y la API, puedes usar `seed` antes de depender del scraping completo.
