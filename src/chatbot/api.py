from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect, Depends, status, Request, BackgroundTasks, Body
from fastapi.responses import JSONResponse
from typing import Dict, Any, Optional, List
import logging
import json
import time
from datetime import datetime
from pydantic import BaseModel, Field

from .models import ChatRequest, ChatResponse, Message, MessageRole
from .service import get_chat_service, get_chat_service
from .session import session_manager
from .websocket import connection_manager, websocket_endpoint
from .exceptions import (
    SessionNotFoundError,
    SessionLimitExceededError,
    ChatServiceError
)

logger = logging.getLogger(__name__)

# API Models
class SessionCreateResponse(BaseModel):
    """Response model for session creation."""
    session_id: str = Field(..., description="The unique session identifier")
    created_at: datetime = Field(..., description="When the session was created")
    expires_in: int = Field(..., description="Session timeout in seconds")

class SessionInfo(BaseModel):
    """Detailed information about a chat session."""
    session_id: str
    created_at: datetime
    last_activity: Optional[datetime] = None
    message_count: int
    metadata: Dict[str, Any] = {}
    workflow_type: Optional[str] = None

class SessionListResponse(BaseModel):
    """Response model for listing sessions."""
    sessions: List[SessionInfo]
    total: int
    limit: int
    offset: int

class ErrorResponse(BaseModel):
    """Standard error response model."""
    error: str
    code: str
    details: Optional[Dict[str, Any]] = None

