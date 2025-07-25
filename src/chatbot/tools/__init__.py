from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from enum import Enum
from typing import (
    Any, Dict, List, Optional, Type, TypeVar, Generic, TypedDict, Literal, cast,
    ClassVar
)
from typing_extensions import Self
from aiolimiter import AsyncLimiter
import httpx
from pydantic import BaseModel, ConfigDict, create_model, Field, ValidationError, validator

# Configure logging
logger = logging.getLogger(__name__)

# Type variables and constants
T = TypeVar('T')
DEFAULT_TIMEOUT = 30.0  # seconds
MAX_RETRIES = 3
RETRY_DELAY = 1.0  # seconds

# Custom Exceptions
class ToolError(Exception):
    """Base exception for tool-related errors."""
    pass

class ToolNotFoundError(ToolError):
    """Raised when a requested tool is not found."""
    pass

class ToolExecutionError(ToolError):
    """Raised when a tool execution fails."""
    pass

class ToolValidationError(ToolError):
    """Raised when tool parameters are invalid."""
    pass

class ToolRateLimitError(ToolExecutionError):
    """Raised when the API rate limit is exceeded."""
    def __init__(self, message: str, retry_after: Optional[float] = None):
        super().__init__(message)
        self.retry_after = retry_after

class ToolTimeoutError(ToolError):
    """Raised when a tool operation times out."""
    pass

# Data Models
class ToolParameter(BaseModel):
    """Model for a single tool parameter."""
    name: str
    type: str
    description: str
    required: bool = False
    default: Any = None
    enum: Optional[List[Any]] = None
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    pattern: Optional[str] = None
    format: Optional[str] = None

class ToolSchema(BaseModel):
    """Model for a tool's schema."""
    name: str
    description: str
    parameters: List[ToolParameter]
    required: List[str] = Field(default_factory=list)

class ToolResult(BaseModel):
    """Standardized result from tool execution."""
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    execution_time: float
    metadata: Dict[str, Any] = Field(default_factory=dict)

