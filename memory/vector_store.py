"""
MARVE 0.1 - Vector Store Integration

Manages vector database operations using Qdrant for persistent conversation memory.
Handles conversation embedding, storage, retrieval, and similarity search.
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
import uuid
import numpy as np
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.http import models as qdrant_models
from qdrant_client.http.exceptions import UnexpectedResponse
from FlagEmbedding import BGEM3FlagModel

from ..config import settings


logger = logging.getLogger(__name__)


@dataclass
class ConversationMemory:
    """Represents a stored conversation memory."""
    id: str
    user_message: str
    assistant_response: str
    timestamp: datetime
    embedding: Optional[List[float]] = None
    metadata: Optional[Dict[str, Any]] = None
    importance_score: float = 0.5
    emotion: Optional[str] = None
    topic: Optional[str] = None


@dataclass
class MemorySearchResult:
    """Result from memory search with similarity scoring."""
    memory: ConversationMemory
    similarity_score: float
    rank_score: float  # Combined ranking score


class EmbeddingManager:
    """Manages text embeddings using BGE-M3 model."""
    
    def __init__(self):
        self.model: Optional[BGEM3FlagModel] = None
        self._model_initialized = False
    
    async def initialize(self):
        """Initialize the BGE-M3 embedding model."""
        logger.info("Loading BGE-M3 embedding model...")
        
        # Load model in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        self.model = await loop.run_in_executor(
            None, 
            lambda: BGEM3FlagModel(
                settings.bge_m3_model_path,
                use_fp16=True  # Use half precision for speed
            )
        )
        
        self._model_initialized = True
        logger.info("BGE-M3 model loaded successfully")
    
    async def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        if not self._model_initialized or not self.model:
            raise RuntimeError("Embedding model not initialized")
        
        # Generate embedding in thread pool
        loop = asyncio.get_event_loop()
        embedding = await loop.run_in_executor(
            None,
            lambda: self.model.encode([text])['dense_vecs'][0].tolist()
        )
        
        return embedding
    
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts."""
        if not self._model_initialized or not self.model:
            raise RuntimeError("Embedding model not initialized")
        
        # Generate embeddings in thread pool
        loop = asyncio.get_event_loop()
        embeddings = await loop.run_in_executor(
            None,
            lambda: self.model.encode(texts)['dense_vecs']
        )
        
        return [embedding.tolist() for embedding in embeddings]


