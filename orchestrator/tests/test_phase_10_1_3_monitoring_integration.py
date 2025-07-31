#!/usr/bin/env python3
"""
Tests for Phase 10.1.3: System-Wide Monitoring Integration

This test suite validates the comprehensive monitoring integration system that coordinates
observability, performance monitoring, and security monitoring across all OrchestratorAI components.
"""

import pytest
import asyncio
import time
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime
from typing import Dict, Any

# Add the project root to the Python path
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.workflows.monitoring_integration_workflow import (
    MonitoringIntegrationWorkflow, MonitoringIntegrationConfig
)
from src.utils.monitoring_integration_manager import (
    ComponentIntegrationConfig, MonitoringIntegrationManager,
    get_monitoring_integration_manager, integrate_monitoring,
    integrate_observability, integrate_performance_monitoring,
    integrate_security_monitoring
)
from src.utils.monitoring_coordinator import (
    MonitoringCoordinator, ComponentDiscoveryConfig,
    initialize_monitoring_coordination, get_monitoring_coordinator
)
from src.utils.observability_init import setup_observability_for_orchestrator
from src.models.monitoring import AlertSeverity, SystemComponent


class TestMonitoringIntegrationConfig:
    """Test the monitoring integration configuration."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = MonitoringIntegrationConfig()
        
        assert config.enable_observability_integration is True
        assert config.enable_performance_integration is True
        assert config.enable_security_integration is True
        assert config.integrate_agents is True
        assert config.integrate_workflows is True
        assert config.integrate_temporal is True
        assert config.integrate_mcp_servers is True
        assert config.integrate_database is True
        assert config.health_check_interval == 30
        assert config.performance_check_interval == 60
        assert config.security_check_interval == 120
        assert config.integration_check_interval == 300
        assert config.performance_threshold == 80.0
        assert config.error_rate_threshold == 5.0
        assert config.response_time_threshold == 2.0
        assert config.component_timeout == 10
        assert config.integration_timeout == 30
    
    def test_custom_config(self):
        """Test custom configuration values."""
        config = MonitoringIntegrationConfig(
            enable_observability_integration=False,
            enable_performance_integration=False,
            enable_security_integration=False,
            health_check_interval=15,
            performance_threshold=90.0
        )
        
        assert config.enable_observability_integration is False
        assert config.enable_performance_integration is False
        assert config.enable_security_integration is False
        assert config.health_check_interval == 15
        assert config.performance_threshold == 90.0


class TestComponentIntegrationConfig:
    """Test the component integration configuration."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = ComponentIntegrationConfig()
        
        assert config.enable_observability is True
        assert config.enable_performance_monitoring is True
        assert config.enable_security_monitoring is True
        assert config.trace_operations is True
        assert config.monitor_execution_time is True
        assert config.monitor_resource_usage is True
        assert config.monitor_error_rates is True
        assert config.monitor_access_patterns is True
        assert config.monitor_data_access is True
        assert config.monitor_authentication is True
        assert config.enable_alerts is True
        assert config.trace_attributes == {}
        assert config.alert_thresholds == {}
    
    def test_custom_config(self):
        """Test custom configuration values."""
        trace_attrs = {"custom.attr": "value"}
        alert_thresholds = {"error_rate": 10.0}
        
        config = ComponentIntegrationConfig(
            enable_observability=False,
            enable_performance_monitoring=False,
            enable_security_monitoring=False,
            trace_attributes=trace_attrs,
            alert_thresholds=alert_thresholds
        )
        
        assert config.enable_observability is False
        assert config.enable_performance_monitoring is False
        assert config.enable_security_monitoring is False
        assert config.trace_attributes == trace_attrs
        assert config.alert_thresholds == alert_thresholds


