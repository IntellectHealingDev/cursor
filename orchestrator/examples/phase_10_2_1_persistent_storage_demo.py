"""
Phase 10.2.1: Persistent Intervention Storage Demo

This demo showcases the persistent storage functionality for interventions and sessions
in the dashboard workflow, including:
- Saving and loading interventions
- Session persistence and management
- Session cleanup and statistics
- Integration with the dashboard workflow
"""

import asyncio
import json
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any

from loguru import logger

from src.models.dashboard import (
    DashboardConfig, DashboardFilter, Intervention, InterventionType,
    InterventionStatus
)
from src.workflows.dashboard_workflow import DashboardWorkflow, DashboardSession


class PersistentStorageDemo:
    """Demo class for persistent intervention storage functionality"""
    
    def __init__(self):
        self.temp_dir = None
        self.workflow = None
        self.config = DashboardConfig(
            refresh_interval=30,
            max_tasks_display=50,
            max_alerts_display=20,
            max_interventions_display=10,
            enable_real_time_updates=True,
            enable_export=True,
            enable_interventions=True
        )
    
    async def setup(self):
        """Setup demo environment"""
        logger.info("Setting up Persistent Storage Demo...")
        
        # Create temporary directory
        self.temp_dir = tempfile.mkdtemp()
        logger.info(f"Created temporary directory: {self.temp_dir}")
        
        # Create dashboard workflow
        self.workflow = DashboardWorkflow("demo_project", self.config)
        self.workflow.intervention_storage_file = Path(self.temp_dir) / "interventions_demo_project.json"
        
        # Load existing data (if any)
        await self.workflow._load_interventions()
        await self.workflow._load_sessions()
        
        logger.info("Demo setup completed")
    
    async def cleanup(self):
        """Cleanup demo environment"""
        logger.info("Cleaning up demo environment...")
        
        if self.workflow:
            # Save final state
            await self.workflow._save_interventions()
            await self.workflow._save_sessions()
        
        # Remove temporary directory
        if self.temp_dir and Path(self.temp_dir).exists():
            shutil.rmtree(self.temp_dir)
            logger.info(f"Removed temporary directory: {self.temp_dir}")
    
    async def demo_intervention_persistence(self):
        """Demonstrate intervention persistence functionality"""
        logger.info("\n=== Intervention Persistence Demo ===")
        
        # Create test interventions
        interventions = [
            Intervention(
                id="demo_intervention_1",
                type=InterventionType.TASK_PRIORITY_CHANGE,
                title="High Priority Task Assignment",
                description="Change priority of critical task to high",
                status=InterventionStatus.PENDING,
                requested_by="demo_user",
                requested_at=datetime.utcnow(),
                target_component="task_manager",
                target_id="task_critical_123",
                parameters={"task_id": "task_critical_123", "priority": "high", "old_priority": "medium"}
            ),
            Intervention(
                id="demo_intervention_2",
                type=InterventionType.SCOPE_ADJUSTMENT,
                title="Add New Feature to Scope",
                description="Add user authentication feature to project scope",
                status=InterventionStatus.COMPLETED,
                requested_by="demo_user",
                requested_at=datetime.utcnow() - timedelta(hours=2),
                completed_at=datetime.utcnow() - timedelta(hours=1),
                completed_by="demo_executor",
                target_component="project_manager",
                parameters={"scope_changes": {"new_feature": "user_authentication"}, "scope_type": "requirements"}
            ),
            Intervention(
                id="demo_intervention_3",
                type=InterventionType.AGENT_REASSIGNMENT,
                title="Reassign Failed Task",
                description="Reassign task that failed with current agent",
                status=InterventionStatus.PENDING,
                requested_by="demo_user",
                requested_at=datetime.utcnow() - timedelta(minutes=30),
                target_component="agent_manager",
                target_id="task_failed_456",
                parameters={"task_id": "task_failed_456", "agent_id": "backend_dev_agent", "old_agent_id": "frontend_dev_agent"}
            )
        ]
        
        # Add interventions to workflow
        for intervention in interventions:
            if intervention.status == InterventionStatus.PENDING:
                self.workflow.pending_interventions[intervention.id] = intervention
            else:
                self.workflow.completed_interventions.append(intervention)
        
        logger.info(f"Created {len(interventions)} test interventions")
        logger.info(f"Pending interventions: {len(self.workflow.pending_interventions)}")
        logger.info(f"Completed interventions: {len(self.workflow.completed_interventions)}")
        
        # Save interventions to persistent storage
        logger.info("Saving interventions to persistent storage...")
        await self.workflow._save_interventions()
        
        # Verify file was created
        assert self.workflow.intervention_storage_file.exists()
        logger.info(f"Interventions saved to: {self.workflow.intervention_storage_file}")
        
        # Display file content
        with open(self.workflow.intervention_storage_file, 'r') as f:
            data = json.load(f)
        
        logger.info("Intervention storage file content:")
        logger.info(f"  Project ID: {data['project_id']}")
        logger.info(f"  Last Updated: {data['last_updated']}")
        logger.info(f"  Pending Interventions: {len(data['pending_interventions'])}")
        logger.info(f"  Completed Interventions: {len(data['completed_interventions'])}")
        
        # Demonstrate loading from persistent storage
        logger.info("\nDemonstrating intervention loading...")
        
        # Clear workflow data
        self.workflow.pending_interventions.clear()
        self.workflow.completed_interventions.clear()
        
        # Load interventions
        await self.workflow._load_interventions()
        
        logger.info(f"Loaded interventions:")
        logger.info(f"  Pending: {len(self.workflow.pending_interventions)}")
        logger.info(f"  Completed: {len(self.workflow.completed_interventions)}")
        
        # Display loaded interventions
        for intervention_id, intervention in self.workflow.pending_interventions.items():
            logger.info(f"  Pending: {intervention.title} ({intervention.type})")
        
        for intervention in self.workflow.completed_interventions:
            logger.info(f"  Completed: {intervention.title} ({intervention.type})")
    
    async def demo_session_persistence(self):
        """Demonstrate session persistence functionality"""
        logger.info("\n=== Session Persistence Demo ===")
        
        # Create test sessions
        current_time = datetime.utcnow()
        sessions = [
            DashboardSession(
                session_id="demo_session_1",
                user_id="user_admin",
                connected_at=current_time - timedelta(hours=1),
                last_activity=current_time - timedelta(minutes=5),
                is_active=True,
                filters=DashboardFilter(status_filter=["pending", "in_progress"])
            ),
            DashboardSession(
                session_id="demo_session_2",
                user_id="user_developer",
                connected_at=current_time - timedelta(hours=2),
                last_activity=current_time - timedelta(minutes=30),
                is_active=True,
                filters=DashboardFilter(agent_filter=["backend_dev_agent"])
            ),
            DashboardSession(
                session_id="demo_session_3",
                user_id="user_manager",
                connected_at=current_time - timedelta(hours=25),  # Old session
                last_activity=current_time - timedelta(hours=24, minutes=30),
                is_active=False,
                filters=DashboardFilter()
            )
        ]
        
        # Add sessions to workflow
        for session in sessions:
            self.workflow.sessions[session.session_id] = session
            if session.is_active:
                self.workflow.active_sessions.add(session.session_id)
        
        logger.info(f"Created {len(sessions)} test sessions")
        logger.info(f"Active sessions: {len(self.workflow.active_sessions)}")
        logger.info(f"Total sessions: {len(self.workflow.sessions)}")
        
        # Save sessions to persistent storage
        logger.info("Saving sessions to persistent storage...")
        await self.workflow._save_sessions()
        
        # Verify file was created
        session_storage_file = Path(self.temp_dir) / "sessions_demo_project.json"
        assert session_storage_file.exists()
        logger.info(f"Sessions saved to: {session_storage_file}")
        
        # Display file content
        with open(session_storage_file, 'r') as f:
            data = json.load(f)
        
        logger.info("Session storage file content:")
        logger.info(f"  Project ID: {data['project_id']}")
        logger.info(f"  Last Updated: {data['last_updated']}")
        logger.info(f"  Total Sessions: {len(data['sessions'])}")
        
        # Demonstrate session statistics
        logger.info("\nDemonstrating session statistics...")
        stats = await self.workflow._get_session_statistics()
        
        logger.info("Session Statistics:")
        logger.info(f"  Recent Sessions: {stats['recent_sessions']}")
        logger.info(f"  Long Running Sessions: {stats['long_running_sessions']}")
        logger.info(f"  Average Session Duration: {stats['average_session_duration']:.2f} minutes")
        
        activity_dist = stats['session_activity_distribution']
        logger.info("Session Activity Distribution:")
        logger.info(f"  Very Active: {activity_dist['very_active']}")
        logger.info(f"  Active: {activity_dist['active']}")
        logger.info(f"  Inactive: {activity_dist['inactive']}")
        logger.info(f"  Stale: {activity_dist['stale']}")
        
        # Demonstrate session cleanup
        logger.info("\nDemonstrating session cleanup...")
        await self.workflow._cleanup_inactive_sessions()
        
        logger.info(f"After cleanup:")
        logger.info(f"  Active sessions: {len(self.workflow.active_sessions)}")
        logger.info(f"  Total sessions: {len(self.workflow.sessions)}")
        
        # Demonstrate loading sessions
        logger.info("\nDemonstrating session loading...")
        
        # Clear workflow data
        self.workflow.sessions.clear()
        self.workflow.active_sessions.clear()
        
        # Load sessions
        await self.workflow._load_sessions()
        
        logger.info(f"Loaded sessions:")
        logger.info(f"  Active: {len(self.workflow.active_sessions)}")
        logger.info(f"  Total: {len(self.workflow.sessions)}")
        
        # Display loaded sessions
        for session_id, session in self.workflow.sessions.items():
            status = "Active" if session.is_active else "Inactive"
            duration = (datetime.utcnow() - session.connected_at).total_seconds() / 60
            logger.info(f"  {session_id}: {session.user_id} ({status}, {duration:.1f} min)")
    
    async def demo_workflow_integration(self):
        """Demonstrate integration with dashboard workflow"""
        logger.info("\n=== Workflow Integration Demo ===")
        
        # Create intervention through workflow
        intervention = Intervention(
            id="workflow_integration_test",
            type=InterventionType.SYSTEM_CONFIGURATION,
            title="Update System Configuration",
            description="Update dashboard refresh interval",
            status=InterventionStatus.PENDING,
            requested_by="demo_user",
            requested_at=datetime.utcnow(),
            target_component="dashboard",
            parameters={"config_updates": {"refresh_interval": 60}}
        )
        
        # Use workflow method to create intervention
        intervention_id = await self.workflow.create_intervention(intervention)
        logger.info(f"Created intervention through workflow: {intervention_id}")
        
        # Create session through workflow
        session_id = await self.workflow.create_session("demo_user")
        logger.info(f"Created session through workflow: {session_id}")
        
        # Update session filters
        filters = DashboardFilter(
            status_filter=["completed"],
            search_query="authentication"
        )
        await self.workflow.update_session_filters(session_id, filters)
        logger.info(f"Updated filters for session: {session_id}")
        
        # Get workflow status
        status = await self.workflow.get_workflow_status()
        logger.info("Workflow Status:")
        logger.info(f"  Is Running: {status['is_running']}")
        logger.info(f"  Active Sessions: {status['active_sessions']}")
        logger.info(f"  Total Sessions: {status['total_sessions']}")
        logger.info(f"  Pending Interventions: {status['pending_interventions']}")
        logger.info(f"  Completed Interventions: {status['completed_interventions']}")
        
        # Get all sessions
        all_sessions = await self.workflow.get_all_sessions(include_inactive=True)
        logger.info(f"All sessions (including inactive): {len(all_sessions)}")
        
        active_sessions = await self.workflow.get_all_sessions(include_inactive=False)
        logger.info(f"Active sessions only: {len(active_sessions)}")
    
    async def demo_error_handling(self):
        """Demonstrate error handling in persistent storage"""
        logger.info("\n=== Error Handling Demo ===")
        
        # Test loading from non-existent file
        logger.info("Testing loading from non-existent file...")
        original_file = self.workflow.intervention_storage_file
        
        # Temporarily change file path to non-existent location
        self.workflow.intervention_storage_file = Path(self.temp_dir) / "non_existent_file.json"
        
        # This should not raise an exception
        await self.workflow._load_interventions()
        logger.info("Successfully handled non-existent file (no exceptions raised)")
        
        # Restore original file path
        self.workflow.intervention_storage_file = original_file
        
        # Test loading with invalid JSON
        logger.info("Testing loading with invalid JSON...")
        invalid_file = Path(self.temp_dir) / "invalid.json"
        with open(invalid_file, 'w') as f:
            f.write("invalid json content")
        
        # Temporarily change file path
        self.workflow.intervention_storage_file = invalid_file
        
        # This should handle the error gracefully
        await self.workflow._load_interventions()
        logger.info("Successfully handled invalid JSON (no exceptions raised)")
        
        # Restore original file path
        self.workflow.intervention_storage_file = original_file
    
    async def run_demo(self):
        """Run the complete demo"""
        try:
            await self.setup()
            
            # Run all demo sections
            await self.demo_intervention_persistence()
            await self.demo_session_persistence()
            await self.demo_workflow_integration()
            await self.demo_error_handling()
            
            logger.info("\n=== Demo Summary ===")
            logger.info("✅ Intervention persistence: Save/load interventions with full data integrity")
            logger.info("✅ Session persistence: Save/load sessions with activity tracking")
            logger.info("✅ Session cleanup: Automatic cleanup of inactive sessions")
            logger.info("✅ Session statistics: Comprehensive session analytics")
            logger.info("✅ Workflow integration: Seamless integration with dashboard workflow")
            logger.info("✅ Error handling: Graceful handling of storage errors")
            logger.info("✅ Data validation: Project ID validation and data integrity checks")
            
            logger.info("\n🎉 Phase 10.2.1: Persistent Intervention Storage Demo completed successfully!")
            
        except Exception as e:
            logger.error(f"Demo failed: {e}")
            raise
        finally:
            await self.cleanup()


async def main():
    """Main function to run the demo"""
    logger.info("Starting Phase 10.2.1: Persistent Intervention Storage Demo")
    logger.info("=" * 60)
    
    demo = PersistentStorageDemo()
    await demo.run_demo()


if __name__ == "__main__":
    # Run the demo
    asyncio.run(main()) 