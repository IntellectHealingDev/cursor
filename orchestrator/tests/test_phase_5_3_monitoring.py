"""
Comprehensive tests for Phase 5.3 Monitoring and Alert System.

This test suite covers:
- System Monitor Agent functionality
- Alert Manager Agent functionality
- Monitoring Workflow orchestration
- Integration with existing systems
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock

from src.models.monitoring import (
    Alert, AlertSeverity, AlertStatus, Metric, MetricType, ResourceUsage,
    ResourceType, PerformanceMetrics, SystemHealth, SystemComponent,
    AlertRule, MonitoringConfig, MonitoringSummary
)
from src.agents.system_monitor import SystemMonitorAgent
from src.agents.alert_manager import AlertManagerAgent, NotificationChannel, NotificationPriority
from src.workflows.monitoring_workflow import MonitoringWorkflow


class TestSystemMonitorAgent:
    """Test System Monitor Agent functionality"""
    
    @pytest.fixture
    async def system_monitor(self):
        """Create a system monitor agent for testing"""
        monitor = SystemMonitorAgent()
        yield monitor
        # Cleanup
        if monitor.is_running:
            await monitor.stop_monitoring()
    
    @pytest.mark.asyncio
    async def test_system_monitor_initialization(self, system_monitor):
        """Test system monitor initialization"""
        assert system_monitor.name == "system_monitor"
        assert not system_monitor.is_running
        assert len(system_monitor.config.alert_rules) > 0
        assert system_monitor.config.enabled is True
    
    @pytest.mark.asyncio
    async def test_metrics_collection(self, system_monitor):
        """Test metrics collection functionality"""
        # Mock psutil to avoid actual system calls
        with patch('psutil.cpu_percent', return_value=25.5), \
             patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_usage') as mock_disk, \
             patch('psutil.net_io_counters') as mock_network:
            
            # Setup mocks
            mock_memory.return_value.percent = 65.2
            mock_disk.return_value.used = 50000000000
            mock_disk.return_value.total = 100000000000
            mock_network.return_value.bytes_sent = 1000000
            mock_network.return_value.bytes_recv = 2000000
            
            # Collect metrics
            await system_monitor._collect_system_metrics()
            
            # Verify metrics were collected
            assert len(system_monitor.metrics) > 0
            
            # Check for specific metrics
            metric_names = [m.name for m in system_monitor.metrics]
            assert "cpu_usage" in metric_names
            assert "memory_usage" in metric_names
            assert "disk_usage" in metric_names
            assert "network_bytes_sent" in metric_names
            assert "network_bytes_recv" in metric_names
    
    @pytest.mark.asyncio
    async def test_resource_usage_collection(self, system_monitor):
        """Test resource usage collection"""
        with patch('psutil.cpu_percent', return_value=30.0), \
             patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_usage') as mock_disk:
            
            # Setup mocks
            mock_memory.return_value.used = 8000000000
            mock_memory.return_value.total = 16000000000
            mock_memory.return_value.percent = 50.0
            mock_disk.return_value.used = 60000000000
            mock_disk.return_value.total = 100000000000
            
            # Collect resource usage
            await system_monitor._collect_resource_usage()
            
            # Verify resource usage was collected
            assert len(system_monitor.resource_usage) > 0
            
            # Check for specific resource types
            resource_types = [r.resource_type for r in system_monitor.resource_usage]
            assert ResourceType.CPU in resource_types
            assert ResourceType.MEMORY in resource_types
            assert ResourceType.DISK in resource_types
    
    @pytest.mark.asyncio
    async def test_health_checks(self, system_monitor):
        """Test health check functionality"""
        with patch('psutil.cpu_percent', return_value=45.0), \
             patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_usage') as mock_disk, \
             patch('psutil.boot_time', return_value=datetime.now().timestamp() - 3600):
            
            # Setup mocks
            mock_memory.return_value.percent = 70.0
            mock_disk.return_value.used = 70000000000
            mock_disk.return_value.total = 100000000000
            
            # Perform health checks
            await system_monitor._perform_health_checks()
            
            # Verify health data was collected
            assert len(system_monitor.system_health) > 0
            assert "system" in system_monitor.system_health
            
            system_health = system_monitor.system_health["system"]
            assert system_health.component == SystemComponent.SYSTEM
            assert system_health.status in ["healthy", "degraded", "unhealthy"]
    
    @pytest.mark.asyncio
    async def test_alert_rule_evaluation(self, system_monitor):
        """Test alert rule evaluation"""
        # Add a test metric
        system_monitor.metrics.append(Metric(
            name="cpu_usage",
            type=MetricType.GAUGE,
            value=85.0,
            unit="%",
            component=SystemComponent.SYSTEM
        ))
        
        # Test rule evaluation
        rule = system_monitor.config.alert_rules[0]  # High CPU usage rule
        should_alert = await system_monitor._evaluate_alert_rule(rule)
        
        # Should alert because CPU usage > 80%
        assert should_alert is True
    
    @pytest.mark.asyncio
    async def test_alert_creation(self, system_monitor):
        """Test alert creation"""
        alert = await system_monitor.create_alert(
            title="Test Alert",
            message="This is a test alert",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.SYSTEM,
            tags=["test"]
        )
        
        assert alert.id in system_monitor.alerts
        assert alert.title == "Test Alert"
        assert alert.severity == AlertSeverity.WARNING
        assert alert.component == SystemComponent.SYSTEM
        assert "test" in alert.tags
    
    @pytest.mark.asyncio
    async def test_monitoring_summary(self, system_monitor):
        """Test monitoring summary generation"""
        # Add some test data
        system_monitor.alerts["test1"] = Alert(
            id="test1",
            title="Test Alert 1",
            message="Test message 1",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.SYSTEM
        )
        
        system_monitor.alerts["test2"] = Alert(
            id="test2",
            title="Test Alert 2",
            message="Test message 2",
            severity=AlertSeverity.ERROR,
            component=SystemComponent.DOCKER
        )
        
        summary = await system_monitor.get_monitoring_summary()
        
        assert summary.total_alerts == 2
        assert summary.active_alerts == 2
        assert summary.warning_alerts == 1
        assert summary.error_alerts == 1
        assert summary.critical_alerts == 0


class TestAlertManagerAgent:
    """Test Alert Manager Agent functionality"""
    
    @pytest.fixture
    async def alert_manager(self):
        """Create an alert manager agent for testing"""
        manager = AlertManagerAgent()
        yield manager
        # Cleanup
        if manager.is_running:
            await manager.stop_alert_processing()
    
    @pytest.mark.asyncio
    async def test_alert_manager_initialization(self, alert_manager):
        """Test alert manager initialization"""
        assert alert_manager.name == "alert_manager"
        assert not alert_manager.is_running
        assert len(alert_manager.escalation_rules) > 0
        assert alert_manager.notification_channels[NotificationChannel.LOG] is True
        assert alert_manager.notification_channels[NotificationChannel.HITL] is True
    
    @pytest.mark.asyncio
    async def test_alert_processing(self, alert_manager):
        """Test alert processing"""
        alert = Alert(
            id="test_alert",
            title="Test Alert",
            message="Test message",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.SYSTEM,
            tags=["test"]
        )
        
        alert_id = await alert_manager.process_alert(alert)
        
        assert alert_id == "test_alert"
        assert alert.id in alert_manager.alerts
        assert len(alert_manager.notifications) > 0
    
    @pytest.mark.asyncio
    async def test_alert_correlation(self, alert_manager):
        """Test alert correlation"""
        # Create similar alerts
        alert1 = Alert(
            id="alert1",
            title="High CPU Usage",
            message="CPU usage is high",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.SYSTEM,
            tags=["performance", "cpu"]
        )
        
        alert2 = Alert(
            id="alert2",
            title="High Memory Usage",
            message="Memory usage is high",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.SYSTEM,
            tags=["performance", "memory"]
        )
        
        # Process alerts
        await alert_manager.process_alert(alert1)
        await alert_manager.process_alert(alert2)
        
        # Check for correlations
        assert len(alert_manager.correlations) > 0
    
    @pytest.mark.asyncio
    async def test_notification_creation(self, alert_manager):
        """Test notification creation"""
        alert = Alert(
            id="test_alert",
            title="Test Alert",
            message="Test message",
            severity=AlertSeverity.ERROR,
            component=SystemComponent.SYSTEM
        )
        
        notification = await alert_manager._create_notification(
            alert,
            NotificationChannel.LOG,
            NotificationPriority.HIGH
        )
        
        assert notification.alert_id == alert.id
        assert notification.channel == NotificationChannel.LOG
        assert notification.priority == NotificationPriority.HIGH
        assert notification.message is not None
        assert len(notification.recipients) > 0
    
    @pytest.mark.asyncio
    async def test_alert_acknowledgment(self, alert_manager):
        """Test alert acknowledgment"""
        alert = Alert(
            id="test_alert",
            title="Test Alert",
            message="Test message",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.SYSTEM
        )
        
        alert_manager.alerts[alert.id] = alert
        
        result = await alert_manager.acknowledge_alert(alert.id, "test_user")
        
        assert result is True
        assert alert.status == AlertStatus.ACKNOWLEDGED
        assert alert.acknowledged_by == "test_user"
        assert alert.acknowledged_at is not None
    
    @pytest.mark.asyncio
    async def test_alert_resolution(self, alert_manager):
        """Test alert resolution"""
        alert = Alert(
            id="test_alert",
            title="Test Alert",
            message="Test message",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.SYSTEM
        )
        
        alert_manager.alerts[alert.id] = alert
        
        result = await alert_manager.resolve_alert(alert.id, "test_user")
        
        assert result is True
        assert alert.status == AlertStatus.RESOLVED
        assert alert.resolved_by == "test_user"
        assert alert.resolved_at is not None
    
    @pytest.mark.asyncio
    async def test_alert_summary(self, alert_manager):
        """Test alert summary generation"""
        # Add test alerts
        alert_manager.alerts["alert1"] = Alert(
            id="alert1",
            title="Warning Alert",
            message="Warning message",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.SYSTEM
        )
        
        alert_manager.alerts["alert2"] = Alert(
            id="alert2",
            title="Error Alert",
            message="Error message",
            severity=AlertSeverity.ERROR,
            component=SystemComponent.DOCKER
        )
        
        summary = await alert_manager.get_alert_summary()
        
        assert summary["total_alerts"] == 2
        assert summary["active_alerts"] == 2
        assert summary["warning_alerts"] == 1
        assert summary["error_alerts"] == 1
        assert summary["critical_alerts"] == 0


class TestMonitoringWorkflow:
    """Test Monitoring Workflow orchestration"""
    
    @pytest.fixture
    async def monitoring_workflow(self):
        """Create a monitoring workflow for testing"""
        workflow = MonitoringWorkflow()
        yield workflow
        # Cleanup
        if workflow.is_running:
            await workflow.stop_monitoring_system()
    
    @pytest.mark.asyncio
    async def test_workflow_initialization(self, monitoring_workflow):
        """Test workflow initialization"""
        assert monitoring_workflow.name == "monitoring_workflow"
        assert not monitoring_workflow.is_running
        assert monitoring_workflow.system_monitor is not None
        assert monitoring_workflow.alert_manager is not None
    
    @pytest.mark.asyncio
    async def test_error_creation_from_alert(self, monitoring_workflow):
        """Test creating error objects from alerts"""
        alert = Alert(
            id="test_alert",
            title="Critical System Error",
            message="System is down",
            severity=AlertSeverity.CRITICAL,
            component=SystemComponent.SYSTEM,
            tags=["critical", "system"]
        )
        
        error = monitoring_workflow._create_error_from_alert(alert)
        
        assert error.message == alert.message
        assert error.severity.value == "critical"
        assert error.source_agent_id == "monitoring_system"
        assert error.task_id == f"monitoring_alert_{alert.id}"
        assert "alert_id" in error.details
    
    @pytest.mark.asyncio
    async def test_health_report_generation(self, monitoring_workflow):
        """Test health report generation"""
        # Mock the system monitor and alert manager summaries
        with patch.object(monitoring_workflow.system_monitor, 'get_monitoring_summary') as mock_monitor_summary, \
             patch.object(monitoring_workflow.alert_manager, 'get_alert_summary') as mock_alert_summary:
            
            # Setup mock responses
            mock_monitor_summary.return_value = MonitoringSummary(
                total_alerts=2,
                active_alerts=2,
                critical_alerts=0,
                error_alerts=1,
                warning_alerts=1,
                info_alerts=0,
                system_status="warning",
                resource_usage_summary={"cpu_usage": 75.0, "memory_usage": 80.0},
                performance_summary={"error_rate": 2.0, "response_time": 0.5}
            )
            
            mock_alert_summary.return_value = {
                "total_alerts": 2,
                "active_alerts": 2,
                "severity_distribution": {"warning": 1, "error": 1}
            }
            
            health_report = await monitoring_workflow._generate_health_report()
            
            assert health_report["system_status"] == "warning"
            assert "monitoring_summary" in health_report
            assert "alert_summary" in health_report
            assert "recommendations" in health_report
            assert "timestamp" in health_report
    
    @pytest.mark.asyncio
    async def test_custom_alert_creation(self, monitoring_workflow):
        """Test custom alert creation through workflow"""
        with patch.object(monitoring_workflow.system_monitor, 'create_alert') as mock_create_alert, \
             patch.object(monitoring_workflow.alert_manager, 'process_alert') as mock_process_alert:
            
            # Setup mock alert
            mock_alert = Alert(
                id="custom_alert",
                title="Custom Alert",
                message="Custom message",
                severity=AlertSeverity.INFO,
                component=SystemComponent.SYSTEM
            )
            mock_create_alert.return_value = mock_alert
            
            # Create custom alert
            alert = await monitoring_workflow.create_custom_alert(
                title="Custom Alert",
                message="Custom message",
                severity=AlertSeverity.INFO,
                component=SystemComponent.SYSTEM,
                tags=["custom"]
            )
            
            assert alert.id == "custom_alert"
            mock_create_alert.assert_called_once()
            mock_process_alert.assert_called_once_with(mock_alert)
    
    @pytest.mark.asyncio
    async def test_comprehensive_status(self, monitoring_workflow):
        """Test comprehensive status generation"""
        with patch.object(monitoring_workflow.system_monitor, 'get_monitoring_summary') as mock_monitor_summary, \
             patch.object(monitoring_workflow.alert_manager, 'get_alert_summary') as mock_alert_summary, \
             patch.object(monitoring_workflow, '_generate_health_report') as mock_health_report, \
             patch.object(monitoring_workflow, '_analyze_monitoring_performance') as mock_performance:
            
            # Setup mock responses
            mock_monitor_summary.return_value = MonitoringSummary(
                total_alerts=1,
                active_alerts=1,
                critical_alerts=0,
                error_alerts=0,
                warning_alerts=1,
                info_alerts=0,
                system_status="warning"
            )
            
            mock_alert_summary.return_value = {"total_alerts": 1, "active_alerts": 1}
            mock_health_report.return_value = {"system_status": "warning"}
            mock_performance.return_value = {"system_efficiency": "good"}
            
            status = await monitoring_workflow.get_comprehensive_status()
            
            assert "monitoring_system" in status
            assert "system_health" in status
            assert "monitoring_summary" in status
            assert "alert_summary" in status
            assert "performance_metrics" in status
            assert "components" in status
            assert "timestamp" in status
    
    @pytest.mark.asyncio
    async def test_alert_acknowledgment_through_workflow(self, monitoring_workflow):
        """Test alert acknowledgment through workflow"""
        with patch.object(monitoring_workflow.system_monitor, 'acknowledge_alert') as mock_system_ack, \
             patch.object(monitoring_workflow.alert_manager, 'acknowledge_alert') as mock_alert_ack:
            
            mock_system_ack.return_value = True
            mock_alert_ack.return_value = True
            
            result = await monitoring_workflow.acknowledge_alert("test_alert", "test_user")
            
            assert result is True
            mock_system_ack.assert_called_once_with("test_alert", "test_user")
            mock_alert_ack.assert_called_once_with("test_alert", "test_user")
    
    @pytest.mark.asyncio
    async def test_alert_resolution_through_workflow(self, monitoring_workflow):
        """Test alert resolution through workflow"""
        with patch.object(monitoring_workflow.system_monitor, 'resolve_alert') as mock_system_resolve, \
             patch.object(monitoring_workflow.alert_manager, 'resolve_alert') as mock_alert_resolve:
            
            mock_system_resolve.return_value = True
            mock_alert_resolve.return_value = True
            
            result = await monitoring_workflow.resolve_alert("test_alert", "test_user")
            
            assert result is True
            mock_system_resolve.assert_called_once_with("test_alert", "test_user")
            mock_alert_resolve.assert_called_once_with("test_alert", "test_user")


class TestMonitoringIntegration:
    """Test monitoring system integration"""
    
    @pytest.mark.asyncio
    async def test_monitoring_with_error_handling_integration(self):
        """Test monitoring system integration with error handling"""
        # This test would verify that critical alerts are properly
        # converted to errors and sent to the error handling workflow
        pass
    
    @pytest.mark.asyncio
    async def test_monitoring_with_progress_tracker_integration(self):
        """Test monitoring system integration with progress tracker"""
        # This test would verify that monitoring data is properly
        # sent to the progress tracker for project state updates
        pass
    
    @pytest.mark.asyncio
    async def test_monitoring_data_export(self):
        """Test monitoring data export functionality"""
        # This test would verify that monitoring data can be
        # properly exported to files for analysis
        pass


class TestMonitoringPerformance:
    """Test monitoring system performance"""
    
    @pytest.mark.asyncio
    async def test_monitoring_overhead_analysis(self):
        """Test monitoring overhead analysis"""
        # This test would verify that the monitoring system
        # can analyze its own performance and optimize accordingly
        pass
    
    @pytest.mark.asyncio
    async def test_monitoring_optimization(self):
        """Test monitoring system optimization"""
        # This test would verify that the monitoring system
        # can adjust its intervals and behavior based on performance
        pass


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"]) 