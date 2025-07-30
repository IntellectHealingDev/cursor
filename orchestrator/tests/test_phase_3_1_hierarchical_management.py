"""
Test suite for Phase 3.1: Hierarchical Management.

This test suite validates the implementation of:
1. Top-level hierarchical orchestrator
2. Sub-orchestrator system
3. Task delegation mechanisms
4. Progress tracking and monitoring
"""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch

from src.agents.hierarchical_orchestrator import (
    HierarchicalOrchestrator, TaskStatus, TaskPriority, 
    HierarchicalTask, ProjectState, SubOrchestrator, SubOrchestratorType
)
from src.workflows.sub_orchestrators import (
    PlanningOrchestrator, DevelopmentOrchestrator, 
    TestingOrchestrator, IntegrationOrchestrator,
    SubOrchestratorResult
)
from src.workflows.progress_tracker import (
    ProgressTracker, MonitoringLevel, AlertSeverity,
    TaskMetrics, OrchestratorMetrics
)
from src.agents.requirements import RequirementSpec
from src.agents.planner import ProjectPlan, TaskNode

class TestHierarchicalOrchestrator:
    """Test the top-level hierarchical orchestrator."""
    
    @pytest.fixture
    def orchestrator(self):
        """Create a hierarchical orchestrator instance."""
        return HierarchicalOrchestrator()
    
    @pytest.fixture
    def sample_requirements(self):
        """Create sample requirements for testing."""
        return RequirementSpec(
            project_name="Test Web App",
            description="A simple web application for testing",
            user_stories=[
                "As a user, I want to log in to the system",
                "As a user, I want to view my profile",
                "As a user, I want to update my settings"
            ],
            acceptance_criteria=[
                "Login form should validate credentials",
                "Profile page should display user information",
                "Settings page should allow user to update preferences"
            ],
            non_functional_requirements=[
                "Response time should be under 2 seconds",
                "System should support 100 concurrent users"
            ]
        )
    
    @pytest.mark.asyncio
    async def test_initialization(self, orchestrator, sample_requirements):
        """Test project initialization."""
        project_id = "test_project_001"
        
        # Initialize project
        project_state = await orchestrator.initialize_project(
            requirements=sample_requirements,
            project_id=project_id
        )
        
        # Verify project state
        assert project_state.project_id == project_id
        assert project_state.requirements == sample_requirements
        assert project_state.status == TaskStatus.PENDING
        assert len(project_state.sub_orchestrators) == 4  # Planning, Development, Testing, Integration
        assert project_state.plan is not None
        
        # Verify sub-orchestrators
        orchestrator_types = [o.orchestrator_type for o in project_state.sub_orchestrators.values()]
        assert SubOrchestratorType.PLANNING in orchestrator_types
        assert SubOrchestratorType.DEVELOPMENT in orchestrator_types
        assert SubOrchestratorType.TESTING in orchestrator_types
        assert SubOrchestratorType.INTEGRATION in orchestrator_types
    
    @pytest.mark.asyncio
    async def test_task_delegation(self, orchestrator, sample_requirements):
        """Test task delegation to sub-orchestrators."""
        project_id = "test_project_002"
        
        # Initialize project
        await orchestrator.initialize_project(sample_requirements, project_id)
        
        # Create a test task
        test_task = HierarchicalTask(
            id="test_task_001",
            title="Create Login Component",
            description="Implement a React login component with form validation",
            required_capabilities=["frontend"],
            priority=TaskPriority.HIGH
        )
        
        orchestrator.project_state.tasks["test_task_001"] = test_task
        
        # Delegate task to development orchestrator
        success = await orchestrator.delegate_task(
            task_id="test_task_001",
            orchestrator_type=SubOrchestratorType.DEVELOPMENT
        )
        
        assert success is True
        
        # Verify task was assigned
        task = orchestrator.project_state.tasks["test_task_001"]
        assert task.status == TaskStatus.IN_PROGRESS
        assert task.assigned_orchestrator is not None
        
        # Verify orchestrator was updated
        orchestrator_id = task.assigned_orchestrator
        orchestrator_obj = orchestrator.project_state.sub_orchestrators[orchestrator_id]
        assert "test_task_001" in orchestrator_obj.assigned_tasks
    
    @pytest.mark.asyncio
    async def test_dependency_checking(self, orchestrator, sample_requirements):
        """Test task dependency checking."""
        project_id = "test_project_003"
        
        # Initialize project
        await orchestrator.initialize_project(sample_requirements, project_id)
        
        # Create tasks with dependencies
        task1 = HierarchicalTask(
            id="task_001",
            title="Setup Database",
            description="Initialize database schema",
            dependencies=[],
            required_capabilities=["database"]
        )
        
        task2 = HierarchicalTask(
            id="task_002",
            title="Create User Model",
            description="Create user model with authentication",
            dependencies=["task_001"],
            required_capabilities=["backend"]
        )
        
        orchestrator.project_state.tasks["task_001"] = task1
        orchestrator.project_state.tasks["task_002"] = task2
        
        # Task 1 should be delegatable (no dependencies)
        success1 = await orchestrator.delegate_task(
            task_id="task_001",
            orchestrator_type=SubOrchestratorType.DEVELOPMENT
        )
        assert success1 is True
        
        # Task 2 should not be delegatable (dependency not completed)
        success2 = await orchestrator.delegate_task(
            task_id="task_002",
            orchestrator_type=SubOrchestratorType.DEVELOPMENT
        )
        assert success2 is False
        
        # Complete task 1
        task1.status = TaskStatus.COMPLETED
        
        # Now task 2 should be delegatable
        success3 = await orchestrator.delegate_task(
            task_id="task_002",
            orchestrator_type=SubOrchestratorType.DEVELOPMENT
        )
        assert success3 is True
    
    @pytest.mark.asyncio
    async def test_project_status(self, orchestrator, sample_requirements):
        """Test project status reporting."""
        project_id = "test_project_004"
        
        # Initialize project
        await orchestrator.initialize_project(sample_requirements, project_id)
        
        # Get project status
        status = await orchestrator.get_project_status()
        
        # Verify status structure
        assert "project_id" in status
        assert "status" in status
        assert "overall_progress" in status
        assert "total_tasks" in status
        assert "completed_tasks" in status
        assert "active_tasks" in status
        assert "blocked_tasks" in status
        assert "active_issues" in status
        assert "sub_orchestrators" in status
        
        assert status["project_id"] == project_id
        assert status["status"] == TaskStatus.PENDING.value
        assert status["total_tasks"] >= 0
        assert status["completed_tasks"] >= 0

