import os
import sys
import asyncio
from pathlib import Path
from contextlib import asynccontextmanager

# Add the src directory to the Python path
sys.path.append(str(Path(__file__).parent / "src"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Verify required environment variables
if not os.getenv("GEMINI_API_KEY"):
    print("Error: GEMINI_API_KEY environment variable is not set")
    print("Please create a .env file with your Gemini API key:")
    print("GEMINI_API_KEY=your_api_key_here")
    sys.exit(1)

# Import the chat router, session manager and chat service after setting up the environment
from chatbot import chat_router, session_manager
from chatbot.service import get_chat_service, close_chat_service

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize the session manager
    await session_manager.start()
    print("Session manager started")
    
    # Initialize the chat service
    await get_chat_service()
    print("Chat service initialized")
    
    yield
    
    # Shutdown: Clean up resources
    await close_chat_service()
    await session_manager.stop()
    print("Session manager and chat service stopped")

app = FastAPI(
    title="Supply Chain Chatbot API",
    description="API for the Supply Chain Demand Forecasting Chatbot",
    version="0.1.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the chat router
app.include_router(chat_router)

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Welcome to the Supply Chain Chatbot API",
        "docs": "/docs",
        "redoc": "/redoc"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("chatbot_test:app", host="0.0.0.0", port=8000, reload=True)
