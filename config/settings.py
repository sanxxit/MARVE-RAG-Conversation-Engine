"""
MARVE 0.1 - Configuration Settings

Central configuration management for the conversational engine.
"""

import os
from pathlib import Path
from typing import Optional, List
from pydantic_settings import BaseSettings
from pydantic import validator


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Core Application
    app_name: str = "MARVE 0.1"
    debug: bool = False
    environment: str = "development"
    log_level: str = "INFO"
    
    # Model Paths
    llama_70b_model_path: str = "models/llama-3-70b-instruct"
    llama_8b_model_path: str = "models/llama-3-8b-instruct"
    bge_m3_model_path: str = "models/bge-m3"
    
    # Vector Database Configuration
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_collection_name: str = "marve_conversations"
    
    # Performance Settings
    max_context_length: int = 8192
    rag_similarity_threshold: float = 0.7
    max_rag_results: int = 5
    parallel_processing: bool = True
    
    # Response Time Targets (milliseconds)
    target_stt_time: int = 150
    target_primary_model_time: int = 800
    target_rag_search_time: int = 30
    target_secondary_model_time: int = 200
    target_tts_time: int = 50
    
    # Voice Configuration
    stt_model: str = "distil-small.en"
    tts_voice: str = "default"
    wake_word: str = "marve"
    audio_sample_rate: int = 16000
    
    # Security
    jwt_secret_key: str = "your_jwt_secret_key_here"
    api_key: str = "your_api_key_here"
    allowed_hosts: List[str] = ["localhost", "127.0.0.1"]
    
    # System Integration Ports
    windows_helper_port: int = 8765
    orchestrator_port: int = 8002
    conversation_engine_port: int = 8001
    
    # Personality Configuration
    personality_traits: List[str] = ["curious", "helpful", "witty", "motivating"]
    communication_style: List[str] = ["intelligent", "humble"]
    
    # Memory System
    memory_importance_threshold: float = 0.5
    max_stored_conversations: int = 10000
    memory_cleanup_interval: int = 86400  # 24 hours in seconds
    
    @validator('rag_similarity_threshold')
    def validate_similarity_threshold(cls, v):
        if not 0.0 <= v <= 1.0:
            raise ValueError('RAG similarity threshold must be between 0.0 and 1.0')
        return v
    
    @validator('max_context_length')
    def validate_context_length(cls, v):
        if v <= 0:
            raise ValueError('Max context length must be positive')
        return v
    
    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()

# Directory paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"

# Ensure required directories exist
for directory in [MODELS_DIR, DATA_DIR, LOGS_DIR]:
    directory.mkdir(exist_ok=True)