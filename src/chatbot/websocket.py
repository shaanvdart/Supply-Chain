import asyncio
import json
import logging
import time
from typing import Dict, Any, Optional, List, Tuple, cast
from uuid import uuid4

from fastapi import WebSocket, WebSocketDisconnect, status
from fastapi.websockets import WebSocketState
from pydantic import ValidationError

from .models import ChatRequest, ChatResponse, MessageRole
from .service import chat_service, get_chat_service
from .exceptions import (
    SessionLimitExceededError,
    RateLimitExceededError,
    ChatServiceError,
    ValidationError as ChatValidationError
)

logger = logging.getLogger(__name__)

class ConnectionManager:
    """Manages WebSocket connections with enhanced features.
    
    Features:
    - Connection state tracking
    - Heartbeat/ping-pong
    - Rate limiting
    - Connection cleanup
    - Broadcast with filtering
    """
    
    def __init__(self, ping_interval: int = 30, max_message_size: int = 1024 * 1024):
        """Initialize the connection manager.
        
        Args:
            ping_interval: Seconds between ping messages
            max_message_size: Maximum message size in bytes
        """
        self.active_connections: Dict[str, WebSocket] = {}
        self.connection_metadata: Dict[str, Dict[str, Any]] = {}
        self.ping_interval = ping_interval
        self.max_message_size = max_message_size
        self.lock = asyncio.Lock()
    
    async def connect(self, websocket: WebSocket, session_id: str, client_info: Optional[Dict] = None) -> str:
        """Accept a new WebSocket connection.
        
        Args:
            websocket: The WebSocket connection
            session_id: The session ID for this connection
            client_info: Optional client information (IP, user agent, etc.)
            
        Returns:
            str: The session ID
            
        Raises:
            RuntimeError: If the connection cannot be established
        """
        try:
            # Configure WebSocket with size limits
            await websocket.accept()
            
            async with self.lock:
                # Clean up any stale connections
                self._cleanup_stale_connections()
                
                # Store the connection
                self.active_connections[session_id] = websocket
                self.connection_metadata[session_id] = {
                    'connected_at': time.time(),
                    'last_activity': time.time(),
                    'client_info': client_info or {},
                    'message_count': 0,
                    'connection_id': str(uuid4())
                }
            
            logger.info(
                "New WebSocket connection established",
                extra={
                    'session_id': session_id,
                    'client_info': client_info
                }
            )
            
            return session_id
            
        except Exception as e:
            logger.error(
                "Failed to establish WebSocket connection",
                exc_info=True,
                extra={'session_id': session_id, 'error': str(e)}
            )
            if websocket.client_state != WebSocketState.DISCONNECTED:
                await websocket.close(code=status.WS_1013_TRY_AGAIN_LATER)
            raise RuntimeError("Failed to establish WebSocket connection") from e
    
    async def disconnect(self, session_id: str, code: int = status.WS_1000_NORMAL_CLOSURE) -> None:
        """Close a WebSocket connection.
        
        Args:
            session_id: The session ID to disconnect
            code: WebSocket close code
        """
        websocket = self.active_connections.get(session_id)
        if not websocket:
            return
            
        try:
            if websocket.client_state != WebSocketState.DISCONNECTED:
                await websocket.close(code=code)
        except Exception as e:
            logger.warning(
                f"Error closing WebSocket: {e}",
                extra={'session_id': session_id}
            )
        finally:
            async with self.lock:
                self.active_connections.pop(session_id, None)
                metadata = self.connection_metadata.pop(session_id, {})
                
                logger.info(
                    "WebSocket connection closed",
                    extra={
                        'session_id': session_id,
                        'duration': time.time() - metadata.get('connected_at', 0),
                        'messages_sent': metadata.get('message_count', 0)
                    }
                )
    
    async def send_json(self, session_id: str, data: Dict[str, Any]) -> bool:
        """Send JSON data to a specific connection.
        
        Args:
            session_id: The target session ID
            data: Data to send (must be JSON serializable)
            
        Returns:
            bool: True if sent successfully, False otherwise
        """
        websocket = self.active_connections.get(session_id)
        if not websocket or websocket.client_state != WebSocketState.CONNECTED:
            return False
            
        try:
            await websocket.send_json(data)
            
            # Update metadata
            if session_id in self.connection_metadata:
                self.connection_metadata[session_id]['last_activity'] = time.time()
                self.connection_metadata[session_id]['message_count'] += 1
                
            return True
            
        except (RuntimeError, WebSocketDisconnect) as e:
            logger.warning(
                f"WebSocket send failed: {e}",
                extra={'session_id': session_id}
            )
            await self.disconnect(session_id, status.WS_1011_INTERNAL_ERROR)
            return False
            
    async def broadcast(
        self, 
        message: Dict[str, Any], 
        exclude: Optional[List[str]] = None,
        session_filter: Optional[callable] = None
    ) -> Dict[str, int]:
        """Broadcast a message to multiple connections.
        
        Args:
            message: Message to broadcast
            exclude: List of session IDs to exclude
            session_filter: Optional filter function (session_id, metadata) -> bool
            
        Returns:
            Dict with success/failure counts
        """
        exclude = exclude or []
        results = {'sent': 0, 'failed': 0}
        
        for session_id in list(self.active_connections.keys()):
            if session_id in exclude:
                continue
                
            metadata = self.connection_metadata.get(session_id, {})
            
            # Apply filter if provided
            if session_filter and not session_filter(session_id, metadata):
                continue
                
            success = await self.send_json(session_id, message)
            if success:
                results['sent'] += 1
            else:
                results['failed'] += 1
                
        return results
    
    async def send_error(
        self, 
        session_id: str, 
        error: Exception, 
        error_type: str = "processing_error"
    ) -> None:
        """Send an error message to the client.
        
        Args:
            session_id: Target session ID
            error: The error that occurred
            error_type: Error type identifier
        """
        error_data = {
            "type": "error",
            "error": {
                "code": getattr(error, "code", "internal_error"),
                "message": str(error),
                "error_type": error_type
            },
            "timestamp": time.time()
        }
        
        await self.send_json(session_id, error_data)
    
    def _cleanup_stale_connections(self, timeout: int = 300) -> None:
        """Remove connections that haven't been active for a while.
        
        Args:
            timeout: Seconds of inactivity before considering a connection stale
        """
        if not self.connection_metadata:
            return
            
        now = time.time()
        stale = []
        
        for session_id, meta in self.connection_metadata.items():
            last_activity = meta.get('last_activity', 0)
            if now - last_activity > timeout:
                stale.append(session_id)
        
        for session_id in stale:
            logger.info(f"Cleaning up stale connection: {session_id}")
            asyncio.create_task(self.disconnect(session_id, status.WS_1008_POLICY_VIOLATION))
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """Get statistics about active connections."""
        now = time.time()
        return {
            'total_connections': len(self.active_connections),
            'connections': [
                {
                    'session_id': sid,
                    'duration': now - meta.get('connected_at', now),
                    'message_count': meta.get('message_count', 0),
                    'last_activity': now - meta.get('last_activity', now),
                    'client_info': meta.get('client_info', {})
                }
                for sid, meta in self.connection_metadata.items()
            ]
        }


