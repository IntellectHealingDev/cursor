"""
Observability utilities for OrchestratorAI.

This module provides comprehensive observability setup including:
- OpenTelemetry instrumentation
- Metrics collection
- Distributed tracing
- Performance monitoring
"""

import os
import time
from contextlib import contextmanager
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from datetime import datetime

from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader, ConsoleMetricExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.asyncio import AsyncioInstrumentor
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.propagate import set_global_textmap

from loguru import logger


@dataclass
class ObservabilityConfig:
    """Configuration for observability components."""
    
    # Service identification
    service_name: str = "orchestrator-ai"
    service_version: str = "1.0.0"
    service_instance_id: Optional[str] = None
    
    # Tracing configuration
    tracing_enabled: bool = True
    trace_sample_rate: float = 1.0
    jaeger_endpoint: Optional[str] = None  # e.g., "http://localhost:4318/v1/traces"
    console_tracing: bool = True
    
    # Metrics configuration
    metrics_enabled: bool = True
    prometheus_endpoint: Optional[str] = None  # e.g., "http://localhost:4318/v1/metrics"
    console_metrics: bool = True
    metrics_export_interval: int = 15  # seconds
    
    # Logging configuration
    logging_enabled: bool = True
    log_level: str = "INFO"
    
    # Performance monitoring
    performance_monitoring_enabled: bool = True


class ObservabilityManager:
    """Manages observability setup and provides utilities for monitoring."""
    
    def __init__(self, config: ObservabilityConfig):
        self.config = config
        self.tracer_provider: Optional[TracerProvider] = None
        self.meter_provider: Optional[MeterProvider] = None
        self.tracer: Optional[trace.Tracer] = None
        self.meter: Optional[metrics.Meter] = None
        self._initialized = False
        
    def initialize(self) -> None:
        """Initialize the observability system."""
        if self._initialized:
            logger.warning("Observability system already initialized")
            return
            
        try:
            # Set up resource attributes
            resource_attrs = {
                "service.name": self.config.service_name,
                "service.version": self.config.service_version,
            }
            if self.config.service_instance_id:
                resource_attrs["service.instance.id"] = self.config.service_instance_id
                
            resource = Resource.create(resource_attrs)
            
            # Initialize tracing
            if self.config.tracing_enabled:
                self._setup_tracing(resource)
                
            # Initialize metrics
            if self.config.metrics_enabled:
                self._setup_metrics(resource)
                
            # Initialize logging instrumentation
            if self.config.logging_enabled:
                LoggingInstrumentor().instrument()
                
            # Initialize HTTP instrumentation
            try:
                RequestsInstrumentor().instrument()
                HTTPXClientInstrumentor().instrument()
            except Exception as e:
                logger.warning(f"Failed to instrument HTTP clients: {e}")
                
            # Initialize asyncio instrumentation
            try:
                AsyncioInstrumentor().instrument()
            except Exception as e:
                logger.warning(f"Failed to instrument asyncio: {e}")
                
            # Set global propagator
            set_global_textmap(TraceContextTextMapPropagator())
            
            self._initialized = True
            logger.info("Observability system initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize observability system: {e}")
            raise
            
    def _setup_tracing(self, resource: Resource) -> None:
        """Set up tracing with configured exporters."""
        self.tracer_provider = TracerProvider(resource=resource)
        
        # Add console exporter if enabled
        if self.config.console_tracing:
            self.tracer_provider.add_span_processor(
                BatchSpanProcessor(ConsoleSpanExporter())
            )
            
        # Add Jaeger exporter if configured
        if self.config.jaeger_endpoint:
            try:
                otlp_exporter = OTLPSpanExporter(endpoint=self.config.jaeger_endpoint)
                self.tracer_provider.add_span_processor(
                    BatchSpanProcessor(otlp_exporter)
                )
                logger.info(f"Jaeger tracing configured with endpoint: {self.config.jaeger_endpoint}")
            except Exception as e:
                logger.error(f"Failed to configure Jaeger exporter: {e}")
                
        # Set as global tracer provider
        trace.set_tracer_provider(self.tracer_provider)
        self.tracer = trace.get_tracer(self.config.service_name)
        
    def _setup_metrics(self, resource: Resource) -> None:
        """Set up metrics with configured exporters."""
        exporters = []
        
        # Add console exporter if enabled
        if self.config.console_metrics:
            exporters.append(ConsoleMetricExporter())
            
        # Add Prometheus exporter if configured
        if self.config.prometheus_endpoint:
            try:
                otlp_metric_exporter = OTLPMetricExporter(endpoint=self.config.prometheus_endpoint)
                exporters.append(otlp_metric_exporter)
                logger.info(f"Prometheus metrics configured with endpoint: {self.config.prometheus_endpoint}")
            except Exception as e:
                logger.error(f"Failed to configure Prometheus exporter: {e}")
                
        if exporters:
            metric_reader = PeriodicExportingMetricReader(
                exporters[0] if len(exporters) == 1 else exporters,
                export_interval_millis=self.config.metrics_export_interval * 1000
            )
            
            self.meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
            metrics.set_meter_provider(self.meter_provider)
            self.meter = metrics.get_meter(self.config.service_name)
            
    def get_tracer(self) -> trace.Tracer:
        """Get the configured tracer."""
        if not self._initialized:
            raise RuntimeError("Observability system not initialized")
        return self.tracer or trace.get_tracer(self.config.service_name)
        
    def get_meter(self) -> metrics.Meter:
        """Get the configured meter."""
        if not self._initialized:
            raise RuntimeError("Observability system not initialized")
        return self.meter or metrics.get_meter(self.config.service_name)
        
    def shutdown(self) -> None:
        """Shutdown the observability system."""
        if self.tracer_provider:
            self.tracer_provider.shutdown()
        if self.meter_provider:
            self.meter_provider.shutdown()
        self._initialized = False
        logger.info("Observability system shutdown")


