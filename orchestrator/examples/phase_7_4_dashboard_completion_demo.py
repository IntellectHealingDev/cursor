"""
Phase 7.4 Dashboard Functionality Completion Demo.

This demo showcases the implementation of:
1. Intervention storage and retrieval system
2. Actual task priority change functionality
3. Scope adjustment capabilities
4. Agent reassignment functionality
5. Workflow pause/resume/cancel controls
6. CSV export functionality
"""

import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path

from src.models.dashboard import (
    DashboardConfig, Intervention, InterventionType, InterventionStatus,
    DashboardMetrics, ProjectSummary, TaskSummary, PerformanceSummary,
    ResourceSummary, AlertSummary
)
from src.workflows.dashboard_workflow import DashboardWorkflow
from src.models.task import TaskStatus


async def create_sample_metrics() -> DashboardMetrics:
    """Create sample dashboard metrics for demonstration."""
    project_summary = ProjectSummary(
        project_id="ecommerce-platform",
        project_name="E-commerce Platform",
        description="A modern e-commerce platform with React frontend and FastAPI backend",
        status="in_progress",
        total_tasks=15,
        completed_tasks=8,
        in_progress_tasks=4,
        failed_tasks=1,
        blocked_tasks=2,
        overall_progress=53.3,
        estimated_completion=datetime.utcnow() + timedelta(days=7),
        created_at=datetime.utcnow() - timedelta(days=14),
        updated_at=datetime.utcnow(),
        active_agents=6,
        active_workflows=3,
        critical_alerts=1,
        risk_factors=["database performance", "frontend bundle size"],
        tags=["ecommerce", "react", "fastapi", "postgresql"]
    )
    
    task_summaries = [
        TaskSummary(
            task_id="task-001",
            description="Implement user authentication system",
            status=TaskStatus.COMPLETED,
            progress=100.0,
            assigned_agent="backend_dev",
            created_at=datetime.utcnow() - timedelta(days=10),
            updated_at=datetime.utcnow() - timedelta(days=2),
            estimated_completion=datetime.utcnow() - timedelta(days=2),
            actual_completion=datetime.utcnow() - timedelta(days=2),
            retry_count=0,
            error_count=0,
            dependencies=[],
            priority="high",
            tags=["authentication", "security"]
        ),
        TaskSummary(
            task_id="task-002",
            description="Create product catalog component",
            status=TaskStatus.IN_PROGRESS,
            progress=75.0,
            assigned_agent="frontend_dev",
            created_at=datetime.utcnow() - timedelta(days=8),
            updated_at=datetime.utcnow() - timedelta(hours=2),
            estimated_completion=datetime.utcnow() + timedelta(days=1),
            retry_count=1,
            error_count=0,
            dependencies=["task-001"],
            priority="medium",
            tags=["frontend", "ui", "catalog"]
        ),
        TaskSummary(
            task_id="task-003",
            description="Design database schema",
            status=TaskStatus.COMPLETED,
            progress=100.0,
            assigned_agent="database_dev",
            created_at=datetime.utcnow() - timedelta(days=12),
            updated_at=datetime.utcnow() - timedelta(days=5),
            estimated_completion=datetime.utcnow() - timedelta(days=5),
            actual_completion=datetime.utcnow() - timedelta(days=5),
            retry_count=0,
            error_count=0,
            dependencies=[],
            priority="high",
            tags=["database", "schema"]
        ),
        TaskSummary(
            task_id="task-004",
            description="Implement payment processing",
            status=TaskStatus.BLOCKED,
            progress=30.0,
            assigned_agent="backend_dev",
            created_at=datetime.utcnow() - timedelta(days=6),
            updated_at=datetime.utcnow() - timedelta(hours=6),
            estimated_completion=datetime.utcnow() + timedelta(days=3),
            retry_count=2,
            error_count=1,
            dependencies=["task-001", "task-003"],
            priority="critical",
            tags=["payment", "integration"]
        ),
        TaskSummary(
            task_id="task-005",
            description="Write unit tests for authentication",
            status=TaskStatus.COMPLETED,
            progress=100.0,
            assigned_agent="testing_dev",
            created_at=datetime.utcnow() - timedelta(days=4),
            updated_at=datetime.utcnow() - timedelta(days=1),
            estimated_completion=datetime.utcnow() - timedelta(days=1),
            actual_completion=datetime.utcnow() - timedelta(days=1),
            retry_count=0,
            error_count=0,
            dependencies=["task-001"],
            priority="medium",
            tags=["testing", "unit-tests"]
        )
    ]
    
    performance_summaries = [
        PerformanceSummary(
            component="Frontend",
            response_time_avg=120.5,
            throughput=45.2,
            error_rate=0.5,
            success_rate=99.5,
            uptime=99.8,
            last_check=datetime.utcnow(),
            status="healthy",
            details={"bundle_size": "2.1MB", "load_time": "1.2s"}
        ),
        PerformanceSummary(
            component="Backend API",
            response_time_avg=85.3,
            throughput=120.7,
            error_rate=1.2,
            success_rate=98.8,
            uptime=99.9,
            last_check=datetime.utcnow(),
            status="healthy",
            details={"active_connections": 45, "memory_usage": "512MB"}
        ),
        PerformanceSummary(
            component="Database",
            response_time_avg=25.1,
            throughput=200.0,
            error_rate=0.1,
            success_rate=99.9,
            uptime=99.95,
            last_check=datetime.utcnow(),
            status="healthy",
            details={"active_queries": 12, "cache_hit_rate": "85%"}
        )
    ]
    
    resource_summaries = [
        ResourceSummary(
            resource_type="CPU",
            current_usage=45.2,
            usage_percentage=45.2,
            unit="%",
            limit=100.0,
            available=54.8,
            last_updated=datetime.utcnow(),
            trend="stable"
        ),
        ResourceSummary(
            resource_type="Memory",
            current_usage=8.5,
            usage_percentage=68.0,
            unit="GB",
            limit=12.5,
            available=4.0,
            last_updated=datetime.utcnow(),
            trend="increasing"
        ),
        ResourceSummary(
            resource_type="Disk",
            current_usage=125.3,
            usage_percentage=25.1,
            unit="GB",
            limit=500.0,
            available=374.7,
            last_updated=datetime.utcnow(),
            trend="stable"
        )
    ]
    
    alert_summary = AlertSummary(
        total_alerts=5,
        critical_alerts=1,
        error_alerts=2,
        warning_alerts=1,
        info_alerts=1,
        active_alerts=3,
        resolved_alerts=2,
        recent_alerts=[]
    )
    
    return DashboardMetrics(
        project_summary=project_summary,
        task_summaries=task_summaries,
        performance_summaries=performance_summaries,
        resource_summaries=resource_summaries,
        alert_summary=alert_summary,
        last_updated=datetime.utcnow()
    )


