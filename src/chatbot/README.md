# Supply Chain Chatbot Backend

A robust and scalable chatbot backend for supply chain demand forecasting, supporting both simple chat interactions and advanced tool-augmented workflows.

## Features

- **Dual Workflow Support**:
  - **Base Workflow**: Simple chat interactions with a single LLM call
  - **Pro Workflow**: Advanced multi-step reasoning with tool integration

- **Real-time Communication**:
  - WebSocket support for real-time chat
  - Session management with automatic cleanup

- **Tool System**:
  - Extensible tool framework
  - Built-in tools for forecasting and analysis
  - Easy to add new tools

- **Scalable Architecture**:
  - Stateless design
  - In-memory session storage
  - Clean separation of concerns

## API Endpoints

### REST API

- `POST /api/chat` - Process a chat message
- `POST /api/chat/session` - Create a new chat session
- `GET /api/chat/session/{session_id}` - Get session information
- `DELETE /api/chat/session/{session_id}` - Delete a session

### WebSocket

- `ws://{host}/api/chat/ws` - New WebSocket connection (auto-generates session ID)
- `ws://{host}/api/chat/ws/{session_id}` - Connect to existing session

## Getting Started

### Prerequisites

- Python 3.8+
- FastAPI
- Google Generative AI (for LLM integration)
- Uvicorn (for running the server)

### Installation

1. Install dependencies:
   ```bash
   pip install fastapi uvicorn google-generativeai python-multipart
   ```

2. Set up environment variables:
   ```bash
   export GEMINI_API_KEY=your_api_key_here
   ```

3. Import and use the chat router in your FastAPI app:
   ```python
   from fastapi import FastAPI
   from chatbot import chat_router
   
   app = FastAPI()
   app.include_router(chat_router)
   ```

4. Run the server:
   ```bash
   uvicorn your_app:app --reload
   ```

## Usage

### Sending a Chat Message

```http
POST /api/chat
Content-Type: application/json

{
  "message": "What's the forecast for next month?",
  "session_id": "optional-session-id",
  "temperature": 0.7,
  "max_tokens": 500
}
```

### WebSocket Connection

1. Connect to the WebSocket endpoint:
   ```javascript
   const ws = new WebSocket('ws://localhost:8000/api/chat/ws');
   
   ws.onmessage = (event) => {
     const data = JSON.parse(event.data);
     console.log('Received:', data);
   };
   
   // Send a message
   ws.send(JSON.stringify({
     message: "What's the forecast for next month?"
   }));
   ```

## Tools

### Available Tools

- `get_forecast`: Retrieve forecast data
- `analyze_trends`: Analyze historical sales trends

### Adding a New Tool

1. Create a new class that inherits from `BaseTool`
2. Implement the required properties and methods
3. Add an instance to the `tool_registry` in `tools/__init__.py`

## Error Handling

The API returns appropriate HTTP status codes and error messages for different scenarios:

- `400 Bad Request`: Invalid request data
- `404 Not Found`: Session not found
- `500 Internal Server Error`: Server-side error

## Contributing

1. Fork the repository
2. Create a new branch
3. Make your changes
4. Submit a pull request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
