from openai import OpenAI, AsyncOpenAI
from typing import List, Dict, Optional
import json
from app.config import settings
from app.models.schemas import LLMResult, TokenUsage
from app.services.tools import TOOLS_SCHEMA, execute_tool

class OpenAIService:
    def __init__(self):
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.async_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL or "gpt-4o-mini" # Default model

    def chat_completion(self, messages: List[Dict], max_output_tokens: Optional[int] = settings.MAX_OUTPUT_TOKENS) -> LLMResult:
        """
        Calls OpenAI Responses API (client.responses.create).
        """
        try:
            # Note: Using experimental responses.create API as requested
            response = self.client.responses.create(
                model=self.model,
                input=messages,
                max_output_tokens=max_output_tokens
            )
            
            # Map Response to LLMResult
            # Assuming 'response' object structure based on user request details
            # If the library returns an object with usage info, map it here.
            
            # Placeholder for usage since Responses API might differ in return structure.
            # Assuming it behaves somewhat like Completions but with output_text attribute.
            usage_data = TokenUsage(
                input_tokens=response.usage.input_tokens if response.usage else 0,
                output_tokens=response.usage.output_tokens if response.usage else 0,
                total_tokens=response.usage.total_tokens if response.usage else 0
            )

            return LLMResult(
                conversation_id=response.id, # Stateless call, using response ID as fallback
                model=response.model,
                content=response.output_text, # As seen in previous code snippet
                usage=usage_data
            )
        except Exception as e:
            # Basic Error Handling
            print(f"OpenAI API Error: {e}")
            raise e

    def create_conversation(self) -> str:
        """
        Creates a new conversation (simple, no prompt injection).
        Returns the new conversation_id.
        Note: For Product mode, system prompt is sent via 'instructions' parameter with each request.
        """
        try:
            conversation = self.client.conversations.create()
            return conversation.id
        except Exception as e:
            print(f"OpenAI Conversation Creation Error: {e}")
            raise e

    def create_conversation_with_prompt(self, system_prompt: str) -> str:
        """
        Creates a new conversation and initializes it with a system prompt.
        Returns the new conversation_id.
        Note: For Expert mode where prompt is fixed and doesn't need dynamic updates.
        """
        try:
            conversation = self.client.conversations.create()
            
            # Send system prompt to initialize context
            self.client.responses.create(
                model=self.model,
                conversation=conversation.id,
                input=[{"role": "system", "content": system_prompt}]
            )
            return conversation.id
        except Exception as e:
            print(f"OpenAI Conversation Creation Error: {e}")
            raise e

    def chat_stateful(
        self, 
        conversation_id: str, 
        message: str, 
        instructions: Optional[str] = None,
        max_output_tokens: Optional[int] = settings.MAX_OUTPUT_TOKENS
    ) -> LLMResult:
        """
        Continues an existing conversation by sending a user message.
        OpenAI maintains the history.
        
        Args:
            conversation_id: OpenAI conversation ID
            message: User message
            instructions: System prompt/instructions (sent with each request for dynamic updates)
            max_output_tokens: Maximum tokens for response
        """
        try:
            response = self.client.responses.create(
                model=self.model,
                conversation=conversation_id,
                input=[{"role": "user", "content": message}],
                instructions=instructions,  # System prompt sent with each request
                max_output_tokens=max_output_tokens
            )
            
            usage_data = TokenUsage(
                input_tokens=response.usage.input_tokens if response.usage else 0,
                output_tokens=response.usage.output_tokens if response.usage else 0,
                total_tokens=response.usage.total_tokens if response.usage else 0
            )

            return LLMResult(
                conversation_id=conversation_id,
                model=response.model,
                content=response.output_text,
                usage=usage_data
            )
        except Exception as e:
            print(f"OpenAI Stateful Chat Error: {e}")
            raise e

    def chat_stateful_with_tools(
        self, 
        conversation_id: str, 
        message: str,
        instructions: Optional[str] = None,
        max_output_tokens: Optional[int] = settings.MAX_OUTPUT_TOKENS,
        use_tools: bool = True
    ) -> tuple[LLMResult, List[Dict]]:
        """
        Continues an existing conversation with Function Calling (Tools) support.
        Handles the tool execution loop automatically.
        
        Args:
            conversation_id: OpenAI conversation ID
            message: User message
            instructions: System prompt/instructions (sent with each request for dynamic updates)
            max_output_tokens: Maximum tokens for response
            use_tools: Whether to enable function calling
        
        Returns:
            tuple: (LLMResult, list of tool_results for recommendation extraction)
        """
        try:
            tool_results = []
            
            # Initial API call with tools and instructions
            response = self.client.responses.create(
                model=self.model,
                conversation=conversation_id,
                input=[{"role": "user", "content": message}],
                instructions=instructions,  # System prompt sent with each request
                tools=TOOLS_SCHEMA if use_tools else None,
                max_output_tokens=max_output_tokens
            )
            
            # Check if response contains tool_calls (function calling)
            # The Responses API uses 'output' array with items of type 'function_call'
            while response.output and any(
                item.type == "function_call" for item in response.output
            ):
                # Process each function call
                for item in response.output:
                    if item.type == "function_call":
                        tool_name = item.name
                        tool_args = json.loads(item.arguments) if isinstance(item.arguments, str) else item.arguments
                        
                        print(f"🔧 [TOOL CALL] {tool_name}({tool_args})")
                        
                        # Execute the tool
                        result = execute_tool(tool_name, tool_args)
                        tool_results.append({
                            "tool": tool_name,
                            "args": tool_args,
                            "result": json.loads(result)
                        })
                        
                        print(f"   → Result: {result[:100]}..." if len(result) > 100 else f"   → Result: {result}")
                        
                        # Submit tool output back to OpenAI
                        response = self.client.responses.create(
                            model=self.model,
                            conversation=conversation_id,
                            input=[{
                                "type": "function_call_output",
                                "call_id": item.call_id,
                                "output": result
                            }],
                            instructions=instructions,  # Keep instructions for tool loop
                            tools=TOOLS_SCHEMA,
                            max_output_tokens=max_output_tokens
                        )
            
            # Final response (no more tool calls)
            usage_data = TokenUsage(
                input_tokens=response.usage.input_tokens if response.usage else 0,
                output_tokens=response.usage.output_tokens if response.usage else 0,
                total_tokens=response.usage.total_tokens if response.usage else 0
            )

            return LLMResult(
                conversation_id=conversation_id,
                model=response.model,
                content=response.output_text,
                usage=usage_data
            ), tool_results
            
        except Exception as e:
            print(f"OpenAI Stateful Chat with Tools Error: {e}")
            raise e

    async def chat_stateful_stream(
        self, 
        conversation_id: str, 
        message: str, 
        instructions: Optional[str] = None,
        max_output_tokens: Optional[int] = settings.MAX_OUTPUT_TOKENS
    ):
        """
        Streaming version of chat_stateful.
        Yields text chunks as they arrive from OpenAI.
        
        Args:
            conversation_id: OpenAI conversation ID
            message: User message
            instructions: System prompt/instructions
            max_output_tokens: Maximum tokens for response
            
        Yields:
            dict: {"type": "delta", "text": "..."} for text chunks
            dict: {"type": "done", "content": "...", "usage": {...}} for final result
        """
        try:
            full_content = ""
            
            # Stream response from OpenAI
            stream = await self.async_client.responses.create(
                model=self.model,
                conversation=conversation_id,
                input=[{"role": "user", "content": message}],
                instructions=instructions,
                max_output_tokens=max_output_tokens,
                stream=True
            )
            
            usage_data = None
            
            async for event in stream:
                # Handle different event types from streaming
                if hasattr(event, 'type'):
                    if event.type == 'response.output_text.delta':
                        # Text chunk received
                        chunk_text = event.delta if hasattr(event, 'delta') else ""
                        if chunk_text:
                            full_content += chunk_text
                            yield {"type": "delta", "text": chunk_text}
                    
                    elif event.type == 'response.completed':
                        # Stream completed, extract usage
                        if hasattr(event, 'response') and hasattr(event.response, 'usage'):
                            usage = event.response.usage
                            usage_data = TokenUsage(
                                input_tokens=usage.input_tokens if usage else 0,
                                output_tokens=usage.output_tokens if usage else 0,
                                total_tokens=usage.total_tokens if usage else 0
                            )
            
            # Yield final result
            yield {
                "type": "done",
                "content": full_content,
                "usage": usage_data.model_dump() if usage_data else None,
                "conversation_id": conversation_id,
                "model": self.model
            }
            
        except Exception as e:
            print(f"OpenAI Streaming Error: {e}")
            yield {"type": "error", "message": str(e)}

    async def chat_stateful_with_tools_stream(
        self, 
        conversation_id: str, 
        message: str,
        instructions: Optional[str] = None,
        max_output_tokens: Optional[int] = settings.MAX_OUTPUT_TOKENS,
        use_tools: bool = True
    ):
        """
        Streaming version of chat_stateful_with_tools.
        Handles tool calls and response streaming in a single continuous loop.
        Ensures text chunks are yielded immediately as they arrive.
        """
        try:
            tool_results = []
            
            # Initial input for the conversation turn
            next_input = [{"role": "user", "content": message}]
            
            # Keep looping until the model decides to stop (no more tool calls)
            while True:
                # Stream response from OpenAI
                stream = await self.async_client.responses.create(
                    model=self.model,
                    conversation=conversation_id,
                    input=next_input,
                    instructions=instructions,
                    tools=TOOLS_SCHEMA if use_tools else None,
                    max_output_tokens=max_output_tokens,
                    stream=True
                )
                
                # Reset input for next iteration
                next_input = []
                
                # State for current turn
                # item_id -> {call_id, name, args}
                pending_tools = {} 
                full_content = ""
                usage_data = None
                
                async for event in stream:
                    if not hasattr(event, 'type'):
                        continue
                        
                    # 1. Text Delta (Stream immediately)
                    if event.type == 'response.output_text.delta':
                        chunk_text = event.delta if hasattr(event, 'delta') else ""
                        if chunk_text:
                            full_content += chunk_text
                            yield {"type": "delta", "text": chunk_text}
                    
                    # 2. Tool Call Detection (Start)
                    elif event.type == 'response.output_item.added':
                        if hasattr(event, 'item') and event.item.type == 'function_call':
                            item_id = event.item.id # The specific item ID in this response
                            call_id = event.item.call_id
                            name = event.item.name
                            
                            pending_tools[item_id] = {
                                "call_id": call_id,
                                "name": name,
                                "args": ""
                            }
                            
                            # Notify client immediately that a tool is being called
                            yield {
                                "type": "tool_call", 
                                "name": name, 
                                "args": {} 
                            }
                    
                    # 3. Tool Args (Done event has full args)
                    elif event.type == 'response.function_call_arguments.done':
                        item_id = event.item_id
                        if item_id in pending_tools:
                            pending_tools[item_id]["args"] = event.arguments

                    # 4. Completion
                    elif event.type == 'response.completed':
                        if hasattr(event, 'response') and hasattr(event.response, 'usage'):
                            usage = event.response.usage
                            usage_data = TokenUsage(
                                input_tokens=usage.input_tokens if usage else 0,
                                output_tokens=usage.output_tokens if usage else 0,
                                total_tokens=usage.total_tokens if usage else 0
                            )

                # After stream ends for this turn, check if we have tool calls to execute
                if pending_tools:
                    # Execute all tools found in this turn
                    for item_id, tool_info in pending_tools.items():
                        tool_name = tool_info["name"]
                        tool_args_str = tool_info["args"]
                        tool_call_id = tool_info["call_id"]
                        
                        try:
                            tool_args = json.loads(tool_args_str) if tool_args_str else {}
                        except json.JSONDecodeError:
                            print(f"Error decoding args for {tool_name}: {tool_args_str}")
                            tool_args = {}

                        print(f"🔧 [TOOL CALL] {tool_name}({tool_args})")
                        
                        # Execute the tool
                        result = execute_tool(tool_name, tool_args)
                        
                        tool_results.append({
                            "tool": tool_name,
                            "args": tool_args,
                            "result": json.loads(result)
                        })
                        
                        print(f"   → Result: {result[:100]}..." if len(result) > 100 else f"   → Result: {result}")
                        
                        # Add output to next input
                        next_input.append({
                            "type": "function_call_output",
                            "call_id": tool_call_id,
                            "output": result
                        })
                    
                    # Continue the while loop to submit tool outputs
                    continue
                else:
                    # No tool calls, we are done
                    break

            # Yield final result
            yield {
                "type": "done",
                "content": full_content,
                "usage": usage_data.model_dump() if usage_data else None,
                "conversation_id": conversation_id,
                "model": self.model,
                "tool_results": tool_results
            }

        except Exception as e:
            print(f"OpenAI Streaming with Tools Error: {e}")
            yield {"type": "error", "message": str(e)}