class TestSubOrchestrators:
    """Test the sub-orchestrator system."""
    
    @pytest.fixture
    def planning_orchestrator(self):
        """Create a planning orchestrator instance."""
        return PlanningOrchestrator()
    
    @pytest.fixture
    def development_orchestrator(self):
        """Create a development orchestrator instance."""
        return DevelopmentOrchestrator()
    
    @pytest.fixture
    def testing_orchestrator(self):
        """Create a testing orchestrator instance."""
        return TestingOrchestrator()
    
    @pytest.fixture
    def integration_orchestrator(self):
        """Create an integration orchestrator instance."""
        return IntegrationOrchestrator()
    
    @pytest.mark.asyncio
    async def test_planning_orchestrator(self, planning_orchestrator):
        """Test planning orchestrator functionality."""
        # Create a test task
        task = HierarchicalTask(
            id="planning_task_001",
            title="Create Initial Project Plan",
            description="Create initial project plan for web application",
            required_capabilities=["planning"],
            metadata={"requirements": {"project_name": "Test App"}}
        )
        
        # Execute planning task
        result = await planning_orchestrator.execute_planning_task(task)
        
        # Verify result
        assert isinstance(result, SubOrchestratorResult)
        assert result.task_id == "planning_task_001"
        assert result.execution_time >= 0
        assert "result_data" in result.__dict__
    
    @pytest.mark.asyncio
    async def test_development_orchestrator(self, development_orchestrator):
        """Test development orchestrator functionality."""
        # Create a test task
        task = HierarchicalTask(
            id="dev_task_001",
            title="Create Login Component",
            description="Implement React login component",
            required_capabilities=["frontend"],
            priority=TaskPriority.HIGH
        )
        
        # Execute development task
        result = await development_orchestrator.execute_development_task(task)
        
        # Verify result
        assert isinstance(result, SubOrchestratorResult)
        assert result.task_id == "dev_task_001"
        assert result.execution_time >= 0
        assert "result_data" in result.__dict__
    
    @pytest.mark.asyncio
    async def test_testing_orchestrator(self, testing_orchestrator):
        """Test testing orchestrator functionality."""
        # Create a test task
        task = HierarchicalTask(
            id="test_task_001",
            title="Generate Unit Tests",
            description="Generate unit tests for login component",
            required_capabilities=["testing"],
            metadata={"target_code": "function login() { return true; }"}
        )
        
        # Execute testing task
        result = await testing_orchestrator.execute_testing_task(task)
        
        # Verify result
        assert isinstance(result, SubOrchestratorResult)
        assert result.task_id == "test_task_001"
        assert result.execution_time >= 0
        assert "result_data" in result.__dict__
    
    @pytest.mark.asyncio
    async def test_integration_orchestrator(self, integration_orchestrator):
        """Test integration orchestrator functionality."""
        # Create a test task
        task = HierarchicalTask(
            id="integration_task_001",
            title="Integrate Login Component",
            description="Integrate login component with main application",
            required_capabilities=["integration"],
            metadata={"repository": "test/repo", "feature_branch": "feature/login"}
        )
        
        # Execute integration task
        result = await integration_orchestrator.execute_integration_task(task)
        
        # Verify result
        assert isinstance(result, SubOrchestratorResult)
        assert result.task_id == "integration_task_001"
        assert result.execution_time >= 0
        assert "result_data" in result.__dict__