class TestMonitoringIntegrationManager:
    """Test the monitoring integration manager."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Reset global manager
        import src.utils.monitoring_integration_manager as mim
        mim._monitoring_integration_manager = None
    
    @patch('src.utils.monitoring_integration_manager.setup_observability_for_orchestrator')
    @patch('src.utils.monitoring_integration_manager.get_observability_manager')
    @patch('src.utils.monitoring_integration_manager.get_performance_monitor')
    @patch('src.utils.monitoring_integration_manager.get_tracer')
    def test_initialization(self, mock_get_tracer, mock_get_performance_monitor, 
                           mock_get_observability_manager, mock_setup_observability):
        """Test manager initialization."""
        manager = MonitoringIntegrationManager()
        
        # Mock the observability components
        mock_observability_manager = Mock()
        mock_performance_monitor = Mock()
        mock_tracer = Mock()
        
        mock_setup_observability.return_value = None
        mock_get_observability_manager.return_value = mock_observability_manager
        mock_get_performance_monitor.return_value = mock_performance_monitor
        mock_get_tracer.return_value = mock_tracer
        
        manager.initialize()
        
        assert manager.is_initialized is True
        assert manager.observability_manager == mock_observability_manager
        assert manager.performance_monitor == mock_performance_monitor
        assert manager.tracer == mock_tracer
    
    def test_register_component(self):
        """Test component registration."""
        manager = MonitoringIntegrationManager()
        config = ComponentIntegrationConfig()
        
        manager.register_component("test_component", config)
        
        assert "test_component" in manager.integrated_components
        assert manager.integrated_components["test_component"] == config
    
    def test_unregister_component(self):
        """Test component unregistration."""
        manager = MonitoringIntegrationManager()
        config = ComponentIntegrationConfig()
        
        manager.register_component("test_component", config)
        assert "test_component" in manager.integrated_components
        
        manager.unregister_component("test_component")
        assert "test_component" not in manager.integrated_components
    
    def test_get_component_config(self):
        """Test getting component configuration."""
        manager = MonitoringIntegrationManager()
        config = ComponentIntegrationConfig()
        
        manager.register_component("test_component", config)
        
        retrieved_config = manager.get_component_config("test_component")
        assert retrieved_config == config
        
        # Test non-existent component
        assert manager.get_component_config("non_existent") is None
    
    async def test_create_alert(self):
        """Test alert creation."""
        manager = MonitoringIntegrationManager()
        mock_alert_manager = AsyncMock()
        manager.alert_manager = mock_alert_manager
        
        await manager.create_alert(
            title="Test Alert",
            message="Test message",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.MONITORING,
            source_id="test",
            tags=["test"]
        )
        
        mock_alert_manager.create_alert.assert_called_once()


class TestMonitoringCoordinator:
    """Test the monitoring coordinator."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Reset global coordinator
        import src.utils.monitoring_coordinator as mc
        mc._monitoring_coordinator = None
    
    def test_initialization(self):
        """Test coordinator initialization."""
        discovery_config = ComponentDiscoveryConfig()
        coordinator = MonitoringCoordinator(discovery_config)
        
        assert coordinator.discovery_config == discovery_config
        assert coordinator.is_running is False
        assert coordinator.discovered_components == set()
        assert coordinator.integrated_components == set()
        assert coordinator.failed_integrations == {}
    
    def test_determine_component_type(self):
        """Test component type determination."""
        coordinator = MonitoringCoordinator()
        
        assert coordinator._determine_component_type("TestAgent") == "agent"
        assert coordinator._determine_component_type("TestWorkflow") == "workflow"
        assert coordinator._determine_component_type("TestMCPServer") == "mcp_server"
        assert coordinator._determine_component_type("TestDatabase") == "database"
        assert coordinator._determine_component_type("UnknownComponent") == "unknown"
    
    def test_get_component_config(self):
        """Test component configuration generation."""
        coordinator = MonitoringCoordinator()
        
        # Test agent configuration
        agent_config = coordinator._get_component_config("TestAgent", "agent")
        assert agent_config.enable_observability is True
        assert agent_config.enable_performance_monitoring is True
        assert agent_config.enable_security_monitoring is True
        assert agent_config.trace_attributes["component.type"] == "agent"
        
        # Test workflow configuration
        workflow_config = coordinator._get_component_config("TestWorkflow", "workflow")
        assert workflow_config.enable_observability is True
        assert workflow_config.enable_performance_monitoring is True
        assert workflow_config.enable_security_monitoring is False
        assert workflow_config.trace_attributes["component.type"] == "workflow"
        
        # Test MCP server configuration
        mcp_config = coordinator._get_component_config("TestMCPServer", "mcp_server")
        assert mcp_config.enable_observability is True
        assert mcp_config.enable_performance_monitoring is True
        assert mcp_config.enable_security_monitoring is True
        assert mcp_config.trace_attributes["component.type"] == "mcp_server"
        
        # Test database configuration
        db_config = coordinator._get_component_config("TestDatabase", "database")
        assert db_config.enable_observability is True
        assert db_config.enable_performance_monitoring is True
        assert db_config.enable_security_monitoring is True
        assert db_config.trace_attributes["component.type"] == "database"
    
    async def test_discover_by_patterns(self):
        """Test component discovery by patterns."""
        coordinator = MonitoringCoordinator()
        
        # Test agent patterns
        agent_components = await coordinator._discover_by_patterns(["*Agent"])
        assert "RequirementsAgent" in agent_components
        assert "PlannerAgent" in agent_components
        
        # Test workflow patterns
        workflow_components = await coordinator._discover_by_patterns(["*Workflow"])
        assert "PlanningWorkflow" in workflow_components
        assert "DevelopmentWorkflow" in workflow_components
        
        # Test MCP patterns
        mcp_components = await coordinator._discover_by_patterns(["*MCP*"])
        assert "ZenMCPServer" in mcp_components
        assert "DockaShellMCPServer" in mcp_components
        
        # Test database patterns
        db_components = await coordinator._discover_by_patterns(["*DB*"])
        assert "PostgreSQL" in db_components
        assert "Redis" in db_components
    
    async def test_integrate_component(self):
        """Test component integration."""
        coordinator = MonitoringCoordinator()
        
        # Mock the integration manager
        mock_integration_manager = Mock()
        coordinator.integration_manager = mock_integration_manager
        
        await coordinator._integrate_component("TestAgent")
        
        assert "TestAgent" in coordinator.integrated_components
        mock_integration_manager.register_component.assert_called_once()
    
    def test_get_coordination_status(self):
        """Test coordination status retrieval."""
        coordinator = MonitoringCoordinator()
        coordinator.is_running = True
        coordinator.discovered_components.add("TestComponent")
        coordinator.integrated_components.add("TestComponent")
        coordinator.failed_integrations["FailedComponent"] = "Test error"
        
        status = coordinator.get_coordination_status()
        
        assert status["is_running"] is True
        assert "TestComponent" in status["discovered_components"]
        assert "TestComponent" in status["integrated_components"]
        assert "FailedComponent" in status["failed_integrations"]
        assert status["configuration"]["auto_discover_agents"] is True


