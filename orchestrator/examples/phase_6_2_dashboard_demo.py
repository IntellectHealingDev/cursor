"""
Phase 6.2 Dashboard Demo

This script demonstrates the project dashboard functionality
by creating a mock project with various tasks, alerts, and interventions.
"""

import asyncio
import uvicorn
from datetime import datetime, timedelta
from pathlib import Path
import sys

# Add the orchestrator src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from models.dashboard import (
    DashboardConfig, DashboardMetrics, ProjectSummary, TaskSummary,
    PerformanceSummary, ResourceSummary, AlertSummary, Intervention,
    InterventionType, InterventionStatus
)
from models.task import TaskStatus
from models.monitoring import Alert, AlertSeverity
from agents.dashboard_agent import DashboardAgent
from workflows.dashboard_workflow import DashboardWorkflow
from web.dashboard_server import DashboardServer


class MockDataGenerator:
    """Generate mock data for the dashboard demo."""
    
    @staticmethod
    def create_mock_project_summary() -> ProjectSummary:
        """Create a mock project summary."""
        return ProjectSummary(
            project_id="demo-project",
            project_name="E-commerce Platform",
            description="A modern e-commerce platform with React frontend and FastAPI backend",
            status="active",
            total_tasks=25,
            completed_tasks=12,
            in_progress_tasks=8,
            failed_tasks=2,
            blocked_tasks=3,
            overall_progress=48.0,
            estimated_completion=datetime.utcnow() + timedelta(days=14),
            created_at=datetime.utcnow() - timedelta(days=7),
            updated_at=datetime.utcnow(),
            active_agents=5,
            active_workflows=3,
            critical_alerts=1,
            risk_factors=["High complexity backend integration", "Third-party payment API dependency"],
            tags=["e-commerce", "react", "fastapi", "postgresql"]
        )
    
    @staticmethod
    def create_mock_task_summaries() -> list[TaskSummary]:
        """Create mock task summaries."""
        tasks = [
            TaskSummary(
                task_id="task-001",
                description="Design user authentication system",
                status=TaskStatus.COMPLETED,
                progress=100.0,
                assigned_agent="auth-agent",
                created_at=datetime.utcnow() - timedelta(days=6),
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
                description="Implement product catalog API",
                status=TaskStatus.IN_PROGRESS,
                progress=75.0,
                assigned_agent="backend-agent",
                created_at=datetime.utcnow() - timedelta(days=5),
                updated_at=datetime.utcnow() - timedelta(hours=2),
                estimated_completion=datetime.utcnow() + timedelta(days=1),
                retry_count=1,
                error_count=0,
                dependencies=["task-001"],
                priority="high",
                tags=["api", "backend", "catalog"]
            ),
            TaskSummary(
                task_id="task-003",
                description="Create React product listing component",
                status=TaskStatus.IN_PROGRESS,
                progress=60.0,
                assigned_agent="frontend-agent",
                created_at=datetime.utcnow() - timedelta(days=4),
                updated_at=datetime.utcnow() - timedelta(hours=1),
                estimated_completion=datetime.utcnow() + timedelta(days=2),
                retry_count=2,
                error_count=1,
                dependencies=["task-002"],
                priority="medium",
                tags=["react", "frontend", "ui"]
            ),
            TaskSummary(
                task_id="task-004",
                description="Integrate payment gateway",
                status=TaskStatus.FAILED,
                progress=30.0,
                assigned_agent="integration-agent",
                created_at=datetime.utcnow() - timedelta(days=3),
                updated_at=datetime.utcnow() - timedelta(hours=3),
                estimated_completion=datetime.utcnow() + timedelta(days=3),
                retry_count=3,
                error_count=2,
                dependencies=["task-001"],
                priority="critical",
                tags=["payment", "integration", "stripe"]
            ),
            TaskSummary(
                task_id="task-005",
                description="Set up PostgreSQL database",
                status=TaskStatus.COMPLETED,
                progress=100.0,
                assigned_agent="database-agent",
                created_at=datetime.utcnow() - timedelta(days=7),
                updated_at=datetime.utcnow() - timedelta(days=6),
                estimated_completion=datetime.utcnow() - timedelta(days=6),
                actual_completion=datetime.utcnow() - timedelta(days=6),
                retry_count=0,
                error_count=0,
                dependencies=[],
                priority="high",
                tags=["database", "postgresql", "setup"]
            )
        ]
        return tasks
    
    @staticmethod
    def create_mock_performance_summaries() -> list[PerformanceSummary]:
        """Create mock performance summaries."""
        return [
            PerformanceSummary(
                component="orchestrator",
                response_time_avg=150.0,
                throughput=25.0,
                error_rate=0.02,
                success_rate=0.98,
                uptime=604800.0,  # 7 days
                last_check=datetime.utcnow(),
                status="healthy",
                details={"active_workflows": 3, "total_agents": 5}
            ),
            PerformanceSummary(
                component="agent",
                response_time_avg=200.0,
                throughput=15.0,
                error_rate=0.05,
                success_rate=0.95,
                uptime=604800.0,
                last_check=datetime.utcnow(),
                status="healthy",
                details={"active_agents": 5, "idle_agents": 2}
            ),
            PerformanceSummary(
                component="workflow",
                response_time_avg=300.0,
                throughput=10.0,
                error_rate=0.08,
                success_rate=0.92,
                uptime=604800.0,
                last_check=datetime.utcnow(),
                status="degraded",
                details={"active_workflows": 3, "failed_workflows": 1}
            ),
            PerformanceSummary(
                component="mcp_server",
                response_time_avg=100.0,
                throughput=50.0,
                error_rate=0.01,
                success_rate=0.99,
                uptime=604800.0,
                last_check=datetime.utcnow(),
                status="healthy",
                details={"active_servers": 4, "total_requests": 1250}
            )
        ]
    
    @staticmethod
    def create_mock_resource_summaries() -> list[ResourceSummary]:
        """Create mock resource summaries."""
        return [
            ResourceSummary(
                resource_type="cpu",
                current_usage=45.2,
                usage_percentage=45.2,
                unit="%",
                limit=100.0,
                available=54.8,
                last_updated=datetime.utcnow(),
                trend="stable"
            ),
            ResourceSummary(
                resource_type="memory",
                current_usage=2.8,
                usage_percentage=70.0,
                unit="GB",
                limit=4.0,
                available=1.2,
                last_updated=datetime.utcnow(),
                trend="increasing"
            ),
            ResourceSummary(
                resource_type="disk",
                current_usage=15.5,
                usage_percentage=31.0,
                unit="GB",
                limit=50.0,
                available=34.5,
                last_updated=datetime.utcnow(),
                trend="stable"
            ),
            ResourceSummary(
                resource_type="llm_tokens",
                current_usage=12500,
                usage_percentage=25.0,
                unit="tokens",
                limit=50000,
                available=37500,
                last_updated=datetime.utcnow(),
                trend="decreasing"
            ),
            ResourceSummary(
                resource_type="docker_containers",
                current_usage=8,
                usage_percentage=80.0,
                unit="containers",
                limit=10,
                available=2,
                last_updated=datetime.utcnow(),
                trend="stable"
            )
        ]
    
    @staticmethod
    def create_mock_alerts() -> list[Alert]:
        """Create mock alerts."""
        return [
            Alert(
                id="alert-001",
                title="Payment Integration Failed",
                message="Failed to connect to Stripe API after 3 attempts",
                severity=AlertSeverity.CRITICAL,
                status="active",
                component="integration-agent",
                source_id="task-004",
                created_at=datetime.utcnow() - timedelta(hours=3),
                tags=["payment", "stripe", "integration"]
            ),
            Alert(
                id="alert-002",
                title="High Memory Usage",
                message="Memory usage has exceeded 70% threshold",
                severity=AlertSeverity.WARNING,
                status="active",
                component="system",
                created_at=datetime.utcnow() - timedelta(hours=1),
                tags=["memory", "performance"]
            ),
            Alert(
                id="alert-003",
                title="Database Connection Slow",
                message="Database response time has increased by 50%",
                severity=AlertSeverity.ERROR,
                status="acknowledged",
                component="database",
                created_at=datetime.utcnow() - timedelta(hours=2),
                acknowledged_at=datetime.utcnow() - timedelta(minutes=30),
                acknowledged_by="admin",
                tags=["database", "performance"]
            )
        ]
    
    @staticmethod
    def create_mock_interventions() -> list[Intervention]:
        """Create mock interventions."""
        return [
            Intervention(
                id="intervention-001",
                type=InterventionType.TASK_PRIORITY_CHANGE,
                title="Increase Payment Integration Priority",
                description="Payment integration is critical for project completion",
                status=InterventionStatus.COMPLETED,
                requested_by="project-manager",
                requested_at=datetime.utcnow() - timedelta(hours=4),
                completed_at=datetime.utcnow() - timedelta(hours=3),
                completed_by="admin",
                target_component="task",
                target_id="task-004",
                parameters={"task_id": "task-004", "priority": "critical"},
                priority="high",
                tags=["payment", "priority"]
            ),
            Intervention(
                id="intervention-002",
                type=InterventionType.AGENT_REASSIGNMENT,
                title="Reassign Payment Integration Task",
                description="Current agent is struggling with payment integration",
                status=InterventionStatus.PENDING,
                requested_by="system",
                requested_at=datetime.utcnow() - timedelta(hours=2),
                target_component="task",
                target_id="task-004",
                parameters={"task_id": "task-004", "agent_id": "senior-integration-agent"},
                priority="high",
                tags=["reassignment", "payment"]
            ),
            Intervention(
                id="intervention-003",
                type=InterventionType.SCOPE_ADJUSTMENT,
                title="Add Payment Fallback Option",
                description="Add PayPal as fallback payment option",
                status=InterventionStatus.IN_PROGRESS,
                requested_by="product-owner",
                requested_at=datetime.utcnow() - timedelta(hours=1),
                target_component="project",
                parameters={"scope_changes": {"add_paypal": True}},
                priority="medium",
                tags=["scope", "payment", "paypal"]
            )
        ]


