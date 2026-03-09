"""Core module for MARVE 0.1 Conversational Engine."""

from .engine import ConversationalEngine, ConversationTurn, ConversationSession
from .personality import PersonalityEngine, PersonalityTrait, CommunicationStyle, PersonalityState

__all__ = [
    "ConversationalEngine",
    "ConversationTurn", 
    "ConversationSession",
    "PersonalityEngine",
    "PersonalityTrait",
    "CommunicationStyle", 
    "PersonalityState"
]