# Global WebSocket manager instance
connection_manager = ConnectionManager()


async def websocket_endpoint(
    websocket: WebSocket, 
    session_id: Optional[str] = None,
    client_ip: Optional[str] = None,
    user_agent: Optional[str] = None
):
    """Handle WebSocket connections for chat with enhanced features.
    
    Args:
        websocket: The WebSocket connection
        session_id: Optional existing session ID
        client_ip: Client IP address for rate limiting
        user_agent: Client user agent string
    """
    # Initialize chat service if not already done
    chat_service = await get_chat_service()
    
    # Client information for logging and rate limiting
    client_info = {
        'ip': client_ip or 'unknown',
        'user_agent': user_agent or 'unknown'
    }
    
    try:
        # Create a new session if none provided
        if not session_id:
            try:
                session_id = await chat_service.create_session(
                    metadata={
                        'connection_type': 'websocket',
                        'client_info': client_info
                    }
                )
                logger.info(f"Created new chat session: {session_id}")
            except SessionLimitExceededError as e:
                await websocket.close(
                    code=status.WS_1013_TRY_AGAIN_LATER,
                    reason=str(e)
                )
                return
        
        # Connect the WebSocket
        try:
            await connection_manager.connect(websocket, session_id, client_info)
        except RuntimeError as e:
            logger.error(f"WebSocket connection failed: {e}")
            await websocket.close(code=status.WS_1013_TRY_AGAIN_LATER)
            return
        
        # Main message loop
        while True:
            try:
                # Receive message with timeout
                try:
                    data = await asyncio.wait_for(
                        websocket.receive_text(),
                        timeout=300  # 5 minute timeout
                    )
                except asyncio.TimeoutError:
                    # Send ping to check if client is still there
                    try:
                        await websocket.send_json({"type": "ping", "timestamp": time.time()})
                        continue
                    except:
                        raise WebSocketDisconnect()
                
                # Process the message
                await _process_websocket_message(session_id, data, client_info)
                
            except WebSocketDisconnect:
                logger.info(f"Client disconnected: {session_id}")
                break
                
            except Exception as e:
                logger.error(
                    f"Error in WebSocket handler: {e}", 
                    exc_info=True,
                    extra={'session_id': session_id}
                )
                await connection_manager.send_error(
                    session_id, 
                    ChatServiceError("An error occurred processing your message"),
                    "processing_error"
                )
    
    except Exception as e:
        logger.error(
            "Unexpected error in WebSocket handler", 
            exc_info=True,
            extra={'session_id': session_id or 'unknown'}
        )
    
    finally:
        # Clean up the connection
        if session_id:
            await connection_manager.disconnect(session_id)


