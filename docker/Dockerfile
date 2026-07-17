# Dockerfile para CineAgent (opcional)
# Uso: docker build -t cineagent . && docker run -p 8000:8000 cineagent
#
# NOTA: Para desarrollo local NO se recomienda usar Docker para la app Python,
# solo para PostgreSQL. Ollama DEBE correr en el host (no en Docker) para
# acceder a la GPU/CPU del sistema correctamente.

FROM python:3.11-slim

# Metadatos
LABEL maintainer="CineAgent"
LABEL description="Agente IA autónomo de Cine y Series"

# Variables de entorno
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# Dependencias del sistema
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Instalar dependencias Python
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copiar código fuente
COPY . .

# Crear directorio de logs
RUN mkdir -p logs

# Exponer puerto
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8000/api/stats || exit 1

# Comando de inicio
CMD ["python", "main.py"]
