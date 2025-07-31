"""
Monitoring Integration Manager for Phase 10.1.3.

This module provides utilities and decorators for integrating monitoring
(observability, performance, and security) with all OrchestratorAI components.
"""

import asyncio
import functools
import time
from typing import Dict, List, Optional, Any, Callable, Type, Union
from dataclasses import dataclass, field
from datetime import datetime
from loguru import logger

from opentelemetry import trace
from opentelemetry.trace import Span, Status, StatusCode

from .observability import (
    get_observability_manager, get_performance_monitor, get_tracer,
    traced_operation, monitored_operation, PerformanceMonitor
)
from .observability_init import setup_observability_for_orchestrator
from ..models.monitoring import (
    Alert, AlertSeverity, AlertStatus, SystemComponent
)


@dataclass
class ComponentIntegrationConfig:
    """Configuration for component monitoring integration."""
    
    # Integration settings
    enable_observability: bool = True
    enable_performance_monitoring: bool = True
    enable_security_monitoring: bool = True
    
    # Tracing settings
    trace_operations: bool = True
    trace_attributes: Dict[str, Any] = field(default_factory=dict)
    
    # Performance monitoring settings
    monitor_execution_time: bool = True
    monitor_resource_usage: bool = True
    monitor_error_rates: bool = True
    
    # Security monitoring settings
    monitor_access_patterns: bool = True
    monitor_data_access: bool = True
    monitor_authentication: bool = True
    
    # Alert settings
    enable_alerts: bool = True
    alert_thresholds: Dict[str, float] = field(default_factory=dict)


class MonitoringIntegrationManager:
    """
    Central manager for monitoring integration across all system components.
    """
    
    def __init__(self):
        self.integrated_components: Dict[str, ComponentIntegrationConfig] = {}
        self.monitoring_data: Dict[str, Any] = {}
        self.alert_manager = None  # Will be set by external system
        self.is_initialized = False
        
    def initialize(self):
        """Initialize the monitoring integration manager."""
        if self.is_initialized:
            return
            
        try:
            # Ensure observability is set up
            setup_observability_for_orchestrator()
            
            # Get monitoring components
            self.observability_manager = get_observability_manager()
            self.performance_monitor = get_performance_monitor()
            self.tracer = get_tracer()
            
            self.is_initialized = True
            logger.info("Monitoring Integration Manager initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Monitoring Integration Manager: {e}")
            raise
    
    def register_component(self, component_name: str, config: ComponentIntegrationConfig):
        """Register a component for monitoring integration."""
        self.integrated_components[component_name] = config
        logger.info(f"Registered component for monitoring integration: {component_name}")
    
    def unregister_component(self, component_name: str):
        """Unregister a component from monitoring integration."""
        if component_name in self.integrated_components:
            del self.integrated_components[component_name]
            logger.info(f"Unregistered component from monitoring integration: {component_name}")
    
    def get_component_config(self, component_name: str) -> Optional[ComponentIntegrationConfig]:
        """Get the integration configuration for a component."""
        return self.integrated_components.get(component_name)
    
    def set_alert_manager(self, alert_manager):
        """Set the alert manager for creating alerts."""
        self.alert_manager = alert_manager
    
    async def create_alert(self, title: str, message: str, severity: AlertSeverity, 
                          component: SystemComponent, source_id: str, tags: List[str] = None):
        """Create an alert through the alert manager."""
        if self.alert_manager:
            await self.alert_manager.create_alert(
                title=title,
                message=message,
                severity=severity,
                component=component,
                source_id=source_id,
                tags=tags or []
            )
        else:
            logger.warning(f"Alert manager not set, cannot create alert: {title}")


# Global monitoring integration manager instance
_monitoring_integration_manager: Optional[MonitoringIntegrationManager] = None


def get_monitoring_integration_manager() -> MonitoringIntegrationManager:
    """Get the global monitoring integration manager."""
    global _monitoring_integration_manager
    if _monitoring_integration_manager is None:
        _monitoring_integration_manager = MonitoringIntegrationManager()
        _monitoring_integration_manager.initialize()
    return _monitoring_integration_manager