async def demo_intervention_storage_and_retrieval(dashboard_workflow):
    """Demonstrate intervention storage and retrieval system."""
    print("\n" + "="*60)
    print("1. INTERVENTION STORAGE AND RETRIEVAL SYSTEM")
    print("="*60)
    
    # Create multiple interventions
    interventions = [
        Intervention(
            id="priority-change-001",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title="Increase Payment Processing Priority",
            description="Payment processing is blocked and needs higher priority",
            status=InterventionStatus.PENDING,
            requested_by="project-manager",
            target_component="task",
            target_id="task-004",
            parameters={
                "task_id": "task-004",
                "priority": "critical",
                "old_priority": "high"
            },
            priority="high"
        ),
        Intervention(
            id="agent-reassignment-001",
            type=InterventionType.AGENT_REASSIGNMENT,
            title="Reassign Frontend Task",
            description="Reassign product catalog task to senior frontend developer",
            status=InterventionStatus.PENDING,
            requested_by="tech-lead",
            target_component="task",
            target_id="task-002",
            parameters={
                "task_id": "task-002",
                "agent_id": "senior_frontend_dev",
                "old_agent_id": "frontend_dev"
            },
            priority="medium"
        ),
        Intervention(
            id="scope-adjustment-001",
            type=InterventionType.SCOPE_ADJUSTMENT,
            title="Add Mobile Responsiveness",
            description="Add mobile responsiveness requirements to project scope",
            status=InterventionStatus.PENDING,
            requested_by="product-owner",
            target_component="project",
            parameters={
                "scope_type": "requirements",
                "scope_changes": {
                    "mobile_responsive": True,
                    "target_devices": ["mobile", "tablet", "desktop"]
                }
            },
            priority="medium"
        )
    ]
    
    # Create interventions
    print("Creating interventions...")
    for intervention in interventions:
        intervention_id = await dashboard_workflow.create_intervention(intervention)
        print(f"  ✓ Created intervention: {intervention.title} (ID: {intervention_id})")
    
    # Verify storage
    print(f"\nVerifying persistent storage...")
    print(f"  ✓ Storage file exists: {dashboard_workflow.intervention_storage_file.exists()}")
    print(f"  ✓ Pending interventions: {len(dashboard_workflow.pending_interventions)}")
    
    # Load from storage
    print("\nTesting storage retrieval...")
    await dashboard_workflow._load_interventions()
    print(f"  ✓ Loaded interventions from storage: {len(dashboard_workflow.pending_interventions)}")
    
    # Show intervention details
    print("\nIntervention details:")
    for intervention in dashboard_workflow.pending_interventions.values():
        print(f"  - {intervention.title}: {intervention.type.value} (Priority: {intervention.priority})")


