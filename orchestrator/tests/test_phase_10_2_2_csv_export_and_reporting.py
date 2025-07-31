"""
Tests for Phase 10.2.2: CSV Export and Reporting

This module contains comprehensive tests for the CSV export and reporting
functionality implemented in Phase 10.2.2.
"""

import pytest
import asyncio
import json
import csv
import io
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any

from src.models.dashboard import DashboardConfig, DashboardMetrics
from src.models.reporting import (
    ReportRequest, ReportType, ReportFormat, ReportPeriod, ReportStatus,
    TaskAnalysisReport, PerformanceAnalysisReport, ResourceUsageReport,
    AlertAnalysisReport, InterventionAnalysisReport, CostAnalysisReport,
    AgentPerformanceReport, WorkflowEfficiencyReport, ComprehensiveReport
)
from src.workflows.dashboard_workflow import DashboardWorkflow
from src.agents.reporting_engine import ReportingEngine
from src.agents.dashboard_agent import DashboardAgent


class TestPhase1022CSVExportAndReporting:
    """Test class for Phase 10.2.2 CSV Export and Reporting functionality."""
    
    @pytest.fixture
    async def dashboard_workflow(self):
        """Create a dashboard workflow for testing."""
        config = DashboardConfig(
            refresh_interval=30,
            max_tasks_display=50,
            enable_export=True,
            enable_interventions=True
        )
        
        workflow = DashboardWorkflow("test-project", config)
        success = await workflow.start()
        assert success, "Failed to start dashboard workflow"
        
        yield workflow
        
        await workflow.stop()
    
    @pytest.fixture
    async def reporting_engine(self):
        """Create a reporting engine for testing."""
        engine = ReportingEngine("test-project")
        success = await engine.start()
        assert success, "Failed to start reporting engine"
        
        yield engine
        
        await engine.stop()
    
    @pytest.fixture
    def sample_metrics(self):
        """Create sample metrics for testing."""
        from src.models.dashboard import (
            ProjectSummary, TaskSummary, PerformanceSummary, ResourceSummary,
            AlertSummary, DashboardMetrics
        )
        from src.models.task import TaskStatus
        
        # Create sample project summary
        project_summary = ProjectSummary(
            project_id="test-project",
            project_name="Test Project",
            description="Test project for Phase 10.2.2",
            status="in_progress",
            total_tasks=50,
            completed_tasks=30,
            in_progress_tasks=15,
            failed_tasks=3,
            blocked_tasks=2,
            overall_progress=60.0,
            created_at=datetime.utcnow() - timedelta(days=7),
            updated_at=datetime.utcnow(),
            active_agents=5,
            active_workflows=2,
            critical_alerts=1
        )
        
        # Create sample task summaries
        task_summaries = [
            TaskSummary(
                task_id="task-001",
                description="Test task 1",
                status=TaskStatus.COMPLETED,
                progress=100.0,
                assigned_agent="agent-1",
                created_at=datetime.utcnow() - timedelta(hours=2),
                updated_at=datetime.utcnow() - timedelta(hours=1),
                priority="high",
                retry_count=0,
                error_count=0
            ),
            TaskSummary(
                task_id="task-002",
                description="Test task 2",
                status=TaskStatus.IN_PROGRESS,
                progress=75.0,
                assigned_agent="agent-2",
                created_at=datetime.utcnow() - timedelta(hours=1),
                updated_at=datetime.utcnow(),
                priority="medium",
                retry_count=1,
                error_count=0
            ),
            TaskSummary(
                task_id="task-003",
                description="Test task 3",
                status=TaskStatus.FAILED,
                progress=25.0,
                assigned_agent="agent-1",
                created_at=datetime.utcnow() - timedelta(hours=3),
                updated_at=datetime.utcnow() - timedelta(minutes=30),
                priority="low",
                retry_count=3,
                error_count=2
            )
        ]
        
        # Create sample performance summaries
        performance_summaries = [
            PerformanceSummary(
                component="orchestrator",
                response_time_avg=120.0,
                throughput=150.0,
                error_rate=1.5,
                success_rate=98.5,
                last_check=datetime.utcnow(),
                status="healthy"
            ),
            PerformanceSummary(
                component="agent",
                response_time_avg=80.0,
                throughput=200.0,
                error_rate=2.0,
                success_rate=98.0,
                last_check=datetime.utcnow(),
                status="healthy"
            )
        ]
        
        # Create sample resource summaries
        resource_summaries = [
            ResourceSummary(
                resource_type="CPU",
                current_usage=45.0,
                usage_percentage=45.0,
                unit="%",
                limit=100.0,
                available=55.0,
                last_updated=datetime.utcnow(),
                trend="stable"
            ),
            ResourceSummary(
                resource_type="Memory",
                current_usage=2.5,
                usage_percentage=62.5,
                unit="GB",
                limit=4.0,
                available=1.5,
                last_updated=datetime.utcnow(),
                trend="increasing"
            )
        ]
        
        # Create sample alert summary
        alert_summary = AlertSummary(
            total_alerts=8,
            critical_alerts=1,
            error_alerts=2,
            warning_alerts=4,
            info_alerts=1,
            active_alerts=3
        )
        
        return DashboardMetrics(
            project_summary=project_summary,
            task_summaries=task_summaries,
            performance_summaries=performance_summaries,
            resource_summaries=resource_summaries,
            alert_summary=alert_summary,
            recent_interventions=[]
        )
    
    @pytest.mark.asyncio
    async def test_enhanced_csv_export(self, dashboard_workflow, sample_metrics):
        """Test enhanced CSV export functionality."""
        # Mock the metrics
        dashboard_workflow.dashboard_agent.state.metrics = sample_metrics
        
        # Test CSV export via dashboard agent
        csv_content = await dashboard_workflow.dashboard_agent.export_metrics("csv")
        
        # Verify CSV content
        assert csv_content is not None
        assert len(csv_content) > 0
        
        # Check that CSV contains expected sections
        assert "Project Summary" in csv_content
        assert "Task Details" in csv_content
        assert "Performance Metrics" in csv_content
        assert "Resource Usage" in csv_content
        assert "Alert Summary" in csv_content
        
        # Check that CSV contains project data
        assert "test-project" in csv_content
        assert "Test Project" in csv_content
        assert "task-001" in csv_content
        assert "task-002" in csv_content
        assert "task-003" in csv_content
        
        # Verify CSV format
        lines = csv_content.split('\n')
        assert len(lines) > 10  # Should have multiple lines
        
        # Check headers
        assert "Task ID" in csv_content
        assert "Description" in csv_content
        assert "Status" in csv_content
        assert "Progress" in csv_content
        assert "Assigned Agent" in csv_content
        assert "Priority" in csv_content
        
        # Test CSV export via dashboard workflow
        workflow_csv = await dashboard_workflow.export_metrics_csv()
        assert workflow_csv is not None
        assert len(workflow_csv) > 0
        assert "Project Summary" in workflow_csv
    
    @pytest.mark.asyncio
    async def test_reporting_engine_initialization(self, reporting_engine):
        """Test reporting engine initialization."""
        assert reporting_engine.project_id == "test-project"
        assert reporting_engine.is_running is True
        assert len(reporting_engine.active_jobs) == 0
        assert len(reporting_engine.report_history) == 0
    
    @pytest.mark.asyncio
    async def test_report_generation(self, reporting_engine):
        """Test report generation functionality."""
        # Create a report request
        request = ReportRequest(
            report_type=ReportType.TASK_ANALYSIS,
            format=ReportFormat.JSON,
            period=ReportPeriod.DAILY,
            include_recommendations=True,
            include_forecasts=False
        )
        
        # Generate report
        job_id = await reporting_engine.generate_report(request, "test_user")
        assert job_id is not None
        assert job_id in reporting_engine.active_jobs
        
        # Wait for completion
        await asyncio.sleep(3)
        
        # Check job status
        job = await reporting_engine.get_job_status(job_id)
        assert job is not None
        assert job.job_id == job_id
        assert job.request.report_type == ReportType.TASK_ANALYSIS
        
        # Get result
        result = await reporting_engine.get_job_result(job_id)
        assert result is not None
        assert "report" in result
        assert "metadata" in result
        
        # Verify report content
        report_content = result["report"]
        assert len(report_content) > 0
        
        # Parse JSON report
        report_data = json.loads(report_content)
        assert "total_tasks" in report_data
        assert "completed_tasks" in report_data
        assert "task_success_rate" in report_data
    
    @pytest.mark.asyncio
    async def test_multiple_report_types(self, reporting_engine):
        """Test generation of multiple report types."""
        report_types = [
            ReportType.TASK_ANALYSIS,
            ReportType.PERFORMANCE_REPORT,
            ReportType.RESOURCE_USAGE,
            ReportType.ALERT_ANALYSIS,
            ReportType.INTERVENTION_HISTORY
        ]
        
        for report_type in report_types:
            request = ReportRequest(
                report_type=report_type,
                format=ReportFormat.JSON,
                period=ReportPeriod.DAILY
            )
            
            job_id = await reporting_engine.generate_report(request)
            assert job_id is not None
            
            # Wait for completion
            await asyncio.sleep(2)
            
            result = await reporting_engine.get_job_result(job_id)
            assert result is not None
            assert "report" in result
    
    @pytest.mark.asyncio
    async def test_multiple_export_formats(self, reporting_engine):
        """Test multiple export formats."""
        formats = [ReportFormat.JSON, ReportFormat.CSV, ReportFormat.HTML, ReportFormat.MARKDOWN]
        
        for format_type in formats:
            request = ReportRequest(
                report_type=ReportType.COMPREHENSIVE,
                format=format_type,
                period=ReportPeriod.DAILY
            )
            
            job_id = await reporting_engine.generate_report(request)
            await asyncio.sleep(2)
            
            result = await reporting_engine.get_job_result(job_id)
            assert result is not None
            
            report_content = result["report"]
            assert len(report_content) > 0
            
            # Verify format-specific content
            if format_type == ReportFormat.JSON:
                # Should be valid JSON
                json.loads(report_content)
            elif format_type == ReportFormat.CSV:
                # Should contain CSV structure
                assert "," in report_content
                assert "\n" in report_content
            elif format_type == ReportFormat.HTML:
                # Should contain HTML tags
                assert "<html" in report_content.lower()
                assert "</html>" in report_content.lower()
            elif format_type == ReportFormat.MARKDOWN:
                # Should contain markdown structure
                assert "#" in report_content
    
    @pytest.mark.asyncio
    async def test_report_job_management(self, reporting_engine):
        """Test report job management functionality."""
        # Create a report request
        request = ReportRequest(
            report_type=ReportType.TASK_ANALYSIS,
            format=ReportFormat.JSON,
            period=ReportPeriod.DAILY
        )
        
        # Generate report
        job_id = await reporting_engine.generate_report(request)
        
        # Test job status
        job = await reporting_engine.get_job_status(job_id)
        assert job is not None
        assert job.job_id == job_id
        assert job.status in [ReportStatus.PENDING, ReportStatus.GENERATING, ReportStatus.COMPLETED]
        
        # Test job cancellation (if still running)
        if job.status == ReportStatus.GENERATING:
            success = await reporting_engine.cancel_job(job_id)
            assert success is True
            
            # Check updated status
            updated_job = await reporting_engine.get_job_status(job_id)
            assert updated_job.status == ReportStatus.CANCELLED
        
        # Test report history
        history = await reporting_engine.get_report_history(10)
        assert isinstance(history, list)
        assert len(history) > 0
    
    @pytest.mark.asyncio
    async def test_analytics_summary(self, dashboard_workflow, sample_metrics):
        """Test analytics summary functionality."""
        # Mock the metrics
        dashboard_workflow.dashboard_agent.state.metrics = sample_metrics
        
        # Get analytics summary
        analytics = await dashboard_workflow.get_analytics_summary()
        
        # Verify analytics structure
        assert isinstance(analytics, dict)
        assert "project_health" in analytics
        assert "performance_metrics" in analytics
        assert "resource_utilization" in analytics
        assert "task_analytics" in analytics
        assert "intervention_analytics" in analytics
        assert "session_analytics" in analytics
        assert "trends" in analytics
        assert "recommendations" in analytics
        
        # Verify project health
        health = analytics["project_health"]
        assert "overall_score" in health
        assert "status" in health
        assert "factors" in health
        assert isinstance(health["overall_score"], float)
        assert health["overall_score"] >= 0.0 and health["overall_score"] <= 1.0
        
        # Verify performance metrics
        perf = analytics["performance_metrics"]
        assert "average_response_time" in perf
        assert "overall_throughput" in perf
        assert "error_rate" in perf
        assert "component_count" in perf
        
        # Verify resource utilization
        resources = analytics["resource_utilization"]
        assert "average_utilization" in resources
        assert "critical_resources" in resources
        assert "healthy_resources" in resources
        assert "total_resources" in resources
        
        # Verify task analytics
        tasks = analytics["task_analytics"]
        assert "success_rate" in tasks
        assert "average_progress" in tasks
        assert "total_tasks" in tasks
        assert "completed_tasks" in tasks
        assert "agent_distribution" in tasks
        
        # Verify recommendations
        recommendations = analytics["recommendations"]
        assert isinstance(recommendations, list)
    
    @pytest.mark.asyncio
    async def test_comprehensive_report_export(self, dashboard_workflow):
        """Test comprehensive report export functionality."""
        # Test JSON export
        json_report = await dashboard_workflow.export_comprehensive_report("json", "daily")
        assert json_report is not None
        assert len(json_report) > 0
        
        # Parse JSON
        report_data = json.loads(json_report)
        assert "report_id" in report_data
        assert "project_id" in report_data
        assert "executive_summary" in report_data
        assert "task_analysis" in report_data
        assert "performance_analysis" in report_data
        assert "resource_usage" in report_data
        assert "alert_analysis" in report_data
        assert "intervention_analysis" in report_data
        assert "cost_analysis" in report_data
        assert "agent_performance" in report_data
        assert "workflow_efficiency" in report_data
        assert "key_recommendations" in report_data
        assert "priority_actions" in report_data
        assert "risk_assessment" in report_data
        
        # Test CSV export
        csv_report = await dashboard_workflow.export_comprehensive_report("csv", "daily")
        assert csv_report is not None
        assert len(csv_report) > 0
        assert "," in csv_report
        assert "\n" in csv_report
    
    @pytest.mark.asyncio
    async def test_dashboard_workflow_reporting_integration(self, dashboard_workflow):
        """Test dashboard workflow reporting integration."""
        # Test report generation via workflow
        request = ReportRequest(
            report_type=ReportType.COMPREHENSIVE,
            format=ReportFormat.JSON,
            period=ReportPeriod.DAILY
        )
        
        job_id = await dashboard_workflow.generate_report(request, "test_user")
        assert job_id is not None
        
        # Test job status via workflow
        job = await dashboard_workflow.get_report_status(job_id)
        assert job is not None
        
        # Wait for completion
        await asyncio.sleep(3)
        
        # Test result retrieval via workflow
        result = await dashboard_workflow.get_report_result(job_id)
        assert result is not None
        assert "report" in result
        
        # Test report history via workflow
        history = await dashboard_workflow.get_report_history(10)
        assert isinstance(history, list)
        assert len(history) > 0
    
    @pytest.mark.asyncio
    async def test_error_handling(self, reporting_engine):
        """Test error handling in reporting functionality."""
        # Test invalid report type
        with pytest.raises(ValueError):
            request = ReportRequest(
                report_type="invalid_type",  # Invalid type
                format=ReportFormat.JSON,
                period=ReportPeriod.DAILY
            )
            await reporting_engine.generate_report(request)
        
        # Test invalid format
        with pytest.raises(ValueError):
            request = ReportRequest(
                report_type=ReportType.TASK_ANALYSIS,
                format="invalid_format",  # Invalid format
                period=ReportPeriod.DAILY
            )
            await reporting_engine.generate_report(request)
        
        # Test non-existent job
        job = await reporting_engine.get_job_status("non_existent_job")
        assert job is None
        
        result = await reporting_engine.get_job_result("non_existent_job")
        assert result is None
    
    @pytest.mark.asyncio
    async def test_performance_under_load(self, reporting_engine):
        """Test performance under load."""
        # Generate multiple reports concurrently
        requests = []
        for i in range(5):
            request = ReportRequest(
                report_type=ReportType.TASK_ANALYSIS,
                format=ReportFormat.JSON,
                period=ReportPeriod.DAILY
            )
            requests.append(request)
        
        # Start all reports
        job_ids = []
        for request in requests:
            job_id = await reporting_engine.generate_report(request)
            job_ids.append(job_id)
        
        # Wait for completion
        await asyncio.sleep(5)
        
        # Check all results
        completed_count = 0
        for job_id in job_ids:
            result = await reporting_engine.get_job_result(job_id)
            if result is not None:
                completed_count += 1
        
        # Should have completed most reports
        assert completed_count >= 3  # At least 60% should complete
    
    @pytest.mark.asyncio
    async def test_report_models_validation(self):
        """Test report models validation."""
        # Test TaskAnalysisReport
        task_report = TaskAnalysisReport(
            total_tasks=100,
            completed_tasks=80,
            in_progress_tasks=15,
            failed_tasks=3,
            blocked_tasks=2,
            task_success_rate=0.8,
            task_failure_rate=0.03,
            average_retry_count=1.2,
            top_performing_agents=[],
            slowest_tasks=[],
            most_failed_tasks=[],
            task_trends={},
            recommendations=[]
        )
        assert task_report.total_tasks == 100
        assert task_report.task_success_rate == 0.8
        
        # Test PerformanceAnalysisReport
        perf_report = PerformanceAnalysisReport(
            overall_performance_score=0.85,
            component_performance={},
            response_time_trends={},
            throughput_analysis={},
            error_rate_analysis={},
            performance_bottlenecks=[],
            optimization_opportunities=[],
            performance_forecast={}
        )
        assert perf_report.overall_performance_score == 0.85
        
        # Test ResourceUsageReport
        resource_report = ResourceUsageReport(
            overall_resource_health="healthy",
            resource_utilization={},
            resource_trends={},
            capacity_planning={},
            resource_alerts=[],
            optimization_recommendations=[],
            cost_implications={}
        )
        assert resource_report.overall_resource_health == "healthy"
    
    @pytest.mark.asyncio
    async def test_csv_format_validation(self, dashboard_workflow, sample_metrics):
        """Test CSV format validation."""
        # Mock the metrics
        dashboard_workflow.dashboard_agent.state.metrics = sample_metrics
        
        # Export CSV
        csv_content = await dashboard_workflow.dashboard_agent.export_metrics("csv")
        
        # Parse CSV to validate format
        lines = csv_content.split('\n')
        
        # Check for required sections
        section_headers = [
            "Project Summary",
            "Task Details", 
            "Performance Metrics",
            "Resource Usage",
            "Alert Summary"
        ]
        
        for header in section_headers:
            assert any(header in line for line in lines), f"Missing section: {header}"
        
        # Validate CSV structure
        csv_reader = csv.reader(io.StringIO(csv_content))
        rows = list(csv_reader)
        
        # Should have multiple rows
        assert len(rows) > 10
        
        # Check for data rows (not just headers)
        data_rows = [row for row in rows if len(row) > 1 and row[1] != ""]
        assert len(data_rows) > 5


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"]) 