# MARVE Conversational Engine - API Reference

## 🚀 Core Classes

### ConversationalEngine

**Main orchestrator class managing all conversational AI components.**

```python
class ConversationalEngine:
    """Main conversational engine orchestrating all components."""
```

#### Initialization
```python
engine = ConversationalEngine()
await engine.initialize()  # Required before use
```

#### Core Methods

##### `async initialize() -> None`
Initialize all engine components (language model, RAG system, personality engine).

**Usage:**
```python
await engine.initialize()
```

**Raises:**
- `RuntimeError`: If initialization fails
- `ConnectionError`: If external services are unavailable

---

##### `async start_session(session_id: str) -> ConversationSession`
Start a new conversation session for a user.

**Parameters:**
- `session_id` (str): Unique identifier for the session

**Returns:**
- `ConversationSession`: Session object with metadata

**Usage:**
```python
session = await engine.start_session("user_123")
```

---

##### `async process_message(user_input: str, session_id: Optional[str] = None) -> Dict[str, Any]`
Process a user message with basic conversation capabilities.

**Parameters:**
- `user_input` (str): User's message
- `session_id` (Optional[str]): Session identifier (auto-creates if None)

**Returns:**
```python
{
    "response": str,           # AI response text
    "response_time": float,    # Processing time in milliseconds
    "session_id": str,         # Session identifier
    "turn_count": int,         # Number of turns in session
    "metadata": Dict[str, Any] # Additional processing metadata
}
```

**Usage:**
```python
response = await engine.process_message("Hello, how are you?")
print(response["response"])
```

---

##### `async process_message_with_rag(user_input: str, session_id: Optional[str] = None) -> Dict[str, Any]`
Process message with RAG (Retrieval-Augmented Generation) for context-aware responses.

**Parameters:**
- `user_input` (str): User's message
- `session_id` (Optional[str]): Session identifier

**Returns:** Same as `process_message()` with additional RAG metadata:
```python
{
    # ... standard response fields ...
    "metadata": {
        "rag_stats": {
            "memories_found": int,        # Number of relevant memories
            "retrieval_time": float,      # RAG retrieval time (ms)
            "threshold_met": bool,        # Whether similarity threshold met
            "context_used": bool          # Whether context was integrated
        }
    }
}
```

**Usage:**
```python
response = await engine.process_message_with_rag(
    "What did we discuss about machine learning?"
)
```

---

##### `async process_message_with_orchestration(user_input: str, session_id: Optional[str] = None) -> Dict[str, Any]`
Process message with Master Orchestrator integration for action execution.

**Parameters:**
- `user_input` (str): User's message
- `session_id` (Optional[str]): Session identifier

**Returns:** Same as `process_message_with_rag()` with orchestration metadata:
```python
{
    # ... standard response fields ...
    "action_executed": bool,           # Whether actions were performed
    "orchestration_result": {
        "requires_orchestration": bool,
        "tasks_created": int,
        "intent": str
    }
}
```

---

##### `async provide_feedback(feedback_type: str, intensity: float = 0.5, specific_message: Optional[str] = None) -> None`
Provide feedback to evolve personality traits.

**Parameters:**
- `feedback_type` (str): Type of feedback
  - `"positive"`, `"negative"`: General feedback
  - `"more_witty"`, `"less_witty"`, `"more_helpful"`, `"more_curious"`: Specific traits
- `intensity` (float): Feedback strength (0.0-1.0)
- `specific_message` (Optional[str]): Context message

**Usage:**
```python
await engine.provide_feedback("more_witty", intensity=0.8)
await engine.provide_feedback("positive", intensity=0.9)
```

---

##### `async get_session_stats() -> Dict[str, Any]`
Get statistics for the current conversation session.

**Returns:**
```python
{
    "session_id": str,
    "turn_count": int,
    "started_at": str,             # ISO timestamp
    "last_activity": str,          # ISO timestamp
    "avg_response_time": float,    # Average response time (ms)
    "total_duration": float,       # Session duration (seconds)
    "personality": Dict[str, Any]  # Current personality stats
}
```

---

##### `async get_memory_stats() -> Dict[str, Any]`
Get memory system statistics and performance metrics.

**Returns:**
```python
{
    "total_conversations": int,
    "stored_memories": int,
    "storage_efficiency": float,
    "avg_retrieval_time": float,
    "collection_size": int
}
```

---

##### `async end_session() -> Dict[str, Any]`
End the current conversation session and return final statistics.

**Returns:**
```python
{
    "message": str,
    "final_stats": Dict[str, Any]  # Final session statistics
}
```

---

##### `async cleanup() -> None`
Clean up engine resources and close connections.

**Usage:**
```python
await engine.cleanup()  # Always call before shutdown
```

---

### PersonalityEngine

**Manages dynamic personality traits and evolution.**

```python
from core.personality import PersonalityEngine, PersonalityTrait
```

#### Core Methods

##### `get_personality_prompt() -> str`
Generate personality-based system prompt for language model.

**Returns:** Dynamically generated system prompt based on current trait strengths.

---

##### `process_user_feedback(feedback_type: str, intensity: float = 0.5) -> None`
Process user feedback to evolve personality traits.

**Parameters:**
- `feedback_type` (str): Feedback type
- `intensity` (float): Feedback intensity (0.0-1.0)

---

##### `get_personality_stats() -> Dict[str, Any]`
Get current personality statistics.