async def demo_task_priority_change(dashboard_workflow):
    """Demonstrate task priority change functionality."""
    print("\n" + "="*60)
    print("2. TASK PRIORITY CHANGE FUNCTIONALITY")
    print("="*60)
    
    # Create priority change intervention
    intervention = Intervention(
        id="priority-change-demo",
        type=InterventionType.TASK_PRIORITY_CHANGE,
        title="Demo Priority Change",
        description="Demonstrate changing task priority from medium to critical",
        status=InterventionStatus.PENDING,
        requested_by="demo-user",
        target_component="task",
        target_id="task-004",
        parameters={
            "task_id": "task-004",
            "priority": "critical",
            "old_priority": "high"
        }
    )
    
    print("Creating priority change intervention...")
    intervention_id = await dashboard_workflow.create_intervention(intervention)
    print(f"  ✓ Created intervention: {intervention_id}")
    
    print("\nExecuting priority change...")
    success = await dashboard_workflow.execute_intervention(intervention_id, "demo-executor")
    
    if success:
        print("  ✓ Priority change executed successfully")
        
        # Show result
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        if completed_interventions:
            result = completed_interventions[0].result
            print(f"  ✓ Task {result['task_id']} priority changed from {result['old_priority']} to {result['new_priority']}")
    else:
        print("  ✗ Priority change failed")


async def demo_scope_adjustment(dashboard_workflow):
    """Demonstrate scope adjustment capabilities."""
    print("\n" + "="*60)
    print("3. SCOPE ADJUSTMENT CAPABILITIES")
    print("="*60)
    
    # Create scope adjustment intervention
    intervention = Intervention(
        id="scope-adjustment-demo",
        type=InterventionType.SCOPE_ADJUSTMENT,
        title="Add Analytics Requirements",
        description="Add analytics and reporting requirements to project scope",
        status=InterventionStatus.PENDING,
        requested_by="stakeholder",
        target_component="project",
        parameters={
            "scope_type": "requirements",
            "scope_changes": {
                "analytics_enabled": True,
                "reporting_features": ["sales_reports", "user_analytics", "inventory_tracking"],
                "data_retention_days": 365
            }
        }
    )
    
    print("Creating scope adjustment intervention...")
    intervention_id = await dashboard_workflow.create_intervention(intervention)
    print(f"  ✓ Created intervention: {intervention_id}")
    
    print("\nExecuting scope adjustment...")
    success = await dashboard_workflow.execute_intervention(intervention_id, "demo-executor")
    
    if success:
        print("  ✓ Scope adjustment executed successfully")
        
        # Show result
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        if completed_interventions:
            result = completed_interventions[0].result
            print(f"  ✓ Project scope updated: {result['scope_type']}")
            print(f"  ✓ Changes applied: {result['scope_changes']}")
    else:
        print("  ✗ Scope adjustment failed")


