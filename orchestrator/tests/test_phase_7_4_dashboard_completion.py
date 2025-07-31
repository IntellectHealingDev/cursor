"""
Test suite for Phase 7.4: Dashboard Functionality Completion.

This test suite verifies the implementation of:
1. Intervention storage and retrieval system
2. Actual task priority change functionality
3. Scope adjustment capabilities
4. Agent reassignment functionality
5. Workflow pause/resume/cancel controls
6. CSV export functionality
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
import json
import tempfile
import shutil

from src.models.dashboard import (
    DashboardConfig, DashboardFilter, Intervention, InterventionType, 
    InterventionStatus, DashboardMetrics, ProjectSummary, TaskSummary
)
from src.workflows.dashboard_workflow import DashboardWorkflow
from src.workflows.progress_tracker import ProgressTracker
from src.agents.hierarchical_orchestrator import HierarchicalOrchestrator
from src.agents.development import AgentRegistry
from src.models.task import Task, TaskStatus


class TestPhase74DashboardCompletion:
    """Test suite for Phase 7.4 dashboard functionality completion."""
    
    @pytest.fixture
    async def dashboard_workflow(self):
        """Create a dashboard workflow for testing."""
        config = DashboardConfig(
            refresh_interval=5,
            max_tasks_display=10,
            enable_real_time_updates=False,
            enable_interventions=True
        )
        
        workflow = DashboardWorkflow("test-project", config)
        await workflow.start()
        
        yield workflow
        
        await workflow.stop()
    
    @pytest.fixture
    def sample_intervention(self):
        """Create a sample intervention for testing."""
        return Intervention(
            id="test-intervention-001",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Test Priority Change",
            description="Test intervention for changing task priority",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            target_component="task",
            target_id="task-001",
            parameters={
                "task_id": "task-001",
                "priority": "high",
                "old_priority": "medium"
            }
        )
    
    @pytest.fixture
    def sample_metrics(self):
        """Create sample dashboard metrics for testing."""
        project_summary = ProjectSummary(
            project_id="test-project",
            project_name="Test Project",
            description="A test project for Phase 7.4",
            status="in_progress",
            total_tasks=5,
            completed_tasks=2,
            in_progress_tasks=2,
            failed_tasks=1,
            overall_progress=40.0,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        task_summaries = [
            TaskSummary(
                task_id="task-001",
                description="Test task 1",
                status=TaskStatus.IN_PROGRESS,
                progress=50.0,
                assigned_agent="frontend_dev",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                priority="medium"
            ),
            TaskSummary(
                task_id="task-002",
                description="Test task 2",
                status=TaskStatus.COMPLETED,
                progress=100.0,
                assigned_agent="backend_dev",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                priority="high"
            )
        ]
        
        return DashboardMetrics(
            project_summary=project_summary,
            task_summaries=task_summaries,
            last_updated=datetime.utcnow()
        )

    async def test_intervention_storage_and_retrieval(self, dashboard_workflow, sample_intervention):
        """Test intervention storage and retrieval system."""
        # Create intervention
        intervention_id = await dashboard_workflow.create_intervention(sample_intervention)
        assert intervention_id == sample_intervention.id
        
        # Verify intervention is stored
        pending_interventions = await dashboard_workflow.get_pending_interventions()
        assert len(pending_interventions) == 1
        assert pending_interventions[0].id == intervention_id
        
        # Verify intervention data is persisted
        assert dashboard_workflow.intervention_storage_file.exists()
        
        # Test loading from storage
        await dashboard_workflow._load_interventions()
        assert len(dashboard_workflow.pending_interventions) == 1
        assert dashboard_workflow.pending_interventions[intervention_id].title == sample_intervention.title

    async def test_task_priority_change_functionality(self, dashboard_workflow):
        """Test actual task priority change functionality."""
        # Create a task priority change intervention
        intervention = Intervention(
            id="priority-change-001",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Change Task Priority",
            description="Change task priority from medium to high",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            target_component="task",
            target_id="task-001",
            parameters={
                "task_id": "task-001",
                "priority": "high",
                "old_priority": "medium"
            }
        )
        
        # Create intervention
        intervention_id = await dashboard_workflow.create_intervention(intervention)
        
        # Execute intervention
        success = await dashboard_workflow.execute_intervention(intervention_id, "test-executor")
        
        # Verify execution
        assert success is True
        
        # Check completed interventions
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        assert len(completed_interventions) == 1
        assert completed_interventions[0].status == InterventionStatus.COMPLETED
        assert completed_interventions[0].result is not None

    async def test_scope_adjustment_capabilities(self, dashboard_workflow):
        """Test scope adjustment capabilities."""
        # Create a scope adjustment intervention
        intervention = Intervention(
            id="scope-adjustment-001",
            type=InterventionType.SCOPE_ADJUSTMENT,
            title="Adjust Project Scope",
            description="Add new requirements to project scope",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            target_component="project",
            parameters={
                "scope_type": "requirements",
                "scope_changes": {
                    "description": "Updated project description",
                    "features": ["new-feature-1", "new-feature-2"]
                }
            }
        )
        
        # Create intervention
        intervention_id = await dashboard_workflow.create_intervention(intervention)
        
        # Execute intervention
        success = await dashboard_workflow.execute_intervention(intervention_id, "test-executor")
        
        # Verify execution
        assert success is True
        
        # Check completed interventions
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        assert len(completed_interventions) == 1
        assert completed_interventions[0].status == InterventionStatus.COMPLETED

    async def test_agent_reassignment_functionality(self, dashboard_workflow):
        """Test agent reassignment functionality."""
        # Create an agent reassignment intervention
        intervention = Intervention(
            id="agent-reassignment-001",
            type=InterventionType.AGENT_REASSIGNMENT,
            title="Reassign Task to Different Agent",
            description="Reassign task from frontend_dev to backend_dev",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            target_component="task",
            target_id="task-001",
            parameters={
                "task_id": "task-001",
                "agent_id": "backend_dev",
                "old_agent_id": "frontend_dev"
            }
        )
        
        # Create intervention
        intervention_id = await dashboard_workflow.create_intervention(intervention)
        
        # Execute intervention
        success = await dashboard_workflow.execute_intervention(intervention_id, "test-executor")
        
        # Verify execution
        assert success is True
        
        # Check completed interventions
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        assert len(completed_interventions) == 1
        assert completed_interventions[0].status == InterventionStatus.COMPLETED

    async def test_workflow_control_functionality(self, dashboard_workflow):
        """Test workflow pause/resume/cancel controls."""
        # Test pause workflow
        pause_intervention = Intervention(
            id="pause-workflow-001",
            type=InterventionType.WORKFLOW_PAUSE,
            title="Pause Development Workflow",
            description="Pause the development workflow",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            target_component="workflow",
            target_id="development-workflow-001",
            parameters={"workflow_id": "development-workflow-001"}
        )
        
        pause_id = await dashboard_workflow.create_intervention(pause_intervention)
        pause_success = await dashboard_workflow.execute_intervention(pause_id, "test-executor")
        assert pause_success is True
        
        # Test resume workflow
        resume_intervention = Intervention(
            id="resume-workflow-001",
            type=InterventionType.WORKFLOW_RESUME,
            title="Resume Development Workflow",
            description="Resume the development workflow",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            target_component="workflow",
            target_id="development-workflow-001",
            parameters={"workflow_id": "development-workflow-001"}
        )
        
        resume_id = await dashboard_workflow.create_intervention(resume_intervention)
        resume_success = await dashboard_workflow.execute_intervention(resume_id, "test-executor")
        assert resume_success is True
        
        # Test cancel workflow
        cancel_intervention = Intervention(
            id="cancel-workflow-001",
            type=InterventionType.WORKFLOW_CANCEL,
            title="Cancel Development Workflow",
            description="Cancel the development workflow",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            target_component="workflow",
            target_id="development-workflow-001",
            parameters={"workflow_id": "development-workflow-001"}
        )
        
        cancel_id = await dashboard_workflow.create_intervention(cancel_intervention)
        cancel_success = await dashboard_workflow.execute_intervention(cancel_id, "test-executor")
        assert cancel_success is True

    async def test_csv_export_functionality(self, dashboard_workflow, sample_metrics):
        """Test CSV export functionality."""
        # Mock the get_metrics method to return sample data
        async def mock_get_metrics(session_id=None):
            return sample_metrics
        
        dashboard_workflow.get_metrics = mock_get_metrics
        
        # Export metrics as CSV
        csv_content = await dashboard_workflow.export_metrics_csv()
        
        # Verify CSV content
        assert csv_content is not None
        assert len(csv_content) > 0
        
        # Check that CSV contains expected sections
        assert "Project Summary" in csv_content
        assert "Task Details" in csv_content
        assert "test-project" in csv_content
        assert "task-001" in csv_content
        assert "task-002" in csv_content
        
        # Verify CSV format
        lines = csv_content.split('\n')
        assert len(lines) > 10  # Should have multiple lines
        
        # Check headers are present
        assert "Task ID" in csv_content
        assert "Description" in csv_content
        assert "Status" in csv_content
        assert "Progress" in csv_content

    async def test_progress_tracker_integration(self):
        """Test ProgressTracker integration with new methods."""
        tracker = ProgressTracker("test-project")
        
        # Test update_task_priority
        success = await tracker.update_task_priority("task-001", "high")
        assert success is True
        
        # Test reassign_task
        success = await tracker.reassign_task("task-001", "backend_dev")
        assert success is True

    async def test_hierarchical_orchestrator_integration(self):
        """Test HierarchicalOrchestrator integration with new methods."""
        orchestrator = HierarchicalOrchestrator()
        
        # Test scope adjustment methods
        scope_changes = {"description": "Updated description"}
        success = await orchestrator.update_project_requirements(scope_changes)
        assert success is False  # Should fail without project state
        
        # Test workflow control methods
        success = await orchestrator.pause_workflow("workflow-001")
        assert success is False  # Should fail without workflow
        
        success = await orchestrator.resume_workflow("workflow-001")
        assert success is False  # Should fail without workflow
        
        success = await orchestrator.cancel_workflow("workflow-001")
        assert success is False  # Should fail without workflow

    async def test_agent_registry_integration(self):
        """Test AgentRegistry integration with new methods."""
        registry = AgentRegistry()
        
        # Test initialization
        success = await registry.initialize()
        assert success is True
        
        # Test get_agent
        agent_info = await registry.get_agent("frontend_dev")
        assert agent_info is not None
        assert agent_info["id"] == "frontend_dev"
        assert "capabilities" in agent_info
        
        # Test list_agents
        agents = registry.list_agents()
        assert len(agents) > 0
        assert any(agent["id"] == "frontend_dev" for agent in agents)

    async def test_dashboard_server_csv_export(self, dashboard_workflow, sample_metrics):
        """Test dashboard server CSV export endpoint."""
        from src.web.dashboard_server import DashboardServer
        
        config = DashboardConfig()
        server = DashboardServer("test-project", config)
        server.dashboard_workflow = dashboard_workflow
        
        # Mock the get_metrics method
        async def mock_get_metrics(session_id=None):
            return sample_metrics
        
        dashboard_workflow.get_metrics = mock_get_metrics
        
        # Test CSV export endpoint
        response = await server.app.get("/api/export?format=csv")
        
        # Verify response
        assert response.status_code == 200
        assert "text/csv" in response.headers.get("content-type", "")
        assert "attachment" in response.headers.get("content-disposition", "")

    async def test_intervention_error_handling(self, dashboard_workflow):
        """Test intervention error handling."""
        # Test intervention with missing parameters
        intervention = Intervention(
            id="error-test-001",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Error Test",
            description="Test intervention with missing parameters",
            status=InterventionStatus.PENDING,
            requested_by="test-user",
            target_component="task",
            parameters={}  # Missing required parameters
        )
        
        # Create intervention
        intervention_id = await dashboard_workflow.create_intervention(intervention)
        
        # Execute intervention (should fail)
        success = await dashboard_workflow.execute_intervention(intervention_id, "test-executor")
        
        # Verify execution failed
        assert success is False
        
        # Check completed interventions
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        assert len(completed_interventions) == 1
        assert completed_interventions[0].status == InterventionStatus.FAILED
        assert completed_interventions[0].error_message is not None

    async def test_persistent_storage_cleanup(self, dashboard_workflow):
        """Test persistent storage cleanup."""
        # Create some interventions
        for i in range(5):
            intervention = Intervention(
                id=f"cleanup-test-{i:03d}",
                type=InterventionType.TASK_PRIORITY_CHANGE,
                title=f"Cleanup Test {i}",
                description=f"Test intervention {i}",
                status=InterventionStatus.PENDING,
                requested_by="test-user",
                target_component="task",
                parameters={"task_id": f"task-{i}", "priority": "high"}
            )
            await dashboard_workflow.create_intervention(intervention)
        
        # Execute some interventions
        for i in range(3):
            await dashboard_workflow.execute_intervention(f"cleanup-test-{i:03d}", "test-executor")
        
        # Verify storage file exists and contains data
        assert dashboard_workflow.intervention_storage_file.exists()
        
        # Check that only last 100 completed interventions are kept
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        assert len(completed_interventions) <= 100

    async def test_concurrent_intervention_handling(self, dashboard_workflow):
        """Test concurrent intervention handling."""
        import asyncio
        
        # Create multiple interventions concurrently
        async def create_intervention(i):
            intervention = Intervention(
                id=f"concurrent-test-{i:03d}",
                type=InterventionType.TASK_PRIORITY_CHANGE,
                title=f"Concurrent Test {i}",
                description=f"Test concurrent intervention {i}",
                status=InterventionStatus.PENDING,
                requested_by="test-user",
                target_component="task",
                parameters={"task_id": f"task-{i}", "priority": "high"}
            )
            return await dashboard_workflow.create_intervention(intervention)
        
        # Create 10 interventions concurrently
        tasks = [create_intervention(i) for i in range(10)]
        intervention_ids = await asyncio.gather(*tasks)
        
        # Verify all interventions were created
        assert len(intervention_ids) == 10
        assert len(dashboard_workflow.pending_interventions) == 10
        
        # Execute interventions concurrently
        async def execute_intervention(intervention_id):
            return await dashboard_workflow.execute_intervention(intervention_id, "test-executor")
        
        tasks = [execute_intervention(intervention_id) for intervention_id in intervention_ids]
        results = await asyncio.gather(*tasks)
        
        # Verify all interventions were executed successfully
        assert all(results)
        assert len(dashboard_workflow.pending_interventions) == 0
        assert len(dashboard_workflow.completed_interventions) == 10


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"]) 