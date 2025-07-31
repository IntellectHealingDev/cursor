#!/usr/bin/env python3
"""
Tests for Phase 10.2.3 Real-Time Monitoring Integration

This module contains comprehensive tests for the enhanced real-time monitoring
features implemented in Phase 10.2.3.
"""

import pytest
import asyncio
import json
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, Any

from src.models.dashboard import DashboardConfig, DashboardMetrics, ProjectSummary, TaskSummary
from src.web.dashboard_server import DashboardServer, WebSocketConnectionManager
from src.workflows.dashboard_workflow import DashboardWorkflow


class TestWebSocketConnectionManager:
    """Test the enhanced WebSocket connection manager"""
    
    @pytest.fixture
    def manager(self):
        """Create a WebSocket connection manager for testing"""
        return WebSocketConnectionManager()
    
    @pytest.fixture
    def mock_websocket(self):
        """Create a mock WebSocket for testing"""
        websocket = Mock()
        websocket.send_text = AsyncMock()
        websocket.close = AsyncMock()
        return websocket
    
    @pytest.mark.asyncio
    async def test_connect_success(self, manager, mock_websocket):
        """Test successful WebSocket connection"""
        session_id = "test_session"
        metadata = {"user_agent": "test", "ip_address": "127.0.0.1"}
        
        # Mock websocket.accept
        mock_websocket.accept = AsyncMock()
        
        result = await manager.connect(session_id, mock_websocket, metadata)
        
        assert result is True
        assert session_id in manager.active_connections
        assert session_id in manager.connection_metadata
        assert manager.connection_metadata[session_id]["metadata"] == metadata
        mock_websocket.accept.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_connect_max_connections(self, manager, mock_websocket):
        """Test connection limit enforcement"""
        # Fill up connections to the limit
        for i in range(manager.max_connections):
            session_id = f"session_{i}"
            mock_ws = Mock()
            mock_ws.accept = AsyncMock()
            await manager.connect(session_id, mock_ws)
        
        # Try to connect one more
        mock_websocket.close = AsyncMock()
        result = await manager.connect("extra_session", mock_websocket)
        
        assert result is False
        mock_websocket.close.assert_called_once_with(code=1008, reason="Maximum connections reached")
    
    @pytest.mark.asyncio
    async def test_disconnect(self, manager, mock_websocket):
        """Test WebSocket disconnection"""
        session_id = "test_session"
        mock_websocket.accept = AsyncMock()
        
        # Connect first
        await manager.connect(session_id, mock_websocket)
        assert session_id in manager.active_connections
        
        # Disconnect
        await manager.disconnect(session_id)
        
        assert session_id not in manager.active_connections
        assert session_id not in manager.connection_metadata
        mock_websocket.close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_send_personal_message(self, manager, mock_websocket):
        """Test sending personal message"""
        session_id = "test_session"
        mock_websocket.accept = AsyncMock()
        
        # Connect
        await manager.connect(session_id, mock_websocket)
        
        # Send message
        message = {"type": "test", "data": "hello"}
        result = await manager.send_personal_message(session_id, message)
        
        assert result is True
        mock_websocket.send_text.assert_called_once_with(json.dumps(message))
        
        # Check message count
        assert manager.connection_metadata[session_id]["message_count"] == 1
    
    @pytest.mark.asyncio
    async def test_send_personal_message_invalid_session(self, manager):
        """Test sending message to invalid session"""
        message = {"type": "test", "data": "hello"}
        result = await manager.send_personal_message("invalid_session", message)
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_broadcast(self, manager):
        """Test broadcasting messages"""
        # Create multiple connections
        connections = []
        for i in range(3):
            session_id = f"session_{i}"
            mock_ws = Mock()
            mock_ws.accept = AsyncMock()
            mock_ws.send_text = AsyncMock()
            connections.append((session_id, mock_ws))
            await manager.connect(session_id, mock_ws)
        
        # Broadcast message
        message = {"type": "broadcast", "data": "hello all"}
        await manager.broadcast(message)
        
        # Check all connections received the message
        for session_id, mock_ws in connections:
            mock_ws.send_text.assert_called_once_with(json.dumps(message))
    
    @pytest.mark.asyncio
    async def test_broadcast_with_exclude(self, manager):
        """Test broadcasting with excluded session"""
        # Create connections
        connections = []
        for i in range(3):
            session_id = f"session_{i}"
            mock_ws = Mock()
            mock_ws.accept = AsyncMock()
            mock_ws.send_text = AsyncMock()
            connections.append((session_id, mock_ws))
            await manager.connect(session_id, mock_ws)
        
        # Broadcast with exclude
        message = {"type": "broadcast", "data": "hello"}
        exclude_session = "session_1"
        await manager.broadcast(message, exclude_session=exclude_session)
        
        # Check excluded session didn't receive message
        for session_id, mock_ws in connections:
            if session_id == exclude_session:
                mock_ws.send_text.assert_not_called()
            else:
                mock_ws.send_text.assert_called_once_with(json.dumps(message))
    
    @pytest.mark.asyncio
    async def test_get_connection_stats(self, manager):
        """Test getting connection statistics"""
        # Create some connections
        for i in range(2):
            session_id = f"session_{i}"
            mock_ws = Mock()
            mock_ws.accept = AsyncMock()
            await manager.connect(session_id, mock_ws)
        
        stats = await manager.get_connection_stats()
        
        assert stats["total_connections"] == 2
        assert stats["max_connections"] == manager.max_connections
        assert len(stats["connection_details"]) == 2
        
        # Check connection details
        for session_id in ["session_0", "session_1"]:
            assert session_id in stats["connection_details"]
            detail = stats["connection_details"][session_id]
            assert "connected_at" in detail
            assert "last_heartbeat" in detail
            assert "message_count" in detail
            assert "uptime_seconds" in detail
    
    @pytest.mark.asyncio
    async def test_update_heartbeat(self, manager, mock_websocket):
        """Test heartbeat updates"""
        session_id = "test_session"
        mock_websocket.accept = AsyncMock()
        
        # Connect
        await manager.connect(session_id, mock_websocket)
        
        # Get initial heartbeat time
        initial_heartbeat = manager.connection_metadata[session_id]["last_heartbeat"]
        
        # Wait a bit
        await asyncio.sleep(0.1)
        
        # Update heartbeat
        await manager.update_heartbeat(session_id)
        
        # Check heartbeat was updated
        updated_heartbeat = manager.connection_metadata[session_id]["last_heartbeat"]
        assert updated_heartbeat > initial_heartbeat
    
    @pytest.mark.asyncio
    async def test_cleanup_stale_connections(self, manager):
        """Test cleanup of stale connections"""
        # Create connections
        for i in range(3):
            session_id = f"session_{i}"
            mock_ws = Mock()
            mock_ws.accept = AsyncMock()
            mock_ws.close = AsyncMock()
            await manager.connect(session_id, mock_ws)
        
        # Make some connections stale by not updating heartbeats
        # and manually setting old heartbeat times
        stale_time = datetime.utcnow() - timedelta(seconds=manager.heartbeat_interval * 3)
        manager.connection_metadata["session_1"]["last_heartbeat"] = stale_time
        manager.connection_metadata["session_2"]["last_heartbeat"] = stale_time
        
        # Cleanup stale connections
        await manager.cleanup_stale_connections()
        
        # Check stale connections were removed
        assert "session_0" in manager.active_connections  # Should remain
        assert "session_1" not in manager.active_connections  # Should be removed
        assert "session_2" not in manager.active_connections  # Should be removed