def integrate_monitoring(component_name: str, config: Optional[ComponentIntegrationConfig] = None):
    """
    Decorator to integrate monitoring with a component.
    
    Args:
        component_name: Name of the component to integrate
        config: Integration configuration
    """
    def decorator(cls_or_func):
        if isinstance(cls_or_func, type):
            # Class decorator
            return _integrate_class_monitoring(cls_or_func, component_name, config)
        else:
            # Function decorator
            return _integrate_function_monitoring(cls_or_func, component_name, config)
    return decorator


def _integrate_class_monitoring(cls: Type, component_name: str, 
                               config: Optional[ComponentIntegrationConfig]):
    """Integrate monitoring with a class."""
    config = config or ComponentIntegrationConfig()
    
    # Register component
    manager = get_monitoring_integration_manager()
    manager.register_component(component_name, config)
    
    # Store original methods
    original_init = cls.__init__
    original_methods = {}
    
    # Find methods to instrument
    methods_to_instrument = []
    for attr_name in dir(cls):
        attr = getattr(cls, attr_name)
        if callable(attr) and not attr_name.startswith('_'):
            methods_to_instrument.append(attr_name)
            original_methods[attr_name] = attr
    
    @functools.wraps(original_init)
    def instrumented_init(self, *args, **kwargs):
        # Call original init
        original_init(self, *args, **kwargs)
        
        # Add monitoring attributes
        self._monitoring_component_name = component_name
        self._monitoring_config = config
        self._monitoring_manager = manager
        
        # Add monitoring methods
        self._monitoring_tracer = manager.tracer
        self._monitoring_performance_monitor = manager.performance_monitor
        
        logger.debug(f"Initialized monitoring for component: {component_name}")
    
    # Instrument methods
    for method_name in methods_to_instrument:
        original_method = original_methods[method_name]
        
        @functools.wraps(original_method)
        def instrumented_method(self, *args, method_name=method_name, **kwargs):
            return _execute_with_monitoring(
                self, method_name, original_methods[method_name], 
                args, kwargs, component_name, config
            )
        
        setattr(cls, method_name, instrumented_method)
    
    cls.__init__ = instrumented_init
    return cls


def _integrate_function_monitoring(func: Callable, component_name: str,
                                  config: Optional[ComponentIntegrationConfig]):
    """Integrate monitoring with a function."""
    config = config or ComponentIntegrationConfig()
    
    # Register component
    manager = get_monitoring_integration_manager()
    manager.register_component(component_name, config)
    
    @functools.wraps(func)
    def instrumented_func(*args, **kwargs):
        return _execute_with_monitoring(
            None, func.__name__, func, args, kwargs, component_name, config
        )
    
    return instrumented_func


async def _execute_with_monitoring(self, method_name: str, original_method: Callable,
                                  args: tuple, kwargs: dict, component_name: str,
                                  config: ComponentIntegrationConfig):
    """Execute a method with comprehensive monitoring."""
    manager = get_monitoring_integration_manager()
    start_time = time.time()
    
    # Prepare tracing attributes
    trace_attrs = {
        "component.name": component_name,
        "method.name": method_name,
        "monitoring.enabled": True
    }
    trace_attrs.update(config.trace_attributes)
    
    # Execute with tracing
    if config.enable_observability and config.trace_operations:
        with manager.tracer.start_as_current_span(
            f"{component_name}.{method_name}",
            attributes=trace_attrs
        ) as span:
            try:
                # Execute the method
                if asyncio.iscoroutinefunction(original_method):
                    result = await original_method(*args, **kwargs)
                else:
                    result = original_method(*args, **kwargs)
                
                # Record success metrics
                duration = time.time() - start_time
                _record_success_metrics(manager, component_name, method_name, duration, config)
                
                # Set span attributes
                span.set_attribute("execution.duration", duration)
                span.set_attribute("execution.success", True)
                
                return result
                
            except Exception as e:
                # Record error metrics
                duration = time.time() - start_time
                _record_error_metrics(manager, component_name, method_name, duration, e, config)
                
                # Set span attributes
                span.record_exception(e)
                span.set_attribute("execution.duration", duration)
                span.set_attribute("execution.success", False)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                
                # Create alert if enabled
                if config.enable_alerts:
                    await _create_error_alert(manager, component_name, method_name, e)
                
                raise
    else:
        # Execute without tracing
        try:
            if asyncio.iscoroutinefunction(original_method):
                result = await original_method(*args, **kwargs)
            else:
                result = original_method(*args, **kwargs)
            
            # Record success metrics
            duration = time.time() - start_time
            _record_success_metrics(manager, component_name, method_name, duration, config)
            
            return result
            
        except Exception as e:
            # Record error metrics
            duration = time.time() - start_time
            _record_error_metrics(manager, component_name, method_name, duration, e, config)
            
            # Create alert if enabled
            if config.enable_alerts:
                await _create_error_alert(manager, component_name, method_name, e)
            
            raise


