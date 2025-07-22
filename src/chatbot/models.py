from datetime import datetime
from typing import List, Dict, Any, Optional, Literal
from pydantic import BaseModel, Field, validator, HttpUrl, confloat, conint, PrivateAttr
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class MessageRole(str, Enum):
    """Represents the role of a message in the chat context."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class Message(BaseModel):
    """Represents a single message in the chat conversation."""
    role: MessageRole
    content: str
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the message was created"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata about the message"
    )

    @validator('content')
    def content_must_not_be_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('Message content cannot be empty')
        return v.strip()


class ToolResult(BaseModel):
    """Represents the result of a tool execution."""
    tool_name: str = Field(..., description="Name of the executed tool")
    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Parameters used for the tool execution"
    )
    result: Any = Field(..., description="Result of the tool execution")
    success: bool = Field(default=True, description="Whether the tool execution was successful")
    error: Optional[str] = Field(None, description="Error message if the tool execution failed")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the tool was executed"
    )
    execution_time: Optional[float] = Field(
        None,
        description="Time taken to execute the tool in seconds"
    )


class ChatContext(BaseModel):
    """Maintains the state and history of a chat session."""
    _core_dataset: Optional[Any] = PrivateAttr(default=None)
    _historical_data: Optional[Any] = PrivateAttr(default=None)
    session_id: str = Field(..., description="Unique identifier for the chat session")
    user_id: Optional[str] = Field(
        None,
        description="Optional identifier for the user (if authenticated)"
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="When the chat session was created"
    )
    last_activity: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp of the last activity in this session"
    )
    messages: List[Message] = Field(
        default_factory=list,
        description="List of messages in the conversation"
    )
    tool_results: List[ToolResult] = Field(
        default_factory=list,
        description="Results of any tool executions in this session"
    )
    workflow_type: Literal["base", "pro"] = Field(
        default="base",
        description="Type of workflow being used (base or pro)"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata for the chat session"
    )

    def __init__(self, **data: Any):
        super().__init__(**data)
        self._core_dataset = data.get('core_dataset')
        self._historical_data = data.get('historical_data')
    
    def add_message(self, role: MessageRole, content: str, **metadata) -> None:
        """Add a message to the chat context.
        
        Args:
            role: The role of the message sender
            content: The message content
            **metadata: Additional metadata to attach to the message
        """
        self.messages.append(Message(
            role=role,
            content=content,
            metadata=metadata or {}
        ))
        self.last_activity = datetime.utcnow()
    
    def add_tool_result(self, tool_name: str, parameters: Dict[str, Any], 
                       result: Any, success: bool = True, 
                       error: Optional[str] = None, execution_time: Optional[float] = None) -> None:
        """Add a tool execution result to the context.
        
        Args:
            tool_name: Name of the tool that was executed
            parameters: Parameters used for the tool execution
            result: Result of the tool execution
            success: Whether the tool execution was successful
            error: Error message if the tool execution failed
            execution_time: Time taken to execute the tool in seconds
        """
        self.tool_results.append(
            ToolResult(
                tool_name=tool_name,
                parameters=parameters,
                result=result,
                success=success,
                error=error,
                execution_time=execution_time
            )
        )
        self.last_activity = datetime.utcnow()
    
    def get_recent_messages(self, max_messages: int = 10) -> List[Message]:
        """Get recent messages, limited by max_messages.
        
        Args:
            max_messages: Maximum number of messages to return
            
        Returns:
            List of recent messages, most recent last
        """
        return self.messages[-max_messages:]
    
    def to_prompt_context(self, max_messages: int = 10) -> str:
        """Convert chat session state to a formatted string for LLM context.
        
        This includes both the conversation history and relevant application data
        from the session metadata.
        
        Args:
            max_messages: Maximum number of messages to include
            
        Returns:
            Formatted string containing application context and conversation history
        """
        import json
        from datetime import datetime
        
        context = []
        
        # 1. Add Application Context from metadata
        if self.metadata:
            context.append("## Application Context")
            
            # Sanitize and summarize metadata to avoid excessive length
            summary_metadata = {}
            for key, value in self.metadata.items():
                if isinstance(value, (list, dict)) and len(str(value)) > 500:
                    # For large data structures, just show the keys or a summary
                    if isinstance(value, list):
                        summary_metadata[key] = {
                            "type": "list",
                            "count": len(value),
                            "preview": value[:3] if value else []
                        }
                    elif isinstance(value, dict):
                        summary_metadata[key] = {
                            "type": "dict",
                            "keys": list(value.keys())[:10],
                            "has_more": len(value) > 10
                        }
                else:
                    summary_metadata[key] = value

            try:
                # Use compact JSON formatting
                metadata_str = json.dumps(summary_metadata, indent=2)
                context.append(metadata_str)
            except (TypeError, OverflowError) as e:
                logger.error(f"Could not serialize metadata for prompt: {e}")
                context.append("Error: Could not display application data.")
        else:
            context.append("No application context data available.")

        # 2. Add Conversation History
        if self.messages:
            context.append("\n## Conversation History")
            for msg in self.get_recent_messages(max_messages):
                role = msg.role.value.upper()
                content = msg.content
                timestamp = msg.timestamp.strftime("%Y-%m-%d %H:%M:%S") if hasattr(msg, 'timestamp') else ""
                context.append(f"{timestamp} {role}: {content}")
        
        # 3. Add tool execution summary if available
        if self.tool_results:
            context.append("\n## Tool Execution Summary")
            context.append(self.get_tool_result_summary())
                
        return "\n".join(str(item) for item in context)
    
    def get_tool_result_summary(self) -> str:
        """Get a summary of tool executions in this session."""
        if not self.tool_results:
            return "No tools have been used in this session."
            
        summary = ["## Tool Execution Summary\n"]
        for i, result in enumerate(self.tool_results, 1):
            status = "✅" if result.success else "❌"
            summary.append(
                f"{i}. {status} {result.tool_name} "
                f"(took {result.execution_time or 'N/A'}s)"
            )
        return "\n".join(summary)


class ChatRequest(BaseModel):
    """Request model for chat endpoint."""
    message: str = Field(..., min_length=1, max_length=4000, description="The user's message")
    session_id: Optional[str] = Field(
        None,
        min_length=1,
        max_length=100,
        description="Optional session ID to continue a conversation"
    )
    client_ip: Optional[str] = Field(
        None,
        description="IP address of the client for rate limiting and session management"
    )
    temperature: confloat(ge=0.0, le=2.0) = Field(
        0.7,
        description="Controls randomness in the response generation (0-2)"
    )
    max_tokens: conint(ge=1, le=4000) = Field(
        500,
        description="Maximum number of tokens to generate in the response"
    )
    stream: bool = Field(
        False,
        description="Whether to stream the response"
    )
    
    @validator('message')
    def validate_message(cls, v):
        v = v.strip()
        if not v:
            raise ValueError('Message cannot be empty or whitespace')
        return v


class ChatResponse(BaseModel):
    """Response model for chat endpoint."""
    response: str = Field(..., description="The assistant's response message")
    session_id: str = Field(..., description="The session ID for the conversation")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="When the response was generated"
    )
    context_summary: Optional[str] = Field(
        None,
        description="Summary of the conversation context"
    )
    tool_results: Optional[List[Dict[str, Any]]] = Field(
        None,
        description="Results of any tool executions during response generation"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata about the response"
    )
    
    def model_dump_json(self, **kwargs):
        """Override to ensure proper datetime serialization."""
        return super().model_dump_json(
            **{
                'exclude_none': True,
                'exclude': {'metadata'},
                **kwargs
            }
        )
