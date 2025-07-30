"""
Monitoring and Alert System Models for Phase 5.3.

This module defines the data models for the comprehensive monitoring
and alert system that tracks system health, performance, and resource usage.
"""

from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field
from dataclasses import dataclass, field


class AlertSeverity(str, Enum):
    """Severity levels for alerts"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertStatus(str, Enum):
    """Status of an alert"""
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    EXPIRED = "expired"


class MetricType(str, Enum):
    """Types of metrics that can be tracked"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"


class ResourceType(str, Enum):
    """Types of system resources"""
    CPU = "cpu"
    MEMORY = "memory"
    DISK = "disk"
    NETWORK = "network"
    LLM_TOKENS = "llm_tokens"
    API_CALLS = "api_calls"
    DOCKER_CONTAINERS = "docker_containers"


class SystemComponent(str, Enum):
    """System components that can be monitored"""
    ORCHESTRATOR = "orchestrator"
    AGENT = "agent"
    WORKFLOW = "workflow"
    MCP_SERVER = "mcp_server"
    TEMPORAL = "temporal"
    DOCKER = "docker"
    DATABASE = "database"
    NETWORK = "network"


class Alert(BaseModel):
    """Alert model for system monitoring"""
    id: str = Field(description="Unique alert identifier")
    title: str = Field(description="Alert title")
    message: str = Field(description="Detailed alert message")
    severity: AlertSeverity = Field(description="Alert severity level")
    status: AlertStatus = Field(default=AlertStatus.ACTIVE, description="Current alert status")
    component: SystemComponent = Field(description="Component that triggered the alert")
    source_id: Optional[str] = Field(default=None, description="Specific source identifier")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Alert creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")
    acknowledged_at: Optional[datetime] = Field(default=None, description="When alert was acknowledged")
    resolved_at: Optional[datetime] = Field(default=None, description="When alert was resolved")
    acknowledged_by: Optional[str] = Field(default=None, description="Who acknowledged the alert")
    resolved_by: Optional[str] = Field(default=None, description="Who resolved the alert")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional alert metadata")
    tags: List[str] = Field(default_factory=list, description="Alert tags for categorization")
    ttl: Optional[timedelta] = Field(default=None, description="Time to live for the alert")


class Metric(BaseModel):
    """Metric model for system monitoring"""
    name: str = Field(description="Metric name")
    type: MetricType = Field(description="Type of metric")
    value: Union[int, float, str] = Field(description="Metric value")
    unit: Optional[str] = Field(default=None, description="Unit of measurement")
    component: SystemComponent = Field(description="Component this metric belongs to")
    source_id: Optional[str] = Field(default=None, description="Specific source identifier")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Metric timestamp")
    labels: Dict[str, str] = Field(default_factory=dict, description="Metric labels")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metric metadata")


class ResourceUsage(BaseModel):
    """Resource usage model"""
    resource_type: ResourceType = Field(description="Type of resource")
    component: SystemComponent = Field(description="Component using the resource")
    source_id: Optional[str] = Field(default=None, description="Specific source identifier")
    current_usage: float = Field(description="Current usage value")
    max_usage: Optional[float] = Field(default=None, description="Maximum usage value")
    usage_percentage: Optional[float] = Field(default=None, description="Usage as percentage")
    unit: str = Field(description="Unit of measurement")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Usage timestamp")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional usage metadata")


class PerformanceMetrics(BaseModel):
    """Performance metrics model"""
    component: SystemComponent = Field(description="Component being measured")
    source_id: Optional[str] = Field(default=None, description="Specific source identifier")
    response_time: Optional[float] = Field(default=None, description="Response time in seconds")
    throughput: Optional[float] = Field(default=None, description="Throughput (operations per second)")
    error_rate: Optional[float] = Field(default=None, description="Error rate as percentage")
    success_rate: Optional[float] = Field(default=None, description="Success rate as percentage")
    active_connections: Optional[int] = Field(default=None, description="Number of active connections")
    queue_length: Optional[int] = Field(default=None, description="Queue length")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Metrics timestamp")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional performance metadata")


class SystemHealth(BaseModel):
    """System health status model"""
    component: SystemComponent = Field(description="Component health status")
    source_id: Optional[str] = Field(default=None, description="Specific source identifier")
    status: str = Field(description="Health status (healthy, degraded, unhealthy)")
    last_check: datetime = Field(default_factory=datetime.utcnow, description="Last health check timestamp")
    uptime: Optional[float] = Field(default=None, description="Uptime in seconds")
    version: Optional[str] = Field(default=None, description="Component version")
    details: Dict[str, Any] = Field(default_factory=dict, description="Health check details")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional health metadata")


class AlertRule(BaseModel):
    """Alert rule configuration"""
    id: str = Field(description="Unique rule identifier")
    name: str = Field(description="Rule name")
    description: str = Field(description="Rule description")
    component: SystemComponent = Field(description="Component to monitor")
    metric_name: Optional[str] = Field(default=None, description="Metric to monitor")
    condition: str = Field(description="Alert condition (e.g., 'cpu_usage > 80')")
    severity: AlertSeverity = Field(description="Alert severity when triggered")
    enabled: bool = Field(default=True, description="Whether the rule is enabled")
    cooldown: Optional[timedelta] = Field(default=None, description="Cooldown period between alerts")
    threshold: Optional[float] = Field(default=None, description="Threshold value for the condition")
    duration: Optional[timedelta] = Field(default=None, description="Duration condition must be met")
    tags: List[str] = Field(default_factory=list, description="Tags for the alert")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional rule metadata")


class MonitoringConfig(BaseModel):
    """Monitoring system configuration"""
    enabled: bool = Field(default=True, description="Whether monitoring is enabled")
    metrics_interval: timedelta = Field(default=timedelta(seconds=30), description="Metrics collection interval")
    health_check_interval: timedelta = Field(default=timedelta(minutes=1), description="Health check interval")
    alert_check_interval: timedelta = Field(default=timedelta(seconds=10), description="Alert check interval")
    retention_period: timedelta = Field(default=timedelta(days=7), description="Data retention period")
    max_alerts: int = Field(default=1000, description="Maximum number of active alerts")
    max_metrics: int = Field(default=10000, description="Maximum number of stored metrics")
    components: List[SystemComponent] = Field(default_factory=list, description="Components to monitor")
    alert_rules: List[AlertRule] = Field(default_factory=list, description="Alert rules")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional configuration metadata")


@dataclass
class MonitoringSnapshot:
    """Snapshot of system monitoring state"""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    alerts: List[Alert] = field(default_factory=list)
    metrics: List[Metric] = field(default_factory=list)
    resource_usage: List[ResourceUsage] = field(default_factory=list)
    performance_metrics: List[PerformanceMetrics] = field(default_factory=list)
    system_health: List[SystemHealth] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)


class MonitoringSummary(BaseModel):
    """Summary of monitoring data"""
    total_alerts: int = Field(description="Total number of alerts")
    active_alerts: int = Field(description="Number of active alerts")
    critical_alerts: int = Field(description="Number of critical alerts")
    error_alerts: int = Field(description="Number of error alerts")
    warning_alerts: int = Field(description="Number of warning alerts")
    info_alerts: int = Field(description="Number of info alerts")
    system_status: str = Field(description="Overall system status")
    component_health: Dict[str, str] = Field(default_factory=dict, description="Health status by component")
    resource_usage_summary: Dict[str, float] = Field(default_factory=dict, description="Resource usage summary")
    performance_summary: Dict[str, float] = Field(default_factory=dict, description="Performance summary")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Summary timestamp") 