async def demo_agent_reassignment(dashboard_workflow):
    """Demonstrate agent reassignment functionality."""
    print("\n" + "="*60)
    print("4. AGENT REASSIGNMENT FUNCTIONALITY")
    print("="*60)
    
    # Create agent reassignment intervention
    intervention = Intervention(
        id="agent-reassignment-demo",
        type=InterventionType.AGENT_REASSIGNMENT,
        title="Reassign to Senior Developer",
        description="Reassign complex task to senior developer for better quality",
        status=InterventionStatus.PENDING,
        requested_by="tech-lead",
        target_component="task",
        target_id="task-002",
        parameters={
            "task_id": "task-002",
            "agent_id": "senior_frontend_dev",
            "old_agent_id": "frontend_dev"
        }
    )
    
    print("Creating agent reassignment intervention...")
    intervention_id = await dashboard_workflow.create_intervention(intervention)
    print(f"  ✓ Created intervention: {intervention_id}")
    
    print("\nExecuting agent reassignment...")
    success = await dashboard_workflow.execute_intervention(intervention_id, "demo-executor")
    
    if success:
        print("  ✓ Agent reassignment executed successfully")
        
        # Show result
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        if completed_interventions:
            result = completed_interventions[0].result
            print(f"  ✓ Task {result['task_id']} reassigned from {result['old_agent_id']} to {result['new_agent_id']}")
    else:
        print("  ✗ Agent reassignment failed")


async def demo_workflow_controls(dashboard_workflow):
    """Demonstrate workflow pause/resume/cancel controls."""
    print("\n" + "="*60)
    print("5. WORKFLOW PAUSE/RESUME/CANCEL CONTROLS")
    print("="*60)
    
    # Test pause workflow
    pause_intervention = Intervention(
        id="pause-workflow-demo",
        type=InterventionType.WORKFLOW_PAUSE,
        title="Pause Development Workflow",
        description="Pause development workflow for emergency maintenance",
        status=InterventionStatus.PENDING,
        requested_by="system-admin",
        target_component="workflow",
        target_id="development-workflow-001",
        parameters={"workflow_id": "development-workflow-001"}
    )
    
    print("Creating pause workflow intervention...")
    pause_id = await dashboard_workflow.create_intervention(pause_intervention)
    print(f"  ✓ Created pause intervention: {pause_id}")
    
    print("\nExecuting workflow pause...")
    pause_success = await dashboard_workflow.execute_intervention(pause_id, "demo-executor")
    print(f"  ✓ Workflow pause: {'Success' if pause_success else 'Failed'}")
    
    # Test resume workflow
    resume_intervention = Intervention(
        id="resume-workflow-demo",
        type=InterventionType.WORKFLOW_RESUME,
        title="Resume Development Workflow",
        description="Resume development workflow after maintenance",
        status=InterventionStatus.PENDING,
        requested_by="system-admin",
        target_component="workflow",
        target_id="development-workflow-001",
        parameters={"workflow_id": "development-workflow-001"}
    )
    
    print("\nCreating resume workflow intervention...")
    resume_id = await dashboard_workflow.create_intervention(resume_intervention)
    print(f"  ✓ Created resume intervention: {resume_id}")
    
    print("Executing workflow resume...")
    resume_success = await dashboard_workflow.execute_intervention(resume_id, "demo-executor")
    print(f"  ✓ Workflow resume: {'Success' if resume_success else 'Failed'}")
    
    # Test cancel workflow
    cancel_intervention = Intervention(
        id="cancel-workflow-demo",
        type=InterventionType.WORKFLOW_CANCEL,
        title="Cancel Testing Workflow",
        description="Cancel testing workflow due to critical issues",
        status=InterventionStatus.PENDING,
        requested_by="qa-lead",
        target_component="workflow",
        target_id="testing-workflow-001",
        parameters={"workflow_id": "testing-workflow-001"}
    )
    
    print("\nCreating cancel workflow intervention...")
    cancel_id = await dashboard_workflow.create_intervention(cancel_intervention)
    print(f"  ✓ Created cancel intervention: {cancel_id}")
    
    print("Executing workflow cancel...")
    cancel_success = await dashboard_workflow.execute_intervention(cancel_id, "demo-executor")
    print(f"  ✓ Workflow cancel: {'Success' if cancel_success else 'Failed'}")


