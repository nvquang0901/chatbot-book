"""
Chat Endpoints - Phase 7.
Uses async ConversationService with PostgreSQL persistence.
"""
import re
import time
import json
from typing import List, Dict, Tuple, AsyncGenerator
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.schemas import (
    ChatResponse, ProductChatRequest, ExpertChatRequest, ProductInfo,
    StreamEventType, StreamDonePayload, TokenUsage
)
from app.services.openai_service import OpenAIService
from app.services.conversation_service import ConversationService
from app.services.prompt_engine import PromptEngine
from app.services.tools import smart_search_for_prefetch, detect_query_type
from app.services.data_loader import data_loader
from app.services.prompt_engine import PromptEngine
from app.services.tools import smart_search_for_prefetch
from app.services.data_loader import data_loader
from app.core.database import get_session, async_session_maker
from app.api.deps import get_current_user_id

router = APIRouter()

# Stateless services (no DB needed)
openai_service = OpenAIService()
prompt_engine = PromptEngine()

# Pattern to match [[RECOMMENDED:id1,id2]] marker
RECOMMENDATION_PATTERN = re.compile(r'\[\[RECOMMENDED:([^\]]*)\]\]')


def _is_referential_query(message: str) -> bool:
    """
    Detect short follow-up queries that reference previous context (e.g., "tài liệu đâu").
    """
    msg = message.strip().lower()
    if not msg:
        return False
    tokens = msg.split()
    if len(tokens) > 6:
        return False
    cues = ["đâu", "o dau", "ở đâu", "xem", "link", "tài liệu", "ebook", "sách"]
    return any(cue in msg for cue in cues)


def extract_llm_recommendations(response_text: str) -> Tuple[List[str], str]:
    """
    Extract recommended product IDs from LLM response and return cleaned text.
    
    LLM outputs: "...answer text... [[RECOMMENDED:id1,id2]]"
    
    Returns:
        Tuple of (list of product IDs, cleaned answer without marker)
    """
    match = RECOMMENDATION_PATTERN.search(response_text)
    
    if match:
        # Extract IDs (comma-separated)
        ids_str = match.group(1).strip()
        recommended_ids = [id.strip() for id in ids_str.split(',') if id.strip()]
        
        # Remove marker from response
        clean_answer = RECOMMENDATION_PATTERN.sub('', response_text).strip()
        
        return recommended_ids, clean_answer
    
    # No marker found - return empty list and original text
    return [], response_text


def extract_recommended_products(tool_results: List[Dict]) -> List[ProductInfo]:
    """
    Extract product information from tool call results (search_products).
    Returns List[ProductInfo] with full details for frontend to render cards.
    """
    products = []
    for result in tool_results:
        if result.get("tool") == "search_products":
            product_list = result.get("result", [])
            for product in product_list:
                if "id" in product:
                    products.append(ProductInfo(
                        id=product["id"],
                        title=product.get("title", ""),
                        slug=product.get("slug", ""),
                        cover_image=product.get("cover_image")
                    ))
    return products