async def _process_websocket_message(session_id: str, data: str, client_info: Dict[str, str]) -> None:
    """Process a single WebSocket message."""
    try:
        # Parse the message
        try:
            message = json.loads(data)
        except json.JSONDecodeError as e:
            raise ChatValidationError("Invalid JSON format") from e
        
        # Validate message structure
        if not isinstance(message, dict) or 'message' not in message:
            raise ChatValidationError("Message must contain 'message' field")
        
        # Create chat request
        chat_request = ChatRequest(
            message=message.get('message', ''),
            session_id=session_id,
            client_ip=client_info.get('ip'),
            user_agent=client_info.get('user_agent'),
            metadata={
                'message_id': str(uuid4()),
                'timestamp': time.time(),
                'message_type': message.get('type', 'text')
            }
        )
        
        # Process the message
        chat_service = await get_chat_service()
        response = await chat_service.process_message(chat_request)
        
        # Send the response
        await connection_manager.send_json(session_id, response.dict())
        
    except ChatValidationError as e:
        logger.warning(
            f"Validation error: {e}",
            extra={'session_id': session_id}
        )
        await connection_manager.send_error(
            session_id,
            e,
            "validation_error"
        )
        
    except RateLimitExceededError as e:
        logger.warning(
            f"Rate limit exceeded: {e}",
            extra={'session_id': session_id}
        )
        await connection_manager.send_error(
            session_id,
            e,
            "rate_limit_exceeded"
        )
        
    except Exception as e:
        logger.error(
            f"Error processing message: {e}",
            exc_info=True,
            extra={'session_id': session_id}
        )
        await connection_manager.send_error(
            session_id,
            ChatServiceError("An error occurred processing your message"),
            "processing_error"
        )
