"""Supply Chain Chatbot Backend.

This module provides a chatbot service for supply chain demand forecasting,
with support for both simple chat interactions and advanced tool-augmented workflows.
"""

from .api import router as chat_router
from .models import ChatRequest, ChatResponse, Message, MessageRole, ToolResult
from .service import ChatService, chat_service
from .session import SessionManager, session_manager
from .tools import BaseTool, get_tool, list_tools
from .websocket import ConnectionManager, connection_manager, websocket_endpoint
from .workflows import BaseWorkflow, ProWorkflow, get_workflow

__all__ = [
    # API
    'chat_router',
    
    # Models
    'ChatRequest',
    'ChatResponse',
    'Message',
    'MessageRole',
    'ToolResult',
    
    # Services
    'ChatService',
    'chat_service',
    
    # Session Management
    'SessionManager',
    'session_manager',
    
    # Tools
    'BaseTool',
    'get_tool',
    'list_tools',
    
    # WebSocket
    'ConnectionManager',
    'connection_manager',
    'websocket_endpoint',
    
    # Workflows
    'BaseWorkflow',
    'ProWorkflow',
    'get_workflow',
]