"""
Test suite for Phase 10.2.1: Persistent Intervention Storage

This module tests the persistent storage functionality for interventions and sessions
in the dashboard workflow.
"""

import asyncio
import json
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any

import pytest
from pydantic import BaseModel

from src.models.dashboard import (
    DashboardConfig, DashboardFilter, Intervention, InterventionType,
    InterventionStatus
)
from src.workflows.dashboard_workflow import DashboardWorkflow, DashboardSession


class TestPersistentInterventionStorage:
    """Test persistent intervention storage functionality"""
    
    @pytest.fixture
    async def temp_storage_dir(self):
        """Create a temporary storage directory"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def dashboard_config(self):
        """Create a dashboard configuration"""
        return DashboardConfig(
            refresh_interval=30,
            max_tasks_display=50,
            max_alerts_display=20,
            max_interventions_display=10,
            enable_real_time_updates=True,
            enable_export=True,
            enable_interventions=True
        )
    
    @pytest.fixture
    async def dashboard_workflow(self, temp_storage_dir, dashboard_config):
        """Create a dashboard workflow with temporary storage"""
        # Override the storage path to use temp directory
        workflow = DashboardWorkflow("test_project", dashboard_config)
        workflow.intervention_storage_file = Path(temp_storage_dir) / "interventions_test_project.json"
        
        # Initialize without starting the full workflow
        await workflow._load_interventions()
        await workflow._load_sessions()
        
        yield workflow
        
        # Cleanup
        await workflow._save_interventions()
        await workflow._save_sessions()
    
    def test_create_intervention_storage_data(self, dashboard_workflow):
        """Test creating intervention storage data structure"""
        # Create test interventions
        intervention1 = Intervention(
            id="test_intervention_1",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Test Priority Change",
            description="Test intervention for priority change",
            status=InterventionStatus.PENDING,
            requested_by="test_user",
            requested_at=datetime.utcnow(),
            target_component="task_manager",
            target_id="task_123",
            parameters={"task_id": "task_123", "priority": "high"}
        )
        
        intervention2 = Intervention(
            id="test_intervention_2",
            type=InterventionType.SCOPE_ADJUSTMENT,
            title="Test Scope Adjustment",
            description="Test intervention for scope adjustment",
            status=InterventionStatus.COMPLETED,
            requested_by="test_user",
            requested_at=datetime.utcnow() - timedelta(hours=1),
            completed_at=datetime.utcnow(),
            completed_by="test_executor",
            target_component="project_manager",
            parameters={"scope_changes": {"new_feature": "added"}}
        )
        
        # Add to workflow
        dashboard_workflow.pending_interventions[intervention1.id] = intervention1
        dashboard_workflow.completed_interventions.append(intervention2)
        
        # Verify data structure
        assert len(dashboard_workflow.pending_interventions) == 1
        assert len(dashboard_workflow.completed_interventions) == 1
        assert "test_intervention_1" in dashboard_workflow.pending_interventions
        assert dashboard_workflow.completed_interventions[0].id == "test_intervention_2"
    
    async def test_save_interventions(self, dashboard_workflow, temp_storage_dir):
        """Test saving interventions to persistent storage"""
        # Create test intervention
        intervention = Intervention(
            id="save_test_intervention",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Save Test",
            description="Test intervention for saving",
            status=InterventionStatus.PENDING,
            requested_by="test_user",
            requested_at=datetime.utcnow(),
            target_component="task_manager",
            parameters={"task_id": "task_456", "priority": "medium"}
        )
        
        dashboard_workflow.pending_interventions[intervention.id] = intervention
        
        # Save interventions
        await dashboard_workflow._save_interventions()
        
        # Verify file was created
        assert dashboard_workflow.intervention_storage_file.exists()
        
        # Verify file content
        with open(dashboard_workflow.intervention_storage_file, 'r') as f:
            data = json.load(f)
        
        assert data["project_id"] == "test_project"
        assert "last_updated" in data
        assert "save_test_intervention" in data["pending_interventions"]
        assert len(data["completed_interventions"]) == 0
    
    async def test_load_interventions(self, dashboard_workflow, temp_storage_dir):
        """Test loading interventions from persistent storage"""
        # Create test data
        test_data = {
            "project_id": "test_project",
            "last_updated": datetime.utcnow().isoformat(),
            "pending_interventions": {
                "load_test_1": {
                    "id": "load_test_1",
                    "type": "task_priority_change",
                    "title": "Load Test 1",
                    "description": "Test intervention for loading",
                    "status": "pending",
                    "requested_by": "test_user",
                    "requested_at": datetime.utcnow().isoformat(),
                    "target_component": "task_manager",
                    "parameters": {"task_id": "task_789", "priority": "low"}
                }
            },
            "completed_interventions": [
                {
                    "id": "load_test_2",
                    "type": "scope_adjustment",
                    "title": "Load Test 2",
                    "description": "Completed test intervention",
                    "status": "completed",
                    "requested_by": "test_user",
                    "requested_at": (datetime.utcnow() - timedelta(hours=2)).isoformat(),
                    "completed_at": datetime.utcnow().isoformat(),
                    "completed_by": "test_executor",
                    "target_component": "project_manager",
                    "parameters": {"scope_changes": {"feature_removed": "old_feature"}}
                }
            ]
        }
        
        # Save test data
        dashboard_workflow.intervention_storage_file.parent.mkdir(parents=True, exist_ok=True)
        with open(dashboard_workflow.intervention_storage_file, 'w') as f:
            json.dump(test_data, f, indent=2)
        
        # Clear workflow data
        dashboard_workflow.pending_interventions.clear()
        dashboard_workflow.completed_interventions.clear()
        
        # Load interventions
        await dashboard_workflow._load_interventions()
        
        # Verify data was loaded
        assert len(dashboard_workflow.pending_interventions) == 1
        assert len(dashboard_workflow.completed_interventions) == 1
        assert "load_test_1" in dashboard_workflow.pending_interventions
        assert dashboard_workflow.completed_interventions[0].id == "load_test_2"
    
    async def test_load_interventions_nonexistent_file(self, dashboard_workflow):
        """Test loading interventions when file doesn't exist"""
        # Ensure file doesn't exist
        if dashboard_workflow.intervention_storage_file.exists():
            dashboard_workflow.intervention_storage_file.unlink()
        
        # Load interventions (should not raise exception)
        await dashboard_workflow._load_interventions()
        
        # Verify empty state
        assert len(dashboard_workflow.pending_interventions) == 0
        assert len(dashboard_workflow.completed_interventions) == 0
    
    async def test_load_interventions_project_id_mismatch(self, dashboard_workflow, temp_storage_dir):
        """Test loading interventions with project ID mismatch"""
        # Create test data with wrong project ID
        test_data = {
            "project_id": "wrong_project",
            "last_updated": datetime.utcnow().isoformat(),
            "pending_interventions": {},
            "completed_interventions": []
        }
        
        # Save test data
        dashboard_workflow.intervention_storage_file.parent.mkdir(parents=True, exist_ok=True)
        with open(dashboard_workflow.intervention_storage_file, 'w') as f:
            json.dump(test_data, f, indent=2)
        
        # Load interventions (should not load due to project ID mismatch)
        await dashboard_workflow._load_interventions()
        
        # Verify empty state
        assert len(dashboard_workflow.pending_interventions) == 0
        assert len(dashboard_workflow.completed_interventions) == 0


