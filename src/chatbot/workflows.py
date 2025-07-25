import asyncio
import json
import logging
import time
from datetime import datetime
from enum import Enum, auto
from typing import Dict, Any, List, Optional, Type, TypeVar, Generic, Callable, Awaitable, cast
from typing_extensions import TypedDict, Literal
import google.generativeai as genai
from pydantic import BaseModel, ValidationError

from .models import ChatContext, Message, MessageRole, ToolResult
from .tools import get_tool, list_tools, ToolExecutionError, ToolNotFoundError
from .exceptions import (
    WorkflowError,
    LLMError,
    ToolExecutionError as ToolExecError,
    ValidationError as ChatValidationError
)

logger = logging.getLogger(__name__)
T = TypeVar('T', bound='WorkflowBase')


class WorkflowType(str, Enum):
    """Supported workflow types."""
    BASE = "base"
    PRO = "pro"


class ToolCall(TypedDict):
    """Structure for tool calls in the workflow."""
    tool_name: str
    parameters: Dict[str, Any]


class ToolDecision(TypedDict):
    """Structure for tool use decision."""
    use_tools: bool
    reasoning: str
    tool_calls: List[ToolCall]


class WorkflowResult(BaseModel):
    """Structured result from workflow processing."""
    response: str
    tool_results: Optional[List[Dict[str, Any]]] = None
    metadata: Dict[str, Any] = {}
    error: Optional[str] = None


class WorkflowBase:
    """Base class for chat workflows with common functionality."""
    
    def __init__(self, model_name: str = "gemini-2.5-flash", api_key: Optional[str] = 'AIzaSyAQBrliIdY27FCltkuStHNGDgLtuFjvXrE'):
        """Initialize the workflow with a specific model.
        
        Args:
            model_name: The name of the model to use for this workflow
            api_key: Optional API key for the model. If not provided, will look for GOOGLE_API_KEY environment variable
        """
        try:
            # Configure the API key if provided
            if api_key:
                genai.configure(api_key=api_key)
            
            # Verify API key is configured
            else:
                raise ValueError(
                    "No API key provided. Please set the GOOGLE_API_KEY environment variable "
                    "or pass the api_key parameter."
                )
                
            self.model = genai.GenerativeModel(model_name)
            self.model_name = model_name
            self.max_retries = 3
            self.retry_delay = 1.0
            logger.info(f"Initialized {self.__class__.__name__} with model {model_name}")
        except Exception as e:
            logger.error(f"Failed to initialize model {model_name}: {e}")
            raise WorkflowError(f"Failed to initialize model: {e}") from e
    
    async def process(self, context: ChatContext, user_message: str) -> WorkflowResult:
        """Process a user message and return a structured response.
        
        Args:
            context: The chat context with conversation history
            user_message: The user's message to process
            
        Returns:
            WorkflowResult: The result of processing the message
            
        Raises:
            WorkflowError: If there's an error processing the message
        """
        raise NotImplementedError
    
    async def _call_llm(
        self, 
        prompt: str, 
        max_retries: Optional[int] = None,
        retry_delay: Optional[float] = None
    ) -> str:
        """Call the language model with retry logic.
        
        Args:
            prompt: The prompt to send to the model
            max_retries: Maximum number of retry attempts (defaults to self.max_retries)
            retry_delay: Delay between retries in seconds (defaults to self.retry_delay)
            
        Returns:
            str: The model's response text
            
        Raises:
            LLMError: If all retry attempts fail
        """
        max_retries = max_retries or self.max_retries
        retry_delay = retry_delay or self.retry_delay
        last_error = None
        
        logger.debug(f"--- LLM Call Start ---")
        logger.debug(f"Prompt sent to model ({self.model_name}):\n{prompt}")

        for attempt in range(max_retries + 1):
            try:
                response = await self.model.generate_content_async(prompt)
                logger.debug(f"Raw response from model:\n{response.text}")
                logger.debug(f"--- LLM Call End ---")
                return response.text
            except Exception as e:
                last_error = e
                if attempt < max_retries:
                    logger.warning(
                        f"LLM call failed (attempt {attempt + 1}/{max_retries}): {e}"
                    )
                    await asyncio.sleep(retry_delay * (attempt + 1))  # Exponential backoff
                continue
        
        logger.error(f"LLM call failed after {max_retries} attempts: {last_error}")
        raise LLMError(f"Failed to get response from model: {last_error}")


