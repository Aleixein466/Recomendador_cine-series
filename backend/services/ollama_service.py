"""
services/ollama_service.py - Servicio de IA local con Ollama
"""
import httpx
import json
from typing import Optional, List
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential
from config.settings import settings


class OllamaService:
    """Cliente para interactuar con Ollama (LLM + Embeddings)."""

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.llm_model = settings.OLLAMA_LLM_MODEL
        self.embed_model = settings.OLLAMA_EMBED_MODEL
        self.timeout = httpx.Timeout(120.0)

    async def is_available(self) -> bool:
        """Verifica que Ollama esté corriendo."""
        try:
            async with httpx.AsyncClient() as client:
                r = await client.get(f"{self.base_url}/api/tags", timeout=5)
                return r.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> List[str]:
        """Lista modelos disponibles en Ollama."""
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{self.base_url}/api/tags")
            data = r.json()
            return [m["name"] for m in data.get("models", [])]

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
    async def generate(self, prompt: str, system: str = "", temperature: float = 0.3) -> str:
        """Genera texto con el LLM local."""
        payload = {
            "model": self.llm_model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_ctx": 2048,        # Contexto limitado para i5 sin GPU
                "num_predict": 512,     # Respuestas concisas
            }
        }
        if system:
            payload["system"] = system

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(f"{self.base_url}/api/generate", json=payload)
            r.raise_for_status()
            return r.json()["response"].strip()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
    async def embed(self, text: str) -> List[float]:
        """Genera embedding vectorial para un texto."""
        # Truncar texto para eficiencia en CPU
        text = text[:1000]
        payload = {
            "model": self.embed_model,
            "prompt": text,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(f"{self.base_url}/api/embeddings", json=payload)
            r.raise_for_status()
            return r.json()["embedding"]

    # ─── Prompts especializados ───────────────────────────────────────────────

    async def summarize_movie(self, title: str, synopsis: str, year: int, director: str) -> str:
        """Genera resumen inteligente de película."""
        system = (
            "Eres un crítico de cine experto. Responde siempre en español. "
            "Sé conciso, analítico y entretenido."
        )
        prompt = (
            f"Título: {title} ({year})\n"
            f"Director: {director}\n"
            f"Sinopsis: {synopsis}\n\n"
            "Escribe un resumen analítico de 3-4 oraciones destacando: "
            "propuesta visual, temática principal y por qué vale la pena verla."
        )
        return await self.generate(prompt, system, temperature=0.4)

    async def summarize_series(self, title: str, synopsis: str, seasons: int, platform: str) -> str:
        """Genera resumen inteligente de serie."""
        system = (
            "Eres un experto en series de televisión y streaming. "
            "Responde siempre en español, de forma concisa y atractiva."
        )
        prompt = (
            f"Serie: {title}\n"
            f"Temporadas: {seasons} | Plataforma: {platform}\n"
            f"Sinopsis: {synopsis}\n\n"
            "Escribe un resumen de 3-4 oraciones sobre la propuesta de la serie, "
            "su tono y por qué engancha al espectador."
        )
        return await self.generate(prompt, system, temperature=0.4)

    async def classify_genre(self, title: str, synopsis: str) -> List[str]:
        """Clasifica el contenido por géneros usando el LLM."""
        system = "Eres un clasificador de géneros cinematográficos. Responde SOLO con JSON."
        prompt = (
            f"Título: {title}\nSinopsis: {synopsis}\n\n"
            "Clasifica en géneros de esta lista: "
            "[accion, drama, comedia, terror, ciencia-ficcion, fantasia, thriller, "
            "romance, anime, documental, aventura, crimen, misterio, historico, familiar]\n"
            "Responde SOLO con JSON: {\"genres\": [\"genero1\", \"genero2\"]}"
        )
        response = await self.generate(prompt, system, temperature=0.1)
        try:
            # Extraer JSON de la respuesta
            start = response.find("{")
            end = response.rfind("}") + 1
            data = json.loads(response[start:end])
            return data.get("genres", [])
        except Exception:
            return []

    async def chat_answer(self, question: str, context: str, history: List[dict]) -> str:
        """Responde preguntas sobre cine usando contexto de la DB."""
        system = (
            "Eres CineAgent, un asistente experto en cine y series. "
            "Usas el contexto proporcionado para dar recomendaciones precisas. "
            "Responde siempre en español de forma amigable y detallada."
        )
        # Construir historial
        history_text = ""
        for msg in history[-6:]:  # Últimos 6 mensajes
            role = "Usuario" if msg["role"] == "user" else "CineAgent"
            history_text += f"{role}: {msg['content']}\n"

        prompt = (
            f"CONTEXTO DE LA BASE DE DATOS:\n{context}\n\n"
            f"HISTORIAL DE CONVERSACIÓN:\n{history_text}\n"
            f"Usuario: {question}\n\n"
            "Responde basándote en el contexto. Si no hay suficiente información, "
            "dilo honestamente y ofrece lo que sí tienes."
        )
        return await self.generate(prompt, system, temperature=0.5)

    async def detect_trends(self, raw_data: str) -> dict:
        """Analiza datos scrapeados para detectar tendencias."""
        system = "Eres un analista de tendencias en entretenimiento. Responde en JSON."
        prompt = (
            f"Analiza estos datos de tendencias:\n{raw_data[:2000]}\n\n"
            "Identifica las 5 principales tendencias. Responde SOLO con JSON:\n"
            '{"trends": [{"title": "...", "type": "movie/series", "reason": "..."}]}'
        )
        response = await self.generate(prompt, system, temperature=0.2)
        try:
            start = response.find("{")
            end = response.rfind("}") + 1
            return json.loads(response[start:end])
        except Exception:
            return {"trends": []}


# Singleton
ollama_service = OllamaService()
