"""
Database Models for Phase 7.
SQLModel definitions for conversation persistence.
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from uuid import uuid4


class ConversationMapping(SQLModel, table=True):
    """
    Maps our deterministic conversation_id to OpenAI's conversation_id.
    Primary table for conversation management.
    """
    __tablename__ = "conversation_mappings"
    
    # Primary Key: Our deterministic ID (conv_product_python_basics_user123)
    our_conversation_id: str = Field(primary_key=True, max_length=255)
    
    # OpenAI's conversation object ID
    openai_conversation_id: str = Field(max_length=255)
    
    # User identification (anonymous for guests)
    user_id: str = Field(index=True, max_length=100)
    
    # Conversation context
    mode: str = Field(max_length=50)  # 'product' or 'expert'
    context_id: str = Field(max_length=100)  # product_id or domain_id
    
    # Session management
    is_active: bool = Field(default=True, index=True)  # Only 1 active per user+mode+context
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_used_at: datetime = Field(default_factory=datetime.utcnow)


class ConversationMessage(SQLModel, table=True):
    """
    Stores backup of conversation messages.
    For audit/backup purposes; OpenAI manages actual conversation state.
    """
    __tablename__ = "conversation_messages"
    
    # Primary Key: UUID
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    
    # Foreign Key to ConversationMapping
    our_conversation_id: str = Field(foreign_key="conversation_mappings.our_conversation_id", max_length=255, index=True)
    
    # Message content
    role: str = Field(max_length=20)  # 'user' or 'assistant' (not 'system')
    content: str = Field()  # Text content of the message
    
    # Timestamp
    created_at: datetime = Field(default_factory=datetime.utcnow)