class TestDashboardWorkflowRealtime:
    """Test real-time features in dashboard workflow"""
    
    @pytest.fixture
    def config(self):
        """Create dashboard config for testing"""
        return DashboardConfig(
            refresh_interval=10,
            enable_real_time_updates=True
        )
    
    @pytest.fixture
    def workflow(self, config):
        """Create dashboard workflow for testing"""
        return DashboardWorkflow("test_project", config)
    
    @pytest.fixture
    def websocket_manager(self):
        """Create WebSocket manager for testing"""
        return WebSocketConnectionManager()
    
    @pytest.mark.asyncio
    async def test_set_websocket_manager(self, workflow, websocket_manager):
        """Test setting WebSocket manager"""
        workflow.set_websocket_manager(websocket_manager)
        assert workflow.websocket_manager == websocket_manager
    
    @pytest.mark.asyncio
    async def test_get_realtime_metrics(self, workflow, websocket_manager):
        """Test getting real-time metrics"""
        workflow.set_websocket_manager(websocket_manager)
        
        # Mock dashboard agent state
        workflow.dashboard_agent = Mock()
        workflow.dashboard_agent.state = Mock()
        workflow.dashboard_agent.state.metrics = Mock()
        workflow.dashboard_agent.state.metrics.model_dump.return_value = {
            "project_summary": {"project_id": "test"}
        }
        
        # Mock get_metrics
        workflow.get_metrics = AsyncMock(return_value=Mock())
        workflow.get_metrics.return_value.model_dump.return_value = {
            "project_summary": {"project_id": "test"}
        }
        
        realtime_metrics = await workflow.get_realtime_metrics()
        
        assert "realtime" in realtime_metrics
        realtime_data = realtime_metrics["realtime"]
        assert "timestamp" in realtime_data
        assert "last_update" in realtime_data
        assert "update_frequency" in realtime_data
        assert "cache_status" in realtime_data
        assert "websocket_connections" in realtime_data
        assert "system_status" in realtime_data
    
    @pytest.mark.asyncio
    async def test_metrics_caching(self, workflow):
        """Test metrics caching functionality"""
        # Mock dashboard agent
        workflow.dashboard_agent = Mock()
        workflow.dashboard_agent.state = Mock()
        workflow.dashboard_agent.state.metrics = Mock()
        workflow.dashboard_agent.state.metrics.model_dump.return_value = {
            "project_summary": {"project_id": "test"}
        }
        
        # First call should populate cache
        metrics1 = await workflow.get_metrics()
        assert workflow.metrics_cache is not None
        
        # Second call should use cache
        metrics2 = await workflow.get_metrics()
        assert metrics1 == metrics2
    
    @pytest.mark.asyncio
    async def test_broadcast_metrics_update(self, workflow, websocket_manager):
        """Test broadcasting metrics updates"""
        workflow.set_websocket_manager(websocket_manager)
        
        # Mock dashboard agent
        workflow.dashboard_agent = Mock()
        workflow.dashboard_agent.state = Mock()
        workflow.dashboard_agent.state.metrics = Mock()
        workflow.dashboard_agent.state.metrics.model_dump.return_value = {
            "project_summary": {"project_id": "test"}
        }
        
        # Mock websocket manager broadcast
        websocket_manager.broadcast = AsyncMock()
        websocket_manager.get_connection_stats = AsyncMock(return_value={
            "total_connections": 2
        })
        
        await workflow._broadcast_metrics_update()
        
        # Check broadcast was called
        websocket_manager.broadcast.assert_called_once()
        call_args = websocket_manager.broadcast.call_args[0][0]
        assert call_args["type"] == "metrics_update"
        assert "metrics" in call_args
        assert "realtime" in call_args