def _record_success_metrics(manager: MonitoringIntegrationManager, component_name: str,
                           method_name: str, duration: float, config: ComponentIntegrationConfig):
    """Record success metrics."""
    if not config.enable_performance_monitoring or not manager.performance_monitor:
        return
    
    try:
        # Record execution time
        if config.monitor_execution_time:
            manager.performance_monitor.record_task_duration(
                "component_execution",
                duration,
                component=component_name,
                method=method_name
            )
        
        # Record success
        manager.performance_monitor.record_task_success(
            "component_operation",
            component=component_name,
            method=method_name
        )
        
    except Exception as e:
        logger.error(f"Error recording success metrics: {e}")


def _record_error_metrics(manager: MonitoringIntegrationManager, component_name: str,
                         method_name: str, duration: float, error: Exception,
                         config: ComponentIntegrationConfig):
    """Record error metrics."""
    if not config.enable_performance_monitoring or not manager.performance_monitor:
        return
    
    try:
        # Record execution time
        if config.monitor_execution_time:
            manager.performance_monitor.record_task_duration(
                "component_execution",
                duration,
                component=component_name,
                method=method_name
            )
        
        # Record failure
        manager.performance_monitor.record_task_failure(
            "component_operation",
            type(error).__name__,
            component=component_name,
            method=method_name
        )
        
        # Record error
        if config.monitor_error_rates:
            manager.performance_monitor.record_error(
                type(error).__name__,
                component_name,
                method=method_name
            )
        
    except Exception as e:
        logger.error(f"Error recording error metrics: {e}")


async def _create_error_alert(manager: MonitoringIntegrationManager, component_name: str,
                             method_name: str, error: Exception):
    """Create an error alert."""
    try:
        await manager.create_alert(
            title=f"Component Error: {component_name}.{method_name}",
            message=f"Error in {component_name}.{method_name}: {str(error)}",
            severity=AlertSeverity.WARNING,
            component=SystemComponent.MONITORING,
            source_id=f"{component_name}_{method_name}",
            tags=["component_error", component_name, method_name]
        )
    except Exception as e:
        logger.error(f"Error creating alert: {e}")


# Convenience decorators for specific monitoring types
def integrate_observability(component_name: str, trace_attributes: Dict[str, Any] = None):
    """Decorator to integrate only observability with a component."""
    config = ComponentIntegrationConfig(
        enable_observability=True,
        enable_performance_monitoring=False,
        enable_security_monitoring=False,
        trace_attributes=trace_attributes or {}
    )
    return integrate_monitoring(component_name, config)


def integrate_performance_monitoring(component_name: str, alert_thresholds: Dict[str, float] = None):
    """Decorator to integrate only performance monitoring with a component."""
    config = ComponentIntegrationConfig(
        enable_observability=False,
        enable_performance_monitoring=True,
        enable_security_monitoring=False,
        alert_thresholds=alert_thresholds or {}
    )
    return integrate_monitoring(component_name, config)


def integrate_security_monitoring(component_name: str):
    """Decorator to integrate only security monitoring with a component."""
    config = ComponentIntegrationConfig(
        enable_observability=False,
        enable_performance_monitoring=False,
        enable_security_monitoring=True
    )
    return integrate_monitoring(component_name, config)