class QdrantVectorStore:
    """Vector store implementation using Qdrant."""
    
    def __init__(self):
        self.client: Optional[QdrantClient] = None
        self.collection_name = settings.qdrant_collection_name
        self.embedding_manager = EmbeddingManager()
        self._initialized = False
    
    async def initialize(self):
        """Initialize Qdrant client and collection."""
        logger.info("Initializing Qdrant vector store...")
        
        # Initialize Qdrant client (local persistent instance)
        self.client = QdrantClient(path="./qdrant_data")
        
        # Initialize embedding manager
        await self.embedding_manager.initialize()
        
        # Create collection if it doesn't exist
        await self._ensure_collection_exists()
        
        self._initialized = True
        logger.info("Qdrant vector store initialized successfully")
    
    async def _ensure_collection_exists(self):
        """Ensure the conversation collection exists."""
        try:
            # Check if collection exists
            collections = self.client.get_collections().collections
            collection_exists = any(
                collection.name == self.collection_name 
                for collection in collections
            )
            
            if not collection_exists:
                logger.info(f"Creating collection: {self.collection_name}")
                
                # Create collection with BGE-M3 vector size (1024 dimensions)
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=qdrant_models.VectorParams(
                        size=1024,  # BGE-M3 embedding dimension for superior semantic understanding
                        distance=qdrant_models.Distance.COSINE
                    )
                )
                
                logger.info(f"Collection {self.collection_name} created")
            else:
                logger.info(f"Collection {self.collection_name} already exists")
                
        except Exception as e:
            logger.error(f"Error ensuring collection exists: {e}")
            raise
    
    async def store_conversation(
        self, 
        user_message: str,
        assistant_response: str,
        importance_score: float = 0.5,
        emotion: Optional[str] = None,
        topic: Optional[str] = None,
        additional_metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Store a conversation in the vector database."""
        if not self._initialized:
            raise RuntimeError("Vector store not initialized")
        
        # Create conversation text for embedding
        conversation_text = f"User: {user_message}\nAssistant: {assistant_response}"
        
        # Generate embedding
        embedding = await self.embedding_manager.embed_text(conversation_text)
        
        # Create memory record
        memory_id = str(uuid.uuid4())
        memory = ConversationMemory(
            id=memory_id,
            user_message=user_message,
            assistant_response=assistant_response,
            timestamp=datetime.now(),
            embedding=embedding,
            importance_score=importance_score,
            emotion=emotion,
            topic=topic,
            metadata=additional_metadata or {}
        )
        
        # Prepare metadata for Qdrant
        payload = {
            "user_message": user_message,
            "assistant_response": assistant_response,
            "timestamp": memory.timestamp.isoformat(),
            "importance_score": importance_score,
            "emotion": emotion,
            "topic": topic,
            "conversation_text": conversation_text,
            **memory.metadata
        }
        
        # Store in Qdrant
        try:
            self.client.upsert(
                collection_name=self.collection_name,
                points=[
                    qdrant_models.PointStruct(
                        id=memory_id,
                        vector=embedding,
                        payload=payload
                    )
                ]
            )
            
            logger.debug(f"Stored conversation memory: {memory_id}")
            return memory_id
            
        except Exception as e:
            logger.error(f"Error storing conversation: {e}")
            raise
    
    async def search_similar_conversations(
        self,
        query: str,
        limit: int = 5,
        similarity_threshold: float = 0.7,
        importance_weight: float = 0.3,
        recency_weight: float = 0.2
    ) -> List[MemorySearchResult]:
        """Search for similar conversations using semantic similarity."""
        if not self._initialized:
            raise RuntimeError("Vector store not initialized")
        
        # Generate query embedding
        query_embedding = await self.embedding_manager.embed_text(query)
        
        # Search in Qdrant
        try:
            search_results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=limit * 2,  # Get more results for filtering
                score_threshold=similarity_threshold
            )
            
            # Convert to MemorySearchResult objects with ranking
            results = []
            current_time = datetime.now()
            
            for result in search_results:
                payload = result.payload
                
                # Calculate recency score (decay over time)
                timestamp = datetime.fromisoformat(payload["timestamp"])
                days_old = (current_time - timestamp).days
                recency_score = max(0.1, 1.0 - (days_old / 30.0))  # 30-day decay
                
                # Calculate combined rank score
                similarity_score = result.score
                importance_score = payload.get("importance_score", 0.5)
                
                rank_score = (
                    similarity_score * (1.0 - importance_weight - recency_weight) +
                    importance_score * importance_weight +
                    recency_score * recency_weight
                )
                
                # Create memory object
                memory = ConversationMemory(
                    id=result.id,
                    user_message=payload["user_message"],
                    assistant_response=payload["assistant_response"],
                    timestamp=timestamp,
                    importance_score=importance_score,
                    emotion=payload.get("emotion"),
                    topic=payload.get("topic"),
                    metadata=payload
                )
                
                results.append(MemorySearchResult(
                    memory=memory,
                    similarity_score=similarity_score,
                    rank_score=rank_score
                ))
            
            # Sort by rank score and return top results
            results.sort(key=lambda x: x.rank_score, reverse=True)
            return results[:limit]
            
        except Exception as e:
            logger.error(f"Error searching conversations: {e}")
            return []
    
    async def get_recent_conversations(
        self, 
        limit: int = 10,
        days: int = 7
    ) -> List[ConversationMemory]:
        """Get recent conversations within specified time range."""
        if not self._initialized:
            raise RuntimeError("Vector store not initialized")
        
        # Calculate timestamp filter
        cutoff_time = datetime.now() - timedelta(days=days)
        
        try:
            # Query with timestamp filter
            search_results = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=qdrant_models.Filter(
                    must=[
                        qdrant_models.FieldCondition(
                            key="timestamp",
                            match=qdrant_models.MatchValue(
                                value=cutoff_time.isoformat()
                            ),
                            range=qdrant_models.Range(
                                gte=cutoff_time.isoformat()
                            )
                        )
                    ]
                ),
                limit=limit,
                with_payload=True
            )
            
            # Convert to ConversationMemory objects
            memories = []
            for result in search_results[0]:  # scroll returns tuple (records, next_page_offset)
                payload = result.payload
                
                memory = ConversationMemory(
                    id=result.id,
                    user_message=payload["user_message"],
                    assistant_response=payload["assistant_response"],
                    timestamp=datetime.fromisoformat(payload["timestamp"]),
                    importance_score=payload.get("importance_score", 0.5),
                    emotion=payload.get("emotion"),
                    topic=payload.get("topic"),
                    metadata=payload
                )
                memories.append(memory)
            
            # Sort by timestamp (most recent first)
            memories.sort(key=lambda x: x.timestamp, reverse=True)
            return memories
            
        except Exception as e:
            logger.error(f"Error getting recent conversations: {e}")
            return []
    
    async def delete_conversation(self, memory_id: str) -> bool:
        """Delete a specific conversation from storage."""
        if not self._initialized:
            raise RuntimeError("Vector store not initialized")
        
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=qdrant_models.PointIdsList(
                    points=[memory_id]
                )
            )
            
            logger.debug(f"Deleted conversation memory: {memory_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting conversation: {e}")
            return False
    
    async def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the vector collection."""
        if not self._initialized:
            raise RuntimeError("Vector store not initialized")
        
        try:
            collection_info = self.client.get_collection(self.collection_name)
            
            return {
                "total_conversations": collection_info.points_count,
                "vector_size": collection_info.config.params.vectors.size,
                "distance_metric": collection_info.config.params.vectors.distance.value,
                "collection_name": self.collection_name
            }
            
        except Exception as e:
            logger.error(f"Error getting collection stats: {e}")
            return {}
    
    async def cleanup(self):
        """Cleanup resources."""
        if self.client:
            # Qdrant client doesn't need explicit cleanup
            pass
        logger.info("Vector store cleaned up")