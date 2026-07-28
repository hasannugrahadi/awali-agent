from pydantic import BaseModel, Field
from typing import Literal, Optional


class ChatRequest(BaseModel):
    message: str = Field(..., description="Pesan dari user")
    session_id: Optional[int] = Field(None, description="ID sesi chat (kosongkan jika chat baru)")
    user_id: int = Field(..., description="ID user dari database (diambil dari token/login state)")

class ChatResponse(BaseModel):
    response: str
