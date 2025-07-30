"""
Observability initialization for OrchestratorAI.

This module provides initialization functions to set up the observability
system and integrate it with existing OrchestratorAI components.
"""

import os
import sys
from typing import Optional
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.utils.observability import (
    ObservabilityConfig,
    initialize_observability,
    get_observability_manager,
    get_performance_monitor,
    get_tracer,
    get_meter
)
from loguru import logger


def setup_observability_for_orchestrator() -> None:
    """Set up observability for the OrchestratorAI system."""
    
    # Create observability configuration
    config = ObservabilityConfig(
        service_name="orchestrator-ai",
        service_version="1.0.0",
        service_instance_id=os.getenv("SERVICE_INSTANCE_ID"),
        tracing_enabled=True,
        jaeger_endpoint=os.getenv("JAEGER_ENDPOINT", "http://localhost:4318/v1/traces"),
        console_tracing=True,
        metrics_enabled=True,
        prometheus_endpoint=os.getenv("PROMETHEUS_ENDPOINT", "http://localhost:4318/v1/metrics"),
        console_metrics=True,
        performance_monitoring_enabled=True
    )
    
    try:
        # Initialize the observability system
        observability_manager = initialize_observability(config)
        logger.info("Observability system initialized successfully")
        
        # Log the configuration
        logger.info(f"Tracing enabled: {config.tracing_enabled}")
        logger.info(f"Jaeger endpoint: {config.jaeger_endpoint}")
        logger.info(f"Metrics enabled: {config.metrics_enabled}")
        logger.info(f"Prometheus endpoint: {config.prometheus_endpoint}")
        
        return observability_manager
        
    except Exception as e:
        logger.error(f"Failed to initialize observability system: {e}")
        raise


def get_orchestrator_tracer():
    """Get the tracer for OrchestratorAI components."""
    try:
        return get_tracer()
    except RuntimeError:
        logger.warning("Observability system not initialized, using default tracer")
        from opentelemetry import trace
        return trace.get_tracer("orchestrator-ai")


def get_orchestrator_meter():
    """Get the meter for OrchestratorAI components."""
    try:
        return get_meter()
    except RuntimeError:
        logger.warning("Observability system not initialized, using default meter")
        from opentelemetry import metrics
        return metrics.get_meter("orchestrator-ai")


def get_orchestrator_performance_monitor():
    """Get the performance monitor for OrchestratorAI components."""
    try:
        return get_performance_monitor()
    except RuntimeError:
        logger.warning("Performance monitoring not initialized")
        return None


def instrument_agent(agent_class):
    """Decorator to instrument an agent class with observability."""
    from functools import wraps
    from opentelemetry import trace
    import time
    
    def decorator(cls):
        original_init = cls.__init__
        original_execute = getattr(cls, 'execute', None)
        
        @wraps(original_init)
        def instrumented_init(self, *args, **kwargs):
            original_init(self, *args, **kwargs)
            self.tracer = get_orchestrator_tracer()
            self.meter = get_orchestrator_meter()
            self.performance_monitor = get_orchestrator_performance_monitor()
            
        if original_execute:
            @wraps(original_execute)
            def instrumented_execute(self, *args, **kwargs):
                with self.tracer.start_as_current_span(
                    f"{cls.__name__}.execute",
                    attributes={
                        "agent.type": cls.__name__,
                        "agent.id": getattr(self, 'id', 'unknown')
                    }
                ) as span:
                    try:
                        start_time = time.time()
                        result = original_execute(self, *args, **kwargs)
                        duration = time.time() - start_time
                        
                        # Record metrics
                        if self.performance_monitor:
                            self.performance_monitor.record_agent_execution(
                                cls.__name__, duration
                            )
                        
                        span.set_attribute("execution.duration", duration)
                        span.set_attribute("execution.success", True)
                        return result
                        
                    except Exception as e:
                        span.record_exception(e)
                        span.set_attribute("execution.success", False)
                        span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
                        
                        # Record error metrics
                        if self.performance_monitor:
                            self.performance_monitor.record_error(
                                type(e).__name__, cls.__name__
                            )
                        raise
        
        cls.__init__ = instrumented_init
        if original_execute:
            cls.execute = instrumented_execute
            
        return cls
    
    return decorator


def instrument_workflow(workflow_class):
    """Decorator to instrument a workflow class with observability."""
    from functools import wraps
    from opentelemetry import trace
    import time
    
    def decorator(cls):
        original_init = cls.__init__
        original_run = getattr(cls, 'run', None)
        
        @wraps(original_init)
        def instrumented_init(self, *args, **kwargs):
            original_init(self, *args, **kwargs)
            self.tracer = get_orchestrator_tracer()
            self.meter = get_orchestrator_meter()
            self.performance_monitor = get_orchestrator_performance_monitor()
            
        if original_run:
            @wraps(original_run)
            def instrumented_run(self, *args, **kwargs):
                with self.tracer.start_as_current_span(
                    f"{cls.__name__}.run",
                    attributes={
                        "workflow.type": cls.__name__,
                        "workflow.id": getattr(self, 'id', 'unknown')
                    }
                ) as span:
                    try:
                        start_time = time.time()
                        result = original_run(self, *args, **kwargs)
                        duration = time.time() - start_time
                        
                        # Record metrics
                        if self.performance_monitor:
                            self.performance_monitor.record_workflow_duration(
                                cls.__name__, duration
                            )
                        
                        span.set_attribute("execution.duration", duration)
                        span.set_attribute("execution.success", True)
                        return result
                        
                    except Exception as e:
                        span.record_exception(e)
                        span.set_attribute("execution.success", False)
                        span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
                        
                        # Record error metrics
                        if self.performance_monitor:
                            self.performance_monitor.record_error(
                                type(e).__name__, cls.__name__
                            )
                        raise
        
        cls.__init__ = instrumented_init
        if original_run:
            cls.run = instrumented_run
            
        return cls
    
    return decorator


def create_observability_context():
    """Create a context object with observability utilities."""
    return {
        'tracer': get_orchestrator_tracer(),
        'meter': get_orchestrator_meter(),
        'performance_monitor': get_orchestrator_performance_monitor(),
        'observability_manager': get_observability_manager() if 'observability_manager' in globals() else None
    }


if __name__ == "__main__":
    # Initialize observability when run directly
    setup_observability_for_orchestrator()
    logger.info("Observability initialization complete") 