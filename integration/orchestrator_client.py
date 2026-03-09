"""
Master Orchestrator WebSocket Client

This module provides WebSocket client functionality for the MARVE Conversational Engine
to communicate with the Master Orchestrator for action intelligence capabilities.
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass

import websockets
from websockets.exceptions import ConnectionClosed, InvalidStatusCode

# Configure logging
logger = logging.getLogger(__name__)


@dataclass
class OrchestrationContext:
    """Context information to send to orchestrator"""
    session_id: str
    conversation_history: List[str]
    user_preferences: Dict[str, Any]
    current_emotion: str
    user_intent: str


@dataclass
class OrchestrationResult:
    """Result from orchestrator processing"""
    requires_orchestration: bool
    intent_classification: Optional[Dict[str, Any]] = None
    tasks_created: int = 0
    execution_results: Optional[List[Dict[str, Any]]] = None
    orchestration_id: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None


class OrchestratorClient:
    """
    WebSocket client for communicating with Master Orchestrator
    
    Handles real-time communication between the conversational engine
    and the action intelligence system.
    """
    
    def __init__(self, orchestrator_url: str = "ws://localhost:8002"):
        self.orchestrator_url = orchestrator_url
        self.websocket: Optional[websockets.WebSocketServerProtocol] = None
        self.conversation_id: Optional[str] = None
        self.is_connected: bool = False
        self.connection_attempts: int = 0
        self.max_reconnect_attempts: int = 3
        
        # Callbacks for handling orchestrator responses
        self.task_response_callback: Optional[Callable] = None
        self.connection_callback: Optional[Callable] = None
        self.error_callback: Optional[Callable] = None
    
    async def connect(self, conversation_id: str) -> bool:
        """
        Connect to Master Orchestrator WebSocket
        
        Args:
            conversation_id: Unique conversation identifier
            
        Returns:
            bool: True if connection successful, False otherwise
        """
        self.conversation_id = conversation_id
        ws_url = f"{self.orchestrator_url}/ws/{conversation_id}"
        
        try:
            logger.info(f"Connecting to Master Orchestrator: {ws_url}")
            
            self.websocket = await websockets.connect(ws_url)
            self.is_connected = True
            self.connection_attempts = 0
            
            logger.info("Successfully connected to Master Orchestrator")
            
            # Start listening for messages
            asyncio.create_task(self._message_listener())
            
            if self.connection_callback:
                await self.connection_callback({"status": "connected", "conversation_id": conversation_id})
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to Master Orchestrator: {e}")
            self.is_connected = False
            
            if self.error_callback:
                await self.error_callback({"error": "connection_failed", "details": str(e)})
            
            return False
    
    async def disconnect(self):
        """Disconnect from Master Orchestrator"""
        if self.websocket and not self.websocket.closed:
            await self.websocket.close()
        
        self.is_connected = False
        self.websocket = None
        logger.info("Disconnected from Master Orchestrator")
    
    async def request_orchestration(self, user_message: str, context: OrchestrationContext) -> Optional[OrchestrationResult]:
        """
        Request task orchestration from Master Orchestrator
        
        Args:
            user_message: User's natural language input
            context: Conversation context information
            
        Returns:
            OrchestrationResult or None if orchestration not available
        """
        if not self.is_connected or not self.websocket:
            logger.warning("Not connected to Master Orchestrator, attempting reconnection...")
            if not await self._attempt_reconnect():
                return None
        
        try:
            # Prepare task request
            task_request = {
                "type": "task_request",
                "conversation_id": self.conversation_id,
                "data": {
                    "user_message": user_message,
                    "context": {
                        "session_id": context.session_id,
                        "conversation_history": context.conversation_history,
                        "user_preferences": context.user_preferences,
                        "current_emotion": context.current_emotion,
                        "user_intent": context.user_intent
                    }
                },
                "timestamp": datetime.now().isoformat()
            }
            
            # Send request
            await self.websocket.send(json.dumps(task_request))
            logger.debug(f"Sent orchestration request: {user_message}")
            
            # Wait for response with timeout
            try:
                response = await asyncio.wait_for(self.websocket.recv(), timeout=30.0)
                result_data = json.loads(response)
                
                if result_data.get("type") == "task_response":
                    orchestration_data = result_data.get("data", {})
                    
                    return OrchestrationResult(
                        requires_orchestration=orchestration_data.get("requires_orchestration", False),
                        intent_classification=orchestration_data.get("intent_classification"),
                        tasks_created=orchestration_data.get("tasks_created", 0),
                        execution_results=orchestration_data.get("execution_results"),
                        orchestration_id=orchestration_data.get("orchestration_id"),
                        error=orchestration_data.get("error"),
                        message=orchestration_data.get("message")
                    )
                else:
                    logger.warning(f"Unexpected response type: {result_data.get('type')}")
                    return None
                    
            except asyncio.TimeoutError:
                logger.error("Timeout waiting for orchestration response")
                return None
                
        except Exception as e:
            logger.error(f"Error requesting orchestration: {e}")
            
            if self.error_callback:
                await self.error_callback({"error": "orchestration_request_failed", "details": str(e)})
            
            return None
    
    async def send_ping(self) -> bool:
        """Send ping to maintain connection"""
        if not self.is_connected or not self.websocket:
            return False
            
        try:
            ping_msg = {
                "type": "ping",
                "conversation_id": self.conversation_id,
                "data": {},
                "timestamp": datetime.now().isoformat()
            }
            
            await self.websocket.send(json.dumps(ping_msg))
            return True
            
        except Exception as e:
            logger.error(f"Error sending ping: {e}")
            return False
    
    async def _message_listener(self):
        """Listen for messages from Master Orchestrator"""
        try:
            while self.is_connected and self.websocket:
                try:
                    message = await self.websocket.recv()
                    await self._handle_message(json.loads(message))
                    
                except ConnectionClosed:
                    logger.warning("WebSocket connection closed by server")
                    self.is_connected = False
                    break
                    
                except Exception as e:
                    logger.error(f"Error receiving message: {e}")
                    
        except Exception as e:
            logger.error(f"Message listener error: {e}")
            self.is_connected = False
    
    async def _handle_message(self, message: Dict[str, Any]):
        """Handle incoming messages from orchestrator"""
        message_type = message.get("type", "unknown")
        
        logger.debug(f"Received message type: {message_type}")
        
        if message_type == "connection_established":
            logger.info("Connection to orchestrator confirmed")
            
        elif message_type == "pong":
            logger.debug("Received pong from orchestrator")
            
        elif message_type == "task_response":
            if self.task_response_callback:
                await self.task_response_callback(message)
                
        elif message_type == "error":
            logger.error(f"Orchestrator error: {message.get('data', {}).get('error')}")
            if self.error_callback:
                await self.error_callback(message.get("data", {}))
                
        else:
            logger.warning(f"Unknown message type from orchestrator: {message_type}")
    
    async def _attempt_reconnect(self) -> bool:
        """Attempt to reconnect to orchestrator"""
        if self.connection_attempts >= self.max_reconnect_attempts:
            logger.error("Max reconnection attempts reached")
            return False
            
        self.connection_attempts += 1
        logger.info(f"Attempting reconnection ({self.connection_attempts}/{self.max_reconnect_attempts})")
        
        # Wait before reconnecting
        await asyncio.sleep(2 ** self.connection_attempts)  # Exponential backoff
        
        if self.conversation_id:
            return await self.connect(self.conversation_id)
        
        return False
    
    def set_task_response_callback(self, callback: Callable):
        """Set callback for handling task responses"""
        self.task_response_callback = callback
    
    def set_connection_callback(self, callback: Callable):
        """Set callback for handling connection events"""
        self.connection_callback = callback
    
    def set_error_callback(self, callback: Callable):
        """Set callback for handling errors"""
        self.error_callback = callback
    
    @property
    def connection_status(self) -> Dict[str, Any]:
        """Get current connection status"""
        return {
            "is_connected": self.is_connected,
            "conversation_id": self.conversation_id,
            "connection_attempts": self.connection_attempts,
            "websocket_state": "open" if self.websocket and not self.websocket.closed else "closed"
        }