import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple, cast
from uuid import uuid4
import os
import json

from .models import ChatRequest, ChatResponse, ChatContext, Message, MessageRole
from .session import session_manager
from .workflows import get_workflow, BaseWorkflow, ProWorkflow
from .exceptions import (
    SessionLimitExceededError,
    ChatServiceError,
    ToolExecutionError,
    LLMError,
    ValidationError
)

logger = logging.getLogger(__name__)

class RateLimiter:
    """Simple rate limiter for chat requests."""
    
    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        """Initialize the rate limiter.
        
        Args:
            max_requests: Maximum number of requests allowed in the time window
            window_seconds: Time window in seconds
        """
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: Dict[str, List[datetime]] = {}
        self.lock = asyncio.Lock()
    
    async def check_rate_limit(self, client_id: str) -> bool:
        """Check if a request should be rate limited.
        
        Args:
            client_id: Unique identifier for the client
            
        Returns:
            bool: True if the request is allowed, False if rate limited
        """
        async with self.lock:
            now = datetime.utcnow()
            window_start = now - timedelta(seconds=self.window_seconds)
            
            # Clean up old requests
            if client_id in self.requests:
                self.requests[client_id] = [
                    t for t in self.requests[client_id] 
                    if t > window_start
                ]
            else:
                self.requests[client_id] = []
            
            # Check rate limit
            if len(self.requests[client_id]) >= self.max_requests:
                return False
            
            # Record the new request
            self.requests[client_id].append(now)
            return True


