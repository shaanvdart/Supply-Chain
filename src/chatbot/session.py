import asyncio
import json
import time
from typing import Dict, Optional, List, AsyncGenerator, Tuple, Any
import uuid
import logging
from datetime import datetime, timedelta
import aiohttp
from contextlib import asynccontextmanager
import signal
import os

from .models import ChatContext, MessageRole

logger = logging.getLogger(__name__)

class SessionManager:
    """
    Manages chat sessions with support for timeouts, cleanup, and persistence.
    
    Features:
    - Thread-safe session management
    - Automatic cleanup of expired sessions
    - Session persistence (optional)
    - Rate limiting
    - Session statistics
    """
    
    def __init__(
        self, 
        session_timeout: int = 3600,  # 1 hour default
        cleanup_interval: int = 300,  # 5 minutes
        max_sessions: int = 1000,     # Maximum concurrent sessions
        persist_sessions: bool = False,  # Enable session persistence
        persistence_path: str = "sessions"  # Directory for session storage
    ):
        """Initialize the session manager.
        
        Args:
            session_timeout: Session timeout in seconds (default: 1 hour)
            cleanup_interval: How often to check for expired sessions (seconds)
            max_sessions: Maximum number of concurrent sessions
            persist_sessions: Whether to persist sessions to disk
            persistence_path: Directory to store session data
        """
        self.sessions: Dict[str, ChatContext] = {}
        self.session_timeout = session_timeout
        self.cleanup_interval = cleanup_interval
        self.max_sessions = max_sessions
        self.persist_sessions = persist_sessions
        self.persistence_path = persistence_path
        
        self._cleanup_task: Optional[asyncio.Task] = None
        self._running = False
        self._lock = asyncio.Lock()
        self._session_counter = 0
        self._stats = {
            'sessions_created': 0,
            'sessions_expired': 0,
            'sessions_deleted': 0,
            'errors': 0
        }
        
        # Ensure persistence directory exists
        if self.persist_sessions:
            os.makedirs(self.persistence_path, exist_ok=True)
    
    async def start(self) -> None:
        """Start the session manager and its background tasks."""
        if self._running:
            logger.warning("Session manager is already running")
            return
            
        self._running = True
        
        # Load persisted sessions if enabled
        if self.persist_sessions:
            await self._load_persisted_sessions()
        
        # Start cleanup task
        self._cleanup_task = asyncio.create_task(
            self._cleanup_old_sessions(),
            name="session_cleanup"
        )
        
        # Set up signal handlers for graceful shutdown
        try:
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGINT, signal.SIGTERM):
                loop.add_signal_handler(sig, self._handle_shutdown_signal, sig)
        except (NotImplementedError, RuntimeError):
            # Signal handlers not supported on this platform or not in main thread
            pass
            
        logger.info("Session manager started")
    
    async def stop(self) -> None:
        """Stop the session manager and its background tasks."""
        if not self._running:
            return
            
        self._running = False
        
        # Cancel cleanup task
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        # Save sessions if persistence is enabled
        if self.persist_sessions:
            await self._persist_sessions()
            
        logger.info("Session manager stopped")
    
    def _handle_shutdown_signal(self, signum) -> None:
        """Handle shutdown signals gracefully."""
        logger.info(f"Received signal {signum}, shutting down...")
        asyncio.create_task(self.stop())
    
    async def _cleanup_old_sessions(self) -> None:
        """Background task to clean up old sessions."""
        logger.info("Starting session cleanup task")
        
        while self._running:
            try:
                await asyncio.sleep(self.cleanup_interval)
                
                async with self._lock:
                    now = datetime.utcnow()
                    expired = []
                    
                    for session_id, ctx in list(self.sessions.items()):
                        last_activity = ctx.last_activity or ctx.created_at
                        if (now - last_activity).total_seconds() > self.session_timeout:
                            expired.append(session_id)
                    
                    # Remove expired sessions
                    for session_id in expired:
                        await self._delete_session_internal(session_id)
                        self._stats['sessions_expired'] += 1
                        logger.debug(f"Cleaned up expired session: {session_id}")
                    
                    # Log cleanup stats
                    if expired:
                        logger.info(f"Cleaned up {len(expired)} expired sessions")
                
            except asyncio.CancelledError:
                logger.info("Session cleanup task was cancelled")
                break
            except Exception as e:
                self._stats['errors'] += 1
                logger.error(f"Error in session cleanup task: {e}", exc_info=True)
                await asyncio.sleep(10)  # Prevent tight loop on error
        
        logger.info("Session cleanup task stopped")
    
    async def create_session(self, user_id: Optional[str] = None, **metadata) -> str:
        """Create a new chat session.
        
        Args:
            user_id: Optional user ID to associate with the session
            **metadata: Additional metadata to store with the session
            
        Returns:
            str: The new session ID
            
        Raises:
            RuntimeError: If maximum number of sessions reached
        """
        async with self._lock:
            # Check session limit
            if len(self.sessions) >= self.max_sessions:
                # Try to clean up some old sessions first
                await self._cleanup_old_sessions(force=True)
                if len(self.sessions) >= self.max_sessions:
                    raise RuntimeError("Maximum number of concurrent sessions reached")
            
            # Create new session
            session_id = str(uuid.uuid4())
            
            # Separate data for ChatContext from other metadata
            context_data = {
                'session_id': session_id,
                'user_id': user_id,
                'core_dataset': metadata.pop('core_dataset', None),
                'historical_data': metadata.pop('historical_data', None),
                'metadata': metadata or {}
            }
            
            ctx = ChatContext(**context_data)
            
            self.sessions[session_id] = ctx
            self._session_counter += 1
            self._stats['sessions_created'] += 1
            
            logger.info(f"Created new session: {session_id} (user: {user_id or 'anonymous'})")
            
            # Persist if enabled
            if self.persist_sessions:
                await self._persist_session(session_id, ctx)
            
            return session_id
    
    async def get_session(self, session_id: str) -> Optional[ChatContext]:
        """Get a session by ID.
        
        Args:
            session_id: The session ID to retrieve
            
        Returns:
            Optional[ChatContext]: The session context, or None if not found
        """
        async with self._lock:
            ctx = self.sessions.get(session_id)
            if ctx:
                # Update last activity time
                ctx.last_activity = datetime.utcnow()
                return ctx
            
            # Try to load from persistence if enabled
            if self.persist_sessions:
                return await self._load_session(session_id)
            
            return None
    
    async def delete_session(self, session_id: str) -> bool:
        """Delete a session.
        
        Args:
            session_id: The session ID to delete
            
        Returns:
            bool: True if session was deleted, False if not found
        """
        async with self._lock:
            return await self._delete_session_internal(session_id)
    
    async def _delete_session_internal(self, session_id: str) -> bool:
        """Internal method to delete a session (assumes lock is held)."""
        if session_id in self.sessions:
            del self.sessions[session_id]
            self._stats['sessions_deleted'] += 1
            logger.info(f"Deleted session: {session_id}")
            
            # Remove from persistence if enabled
            if self.persist_sessions:
                await self._delete_persisted_session(session_id)
                
            return True
        return False
    
    async def get_or_create_session(self, session_id: Optional[str] = None, **kwargs) -> Tuple[str, ChatContext]:
        """Get an existing session or create a new one if it doesn't exist.
        
        Args:
            session_id: Optional existing session ID
            **kwargs: Additional arguments to pass to create_session if a new session is created
            
        Returns:
            Tuple of (session_id, ChatContext)
            
        Raises:
            RuntimeError: If maximum number of sessions reached
        """
        if session_id:
            ctx = await self.get_session(session_id)
            if ctx:
                return session_id, ctx
        
        # Create new session if not found or no ID provided
        new_session_id = await self.create_session(**kwargs)
        return new_session_id, self.sessions[new_session_id]
    
    async def list_sessions(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List all active sessions with basic information.
        
        Args:
            limit: Maximum number of sessions to return
            offset: Number of sessions to skip
            
        Returns:
            List of session information dictionaries
        """
        async with self._lock:
            sessions = list(self.sessions.values())[offset:offset + limit]
            return [{
                'session_id': ctx.session_id,
                'user_id': ctx.user_id,
                'created_at': ctx.created_at,
                'last_activity': ctx.last_activity or ctx.created_at,
                'message_count': len(ctx.messages),
                'workflow_type': ctx.workflow_type
            } for ctx in sessions]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about session manager operation.
        
        Returns:
            Dictionary containing statistics
        """
        return {
            **self._stats,
            'active_sessions': len(self.sessions),
            'session_timeout': self.session_timeout,
            'max_sessions': self.max_sessions,
            'uptime': getattr(self, '_start_time', 0) and (time.time() - self._start_time)
        }
    
    # Persistence methods
    
    async def _persist_session(self, session_id: str, ctx: ChatContext) -> None:
        """Persist a single session to disk.
        
        Args:
            session_id: The session ID to persist
            ctx: The session context
        """
        if not self.persist_sessions:
            return
            
        try:
            filepath = os.path.join(self.persistence_path, f"{session_id}.json")
            data = ctx.model_dump()
            
            # Convert datetime objects to ISO format
            for field in ['created_at', 'last_activity']:
                if field in data and data[field]:
                    data[field] = data[field].isoformat()
            
            # Ensure directory exists
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            
            # Write to file atomically
            temp_file = f"{filepath}.tmp"
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            # Atomic rename
            if os.path.exists(filepath):
                os.remove(filepath)
            os.rename(temp_file, filepath)
            
        except Exception as e:
            self._stats['errors'] += 1
            logger.error(f"Error persisting session {session_id}: {e}", exc_info=True)
    
    async def _load_session(self, session_id: str) -> Optional[ChatContext]:
        """Load a session from disk.
        
        Args:
            session_id: The session ID to load
            
        Returns:
            Loaded ChatContext or None if not found or error
        """
        if not self.persist_sessions or not session_id:
            return None
            
        try:
            filepath = os.path.join(self.persistence_path, f"{session_id}.json")
            if not os.path.exists(filepath):
                return None
                
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Convert string timestamps back to datetime objects
            for field in ['created_at', 'last_activity']:
                if field in data and data[field]:
                    data[field] = datetime.fromisoformat(data[field])
            
            ctx = ChatContext(**data)
            self.sessions[session_id] = ctx
            return ctx
            
        except Exception as e:
            self._stats['errors'] += 1
            logger.error(f"Error loading session {session_id}: {e}", exc_info=True)
            return None
    
    async def _load_persisted_sessions(self) -> None:
        """Load all persisted sessions from disk."""
        if not self.persist_sessions or not os.path.exists(self.persistence_path):
            return
            
        try:
            count = 0
            for filename in os.listdir(self.persistence_path):
                if not filename.endswith('.json'):
                    continue
                    
                session_id = filename[:-5]  # Remove .json extension
                if session_id not in self.sessions:
                    ctx = await self._load_session(session_id)
                    if ctx:
                        count += 1
                        
            if count > 0:
                logger.info(f"Loaded {count} persisted sessions from disk")
                
        except Exception as e:
            self._stats['errors'] += 1
            logger.error(f"Error loading persisted sessions: {e}", exc_info=True)
    
    async def _persist_sessions(self) -> None:
        """Persist all active sessions to disk."""
        if not self.persist_sessions:
            return
            
        try:
            count = 0
            for session_id, ctx in self.sessions.items():
                await self._persist_session(session_id, ctx)
                count += 1
                
            logger.info(f"Persisted {count} sessions to disk")
            
        except Exception as e:
            self._stats['errors'] += 1
            logger.error(f"Error persisting sessions: {e}", exc_info=True)
    
    async def _delete_persisted_session(self, session_id: str) -> None:
        """Delete a persisted session file.
        
        Args:
            session_id: The session ID to delete
        """
        if not self.persist_sessions or not session_id:
            return
            
        try:
            filepath = os.path.join(self.persistence_path, f"{session_id}.json")
            if os.path.exists(filepath):
                os.remove(filepath)
                logger.debug(f"Deleted persisted session file: {filepath}")
                
        except Exception as e:
            self._stats['errors'] += 1
            logger.error(f"Error deleting persisted session {session_id}: {e}", exc_info=True)
    
    async def cleanup_expired_sessions(self) -> int:
        """Manually trigger cleanup of expired sessions.
        
        Returns:
            int: Number of sessions cleaned up
        """
        async with self._lock:
            now = datetime.utcnow()
            expired = [
                session_id for session_id, ctx in self.sessions.items()
                if (now - (ctx.last_activity or ctx.created_at)).total_seconds() > self.session_timeout
            ]
            
            for session_id in expired:
                await self._delete_session_internal(session_id)
                
            return len(expired)
    
    # Context manager support
    async def __aenter__(self):
        await self.start()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()
        return self

# Global session manager instance
session_manager = SessionManager()

# Initialize the session manager when this module is imported
async def init_session_manager():
    await session_manager.start()
    return session_manager
