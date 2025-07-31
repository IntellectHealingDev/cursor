#!/usr/bin/env python3
"""
Phase 10.2.3 Real-Time Monitoring Integration Demo

This script demonstrates the enhanced real-time monitoring features implemented
in Phase 10.2.3, including:

1. Enhanced WebSocket Integration
2. Real-Time Metrics
3. Dashboard Controls

Features demonstrated:
- WebSocket connection management with heartbeat and cleanup
- Real-time metrics broadcasting with enhanced data
- Dashboard control commands via WebSocket
- Connection statistics and monitoring
- Real-time status indicators and controls
"""

import asyncio
import json
import time
from datetime import datetime
from typing import Dict, Any
import websockets
from loguru import logger

from src.models.dashboard import DashboardConfig, DashboardMetrics, ProjectSummary, TaskSummary
from src.web.dashboard_server import DashboardServer, WebSocketConnectionManager


class Phase1023Demo:
    """Demonstration class for Phase 10.2.3 features"""
    
    def __init__(self):
        self.config = DashboardConfig(
            refresh_interval=10,
            enable_real_time_updates=True,
            max_tasks_display=20,
            max_alerts_display=10,
            max_interventions_display=5
        )
        self.server = None
        self.websocket_manager = WebSocketConnectionManager()
        
    async def setup_demo_environment(self):
        """Setup the demo environment with sample data"""
        logger.info("Setting up Phase 10.2.3 demo environment...")
        
        # Create dashboard server
        self.server = DashboardServer("demo_project", self.config)
        
        # Connect WebSocket manager to workflow
        self.server.dashboard_workflow.set_websocket_manager(self.websocket_manager)
        
        # Start the server
        await self.server.start()
        
        logger.info("Demo environment setup complete")
    
    async def demo_websocket_integration(self):
        """Demonstrate enhanced WebSocket integration"""
        logger.info("=== Demo 1: Enhanced WebSocket Integration ===")
        
        # Create multiple test connections
        test_sessions = []
        for i in range(3):
            session_id = f"test_session_{i}"
            test_sessions.append(session_id)
            
            # Simulate WebSocket connection
            await self.websocket_manager.connect(
                session_id, 
                None,  # Mock WebSocket object
                {"user_agent": f"Demo Client {i}", "ip_address": f"192.168.1.{i+1}"}
            )
            
            logger.info(f"Created test connection: {session_id}")
        
        # Get connection statistics
        stats = await self.websocket_manager.get_connection_stats()
        logger.info(f"Connection stats: {json.dumps(stats, indent=2, default=str)}")
        
        # Demonstrate heartbeat updates
        for session_id in test_sessions:
            await self.websocket_manager.update_heartbeat(session_id)
            logger.info(f"Updated heartbeat for {session_id}")
        
        # Demonstrate personal message sending
        for session_id in test_sessions:
            message = {
                "type": "demo_message",
                "content": f"Hello from demo to {session_id}",
                "timestamp": datetime.utcnow().isoformat()
            }
            # Note: In real implementation, this would send to actual WebSocket
            logger.info(f"Would send personal message to {session_id}: {message}")
        
        # Demonstrate broadcasting
        broadcast_message = {
            "type": "demo_broadcast",
            "content": "Hello to all connected clients",
            "timestamp": datetime.utcnow().isoformat()
        }
        await self.websocket_manager.broadcast(broadcast_message)
        logger.info(f"Broadcasted message to {stats['total_connections']} connections")
        
        # Clean up test connections
        for session_id in test_sessions:
            await self.websocket_manager.disconnect(session_id)
            logger.info(f"Disconnected {session_id}")
    
    async def demo_realtime_metrics(self):
        """Demonstrate real-time metrics functionality"""
        logger.info("=== Demo 2: Real-Time Metrics ===")
        
        # Create sample metrics
        sample_metrics = DashboardMetrics(
            project_summary=ProjectSummary(
                project_id="demo_project",
                project_name="Demo Project",
                description="Phase 10.2.3 Demo",
                status="active",
                total_tasks=10,
                completed_tasks=6,
                in_progress_tasks=3,
                failed_tasks=1,
                overall_progress=65.0,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            ),
            task_summaries=[
                TaskSummary(
                    task_id=f"task_{i}",
                    description=f"Sample task {i}",
                    status="completed" if i < 6 else "in_progress" if i < 9 else "failed",
                    progress=100 if i < 6 else 50 if i < 9 else 0,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                for i in range(10)
            ]
        )
        
        # Get real-time metrics
        realtime_metrics = await self.server.dashboard_workflow.get_realtime_metrics()
        logger.info(f"Real-time metrics: {json.dumps(realtime_metrics, indent=2, default=str)}")
        
        # Demonstrate metrics caching
        logger.info("Demonstrating metrics caching...")
        start_time = time.time()
        
        # First call (cache miss)
        metrics1 = await self.server.dashboard_workflow.get_metrics()
        cache_miss_time = time.time() - start_time
        
        # Second call (cache hit)
        start_time = time.time()
        metrics2 = await self.server.dashboard_workflow.get_metrics()
        cache_hit_time = time.time() - start_time
        
        logger.info(f"Cache miss time: {cache_miss_time:.4f}s")
        logger.info(f"Cache hit time: {cache_hit_time:.4f}s")
        logger.info(f"Cache performance improvement: {((cache_miss_time - cache_hit_time) / cache_miss_time * 100):.1f}%")
    
    async def demo_dashboard_controls(self):
        """Demonstrate dashboard control functionality"""
        logger.info("=== Demo 3: Dashboard Controls ===")
        
        # Test different control types
        control_tests = [
            {
                "type": "refresh_metrics",
                "data": {},
                "description": "Force refresh metrics"
            },
            {
                "type": "update_config",
                "data": {"config_updates": {"refresh_interval": 15}},
                "description": "Update refresh interval"
            },
            {
                "type": "clear_cache",
                "data": {},
                "description": "Clear metrics cache"
            },
            {
                "type": "export_data",
                "data": {"format": "json"},
                "description": "Export data as JSON"
            }
        ]
        
        for test in control_tests:
            logger.info(f"Testing control: {test['description']}")
            
            # Simulate dashboard control message
            control_message = {
                "type": "dashboard_control",
                "control_type": test["type"],
                "control_data": test["data"]
            }
            
            # Process the control
            success = await self.server._handle_dashboard_control(
                test["type"], 
                test["data"], 
                "demo_session"
            )
            
            logger.info(f"Control '{test['type']}' result: {'SUCCESS' if success else 'FAILED'}")
    
    async def demo_connection_management(self):
        """Demonstrate connection management features"""
        logger.info("=== Demo 4: Connection Management ===")
        
        # Create some test connections
        test_connections = []
        for i in range(5):
            session_id = f"demo_conn_{i}"
            test_connections.append(session_id)
            
            await self.websocket_manager.connect(
                session_id,
                None,  # Mock WebSocket
                {"demo": True, "connection_id": i}
            )
        
        # Get initial stats
        initial_stats = await self.websocket_manager.get_connection_stats()
        logger.info(f"Initial connections: {initial_stats['total_connections']}")
        
        # Simulate some connections becoming stale
        logger.info("Simulating stale connections...")
        # In a real scenario, some connections would stop sending heartbeats
        
        # Clean up stale connections
        await self.websocket_manager.cleanup_stale_connections()
        
        # Get final stats
        final_stats = await self.websocket_manager.get_connection_stats()
        logger.info(f"Final connections: {final_stats['total_connections']}")
        
        # Clean up all test connections
        for session_id in test_connections:
            await self.websocket_manager.disconnect(session_id)
    
    async def demo_error_handling(self):
        """Demonstrate error handling in WebSocket operations"""
        logger.info("=== Demo 5: Error Handling ===")
        
        # Test invalid session handling
        logger.info("Testing invalid session handling...")
        result = await self.websocket_manager.send_personal_message("invalid_session", {"test": "message"})
        logger.info(f"Invalid session message result: {result}")
        
        # Test connection limits
        logger.info("Testing connection limits...")
        max_connections = self.websocket_manager.max_connections
        
        # Try to exceed connection limit
        for i in range(max_connections + 2):
            session_id = f"limit_test_{i}"
            success = await self.websocket_manager.connect(
                session_id,
                None,  # Mock WebSocket
                {"test": "limit"}
            )
            if not success:
                logger.info(f"Connection limit reached at {i} connections")
                break
        
        # Clean up test connections
        stats = await self.websocket_manager.get_connection_stats()
        for session_id in stats["connection_details"].keys():
            if session_id.startswith("limit_test_"):
                await self.websocket_manager.disconnect(session_id)
    
    async def run_demo(self):
        """Run the complete Phase 10.2.3 demo"""
        try:
            logger.info("Starting Phase 10.2.3 Real-Time Monitoring Integration Demo")
            logger.info("=" * 60)
            
            # Setup environment
            await self.setup_demo_environment()
            
            # Run individual demos
            await self.demo_websocket_integration()
            await asyncio.sleep(1)
            
            await self.demo_realtime_metrics()
            await asyncio.sleep(1)
            
            await self.demo_dashboard_controls()
            await asyncio.sleep(1)
            
            await self.demo_connection_management()
            await asyncio.sleep(1)
            
            await self.demo_error_handling()
            
            logger.info("=" * 60)
            logger.info("Phase 10.2.3 demo completed successfully!")
            
        except Exception as e:
            logger.error(f"Demo failed: {e}")
            raise
        finally:
            # Cleanup
            if self.server:
                await self.server.stop()


async def main():
    """Main demo function"""
    demo = Phase1023Demo()
    await demo.run_demo()


if __name__ == "__main__":
    # Configure logging
    logger.remove()
    logger.add(
        lambda msg: print(msg, end=""),
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    
    # Run the demo
    asyncio.run(main()) 