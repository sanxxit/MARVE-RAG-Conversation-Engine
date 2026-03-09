#!/usr/bin/env python3
"""
MARVE Conversational Engine - Usage Examples

Demonstrates key features and usage patterns for the conversational engine.
Shows personality evolution, RAG integration, and session management.
"""

import asyncio
import time
from typing import Dict, Any
from datetime import datetime

# Import the conversational engine components
from core.engine import ConversationalEngine
from core.personality import PersonalityTrait, PersonalityEngine


class ConversationalEngineDemo:
    """Demonstrates various features of the conversational engine."""
    
    def __init__(self):
        self.engine = ConversationalEngine()
        self.initialized = False
    
    async def initialize_demo(self):
        """Initialize the engine for demonstration."""
        print("🚀 Initializing MARVE Conversational Engine...")
        start_time = time.time()
        
        try:
            await self.engine.initialize()
            init_time = time.time() - start_time
            print(f"✅ Engine initialized in {init_time:.2f}s")
            self.initialized = True
        except Exception as e:
            print(f"❌ Initialization failed: {e}")
            return False
        
        return True
    
    async def basic_conversation_demo(self):
        """Demonstrate basic conversation capabilities."""
        print("\n" + "="*60)
        print("📝 BASIC CONVERSATION DEMO")
        print("="*60)
        
        if not self.initialized:
            await self.initialize_demo()
        
        # Start a session
        session_id = f"demo_basic_{int(time.time())}"
        await self.engine.start_session(session_id)
        
        # Test messages
        test_messages = [
            "Hello! How are you today?",
            "What can you help me with?",
            "Tell me something interesting about AI",
            "What are your favorite topics to discuss?"
        ]
        
        for i, message in enumerate(test_messages, 1):
            print(f"\n👤 User: {message}")
            
            start_time = time.time()
            response = await self.engine.process_message(message, session_id)
            response_time = time.time() - start_time
            
            print(f"🤖 MARVE: {response['response']}")
            print(f"⏱️  Response time: {response_time*1000:.1f}ms (reported: {response['response_time']:.1f}ms)")
            
            if 'metadata' in response:
                personality_stats = response['metadata'].get('personality_stats', {})
                if personality_stats:
                    traits = personality_stats.get('traits', {})
                    print(f"🧠 Current traits: {traits}")
        
        # Show session statistics
        session_stats = await self.engine.get_session_stats()
        print(f"\n📊 Session Stats:")
        print(f"   Turns: {session_stats['turn_count']}")
        print(f"   Average response time: {session_stats['avg_response_time']:.1f}ms")
        print(f"   Duration: {session_stats['total_duration']:.1f}s")
    
    async def rag_enhanced_demo(self):
        """Demonstrate RAG-enhanced conversation with memory."""
        print("\n" + "="*60)
        print("🧠 RAG-ENHANCED CONVERSATION DEMO")
        print("="*60)
        
        if not self.initialized:
            await self.initialize_demo()
        
        session_id = f"demo_rag_{int(time.time())}"
        await self.engine.start_session(session_id)
        
        # First, have some conversations to build memory
        setup_messages = [
            "I love machine learning and neural networks",
            "My favorite programming language is Python",
            "I'm working on a project involving natural language processing",
            "I find vector databases fascinating for AI applications"
        ]
        
        print("🔧 Building conversation memory...")
        for message in setup_messages:
            response = await self.engine.process_message_with_rag(message, session_id)
            print(f"   Stored: '{message[:50]}...'")
        
        # Now test memory recall
        recall_messages = [
            "What do you remember about my programming preferences?",
            "Tell me about our previous discussions on AI topics",
            "What was I working on in our earlier conversation?",
            "Do you recall what database technology we talked about?"
        ]
        
        print("\n🔍 Testing memory recall...")
        for message in recall_messages:
            print(f"\n👤 User: {message}")
            
            response = await self.engine.process_message_with_rag(message, session_id)
            print(f"🤖 MARVE: {response['response']}")
            
            # Show RAG statistics
            if 'metadata' in response and 'rag_stats' in response['metadata']:
                rag_stats = response['metadata']['rag_stats']
                print(f"🧠 RAG Stats: {rag_stats['memories_found']} memories, "
                      f"{rag_stats['retrieval_time']:.1f}ms retrieval, "
                      f"threshold met: {rag_stats['threshold_met']}")
        
        # Show memory system statistics
        memory_stats = await self.engine.get_memory_stats()
        print(f"\n📊 Memory System Stats: {memory_stats}")
    
    async def personality_evolution_demo(self):
        """Demonstrate personality trait evolution through feedback."""
        print("\n" + "="*60)
        print("🎭 PERSONALITY EVOLUTION DEMO")
        print("="*60)
        
        if not self.initialized:
            await self.initialize_demo()
        
        session_id = f"demo_personality_{int(time.time())}"
        await self.engine.start_session(session_id)
        
        # Show initial personality
        initial_stats = self.engine.personality_engine.get_personality_stats()
        print("🎭 Initial Personality Profile:")
        for trait, strength in initial_stats['traits'].items():
            print(f"   {trait.title()}: {strength:.2f}")
        
        # Have a conversation
        message = "Tell me a joke about programming!"
        response = await self.engine.process_message_with_rag(message, session_id)
        print(f"\n👤 User: {message}")
        print(f"🤖 MARVE: {response['response']}")
        
        # Provide feedback to increase wit
        print("\n🔄 Providing feedback to increase wit...")
        await self.engine.provide_feedback("more_witty", intensity=0.8)
        await self.engine.provide_feedback("positive", intensity=0.9)
        
        # Test the personality change
        message = "Can you tell me another joke?"
        response = await self.engine.process_message_with_rag(message, session_id)
        print(f"\n👤 User: {message}")
        print(f"🤖 MARVE: {response['response']}")
        
        # Show evolved personality
        evolved_stats = self.engine.personality_engine.get_personality_stats()
        print("\n🎭 Evolved Personality Profile:")
        for trait, strength in evolved_stats['traits'].items():
            initial_strength = initial_stats['traits'][trait]
            change = strength - initial_strength
            change_indicator = "↑" if change > 0 else "↓" if change < 0 else "→"
            print(f"   {trait.title()}: {strength:.2f} {change_indicator} ({change:+.3f})")
        
        print(f"\n📈 Feedback Score: {evolved_stats['feedback_score']:.2f}")
    
    async def performance_benchmark_demo(self):
        """Benchmark performance across different processing modes."""
        print("\n" + "="*60)
        print("⚡ PERFORMANCE BENCHMARK DEMO")
        print("="*60)
        
        if not self.initialized:
            await self.initialize_demo()
        
        session_id = f"demo_performance_{int(time.time())}"
        await self.engine.start_session(session_id)
        
        test_message = "What are the latest developments in artificial intelligence?"
        num_tests = 5
        
        # Test basic processing
        print("🔧 Testing basic processing...")
        basic_times = []
        for i in range(num_tests):
            start_time = time.time()
            response = await self.engine.process_message(test_message, session_id)
            elapsed = (time.time() - start_time) * 1000
            basic_times.append(elapsed)
            print(f"   Test {i+1}: {elapsed:.1f}ms")
        
        # Test RAG processing
        print("\n🧠 Testing RAG-enhanced processing...")
        rag_times = []
        for i in range(num_tests):
            start_time = time.time()
            response = await self.engine.process_message_with_rag(test_message, session_id)
            elapsed = (time.time() - start_time) * 1000
            rag_times.append(elapsed)
            print(f"   Test {i+1}: {elapsed:.1f}ms")
            
            if 'metadata' in response and 'rag_stats' in response['metadata']:
                rag_stats = response['metadata']['rag_stats']
                print(f"      RAG retrieval: {rag_stats['retrieval_time']:.1f}ms, "
                      f"memories: {rag_stats['memories_found']}")
        
        # Calculate statistics
        basic_avg = sum(basic_times) / len(basic_times)
        rag_avg = sum(rag_times) / len(rag_times)
        
        print(f"\n📊 Performance Summary:")
        print(f"   Basic processing: {basic_avg:.1f}ms average")
        print(f"   RAG processing: {rag_avg:.1f}ms average")
        print(f"   RAG overhead: {rag_avg - basic_avg:.1f}ms ({(rag_avg/basic_avg-1)*100:.1f}%)")
        
        # Test concurrent processing
        print("\n🔄 Testing concurrent processing...")
        concurrent_tasks = []
        start_time = time.time()
        
        for i in range(3):
            task = self.engine.process_message_with_rag(
                f"Concurrent test message {i+1}", session_id
            )
            concurrent_tasks.append(task)
        
        responses = await asyncio.gather(*concurrent_tasks)
        concurrent_time = (time.time() - start_time) * 1000
        
        print(f"   3 concurrent requests: {concurrent_time:.1f}ms total")
        print(f"   Average per request: {concurrent_time/3:.1f}ms")
        
        for i, response in enumerate(responses):
            print(f"   Response {i+1}: {len(response['response'])} chars, "
                  f"{response['response_time']:.1f}ms")
    
    async def session_management_demo(self):
        """Demonstrate multi-session support and isolation."""
        print("\n" + "="*60)
        print("👥 SESSION MANAGEMENT DEMO")
        print("="*60)
        
        if not self.initialized:
            await self.initialize_demo()
        
        # Create multiple sessions
        sessions = {
            "user_alice": "alice_session",
            "user_bob": "bob_session"  
        }
        
        # Initialize sessions with different contexts
        await self.engine.start_session(sessions["user_alice"])
        response_alice = await self.engine.process_message_with_rag(
            "Hi! I'm Alice and I love reading science fiction books.", 
            sessions["user_alice"]
        )
        print(f"👤 Alice: Hi! I'm Alice and I love reading science fiction books.")
        print(f"🤖 MARVE: {response_alice['response']}")
        
        await self.engine.start_session(sessions["user_bob"])
        response_bob = await self.engine.process_message_with_rag(
            "Hello! I'm Bob and I'm passionate about machine learning.",
            sessions["user_bob"]
        )
        print(f"\n👤 Bob: Hello! I'm Bob and I'm passionate about machine learning.")
        print(f"🤖 MARVE: {response_bob['response']}")
        
        # Test session isolation
        print("\n🔒 Testing session isolation...")
        
        # Alice asks about her interests
        await self.engine.start_session(sessions["user_alice"])
        response_alice = await self.engine.process_message_with_rag(
            "What do you remember about my interests?",
            sessions["user_alice"]
        )
        print(f"\n👤 Alice: What do you remember about my interests?")
        print(f"🤖 MARVE: {response_alice['response']}")
        
        # Bob asks about his interests
        await self.engine.start_session(sessions["user_bob"])
        response_bob = await self.engine.process_message_with_rag(
            "What do you remember about my interests?",
            sessions["user_bob"]
        )
        print(f"\n👤 Bob: What do you remember about my interests?")
        print(f"🤖 MARVE: {response_bob['response']}")
        
        # Show session statistics for both
        await self.engine.start_session(sessions["user_alice"])
        alice_stats = await self.engine.get_session_stats()
        
        await self.engine.start_session(sessions["user_bob"])
        bob_stats = await self.engine.get_session_stats()
        
        print(f"\n📊 Session Statistics:")
        print(f"   Alice: {alice_stats['turn_count']} turns, "
              f"{alice_stats['avg_response_time']:.1f}ms avg")
        print(f"   Bob: {bob_stats['turn_count']} turns, "
              f"{bob_stats['avg_response_time']:.1f}ms avg")
    
    async def cleanup_demo(self):
        """Clean up demo resources."""
        if self.initialized:
            print("\n🧹 Cleaning up resources...")
            await self.engine.cleanup()
            print("✅ Cleanup complete")


async def run_all_demos():
    """Run all demonstration examples."""
    demo = ConversationalEngineDemo()
    
    try:
        # Run each demo
        await demo.basic_conversation_demo()
        await demo.rag_enhanced_demo()
        await demo.personality_evolution_demo()
        await demo.performance_benchmark_demo()
        await demo.session_management_demo()
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Demo interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Demo failed with error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await demo.cleanup_demo()


if __name__ == "__main__":
    print("🎭 MARVE Conversational Engine - Interactive Demonstration")
    print("=" * 70)
    print("This demo showcases the key features of the conversational engine:")
    print("• Dynamic personality traits and evolution")
    print("• RAG-enhanced memory and context awareness")  
    print("• Session management and user isolation")
    print("• Performance benchmarking and monitoring")
    print()
    
    # Check if we can run the demo
    try:
        asyncio.run(run_all_demos())
    except ImportError as e:
        print(f"❌ Cannot run demo - missing dependencies: {e}")
        print("Make sure you have installed all requirements:")
        print("pip install -r requirements.txt")
    except Exception as e:
        print(f"❌ Demo failed: {e}")
        import traceback
        traceback.print_exc()