class TestMonitoringIntegrationWorkflow:
    """Test the monitoring integration workflow."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.config = MonitoringIntegrationConfig(
            enable_observability_integration=True,
            enable_performance_integration=True,
            enable_security_integration=True,
            health_check_interval=5,
            performance_check_interval=10,
            security_check_interval=15,
            integration_check_interval=20
        )
    
    @patch('src.workflows.monitoring_integration_workflow.setup_observability_for_orchestrator')
    @patch('src.workflows.monitoring_integration_workflow.get_observability_manager')
    @patch('src.workflows.monitoring_integration_workflow.get_performance_monitor')
    @patch('src.workflows.monitoring_integration_workflow.get_tracer')
    @patch('src.workflows.monitoring_integration_workflow.SystemMonitorAgent')
    @patch('src.workflows.monitoring_integration_workflow.AlertManagerAgent')
    @patch('src.workflows.monitoring_integration_workflow.CostMonitoringAgent')
    @patch('src.workflows.monitoring_integration_workflow.ErrorAnalysisAgent')
    def test_initialization(self, mock_error_analyzer, mock_cost_monitor, 
                           mock_alert_manager, mock_system_monitor, mock_get_tracer,
                           mock_get_performance_monitor, mock_get_observability_manager,
                           mock_setup_observability):
        """Test workflow initialization."""
        # Mock all dependencies
        mock_setup_observability.return_value = None
        mock_get_observability_manager.return_value = Mock()
        mock_get_performance_monitor.return_value = Mock()
        mock_get_tracer.return_value = Mock()
        mock_system_monitor.return_value = Mock()
        mock_alert_manager.return_value = Mock()
        mock_cost_monitor.return_value = Mock()
        mock_error_analyzer.return_value = Mock()
        
        workflow = MonitoringIntegrationWorkflow(self.config)
        
        assert workflow.config == self.config
        assert workflow.is_running is False
        assert workflow.integrated_components == set()
        assert workflow.integration_status == {}
        assert workflow.monitoring_tasks == []
    
    async def test_start_stop_monitoring_integration(self):
        """Test starting and stopping monitoring integration."""
        workflow = MonitoringIntegrationWorkflow(self.config)
        
        # Mock the monitoring components
        workflow.system_monitor = AsyncMock()
        workflow.alert_manager = AsyncMock()
        workflow.cost_monitor = AsyncMock()
        workflow.error_analyzer = AsyncMock()
        
        # Mock the integration loops
        workflow._observability_integration_loop = AsyncMock()
        workflow._performance_integration_loop = AsyncMock()
        workflow._security_integration_loop = AsyncMock()
        workflow._component_integration_loop = AsyncMock()
        workflow._monitoring_coordination_loop = AsyncMock()
        
        # Start monitoring
        await workflow.start_monitoring_integration()
        assert workflow.is_running is True
        assert len(workflow.monitoring_tasks) > 0
        
        # Stop monitoring
        await workflow.stop_monitoring_integration()
        assert workflow.is_running is False
    
    async def test_check_observability_health(self):
        """Test observability health checking."""
        workflow = MonitoringIntegrationWorkflow(self.config)
        
        # Mock components
        workflow.tracer = Mock()
        workflow.performance_monitor = Mock()
        workflow.observability_manager = Mock()
        workflow.alert_manager = AsyncMock()
        
        await workflow._check_observability_health()
        
        assert "observability" in workflow.integration_status
        status = workflow.integration_status["observability"]
        assert status["tracer_healthy"] is True
        assert status["monitor_healthy"] is True
        assert status["manager_healthy"] is True
        assert status["healthy"] is True
    
    async def test_get_integration_status(self):
        """Test integration status retrieval."""
        workflow = MonitoringIntegrationWorkflow(self.config)
        workflow.is_running = True
        workflow.integrated_components.add("TestComponent")
        workflow.integration_status["test"] = {"status": "healthy"}
        workflow.integration_metrics["test_metric"] = "test_value"
        
        status = await workflow.get_integration_status()
        
        assert status["is_running"] is True
        assert "TestComponent" in status["integrated_components"]
        assert "test" in status["integration_status"]
        assert "test_metric" in status["integration_metrics"]
        assert status["configuration"]["observability_integration"] is True


class TestMonitoringDecorators:
    """Test the monitoring decorators."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Reset global manager
        import src.utils.monitoring_integration_manager as mim
        mim._monitoring_integration_manager = None
    
    @patch('src.utils.monitoring_integration_manager.get_monitoring_integration_manager')
    def test_integrate_monitoring_decorator(self, mock_get_manager):
        """Test the integrate_monitoring decorator."""
        mock_manager = Mock()
        mock_get_manager.return_value = mock_manager
        
        @integrate_monitoring("test_component")
        class TestClass:
            def __init__(self):
                self.name = "test"
            
            def test_method(self):
                return "test"
        
        # Verify component was registered
        mock_manager.register_component.assert_called_once()
    
    @patch('src.utils.monitoring_integration_manager.get_monitoring_integration_manager')
    def test_integrate_observability_decorator(self, mock_get_manager):
        """Test the integrate_observability decorator."""
        mock_manager = Mock()
        mock_get_manager.return_value = mock_manager
        
        @integrate_observability("test_component", {"custom.attr": "value"})
        class TestClass:
            def test_method(self):
                return "test"
        
        # Verify component was registered with observability config
        mock_manager.register_component.assert_called_once()
        config = mock_manager.register_component.call_args[0][1]
        assert config.enable_observability is True
        assert config.enable_performance_monitoring is False
        assert config.enable_security_monitoring is False
        assert config.trace_attributes["custom.attr"] == "value"
    
    @patch('src.utils.monitoring_integration_manager.get_monitoring_integration_manager')
    def test_integrate_performance_monitoring_decorator(self, mock_get_manager):
        """Test the integrate_performance_monitoring decorator."""
        mock_manager = Mock()
        mock_get_manager.return_value = mock_manager
        
        @integrate_performance_monitoring("test_component", {"error_rate": 10.0})
        class TestClass:
            def test_method(self):
                return "test"
        
        # Verify component was registered with performance config
        mock_manager.register_component.assert_called_once()
        config = mock_manager.register_component.call_args[0][1]
        assert config.enable_observability is False
        assert config.enable_performance_monitoring is True
        assert config.enable_security_monitoring is False
        assert config.alert_thresholds["error_rate"] == 10.0
    
    @patch('src.utils.monitoring_integration_manager.get_monitoring_integration_manager')
    def test_integrate_security_monitoring_decorator(self, mock_get_manager):
        """Test the integrate_security_monitoring decorator."""
        mock_manager = Mock()
        mock_get_manager.return_value = mock_manager
        
        @integrate_security_monitoring("test_component")
        class TestClass:
            def test_method(self):
                return "test"
        
        # Verify component was registered with security config
        mock_manager.register_component.assert_called_once()
        config = mock_manager.register_component.call_args[0][1]
        assert config.enable_observability is False
        assert config.enable_performance_monitoring is False
        assert config.enable_security_monitoring is True


