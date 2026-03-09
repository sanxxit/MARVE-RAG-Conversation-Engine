"""
MARVE 0.1 - RAG (Retrieval-Augmented Generation) System

Implements the RAG system that combines vector search with conversation generation,
including memory importance classification and context integration logic.
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass
import re

from .vector_store import QdrantVectorStore, MemorySearchResult, ConversationMemory
from ..config import settings


logger = logging.getLogger(__name__)


@dataclass
class RAGContext:
    """Contextual information retrieved for RAG."""
    relevant_memories: List[MemorySearchResult]
    context_text: str
    retrieval_time: float
    similarity_threshold_met: bool
    total_memories_found: int


class MemoryImportanceClassifier:
    """Classifies conversation importance for storage decisions."""
    
    def __init__(self):
        # Keywords and patterns that indicate important information
        self.importance_indicators = {
            "high": [
                r"my name is",
                r"i am .*(?:years old|from|live in)",
                r"i work (?:as|at|in)",
                r"my (?:job|profession|career)",
                r"i study|i'm studying",
                r"my (?:hobbies|interests|passion)",
                r"i love|i hate|i enjoy|i dislike",
                r"my family|my (?:wife|husband|partner|children|kids|parents)",
                r"important to me",
                r"my goal|my dream|my plan",
                r"remember (?:this|that)",
                r"don't forget"
            ],
            "medium": [
                r"i think|i believe|i feel",
                r"my opinion",
                r"i prefer|i like|i don't like",
                r"usually|typically|normally",
                r"i tend to",
                r"reminds me",
                r"similar to",
                r"different from"
            ],
            "context": [
                r"what do you think",
                r"can you (?:help|assist)",
                r"tell me about",
                r"explain|describe",
                r"how (?:do|can|should)",
                r"why (?:is|do|does|should)"
            ]
        }
        
        # Emotional indicators that increase importance
        self.emotional_keywords = [
            "excited", "frustrated", "happy", "sad", "angry", "worried",
            "anxious", "proud", "disappointed", "grateful", "confused",
            "stressed", "relaxed", "motivated", "tired"
        ]
    
    def classify_importance(
        self, 
        user_message: str, 
        assistant_response: str,
        conversation_length: int = 0
    ) -> Tuple[float, str, Optional[str]]:
        """
        Classify the importance of a conversation turn.
        
        Returns:
            Tuple of (importance_score, reasoning, detected_emotion)
        """
        combined_text = f"{user_message} {assistant_response}".lower()
        importance_score = 0.5  # Base score
        reasoning_parts = []
        detected_emotion = None
        
        # Check for high importance indicators
        high_matches = sum(
            1 for pattern in self.importance_indicators["high"]
            if re.search(pattern, user_message.lower())
        )
        if high_matches > 0:
            importance_score += 0.3 * min(high_matches, 2)  # Cap at 2 matches
            reasoning_parts.append(f"Personal information shared ({high_matches} indicators)")
        
        # Check for medium importance indicators
        medium_matches = sum(
            1 for pattern in self.importance_indicators["medium"]
            if re.search(pattern, user_message.lower())
        )
        if medium_matches > 0:
            importance_score += 0.15 * min(medium_matches, 2)
            reasoning_parts.append(f"Personal preferences/opinions ({medium_matches} indicators)")
        
        # Check for emotional content
        emotional_words = [
            word for word in self.emotional_keywords
            if word in combined_text
        ]
        if emotional_words:
            importance_score += 0.2
            detected_emotion = emotional_words[0]  # Take first detected emotion
            reasoning_parts.append(f"Emotional content detected: {detected_emotion}")
        
        # Length-based importance (longer conversations often more meaningful)
        if len(user_message) > 100:
            importance_score += 0.1
            reasoning_parts.append("Detailed user input")
        
        if len(assistant_response) > 200:
            importance_score += 0.05
            reasoning_parts.append("Comprehensive response")
        
        # Conversation depth (later in conversation = potentially more personal)
        if conversation_length > 5:
            importance_score += 0.1
            reasoning_parts.append("Deep conversation")
        
        # Ensure score is within bounds
        importance_score = max(0.1, min(1.0, importance_score))
        
        reasoning = "; ".join(reasoning_parts) if reasoning_parts else "Standard conversation"
        
        return importance_score, reasoning, detected_emotion


class TopicClassifier:
    """Simple topic classification for conversation categorization."""
    
    def __init__(self):
        self.topic_keywords = {
            "personal": ["family", "friend", "relationship", "personal", "private", "myself"],
            "work": ["job", "work", "career", "office", "colleague", "business", "professional"],
            "hobby": ["hobby", "interest", "passion", "game", "music", "sport", "art", "creative"],
            "technology": ["computer", "software", "programming", "tech", "AI", "internet", "digital"],
            "health": ["health", "medical", "doctor", "exercise", "fitness", "mental", "wellness"],
            "travel": ["travel", "trip", "vacation", "country", "city", "visit", "tourism"],
            "education": ["school", "study", "learn", "education", "university", "course", "knowledge"],
            "entertainment": ["movie", "book", "show", "entertainment", "fun", "comedy", "drama"],
            "food": ["food", "eat", "cook", "recipe", "restaurant", "meal", "cuisine"],
            "general": ["help", "question", "information", "explain", "tell", "describe"]
        }
    
    def classify_topic(self, user_message: str, assistant_response: str) -> str:
        """Classify the main topic of the conversation."""
        combined_text = f"{user_message} {assistant_response}".lower()
        
        topic_scores = {}
        for topic, keywords in self.topic_keywords.items():
            score = sum(1 for keyword in keywords if keyword in combined_text)
            if score > 0:
                topic_scores[topic] = score
        
        if topic_scores:
            return max(topic_scores, key=topic_scores.get)
        else:
            return "general"


class RAGSystem:
    """Complete RAG system integrating retrieval and generation."""
    
    def __init__(self, vector_store: QdrantVectorStore):
        self.vector_store = vector_store
        self.importance_classifier = MemoryImportanceClassifier()
        self.topic_classifier = TopicClassifier()
        self._initialized = False
    
    async def initialize(self):
        """Initialize the RAG system."""
        logger.info("Initializing RAG system...")
        
        if not self.vector_store._initialized:
            await self.vector_store.initialize()
        
        self._initialized = True
        logger.info("RAG system initialized successfully")
    
    async def should_store_conversation(
        self,
        user_message: str,
        assistant_response: str,
        conversation_length: int = 0
    ) -> Tuple[bool, float, Dict[str, Any]]:
        """
        Determine if a conversation should be stored in memory.
        
        Returns:
            Tuple of (should_store, importance_score, metadata)
        """
        importance_score, reasoning, emotion = self.importance_classifier.classify_importance(
            user_message, assistant_response, conversation_length
        )
        
        topic = self.topic_classifier.classify_topic(user_message, assistant_response)
        
        # Decision threshold
        should_store = importance_score >= settings.memory_importance_threshold
        
        metadata = {
            "importance_reasoning": reasoning,
            "topic": topic,
            "emotion": emotion,
            "classification_timestamp": datetime.now().isoformat(),
            "conversation_length": conversation_length
        }
        
        logger.debug(
            f"Memory classification - Store: {should_store}, "
            f"Score: {importance_score:.2f}, Topic: {topic}, Emotion: {emotion}"
        )
        
        return should_store, importance_score, metadata
    
    async def store_conversation_if_important(
        self,
        user_message: str,
        assistant_response: str,
        conversation_length: int = 0
    ) -> Optional[str]:
        """Store conversation if it meets importance criteria."""
        if not self._initialized:
            raise RuntimeError("RAG system not initialized")
        
        should_store, importance_score, metadata = await self.should_store_conversation(
            user_message, assistant_response, conversation_length
        )
        
        if should_store:
            memory_id = await self.vector_store.store_conversation(
                user_message=user_message,
                assistant_response=assistant_response,
                importance_score=importance_score,
                emotion=metadata.get("emotion"),
                topic=metadata.get("topic"),
                additional_metadata=metadata
            )
            
            logger.info(f"Stored important conversation: {memory_id} (score: {importance_score:.2f})")
            return memory_id
        else:
            logger.debug(f"Skipped storing conversation (score: {importance_score:.2f} < threshold: {settings.memory_importance_threshold})")
            return None
    
    async def retrieve_relevant_context(
        self,
        query: str,
        max_results: int = None,
        similarity_threshold: float = None
    ) -> RAGContext:
        """Retrieve relevant conversation context for the query."""
        if not self._initialized:
            raise RuntimeError("RAG system not initialized")
        
        start_time = asyncio.get_event_loop().time()
        
        # Use settings defaults if not specified
        max_results = max_results or settings.max_rag_results
        similarity_threshold = similarity_threshold or settings.rag_similarity_threshold
        
        # Search for similar conversations
        search_results = await self.vector_store.search_similar_conversations(
            query=query,
            limit=max_results,
            similarity_threshold=similarity_threshold
        )
        
        # Build context text from results
        context_parts = []
        if search_results:
            context_parts.append("Relevant past conversations:")
            
            for i, result in enumerate(search_results):
                memory = result.memory
                context_parts.append(
                    f"{i+1}. [From {memory.timestamp.strftime('%B %d')}] "
                    f"User: {memory.user_message}"
                )
                if memory.assistant_response:
                    context_parts.append(f"   You responded: {memory.assistant_response}")
                context_parts.append("")  # Empty line for separation
        
        context_text = "\n".join(context_parts)
        retrieval_time = (asyncio.get_event_loop().time() - start_time) * 1000
        
        # Check if similarity threshold was met
        threshold_met = len(search_results) > 0 and (
            search_results[0].similarity_score >= similarity_threshold
        )
        
        logger.debug(
            f"RAG retrieval: {len(search_results)} results in {retrieval_time:.1f}ms, "
            f"threshold met: {threshold_met}"
        )
        
        return RAGContext(
            relevant_memories=search_results,
            context_text=context_text,
            retrieval_time=retrieval_time,
            similarity_threshold_met=threshold_met,
            total_memories_found=len(search_results)
        )
    
    async def get_conversation_stats(self) -> Dict[str, Any]:
        """Get statistics about stored conversations."""
        if not self._initialized:
            return {"error": "RAG system not initialized"}
        
        collection_stats = await self.vector_store.get_collection_stats()
        
        # Get recent conversations for additional stats
        recent_memories = await self.vector_store.get_recent_conversations(limit=50)
        
        if recent_memories:
            avg_importance = sum(m.importance_score for m in recent_memories) / len(recent_memories)
            
            topics = {}
            emotions = {}
            for memory in recent_memories:
                if memory.topic:
                    topics[memory.topic] = topics.get(memory.topic, 0) + 1
                if memory.emotion:
                    emotions[memory.emotion] = emotions.get(memory.emotion, 0) + 1
        else:
            avg_importance = 0.0
            topics = {}
            emotions = {}
        
        return {
            **collection_stats,
            "recent_conversations": len(recent_memories),
            "average_importance_score": avg_importance,
            "topic_distribution": topics,
            "emotion_distribution": emotions,
            "memory_threshold": settings.memory_importance_threshold,
            "rag_threshold": settings.rag_similarity_threshold
        }
    
    async def cleanup(self):
        """Cleanup RAG system resources."""
        if self.vector_store:
            await self.vector_store.cleanup()
        logger.info("RAG system cleaned up")