class MockDashboardAgent(DashboardAgent):
    """Mock dashboard agent that uses generated data instead of real sources."""
    
    def __init__(self, project_id: str, config: DashboardConfig):
        super().__init__(project_id, config)
        self.mock_data_generator = MockDataGenerator()
    
    async def initialize(self):
        """Initialize with mock data."""
        # Don't initialize real dependencies
        return True
    
    async def refresh_metrics(self) -> DashboardMetrics:
        """Refresh metrics with mock data."""
        try:
            # Generate mock data
            project_summary = self.mock_data_generator.create_mock_project_summary()
            task_summaries = self.mock_data_generator.create_mock_task_summaries()
            performance_summaries = self.mock_data_generator.create_mock_performance_summaries()
            resource_summaries = self.mock_data_generator.create_mock_resource_summaries()
            alerts = self.mock_data_generator.create_mock_alerts()
            
            # Create alert summary
            alert_summary = AlertSummary(
                total_alerts=len(alerts),
                critical_alerts=len([a for a in alerts if a.severity == AlertSeverity.CRITICAL]),
                error_alerts=len([a for a in alerts if a.severity == AlertSeverity.ERROR]),
                warning_alerts=len([a for a in alerts if a.severity == AlertSeverity.WARNING]),
                info_alerts=len([a for a in alerts if a.severity == AlertSeverity.INFO]),
                active_alerts=len([a for a in alerts if a.status == "active"]),
                resolved_alerts=len([a for a in alerts if a.status == "resolved"]),
                recent_alerts=alerts
            )
            
            # Create system health (simplified)
            system_health = []
            
            # Update metrics
            self.state.metrics = DashboardMetrics(
                project_summary=project_summary,
                task_summaries=task_summaries,
                performance_summaries=performance_summaries,
                resource_summaries=resource_summaries,
                alert_summary=alert_summary,
                recent_interventions=[],
                system_health=system_health,
                last_updated=datetime.utcnow()
            )
            
            return self.state.metrics
            
        except Exception as e:
            print(f"Error refreshing metrics: {e}")
            raise