class BaseWorkflow(WorkflowBase):
    """Simple workflow that uses a single LLM call without tool usage."""
    
    async def initialize(self) -> None:
        """Initialize the workflow.
        
        This method is called when the workflow is created.
        Can be overridden by subclasses to perform initialization.
        """
        # No initialization needed for the base workflow
        pass
    
    async def shutdown(self) -> None:
        """Clean up resources used by the workflow.
        
        This method is called when the workflow is being shut down.
        Can be overridden by subclasses to perform cleanup.
        """
        # No cleanup needed for the base workflow
        pass
    
    async def process(self, context: ChatContext, user_message: str) -> WorkflowResult:
        """Process a user message with a single LLM call."""
        start_time = time.time()
        logger.debug(f"Starting BaseWorkflow processing for message: {user_message[:100]}...")
        
        try:
            # Add user message to context
            context.add_message(MessageRole.USER, user_message)
            
            # Generate prompt with conversation history
            prompt = self._build_prompt(context, user_message)
            
            # Call LLM with retry logic
            assistant_message = await self._call_llm(prompt)
            
            # Add assistant response to context
            context.add_message(MessageRole.ASSISTANT, assistant_message)
            
            # Log successful processing
            duration = time.time() - start_time
            logger.info(
                f"BaseWorkflow processed message in {duration:.2f}s",
                extra={
                    'message_length': len(user_message),
                    'response_length': len(assistant_message),
                    'processing_time': duration
                }
            )
            
            return WorkflowResult(
                response=assistant_message,
                metadata={
                    'workflow_type': 'base',
                    'model': self.model_name,
                    'processing_time': duration
                }
            )
            
        except Exception as e:
            error_msg = f"Error in BaseWorkflow: {e}"
            logger.error(error_msg, exc_info=True)
            return WorkflowResult(
                response="I'm sorry, I encountered an error processing your request.",
                error=error_msg,
                metadata={
                    'workflow_type': 'base',
                    'error_type': e.__class__.__name__,
                    'timestamp': datetime.utcnow().isoformat()
                }
            )
    
    def _build_prompt(self, context: ChatContext, user_message: str) -> str:
        """Build an enhanced prompt for the LLM with supply chain context."""
        current_time = datetime.utcnow().isoformat()
        
        # Get available data sources from context
        available_data = []
        if hasattr(context, 'core_dataset') and context.core_dataset is not None:
            available_data.append("Core supply chain dataset")
        if hasattr(context, 'historical_data') and context.historical_data is not None:
            available_data.append("Historical forecast data")
        
        return f"""You are an expert supply chain analyst assistant. Your goal is to help users understand and analyze supply chain data, forecast demand, and optimize inventory.

Current Time: {current_time}

Available Data Sources:
- {chr(10).join(available_data) if available_data else 'No specific data sources available'}

When responding, follow these guidelines:
1. Be precise and data-driven in your responses
2. Reference specific metrics and trends when possible
3. If the request requires data analysis, explain your reasoning
4. For forecasting questions, consider seasonality and trends
5. When unsure, ask clarifying questions

Conversation History:
{context.to_prompt_context()}

User: {user_message}

Assistant:"""


