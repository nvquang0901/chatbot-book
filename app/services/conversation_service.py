"""
Conversation Service - Phase 7.
Database-backed service for conversation mapping and message logging.
Replaces in-memory ConversationMappingService.
"""
from datetime import datetime
from typing import Optional
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.db_models import ConversationMapping, ConversationMessage


class ConversationService:
    """
    Service to manage conversations in the database.
    
    Responsibilities:
    - Map our internal conversation_id to OpenAI conversation_id
    - Save/retrieve conversation mappings
    - Log messages for backup (user + assistant only)
    """
    
    def __init__(self, session: AsyncSession):
        """
        Initialize with an async database session.
        Inject via FastAPI dependency: session = Depends(get_session)
        """
        self.session = session
    
    async def get_openai_id(self, our_id: str) -> Optional[str]:
        """
        Retrieve the OpenAI conversation ID for our internal ID.
        Returns None if not found.
        """
        statement = select(ConversationMapping).where(
            ConversationMapping.our_conversation_id == our_id
        )
        result = await self.session.exec(statement)
        mapping = result.first()
        
        if mapping:
            # Update last_used_at timestamp
            mapping.last_used_at = datetime.utcnow()
            self.session.add(mapping)
            return mapping.openai_conversation_id
        return None
    
    async def save_mapping(
        self, 
        our_id: str, 
        openai_id: str,
        user_id: str,
        mode: str,
        context_id: str
    ) -> ConversationMapping:
        """
        Save a new mapping between our ID and OpenAI conversation ID.
        """
        mapping = ConversationMapping(
            our_conversation_id=our_id,
            openai_conversation_id=openai_id,
            user_id=user_id,
            mode=mode,
            context_id=context_id
        )
        self.session.add(mapping)
        await self.session.flush()  # Get ID without committing
        return mapping
    
    async def exists(self, our_id: str) -> bool:
        """
        Check if a mapping exists for the given internal ID.
        """
        statement = select(ConversationMapping.our_conversation_id).where(
            ConversationMapping.our_conversation_id == our_id
        )
        result = await self.session.exec(statement)
        return result.first() is not None
    
    async def save_message(
        self, 
        our_conv_id: str, 
        role: str, 
        content: str
    ) -> ConversationMessage:
        """
        Save a message to the conversation history (backup).
        Only saves 'user' and 'assistant' roles (not 'system').
        """
        message = ConversationMessage(
            our_conversation_id=our_conv_id,
            role=role,
            content=content
        )
        self.session.add(message)
        await self.session.flush()
        return message
    
    async def get_messages(
        self, 
        our_conv_id: str, 
        limit: int = 50
    ) -> list[ConversationMessage]:
        """
        Retrieve messages for a conversation (for debugging/admin).
        """
        statement = select(ConversationMessage).where(
            ConversationMessage.our_conversation_id == our_conv_id
        ).order_by(ConversationMessage.created_at.desc()).limit(limit)
        result = await self.session.exec(statement)
        return result.all()

    # --- Session Management Methods (Phase 7.5) ---
    
    async def get_active_conversation(
        self, 
        user_id: str, 
        mode: str, 
        context_id: str
    ) -> Optional[str]:
        """
        Get the active OpenAI conversation ID for user+mode+context.
        
        Returns:
            OpenAI conversation ID if an active conversation exists, else None.
        """
        statement = select(ConversationMapping).where(
            ConversationMapping.user_id == user_id,
            ConversationMapping.mode == mode,
            ConversationMapping.context_id == context_id,
            ConversationMapping.is_active == True
        )
        result = await self.session.exec(statement)
        mapping = result.first()
        
        if mapping:
            # Update last_used_at timestamp
            mapping.last_used_at = datetime.utcnow()
            self.session.add(mapping)
            return mapping.openai_conversation_id
        return None

    async def get_active_our_conversation_id(
        self, 
        user_id: str, 
        mode: str, 
        context_id: str
    ) -> Optional[str]:
        """
        Get our internal conversation ID for the active conversation.
        Needed for saving messages.
        """
        statement = select(ConversationMapping.our_conversation_id).where(
            ConversationMapping.user_id == user_id,
            ConversationMapping.mode == mode,
            ConversationMapping.context_id == context_id,
            ConversationMapping.is_active == True
        )
        result = await self.session.exec(statement)
        return result.first()

    async def archive_conversations(
        self, 
        user_id: str, 
        mode: str, 
        context_id: str
    ) -> int:
        """
        Archive all active conversations for user+mode+context.
        Sets is_active=False for matching records.
        
        Returns:
            Number of conversations archived.
        """
        statement = select(ConversationMapping).where(
            ConversationMapping.user_id == user_id,
            ConversationMapping.mode == mode,
            ConversationMapping.context_id == context_id,
            ConversationMapping.is_active == True
        )
        result = await self.session.exec(statement)
        mappings = result.all()
        
        count = 0
        for mapping in mappings:
            mapping.is_active = False
            self.session.add(mapping)
            count += 1
        
        if count > 0:
            await self.session.flush()
            print(f"📦 [ARCHIVE] Archived {count} conversation(s) for {user_id}/{mode}/{context_id}")
        
        return count