class PerformanceMonitor:
    """Monitors performance metrics for agents and workflows."""
    
    def __init__(self, meter: metrics.Meter):
        self.meter = meter
        
        # Create metrics
        self.task_duration = meter.create_histogram(
            name="task_duration_seconds",
            description="Duration of task execution in seconds",
            unit="s"
        )
        
        self.task_success_rate = meter.create_counter(
            name="task_success_total",
            description="Total number of successful tasks"
        )
        
        self.task_failure_rate = meter.create_counter(
            name="task_failure_total", 
            description="Total number of failed tasks"
        )
        
        self.llm_token_usage = meter.create_counter(
            name="llm_tokens_total",
            description="Total LLM token usage"
        )
        
        self.agent_execution_time = meter.create_histogram(
            name="agent_execution_time_seconds",
            description="Agent execution time in seconds",
            unit="s"
        )
        
        self.workflow_duration = meter.create_histogram(
            name="workflow_duration_seconds",
            description="Workflow execution duration in seconds",
            unit="s"
        )
        
        self.error_count = meter.create_counter(
            name="error_total",
            description="Total number of errors"
        )
        
    def record_task_duration(self, task_type: str, duration: float, **attributes) -> None:
        """Record task execution duration."""
        self.task_duration.record(
            duration,
            attributes={"task_type": task_type, **attributes}
        )
        
    def record_task_success(self, task_type: str, **attributes) -> None:
        """Record successful task completion."""
        self.task_success_rate.add(
            1,
            attributes={"task_type": task_type, **attributes}
        )
        
    def record_task_failure(self, task_type: str, error_type: str, **attributes) -> None:
        """Record task failure."""
        self.task_failure_rate.add(
            1,
            attributes={"task_type": task_type, "error_type": error_type, **attributes}
        )
        
    def record_llm_tokens(self, model: str, tokens: int, **attributes) -> None:
        """Record LLM token usage."""
        self.llm_token_usage.add(
            tokens,
            attributes={"model": model, **attributes}
        )
        
    def record_agent_execution(self, agent_type: str, duration: float, **attributes) -> None:
        """Record agent execution time."""
        self.agent_execution_time.record(
            duration,
            attributes={"agent_type": agent_type, **attributes}
        )
        
    def record_workflow_duration(self, workflow_type: str, duration: float, **attributes) -> None:
        """Record workflow execution duration."""
        self.workflow_duration.record(
            duration,
            attributes={"workflow_type": workflow_type, **attributes}
        )
        
    def record_error(self, error_type: str, source: str, **attributes) -> None:
        """Record an error occurrence."""
        self.error_count.add(
            1,
            attributes={"error_type": error_type, "source": source, **attributes}
        )