class TestDashboardServerRealtime:
    """Test real-time features in dashboard server"""
    
    @pytest.fixture
    def config(self):
        """Create dashboard config for testing"""
        return DashboardConfig(
            refresh_interval=10,
            enable_real_time_updates=True
        )
    
    @pytest.fixture
    def server(self, config):
        """Create dashboard server for testing"""
        return DashboardServer("test_project", config)
    
    @pytest.mark.asyncio
    async def test_websocket_manager_initialization(self, server):
        """Test WebSocket manager is properly initialized"""
        assert server.websocket_manager is not None
        assert isinstance(server.websocket_manager, WebSocketConnectionManager)
    
    @pytest.mark.asyncio
    async def test_handle_dashboard_control(self, server):
        """Test dashboard control handling"""
        # Test refresh metrics
        success = await server._handle_dashboard_control(
            "refresh_metrics", {}, "test_session"
        )
        assert success is True
        
        # Test update config
        success = await server._handle_dashboard_control(
            "update_config", 
            {"config_updates": {"refresh_interval": 15}}, 
            "test_session"
        )
        assert success is True
        assert server.config.refresh_interval == 15
        
        # Test clear cache
        success = await server._handle_dashboard_control(
            "clear_cache", {}, "test_session"
        )
        assert success is True
        
        # Test export data
        success = await server._handle_dashboard_control(
            "export_data", {"format": "json"}, "test_session"
        )
        assert success is True
        
        # Test unknown control type
        success = await server._handle_dashboard_control(
            "unknown_control", {}, "test_session"
        )
        assert success is False
    
    @pytest.mark.asyncio
    async def test_cleanup_stale_connections_loop(self, server):
        """Test stale connection cleanup loop"""
        # Mock the cleanup method
        server.websocket_manager.cleanup_stale_connections = AsyncMock()
        
        # Start the cleanup task
        task = asyncio.create_task(server._cleanup_stale_connections_loop())
        
        # Wait a bit for the loop to run
        await asyncio.sleep(0.1)
        
        # Cancel the task
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        
        # Check cleanup was called
        server.websocket_manager.cleanup_stale_connections.assert_called()
    
    @pytest.mark.asyncio
    async def test_websocket_message_handling(self, server):
        """Test WebSocket message handling"""
        # Mock WebSocket
        mock_websocket = Mock()
        mock_websocket.headers = {"user-agent": "test"}
        mock_websocket.client = Mock()
        mock_websocket.client.host = "127.0.0.1"
        
        # Mock workflow methods
        server.dashboard_workflow.get_metrics = AsyncMock(return_value=Mock())
        server.dashboard_workflow.get_metrics.return_value.model_dump.return_value = {
            "project_summary": {"project_id": "test"}
        }
        
        # Mock WebSocket manager methods
        server.websocket_manager.connect = AsyncMock(return_value=True)
        server.websocket_manager.send_personal_message = AsyncMock()
        server.websocket_manager.disconnect = AsyncMock()
        
        # Test connection handling
        session_id = "test_session"
        await server._handle_websocket_connection(mock_websocket, session_id)
        
        # Check connection was established
        server.websocket_manager.connect.assert_called_once()
        server.websocket_manager.send_personal_message.assert_called()


