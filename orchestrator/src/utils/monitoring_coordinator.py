"""
Monitoring Coordinator for Phase 10.1.3.

This module coordinates the integration of monitoring (observability, performance, and security)
with all OrchestratorAI system components including agents, workflows, MCP servers, and databases.
"""

import asyncio
import time
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from loguru import logger

from .monitoring_integration_manager import (
    MonitoringIntegrationManager, ComponentIntegrationConfig,
    get_monitoring_integration_manager, integrate_monitoring
)
from .observability import get_performance_monitor, get_tracer
from ..models.monitoring import (
    Alert, AlertSeverity, AlertStatus, SystemComponent
)


@dataclass
class ComponentDiscoveryConfig:
    """Configuration for component discovery."""
    
    # Discovery settings
    auto_discover_agents: bool = True
    auto_discover_workflows: bool = True
    auto_discover_mcp_servers: bool = True
    auto_discover_databases: bool = True
    
    # Discovery intervals
    discovery_interval: int = 60  # seconds
    integration_timeout: int = 30  # seconds
    
    # Component patterns
    agent_patterns: List[str] = field(default_factory=lambda: ["*Agent", "*agent"])
    workflow_patterns: List[str] = field(default_factory=lambda: ["*Workflow", "*workflow"])
    mcp_patterns: List[str] = field(default_factory=lambda: ["*MCP*", "*mcp*"])
    database_patterns: List[str] = field(default_factory=lambda: ["*DB*", "*db*", "*database*"])