**Returns:**
```python
{
    "traits": {
        "curious": float,      # 0.0-1.0
        "helpful": float,
        "witty": float,
        "motivating": float
    },
    "styles": {
        "intelligent": float,
        "humble": float
    },
    "conversations": int,      # Total conversation count
    "feedback_score": float,   # Overall feedback score
    "last_evolution": str      # ISO timestamp
}
```

---

##### `save_state(filepath: str) -> None`
Save personality state to persistent storage.

---

##### `load_state(filepath: str) -> None`
Load personality state from persistent storage.

---

### RAGSystem

**Manages retrieval-augmented generation with intelligent memory.**

```python
from memory.rag_system import RAGSystem
```

#### Core Methods

##### `async initialize() -> None`
Initialize RAG system and vector store.

---

##### `async store_conversation_if_important(user_input: str, ai_response: str, conversation_length: int, importance_bonus: float = 0.0) -> Optional[str]`
Store conversation if it meets importance criteria.

**Parameters:**
- `user_input` (str): User's input
- `ai_response` (str): AI response  
- `conversation_length` (int): Current conversation length
- `importance_bonus` (float): Additional importance scoring

**Returns:** Memory ID if stored, None if not important enough

---

##### `async retrieve_relevant_context(query: str, max_memories: int = 5) -> RAGContext`
Retrieve relevant conversation context for a query.

**Parameters:**
- `query` (str): Search query
- `max_memories` (int): Maximum memories to retrieve

**Returns:**
```python
@dataclass
class RAGContext:
    context_text: str              # Assembled context
    total_memories_found: int      # Number of memories found
    retrieval_time: float          # Retrieval time (ms)
    similarity_threshold_met: bool # Whether threshold was met
    memories: List[Dict]           # Raw memory objects
```

---

## 🎭 Personality System

### Personality Traits
```python
class PersonalityTrait(Enum):
    CURIOUS = "curious"        # Information seeking, question asking
    HELPFUL = "helpful"        # Solution-oriented, supportive  
    WITTY = "witty"           # Humor integration, clever observations
    MOTIVATING = "motivating"  # Encouraging, positive reinforcement
```

### Communication Styles
```python
class CommunicationStyle(Enum):
    INTELLIGENT = "intelligent"  # Shows depth of understanding
    HUMBLE = "humble"           # Acknowledges limitations
```

### Trait Strengths
- Range: 0.0 (minimal) to 1.0 (maximum)
- Default values: Curious(0.8), Helpful(0.9), Witty(0.7), Motivating(0.8)
- Evolution: Gradual adjustment based on user feedback

## 🧠 Memory System

### Importance Scoring
Conversations are scored for storage based on:
- **Length and complexity**: Longer, more detailed conversations
- **User feedback**: Positive/negative response indicators
- **Novel information**: New topics or unique content
- **Emotional markers**: Questions, exclamations, sentiment
- **Engagement patterns**: Follow-up questions, detailed responses

### Storage Efficiency
- **Threshold**: ~0.3 similarity score for relevance
- **Retention**: ~15% of conversations stored as important
- **Retrieval**: <30ms for semantic similarity search
- **Context**: Maximum 5 memories per query

## ⚡ Performance Characteristics

### Response Times
- **Basic Processing**: ~400ms average
- **RAG Enhanced**: ~500ms average (+25% overhead)
- **Memory Retrieval**: <30ms for similarity search
- **Personality Updates**: <50ms for trait adjustments

### Resource Usage
- **Memory**: Efficient vector storage with metadata indexing
- **CPU**: Async processing prevents blocking
- **Network**: Connection pooling for external services
- **Storage**: Persistent state with cleanup mechanisms

## 🔧 Configuration

### Environment Variables
```bash
OLLAMA_BASE_URL=http://localhost:11434    # Language model API
QDRANT_HOST=localhost                     # Vector database host
QDRANT_PORT=6333                          # Vector database port
LOG_LEVEL=INFO                            # Logging level
PERSONALITY_PERSISTENCE_PATH=/data/personality  # State storage
```

### Runtime Configuration
```python
# Personality tuning
engine.personality_engine.state.adaptation_rate = 0.1  # Evolution speed

# RAG system tuning  
engine.rag_system.similarity_threshold = 0.3           # Relevance threshold
engine.rag_system.max_context_memories = 5             # Context limit

# Performance settings
max_conversation_history = 6                           # Context turns
response_timeout = 30                                  # Request timeout
```

## 🚨 Error Handling

### Common Exceptions
- `RuntimeError`: Engine not initialized
- `ConnectionError`: External service unavailable
- `TimeoutError`: Request timeout exceeded
- `ValidationError`: Invalid parameters

### Graceful Degradation
- RAG failure → Falls back to basic processing
- Language model error → Returns error message
- Memory system failure → Continues without storage
- Session error → Maintains conversation capability

## 📊 Monitoring

### Built-in Metrics
All processing methods return detailed metadata for monitoring:
- Response times and performance statistics
- Memory retrieval success rates and relevance scores
- Personality evolution tracking and feedback analysis
- Session duration and turn count analytics
- Error rates and recovery patterns

### Health Checks
```python
# Check engine status
is_ready = engine.is_initialized()

# Monitor component health
memory_stats = await engine.get_memory_stats()
session_stats = await engine.get_session_stats()
personality_stats = engine.personality_engine.get_personality_stats()
```