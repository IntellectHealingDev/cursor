"""
Tests for Phase 6.2: Project Dashboard Implementation.

This module contains comprehensive tests for the project dashboard
including models, agents, workflows, and web server components.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any
import json
from unittest.mock import Mock, AsyncMock, patch

from src.models.dashboard import (
    DashboardMetrics, ProjectSummary, TaskSummary, PerformanceSummary,
    ResourceSummary, AlertSummary, Intervention, DashboardConfig,
    DashboardFilter, DashboardState, InterventionType, InterventionStatus
)
from src.models.task import TaskStatus
from src.models.monitoring import Alert, AlertSeverity
from src.agents.dashboard_agent import DashboardAgent
from src.workflows.dashboard_workflow import DashboardWorkflow, DashboardSession
from src.web.dashboard_server import DashboardServer


class TestDashboardModels:
    """Test dashboard data models."""
    
    def test_project_summary_creation(self):
        """Test ProjectSummary model creation."""
        project = ProjectSummary(
            project_id="test-project",
            project_name="Test Project",
            description="A test project",
            status="active",
            total_tasks=10,
            completed_tasks=5,
            overall_progress=50.0,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        assert project.project_id == "test-project"
        assert project.project_name == "Test Project"
        assert project.total_tasks == 10
        assert project.completed_tasks == 5
        assert project.overall_progress == 50.0
        assert project.status == "active"
    
    def test_task_summary_creation(self):
        """Test TaskSummary model creation."""
        task = TaskSummary(
            task_id="task-1",
            description="Test task",
            status=TaskStatus.IN_PROGRESS,
            progress=75.0,
            assigned_agent="agent-1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            retry_count=2,
            error_count=1
        )
        
        assert task.task_id == "task-1"
        assert task.description == "Test task"
        assert task.status == TaskStatus.IN_PROGRESS
        assert task.progress == 75.0
        assert task.assigned_agent == "agent-1"
        assert task.retry_count == 2
        assert task.error_count == 1
    
    def test_intervention_creation(self):
        """Test Intervention model creation."""
        intervention = Intervention(
            id="intervention-1",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Change Task Priority",
            description="Change priority of task-1 to high",
            status=InterventionStatus.PENDING,
            requested_by="user-1",
            requested_at=datetime.utcnow(),
            target_component="task",
            target_id="task-1",
            parameters={"task_id": "task-1", "priority": "high"},
            priority="high"
        )
        
        assert intervention.id == "intervention-1"
        assert intervention.type == InterventionType.TASK_PRIORITY_CHANGE
        assert intervention.title == "Change Task Priority"
        assert intervention.status == InterventionStatus.PENDING
        assert intervention.priority == "high"
        assert intervention.parameters["task_id"] == "task-1"
    
    def test_dashboard_config_creation(self):
        """Test DashboardConfig model creation."""
        config = DashboardConfig(
            refresh_interval=30,
            max_tasks_display=50,
            max_alerts_display=20,
            max_interventions_display=10,
            enable_real_time_updates=True,
            enable_export=True,
            enable_interventions=True,
            theme="light",
            language="en"
        )
        
        assert config.refresh_interval == 30
        assert config.max_tasks_display == 50
        assert config.enable_real_time_updates is True
        assert config.theme == "light"
    
    def test_dashboard_filter_creation(self):
        """Test DashboardFilter model creation."""
        filters = DashboardFilter(
            status_filter=[TaskStatus.IN_PROGRESS, TaskStatus.COMPLETED],
            agent_filter=["agent-1", "agent-2"],
            severity_filter=["critical", "error"],
            search_query="test"
        )
        
        assert len(filters.status_filter) == 2
        assert TaskStatus.IN_PROGRESS in filters.status_filter
        assert len(filters.agent_filter) == 2
        assert filters.search_query == "test"


class TestDashboardAgent:
    """Test DashboardAgent functionality."""
    
    @pytest.fixture
    def dashboard_config(self):
        """Create a test dashboard configuration."""
        return DashboardConfig(
            refresh_interval=30,
            max_tasks_display=10,
            max_alerts_display=5,
            max_interventions_display=5
        )
    
    @pytest.fixture
    def dashboard_agent(self, dashboard_config):
        """Create a test dashboard agent."""
        return DashboardAgent("test-project", dashboard_config)
    
    @pytest.mark.asyncio
    async def test_dashboard_agent_initialization(self, dashboard_agent):
        """Test dashboard agent initialization."""
        assert dashboard_agent.project_id == "test-project"
        assert dashboard_agent.config.max_tasks_display == 10
        assert len(dashboard_agent.data_sources) == 5
        assert "progress_tracker" in dashboard_agent.data_sources
    
    @pytest.mark.asyncio
    async def test_dashboard_agent_initialize(self, dashboard_agent):
        """Test dashboard agent initialization with mocked dependencies."""
        with patch('src.workflows.progress_tracker.ProgressTracker') as mock_progress_tracker, \
             patch('src.workflows.monitoring_workflow.MonitoringWorkflow') as mock_monitoring_workflow:
            
            mock_progress_tracker.return_value = Mock()
            mock_monitoring_workflow.return_value = Mock()
            
            success = await dashboard_agent.initialize()
            assert success is True
            assert dashboard_agent.progress_tracker is not None
            assert dashboard_agent.monitoring_workflow is not None
    
    @pytest.mark.asyncio
    async def test_refresh_metrics(self, dashboard_agent):
        """Test metrics refresh functionality."""
        with patch.object(dashboard_agent, '_update_project_summary') as mock_update_project, \
             patch.object(dashboard_agent, '_update_task_summaries') as mock_update_tasks, \
             patch.object(dashboard_agent, '_update_performance_summaries') as mock_update_perf, \
             patch.object(dashboard_agent, '_update_resource_summaries') as mock_update_resources, \
             patch.object(dashboard_agent, '_update_alert_summary') as mock_update_alerts, \
             patch.object(dashboard_agent, '_update_interventions') as mock_update_interventions, \
             patch.object(dashboard_agent, '_update_system_health') as mock_update_health:
            
            # Mock all update methods
            mock_update_project.return_value = None
            mock_update_tasks.return_value = None
            mock_update_perf.return_value = None
            mock_update_resources.return_value = None
            mock_update_alerts.return_value = None
            mock_update_interventions.return_value = None
            mock_update_health.return_value = None
            
            metrics = await dashboard_agent.refresh_metrics()
            
            assert isinstance(metrics, DashboardMetrics)
            assert metrics.project_summary.project_id == "test-project"
            
            # Verify all update methods were called
            mock_update_project.assert_called_once()
            mock_update_tasks.assert_called_once()
            mock_update_perf.assert_called_once()
            mock_update_resources.assert_called_once()
            mock_update_alerts.assert_called_once()
            mock_update_interventions.assert_called_once()
            mock_update_health.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_filtered_metrics(self, dashboard_agent):
        """Test filtered metrics retrieval."""
        # Create test task summaries
        task1 = TaskSummary(
            task_id="task-1",
            description="Test task 1",
            status=TaskStatus.IN_PROGRESS,
            progress=50.0,
            assigned_agent="agent-1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        task2 = TaskSummary(
            task_id="task-2",
            description="Test task 2",
            status=TaskStatus.COMPLETED,
            progress=100.0,
            assigned_agent="agent-2",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        dashboard_agent.state.metrics.task_summaries = [task1, task2]
        
        # Test status filter
        filters = DashboardFilter(status_filter=[TaskStatus.IN_PROGRESS])
        filtered_metrics = await dashboard_agent.get_filtered_metrics(filters)
        
        assert len(filtered_metrics.task_summaries) == 1
        assert filtered_metrics.task_summaries[0].task_id == "task-1"
        
        # Test agent filter
        filters = DashboardFilter(agent_filter=["agent-2"])
        filtered_metrics = await dashboard_agent.get_filtered_metrics(filters)
        
        assert len(filtered_metrics.task_summaries) == 1
        assert filtered_metrics.task_summaries[0].task_id == "task-2"
        
        # Test search filter
        filters = DashboardFilter(search_query="task 1")
        filtered_metrics = await dashboard_agent.get_filtered_metrics(filters)
        
        assert len(filtered_metrics.task_summaries) == 1
        assert filtered_metrics.task_summaries[0].task_id == "task-1"
    
    @pytest.mark.asyncio
    async def test_export_metrics(self, dashboard_agent):
        """Test metrics export functionality."""
        # Create test metrics
        project_summary = ProjectSummary(
            project_id="test-project",
            project_name="Test Project",
            description="Test project",
            status="active",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        dashboard_agent.state.metrics.project_summary = project_summary
        
        # Test JSON export
        json_export = await dashboard_agent.export_metrics("json")
        assert isinstance(json_export, str)
        
        # Parse JSON to verify structure
        data = json.loads(json_export)
        assert "project_summary" in data
        assert data["project_summary"]["project_id"] == "test-project"
        
        # Test unsupported format
        with pytest.raises(ValueError):
            await dashboard_agent.export_metrics("csv")


class TestDashboardWorkflow:
    """Test DashboardWorkflow functionality."""
    
    @pytest.fixture
    def dashboard_config(self):
        """Create a test dashboard configuration."""
        return DashboardConfig(
            refresh_interval=30,
            max_tasks_display=10,
            max_alerts_display=5,
            max_interventions_display=5
        )
    
    @pytest.fixture
    def dashboard_workflow(self, dashboard_config):
        """Create a test dashboard workflow."""
        return DashboardWorkflow("test-project", dashboard_config)
    
    @pytest.mark.asyncio
    async def test_dashboard_workflow_initialization(self, dashboard_workflow):
        """Test dashboard workflow initialization."""
        assert dashboard_workflow.project_id == "test-project"
        assert dashboard_workflow.config.max_tasks_display == 10
        assert dashboard_workflow.is_running is False
        assert len(dashboard_workflow.sessions) == 0
        assert len(dashboard_workflow.pending_interventions) == 0
    
    @pytest.mark.asyncio
    async def test_create_session(self, dashboard_workflow):
        """Test session creation."""
        session_id = await dashboard_workflow.create_session("test-user")
        
        assert session_id is not None
        assert session_id in dashboard_workflow.sessions
        assert session_id in dashboard_workflow.active_sessions
        
        session = dashboard_workflow.sessions[session_id]
        assert session.user_id == "test-user"
        assert session.is_active is True
    
    @pytest.mark.asyncio
    async def test_remove_session(self, dashboard_workflow):
        """Test session removal."""
        session_id = await dashboard_workflow.create_session("test-user")
        
        await dashboard_workflow.remove_session(session_id)
        
        assert session_id not in dashboard_workflow.sessions
        assert session_id not in dashboard_workflow.active_sessions
    
    @pytest.mark.asyncio
    async def test_update_session_filters(self, dashboard_workflow):
        """Test session filter updates."""
        session_id = await dashboard_workflow.create_session("test-user")
        
        filters = DashboardFilter(
            status_filter=[TaskStatus.IN_PROGRESS],
            search_query="test"
        )
        
        await dashboard_workflow.update_session_filters(session_id, filters)
        
        session = dashboard_workflow.sessions[session_id]
        assert session.filters.status_filter == [TaskStatus.IN_PROGRESS]
        assert session.filters.search_query == "test"
    
    @pytest.mark.asyncio
    async def test_create_intervention(self, dashboard_workflow):
        """Test intervention creation."""
        intervention = Intervention(
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Test Intervention",
            description="Test intervention description",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            requested_at=datetime.utcnow(),
            target_component="task",
            parameters={"task_id": "task-1", "priority": "high"}
        )
        
        intervention_id = await dashboard_workflow.create_intervention(intervention)
        
        assert intervention_id is not None
        assert intervention_id in dashboard_workflow.pending_interventions
        assert intervention.id == intervention_id
    
    @pytest.mark.asyncio
    async def test_execute_intervention(self, dashboard_workflow):
        """Test intervention execution."""
        intervention = Intervention(
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Test Intervention",
            description="Test intervention description",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            requested_at=datetime.utcnow(),
            target_component="task",
            parameters={"task_id": "task-1", "priority": "high"}
        )
        
        intervention_id = await dashboard_workflow.create_intervention(intervention)
        
        # Mock the execution logic
        with patch.object(dashboard_workflow, '_change_task_priority', return_value=True):
            success = await dashboard_workflow.execute_intervention(intervention_id, "executor-1")
            
            assert success is True
            assert intervention_id not in dashboard_workflow.pending_interventions
            assert len(dashboard_workflow.completed_interventions) == 1
            
            completed_intervention = dashboard_workflow.completed_interventions[0]
            assert completed_intervention.id == intervention_id
            assert completed_intervention.status == InterventionStatus.COMPLETED
            assert completed_intervention.completed_by == "executor-1"
    
    @pytest.mark.asyncio
    async def test_get_workflow_status(self, dashboard_workflow):
        """Test workflow status retrieval."""
        # Create some test data
        await dashboard_workflow.create_session("user-1")
        await dashboard_workflow.create_session("user-2")
        
        intervention = Intervention(
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Test Intervention",
            description="Test intervention description",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            requested_at=datetime.utcnow(),
            target_component="task"
        )
        await dashboard_workflow.create_intervention(intervention)
        
        status = await dashboard_workflow.get_workflow_status()
        
        assert status["is_running"] is False
        assert status["active_sessions"] == 2
        assert status["total_sessions"] == 2
        assert status["pending_interventions"] == 1
        assert status["completed_interventions"] == 0


class TestDashboardServer:
    """Test DashboardServer functionality."""
    
    @pytest.fixture
    def dashboard_config(self):
        """Create a test dashboard configuration."""
        return DashboardConfig(
            refresh_interval=30,
            max_tasks_display=10,
            max_alerts_display=5,
            max_interventions_display=5
        )
    
    @pytest.fixture
    def dashboard_server(self, dashboard_config):
        """Create a test dashboard server."""
        return DashboardServer("test-project", dashboard_config)
    
    def test_dashboard_server_initialization(self, dashboard_server):
        """Test dashboard server initialization."""
        assert dashboard_server.project_id == "test-project"
        assert dashboard_server.config.max_tasks_display == 10
        assert dashboard_server.app is not None
        assert dashboard_server.templates is not None
    
    def test_dashboard_server_routes(self, dashboard_server):
        """Test that all expected routes are registered."""
        app = dashboard_server.get_app()
        
        # Check that key routes exist
        routes = [route.path for route in app.routes]
        
        assert "/" in routes  # Main dashboard page
        assert "/api/health" in routes  # Health check
        assert "/api/metrics" in routes  # Metrics endpoint
        assert "/api/session" in routes  # Session management
        assert "/api/interventions/pending" in routes  # Interventions
        assert "/api/export" in routes  # Export endpoint
        assert "/api/status" in routes  # Status endpoint
    
    @pytest.mark.asyncio
    async def test_health_check_endpoint(self, dashboard_server):
        """Test health check endpoint."""
        from fastapi.testclient import TestClient
        
        client = TestClient(dashboard_server.get_app())
        response = client.get("/api/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["project_id"] == "test-project"
        assert "timestamp" in data
    
    @pytest.mark.asyncio
    async def test_metrics_endpoint(self, dashboard_server):
        """Test metrics endpoint."""
        from fastapi.testclient import TestClient
        
        client = TestClient(dashboard_server.get_app())
        
        # Mock the workflow's get_metrics method
        with patch.object(dashboard_server.dashboard_workflow, 'get_metrics') as mock_get_metrics:
            # Create test metrics
            project_summary = ProjectSummary(
                project_id="test-project",
                project_name="Test Project",
                description="Test project",
                status="active",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            test_metrics = DashboardMetrics(project_summary=project_summary)
            mock_get_metrics.return_value = test_metrics
            
            response = client.get("/api/metrics")
            
            assert response.status_code == 200
            data = response.json()
            assert "project_summary" in data
            assert data["project_summary"]["project_id"] == "test-project"
    
    @pytest.mark.asyncio
    async def test_session_management_endpoints(self, dashboard_server):
        """Test session management endpoints."""
        from fastapi.testclient import TestClient
        
        client = TestClient(dashboard_server.get_app())
        
        # Test session creation
        response = client.post("/api/session", params={"user_id": "test-user"})
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data
        
        session_id = data["session_id"]
        
        # Test session info retrieval
        response = client.get(f"/api/session/{session_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == session_id
        assert data["user_id"] == "test-user"
        
        # Test session removal
        response = client.delete(f"/api/session/{session_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
    
    @pytest.mark.asyncio
    async def test_intervention_endpoints(self, dashboard_server):
        """Test intervention endpoints."""
        from fastapi.testclient import TestClient
        
        client = TestClient(dashboard_server.get_app())
        
        # Test intervention creation
        intervention_data = {
            "type": "task_priority_change",
            "title": "Test Intervention",
            "description": "Test intervention description",
            "status": "pending",
            "requested_by": "test-user",
            "requested_at": datetime.utcnow().isoformat(),
            "target_component": "task",
            "parameters": {"task_id": "task-1", "priority": "high"}
        }
        
        response = client.post("/api/interventions", json=intervention_data)
        assert response.status_code == 200
        data = response.json()
        assert "intervention_id" in data
        
        intervention_id = data["intervention_id"]
        
        # Test intervention execution
        response = client.post(f"/api/interventions/{intervention_id}/execute", 
                              json={"executor_id": "test-executor"})
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        
        # Test pending interventions endpoint
        response = client.get("/api/interventions/pending")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        
        # Test completed interventions endpoint
        response = client.get("/api/interventions/completed")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)


class TestDashboardIntegration:
    """Integration tests for the complete dashboard system."""
    
    @pytest.fixture
    def dashboard_config(self):
        """Create a test dashboard configuration."""
        return DashboardConfig(
            refresh_interval=30,
            max_tasks_display=10,
            max_alerts_display=5,
            max_interventions_display=5
        )
    
    @pytest.mark.asyncio
    async def test_complete_dashboard_workflow(self, dashboard_config):
        """Test complete dashboard workflow from creation to intervention."""
        # Create dashboard workflow
        workflow = DashboardWorkflow("test-project", dashboard_config)
        
        # Create session
        session_id = await workflow.create_session("test-user")
        assert session_id is not None
        
        # Create intervention
        intervention = Intervention(
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Test Intervention",
            description="Test intervention description",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            requested_at=datetime.utcnow(),
            target_component="task",
            parameters={"task_id": "task-1", "priority": "high"}
        )
        
        intervention_id = await workflow.create_intervention(intervention)
        assert intervention_id is not None
        
        # Execute intervention
        with patch.object(workflow, '_change_task_priority', return_value=True):
            success = await workflow.execute_intervention(intervention_id, "executor-1")
            assert success is True
        
        # Verify final state
        assert len(workflow.sessions) == 1
        assert len(workflow.pending_interventions) == 0
        assert len(workflow.completed_interventions) == 1
        
        # Cleanup
        await workflow.stop()
    
    @pytest.mark.asyncio
    async def test_dashboard_with_mock_data_sources(self, dashboard_config):
        """Test dashboard with mocked data sources."""
        # Create dashboard agent with mocked dependencies
        agent = DashboardAgent("test-project", dashboard_config)
        
        # Mock progress tracker
        mock_progress_tracker = Mock()
        mock_progress_tracker.get_project_status.return_value = {
            "total_tasks": 10,
            "completed_tasks": 5,
            "in_progress_tasks": 3,
            "failed_tasks": 1,
            "blocked_tasks": 1,
            "overall_progress": 50.0,
            "active_agents": 2,
            "active_workflows": 1,
            "critical_alerts": 0,
            "risk_factors": []
        }
        
        mock_progress_tracker.get_recent_tasks.return_value = [
            {
                "task_id": "task-1",
                "description": "Test task 1",
                "status": "in_progress",
                "progress": 50.0,
                "assigned_agent": "agent-1",
                "created_at": datetime.utcnow().isoformat(),
                "updated_at": datetime.utcnow().isoformat(),
                "retry_count": 0,
                "error_count": 0,
                "dependencies": [],
                "parent_task_id": None,
                "priority": "medium",
                "tags": []
            }
        ]
        
        agent.progress_tracker = mock_progress_tracker
        
        # Mock monitoring workflow
        mock_monitoring_workflow = Mock()
        mock_monitoring_workflow.get_performance_metrics.return_value = {
            "response_time_avg": 100.0,
            "throughput": 10.0,
            "error_rate": 0.1,
            "success_rate": 0.9,
            "uptime": 3600.0,
            "status": "healthy",
            "details": {}
        }
        
        mock_monitoring_workflow.get_resource_usage.return_value = {
            "current_usage": 50.0,
            "usage_percentage": 50.0,
            "unit": "MB",
            "limit": 100.0,
            "available": 50.0,
            "trend": "stable"
        }
        
        mock_monitoring_workflow.get_alert_summary.return_value = {
            "total_alerts": 2,
            "critical_alerts": 0,
            "error_alerts": 1,
            "warning_alerts": 1,
            "info_alerts": 0,
            "active_alerts": 2,
            "resolved_alerts": 0
        }
        
        mock_monitoring_workflow.get_recent_alerts.return_value = []
        mock_monitoring_workflow.get_system_health.return_value = None
        
        agent.monitoring_workflow = mock_monitoring_workflow
        
        # Refresh metrics
        metrics = await agent.refresh_metrics()
        
        # Verify metrics
        assert metrics.project_summary.total_tasks == 10
        assert metrics.project_summary.completed_tasks == 5
        assert metrics.project_summary.overall_progress == 50.0
        assert len(metrics.task_summaries) == 1
        assert metrics.task_summaries[0].task_id == "task-1"
        assert metrics.alert_summary.total_alerts == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 