class MonitoringCoordinator:
    """
    Coordinates monitoring integration across all system components.
    """
    
    def __init__(self, discovery_config: Optional[ComponentDiscoveryConfig] = None):
        self.discovery_config = discovery_config or ComponentDiscoveryConfig()
        self.integration_manager = get_monitoring_integration_manager()
        
        # Component tracking
        self.discovered_components: Set[str] = set()
        self.integrated_components: Set[str] = set()
        self.failed_integrations: Dict[str, str] = {}
        
        # Monitoring state
        self.is_running = False
        self.discovery_task: Optional[asyncio.Task] = None
        self.coordination_task: Optional[asyncio.Task] = None
        
        # Performance tracking
        self.start_time = datetime.utcnow()
        self.discovery_count = 0
        self.integration_count = 0
        
        # Component registries (will be populated by external systems)
        self.agent_registry: Optional[Dict[str, Any]] = None
        self.workflow_registry: Optional[Dict[str, Any]] = None
        self.mcp_server_registry: Optional[Dict[str, Any]] = None
        self.database_registry: Optional[Dict[str, Any]] = None
        
    async def start_coordination(self):
        """Start the monitoring coordination system."""
        if self.is_running:
            logger.warning("Monitoring coordination is already running")
            return
        
        self.is_running = True
        logger.info("Starting monitoring coordination system")
        
        try:
            # Start discovery task
            self.discovery_task = asyncio.create_task(self._component_discovery_loop())
            
            # Start coordination task
            self.coordination_task = asyncio.create_task(self._coordination_loop())
            
            logger.info("Monitoring coordination system started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start monitoring coordination: {e}")
            self.is_running = False
            raise
    
    async def stop_coordination(self):
        """Stop the monitoring coordination system."""
        if not self.is_running:
            logger.warning("Monitoring coordination is not running")
            return
        
        logger.info("Stopping monitoring coordination system")
        self.is_running = False
        
        # Cancel tasks
        if self.discovery_task and not self.discovery_task.done():
            self.discovery_task.cancel()
        
        if self.coordination_task and not self.coordination_task.done():
            self.coordination_task.cancel()
        
        # Wait for tasks to complete
        tasks = [t for t in [self.discovery_task, self.coordination_task] if t]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        
        logger.info("Monitoring coordination system stopped")
    
    async def _component_discovery_loop(self):
        """Main loop for component discovery."""
        logger.info("Starting component discovery loop")
        
        while self.is_running:
            try:
                # Discover components
                new_components = await self._discover_components()
                
                # Integrate new components
                for component in new_components:
                    if component not in self.integrated_components:
                        await self._integrate_component(component)
                
                self.discovery_count += 1
                
            except Exception as e:
                logger.error(f"Error in component discovery loop: {e}")
            
            await asyncio.sleep(self.discovery_config.discovery_interval)
    
    async def _coordination_loop(self):
        """Main loop for monitoring coordination."""
        logger.info("Starting monitoring coordination loop")
        
        while self.is_running:
            try:
                # Update integration status
                await self._update_integration_status()
                
                # Check for failed integrations
                await self._handle_failed_integrations()
                
                # Generate coordination report
                await self._generate_coordination_report()
                
            except Exception as e:
                logger.error(f"Error in coordination loop: {e}")
            
            await asyncio.sleep(30)  # 30 second coordination interval
    
    async def _discover_components(self) -> List[str]:
        """Discover components that need monitoring integration."""
        components = []
        
        try:
            # Discover agents
            if self.discovery_config.auto_discover_agents:
                agent_components = await self._discover_agent_components()
                components.extend(agent_components)
            
            # Discover workflows
            if self.discovery_config.auto_discover_workflows:
                workflow_components = await self._discover_workflow_components()
                components.extend(workflow_components)
            
            # Discover MCP servers
            if self.discovery_config.auto_discover_mcp_servers:
                mcp_components = await self._discover_mcp_server_components()
                components.extend(mcp_components)
            
            # Discover databases
            if self.discovery_config.auto_discover_databases:
                db_components = await self._discover_database_components()
                components.extend(db_components)
            
            # Filter out already discovered components
            new_components = [c for c in components if c not in self.discovered_components]
            
            # Update discovered components
            self.discovered_components.update(new_components)
            
            if new_components:
                logger.info(f"Discovered {len(new_components)} new components: {new_components}")
            
            return new_components
            
        except Exception as e:
            logger.error(f"Error discovering components: {e}")
            return []
    
    async def _discover_agent_components(self) -> List[str]:
        """Discover agent components."""
        components = []
        
        try:
            # Use agent registry if available
            if self.agent_registry:
                components.extend(list(self.agent_registry.keys()))
            else:
                # Fallback to pattern-based discovery
                components = await self._discover_by_patterns(self.discovery_config.agent_patterns)
            
            return components
            
        except Exception as e:
            logger.error(f"Error discovering agent components: {e}")
            return []
    
    async def _discover_workflow_components(self) -> List[str]:
        """Discover workflow components."""
        components = []
        
        try:
            # Use workflow registry if available
            if self.workflow_registry:
                components.extend(list(self.workflow_registry.keys()))
            else:
                # Fallback to pattern-based discovery
                components = await self._discover_by_patterns(self.discovery_config.workflow_patterns)
            
            return components
            
        except Exception as e:
            logger.error(f"Error discovering workflow components: {e}")
            return []
    
    async def _discover_mcp_server_components(self) -> List[str]:
        """Discover MCP server components."""
        components = []
        
        try:
            # Use MCP server registry if available
            if self.mcp_server_registry:
                components.extend(list(self.mcp_server_registry.keys()))
            else:
                # Fallback to pattern-based discovery
                components = await self._discover_by_patterns(self.discovery_config.mcp_patterns)
            
            return components
            
        except Exception as e:
            logger.error(f"Error discovering MCP server components: {e}")
            return []
    
    async def _discover_database_components(self) -> List[str]:
        """Discover database components."""
        components = []
        
        try:
            # Use database registry if available
            if self.database_registry:
                components.extend(list(self.database_registry.keys()))
            else:
                # Fallback to pattern-based discovery
                components = await self._discover_by_patterns(self.discovery_config.database_patterns)
            
            return components
            
        except Exception as e:
            logger.error(f"Error discovering database components: {e}")
            return []
    
    async def _discover_by_patterns(self, patterns: List[str]) -> List[str]:
        """Discover components by pattern matching."""
        # This is a placeholder implementation
        # In a real system, this would scan the codebase or registry for matching components
        components = []
        
        # Example patterns for demonstration
        if "*Agent" in patterns:
            components.extend([
                "RequirementsAgent", "PlannerAgent", "DeveloperAgent", "TesterAgent",
                "SystemMonitorAgent", "AlertManagerAgent", "CostMonitoringAgent"
            ])
        
        if "*Workflow" in patterns:
            components.extend([
                "PlanningWorkflow", "DevelopmentWorkflow", "TestingWorkflow",
                "MonitoringWorkflow", "ErrorHandlingWorkflow"
            ])
        
        if "*MCP*" in patterns:
            components.extend([
                "ZenMCPServer", "DockaShellMCPServer", "GitHubMCPServer"
            ])
        
        if "*DB*" in patterns or "*database*" in patterns:
            components.extend([
                "PostgreSQL", "Redis", "TemporalDB"
            ])
        
        return components
    
    async def _integrate_component(self, component_name: str):
        """Integrate monitoring with a specific component."""
        try:
            logger.info(f"Integrating monitoring with component: {component_name}")
            
            # Determine component type and configuration
            component_type = self._determine_component_type(component_name)
            config = self._get_component_config(component_name, component_type)
            
            # Register component with integration manager
            self.integration_manager.register_component(component_name, config)
            
            # Mark as integrated
            self.integrated_components.add(component_name)
            self.integration_count += 1
            
            # Remove from failed integrations if present
            if component_name in self.failed_integrations:
                del self.failed_integrations[component_name]
            
            logger.info(f"Successfully integrated monitoring with component: {component_name}")
            
        except Exception as e:
            logger.error(f"Failed to integrate component {component_name}: {e}")
            self.failed_integrations[component_name] = str(e)
    
    def _determine_component_type(self, component_name: str) -> str:
        """Determine the type of a component based on its name."""
        name_lower = component_name.lower()
        
        if "agent" in name_lower:
            return "agent"
        elif "workflow" in name_lower:
            return "workflow"
        elif "mcp" in name_lower:
            return "mcp_server"
        elif any(db_term in name_lower for db_term in ["db", "database", "postgres", "redis", "temporal"]):
            return "database"
        else:
            return "unknown"
    
    def _get_component_config(self, component_name: str, component_type: str) -> ComponentIntegrationConfig:
        """Get the monitoring configuration for a component."""
        base_config = ComponentIntegrationConfig()
        
        # Customize configuration based on component type
        if component_type == "agent":
            return ComponentIntegrationConfig(
                enable_observability=True,
                enable_performance_monitoring=True,
                enable_security_monitoring=True,
                trace_attributes={
                    "component.type": "agent",
                    "component.name": component_name
                },
                monitor_execution_time=True,
                monitor_error_rates=True,
                enable_alerts=True
            )
        
        elif component_type == "workflow":
            return ComponentIntegrationConfig(
                enable_observability=True,
                enable_performance_monitoring=True,
                enable_security_monitoring=False,
                trace_attributes={
                    "component.type": "workflow",
                    "component.name": component_name
                },
                monitor_execution_time=True,
                monitor_resource_usage=True,
                enable_alerts=True
            )
        
        elif component_type == "mcp_server":
            return ComponentIntegrationConfig(
                enable_observability=True,
                enable_performance_monitoring=True,
                enable_security_monitoring=True,
                trace_attributes={
                    "component.type": "mcp_server",
                    "component.name": component_name
                },
                monitor_execution_time=True,
                monitor_access_patterns=True,
                enable_alerts=True
            )
        
        elif component_type == "database":
            return ComponentIntegrationConfig(
                enable_observability=True,
                enable_performance_monitoring=True,
                enable_security_monitoring=True,
                trace_attributes={
                    "component.type": "database",
                    "component.name": component_name
                },
                monitor_execution_time=True,
                monitor_data_access=True,
                enable_alerts=True
            )
        
        else:
            # Default configuration for unknown components
            return base_config
    
    async def _update_integration_status(self):
        """Update the status of component integrations."""
        try:
            # Check integration health
            for component in list(self.integrated_components):
                config = self.integration_manager.get_component_config(component)
                if not config:
                    # Component was unregistered
                    self.integrated_components.remove(component)
                    logger.warning(f"Component {component} was unregistered")
            
            # Log status
            logger.debug(f"Integration status: {len(self.integrated_components)} integrated, "
                        f"{len(self.failed_integrations)} failed")
            
        except Exception as e:
            logger.error(f"Error updating integration status: {e}")
    
    async def _handle_failed_integrations(self):
        """Handle failed component integrations."""
        try:
            # Retry failed integrations (with exponential backoff)
            for component, error in list(self.failed_integrations.items()):
                # For now, just log the failures
                # In a real system, you might implement retry logic here
                logger.warning(f"Failed integration for {component}: {error}")
            
        except Exception as e:
            logger.error(f"Error handling failed integrations: {e}")
    
    async def _generate_coordination_report(self):
        """Generate a coordination report."""
        try:
            report = {
                "timestamp": datetime.utcnow().isoformat(),
                "uptime": (datetime.utcnow() - self.start_time).total_seconds(),
                "discovery_count": self.discovery_count,
                "integration_count": self.integration_count,
                "discovered_components": len(self.discovered_components),
                "integrated_components": len(self.integrated_components),
                "failed_integrations": len(self.failed_integrations),
                "integration_rate": (len(self.integrated_components) / len(self.discovered_components) * 100) 
                                  if self.discovered_components else 0
            }
            
            # Log report periodically
            if self.coordination_task and self.coordination_task.done():
                logger.info(f"Coordination report: {report}")
            
        except Exception as e:
            logger.error(f"Error generating coordination report: {e}")
    
    def set_agent_registry(self, registry: Dict[str, Any]):
        """Set the agent registry for discovery."""
        self.agent_registry = registry
        logger.info("Agent registry set for monitoring coordination")
    
    def set_workflow_registry(self, registry: Dict[str, Any]):
        """Set the workflow registry for discovery."""
        self.workflow_registry = registry
        logger.info("Workflow registry set for monitoring coordination")
    
    def set_mcp_server_registry(self, registry: Dict[str, Any]):
        """Set the MCP server registry for discovery."""
        self.mcp_server_registry = registry
        logger.info("MCP server registry set for monitoring coordination")
    
    def set_database_registry(self, registry: Dict[str, Any]):
        """Set the database registry for discovery."""
        self.database_registry = registry
        logger.info("Database registry set for monitoring coordination")
    
    def get_coordination_status(self) -> Dict[str, Any]:
        """Get the current coordination status."""
        return {
            "is_running": self.is_running,
            "discovered_components": list(self.discovered_components),
            "integrated_components": list(self.integrated_components),
            "failed_integrations": self.failed_integrations.copy(),
            "uptime": (datetime.utcnow() - self.start_time).total_seconds(),
            "discovery_count": self.discovery_count,
            "integration_count": self.integration_count,
            "configuration": {
                "auto_discover_agents": self.discovery_config.auto_discover_agents,
                "auto_discover_workflows": self.discovery_config.auto_discover_workflows,
                "auto_discover_mcp_servers": self.discovery_config.auto_discover_mcp_servers,
                "auto_discover_databases": self.discovery_config.auto_discover_databases,
                "discovery_interval": self.discovery_config.discovery_interval
            }
        }
    
    async def manually_integrate_component(self, component_name: str, 
                                         config: Optional[ComponentIntegrationConfig] = None):
        """Manually integrate a component with monitoring."""
        try:
            if config is None:
                component_type = self._determine_component_type(component_name)
                config = self._get_component_config(component_name, component_type)
            
            await self._integrate_component(component_name)
            logger.info(f"Manually integrated component: {component_name}")
            
        except Exception as e:
            logger.error(f"Failed to manually integrate component {component_name}: {e}")
            raise
    
    async def remove_component_integration(self, component_name: str):
        """Remove monitoring integration from a component."""
        try:
            self.integration_manager.unregister_component(component_name)
            
            if component_name in self.integrated_components:
                self.integrated_components.remove(component_name)
            
            if component_name in self.failed_integrations:
                del self.failed_integrations[component_name]
            
            logger.info(f"Removed monitoring integration from component: {component_name}")
            
        except Exception as e:
            logger.error(f"Failed to remove integration from component {component_name}: {e}")
            raise