class TestPersistentSessionStorage:
    """Test persistent session storage functionality"""
    
    @pytest.fixture
    async def dashboard_workflow(self, temp_storage_dir, dashboard_config):
        """Create a dashboard workflow with temporary storage"""
        workflow = DashboardWorkflow("test_project", dashboard_config)
        workflow.intervention_storage_file = Path(temp_storage_dir) / "interventions_test_project.json"
        
        # Initialize without starting the full workflow
        await workflow._load_interventions()
        await workflow._load_sessions()
        
        yield workflow
        
        # Cleanup
        await workflow._save_interventions()
        await workflow._save_sessions()
    
    def test_create_session_storage_data(self, dashboard_workflow):
        """Test creating session storage data structure"""
        # Create test sessions
        session1 = DashboardSession(
            session_id="test_session_1",
            user_id="user_1",
            connected_at=datetime.utcnow(),
            last_activity=datetime.utcnow(),
            is_active=True
        )
        
        session2 = DashboardSession(
            session_id="test_session_2",
            user_id="user_2",
            connected_at=datetime.utcnow() - timedelta(hours=1),
            last_activity=datetime.utcnow() - timedelta(minutes=30),
            is_active=False
        )
        
        # Add to workflow
        dashboard_workflow.sessions[session1.session_id] = session1
        dashboard_workflow.sessions[session2.session_id] = session2
        dashboard_workflow.active_sessions.add(session1.session_id)
        
        # Verify data structure
        assert len(dashboard_workflow.sessions) == 2
        assert len(dashboard_workflow.active_sessions) == 1
        assert "test_session_1" in dashboard_workflow.sessions
        assert "test_session_2" in dashboard_workflow.sessions
        assert "test_session_1" in dashboard_workflow.active_sessions
    
    async def test_save_sessions(self, dashboard_workflow, temp_storage_dir):
        """Test saving sessions to persistent storage"""
        # Create test session
        session = DashboardSession(
            session_id="save_test_session",
            user_id="save_test_user",
            connected_at=datetime.utcnow(),
            last_activity=datetime.utcnow(),
            is_active=True,
            filters=DashboardFilter(status_filter=["pending", "in_progress"])
        )
        
        dashboard_workflow.sessions[session.session_id] = session
        dashboard_workflow.active_sessions.add(session.session_id)
        
        # Save sessions
        await dashboard_workflow._save_sessions()
        
        # Verify file was created
        session_storage_file = Path(temp_storage_dir) / "sessions_test_project.json"
        assert session_storage_file.exists()
        
        # Verify file content
        with open(session_storage_file, 'r') as f:
            data = json.load(f)
        
        assert data["project_id"] == "test_project"
        assert "last_updated" in data
        assert "save_test_session" in data["sessions"]
        assert data["sessions"]["save_test_session"]["user_id"] == "save_test_user"
        assert data["sessions"]["save_test_session"]["is_active"] is True
    
    async def test_load_sessions(self, dashboard_workflow, temp_storage_dir):
        """Test loading sessions from persistent storage"""
        # Create test data
        test_data = {
            "project_id": "test_project",
            "last_updated": datetime.utcnow().isoformat(),
            "sessions": {
                "load_test_session": {
                    "session_id": "load_test_session",
                    "user_id": "load_test_user",
                    "connected_at": datetime.utcnow().isoformat(),
                    "last_activity": datetime.utcnow().isoformat(),
                    "is_active": True,
                    "filters": {
                        "status_filter": ["completed"],
                        "agent_filter": None,
                        "severity_filter": None,
                        "date_range": None,
                        "tags_filter": None,
                        "search_query": None
                    }
                }
            }
        }
        
        # Save test data
        session_storage_file = Path(temp_storage_dir) / "sessions_test_project.json"
        session_storage_file.parent.mkdir(parents=True, exist_ok=True)
        with open(session_storage_file, 'w') as f:
            json.dump(test_data, f, indent=2)
        
        # Clear workflow data
        dashboard_workflow.sessions.clear()
        dashboard_workflow.active_sessions.clear()
        
        # Load sessions
        await dashboard_workflow._load_sessions()
        
        # Verify data was loaded
        assert len(dashboard_workflow.sessions) == 1
        assert len(dashboard_workflow.active_sessions) == 1
        assert "load_test_session" in dashboard_workflow.sessions
        assert "load_test_session" in dashboard_workflow.active_sessions
        assert dashboard_workflow.sessions["load_test_session"].user_id == "load_test_user"
    
    async def test_load_sessions_nonexistent_file(self, dashboard_workflow):
        """Test loading sessions when file doesn't exist"""
        # Load sessions (should not raise exception)
        await dashboard_workflow._load_sessions()
        
        # Verify empty state
        assert len(dashboard_workflow.sessions) == 0
        assert len(dashboard_workflow.active_sessions) == 0
    
    async def test_session_cleanup(self, dashboard_workflow):
        """Test session cleanup functionality"""
        # Create sessions with different activity levels
        current_time = datetime.utcnow()
        
        # Very recent session
        recent_session = DashboardSession(
            session_id="recent_session",
            user_id="user_1",
            connected_at=current_time - timedelta(minutes=5),
            last_activity=current_time - timedelta(minutes=2),
            is_active=True
        )
        
        # Old inactive session
        old_inactive_session = DashboardSession(
            session_id="old_inactive_session",
            user_id="user_2",
            connected_at=current_time - timedelta(hours=2),
            last_activity=current_time - timedelta(hours=25),  # More than 24 hours
            is_active=True
        )
        
        # Already inactive session
        inactive_session = DashboardSession(
            session_id="inactive_session",
            user_id="user_3",
            connected_at=current_time - timedelta(hours=1),
            last_activity=current_time - timedelta(minutes=30),
            is_active=False
        )
        
        # Add sessions
        dashboard_workflow.sessions[recent_session.session_id] = recent_session
        dashboard_workflow.sessions[old_inactive_session.session_id] = old_inactive_session
        dashboard_workflow.sessions[inactive_session.session_id] = inactive_session
        dashboard_workflow.active_sessions.add(recent_session.session_id)
        dashboard_workflow.active_sessions.add(old_inactive_session.session_id)
        
        # Run cleanup
        await dashboard_workflow._cleanup_inactive_sessions()
        
        # Verify cleanup results
        assert "recent_session" in dashboard_workflow.sessions
        assert "old_inactive_session" not in dashboard_workflow.sessions
        assert "inactive_session" not in dashboard_workflow.sessions
        assert "recent_session" in dashboard_workflow.active_sessions
        assert "old_inactive_session" not in dashboard_workflow.active_sessions
    
    async def test_session_statistics(self, dashboard_workflow):
        """Test session statistics calculation"""
        # Create sessions with different characteristics
        current_time = datetime.utcnow()
        
        # Recent session (less than 1 hour old)
        recent_session = DashboardSession(
            session_id="recent_session",
            user_id="user_1",
            connected_at=current_time - timedelta(minutes=30),
            last_activity=current_time - timedelta(minutes=5),
            is_active=True
        )
        
        # Long running session (more than 24 hours)
        long_session = DashboardSession(
            session_id="long_session",
            user_id="user_2",
            connected_at=current_time - timedelta(hours=25),
            last_activity=current_time - timedelta(minutes=10),
            is_active=True
        )
        
        # Add sessions
        dashboard_workflow.sessions[recent_session.session_id] = recent_session
        dashboard_workflow.sessions[long_session.session_id] = long_session
        dashboard_workflow.active_sessions.add(recent_session.session_id)
        dashboard_workflow.active_sessions.add(long_session.session_id)
        
        # Get statistics
        stats = await dashboard_workflow._get_session_statistics()
        
        # Verify statistics
        assert stats["recent_sessions"] == 1
        assert stats["long_running_sessions"] == 1
        assert stats["average_session_duration"] is not None
        assert "session_activity_distribution" in stats
        
        # Verify activity distribution
        activity_dist = stats["session_activity_distribution"]
        assert "very_active" in activity_dist
        assert "active" in activity_dist
        assert "inactive" in activity_dist
        assert "stale" in activity_dist
    
    async def test_get_all_sessions(self, dashboard_workflow):
        """Test getting all sessions with filtering"""
        # Create sessions
        current_time = datetime.utcnow()
        
        active_session = DashboardSession(
            session_id="active_session",
            user_id="user_1",
            connected_at=current_time - timedelta(minutes=10),
            last_activity=current_time - timedelta(minutes=2),
            is_active=True
        )
        
        inactive_session = DashboardSession(
            session_id="inactive_session",
            user_id="user_2",
            connected_at=current_time - timedelta(hours=1),
            last_activity=current_time - timedelta(minutes=30),
            is_active=False
        )
        
        # Add sessions
        dashboard_workflow.sessions[active_session.session_id] = active_session
        dashboard_workflow.sessions[inactive_session.session_id] = inactive_session
        dashboard_workflow.active_sessions.add(active_session.session_id)
        
        # Get active sessions only
        active_sessions = await dashboard_workflow.get_all_sessions(include_inactive=False)
        assert len(active_sessions) == 1
        assert active_sessions[0]["session_id"] == "active_session"
        
        # Get all sessions including inactive
        all_sessions = await dashboard_workflow.get_all_sessions(include_inactive=True)
        assert len(all_sessions) == 2
        session_ids = [s["session_id"] for s in all_sessions]
        assert "active_session" in session_ids
        assert "inactive_session" in session_ids


