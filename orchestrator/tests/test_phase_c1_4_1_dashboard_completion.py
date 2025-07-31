"""
Test suite for Phase C1.4.1: Dashboard Completion

This module contains comprehensive tests for the dashboard completion features:
1. Intervention storage and retrieval system
2. CSV export functionality
3. Real-time monitoring integration
4. Persistent intervention storage
5. Dashboard performance optimization
6. Dashboard customization features
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import json

from orchestrator.src.models.dashboard import (
    DashboardConfig, DashboardFilter, Intervention, InterventionType,
    InterventionStatus, DashboardMetrics, ProjectSummary
)
from orchestrator.src.workflows.dashboard_workflow import DashboardWorkflow
from orchestrator.src.agents.dashboard_agent import DashboardAgent


class TestPhaseC141DashboardCompletion:
    """Test class for Phase C1.4.1 Dashboard Completion functionality."""
    
    @pytest.fixture
    async def dashboard_config(self):
        """Create a test dashboard configuration."""
        return DashboardConfig(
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
    
    @pytest.fixture
    async def dashboard_workflow(self, dashboard_config):
        """Create a test dashboard workflow."""
        workflow = DashboardWorkflow("test_project", dashboard_config)
        
        # Use temporary storage for testing
        temp_dir = Path(tempfile.mkdtemp())
        workflow.intervention_storage_file = temp_dir / "interventions_test.json"
        
        yield workflow
        
        # Cleanup
        if workflow.intervention_storage_file.exists():
            workflow.intervention_storage_file.unlink()
        temp_dir.rmdir()
    
    @pytest.fixture
    def sample_intervention(self):
        """Create a sample intervention for testing."""
        return Intervention(
            id="test-intervention-001",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Test Intervention",
            description="Test intervention for unit testing",
            status=InterventionStatus.PENDING,
            requested_by="test_user",
            requested_at=datetime.utcnow(),
            target_component="task_manager",
            target_id="task-123",
            parameters={"priority": "high"},
            priority="medium"
        )
    
    @pytest.fixture
    def sample_metrics(self):
        """Create sample metrics for testing."""
        return DashboardMetrics(
            project_summary=ProjectSummary(
                project_id="test_project",
                project_name="Test Project",
                description="Test project for unit testing",
                status="active",
                total_tasks=10,
                completed_tasks=5,
                in_progress_tasks=3,
                failed_tasks=1,
                overall_progress=50.0,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
        )

    async def test_intervention_storage_and_retrieval(self, dashboard_workflow, sample_intervention):
        """Test intervention storage and retrieval system."""
        # Test creating intervention
        intervention_id = await dashboard_workflow.create_intervention(sample_intervention)
        assert intervention_id == sample_intervention.id
        
        # Test retrieving pending interventions
        pending_interventions = await dashboard_workflow.get_pending_interventions()
        assert len(pending_interventions) == 1
        assert pending_interventions[0].id == sample_intervention.id
        
        # Test executing intervention
        success = await dashboard_workflow.execute_intervention(intervention_id, "test_executor")
        assert success
        
        # Test retrieving completed interventions
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        assert len(completed_interventions) == 1
        assert completed_interventions[0].id == sample_intervention.id
        assert completed_interventions[0].status == InterventionStatus.COMPLETED

    async def test_csv_export_functionality(self, dashboard_workflow, sample_metrics):
        """Test CSV export functionality."""
        # Set metrics in dashboard agent
        dashboard_workflow.dashboard_agent.state.metrics = sample_metrics
        
        # Test CSV export
        csv_content = await dashboard_workflow.export_metrics_csv()
        assert csv_content is not None
        assert len(csv_content) > 0
        
        # Verify CSV structure
        lines = csv_content.split('\n')
        assert "Project Summary" in lines[0]
        assert "Task Details" in csv_content
        assert "Performance Metrics" in csv_content
        assert "Resource Usage" in csv_content
        assert "Alert Summary" in csv_content
        assert "Recent Interventions" in csv_content

    async def test_real_time_monitoring_integration(self, dashboard_workflow):
        """Test real-time monitoring integration."""
        # Test getting real-time monitoring data
        monitoring_data = await dashboard_workflow.get_realtime_monitoring_data()
        assert monitoring_data is not None
        assert "timestamp" in monitoring_data
        assert "system_health" in monitoring_data
        assert "performance_metrics" in monitoring_data
        assert "resource_usage" in monitoring_data
        assert "active_alerts" in monitoring_data
        assert "workflow_status" in monitoring_data
        
        # Test monitoring setup
        success = await dashboard_workflow.setup_realtime_monitoring()
        assert success

    async def test_persistent_intervention_storage(self, dashboard_workflow, sample_intervention):
        """Test persistent intervention storage."""
        # Create intervention
        await dashboard_workflow.create_intervention(sample_intervention)
        
        # Verify storage file exists
        assert dashboard_workflow.intervention_storage_file.exists()
        
        # Test loading interventions
        await dashboard_workflow._load_interventions()
        assert len(dashboard_workflow.pending_interventions) == 1
        assert sample_intervention.id in dashboard_workflow.pending_interventions

    async def test_dashboard_performance_optimization(self, dashboard_workflow):
        """Test dashboard performance optimization."""
        # Test performance optimization
        optimization_results = await dashboard_workflow.optimize_dashboard_performance()
        assert optimization_results is not None
        assert "cache_optimization" in optimization_results
        assert "resource_cleanup" in optimization_results
        assert "performance_metrics" in optimization_results
        
        # Test session statistics
        session_stats = await dashboard_workflow._get_session_statistics()
        assert session_stats is not None
        assert "active_sessions" in session_stats
        assert "total_sessions" in session_stats
        assert "average_session_duration" in session_stats

    async def test_dashboard_customization_features(self, dashboard_workflow):
        """Test dashboard customization features."""
        # Test getting customization options
        options = await dashboard_workflow.get_dashboard_customization_options()
        assert options is not None
        assert "themes" in options
        assert "layouts" in options
        assert "refresh_intervals" in options
        assert "export_formats" in options
        assert "notification_preferences" in options
        
        # Test applying customization
        customization = {
            "theme": "dark",
            "refresh_interval": 15
        }
        success = await dashboard_workflow.apply_dashboard_customization(customization)
        assert success
        
        # Verify customization was applied
        assert dashboard_workflow.config.theme == "dark"
        assert dashboard_workflow.config.refresh_interval == 15

    async def test_dashboard_agent_intervention_integration(self, dashboard_workflow, sample_intervention):
        """Test dashboard agent intervention integration."""
        # Create intervention
        await dashboard_workflow.create_intervention(sample_intervention)
        
        # Test agent intervention update
        await dashboard_workflow.dashboard_agent._update_interventions()
        
        # Verify interventions are loaded in agent
        assert len(dashboard_workflow.dashboard_agent.state.metrics.recent_interventions) >= 1
        assert dashboard_workflow.dashboard_agent.state.metrics.recent_interventions[0].id == sample_intervention.id

    async def test_comprehensive_dashboard_functionality(self, dashboard_workflow, sample_intervention, sample_metrics):
        """Test comprehensive dashboard functionality integration."""
        # Setup dashboard with data
        dashboard_workflow.dashboard_agent.state.metrics = sample_metrics
        await dashboard_workflow.create_intervention(sample_intervention)
        
        # Test all major functions together
        # 1. Get metrics
        metrics = await dashboard_workflow.get_metrics()
        assert metrics is not None
        
        # 2. Get real-time metrics
        realtime_metrics = await dashboard_workflow.get_realtime_metrics()
        assert realtime_metrics is not None
        
        # 3. Export CSV
        csv_content = await dashboard_workflow.export_metrics_csv()
        assert csv_content is not None
        
        # 4. Get monitoring data
        monitoring_data = await dashboard_workflow.get_realtime_monitoring_data()
        assert monitoring_data is not None
        
        # 5. Optimize performance
        optimization_results = await dashboard_workflow.optimize_dashboard_performance()
        assert optimization_results is not None
        
        # 6. Get customization options
        options = await dashboard_workflow.get_dashboard_customization_options()
        assert options is not None

    async def test_error_handling_and_recovery(self, dashboard_workflow):
        """Test error handling and recovery in dashboard functionality."""
        # Test with invalid intervention data
        invalid_intervention = Intervention(
            id="invalid-intervention",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="",  # Invalid empty title
            description="Test",
            status=InterventionStatus.PENDING,
            requested_by="test_user",
            requested_at=datetime.utcnow(),
            target_component="test"
        )
        
        # Should handle gracefully
        try:
            await dashboard_workflow.create_intervention(invalid_intervention)
        except Exception as e:
            # Should not crash the system
            assert "validation" in str(e).lower() or "title" in str(e).lower()

    async def test_dashboard_api_endpoints(self, dashboard_workflow, sample_intervention):
        """Test dashboard API endpoints through workflow methods."""
        # Test intervention creation and retrieval
        intervention_id = await dashboard_workflow.create_intervention(sample_intervention)
        assert intervention_id == sample_intervention.id
        
        # Test getting pending interventions
        pending = await dashboard_workflow.get_pending_interventions()
        assert len(pending) == 1
        
        # Test getting completed interventions
        completed = await dashboard_workflow.get_completed_interventions()
        assert len(completed) == 0  # Should be empty initially
        
        # Test executing intervention
        success = await dashboard_workflow.execute_intervention(intervention_id, "test_executor")
        assert success
        
        # Test getting completed interventions after execution
        completed = await dashboard_workflow.get_completed_interventions()
        assert len(completed) == 1

    async def test_dashboard_workflow_lifecycle(self, dashboard_workflow):
        """Test complete dashboard workflow lifecycle."""
        # Test starting workflow
        success = await dashboard_workflow.start()
        assert success
        assert dashboard_workflow.is_running
        
        # Test workflow is running
        assert dashboard_workflow.update_task is not None
        assert not dashboard_workflow.update_task.done()
        
        # Test stopping workflow
        await dashboard_workflow.stop()
        assert not dashboard_workflow.is_running
        assert dashboard_workflow.update_task.done()


if __name__ == "__main__":
    pytest.main([__file__]) 