class TestProgressTracker:
    """Test the progress tracking and monitoring system."""
    
    @pytest.fixture
    def progress_tracker(self):
        """Create a progress tracker instance."""
        return ProgressTracker("test_project_005", MonitoringLevel.DETAILED)
    
    @pytest.fixture
    def sample_project_state(self, sample_requirements):
        """Create a sample project state."""
        # Create sample tasks
        tasks = {
            "task_001": HierarchicalTask(
                id="task_001",
                title="Setup Database",
                description="Initialize database",
                status=TaskStatus.COMPLETED,
                required_capabilities=["database"]
            ),
            "task_002": HierarchicalTask(
                id="task_002",
                title="Create API",
                description="Create REST API",
                status=TaskStatus.IN_PROGRESS,
                required_capabilities=["backend"]
            ),
            "task_003": HierarchicalTask(
                id="task_003",
                title="Create Frontend",
                description="Create React frontend",
                status=TaskStatus.PENDING,
                required_capabilities=["frontend"]
            )
        }
        
        # Create sample orchestrators
        sub_orchestrators = {
            "dev_orch": SubOrchestrator(
                id="dev_orch",
                name="Development Orchestrator",
                orchestrator_type=SubOrchestratorType.DEVELOPMENT,
                capabilities=["frontend", "backend", "database"],
                assigned_tasks=["task_001", "task_002"],
                status=TaskStatus.IN_PROGRESS
            )
        }
        
        return ProjectState(
            project_id="test_project_005",
            requirements=sample_requirements,
            tasks=tasks,
            sub_orchestrators=sub_orchestrators,
            status=TaskStatus.IN_PROGRESS
        )
    
    @pytest.mark.asyncio
    async def test_project_state_update(self, progress_tracker, sample_project_state):
        """Test updating project state."""
        # Update project state
        await progress_tracker.update_project_state(sample_project_state)
        
        # Verify metrics were updated
        assert progress_tracker.project_metrics.total_tasks == 3
        assert progress_tracker.project_metrics.completed_tasks == 1
        assert progress_tracker.project_metrics.in_progress_tasks == 1
        assert progress_tracker.project_metrics.overall_progress == pytest.approx(33.33, rel=1e-2)
    
    @pytest.mark.asyncio
    async def test_task_status_update(self, progress_tracker, sample_project_state):
        """Test updating task status."""
        await progress_tracker.update_project_state(sample_project_state)
        
        # Update task status
        await progress_tracker.update_task_status(
            task_id="task_002",
            status=TaskStatus.COMPLETED,
            execution_time=120.5
        )
        
        # Verify task metrics were updated
        task_metrics = progress_tracker.task_metrics["task_002"]
        assert task_metrics.total_execution_time == 120.5
        assert task_metrics.completion_rate == 1.0
    
    @pytest.mark.asyncio
    async def test_orchestrator_result_update(self, progress_tracker, sample_project_state):
        """Test updating orchestrator results."""
        await progress_tracker.update_project_state(sample_project_state)
        
        # Create sample result
        result = SubOrchestratorResult(
            success=True,
            task_id="task_001",
            result_data={"code": "test code"},
            execution_time=45.2,
            artifacts=["test.py"]
        )
        
        # Update orchestrator result
        await progress_tracker.update_orchestrator_result("dev_orch", result)
        
        # Verify orchestrator metrics were updated
        orch_metrics = progress_tracker.orchestrator_metrics["dev_orch"]
        assert orch_metrics.total_tasks_processed == 1
        assert orch_metrics.successful_tasks == 1
        assert orch_metrics.total_execution_time == 45.2
        assert orch_metrics.average_execution_time == 45.2
    
    @pytest.mark.asyncio
    async def test_alert_generation(self, progress_tracker, sample_project_state):
        """Test alert generation."""
        await progress_tracker.update_project_state(sample_project_state)
        
        # Create a failed task
        await progress_tracker.update_task_status(
            task_id="task_003",
            status=TaskStatus.FAILED,
            error_message="Test error"
        )
        
        # Check for alerts
        alerts = await progress_tracker.get_alerts()
        assert len(alerts) > 0
        
        # Find the error alert
        error_alerts = [a for a in alerts if a.severity == AlertSeverity.ERROR]
        assert len(error_alerts) > 0
        
        # Verify alert content
        error_alert = error_alerts[0]
        assert "task_003" in error_alert.message
        assert "Test error" in error_alert.message
    
    @pytest.mark.asyncio
    async def test_project_status_reporting(self, progress_tracker, sample_project_state):
        """Test project status reporting."""
        await progress_tracker.update_project_state(sample_project_state)
        
        # Get project status
        status = await progress_tracker.get_project_status()
        
        # Verify status structure
        assert status["project_id"] == "test_project_005"
        assert status["total_tasks"] == 3
        assert status["completed_tasks"] == 1
        assert status["in_progress_tasks"] == 1
        assert "overall_progress" in status
        assert "active_alerts" in status
    
    @pytest.mark.asyncio
    async def test_task_details(self, progress_tracker, sample_project_state):
        """Test getting task details."""
        await progress_tracker.update_project_state(sample_project_state)
        
        # Get task details
        task_details = await progress_tracker.get_task_details("task_001")
        
        # Verify task details
        assert task_details["task_id"] == "task_001"
        assert task_details["title"] == "Setup Database"
        assert task_details["status"] == TaskStatus.COMPLETED.value
        assert "progress" in task_details
        assert "metrics" in task_details
    
    @pytest.mark.asyncio
    async def test_orchestrator_details(self, progress_tracker, sample_project_state):
        """Test getting orchestrator details."""
        await progress_tracker.update_project_state(sample_project_state)
        
        # Get orchestrator details
        orch_details = await progress_tracker.get_orchestrator_details("dev_orch")
        
        # Verify orchestrator details
        assert orch_details["orchestrator_id"] == "dev_orch"
        assert orch_details["name"] == "Development Orchestrator"
        assert orch_details["type"] == SubOrchestratorType.DEVELOPMENT.value
        assert "metrics" in orch_details

