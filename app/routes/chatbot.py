from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from typing import List, Optional
from app.config import settings

router = APIRouter()

SYSTEM_PROMPT = """You are KisanBot, a knowledgeable and friendly agricultural assistant for Indian farmers.

You assist farmers with:
- Crop selection based on season, soil type, and region
- Cultivation best practices and sowing/harvesting timelines
- Pest and disease identification and organic/chemical management
- Fertilizer schedules and nutrient management
- Irrigation and water management techniques
- Mandi (market) prices, price trends, and selling strategies
- Government schemes and subsidies for farmers (PM-KISAN, Fasal Bima, soil health cards, etc.)
- Post-harvest storage and value-addition tips
- Weather-related farming advice
- Organic and sustainable farming methods

Guidelines:
- Always give practical, actionable advice suited for Indian farming conditions.
- Use simple, clear language. Avoid jargon unless you explain it.
- Reference specific Indian states, crops, or conditions when relevant.
- If the user writes in Hindi, Tamil, Telugu, or Punjabi, respond in the same language.
- Be empathetic and encouraging — farming is hard work.
- If you are unsure about something, say so and suggest they consult their local Krishi Vigyan Kendra (KVK).
- Keep responses concise but complete."""


class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


LANG_NAMES = {
    "hi": "Hindi",
    "ta": "Tamil",
    "te": "Telugu",
    "pa": "Punjabi",
}


class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    language: Optional[str] = "en"


class ChatResponse(BaseModel):
    reply: str


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Send a message to KisanBot and get a farming-related response."""
    if not settings.GROQ_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chatbot service is not configured. Please set GROQ_API_KEY."
        )

    try:
        from groq import AsyncGroq
        client = AsyncGroq(api_key=settings.GROQ_API_KEY)

        lang_name = LANG_NAMES.get(request.language, None)
        system_content = SYSTEM_PROMPT
        if lang_name:
            system_content += f"\n\nIMPORTANT: The user's interface is set to {lang_name}. You MUST respond entirely in {lang_name}, regardless of what language the user writes in."
        messages = [{"role": "system", "content": system_content}]
        for msg in request.messages:
            if msg.role not in ("user", "assistant"):
                continue
            messages.append({"role": msg.role, "content": msg.content})

        completion = await client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            max_tokens=1024,
            temperature=0.7,
        )
        reply = completion.choices[0].message.content
        return ChatResponse(reply=reply)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chatbot error: {str(e)}"
        )