@contextmanager
def traced_operation(
    operation_name: str,
    attributes: Optional[Dict[str, Any]] = None,
    tracer: Optional[trace.Tracer] = None
):
    """Context manager for tracing operations."""
    if tracer is None:
        tracer = trace.get_tracer(__name__)
        
    with tracer.start_as_current_span(operation_name, attributes=attributes or {}) as span:
        try:
            yield span
        except Exception as e:
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
            raise


@contextmanager
def monitored_operation(
    operation_name: str,
    monitor: PerformanceMonitor,
    operation_type: str = "general",
    attributes: Optional[Dict[str, Any]] = None
):
    """Context manager for monitoring operations with performance metrics."""
    start_time = time.time()
    attrs = attributes or {}
    
    try:
        yield
        duration = time.time() - start_time
        monitor.record_task_duration(operation_type, duration, operation=operation_name, **attrs)
        monitor.record_task_success(operation_type, operation=operation_name, **attrs)
    except Exception as e:
        duration = time.time() - start_time
        monitor.record_task_duration(operation_type, duration, operation=operation_name, **attrs)
        monitor.record_task_failure(operation_type, type(e).__name__, operation=operation_name, **attrs)
        monitor.record_error(type(e).__name__, operation_name, **attrs)
        raise


def create_default_config() -> ObservabilityConfig:
    """Create default observability configuration."""
    return ObservabilityConfig(
        service_name="orchestrator-ai",
        service_version="1.0.0",
        service_instance_id=os.getenv("SERVICE_INSTANCE_ID"),
        tracing_enabled=os.getenv("ENABLE_TRACING", "true").lower() == "true",
        jaeger_endpoint=os.getenv("JAEGER_ENDPOINT"),
        console_tracing=os.getenv("CONSOLE_TRACING", "true").lower() == "true",
        metrics_enabled=os.getenv("ENABLE_METRICS", "true").lower() == "true",
        prometheus_endpoint=os.getenv("PROMETHEUS_ENDPOINT"),
        console_metrics=os.getenv("CONSOLE_METRICS", "true").lower() == "true",
        logging_enabled=os.getenv("ENABLE_LOGGING", "true").lower() == "true",
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        performance_monitoring_enabled=os.getenv("ENABLE_PERFORMANCE_MONITORING", "true").lower() == "true"
    )


# Global observability manager instance
_observability_manager: Optional[ObservabilityManager] = None
_performance_monitor: Optional[PerformanceMonitor] = None


def initialize_observability(config: Optional[ObservabilityConfig] = None) -> ObservabilityManager:
    """Initialize the global observability system."""
    global _observability_manager, _performance_monitor
    
    if config is None:
        config = create_default_config()
        
    _observability_manager = ObservabilityManager(config)
    _observability_manager.initialize()
    
    if config.performance_monitoring_enabled:
        _performance_monitor = PerformanceMonitor(_observability_manager.get_meter())
        
    return _observability_manager


def get_observability_manager() -> ObservabilityManager:
    """Get the global observability manager."""
    if _observability_manager is None:
        raise RuntimeError("Observability system not initialized. Call initialize_observability() first.")
    return _observability_manager


def get_performance_monitor() -> PerformanceMonitor:
    """Get the global performance monitor."""
    if _performance_monitor is None:
        raise RuntimeError("Performance monitoring not initialized. Call initialize_observability() first.")
    return _performance_monitor


def get_tracer() -> trace.Tracer:
    """Get the global tracer."""
    return get_observability_manager().get_tracer()


def get_meter() -> metrics.Meter:
    """Get the global meter."""
    return get_observability_manager().get_meter() 