# Context managers for manual monitoring integration
@contextmanager
def monitored_component_operation(component_name: str, operation_name: str,
                                 config: Optional[ComponentIntegrationConfig] = None):
    """Context manager for monitoring component operations."""
    config = config or ComponentIntegrationConfig()
    manager = get_monitoring_integration_manager()
    start_time = time.time()
    
    # Prepare tracing attributes
    trace_attrs = {
        "component.name": component_name,
        "operation.name": operation_name,
        "monitoring.enabled": True
    }
    trace_attrs.update(config.trace_attributes)
    
    if config.enable_observability and config.trace_operations:
        with manager.tracer.start_as_current_span(
            f"{component_name}.{operation_name}",
            attributes=trace_attrs
        ) as span:
            try:
                yield span
                duration = time.time() - start_time
                _record_success_metrics(manager, component_name, operation_name, duration, config)
                span.set_attribute("execution.duration", duration)
                span.set_attribute("execution.success", True)
            except Exception as e:
                duration = time.time() - start_time
                _record_error_metrics(manager, component_name, operation_name, duration, e, config)
                span.record_exception(e)
                span.set_attribute("execution.duration", duration)
                span.set_attribute("execution.success", False)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                if config.enable_alerts:
                    # Note: This would need to be handled in an async context
                    logger.warning(f"Alert creation skipped in sync context: {e}")
                raise
    else:
        try:
            yield None
            duration = time.time() - start_time
            _record_success_metrics(manager, component_name, operation_name, duration, config)
        except Exception as e:
            duration = time.time() - start_time
            _record_error_metrics(manager, component_name, operation_name, duration, e, config)
            if config.enable_alerts:
                # Note: This would need to be handled in an async context
                logger.warning(f"Alert creation skipped in sync context: {e}")
            raise


async def async_monitored_component_operation(component_name: str, operation_name: str,
                                             config: Optional[ComponentIntegrationConfig] = None):
    """Async context manager for monitoring component operations."""
    config = config or ComponentIntegrationConfig()
    manager = get_monitoring_integration_manager()
    start_time = time.time()
    
    # Prepare tracing attributes
    trace_attrs = {
        "component.name": component_name,
        "operation.name": operation_name,
        "monitoring.enabled": True
    }
    trace_attrs.update(config.trace_attributes)
    
    if config.enable_observability and config.trace_operations:
        with manager.tracer.start_as_current_span(
            f"{component_name}.{operation_name}",
            attributes=trace_attrs
        ) as span:
            try:
                yield span
                duration = time.time() - start_time
                _record_success_metrics(manager, component_name, operation_name, duration, config)
                span.set_attribute("execution.duration", duration)
                span.set_attribute("execution.success", True)
            except Exception as e:
                duration = time.time() - start_time
                _record_error_metrics(manager, component_name, operation_name, duration, e, config)
                span.record_exception(e)
                span.set_attribute("execution.duration", duration)
                span.set_attribute("execution.success", False)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                if config.enable_alerts:
                    await _create_error_alert(manager, component_name, operation_name, e)
                raise
    else:
        try:
            yield None
            duration = time.time() - start_time
            _record_success_metrics(manager, component_name, operation_name, duration, config)
        except Exception as e:
            duration = time.time() - start_time
            _record_error_metrics(manager, component_name, operation_name, duration, e, config)
            if config.enable_alerts:
                await _create_error_alert(manager, component_name, operation_name, e)
            raise


# Utility functions for monitoring integration
def get_component_monitoring_status(component_name: str) -> Dict[str, Any]:
    """Get the monitoring status for a component."""
    manager = get_monitoring_integration_manager()
    config = manager.get_component_config(component_name)
    
    if not config:
        return {"integrated": False}
    
    return {
        "integrated": True,
        "observability_enabled": config.enable_observability,
        "performance_monitoring_enabled": config.enable_performance_monitoring,
        "security_monitoring_enabled": config.enable_security_monitoring,
        "alert_enabled": config.enable_alerts
    }


def get_all_integrated_components() -> List[str]:
    """Get list of all integrated components."""
    manager = get_monitoring_integration_manager()
    return list(manager.integrated_components.keys())


def update_component_config(component_name: str, config: ComponentIntegrationConfig):
    """Update the monitoring configuration for a component."""
    manager = get_monitoring_integration_manager()
    manager.register_component(component_name, config)
    logger.info(f"Updated monitoring configuration for component: {component_name}")


# Import contextmanager
from contextlib import contextmanager 