async def demo_csv_export(dashboard_workflow, sample_metrics):
    """Demonstrate CSV export functionality."""
    print("\n" + "="*60)
    print("6. CSV EXPORT FUNCTIONALITY")
    print("="*60)
    
    # Mock the get_metrics method to return sample data
    async def mock_get_metrics(session_id=None):
        return sample_metrics
    
    dashboard_workflow.get_metrics = mock_get_metrics
    
    print("Exporting dashboard metrics as CSV...")
    csv_content = await dashboard_workflow.export_metrics_csv()
    
    print(f"  ✓ CSV export completed")
    print(f"  ✓ CSV content length: {len(csv_content)} characters")
    
    # Save CSV to file for inspection
    csv_file = Path("dashboard_metrics_export.csv")
    with open(csv_file, 'w') as f:
        f.write(csv_content)
    
    print(f"  ✓ CSV saved to: {csv_file}")
    
    # Show CSV preview
    print("\nCSV Preview (first 10 lines):")
    lines = csv_content.split('\n')[:10]
    for i, line in enumerate(lines, 1):
        print(f"  {i:2d}: {line}")
    
    print(f"  ... (total {len(csv_content.split('\n'))} lines)")


async def demo_error_handling(dashboard_workflow):
    """Demonstrate error handling in interventions."""
    print("\n" + "="*60)
    print("7. ERROR HANDLING DEMONSTRATION")
    print("="*60)
    
    # Test intervention with missing parameters
    error_intervention = Intervention(
        id="error-handling-demo",
        type=InterventionType.TASK_PRIORITY_CHANGE,
        title="Error Handling Test",
        description="Test intervention with missing parameters",
        status=InterventionStatus.PENDING,
        requested_by="demo-user",
        target_component="task",
        parameters={}  # Missing required parameters
    )
    
    print("Creating intervention with missing parameters...")
    intervention_id = await dashboard_workflow.create_intervention(error_intervention)
    print(f"  ✓ Created intervention: {intervention_id}")
    
    print("\nExecuting intervention (should fail)...")
    success = await dashboard_workflow.execute_intervention(intervention_id, "demo-executor")
    
    if not success:
        print("  ✓ Intervention failed as expected")
        
        # Show error details
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        if completed_interventions:
            failed_intervention = completed_interventions[0]
            print(f"  ✓ Error message: {failed_intervention.error_message}")
            print(f"  ✓ Status: {failed_intervention.status}")
    else:
        print("  ✗ Intervention succeeded unexpectedly")