class BaseTool(ABC):
    """Base class for all tools with common functionality."""
    
    # Class variables for tool metadata
    name: ClassVar[str]
    description: ClassVar[str]
    version: ClassVar[str] = "1.0.0"
    
    def __init__(self):
        self.api_url = os.environ.get("FORECAST_API_URL", "http://localhost:8000")
        self.rate_limiter = AsyncLimiter(10, 60)  # 10 calls per minute

    def __init_subclass__(cls, **kwargs):
        """Validate that all required class variables are set in subclasses."""
        required_attrs = ['name', 'description']
        for attr in required_attrs:
            if not hasattr(cls, attr):
                raise NotImplementedError(
                    f"Class {cls.__name__} must define class variable '{attr}'"
                )
        super().__init_subclass__(**kwargs)
    
    @property
    def schema(self) -> ToolSchema:
        """Get the tool's schema including parameters."""
        return ToolSchema(
            name=self.name,
            description=self.description,
            parameters=[
                ToolParameter(
                    name=name,
                    type=param.get('type', 'string'),
                    description=param.get('description', ''),
                    required=name in param.get('required', []),
                    default=param.get('default'),
                    enum=param.get('enum'),
                    minimum=param.get('minimum'),
                    maximum=param.get('maximum'),
                    pattern=param.get('pattern'),
                    format=param.get('format')
                )
                for name, param in self.parameters.get('properties', {}).items()
            ],
            required=self.parameters.get('required', [])
        )
    
    @property
    @abstractmethod
    def parameters(self) -> List[Dict[str, Any]]:
        """List of parameter definitions for the tool."""
        pass

    async def validate_parameters(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and normalize tool parameters.

        Args:
            parameters: The input parameters to validate

        Returns:
            Dict[str, Any]: Validated and normalized parameters

        Raises:
            ToolValidationError: If parameters are invalid
        """
        try:
            param_fields = {}
            # self.parameters is a list of dicts
            for param in self.parameters:
                param_name = param.get("name")
                if not param_name:
                    continue

                field_type = self._get_python_type(param["type"])
                default_value = param.get("default")

                # Pydantic requires Ellipsis (...) for required fields without a default
                if param.get("required") and default_value is None:
                    param_fields[param_name] = (field_type, ...)
                else:
                    param_fields[param_name] = (field_type, default_value)

            ValidatorModel = create_model(f"{self.name}Validator", **param_fields)

            # Validate the input parameters. Pydantic will use defaults for missing fields.
            validated_model = ValidatorModel(**parameters)
            return validated_model.model_dump()

        except ValidationError as e:
            raise ToolValidationError(f"Invalid parameters for tool {self.name}: {e}") from e
    
    def _get_python_type(self, json_type: str) -> Type:
        """Convert JSON schema type to Python type."""
        type_map = {
            'string': str,
            'number': float,
            'integer': int,
            'boolean': bool,
            'array': list,
            'object': dict
        }
        return type_map.get(json_type, str)
    
    @abstractmethod
    async def _execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Internal implementation of tool execution.
        
        Subclasses should implement this method with the actual tool logic.
        """
        pass
    
    async def execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the tool with the given parameters.
        
        This method handles common functionality like validation, error handling,
        and metrics collection, then delegates to _execute() for the actual implementation.
        
        Args:
            parameters: The input parameters for the tool
            
        Returns:
            Dict[str, Any]: The result of the tool execution
            
        Raises:
            ToolError: If execution fails
        """
        start_time = time.time()
        logger.info(f"Executing tool: {self.name} with parameters: {parameters}")
        
        try:
            # Validate parameters
            validated_params = await self.validate_parameters(parameters)
            
            # Execute the tool with retry logic
            last_error = None
            for attempt in range(MAX_RETRIES + 1):
                try:
                    result = await asyncio.wait_for(
                        self._execute(validated_params),
                        timeout=DEFAULT_TIMEOUT
                    )
                    
                    # Log successful execution
                    exec_time = time.time() - start_time
                    logger.info(
                        f"Tool {self.name} executed successfully in {exec_time:.2f}s",
                        extra={
                            'tool': self.name,
                            'execution_time': exec_time,
                            'attempt': attempt + 1
                        }
                    )
                    
                    return result
                    
                except asyncio.TimeoutError as e:
                    last_error = ToolTimeoutError(
                        f"Tool {self.name} timed out after {DEFAULT_TIMEOUT}s"
                    )
                    logger.warning(
                        f"Timeout in tool {self.name} (attempt {attempt + 1}/{MAX_RETRIES + 1}): {str(e)}"
                    )
                    
                except ToolRateLimitError as e:
                    last_error = e
                    retry_after = getattr(e, 'retry_after', RETRY_DELAY * (attempt + 1))
                    logger.warning(
                        f"Rate limit exceeded for tool {self.name}, retrying in {retry_after}s... "
                        f"(attempt {attempt + 1}/{MAX_RETRIES + 1})"
                    )
                    await asyncio.sleep(retry_after)
                    
                except Exception as e:
                    last_error = e
                    if attempt < MAX_RETRIES:
                        logger.warning(
                            f"Error in tool {self.name} (attempt {attempt + 1}/{MAX_RETRIES + 1}): {str(e)}",
                            exc_info=True
                        )
                        await asyncio.sleep(RETRY_DELAY * (attempt + 1))
                    continue
            
            # If we get here, all retries failed
            raise last_error or ToolError(f"Unknown error executing tool {self.name}")
            
        except ToolRateLimitError as e:
            # Allow rate limit errors to propagate up
            raise e
        except Exception as e:
            # Log the error and re-raise with appropriate context
            error_msg = f"Failed to execute tool {self.name}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise ToolExecutionError(error_msg) from e


class GetForecastTool(BaseTool):
    """Tool to retrieve forecast data."""
    
    name = "get_forecast"
    description = "Retrieve forecast data for the specified parameters"
    
    @property
    def parameters(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "forecast_days",
                "type": "integer",
                "description": "Number of days to forecast",
                "minimum": 1,
                "default": 30,
                "required": False
            },
            {
                "name": "start_date",
                "type": "string",
                "format": "date",
                "description": "Start date for the forecast (YYYY-MM-DD)",
                "default": None,
                "required": False
            },
            {
                "name": "confidence_level",
                "type": "number",
                "description": "Confidence level for prediction intervals (0-1)",
                "minimum": 0.5,
                "maximum": 0.99,
                "default": 0.95,
                "required": False
            }
        ]
    
    async def _execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the forecast retrieval with the given parameters."""
        forecast_days = parameters.get("forecast_days", 30)
        start_date = parameters.get("start_date")
        confidence_level = parameters.get("confidence_level", 0.95)
        
        # Call the enhanced forecast endpoint
        url = f"{self.api_url}/api/forecast/enhanced"
        params = {
            "days": forecast_days,
            "confidence_level": confidence_level
        }
        if start_date:
            params["start_date"] = start_date
        
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
            try:
                response = await client.get(url, params=params)
                response.raise_for_status()
                return {
                    "success": True,
                    "data": response.json(),
                    "metadata": {
                        "forecast_days": forecast_days,
                        "confidence_level": confidence_level,
                        "start_date": start_date or "latest"
                    }
                }
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:  # Rate limited
                    retry_after = float(e.response.headers.get("Retry-After", RETRY_DELAY))
                    raise ToolRateLimitError("API rate limit exceeded", retry_after=retry_after)
                raise ToolExecutionError(f"API request failed with status {e.response.status_code}")
            except httpx.RequestError as e:
                raise ToolExecutionError(f"Request failed: {str(e)}")


class GetForecastVsActualTool(BaseTool):
    """Tool to get forecast vs actual comparison."""
    
    name = "get_forecast_vs_actual"
    description = "Compare forecasted values with actual historical data"
    
    @property
    def parameters(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "historical_days",
                "type": "integer",
                "description": "Number of days of historical data to include",
                "minimum": 1,
                "default": 60,
                "required": False
            },
            {
                "name": "forecast_days",
                "type": "integer",
                "description": "Number of days to forecast",
                "minimum": 1,
                "default": 30,
                "required": False
            },
            {
                "name": "start_date",
                "type": "string",
                "format": "date",
                "description": "Start date for the comparison (YYYY-MM-DD)",
                "default": None,
                "required": False
            },
            {
                "name": "confidence_level",
                "type": "number",
                "description": "Confidence level for prediction intervals (0-1)",
                "minimum": 0.5,
                "maximum": 0.99,
                "default": 0.95,
                "required": False
            }
        ]
    
    async def _execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the forecast vs actual comparison with the given parameters."""
        url = f"{self.api_url}/api/forecast/vs-actual"
        
        # Set default values if not provided
        params = {
            "historical_days": parameters.get("historical_days", 60),
            "forecast_days": parameters.get("forecast_days", 30),
            "confidence_level": parameters.get("confidence_level", 0.95)
        }
        
        if "start_date" in parameters:
            params["start_date"] = parameters["start_date"]
        
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
            try:
                response = await client.get(url, params=params)
                response.raise_for_status()
                
                return {
                    "success": True,
                    "data": response.json(),
                    "metadata": {
                        "historical_days": params["historical_days"],
                        "forecast_days": params["forecast_days"],
                        "confidence_level": params["confidence_level"],
                        "start_date": parameters.get("start_date", "auto")
                    }
                }
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:  # Rate limited
                    retry_after = float(e.response.headers.get("Retry-After", RETRY_DELAY))
                    raise ToolRateLimitError("API rate limit exceeded", retry_after=retry_after)
                raise ToolExecutionError(f"API request failed with status {e.response.status_code}")
            except httpx.RequestError as e:
                raise ToolExecutionError(f"Request failed: {str(e)}")


class GetForecastByCategoryTool(BaseTool):
    """Tool to get forecast aggregated by category."""
    
    name = "get_forecast_by_category"
    description = "Get forecast aggregated by category (product, category, etc.)"
    
    @property
    def parameters(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "category_type",
                "type": "string",
                "description": "Type of category to aggregate by",
                "enum": ["product", "category", "region"],
                "default": "product",
                "required": True
            },
            {
                "name": "forecast_days",
                "type": "integer",
                "description": "Number of days to forecast",
                "minimum": 1,
                "default": 30,
                "required": False
            },
            {
                "name": "top_n",
                "type": "integer",
                "description": "Number of top categories to return",
                "minimum": 1,
                "default": 10,
                "required": False
            },
            {
                "name": "start_date",
                "type": "string",
                "format": "date",
                "description": "Start date for the forecast (YYYY-MM-DD)",
                "default": None,
                "required": False
            },
            {
                "name": "min_confidence",
                "type": "number",
                "description": "Minimum confidence threshold for including predictions (0-1)",
                "minimum": 0,
                "maximum": 1,
                "default": 0.7,
                "required": False
            }
        ]
    
    async def _execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the category-based forecast retrieval with the given parameters."""
        url = f"{self.api_url}/api/forecast/by-category"
        
        # Set default values if not provided
        params = {
            "category_type": parameters.get("category_type", "product"),
            "forecast_days": parameters.get("forecast_days", 30),
            "top_n": parameters.get("top_n", 10),
            "min_confidence": parameters.get("min_confidence", 0.7)
        }
        
        if "start_date" in parameters:
            params["start_date"] = parameters["start_date"]
        
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
            try:
                response = await client.get(url, params=params)
                response.raise_for_status()
                
                return {
                    "success": True,
                    "data": response.json(),
                    "metadata": {
                        "category_type": params["category_type"],
                        "forecast_days": params["forecast_days"],
                        "top_n": params["top_n"],
                        "min_confidence": params["min_confidence"],
                        "start_date": parameters.get("start_date", "auto")
                    }
                }
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:  # Rate limited
                    retry_after = float(e.response.headers.get("Retry-After", RETRY_DELAY))
                    raise ToolRateLimitError("API rate limit exceeded", retry_after=retry_after)
                raise ToolExecutionError(f"API request failed with status {e.response.status_code}")
            except httpx.RequestError as e:
                raise ToolExecutionError(f"Request failed: {str(e)}")
            except json.JSONDecodeError as e:
                raise ToolExecutionError(f"Failed to parse API response: {str(e)}")