class ChatService:
    """Main chat service handling incoming chat requests and session management.
    
    This service is responsible for:
    - Processing chat messages through the appropriate workflow
    - Managing chat sessions and their lifecycle
    - Handling rate limiting and request validation
    - Coordinating between different components (LLM, tools, workflows)
    """
    
    def __init__(self, max_sessions: int = 1000, core_dataset: Optional[Any] = None, 
                 historical_data: Optional[Any] = None, api_key: Optional[str] = None):
        """Initialize the chat service.
        
        Args:
            max_sessions: Maximum number of concurrent sessions to allow
            core_dataset: The main dataset for the application
            historical_data: Historical forecast data
            api_key: Optional API key for the model. If not provided, will look for GOOGLE_API_KEY environment variable
        """
        self.max_sessions = max_sessions
        self.rate_limiter = RateLimiter()
        self._workflows: Dict[str, BaseWorkflow] = {}
        self.core_dataset = core_dataset
        self.historical_data = historical_data
        self.api_key = 'AIzaSyAQBrliIdY27FCltkuStHNGDgLtuFjvXrE'
    
    async def initialize(self) -> None:
        """Initialize the chat service and its dependencies."""
        # Initialize workflows with API key
        self._workflows = {
            'base': get_workflow('base', api_key=self.api_key),
            'pro': get_workflow('pro', api_key=self.api_key)
        }
        
        # Initialize workflow components
        for workflow in self._workflows.values():
            await workflow.initialize()
    
    async def shutdown(self) -> None:
        """Clean up resources used by the chat service."""
        for workflow in self._workflows.values():
            await workflow.shutdown()
    
    async def process_message(self, chat_request: ChatRequest) -> ChatResponse:
        """Process an incoming chat message.
        
        Args:
            chat_request: The chat request containing the message and session info
            
        Returns:
            ChatResponse: The response to send back to the user
            
        Raises:
            ValidationError: If the request is invalid
            RateLimitExceededError: If rate limit is exceeded
            ChatServiceError: For other processing errors
        """
        # Validate request
        if not chat_request.message or not chat_request.message.strip():
            raise ValidationError("Message cannot be empty")
        
        # Check rate limit (using client IP or session ID as identifier)
        client_id = chat_request.client_ip or chat_request.session_id or "default"
        if not await self.rate_limiter.check_rate_limit(client_id):
            raise RateLimitExceededError(
                limit=self.rate_limiter.max_requests,
                window=self.rate_limiter.window_seconds
            )
        
        try:
            # Get or create session
            session_id, context = await self._get_or_create_session(chat_request)
            
            # Determine workflow type based on message content and session state
            workflow_type = await self._determine_workflow(chat_request.message, context)
            workflow = self._workflows.get(workflow_type, self._workflows['base'])
            
            # Add user message to context
            context.add_message(
                role=MessageRole.USER,
                content=chat_request.message,
                timestamp=datetime.utcnow().isoformat()
            )
            
            # Process the message using the workflow
            result = await workflow.process(context, chat_request.message)
            
            # Add assistant response to context
            if result.response:
                context.add_message(
                    role=MessageRole.ASSISTANT,
                    content=result.response,
                    timestamp=datetime.utcnow().isoformat()
                )
            
            # Create and return the response
            return ChatResponse(
                response=result.response,
                session_id=session_id or "unknown-session",
                context_summary=context.to_prompt_context(),
                tool_results=getattr(result, 'tool_results', []),
                metadata={
                    "workflow_type": workflow_type,
                    "message_id": str(uuid4()),
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
        except Exception as e:
            # Convert to appropriate exception type if needed
            if not isinstance(e, (ValidationError, SessionLimitExceededError, ChatServiceError)):
                if "tool" in str(e).lower():
                    e = ToolExecutionError("unknown", e)
                elif "llm" in str(e).lower() or "model" in str(e).lower():
                    e = LLMError(str(e))
                else:
                    e = ChatServiceError(str(e))
            
            # Log the error with context
            session_id = getattr(chat_request, 'session_id', 'unknown')
            error_msg = str(e)
            error_type = e.__class__.__name__
            
            logger.error(
                "Error processing chat message: %s",
                error_msg,
                extra={
                    "session_id": session_id,
                    "client_ip": getattr(chat_request, 'client_ip', 'unknown'),
                    "user_input": getattr(chat_request, 'message', 'no message')[:500],
                    "error_type": error_type
                },
                exc_info=True
            )
            
            # Ensure we have a valid session ID for the response
            if session_id == 'unknown' and hasattr(chat_request, 'session_id'):
                session_id = chat_request.session_id or 'unknown-session'
            
            # Return an error response instead of raising an exception
            return ChatResponse(
                response=f"I'm sorry, an error occurred while processing your message: {error_msg}",
                session_id=session_id,
                context_summary=None,
                tool_results=[],
                metadata={
                    "error": True,
                    "error_type": error_type,
                    "message_id": str(uuid4()),
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
    
    async def _get_or_create_session(self, chat_request: ChatRequest) -> Tuple[str, ChatContext]:
        """Get an existing session or create a new one.
        
        Args:
            chat_request: The chat request
            
        Returns:
            Tuple of (session_id, ChatContext)
            
        Raises:
            SessionLimitExceededError: If maximum number of sessions is reached
        """
        try:
            if chat_request.session_id:
                context = await session_manager.get_session(chat_request.session_id)
                if context:
                    return chat_request.session_id, context
            
            # Create new session with metadata
            metadata = {
                "client_ip": chat_request.client_ip,
                "user_agent": getattr(chat_request, "user_agent", None),
                "created_via": "api"
            }
            
            session_id = await session_manager.create_session(
                user_id=getattr(chat_request, "user_id", None),
                metadata=metadata,
                core_dataset=self.core_dataset,
                historical_data=self.historical_data
            )
            
            context = await session_manager.get_session(session_id)
            if not context:
                raise ChatServiceError("Failed to create new session")
                
            return session_id, context
            
        except Exception as e:
            logger.error(f"Error getting/creating session: {e}", exc_info=True)
            if "maximum number of sessions" in str(e).lower():
                raise SessionLimitExceededError(self.max_sessions) from e
            raise ChatServiceError("Failed to get or create session") from e
    
    async def _determine_workflow(self, message: str, context: ChatContext) -> str:
        """Determine which workflow to use for processing the message.

        Args:
            message: The user message
            context: The current chat context

        Returns:
            str: The workflow type ('base' or 'pro')
        """
        # If workflow is already set in context, use that
        if context.workflow_type:
            return context.workflow_type
        
        # Otherwise, use LLM to decide the workflow
        from .workflows import ProWorkflow  # Import to get the prompt

        # Build the prompt
        prompt = ProWorkflow.WORKFLOW_DECISION_PROMPT.format(
            context=context.to_prompt_context(),
            user_message=message
        )

        # Call the LLM
        response_text = await self._call_llm(prompt)
        
        logger.info(f"Workflow decision prompt: {prompt}")
        logger.info(f"Workflow decision response: {response_text}")
        
        try:
            decision = json.loads(response_text)
            workflow_type = decision.get('workflow', 'base').lower()
            # Set the workflow type in the context for future messages
            context.workflow_type = workflow_type
            return workflow_type
        except Exception as e:
            logger.error(f"Failed to parse workflow decision: {e}. Using base workflow.")
            return "base"
    
    async def create_session(self, user_id: Optional[str] = None, **metadata) -> str:
        """Create a new chat session.
        
        Args:
            user_id: Optional user ID to associate with the session
            **metadata: Additional metadata for the session
            
        Returns:
            str: The new session ID
            
        Raises:
            SessionLimitExceededError: If maximum number of sessions is reached
        """
        try:
            return await session_manager.create_session(user_id=user_id, **metadata)
        except Exception as e:
            logger.error(f"Error creating session: {e}", exc_info=True)
            if "maximum number of sessions" in str(e).lower():
                raise SessionLimitExceededError(self.max_sessions) from e
            raise ChatServiceError("Failed to create session") from e
    
    async def get_session_info(self, session_id: str) -> Dict[str, Any]:
        """Get information about a session.
        
        Args:
            session_id: The session ID to look up
            
        Returns:
            Dict with session information
            
        Raises:
            SessionNotFoundError: If the session does not exist
        """
        try:
            context = await session_manager.get_session(session_id)
            if not context:
                raise SessionNotFoundError(session_id)
                
            return {
            "session_id": context.session_id,
            "created_at": context.created_at.isoformat(),
            "message_count": len(context.messages),
            "workflow_type": context.workflow_type,
            "last_activity": context.last_activity.isoformat() if context.last_activity else None,
            "metadata": context.metadata
                    }        
        except Exception as e:
            logger.error(f"Error getting session info for {session_id}: {e}", exc_info=True)
            raise ChatServiceError("Failed to get session info") from e
    
    async def delete_session(self, session_id: str) -> bool:
        """Delete a chat session.
        
        Args:
            session_id: The session ID to delete
            
        Returns:
            bool: True if the session was deleted, False if not found
            
        Raises:
            ChatServiceError: If there's an error deleting the session
        """
        try:
            return await session_manager.delete_session(session_id)
        except Exception as e:
            logger.error(f"Error deleting session {session_id}: {e}", exc_info=True)
            raise ChatServiceError("Failed to delete session") from e
    
    async def list_sessions(self, limit: int = 100, offset: int = 0) -> Dict[str, Any]:
        """List active chat sessions with pagination.
        
        Args:
            limit: Maximum number of sessions to return
            offset: Number of sessions to skip
            
        Returns:
            Dict with session list and pagination info
            
        Raises:
            ChatServiceError: If there's an error listing sessions
        """
        try:
            sessions = await session_manager.list_sessions(limit=limit, offset=offset)
            total = len(await session_manager.list_sessions(limit=1000))  # Simple count
            
            return {
                "sessions": sessions,
                "total": total,
                "limit": limit,
                "offset": offset
            }
        except Exception as e:
            logger.error(f"Error listing sessions: {e}", exc_info=True)
            raise ChatServiceError("Failed to list sessions") from e
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get service statistics.
        
        Returns:
            Dict with service statistics
            
        Raises:
            ChatServiceError: If there's an error getting statistics
        """
        try:
            session_stats = session_manager.get_stats()
            return {
                "sessions": {
                    "active": session_stats.get("active_sessions", 0),
                    "created": session_stats.get("sessions_created", 0),
                    "deleted": session_stats.get("sessions_deleted", 0),
                    "expired": session_stats.get("sessions_expired", 0),
                    "max": self.max_sessions
                },
                "rate_limiting": {
                    "max_requests": self.rate_limiter.max_requests,
                    "window_seconds": self.rate_limiter.window_seconds
                },
                "workflows": {
                    "available": list(self._workflows.keys()),
                    "active": len([w for w in self._workflows.values() if w.is_initialized])
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        except Exception as e:
            logger.error(f"Error getting service stats: {e}", exc_info=True)
            raise ChatServiceError("Failed to get service statistics") from e


# Global service instance with lazy initialization
_chat_service_instance = None

async def get_chat_service(core_dataset: Optional[Any] = None, historical_data: Optional[Any] = None, 
                         api_key: Optional[str] = None) -> ChatService:
    """Get or create the global chat service instance.
    
    This function ensures the service is properly initialized before use.
    
    Args:
        core_dataset: The main dataset for the application
        historical_data: Historical forecast data
        api_key: Optional API key for the model. If not provided, will look for GOOGLE_API_KEY environment variable
        
    Returns:
        ChatService: The global chat service instance
    """
    global _chat_service_instance
    
    if _chat_service_instance is None:
        _chat_service_instance = ChatService(
            core_dataset=core_dataset, 
            historical_data=historical_data,
            api_key=api_key or os.environ.get('GOOGLE_API_KEY')
        )
        await _chat_service_instance.initialize()
        
        # Register cleanup on application shutdown
        import atexit
        import asyncio
        
        def cleanup():
            if not _chat_service_instance:
                return
                
            try:
                # Try to get the running event loop
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If there's a running loop, create a task
                    loop.create_task(_chat_service_instance.shutdown())
                else:
                    # If no running loop, run the coroutine directly
                    loop.run_until_complete(_chat_service_instance.shutdown())
            except RuntimeError as e:
                if 'no running event loop' in str(e):
                    # If no event loop is running, create a new one
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    loop.run_until_complete(_chat_service_instance.shutdown())
                    loop.close()
                else:
                    logger.error(f"Error during cleanup: {e}")
            except Exception as e:
                logger.error(f"Unexpected error during cleanup: {e}")
        
        atexit.register(cleanup)
    
    return _chat_service_instance

# Global service instance for direct import
chat_service: Optional[ChatService] = None

async def init_chat_service(core_dataset: Optional[Any] = None, 
                          historical_data: Optional[Any] = None,
                          api_key: Optional[str] = None) -> None:
    """Initialize the global chat service instance.
    
    This should be called during application startup.
    
    Args:
        core_dataset: The main dataset for the application
        historical_data: Historical forecast data
        api_key: Optional API key for the model. If not provided, will look for GOOGLE_API_KEY environment variable
    """
    global chat_service
    if chat_service is None:
        chat_service = await get_chat_service(
            core_dataset=core_dataset, 
            historical_data=historical_data,
            api_key=api_key
        )

async def close_chat_service():
    """Clean up the global chat service instance.
    
    This should be called during application shutdown.
    """
    global chat_service
    if chat_service:
        await chat_service.shutdown()
        chat_service = None
