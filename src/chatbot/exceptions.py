"""Custom exceptions for the chatbot service.

This module defines custom exception classes for different error scenarios
in the chatbot service, allowing for more specific error handling and
better error messages.
"""
from typing import Optional, Dict, Any


class ChatbotError(Exception):
    """Base exception for all chatbot-related errors."""
    def __init__(
        self,
        message: str = "An error occurred in the chatbot service",
        code: str = "chatbot_error",
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class SessionError(ChatbotError):
    """Base exception for session-related errors."""
    def __init__(
        self,
        message: str = "A session error occurred",
        code: str = "session_error",
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message, code, status_code, details)


class SessionNotFoundError(SessionError):
    """Raised when a requested session is not found."""
    def __init__(self, session_id: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=f"Session not found: {session_id}",
            code="session_not_found",
            status_code=404,
            details={"session_id": session_id, **(details or {})}
        )


class SessionLimitExceededError(SessionError):
    """Raised when the maximum number of concurrent sessions is exceeded."""
    def __init__(self, max_sessions: int, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=f"Maximum number of concurrent sessions ({max_sessions}) exceeded",
            code="session_limit_exceeded",
            status_code=429,
            details={"max_sessions": max_sessions, **(details or {})}
        )


class SessionExpiredError(SessionError):
    """Raised when a session has expired due to inactivity."""
    def __init__(self, session_id: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=f"Session expired: {session_id}",
            code="session_expired",
            status_code=401,
            details={"session_id": session_id, **(details or {})}
        )


class AuthenticationError(ChatbotError):
    """Raised when authentication fails."""
    def __init__(self, message: str = "Authentication failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="authentication_error",
            status_code=401,
            details=details or {}
        )


class AuthorizationError(ChatbotError):
    """Raised when a user is not authorized to perform an action."""
    def __init__(self, message: str = "Not authorized", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="authorization_error",
            status_code=403,
            details=details or {}
        )


class ValidationError(ChatbotError):
    """Raised when input validation fails."""
    def __init__(self, message: str = "Validation error", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="validation_error",
            status_code=400,
            details=details or {}
        )


class RateLimitExceededError(ChatbotError):
    """Raised when a rate limit is exceeded."""
    def __init__(self, limit: int, window: int, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=f"Rate limit exceeded: {limit} requests per {window} seconds",
            code="rate_limit_exceeded",
            status_code=429,
            details={
                "limit": limit,
                "window_seconds": window,
                **(details or {})
            }
        )


class ChatServiceError(ChatbotError):
    """Raised when an error occurs in the chat service."""
    def __init__(self, message: str = "Chat service error", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="chat_service_error",
            status_code=500,
            details=details or {}
        )


class ToolExecutionError(ChatbotError):
    """Raised when a tool execution fails."""
    def __init__(self, tool_name: str, error: Exception, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=f"Error executing tool '{tool_name}': {str(error)}",
            code="tool_execution_error",
            status_code=500,
            details={
                "tool": tool_name,
                "error": str(error),
                "error_type": error.__class__.__name__,
                **(details or {})
            }
        )


class LLMError(ChatbotError):
    """Raised when an error occurs with the LLM service."""
    def __init__(self, message: str = "LLM service error", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="llm_error",
            status_code=500,
            details=details or {}
        )


class WorkflowError(ChatbotError):
    """Raised when an error occurs during workflow execution."""
    def __init__(
        self,
        workflow_name: str,
        message: str = "Workflow execution failed",
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=f"{message} in workflow '{workflow_name}'",
            code="workflow_error",
            status_code=500,
            details={
                "workflow": workflow_name,
                **(details or {})
            }
        )


class ConfigurationError(ChatbotError):
    """Raised when there is a configuration error."""
    def __init__(self, message: str = "Configuration error", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="configuration_error",
            status_code=500,
            details=details or {}
        )