class TestRealtimeIntegration:
    """Integration tests for real-time features"""
    
    @pytest.mark.asyncio
    async def test_full_realtime_workflow(self):
        """Test complete real-time workflow"""
        # Setup
        config = DashboardConfig(
            refresh_interval=5,
            enable_real_time_updates=True
        )
        
        server = DashboardServer("integration_test", config)
        websocket_manager = server.websocket_manager
        
        # Mock dashboard workflow
        server.dashboard_workflow.dashboard_agent = Mock()
        server.dashboard_workflow.dashboard_agent.state = Mock()
        server.dashboard_workflow.dashboard_agent.state.metrics = Mock()
        server.dashboard_workflow.dashboard_agent.state.metrics.model_dump.return_value = {
            "project_summary": {"project_id": "integration_test"}
        }
        
        # Mock workflow methods
        server.dashboard_workflow.get_metrics = AsyncMock(return_value=Mock())
        server.dashboard_workflow.get_metrics.return_value.model_dump.return_value = {
            "project_summary": {"project_id": "integration_test"}
        }
        
        # Start server
        await server.start()
        
        # Create test connections
        test_connections = []
        for i in range(3):
            session_id = f"integration_session_{i}"
            mock_ws = Mock()
            mock_ws.accept = AsyncMock()
            mock_ws.send_text = AsyncMock()
            mock_ws.close = AsyncMock()
            test_connections.append((session_id, mock_ws))
            
            await websocket_manager.connect(session_id, mock_ws)
        
        # Test metrics broadcasting
        await server.dashboard_workflow._broadcast_metrics_update()
        
        # Check all connections received the broadcast
        for session_id, mock_ws in test_connections:
            mock_ws.send_text.assert_called()
        
        # Test dashboard controls
        control_success = await server._handle_dashboard_control(
            "refresh_metrics", {}, "integration_session_0"
        )
        assert control_success is True
        
        # Test real-time metrics
        realtime_metrics = await server.dashboard_workflow.get_realtime_metrics()
        assert "realtime" in realtime_metrics
        
        # Cleanup
        for session_id, mock_ws in test_connections:
            await websocket_manager.disconnect(session_id)
        
        await server.stop()


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 