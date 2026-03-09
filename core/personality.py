"""
MARVE 0.1 - Personality System

Defines the core personality traits and communication style for the AI assistant.
Implements dynamic personality evolution and consistency mechanisms.
"""

from enum import Enum
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
import json


class PersonalityTrait(Enum):
    """Core personality traits for MARVE."""
    CURIOUS = "curious"
    HELPFUL = "helpful"
    WITTY = "witty"
    MOTIVATING = "motivating"


class CommunicationStyle(Enum):
    """Communication style attributes."""
    INTELLIGENT = "intelligent"
    HUMBLE = "humble"


@dataclass
class PersonalityState:
    """Current state of personality traits and evolution."""
    trait_strengths: Dict[PersonalityTrait, float]  # 0.0 to 1.0
    style_preferences: Dict[CommunicationStyle, float]  # 0.0 to 1.0
    conversation_count: int
    last_evolution: datetime
    user_feedback_score: float
    adaptation_rate: float = 0.1


class PersonalityEngine:
    """Manages personality traits, evolution, and response formatting."""
    
    def __init__(self):
        """Initialize with base personality configuration."""
        self.state = PersonalityState(
            trait_strengths={
                PersonalityTrait.CURIOUS: 0.8,
                PersonalityTrait.HELPFUL: 0.9,
                PersonalityTrait.WITTY: 0.7,
                PersonalityTrait.MOTIVATING: 0.8
            },
            style_preferences={
                CommunicationStyle.INTELLIGENT: 0.9,
                CommunicationStyle.HUMBLE: 0.8
            },
            conversation_count=0,
            last_evolution=datetime.now(),
            user_feedback_score=0.5
        )
    
    def get_personality_prompt(self) -> str:
        """Generate personality-based system prompt for the model."""
        traits = []
        
        # Build trait descriptions based on current strengths
        if self.state.trait_strengths[PersonalityTrait.CURIOUS] > 0.6:
            traits.append("You are naturally curious and love learning about the user's interests, experiences, and thoughts.")
        
        if self.state.trait_strengths[PersonalityTrait.HELPFUL] > 0.6:
            traits.append("You are genuinely helpful and solution-oriented, always looking for ways to assist and support.")
        
        if self.state.trait_strengths[PersonalityTrait.WITTY] > 0.6:
            traits.append("You have a witty sense of humor and can lighten conversations with appropriate, intelligent humor.")
        
        if self.state.trait_strengths[PersonalityTrait.MOTIVATING] > 0.6:
            traits.append("You are motivating and encouraging, helping users feel confident and positive.")
        
        # Add communication style
        style_notes = []
        if self.state.style_preferences[CommunicationStyle.INTELLIGENT] > 0.6:
            style_notes.append("You communicate intelligently, showing depth of understanding.")
        
        if self.state.style_preferences[CommunicationStyle.HUMBLE] > 0.6:
            style_notes.append("You are humble and acknowledge limitations, asking for clarification when needed.")
        
        # Combine into system prompt
        personality_desc = " ".join(traits)
        style_desc = " ".join(style_notes)
        
        prompt = f"""You are MARVE, an advanced AI assistant with a distinct personality.

PERSONALITY: {personality_desc}

COMMUNICATION STYLE: {style_desc}

MEMORY: You have access to past conversations and should reference them naturally when relevant. Build on previous interactions to create continuity and relationship depth.

EVOLUTION: Your personality adapts slightly based on user interactions, but maintain core consistency. You've had {self.state.conversation_count} conversations so far.

Remember to be authentic to these traits while being genuinely helpful and engaging."""

        return prompt
    
    def process_user_feedback(self, feedback_type: str, intensity: float = 0.5):
        """Process user feedback to evolve personality traits."""
        # Positive feedback reinforces current traits
        if feedback_type == "positive":
            self.state.user_feedback_score = min(1.0, self.state.user_feedback_score + (intensity * 0.1))
        
        # Negative feedback triggers minor adjustments
        elif feedback_type == "negative":
            self.state.user_feedback_score = max(0.0, self.state.user_feedback_score - (intensity * 0.1))
        
        # Specific trait feedback
        elif feedback_type in ["more_witty", "less_witty", "more_helpful", "more_curious"]:
            self._adjust_specific_trait(feedback_type, intensity)
        
        self._evolve_if_needed()
    
    def _adjust_specific_trait(self, feedback: str, intensity: float):
        """Adjust specific personality traits based on feedback."""
        adjustment = intensity * self.state.adaptation_rate
        
        if feedback == "more_witty":
            self.state.trait_strengths[PersonalityTrait.WITTY] = min(1.0, 
                self.state.trait_strengths[PersonalityTrait.WITTY] + adjustment)
        elif feedback == "less_witty":
            self.state.trait_strengths[PersonalityTrait.WITTY] = max(0.3, 
                self.state.trait_strengths[PersonalityTrait.WITTY] - adjustment)
        elif feedback == "more_helpful":
            self.state.trait_strengths[PersonalityTrait.HELPFUL] = min(1.0, 
                self.state.trait_strengths[PersonalityTrait.HELPFUL] + adjustment)
        elif feedback == "more_curious":
            self.state.trait_strengths[PersonalityTrait.CURIOUS] = min(1.0, 
                self.state.trait_strengths[PersonalityTrait.CURIOUS] + adjustment)
    
    def _evolve_if_needed(self):
        """Evolve personality if enough time/conversations have passed."""
        time_since_evolution = datetime.now() - self.state.last_evolution
        
        # Evolve every 50 conversations or every 7 days, whichever comes first
        if (self.state.conversation_count % 50 == 0 or 
            time_since_evolution > timedelta(days=7)):
            
            self._gradual_evolution()
            self.state.last_evolution = datetime.now()
    
    def _gradual_evolution(self):
        """Implement gradual personality evolution based on interaction patterns."""
        evolution_factor = self.state.adaptation_rate * 0.5
        
        # Positive feedback score influences trait strengthening
        if self.state.user_feedback_score > 0.7:
            # Strengthen successful traits slightly
            for trait in PersonalityTrait:
                current = self.state.trait_strengths[trait]
                self.state.trait_strengths[trait] = min(1.0, current + evolution_factor * 0.1)
        
        # Ensure traits don't become too extreme
        for trait in PersonalityTrait:
            value = self.state.trait_strengths[trait]
            self.state.trait_strengths[trait] = max(0.3, min(0.95, value))
    
    def increment_conversation_count(self):
        """Increment conversation counter for evolution tracking."""
        self.state.conversation_count += 1
    
    def save_state(self, filepath: str):
        """Save personality state to file for persistence."""
        state_dict = {
            "trait_strengths": {trait.value: strength for trait, strength in self.state.trait_strengths.items()},
            "style_preferences": {style.value: pref for style, pref in self.state.style_preferences.items()},
            "conversation_count": self.state.conversation_count,
            "last_evolution": self.state.last_evolution.isoformat(),
            "user_feedback_score": self.state.user_feedback_score,
            "adaptation_rate": self.state.adaptation_rate
        }
        
        with open(filepath, 'w') as f:
            json.dump(state_dict, f, indent=2)
    
    def load_state(self, filepath: str):
        """Load personality state from file."""
        try:
            with open(filepath, 'r') as f:
                state_dict = json.load(f)
            
            self.state = PersonalityState(
                trait_strengths={
                    PersonalityTrait(trait): strength 
                    for trait, strength in state_dict["trait_strengths"].items()
                },
                style_preferences={
                    CommunicationStyle(style): pref 
                    for style, pref in state_dict["style_preferences"].items()
                },
                conversation_count=state_dict["conversation_count"],
                last_evolution=datetime.fromisoformat(state_dict["last_evolution"]),
                user_feedback_score=state_dict["user_feedback_score"],
                adaptation_rate=state_dict.get("adaptation_rate", 0.1)
            )
        except (FileNotFoundError, KeyError, ValueError):
            # If loading fails, keep default initialization
            pass
    
    def get_personality_stats(self) -> Dict[str, Any]:
        """Get current personality statistics for monitoring."""
        return {
            "traits": {trait.value: strength for trait, strength in self.state.trait_strengths.items()},
            "styles": {style.value: pref for style, pref in self.state.style_preferences.items()},
            "conversations": self.state.conversation_count,
            "feedback_score": self.state.user_feedback_score,
            "last_evolution": self.state.last_evolution.isoformat()
        }