class ProWorkflow(WorkflowBase):
    """Advanced workflow that can use tools and multi-step reasoning."""
    WORKFLOW_DECISION_PROMPT = """
You are an expert supply chain analyst. Your task is to decide which workflow to use for responding to a user's query.

Available workflows:
1. BaseWorkflow: For simple queries that can be answered directly without additional tools or complex reasoning.
2. ProWorkflow: For complex queries that require tool usage, multi-step reasoning, data analysis, or detailed explanations.

Context:
{context}

User's Query:
{user_message}

Instructions:
- Analyze the query and the context.
- If the query is straightforward (e.g., greetings, simple factual questions, or requests that don't require data analysis or tools), choose BaseWorkflow.
- If the query requires data analysis, complex reasoning, tool usage (e.g., forecasting, confidence intervals, historical comparisons), choose ProWorkflow.
- Output your decision in JSON format: { "workflow": "BaseWorkflow" | "ProWorkflow", "reasoning": "brief explanation" }

Examples:
Example 1:
Query: "Hello, how are you?"
Decision: BaseWorkflow
Reasoning: Simple greeting.

Example 2:
Query: "What was the demand for product X last month?"
Decision: BaseWorkflow
Reasoning: Simple factual question that can be answered from context.

Example 3:
Query: "Can you forecast the demand for product X for the next 6 months and show confidence intervals?"
Decision: ProWorkflow
Reasoning: Requires forecasting and confidence interval calculation tools.

Example 4:
Query: "Compare the historical demand of product X with the forecast for the next quarter and identify any anomalies."
Decision: ProWorkflow
Reasoning: Requires multi-step analysis and tool usage.

Now, make your decision.
"""
    
    def __init__(self, model_name: str = "gemini-2.5-flash", api_key: Optional[str] = None):
        """Initialize the Pro workflow with tools.
        
        Args:
            model_name: The name of the model to use
            api_key: Optional API key for the model. If not provided, will look for GOOGLE_API_KEY environment variable
        """
        super().__init__(model_name=model_name, api_key=api_key)
        self.tools = list_tools()
        self.max_tool_attempts = 2
        self.tool_decision_retries = 2
    
    async def initialize(self) -> None:
        """Initialize the Pro workflow."""
        # Initialize any required resources for the Pro workflow
        logger.info("Initializing Pro workflow")
        # No additional initialization needed for now
        
    async def shutdown(self) -> None:
        """Clean up resources used by the Pro workflow."""
        logger.info("Shutting down Pro workflow")
        # No additional cleanup needed for now
    
    async def process(self, context: ChatContext, user_message: str) -> WorkflowResult:
        """Process a user message with tool-augmented reasoning."""
        start_time = time.time()
        logger.debug(f"Starting ProWorkflow processing for message: {user_message[:100]}...")
        
        try:
            # Add user message to context
            context.add_message(MessageRole.USER, user_message)
            
            # Decide if we need to use any tools
            tool_decision = await self._make_tool_decision(context, user_message)
            
            if tool_decision.use_tools and tool_decision.tool_calls:
                # Execute tools and generate final response
                result = await self._execute_tools_and_respond(
                    context, 
                    tool_decision.tool_calls
                )
            else:
                # Fall back to base workflow if no tools are needed
                base_workflow = BaseWorkflow(self.model_name)
                result = await base_workflow.process(context, user_message)
            
            # Log successful processing
            duration = time.time() - start_time
            logger.info(
                f"ProWorkflow processed message in {duration:.2f}s",
                extra={
                    'message_length': len(user_message),
                    'response_length': len(result.response),
                    'processing_time': duration,
                    'tools_used': bool(result.tool_results)
                }
            )
            
            return result
            
        except Exception as e:
            error_msg = f"Error in ProWorkflow: {e}"
            logger.error(error_msg, exc_info=True)
            return WorkflowResult(
                response="I'm sorry, I encountered an error while processing your request with advanced features.",
                error=error_msg,
                metadata={
                    'workflow_type': 'pro',
                    'error_type': e.__class__.__name__,
                    'timestamp': datetime.utcnow().isoformat()
                }
            )
    
    async def _make_tool_decision(
        self, 
        context: ChatContext, 
        user_message: str
    ) -> ToolDecision:
        """Decide if tools should be used for this message."""
        last_error = None
        
        for attempt in range(self.tool_decision_retries + 1):
            try:
                prompt = self._build_tool_decision_prompt(context, user_message)
                response_text = await self._call_llm(prompt)
                
                # Parse and validate the response
                try:
                    decision = json.loads(response_text)
                    return ToolDecision(
                        use_tools=decision.get('use_tools', False),
                        reasoning=decision.get('reasoning', ''),
                        tool_calls=[
                            ToolCall(
                                tool_name=call['tool_name'],
                                parameters=call.get('parameters', {})
                            )
                            for call in decision.get('tool_calls', [])
                            if 'tool_name' in call
                        ]
                    )
                except (json.JSONDecodeError, KeyError, TypeError) as e:
                    last_error = f"Invalid tool decision format: {e}"
                    logger.warning(f"{last_error} (attempt {attempt + 1}/{self.tool_decision_retries + 1})")
                    continue
                    
            except Exception as e:
                last_error = f"Error in tool decision: {e}"
                logger.warning(f"{last_error} (attempt {attempt + 1}/{self.tool_decision_retries + 1})")
                continue
        
        # If we get here, all retries failed
        logger.warning(f"Falling back to no tools after {self.tool_decision_retries + 1} attempts. Last error: {last_error}")
        return ToolDecision(use_tools=False, reasoning="Failed to make tool decision", tool_calls=[])
    
    async def _execute_tools_and_respond(
        self, 
        context: ChatContext, 
        tool_calls: List[ToolCall]
    ) -> WorkflowResult:
        """Execute tools and generate a response based on the results."""
        tool_results: List[Dict[str, Any]] = []
        
        # Execute all tool calls in parallel
        tasks = [self._execute_single_tool(tool_call) for tool_call in tool_calls]
        tool_execution_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        for i, result in enumerate(tool_execution_results):
            tool_call = tool_calls[i]
            tool_name = tool_call['tool_name']
            
            if isinstance(result, Exception):
                error_msg = f"Error executing tool {tool_name}: {result}"
                logger.error(error_msg, exc_info=result)
                tool_results.append({
                    'tool_name': tool_name,
                    'parameters': tool_call['parameters'],
                    'success': False,
                    'error': str(result),
                    'error_type': result.__class__.__name__
                })
            else:
                tool_results.append({
                    'tool_name': tool_name,
                    'parameters': tool_call['parameters'],
                    'result': result,
                    'success': True
                })
                
                # Add successful tool results to context
                context.add_tool_result(
                    tool_name,
                    tool_call['parameters'],
                    result
                )
        
        # Generate final response using tool results
        return await self._generate_final_response(context, tool_results)
    
    async def _execute_single_tool(
        self, 
        tool_call: ToolCall,
        attempt: int = 1
    ) -> Any:
        """Execute a single tool with retry logic."""
        tool_name = tool_call['tool_name']
        parameters = tool_call['parameters']
        
        try:
            tool = get_tool(tool_name)
            if not tool:
                raise ToolNotFoundError(f"Tool not found: {tool_name}")
                
            logger.debug(f"Executing tool: {tool_name} with params: {parameters}")
            result = await tool.execute(parameters)
            return result
            
        except Exception as e:
            if attempt < self.max_tool_attempts:
                logger.warning(
                    f"Tool {tool_name} failed (attempt {attempt}/{self.max_tool_attempts}): {e}"
                )
                await asyncio.sleep(attempt * 0.5)  # Exponential backoff
                return await self._execute_single_tool(tool_call, attempt + 1)
            raise ToolExecError(f"Failed to execute tool {tool_name} after {self.max_tool_attempts} attempts: {e}") from e
    
    async def _generate_final_response(
        self, 
        context: ChatContext, 
        tool_results: List[Dict[str, Any]]
    ) -> WorkflowResult:
        """Generate the final response using tool results."""
        try:
            prompt = self._build_final_response_prompt(context, tool_results)
            assistant_message = await self._call_llm(prompt)
            
            # Add assistant response to context
            context.add_message(MessageRole.ASSISTANT, assistant_message)
            
            return WorkflowResult(
                response=assistant_message,
                tool_results=tool_results,
                metadata={
                    'workflow_type': 'pro',
                    'model': self.model_name,
                    'tools_used': [r['tool_name'] for r in tool_results]
                }
            )
            
        except Exception as e:
            error_msg = f"Error generating final response: {e}"
            logger.error(error_msg, exc_info=True)
            return WorkflowResult(
                response="I'm sorry, I encountered an error while generating a response.",
                tool_results=tool_results,
                error=error_msg,
                metadata={
                    'workflow_type': 'pro',
                    'error_type': e.__class__.__name__,
                    'timestamp': datetime.utcnow().isoformat()
                }
            )
    
    def _build_tool_decision_prompt(self, context: ChatContext, user_message: str) -> str:
        """Build the prompt for deciding tool use with supply chain context."""
        tools_schema = json.dumps([{
            "name": tool["name"],
            "description": tool["description"],
            "parameters": tool["parameters"]
        } for tool in self.tools], indent=2)
        
        current_time = datetime.utcnow().isoformat()
        
        return f"""# Supply Chain Analysis - Tool Selection

## Current Context
- Time: {current_time}
- Industry: {getattr(context, 'industry', 'Not specified')}
- User Role: {getattr(context, 'user_role', 'Not specified')}

## Available Tools
{tools_schema}

## Conversation History
{context.to_prompt_context()}

## User's Request
{user_message}

## Your Task
Analyze the user's request and determine if any tools should be used to provide the best response. Consider:
1. Does the request require data analysis or forecasting?
2. Would the response benefit from specific supply chain metrics?
3. Are there multiple tools that could be used in sequence?

## Response Format
Return a JSON object with this structure:
{{
    "use_tools": boolean,  // Whether to use tools
    "reasoning": "Your analysis of why tools should/shouldn't be used",
    "tool_calls": [
        {{
            "tool_name": "tool_name",
            "parameters": {{
                "param1": "value1",
                "param2": "value2"
            }},
            "purpose": "Why this tool is being used"
        }}
    ]
}}

## Examples
For a forecast request:
{{
    "use_tools": true,
    "reasoning": "User is asking for a demand forecast, which requires data analysis",
    "tool_calls": [
        {{
            "tool_name": "get_forecast",
            "parameters": {{"product_id": "P123", "timeframe": "next_quarter"}},
            "purpose": "Retrieve forecast data for the specified product"
        }}
    ]
}}

For a general question:
{{
    "use_tools": false,
    "reasoning": "This is a general question that doesn't require data analysis",
    "tool_calls": []
}}

## Your Analysis:"""
    
    def _build_final_response_prompt(
        self, 
        context: ChatContext, 
        tool_results: List[Dict[str, Any]]
    ) -> str:
        """Build an enhanced prompt for generating the final response with tool results."""
        tool_results_str = "\n".join([
            f"Tool: {r['tool_name']}\n"
            f"Parameters: {json.dumps(r['parameters'], indent=2)}\n"
            f"Status: {'✅ SUCCESS' if r.get('success') else '❌ ERROR'}\n"
            f"Result: {json.dumps(r.get('result'), indent=2) if r.get('result') is not None else 'N/A'}\n"
            f"Error: {r.get('error', 'N/A')}"
            for r in tool_results
        ])
        
        current_time = datetime.utcnow().isoformat()
        
        return f"""You are an expert supply chain analyst. Analyze the tool results and provide a comprehensive response.

Current Time: {current_time}

## Tool Execution Results
{tool_results_str}

## Instructions for Your Response:
1. **Analyze the Data**: Look for patterns, trends, and key metrics in the results
2. **Address the Original Query**: Ensure your response directly answers the user's question
3. **Provide Context**: Explain what the data means in business terms
4. **Highlight Key Insights**: Point out the most important findings
5. **Actionable Recommendations**: Suggest next steps based on the analysis
6. **Data Limitations**: Note any data quality or completeness issues
7. **Be Precise**: Use specific numbers and metrics when available
8. **Visualization Hints**: Suggest what kind of visualization would best represent this data

## Additional Context:
- Current time: {current_time}
- User's industry: {getattr(context, 'industry', 'Not specified')}
- User's role: {getattr(context, 'user_role', 'Not specified')}

## Your Response:"""


def get_workflow(workflow_type: WorkflowType = WorkflowType.BASE, api_key: Optional[str] = None) -> WorkflowBase:
    """Get the appropriate workflow handler.
    
    Args:
        workflow_type: The type of workflow to create
        api_key: Optional API key for the model. If not provided, will look for GOOGLE_API_KEY environment variable
        
    Returns:
        An instance of the requested workflow
        
    Raises:
        ValueError: If an unknown workflow type is requested
    """
    try:
        if workflow_type == WorkflowType.BASE:
            return BaseWorkflow(api_key=api_key)
        elif workflow_type == WorkflowType.PRO:
            return ProWorkflow(api_key=api_key)
        else:
            raise ValueError(f"Unknown workflow type: {workflow_type}")
    except Exception as e:
        logger.error(f"Failed to initialize {workflow_type} workflow: {e}")
        raise WorkflowError(f"Failed to initialize workflow: {e}") from e