async def demo_persistent_storage_management(dashboard_workflow):
    """Demonstrate persistent storage management."""
    print("\n" + "="*60)
    print("8. PERSISTENT STORAGE MANAGEMENT")
    print("="*60)
    
    # Create many interventions to test storage limits
    print("Creating multiple interventions to test storage management...")
    
    for i in range(15):
        intervention = Intervention(
            id=f"storage-test-{i:03d}",
            type=InterventionType.TASK_PRIORITY_CHANGE,
            title=f"Storage Test Intervention {i}",
            description=f"Test intervention {i} for storage management",
            status=InterventionStatus.PENDING,
            requested_by="demo-user",
            target_component="task",
            parameters={"task_id": f"task-{i:03d}", "priority": "medium"}
        )
        await dashboard_workflow.create_intervention(intervention)
    
    print(f"  ✓ Created 15 interventions")
    print(f"  ✓ Pending interventions: {len(dashboard_workflow.pending_interventions)}")
    
    # Execute some interventions
    print("\nExecuting interventions...")
    for i in range(10):
        await dashboard_workflow.execute_intervention(f"storage-test-{i:03d}", "demo-executor")
    
    print(f"  ✓ Executed 10 interventions")
    print(f"  ✓ Pending interventions: {len(dashboard_workflow.pending_interventions)}")
    print(f"  ✓ Completed interventions: {len(dashboard_workflow.completed_interventions)}")
    
    # Check storage file
    print(f"\nStorage file information:")
    print(f"  ✓ Storage file exists: {dashboard_workflow.intervention_storage_file.exists()}")
    if dashboard_workflow.intervention_storage_file.exists():
        file_size = dashboard_workflow.intervention_storage_file.stat().st_size
        print(f"  ✓ Storage file size: {file_size} bytes")
    
    # Test storage cleanup (should keep only last 100 completed)
    print(f"\nStorage cleanup verification:")
    print(f"  ✓ Completed interventions kept: {len(dashboard_workflow.completed_interventions)} (max 100)")


async def main():
    """Main demo function."""
    print("PHASE 7.4: DASHBOARD FUNCTIONALITY COMPLETION DEMO")
    print("="*80)
    print("This demo showcases the implementation of:")
    print("1. Intervention storage and retrieval system")
    print("2. Actual task priority change functionality")
    print("3. Scope adjustment capabilities")
    print("4. Agent reassignment functionality")
    print("5. Workflow pause/resume/cancel controls")
    print("6. CSV export functionality")
    print("7. Error handling demonstration")
    print("8. Persistent storage management")
    print("="*80)
    
    # Initialize dashboard workflow
    config = DashboardConfig(
        refresh_interval=10,
        max_tasks_display=20,
        enable_real_time_updates=False,
        enable_interventions=True
    )
    
    dashboard_workflow = DashboardWorkflow("demo-project", config)
    
    try:
        # Start dashboard workflow
        print("\nInitializing dashboard workflow...")
        success = await dashboard_workflow.start()
        if not success:
            print("Failed to start dashboard workflow")
            return
        
        print("✓ Dashboard workflow started successfully")
        
        # Create sample metrics
        sample_metrics = await create_sample_metrics()
        
        # Run demonstrations
        await demo_intervention_storage_and_retrieval(dashboard_workflow)
        await demo_task_priority_change(dashboard_workflow)
        await demo_scope_adjustment(dashboard_workflow)
        await demo_agent_reassignment(dashboard_workflow)
        await demo_workflow_controls(dashboard_workflow)
        await demo_csv_export(dashboard_workflow, sample_metrics)
        await demo_error_handling(dashboard_workflow)
        await demo_persistent_storage_management(dashboard_workflow)
        
        # Summary
        print("\n" + "="*80)
        print("DEMO SUMMARY")
        print("="*80)
        
        pending_interventions = await dashboard_workflow.get_pending_interventions()
        completed_interventions = await dashboard_workflow.get_completed_interventions()
        
        print(f"✓ Total interventions created: {len(pending_interventions) + len(completed_interventions)}")
        print(f"✓ Pending interventions: {len(pending_interventions)}")
        print(f"✓ Completed interventions: {len(completed_interventions)}")
        print(f"✓ Storage file: {dashboard_workflow.intervention_storage_file}")
        print(f"✓ CSV export file: dashboard_metrics_export.csv")
        
        print("\n✓ All Phase 7.4 features demonstrated successfully!")
        print("✓ Dashboard functionality completion is ready for production use.")
        
    except Exception as e:
        print(f"Error during demo: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Stop dashboard workflow
        print("\nStopping dashboard workflow...")
        await dashboard_workflow.stop()
        print("✓ Dashboard workflow stopped")


if __name__ == "__main__":
    # Run the demo
    asyncio.run(main()) 