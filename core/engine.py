"""
MARVE 0.1 - Core Conversational Engine

Main conversational engine that orchestrates personality, memory, and language models
to create human-like conversational experiences with persistent memory.
"""

import asyncio
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from dataclasses import dataclass

from .personality import PersonalityEngine
from ..models.ollama_integration import LlamaLanguageModel
from ..memory import QdrantVectorStore, RAGSystem, RAGContext
from ..integration.orchestrator_client import OrchestratorClient, OrchestrationContext, OrchestrationResult
from ..config import settings
from ..config.settings import BASE_DIR


logger = logging.getLogger(__name__)


@dataclass
class ConversationTurn:
    """Represents a single conversation turn."""
    user_input: str
    assistant_response: str
    timestamp: datetime
    response_time: float
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class ConversationSession:
    """Represents a conversation session."""
    session_id: str
    turns: List[ConversationTurn]
    started_at: datetime
    last_activity: datetime
    personality_state: Dict[str, Any]


class ConversationalEngine:
    """Main conversational engine orchestrating all components."""
    
    def __init__(self):
        """Initialize the conversational engine components."""
        self.personality_engine = PersonalityEngine()
        self.language_model = LlamaLanguageModel()
        self.vector_store = QdrantVectorStore()
        self.rag_system = RAGSystem(self.vector_store)
        self.orchestrator_client = OrchestratorClient()
        self.current_session: Optional[ConversationSession] = None
        self._initialized = False
        self._orchestrator_enabled = True  # Can be disabled via config
    
    async def initialize(self):
        """Initialize all engine components."""
        logger.info("Initializing Conversational Engine...")
        
        # Load saved personality state if available
        personality_file = BASE_DIR / "data" / "personality_state.json"
        if personality_file.exists():
            self.personality_engine.load_state(str(personality_file))
            logger.info("Loaded saved personality state")
        
        # Initialize language model
        await self.language_model.initialize()
        
        # Initialize RAG system (includes vector store)
        await self.rag_system.initialize()
        
        self._initialized = True
        logger.info("Conversational Engine initialized successfully")
    
    async def start_session(self, session_id: str) -> ConversationSession:
        """Start a new conversation session."""
        if not self._initialized:
            raise RuntimeError("Engine not initialized. Call initialize() first.")
        
        self.current_session = ConversationSession(
            session_id=session_id,
            turns=[],
            started_at=datetime.now(),
            last_activity=datetime.now(),
            personality_state=self.personality_engine.get_personality_stats()
        )
        
        logger.info(f"Started new conversation session: {session_id}")
        return self.current_session
    
    async def process_message(
        self, 
        user_input: str,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Process a user message and generate a response."""
        if not self._initialized:
            raise RuntimeError("Engine not initialized. Call initialize() first.")
        
        start_time = asyncio.get_event_loop().time()
        
        # Ensure we have an active session
        if not self.current_session or (session_id and self.current_session.session_id != session_id):
            if session_id:
                await self.start_session(session_id)
            else:
                await self.start_session(f"session_{datetime.now().timestamp()}")
        
        try:
            # Get personality-based system prompt
            personality_prompt = self.personality_engine.get_personality_prompt()
            
            # Build conversation history from current session
            conversation_history = self._build_conversation_history()
            
            # Generate response using language model
            response = await self.language_model.generate_response(
                prompt=user_input,
                personality_prompt=personality_prompt,
                conversation_history=conversation_history,
                max_length=512,
                temperature=0.7
            )
            
            # Calculate total response time
            total_time = (asyncio.get_event_loop().time() - start_time) * 1000
            
            # Create conversation turn
            turn = ConversationTurn(
                user_input=user_input,
                assistant_response=response.text,
                timestamp=datetime.now(),
                response_time=total_time,
                metadata={
                    "model_generation_time": response.generation_time,
                    "model_metadata": response.metadata,
                    "personality_stats": self.personality_engine.get_personality_stats()
                }
            )
            
            # Add to current session
            self.current_session.turns.append(turn)
            self.current_session.last_activity = datetime.now()
            
            # Store conversation in memory if important
            conversation_length = len(self.current_session.turns)
            memory_id = await self.rag_system.store_conversation_if_important(
                user_input, response.text, conversation_length
            )
            
            if memory_id:
                turn.metadata["stored_memory_id"] = memory_id
            
            # Update personality conversation count
            self.personality_engine.increment_conversation_count()
            
            # Save personality state periodically
            if self.personality_engine.state.conversation_count % 10 == 0:
                await self._save_personality_state()
            
            logger.info(f"Processed message in {total_time:.2f}ms")
            
            return {
                "response": response.text,
                "response_time": total_time,
                "session_id": self.current_session.session_id,
                "turn_count": len(self.current_session.turns),
                "metadata": turn.metadata
            }
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            return {
                "response": "I apologize, but I encountered an error processing your message. Please try again.",
                "response_time": (asyncio.get_event_loop().time() - start_time) * 1000,
                "error": str(e),
                "session_id": self.current_session.session_id if self.current_session else None
            }
    
    async def process_message_with_rag(
        self,
        user_input: str,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Process message with RAG integration for context-aware responses."""
        if not self._initialized:
            raise RuntimeError("Engine not initialized. Call initialize() first.")
        
        start_time = asyncio.get_event_loop().time()
        
        # Ensure we have an active session
        if not self.current_session or (session_id and self.current_session.session_id != session_id):
            if session_id:
                await self.start_session(session_id)
            else:
                await self.start_session(f"session_{datetime.now().timestamp()}")
        
        try:
            # Get personality-based system prompt
            personality_prompt = self.personality_engine.get_personality_prompt()
            
            # Build conversation history from current session
            conversation_history = self._build_conversation_history()
            
            # Retrieve relevant context using RAG
            rag_context = await self.rag_system.retrieve_relevant_context(user_input)
            
            # Generate primary response
            primary_response = await self.language_model.generate_response(
                prompt=user_input,
                personality_prompt=personality_prompt,
                conversation_history=conversation_history,
                max_length=512,
                temperature=0.7
            )
            
            # If RAG found relevant context, integrate it using secondary model
            if rag_context.similarity_threshold_met and hasattr(self.language_model, 'generate_context_integrated_response'):
                final_response = await self.language_model.generate_context_integrated_response(
                    original_prompt=user_input,
                    personality_prompt=personality_prompt,
                    primary_response=primary_response,
                    rag_context=rag_context.context_text
                )
                response_text = final_response.text
                model_metadata = {
                    "primary_model": primary_response.metadata,
                    "secondary_model": final_response.metadata,
                    "rag_integration": True
                }
            else:
                # Use primary response without integration
                response_text = primary_response.text
                model_metadata = {
                    "primary_model": primary_response.metadata,
                    "rag_integration": False
                }
            
            # Calculate total response time
            total_time = (asyncio.get_event_loop().time() - start_time) * 1000
            
            # Create conversation turn
            turn = ConversationTurn(
                user_input=user_input,
                assistant_response=response_text,
                timestamp=datetime.now(),
                response_time=total_time,
                metadata={
                    "model_generation_time": primary_response.generation_time,
                    "model_metadata": model_metadata,
                    "personality_stats": self.personality_engine.get_personality_stats(),
                    "rag_stats": {
                        "memories_found": rag_context.total_memories_found,
                        "retrieval_time": rag_context.retrieval_time,
                        "threshold_met": rag_context.similarity_threshold_met,
                        "context_used": len(rag_context.context_text) > 0
                    }
                }
            )
            
            # Add to current session
            self.current_session.turns.append(turn)
            self.current_session.last_activity = datetime.now()
            
            # Store conversation in memory if important
            conversation_length = len(self.current_session.turns)
            memory_id = await self.rag_system.store_conversation_if_important(
                user_input, response_text, conversation_length
            )
            
            if memory_id:
                turn.metadata["stored_memory_id"] = memory_id
            
            # Update personality conversation count
            self.personality_engine.increment_conversation_count()
            
            # Save personality state periodically
            if self.personality_engine.state.conversation_count % 10 == 0:
                await self._save_personality_state()
            
            logger.info(
                f"Processed RAG message in {total_time:.2f}ms "
                f"(RAG: {rag_context.retrieval_time:.1f}ms, {rag_context.total_memories_found} memories)"
            )
            
            return {
                "response": response_text,
                "response_time": total_time,
                "session_id": self.current_session.session_id,
                "turn_count": len(self.current_session.turns),
                "metadata": turn.metadata
            }
            
        except Exception as e:
            logger.error(f"Error processing RAG message: {e}")
            # Fall back to regular processing
            return await self.process_message(user_input, session_id)
    
    async def process_message_with_orchestration(
        self,
        user_input: str,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process message with Master Orchestrator integration for action intelligence.
        
        This method first checks if the user's message requires action execution
        via the Master Orchestrator. If not, it falls back to conversational processing.
        """
        if not self._initialized:
            raise RuntimeError("Engine not initialized. Call initialize() first.")
        
        start_time = asyncio.get_event_loop().time()
        
        # Ensure we have an active session
        if not self.current_session or (session_id and self.current_session.session_id != session_id):
            if session_id:
                await self.start_session(session_id)
            else:
                await self.start_session(f"session_{datetime.now().timestamp()}")
        
        try:
            orchestration_result = None
            action_executed = False
            
            # Check for orchestration if enabled
            if self._orchestrator_enabled:
                try:
                    # Connect to orchestrator if not already connected
                    if not self.orchestrator_client.is_connected:
                        await self.orchestrator_client.connect(self.current_session.session_id)
                    
                    # Create orchestration context
                    conversation_history = self._build_conversation_history()
                    context = OrchestrationContext(
                        session_id=self.current_session.session_id,
                        conversation_history=conversation_history,
                        user_preferences={},  # Could be populated from user profile
                        current_emotion=self.personality_engine.state.current_emotion,
                        user_intent=""  # Could be populated from intent detection
                    )
                    
                    # Request orchestration
                    orchestration_result = await self.orchestrator_client.request_orchestration(
                        user_input, context
                    )
                    
                    if orchestration_result and orchestration_result.requires_orchestration:
                        action_executed = True
                        logger.info(f"Action executed via orchestrator: {orchestration_result.tasks_created} tasks")
                        
                        # Generate response incorporating orchestration results
                        action_response = await self._generate_action_response(
                            user_input, orchestration_result
                        )
                        
                        total_time = (asyncio.get_event_loop().time() - start_time) * 1000
                        
                        # Create conversation turn with orchestration metadata
                        turn = ConversationTurn(
                            user_input=user_input,
                            assistant_response=action_response,
                            timestamp=datetime.now(),
                            response_time=total_time,
                            metadata={
                                "orchestration": True,
                                "intent_classification": orchestration_result.intent_classification,
                                "tasks_executed": orchestration_result.tasks_created,
                                "execution_results": orchestration_result.execution_results,
                                "orchestration_id": orchestration_result.orchestration_id,
                                "personality_stats": self.personality_engine.get_personality_stats()
                            }
                        )
                        
                        # Add to current session
                        self.current_session.turns.append(turn)
                        self.current_session.last_activity = datetime.now()
                        
                        # Store in memory as important (action-based conversations are significant)
                        memory_id = await self.rag_system.store_conversation_if_important(
                            user_input, action_response, len(self.current_session.turns), importance_bonus=0.3
                        )
                        
                        if memory_id:
                            turn.metadata["stored_memory_id"] = memory_id
                        
                        # Update personality
                        self.personality_engine.increment_conversation_count()
                        
                        logger.info(f"Processed orchestrated message in {total_time:.2f}ms")
                        
                        return {
                            "response": action_response,
                            "response_time": total_time,
                            "session_id": self.current_session.session_id,
                            "turn_count": len(self.current_session.turns),
                            "metadata": turn.metadata,
                            "action_executed": True,
                            "orchestration_result": {
                                "requires_orchestration": orchestration_result.requires_orchestration,
                                "tasks_created": orchestration_result.tasks_created,
                                "intent": orchestration_result.intent_classification.get("primary_intent") if orchestration_result.intent_classification else None
                            }
                        }
                
                except Exception as e:
                    logger.warning(f"Orchestration failed, falling back to conversational: {e}")
                    # Continue to conversational processing
            
            # If no orchestration needed or orchestration failed, use regular RAG processing
            if not action_executed:
                result = await self.process_message_with_rag(user_input, session_id)
                
                # Add orchestration metadata to indicate it was checked
                if "metadata" in result:
                    result["metadata"]["orchestration_checked"] = True
                    result["metadata"]["orchestration_required"] = False
                
                result["action_executed"] = False
                return result
                
        except Exception as e:
            logger.error(f"Error in orchestrated message processing: {e}")
            # Fall back to basic message processing
            return await self.process_message(user_input, session_id)
    
    async def _generate_action_response(
        self, 
        user_input: str, 
        orchestration_result: OrchestrationResult
    ) -> str:
        """
        Generate a conversational response that incorporates orchestration results.
        """
        try:
            # Extract key information from orchestration result
            primary_intent = None
            if orchestration_result.intent_classification:
                primary_intent = orchestration_result.intent_classification.get("primary_intent")
            
            task_count = orchestration_result.tasks_created
            success_count = 0
            failed_count = 0
            
            if orchestration_result.execution_results:
                for result in orchestration_result.execution_results:
                    if result.get("status") == "completed":
                        success_count += 1
                    else:
                        failed_count += 1
            
            # Create a response that acknowledges the action and provides conversational context
            if success_count > 0:
                if primary_intent == "file_operations":
                    response_template = f"I've successfully handled your file operation request! I processed {task_count} task(s) and completed {success_count} operation(s). Is there anything else you'd like me to help you with regarding files?"
                elif primary_intent == "web_operations":
                    response_template = f"Great! I've completed your web search request. I processed {task_count} search task(s) successfully. Would you like me to help you with anything else or search for more information?"
                elif primary_intent == "system_operations":
                    response_template = f"System operation completed! I handled {task_count} system task(s) for you. Everything is ready. What else can I help you with?"
                else:
                    response_template = f"Task completed! I successfully executed {success_count} out of {task_count} requested operation(s). How else can I assist you today?"
            
            elif failed_count > 0:
                response_template = f"I attempted to handle your request, but encountered some issues with {failed_count} task(s). Let me know if you'd like me to try a different approach or if there's something else I can help you with."
            
            else:
                response_template = f"I've processed your request and identified it as requiring {primary_intent or 'system'} operations. While the task has been queued, let me know if you need any immediate assistance!"
            
            # Use the personality engine to make the response more natural
            personality_prompt = self.personality_engine.get_personality_prompt()
            
            # Generate a more natural response using the language model
            enhanced_response = await self.language_model.generate_response(
                prompt=f"The user said: '{user_input}'. I have completed their requested action. {response_template} Please respond in a natural, helpful way that acknowledges the completed action.",
                personality_prompt=personality_prompt,
                max_length=256,
                temperature=0.7
            )
            
            return enhanced_response.text
            
        except Exception as e:
            logger.error(f"Error generating action response: {e}")
            return f"I've completed your requested action! How else can I help you today?"
    
    async def set_orchestrator_enabled(self, enabled: bool):
        """Enable or disable orchestrator integration."""
        self._orchestrator_enabled = enabled
        if not enabled and self.orchestrator_client.is_connected:
            await self.orchestrator_client.disconnect()
        logger.info(f"Orchestrator integration {'enabled' if enabled else 'disabled'}")
    
    def _build_conversation_history(self, max_turns: int = 6) -> List[str]:
        """Build conversation history for context."""
        if not self.current_session:
            return []
        
        history = []
        recent_turns = self.current_session.turns[-max_turns:]
        
        for turn in recent_turns:
            history.append(f"Human: {turn.user_input}")
            history.append(f"MARVE: {turn.assistant_response}")
        
        return history
    
    async def provide_feedback(
        self, 
        feedback_type: str, 
        intensity: float = 0.5,
        specific_message: Optional[str] = None
    ):
        """Provide feedback to improve personality and responses."""
        self.personality_engine.process_user_feedback(feedback_type, intensity)
        await self._save_personality_state()
        
        logger.info(f"Processed feedback: {feedback_type} (intensity: {intensity})")
    
    async def get_session_stats(self) -> Dict[str, Any]:
        """Get statistics for the current session."""
        if not self.current_session:
            return {"error": "No active session"}
        
        turns = self.current_session.turns
        if not turns:
            return {
                "session_id": self.current_session.session_id,
                "turn_count": 0,
                "started_at": self.current_session.started_at.isoformat(),
                "personality": self.personality_engine.get_personality_stats()
            }
        
        avg_response_time = sum(turn.response_time for turn in turns) / len(turns)
        
        return {
            "session_id": self.current_session.session_id,
            "turn_count": len(turns),
            "started_at": self.current_session.started_at.isoformat(),
            "last_activity": self.current_session.last_activity.isoformat(),
            "avg_response_time": avg_response_time,
            "total_duration": (self.current_session.last_activity - self.current_session.started_at).total_seconds(),
            "personality": self.personality_engine.get_personality_stats()
        }
    
    async def end_session(self) -> Dict[str, Any]:
        """End the current conversation session."""
        if not self.current_session:
            return {"error": "No active session"}
        
        session_stats = await self.get_session_stats()
        
        # Save personality state
        await self._save_personality_state()
        
        logger.info(f"Ended session: {self.current_session.session_id}")
        self.current_session = None
        
        return {
            "message": "Session ended successfully",
            "final_stats": session_stats
        }
    
    async def _save_personality_state(self):
        """Save personality state to persistent storage."""
        try:
            personality_file = settings.BASE_DIR / "data" / "personality_state.json"
            personality_file.parent.mkdir(exist_ok=True)
            self.personality_engine.save_state(str(personality_file))
            logger.debug("Saved personality state")
        except Exception as e:
            logger.error(f"Failed to save personality state: {e}")
    
    async def get_memory_stats(self) -> Dict[str, Any]:
        """Get memory system statistics."""
        if not self._initialized:
            return {"error": "Engine not initialized"}
        
        return await self.rag_system.get_conversation_stats()
    
    async def cleanup(self):
        """Cleanup engine resources."""
        if self.current_session:
            await self.end_session()
        
        await self.language_model.cleanup()
        if self.rag_system:
            await self.rag_system.cleanup()
        logger.info("Conversational Engine cleaned up")
    
    def is_initialized(self) -> bool:
        """Check if the engine is initialized."""
        return self._initialized