class MockDashboardWorkflow(DashboardWorkflow):
    """Mock dashboard workflow that uses mock agent."""
    
    def __init__(self, project_id: str, config: DashboardConfig):
        super().__init__(project_id, config)
        self.dashboard_agent = MockDashboardAgent(project_id, config)
    
    async def start(self):
        """Start the workflow with mock data."""
        try:
            # Initialize mock agent
            success = await self.dashboard_agent.initialize()
            if not success:
                raise Exception("Failed to initialize mock dashboard agent")
            
            # Start metrics update loop
            self.is_running = True
            self.update_task = asyncio.create_task(self._metrics_update_loop())
            
            print("Mock Dashboard Workflow started successfully")
            return True
            
        except Exception as e:
            print(f"Failed to start Mock Dashboard Workflow: {e}")
            return False


class MockDashboardServer(DashboardServer):
    """Mock dashboard server that uses mock workflow."""
    
    def __init__(self, project_id: str, config: DashboardConfig):
        super().__init__(project_id, config)
        self.dashboard_workflow = MockDashboardWorkflow(project_id, config)


async def run_demo():
    """Run the dashboard demo."""
    print("🚀 Starting OrchestratorAI Project Dashboard Demo")
    print("=" * 60)
    
    # Create dashboard configuration
    config = DashboardConfig(
        refresh_interval=30,
        max_tasks_display=10,
        max_alerts_display=5,
        max_interventions_display=5,
        enable_real_time_updates=True,
        enable_export=True,
        enable_interventions=True,
        theme="light",
        language="en"
    )
    
    try:
        # Create and start dashboard server
        dashboard_server = MockDashboardServer("demo-project", config)
        
        # Start the dashboard workflow
        success = await dashboard_server.start()
        if not success:
            print("❌ Failed to start dashboard server")
            return 1
        
        print("✅ Dashboard server started successfully")
        print("📊 Project: E-commerce Platform Demo")
        print("🌐 Server URL: http://localhost:8080")
        print("⏱️  Refresh interval: 30 seconds")
        print("🔗 Real-time updates: Enabled")
        print("🎛️  Interventions: Enabled")
        print()
        print("📋 Demo Features:")
        print("  • Real-time project progress tracking")
        print("  • Task status and performance monitoring")
        print("  • System resource usage visualization")
        print("  • Alert management and intervention capabilities")
        print("  • WebSocket-based real-time updates")
        print("  • Interactive intervention creation and execution")
        print()
        print("🎯 Sample Data:")
        print("  • 25 total tasks (12 completed, 8 in progress)")
        print("  • 3 active alerts (1 critical, 1 error, 1 warning)")
        print("  • 3 interventions (1 completed, 1 pending, 1 in progress)")
        print("  • Performance metrics for 4 system components")
        print("  • Resource usage for 5 resource types")
        print()
        print("💡 Try these features:")
        print("  • Filter tasks by status or search for specific tasks")
        print("  • Create new interventions using the 'New' button")
        print("  • Execute pending interventions")
        print("  • Export metrics using the API endpoint")
        print("  • Monitor real-time updates via WebSocket")
        print()
        print("🛑 Press Ctrl+C to stop the demo")
        print("=" * 60)
        
        # Run the FastAPI server
        app = dashboard_server.get_app()
        
        # Configure uvicorn
        uvicorn_config = {
            "app": app,
            "host": "0.0.0.0",
            "port": 8080,
            "log_level": "info",
            "reload": False,
            "access_log": True
        }
        
        # Start the server
        uvicorn.run(**uvicorn_config)
        
    except KeyboardInterrupt:
        print("\n🛑 Received interrupt signal, shutting down...")
    except Exception as e:
        print(f"❌ Error running dashboard demo: {e}")
        return 1
    finally:
        # Cleanup
        try:
            await dashboard_server.stop()
            print("✅ Dashboard server stopped")
        except Exception as e:
            print(f"⚠️  Error during shutdown: {e}")
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(run_demo())
    sys.exit(exit_code) 