class TestIntegration:
    """Integration tests for persistent storage"""
    
    async def test_full_workflow_persistence(self, temp_storage_dir, dashboard_config):
        """Test full workflow persistence cycle"""
        # Create workflow
        workflow = DashboardWorkflow("integration_test", dashboard_config)
        workflow.intervention_storage_file = Path(temp_storage_dir) / "interventions_integration_test.json"
        
        # Create test data
        intervention = Intervention(
            id="integration_intervention",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Integration Test",
            description="Test intervention for integration",
            status=InterventionStatus.PENDING,
            requested_by="integration_user",
            requested_at=datetime.utcnow(),
            target_component="task_manager",
            parameters={"task_id": "task_integration", "priority": "critical"}
        )
        
        session = DashboardSession(
            session_id="integration_session",
            user_id="integration_user",
            connected_at=datetime.utcnow(),
            last_activity=datetime.utcnow(),
            is_active=True
        )
        
        # Add data to workflow
        workflow.pending_interventions[intervention.id] = intervention
        workflow.sessions[session.session_id] = session
        workflow.active_sessions.add(session.session_id)
        
        # Save data
        await workflow._save_interventions()
        await workflow._save_sessions()
        
        # Create new workflow instance
        new_workflow = DashboardWorkflow("integration_test", dashboard_config)
        new_workflow.intervention_storage_file = Path(temp_storage_dir) / "interventions_integration_test.json"
        
        # Load data
        await new_workflow._load_interventions()
        await new_workflow._load_sessions()
        
        # Verify data persistence
        assert len(new_workflow.pending_interventions) == 1
        assert len(new_workflow.sessions) == 1
        assert "integration_intervention" in new_workflow.pending_interventions
        assert "integration_session" in new_workflow.sessions
        assert "integration_session" in new_workflow.active_sessions
        
        # Verify data integrity
        loaded_intervention = new_workflow.pending_interventions["integration_intervention"]
        assert loaded_intervention.title == "Integration Test"
        assert loaded_intervention.parameters["task_id"] == "task_integration"
        
        loaded_session = new_workflow.sessions["integration_session"]
        assert loaded_session.user_id == "integration_user"
        assert loaded_session.is_active is True


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"]) 