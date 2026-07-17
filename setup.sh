#!/bin/bash
# ============================================================
#  CineAgent - Script de Instalación Linux/Mac
# ============================================================
set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo ""
echo "  ██████╗██╗███╗   ██╗███████╗ █████╗  ██████╗ ███████╗███╗   ██╗████████╗"
echo " ██╔════╝██║████╗  ██║██╔════╝██╔══██╗██╔════╝ ██╔════╝████╗  ██║╚══██╔══╝"
echo " ██║     ██║██╔██╗ ██║█████╗  ███████║██║  ███╗█████╗  ██╔██╗ ██║   ██║   "
echo " ╚██████╗██║██║ ╚████║███████╗██║  ██║╚██████╔╝███████╗██║ ╚████║   ██║   "
echo "  ╚═════╝╚═╝╚═╝  ╚═══╝╚══════╝╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝  "
echo ""
echo "  Agente IA autónomo de Cine & Series"
echo "  ============================================"
echo ""

ok()   { echo -e "  ${GREEN}✓${NC} $1"; }
warn() { echo -e "  ${YELLOW}⚠${NC}  $1"; }
err()  { echo -e "  ${RED}✗${NC} $1"; }
step() { echo -e "\n  ${YELLOW}[$1]${NC} $2..."; }

# Verificar Python 3.10+
step "1/6" "Verificando Python"
if command -v python3 &>/dev/null; then
    PY=$(python3 -c "import sys; print(sys.version_info >= (3,10))")
    if [ "$PY" = "True" ]; then ok "Python 3.10+ disponible"
    else err "Se requiere Python 3.10+. Actualiza Python."; exit 1; fi
else err "Python3 no encontrado"; exit 1; fi

# Verificar Ollama
step "2/6" "Verificando Ollama"
if command -v ollama &>/dev/null; then
    ok "Ollama encontrado"
else
    warn "Ollama no encontrado."
    echo "         Instala desde: https://ollama.com/download"
    echo "         curl -fsSL https://ollama.com/install.sh | sh"
fi

# Verificar Docker
step "3/6" "Verificando Docker"
if command -v docker &>/dev/null; then
    ok "Docker disponible"
    echo ""
    echo "  Iniciando PostgreSQL+pgvector con Docker..."
    cd docker && docker-compose up -d postgres && cd ..
    ok "PostgreSQL iniciado"
    echo "  Esperando que PostgreSQL arranque..."
    sleep 6
else
    warn "Docker no disponible. Necesitas PostgreSQL con pgvector instalado manualmente."
fi

# Crear entorno virtual
step "4/6" "Creando entorno virtual"
python3 -m venv venv
source venv/bin/activate
ok "Entorno virtual activado"

# Instalar dependencias
step "5/6" "Instalando dependencias Python"
pip install --upgrade pip -q
pip install -r requirements.txt -q
ok "Dependencias instaladas"

# Copiar .env
if [ ! -f .env ]; then
    cp .env.example .env 2>/dev/null || true
    ok ".env creado desde plantilla"
fi

# Inicializar DB
step "6/6" "Inicializando base de datos"
python3 -c "
import asyncio
import sys
sys.path.insert(0, '.')
from backend.database.connection import init_db
asyncio.run(init_db())
print('DB OK')
" && ok "Base de datos lista" || warn "Error inicializando DB. Verifica PostgreSQL."

echo ""
echo "  ============================================================"
echo -e "  ${GREEN}INSTALACIÓN COMPLETADA${NC}"
echo "  ============================================================"
echo ""
echo "  PRÓXIMOS PASOS:"
echo ""
echo "  1. Descargar modelos Ollama:"
echo "     ollama pull nomic-embed-text   # embeddings (ligero, recomendado)"
echo "     ollama pull llama3             # chat IA (más lento)"
echo "     ollama pull phi3               # alternativa para PC con poca RAM"
echo ""
echo "  2. Activar entorno virtual:"
echo "     source venv/bin/activate"
echo ""
echo "  3. Iniciar CineAgent:"
echo "     python main.py"
echo ""
echo "  4. Abrir navegador en:"
echo "     http://localhost:8000"
echo ""
echo "  ============================================================"