class GetDemandHeatmapTool(BaseTool):
    """Tool to get demand heatmap data for visualization."""
    
    name = "get_demand_heatmap"
    description = "Get data for a demand heatmap visualization with configurable dimensions and aggregation"
    
    @property
    def parameters(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "x_dimension",
                "type": "string",
                "description": "Dimension for the x-axis",
                "enum": ["date", "day_of_week", "month", "quarter", "year", "product", "category", "region"],
                "default": "date",
                "required": True
            },
            {
                "name": "y_dimension",
                "type": "string",
                "description": "Dimension for the y-axis",
                "enum": ["product", "category", "subcategory", "market", "region", "date", "day_of_week", "month"],
                "default": "product",
                "required": True
            },
            {
                "name": "days_back",
                "type": "integer",
                "description": "Number of days of historical data to include",
                "minimum": 1,
                "maximum": 1095,  # ~3 years
                "default": 90,
                "required": False
            },
            {
                "name": "forecast_days",
                "type": "integer",
                "description": "Number of days to include in forecast",
                "minimum": 0,
                "maximum": 365,  # 1 year
                "default": 30,
                "required": False
            },
            {
                "name": "aggregation",
                "type": "string",
                "description": "Aggregation method for values",
                "enum": ["sum", "mean", "count", "min", "max"],
                "default": "sum",
                "required": False
            },
            {
                "name": "normalize",
                "type": "string",
                "description": "Whether and how to normalize data (e.g., 'rows', 'cols'). Boolean values will be converted.",
                "default": "false",
                "required": False
            },
            {
                "name": "fill_na",
                "type": "string",
                "description": "Value to fill for missing data (e.g., '0', 'mean', or 'drop').",
                "default": "0",
                "required": False
            }
        ]
    
    async def _execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the heatmap data retrieval with the given parameters."""
        url = f"{self.api_url}/api/forecast/heatmap"
        
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT * 2) as client:  # Longer timeout for heatmap
            try:
                response = await client.get(url, params=parameters)
                response.raise_for_status()
                
                return {
                    "success": True,
                    "data": response.json(),
                    "metadata": parameters
                }
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:  # Rate limited
                    retry_after = float(e.response.headers.get("Retry-After", RETRY_DELAY * 2))
                    raise ToolRateLimitError("API rate limit exceeded", retry_after=retry_after)
                raise ToolExecutionError(f"API request failed with status {e.response.status_code}")
            except httpx.RequestError as e:
                raise ToolExecutionError(f"Request failed: {str(e)}")
            except json.JSONDecodeError as e:
                raise ToolExecutionError(f"Failed to parse API response: {str(e)}")


class GetForecastAccuracyTool(BaseTool):
    """Tool to get forecast accuracy metrics and statistics."""
    
    name = "get_forecast_accuracy"
    description = "Get accuracy metrics and statistics for forecast predictions"
    
    @property
    def parameters(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "metric",
                "type": "string",
                "description": "Primary accuracy metric to calculate",
                "enum": ["mae", "mse", "rmse", "mape", "smape", "mase", "r2"],
                "default": "mape",
                "required": False
            },
            {
                "name": "additional_metrics",
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": ["mae", "mse", "rmse", "mape", "smape", "mase", "r2"]
                },
                "description": "Additional metrics to include in the response",
                "default": ["rmse", "mape"],
                "required": False
            },
            {
                "name": "days_back",
                "type": "integer",
                "description": "Number of days of historical data to include",
                "minimum": 7,
                "maximum": 1095,  # ~3 years
                "default": 90,
                "required": False
            },
            {
                "name": "group_by",
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": ["product", "category", "subcategory", "region", "model", "forecast_horizon"]
                },
                "description": "Dimensions to group accuracy metrics by",
                "default": ["product"],
                "required": False
            },
            {
                "name": "include_confidence",
                "type": "boolean",
                "description": "Whether to include confidence intervals for metrics",
                "default": True,
                "required": False
            },
            {
                "name": "min_samples",
                "type": "integer",
                "description": "Minimum number of samples required to calculate metrics",
                "minimum": 1,
                "default": 5,
                "required": False
            }
        ]

    async def _execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the forecast accuracy calculation with the given parameters."""
        url = f"{self.api_url}/api/forecast/accuracy"
        
        # Set default values if not provided
        params = {
            "metric": parameters.get("metric", "mape"),
            "days_back": parameters.get("days_back", 90),
            "include_confidence": parameters.get("include_confidence", True),
            "min_samples": parameters.get("min_samples", 5)
        }
        
        # Handle additional_metrics parameter
        if "additional_metrics" in parameters and parameters["additional_metrics"]:
            if isinstance(parameters["additional_metrics"], (list, tuple)):
                params["additional_metrics"] = ",".join(parameters["additional_metrics"])
        
        # Handle group_by parameter which is a list
        if "group_by" in parameters and parameters["group_by"]:
            if isinstance(parameters["group_by"], (list, tuple)):
                params["group_by"] = ",".join(parameters["group_by"])
            else:
                params["group_by"] = parameters["group_by"]
        
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT * 1.5) as client:  # Slightly longer timeout for accuracy calculations
            try:
                response = await client.get(url, params=params)
                response.raise_for_status()
                
                result = response.json()
                
                # Add metadata to the response
                metadata = {
                    "primary_metric": params["metric"],
                    "days_back": params["days_back"],
                    "group_by": params.get("group_by", "product").split(",") if "group_by" in params else ["product"],
                    "include_confidence": params.get("include_confidence", True),
                    "min_samples": params.get("min_samples", 5)
                }
                
                if "additional_metrics" in params:
                    metadata["additional_metrics"] = params["additional_metrics"].split(",")
                
                return {
                    "success": True,
                    "data": result,
                    "metadata": metadata
                }
                
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:  # Rate limited
                    retry_after = float(e.response.headers.get("Retry-After", RETRY_DELAY * 1.5))
                    raise ToolRateLimitError("API rate limit exceeded", retry_after=retry_after)
                raise ToolExecutionError(f"API request failed with status {e.response.status_code}")
            except httpx.RequestError as e:
                raise ToolExecutionError(f"Request failed: {str(e)}")
            except json.JSONDecodeError as e:
                raise ToolExecutionError(f"Failed to parse accuracy data: {str(e)}")
            except Exception as e:
                raise ToolExecutionError(f"Unexpected error calculating accuracy: {str(e)}")


# Tool registry
tool_registry: Dict[str, BaseTool] = {
    tool.name: tool for tool in [
        GetForecastTool(),
        GetForecastVsActualTool(),
        GetForecastByCategoryTool(),
        GetDemandHeatmapTool(),
        GetForecastAccuracyTool()
    ]
}

def get_tool(name: str) -> Optional[BaseTool]:
    """Get a tool by name."""
    return tool_registry.get(name)

def list_tools() -> List[Dict[str, Any]]:
    """List all available tools with their schemas."""
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters
        }
        for tool in tool_registry.values()
    ]