@router.post("/chat/product", response_model=ChatResponse)
async def product_chat_endpoint(
    request: ProductChatRequest,
    session: AsyncSession = Depends(get_session),
    user_id: str = Depends(get_current_user_id)
):
    """
    Product/Librarian Mode Chat with LLM-Driven Product Selection.
    - Pre-fetches candidate products BEFORE calling LLM
    - LLM decides which products to actually recommend
    - Uses structured output marker [[RECOMMENDED:id1,id2]]
    - Only returns products that LLM explicitly mentions
    - Messages are saved to PostgreSQL for backup
    """
    try:
        # Initialize DB-backed service
        conv_service = ConversationService(session)
        
        # 1. Determine effective user ID
        # Logged-in users: use user_id from JWT (ignore device_id)
        # Anonymous users: use device_id prefixed with 'dev_'
        context = request.product_id if request.product_id else "general"
        if user_id != "anonymous":
            effective_user_id = user_id
        else:
            effective_user_id = f"dev_{request.device_id}"
        
        print(f"\n🔐 [SESSION] User: {effective_user_id}, Mode: product, Context: {context}")
        print(f"   ➤ new_conversation: {request.new_conversation}")
        
        # 2. Determine mode (validation only here)
        if request.product_id:
            # Product Expert mode: Validate product exists first
            product_data = data_loader.get_product_by_id(request.product_id)
            if not product_data:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product with ID '{request.product_id}' not found. Please provide a valid product_id."
                )
            use_tool_calling = True
            print(f"   ➤ Mode: Product Expert (Tool Calling enabled)")
        else:
            use_tool_calling = False
            print(f"   ➤ Mode: Librarian (Pre-fetch pending)")
        
        # 3. Session Management: Handle new_conversation flag
        if request.new_conversation:
            print("   ➤ [DEBUG] Starting new conversation flow")
            try:
                # Archive existing active conversations
                print("   ➤ [DEBUG] Calling archive_conversations")
                await conv_service.archive_conversations(
                    user_id=effective_user_id,
                    mode="product",
                    context_id=context
                )
                print("   ➤ [DEBUG] archive_conversations success")
            except Exception as e:
                print(f"   ➤ [DEBUG] archive_conversations FAILED: {e}")
                raise e

            # Create new OpenAI conversation
            try:
                print("   ➤ [DEBUG] Calling openai_service.create_conversation")
                openai_conv_id = openai_service.create_conversation()
                print(f"   ➤ [DEBUG] create_conversation success: {openai_conv_id}")
            except Exception as e:
                print(f"   ➤ [DEBUG] create_conversation FAILED: {e}")
                raise e

            our_conv_id = f"conv_product_{context}_{effective_user_id}_{int(time.time())}"
            
            try:
                print(f"   ➤ [DEBUG] Calling save_mapping for {our_conv_id}")
                await conv_service.save_mapping(
                    our_id=our_conv_id,
                    openai_id=openai_conv_id,
                    user_id=effective_user_id,
                    mode="product",
                    context_id=context
                )
                print("   ➤ [DEBUG] save_mapping success")
            except Exception as e:
                print(f"   ➤ [DEBUG] save_mapping FAILED: {e}")
                raise e

            print(f"🆕 [SESSION] Created NEW conversation: {our_conv_id}")
        else:
            # Try to get existing active conversation
            openai_conv_id = await conv_service.get_active_conversation(
                user_id=effective_user_id,
                mode="product",
                context_id=context
            )
            our_conv_id = await conv_service.get_active_our_conversation_id(
                user_id=effective_user_id,
                mode="product",
                context_id=context
            )
            
            if not openai_conv_id:
                # No active conversation, create new one
                openai_conv_id = openai_service.create_conversation()
                our_conv_id = f"conv_product_{context}_{effective_user_id}_{int(time.time())}"
                await conv_service.save_mapping(
                    our_id=our_conv_id,
                    openai_id=openai_conv_id,
                    user_id=effective_user_id,
                    mode="product",
                    context_id=context
                )
                print(f"🆕 [SESSION] No active found, created NEW: {our_conv_id}")
            else:
                print(f"🔄 [SESSION] Continuing EXISTING: {our_conv_id}")

        # 4. Build system prompt / prefetch (after session is ready)
        if use_tool_calling:
            prefetched_products = []
            system_prompt = prompt_engine.build_product_expert_prompt_for_tools(request.product_id)
        else:
            query_type = detect_query_type(request.message)
            prefetched_products = smart_search_for_prefetch(
                user_message=request.message,
                exclude_product_id=None,
                query_type=query_type
            )
            # If follow-up is too short, try previous user message for better retrieval
            if not prefetched_products and _is_referential_query(request.message):
                recent_messages = await conv_service.get_messages(our_conv_id, limit=10)
                prev_user = None
                for m in recent_messages:
                    if m.role == "user" and m.content != request.message:
                        prev_user = m.content
                        break
                if prev_user:
                    prev_type = detect_query_type(prev_user)
                    query_type = prev_type
                    prefetched_products = smart_search_for_prefetch(
                        user_message=prev_user,
                        exclude_product_id=None,
                        query_type=prev_type
                    )
            system_prompt = prompt_engine.build_product_prompt(
                product_id=None,
                prefetched_products=prefetched_products,
                query_type=query_type
            )
            print(f"   ➤ Mode: Librarian (Pre-fetch {len(prefetched_products)} candidates)")

        # 5. Save User Message to DB (Backup)
        await conv_service.save_message(our_conv_id, "user", request.message)
        
        # 6. Call LLM (different approach based on mode)
        if use_tool_calling:
            # Product Expert mode: Use Tool Calling
            llm_result, tool_results = openai_service.chat_stateful_with_tools(
                conversation_id=openai_conv_id,
                message=request.message,
                instructions=system_prompt,
                use_tools=True
            )
            
            # Extract LLM's RECOMMENDED IDs (now enforced by prompt)
            clean_answer = llm_result.content
            recommended_ids, clean_answer = extract_llm_recommendations(clean_answer)
            print(f"   ➤ LLM selected: {recommended_ids}")
            
            # Map IDs back to full product info from tool_results
            # We aggregate ALL products found by ANY tool call
            all_found_products = {}
            for res in tool_results:
                if res.get("tool") == "search_products":
                    for prod in res.get("result", []):
                        if "id" in prod:
                            all_found_products[prod["id"]] = prod
            
            # Filter: Only return products that LLM explicitly selected
            # AND exclude the current product itself (avoid self-recommendation)
            recommended_products = [
                ProductInfo(
                    id=pid,
                    title=all_found_products[pid].get("title", ""),
                    slug=all_found_products[pid].get("slug", ""),
                    cover_image=all_found_products[pid].get("cover_image")
                )
                for pid in recommended_ids
                if pid in all_found_products and pid != request.product_id
            ]
            
            if tool_results:
                print(f"   ➤ Tool called: {len(tool_results)} time(s)")
            else:
                print(f"   ➤ No tool called (on-topic question)")
        else:
            # Librarian mode: Use pre-fetch + marker extraction
            llm_result = openai_service.chat_stateful(
                conversation_id=openai_conv_id,
                message=request.message,
                instructions=system_prompt
            )
            
            # Extract LLM's recommended product IDs and clean response
            raw_response = llm_result.content
            recommended_ids, clean_answer = extract_llm_recommendations(raw_response)
            print(f"   ➤ LLM selected: {recommended_ids}")
            
            # Build recommended products from LLM's selections
            prefetched_map = {p["id"]: p for p in prefetched_products}
            if not recommended_ids and prefetched_products:
                # Fallback: use prefetched products so FE can render cards
                recommended_ids = [p["id"] for p in prefetched_products[:3]]
            recommended_products = [
                ProductInfo(
                    id=pid, 
                    title=prefetched_map[pid]["title"], 
                    slug=prefetched_map[pid].get("slug", ""),
                    cover_image=prefetched_map[pid].get("cover_image")
                )
                for pid in recommended_ids
                if pid in prefetched_map
            ]
            # If answer mentions availability but no products, fallback to keyword search
            if not recommended_products:
                hint = clean_answer.lower()
                if "có tài liệu" in hint or "có ebook" in hint or "có sách" in hint:
                    from app.services.tools import search_products_keyword
                    fallback = search_products_keyword(request.message)
                    if fallback:
                        recommended_products = [
                            ProductInfo(
                                id=p["id"],
                                title=p.get("title", ""),
                                slug=p.get("slug", ""),
                                cover_image=p.get("cover_image")
                            )
                            for p in fallback[:3]
                        ]
        
        # 7. Save cleaned response to DB
        await conv_service.save_message(our_conv_id, "assistant", clean_answer)
        
        # 8. Return Response
        return ChatResponse(
            conversation_id=llm_result.conversation_id,
            model=llm_result.model,
            answer=clean_answer,
            recommended_products=recommended_products,
            usage=llm_result.usage
        )
        
    except HTTPException:
        raise  # Re-raise HTTPException as-is (keeps original status code)
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/chat/expert", response_model=ChatResponse)
async def expert_chat_endpoint(
    request: ExpertChatRequest,
    session: AsyncSession = Depends(get_session),
    user_id: str = Depends(get_current_user_id)
):
    """
    Expert Mode Chat.
    - Domain specific (Finance, Tech, etc.)
    - System prompt injected ONCE at conversation creation (fixed prompt).
    - No tool calling needed.
    - Messages saved to PostgreSQL for backup.
    - User identified via JWT or fallback to anonymous.
    """
    try:
        # Initialize DB-backed service
        conv_service = ConversationService(session)
        
        # 1. Determine effective user ID
        # Logged-in users: use user_id from JWT (ignore device_id)
        # Anonymous users: use device_id prefixed with 'dev_'
        context = request.domain_id
        if user_id != "anonymous":
            effective_user_id = user_id
        else:
            effective_user_id = f"dev_{request.device_id}"
        
        print(f"\n🔐 [SESSION] User: {effective_user_id}, Mode: expert, Context: {context}")
        print(f"   ➤ new_conversation: {request.new_conversation}")
        
        # 2. Session Management: Handle new_conversation flag
        if request.new_conversation:
            # Archive existing active conversations
            await conv_service.archive_conversations(
                user_id=effective_user_id,
                mode="expert",
                context_id=context
            )
            # Create new OpenAI conversation with system prompt
            system_prompt = prompt_engine.build_expert_prompt(context)
            openai_conv_id = openai_service.create_conversation_with_prompt(system_prompt)
            our_conv_id = f"conv_expert_{context}_{effective_user_id}_{int(time.time())}"
            await conv_service.save_mapping(
                our_id=our_conv_id,
                openai_id=openai_conv_id,
                user_id=effective_user_id,
                mode="expert",
                context_id=context
            )
            print(f"🆕 [SESSION] Created NEW conversation: {our_conv_id}")
        else:
            # Try to get existing active conversation
            openai_conv_id = await conv_service.get_active_conversation(
                user_id=effective_user_id,
                mode="expert",
                context_id=context
            )
            our_conv_id = await conv_service.get_active_our_conversation_id(
                user_id=effective_user_id,
                mode="expert",
                context_id=context
            )
            
            if not openai_conv_id:
                # No active conversation, create new one with system prompt
                system_prompt = prompt_engine.build_expert_prompt(context)
                openai_conv_id = openai_service.create_conversation_with_prompt(system_prompt)
                our_conv_id = f"conv_expert_{context}_{effective_user_id}_{int(time.time())}"
                await conv_service.save_mapping(
                    our_id=our_conv_id,
                    openai_id=openai_conv_id,
                    user_id=effective_user_id,
                    mode="expert",
                    context_id=context
                )
                print(f"🆕 [SESSION] No active found, created NEW: {our_conv_id}")
            else:
                print(f"🔄 [SESSION] Continuing EXISTING: {our_conv_id}")
        
        # 3. Save User Message to DB (Backup)
        await conv_service.save_message(our_conv_id, "user", request.message)
            
        # 4. Chat Stateful (no tools, no instructions - prompt already in context)
        llm_result = openai_service.chat_stateful(
            conversation_id=openai_conv_id,
            message=request.message
        )
        
        # 5. Save Assistant Reply to DB (Backup)
        await conv_service.save_message(our_conv_id, "assistant", llm_result.content)
        
        # 6. Return Response
        return ChatResponse(
            conversation_id=llm_result.conversation_id,
            model=llm_result.model,
            answer=llm_result.content,
            recommended_products=[],
            usage=llm_result.usage
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# STREAMING ENDPOINTS
# ============================================================================

def format_sse(event: str, data: dict) -> str:
    """Format data as Server-Sent Event."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat/product/stream")
async def product_chat_stream_endpoint(
    request: ProductChatRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Streaming version of Product/Librarian Mode Chat.
    Returns Server-Sent Events (SSE) stream.
    
    Events:
    - start: {"conversation_id": "..."}
    - delta: {"text": "..."}
    - tool_call: {"name": "...", "args": {...}}  (only in Product Expert mode)
    - done: {"conversation_id": "...", "answer": "...", "recommended_products": [...], "usage": {...}}
    - error: {"message": "..."}
    """
    
    async def generate_stream() -> AsyncGenerator[str, None]:
        async with async_session_maker() as session:
            try:
                # Initialize DB-backed service
                conv_service = ConversationService(session)
                
                # 1. Determine effective user ID
                context = request.product_id if request.product_id else "general"
                if user_id != "anonymous":
                    effective_user_id = user_id
                else:
                    effective_user_id = f"dev_{request.device_id}"
                
                print(f"\n🔐 [STREAM] User: {effective_user_id}, Mode: product, Context: {context}")
                
                # 2. Determine mode (validation only here)
                if request.product_id:
                    # Product Expert mode
                    product_data = data_loader.get_product_by_id(request.product_id)
                    if not product_data:
                        yield format_sse(StreamEventType.ERROR, {"message": f"Product '{request.product_id}' not found"})
                        return
                    use_tool_calling = True
                else:
                    use_tool_calling = False
                
                # 3. Session Management
                if request.new_conversation:
                    await conv_service.archive_conversations(
                        user_id=effective_user_id,
                        mode="product",
                        context_id=context
                    )
                    openai_conv_id = openai_service.create_conversation()
                    our_conv_id = f"conv_product_{context}_{effective_user_id}_{int(time.time())}"
                    await conv_service.save_mapping(
                        our_id=our_conv_id,
                        openai_id=openai_conv_id,
                        user_id=effective_user_id,
                        mode="product",
                        context_id=context
                    )
                else:
                    openai_conv_id = await conv_service.get_active_conversation(
                        user_id=effective_user_id,
                        mode="product",
                        context_id=context
                    )
                    our_conv_id = await conv_service.get_active_our_conversation_id(
                        user_id=effective_user_id,
                        mode="product",
                        context_id=context
                    )
                    
                    if not openai_conv_id:
                        openai_conv_id = openai_service.create_conversation()
                        our_conv_id = f"conv_product_{context}_{effective_user_id}_{int(time.time())}"
                        await conv_service.save_mapping(
                            our_id=our_conv_id,
                            openai_id=openai_conv_id,
                            user_id=effective_user_id,
                            mode="product",
                            context_id=context
                        )
                
                # 4. Build system prompt / prefetch (after session is ready)
                if use_tool_calling:
                    prefetched_products = []
                    system_prompt = prompt_engine.build_product_expert_prompt_for_tools(request.product_id)
                else:
                    query_type = detect_query_type(request.message)
                    prefetched_products = smart_search_for_prefetch(
                        user_message=request.message,
                        exclude_product_id=None,
                        query_type=query_type
                    )
                    if not prefetched_products and _is_referential_query(request.message):
                        recent_messages = await conv_service.get_messages(our_conv_id, limit=10)
                        prev_user = None
                        for m in recent_messages:
                            if m.role == "user" and m.content != request.message:
                                prev_user = m.content
                                break
                        if prev_user:
                            prev_type = detect_query_type(prev_user)
                            query_type = prev_type
                            prefetched_products = smart_search_for_prefetch(
                                user_message=prev_user,
                                exclude_product_id=None,
                                query_type=prev_type
                            )
                    system_prompt = prompt_engine.build_product_prompt(
                        product_id=None,
                        prefetched_products=prefetched_products,
                        query_type=query_type
                    )
                    use_tool_calling = False

                # 5. Send start event
                yield format_sse(StreamEventType.START, {"conversation_id": our_conv_id})
                
                # 6. Save User Message
                await conv_service.save_message(our_conv_id, "user", request.message)
                
                # 7. Stream LLM response
                full_content = ""
                tool_results = []
                usage_data = None
                model_name = ""
                
                if use_tool_calling:
                    # Product Expert mode with tools
                    async for event in openai_service.chat_stateful_with_tools_stream(
                        conversation_id=openai_conv_id,
                        message=request.message,
                        instructions=system_prompt,
                        use_tools=True
                    ):
                        if event["type"] == "tool_call":
                            yield format_sse(StreamEventType.TOOL_CALL, {
                                "name": event["name"],
                                "args": event["args"]
                            })
                        elif event["type"] == "delta":
                            yield format_sse(StreamEventType.DELTA, {"text": event["text"]})
                            full_content += event["text"]
                        elif event["type"] == "done":
                            full_content = event.get("content", full_content)
                            usage_data = event.get("usage")
                            model_name = event.get("model", "")
                            tool_results = event.get("tool_results", [])
                        elif event["type"] == "error":
                            yield format_sse(StreamEventType.ERROR, {"message": event["message"]})
                            return
                else:
                    # Librarian mode without tools
                    async for event in openai_service.chat_stateful_stream(
                        conversation_id=openai_conv_id,
                        message=request.message,
                        instructions=system_prompt
                    ):
                        if event["type"] == "delta":
                            yield format_sse(StreamEventType.DELTA, {"text": event["text"]})
                            full_content += event["text"]
                        elif event["type"] == "done":
                            full_content = event.get("content", full_content)
                            usage_data = event.get("usage")
                            model_name = event.get("model", "")
                        elif event["type"] == "error":
                            yield format_sse(StreamEventType.ERROR, {"message": event["message"]})
                            return
                
                # 7. Extract recommendations and clean answer
                recommended_ids, clean_answer = extract_llm_recommendations(full_content)
                
                # 8. Build recommended products
                if use_tool_calling:
                    all_found_products = {}
                    for res in tool_results:
                        if res.get("tool") == "search_products":
                            for prod in res.get("result", []):
                                if "id" in prod:
                                    all_found_products[prod["id"]] = prod
                    
                    recommended_products = [
                        ProductInfo(
                            id=pid,
                            title=all_found_products[pid].get("title", ""),
                            slug=all_found_products[pid].get("slug", ""),
                            cover_image=all_found_products[pid].get("cover_image")
                        )
                        for pid in recommended_ids
                        if pid in all_found_products and pid != request.product_id
                    ]
                else:
                    prefetched_map = {p["id"]: p for p in prefetched_products}
                    if not recommended_ids and prefetched_products:
                        recommended_ids = [p["id"] for p in prefetched_products[:3]]
                    recommended_products = [
                        ProductInfo(
                            id=pid,
                            title=prefetched_map[pid]["title"],
                            slug=prefetched_map[pid].get("slug", ""),
                            cover_image=prefetched_map[pid].get("cover_image")
                        )
                        for pid in recommended_ids
                        if pid in prefetched_map
                    ]
                    if not recommended_products:
                        hint = clean_answer.lower()
                        if "có tài liệu" in hint or "có ebook" in hint or "có sách" in hint:
                            from app.services.tools import search_products_keyword
                            fallback = search_products_keyword(request.message)
                            if fallback:
                                recommended_products = [
                                    ProductInfo(
                                        id=p["id"],
                                        title=p.get("title", ""),
                                        slug=p.get("slug", ""),
                                        cover_image=p.get("cover_image")
                                    )
                                    for p in fallback[:3]
                                ]
                
                # 9. Save cleaned response to DB
                await conv_service.save_message(our_conv_id, "assistant", clean_answer)
                
                # 10. Send done event
                done_payload = StreamDonePayload(
                    conversation_id=our_conv_id,
                    model=model_name,
                    answer=clean_answer,
                    recommended_products=recommended_products,
                    usage=TokenUsage(**usage_data) if usage_data else None
                )
                yield format_sse(StreamEventType.DONE, done_payload.model_dump())
                
            except Exception as e:
                import traceback
                traceback.print_exc()
                yield format_sse(StreamEventType.ERROR, {"message": str(e)})
    
    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )


@router.post("/chat/expert/stream")
async def expert_chat_stream_endpoint(
    request: ExpertChatRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Streaming version of Expert Mode Chat.
    Returns Server-Sent Events (SSE) stream.
    
    Events:
    - start: {"conversation_id": "..."}
    - delta: {"text": "..."}
    - done: {"conversation_id": "...", "answer": "...", "usage": {...}}
    - error: {"message": "..."}
    """
    
    async def generate_stream() -> AsyncGenerator[str, None]:
        async with async_session_maker() as session:
            try:
                # Initialize DB-backed service
                conv_service = ConversationService(session)
                
                # 1. Determine effective user ID
                context = request.domain_id
                if user_id != "anonymous":
                    effective_user_id = user_id
                else:
                    effective_user_id = f"dev_{request.device_id}"
                
                print(f"\n🔐 [STREAM] User: {effective_user_id}, Mode: expert, Context: {context}")
                
                # 2. Session Management
                if request.new_conversation:
                    await conv_service.archive_conversations(
                        user_id=effective_user_id,
                        mode="expert",
                        context_id=context
                    )
                    system_prompt = prompt_engine.build_expert_prompt(context)
                    openai_conv_id = openai_service.create_conversation_with_prompt(system_prompt)
                    our_conv_id = f"conv_expert_{context}_{effective_user_id}_{int(time.time())}"
                    await conv_service.save_mapping(
                        our_id=our_conv_id,
                        openai_id=openai_conv_id,
                        user_id=effective_user_id,
                        mode="expert",
                        context_id=context
                    )
                else:
                    openai_conv_id = await conv_service.get_active_conversation(
                        user_id=effective_user_id,
                        mode="expert",
                        context_id=context
                    )
                    our_conv_id = await conv_service.get_active_our_conversation_id(
                        user_id=effective_user_id,
                        mode="expert",
                        context_id=context
                    )
                    
                    if not openai_conv_id:
                        system_prompt = prompt_engine.build_expert_prompt(context)
                        openai_conv_id = openai_service.create_conversation_with_prompt(system_prompt)
                        our_conv_id = f"conv_expert_{context}_{effective_user_id}_{int(time.time())}"
                        await conv_service.save_mapping(
                            our_id=our_conv_id,
                            openai_id=openai_conv_id,
                            user_id=effective_user_id,
                            mode="expert",
                            context_id=context
                        )
                
                # 3. Send start event
                yield format_sse(StreamEventType.START, {"conversation_id": our_conv_id})
                
                # 4. Save User Message
                await conv_service.save_message(our_conv_id, "user", request.message)
                
                # 5. Stream LLM response
                full_content = ""
                usage_data = None
                model_name = ""
                
                async for event in openai_service.chat_stateful_stream(
                    conversation_id=openai_conv_id,
                    message=request.message
                ):
                    if event["type"] == "delta":
                        yield format_sse(StreamEventType.DELTA, {"text": event["text"]})
                        full_content += event["text"]
                    elif event["type"] == "done":
                        full_content = event.get("content", full_content)
                        usage_data = event.get("usage")
                        model_name = event.get("model", "")
                    elif event["type"] == "error":
                        yield format_sse(StreamEventType.ERROR, {"message": event["message"]})
                        return
                
                # 6. Save response to DB
                await conv_service.save_message(our_conv_id, "assistant", full_content)
                
                # 7. Send done event
                done_payload = StreamDonePayload(
                    conversation_id=our_conv_id,
                    model=model_name,
                    answer=full_content,
                    recommended_products=[],
                    usage=TokenUsage(**usage_data) if usage_data else None
                )
                yield format_sse(StreamEventType.DONE, done_payload.model_dump())
                
            except Exception as e:
                import traceback
                traceback.print_exc()
                yield format_sse(StreamEventType.ERROR, {"message": str(e)})
    
    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )
