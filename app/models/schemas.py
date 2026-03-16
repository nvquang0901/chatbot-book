from pydantic import BaseModel, Field, model_validator
from typing import List, Literal, Optional

# --- Shared Models ---
class Message(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str

class TokenUsage(BaseModel):
    input_tokens: int
    output_tokens: int
    total_tokens: int

# --- Input Models ---

class ProductChatRequest(BaseModel):
    message: str
    product_id: Optional[str] = None
    new_conversation: bool  # True = create new, False = continue existing
    device_id: str  # Required for all users (identifies anonymous, ignored for logged-in)

class ExpertChatRequest(BaseModel):
    message: str
    domain_id: str
    new_conversation: bool  # True = create new, False = continue existing
    device_id: str  # Required for all users
    
    @model_validator(mode='after')
    def validate_domain(self):
        valid_domains = ['finance', 'tech', 'law', 'education', 'health', 'marketing']
        if self.domain_id not in valid_domains:
            raise ValueError(f"Invalid domain_id. Must be one of: {valid_domains}")
        return self


# --- Output Models ---

class ProductInfo(BaseModel):
    """Product information for frontend to render cards."""
    id: str
    title: str
    slug: str = ""
    cover_image: Optional[str] = None

class ChatResponse(BaseModel):
    conversation_id: str
    model: str
    answer: str
    recommended_products: List[ProductInfo] = Field(default_factory=list, description="Products explicitly recommended by LLM")
    usage: Optional[TokenUsage] = None

class LLMResult(BaseModel):
    conversation_id: str
    model: str
    content: str
    usage: Optional[TokenUsage] = None


# --- Streaming Models ---

class StreamEventType:
    """Event types for Server-Sent Events streaming."""
    START = "start"           # Stream started, contains conversation_id
    DELTA = "delta"           # Text chunk
    TOOL_CALL = "tool_call"   # Tool is being called (for tools mode)
    DONE = "done"             # Stream completed, contains full response
    ERROR = "error"           # Error occurred


class StreamStartPayload(BaseModel):
    """Payload for 'start' event."""
    conversation_id: str


class StreamDeltaPayload(BaseModel):
    """Payload for 'delta' event."""
    text: str


class StreamToolCallPayload(BaseModel):
    """Payload for 'tool_call' event."""
    name: str
    args: dict


class StreamDonePayload(BaseModel):
    """Payload for 'done' event - contains full response for backup/verification."""
    conversation_id: str
    model: str
    answer: str
    recommended_products: List[ProductInfo] = Field(default_factory=list)
    usage: Optional[TokenUsage] = None


class StreamErrorPayload(BaseModel):
    """Payload for 'error' event."""
    message: str