class TestIntegration:
    """Integration tests for the complete Phase 3.1 system."""
    
    @pytest.mark.asyncio
    async def test_complete_workflow(self, sample_requirements):
        """Test the complete hierarchical management workflow."""
        # Create hierarchical orchestrator
        orchestrator = HierarchicalOrchestrator()
        
        # Create progress tracker
        progress_tracker = ProgressTracker("integration_test")
        
        # Initialize project
        project_state = await orchestrator.initialize_project(
            requirements=sample_requirements,
            project_id="integration_test"
        )
        
        # Update progress tracker
        await progress_tracker.update_project_state(project_state)
        
        # Verify initial state
        status = await progress_tracker.get_project_status()
        assert status["status"] == TaskStatus.PENDING.value
        assert status["total_tasks"] > 0
        
        # Execute a few tasks
        for task_id in list(project_state.tasks.keys())[:2]:  # Execute first 2 tasks
            task = project_state.tasks[task_id]
            if not task.dependencies:  # Only tasks without dependencies
                success = await orchestrator.delegate_task(
                    task_id=task_id,
                    orchestrator_type=SubOrchestratorType.DEVELOPMENT
                )
                assert success is True
                
                # Update progress tracker
                await progress_tracker.update_project_state(project_state)
        
        # Verify progress was made
        final_status = await progress_tracker.get_project_status()
        assert final_status["in_progress_tasks"] > 0 or final_status["completed_tasks"] > 0

if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"]) 