# API Router
router = APIRouter(
    prefix="/chatbot",
    tags=["chat"],
    responses={
        404: {"model": ErrorResponse, "description": "Resource not found"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    },
)

# Exception handler middleware
class ExceptionHandlerMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        try:
            response = await self.app(scope, receive, send)
            return response
        except Exception as e:
            logger.error(f"Unhandled exception: {e}", exc_info=True)
            response = await format_error_response(e)
            await send(response)

async def format_error_response(exception: Exception) -> Dict[str, Any]:
    """Format an exception as an error response."""
    if isinstance(exception, SessionNotFoundError):
        error_detail = {
            "error": str(exception), 
            "code": "session_not_found",
            "status_code": status.HTTP_404_NOT_FOUND
        }
    elif isinstance(exception, SessionLimitExceededError):
        error_detail = {
            "error": str(exception), 
            "code": "session_limit_exceeded",
            "status_code": status.HTTP_429_TOO_MANY_REQUESTS
        }
    elif isinstance(exception, ChatServiceError):
        error_detail = {
            "error": str(exception), 
            "code": "chat_service_error",
            "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR
        }
    else:
        error_detail = {
            "error": "Internal server error", 
            "code": "internal_error",
            "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR
        }
    
    return error_detail

# API Endpoints
@router.post(
    "", 
    response_model=ChatResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid request"},
        413: {"model": ErrorResponse, "description": "Request too large"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    }
)
async def chat(chat_request: ChatRequest, background_tasks: BackgroundTasks) -> ChatResponse:
    """
    Process a chat message.
    
    This endpoint accepts a chat message and returns the assistant's response.
    It supports both text and tool-based interactions.
    """
    try:
        # Get the chat service instance
        service = await get_chat_service()
        # Process the message
        response = await service.process_message(chat_request)
        return response
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error: {e}", exc_info=True)
        error_detail = await format_error_response(ValueError("Invalid JSON payload"))
        raise HTTPException(
            status_code=error_detail.pop("status_code"),
            detail=error_detail
        )
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        logger.error(f"Error processing chat message: {e}", exc_info=True)
        error_detail = await format_error_response(e)
        raise HTTPException(
            status_code=error_detail.pop("status_code"),
            detail=error_detail
        )

@router.websocket("/ws/{session_id}")
async def websocket_chat(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint for real-time chat with session persistence.
    
    This endpoint maintains a persistent WebSocket connection for a given session ID,
    allowing for bidirectional communication between the client and the chat service.
    """
    await websocket_endpoint(websocket, session_id)

@router.websocket("/ws")
async def websocket_chat_new(websocket: WebSocket):
    """
    WebSocket endpoint for new chat sessions.
    
    Automatically generates a new session ID for the WebSocket connection.
    """
    await websocket_endpoint(websocket)

class SessionCreateRequest(BaseModel):
    """Request model for creating a new chat session."""
    user_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if hasattr(v, 'isoformat') else v
        }

@router.post(
    "/sessions/", 
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "Invalid request"},
        429: {"description": "Too many sessions"},
        500: {"description": "Internal server error"}
    }
)
async def create_session(request: Dict[str, Any] = Body(default=None)) -> Dict[str, Any]:
    """
    Create a new chat session.
    
    Expected request format: {
        "user_id": "optional_user_id",
        "metadata": {}
            "core_dataset": {...},  // Optional
            "historical_data": {...}  // Optional
        }
    }
    
    Returns: {"session_id": "uuid", "created_at": "timestamp"}
    """
    try:
        # Parse request data - handle both direct metadata and root-level fields
        request_data = request or {}
        user_id = request_data.get('user_id')
        
        # Handle metadata - can be at root or in a metadata object
        metadata = {}
        if 'metadata' in request_data and isinstance(request_data['metadata'], dict):
            metadata.update(request_data['metadata'])
        
        # Also accept core_dataset and historical_data at root level for backward compatibility
        if 'core_dataset' in request_data:
            metadata['core_dataset'] = request_data['core_dataset']
        if 'historical_data' in request_data:
            metadata['historical_data'] = request_data['historical_data']
            
        # Get chat service and create the session
        chat_service = await get_chat_service()
        session_id = await chat_service.create_session(user_id=user_id, **metadata)
        
        # Get the created session
        session = await session_manager.get_session(session_id)
        
        if not session:
            logger.error(f"Failed to create session - session not found after creation: {session_id}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=format_error_response(RuntimeError("Failed to create session"))
            )
        
        # Prepare response data
        response_data = {
            "session_id": session_id,
            "created_at": session.created_at,
            "expires_in": session_manager.session_timeout
        }
        
        logger.info(f"Created new session: {session_id} for user: {user_id or 'anonymous'}")
        return response_data
    except Exception as e:
        logger.error(f"Error creating session: {e}", exc_info=True)
        raise

@router.get(
    "/sessions/{session_id}", 
    response_model=SessionInfo,
    responses={
        404: {"model": ErrorResponse, "description": "Session not found"}
    }
)
async def get_session(session_id: str) -> Dict[str, Any]:
    """
    Get information about a specific chat session.
    
    Returns metadata including creation time, last activity, and message count.
    """
    try:
        session = await session_manager.get_session(session_id)
        if not session:
            raise SessionNotFoundError(f"Session {session_id} not found")
            
        return {
            "session_id": session.session_id,
            "created_at": session.created_at,
            "last_activity": session.last_activity,
            "message_count": len(session.messages),
            "metadata": session.metadata,
            "workflow_type": session.workflow_type
        }
    except Exception as e:
        logger.error(f"Error getting session {session_id}: {e}", exc_info=True)
        raise

@router.get(
    "/sessions", 
    response_model=SessionListResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid pagination parameters"}
    }
)
async def list_sessions(
    limit: int = 100, 
    offset: int = 0
) -> Dict[str, Any]:
    """
    List all active chat sessions with pagination.
    
    Returns a paginated list of sessions with basic information.
    """
    try:
        if limit < 1 or limit > 1000:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=format_error_response(
                    ValueError("Limit must be between 1 and 1000")
                )
            )
            
        sessions = await session_manager.list_sessions(limit=limit, offset=offset)
        return {
            "sessions": sessions,
            "total": len(sessions),  # This should be total count in a real implementation
            "limit": limit,
            "offset": offset
        }
    except Exception as e:
        logger.error(f"Error listing sessions: {e}", exc_info=True)
        raise

@router.post(
    "/sessions/{session_id}/message",
    response_model=Dict[str, Any],
    responses={
        200: {"description": "Chat response"},
        404: {"description": "Session not found"},
        400: {"description": "Invalid request"},
        500: {"description": "Internal server error"}
    }
)
async def send_chat_message(
    session_id: str, 
    request: Dict[str, Any] = Body(...)
) -> Dict[str, Any]:
    """
    Send a chat message to an existing session.
    
    Processes the user's message and returns the assistant's response.
    Expected request format: {"text": "message"}
    Response format: {"text": "response"}
    """
    start_time = time.time()
    logger.info(f"Processing chat message for session {session_id}")
    
    try:
        # Extract message from request (frontend sends 'text' field)
        message = request.get('text', '').strip()
        if not message:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": "Bad Request", "message": "Message cannot be empty"}
            )
            
        # Get the chat service
        chat_service = await get_chat_service()
        
        # Process the message using the chat service
        logger.info(f"Processing message: {message[:100]}...")
        response = await chat_service.process_message(
            ChatRequest(
                message=message,
                session_id=session_id,
                metadata=request.get('metadata', {})
            )
        )
        
        # Log the response time
        response_time = time.time() - start_time
        logger.info(f"Chat response generated in {response_time:.2f}s")
        
        # Return response in format expected by frontend
        return {
            "text": response.response,  # Frontend expects 'text' field
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException as he:
        # Re-raise HTTP exceptions as-is
        logger.error(f"HTTP error in chat message: {he.detail}")
        raise he
    except Exception as e:
        # Handle other exceptions
        logger.error(f"Error in chat message: {str(e)}", exc_info=True)
        error_detail = str(e)
        if hasattr(e, 'detail'):
            error_detail = e.detail
        elif hasattr(e, 'message'):
            error_detail = e.message
            
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Internal server error", "message": error_detail}
        )

@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"model": ErrorResponse, "description": "Session not found"}
    }
)
async def delete_session(session_id: str):
    """
    Delete a chat session.
    
    Removes the session and all associated data. This action cannot be undone.
    """
    try:
        success = await session_manager.delete_session(session_id)
        if not success:
            raise SessionNotFoundError(f"Session {session_id} not found")
        return None
    except Exception as e:
        logger.error(f"Error deleting session {session_id}: {e}", exc_info=True)
        raise

@router.get("/health", status_code=status.HTTP_200_OK)
async def health_check() -> Dict[str, Any]:
    """Health check endpoint for the chat service."""
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "chat-api",
        "version": "1.0.0"
    }