# Global monitoring coordinator instance
_monitoring_coordinator: Optional[MonitoringCoordinator] = None


def get_monitoring_coordinator() -> MonitoringCoordinator:
    """Get the global monitoring coordinator."""
    global _monitoring_coordinator
    if _monitoring_coordinator is None:
        _monitoring_coordinator = MonitoringCoordinator()
    return _monitoring_coordinator


def initialize_monitoring_coordination(discovery_config: Optional[ComponentDiscoveryConfig] = None) -> MonitoringCoordinator:
    """Initialize the global monitoring coordination system."""
    global _monitoring_coordinator
    if _monitoring_coordinator is None:
        _monitoring_coordinator = MonitoringCoordinator(discovery_config)
    return _monitoring_coordinator


# Convenience functions for component integration
async def integrate_agent_monitoring(agent_name: str, custom_config: Optional[ComponentIntegrationConfig] = None):
    """Convenience function to integrate monitoring with an agent."""
    coordinator = get_monitoring_coordinator()
    await coordinator.manually_integrate_component(agent_name, custom_config)


async def integrate_workflow_monitoring(workflow_name: str, custom_config: Optional[ComponentIntegrationConfig] = None):
    """Convenience function to integrate monitoring with a workflow."""
    coordinator = get_monitoring_coordinator()
    await coordinator.manually_integrate_component(workflow_name, custom_config)


async def integrate_mcp_server_monitoring(mcp_server_name: str, custom_config: Optional[ComponentIntegrationConfig] = None):
    """Convenience function to integrate monitoring with an MCP server."""
    coordinator = get_monitoring_coordinator()
    await coordinator.manually_integrate_component(mcp_server_name, custom_config)


async def integrate_database_monitoring(database_name: str, custom_config: Optional[ComponentIntegrationConfig] = None):
    """Convenience function to integrate monitoring with a database."""
    coordinator = get_monitoring_coordinator()
    await coordinator.manually_integrate_component(database_name, custom_config)


def get_coordination_status() -> Dict[str, Any]:
    """Get the current monitoring coordination status."""
    coordinator = get_monitoring_coordinator()
    return coordinator.get_coordination_status()


def get_integrated_components() -> List[str]:
    """Get list of all integrated components."""
    coordinator = get_monitoring_coordinator()
    return list(coordinator.integrated_components) 