class TestComponentDiscoveryConfig:
    """Test the component discovery configuration."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = ComponentDiscoveryConfig()
        
        assert config.auto_discover_agents is True
        assert config.auto_discover_workflows is True
        assert config.auto_discover_mcp_servers is True
        assert config.auto_discover_databases is True
        assert config.discovery_interval == 60
        assert config.integration_timeout == 30
        assert "*Agent" in config.agent_patterns
        assert "*Workflow" in config.workflow_patterns
        assert "*MCP*" in config.mcp_patterns
        assert "*DB*" in config.database_patterns
    
    def test_custom_config(self):
        """Test custom configuration values."""
        config = ComponentDiscoveryConfig(
            auto_discover_agents=False,
            auto_discover_workflows=False,
            discovery_interval=30,
            agent_patterns=["CustomAgent*"]
        )
        
        assert config.auto_discover_agents is False
        assert config.auto_discover_workflows is False
        assert config.discovery_interval == 30
        assert "CustomAgent*" in config.agent_patterns


# Integration tests
class TestMonitoringIntegrationIntegration:
    """Integration tests for the monitoring integration system."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Reset global instances
        import src.utils.monitoring_integration_manager as mim
        import src.utils.monitoring_coordinator as mc
        mim._monitoring_integration_manager = None
        mc._monitoring_coordinator = None
    
    @patch('src.utils.observability_init.setup_observability_for_orchestrator')
    async def test_full_integration_workflow(self, mock_setup_observability):
        """Test the full integration workflow."""
        mock_setup_observability.return_value = None
        
        # Initialize coordinator
        discovery_config = ComponentDiscoveryConfig(
            discovery_interval=1  # Fast discovery for testing
        )
        coordinator = initialize_monitoring_coordination(discovery_config)
        
        # Mock the integration manager
        mock_integration_manager = Mock()
        coordinator.integration_manager = mock_integration_manager
        
        # Start coordination
        await coordinator.start_coordination()
        assert coordinator.is_running is True
        
        # Wait a bit for discovery
        await asyncio.sleep(0.1)
        
        # Stop coordination
        await coordinator.stop_coordination()
        assert coordinator.is_running is False
    
    async def test_component_integration_lifecycle(self):
        """Test the complete component integration lifecycle."""
        # Get the monitoring integration manager
        manager = get_monitoring_integration_manager()
        
        # Register a component
        config = ComponentIntegrationConfig()
        manager.register_component("test_component", config)
        
        # Verify registration
        assert "test_component" in manager.integrated_components
        assert manager.get_component_config("test_component") == config
        
        # Unregister component
        manager.unregister_component("test_component")
        assert "test_component" not in manager.integrated_components
        assert manager.get_component_config("test_component") is None


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"]) 