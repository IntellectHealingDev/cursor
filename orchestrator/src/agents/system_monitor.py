"""
System Monitor Agent for Phase 5.3.

This agent is responsible for comprehensive system monitoring including:
- Resource usage monitoring
- Performance metrics collection
- System health checks
- Alert generation and management
"""

import asyncio
import psutil
import docker
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.monitoring import (
    Alert, AlertSeverity, AlertStatus, Metric, MetricType, ResourceUsage, 
    ResourceType, PerformanceMetrics, SystemHealth, SystemComponent,
    AlertRule, MonitoringConfig, MonitoringSnapshot, MonitoringSummary
)
from ..utils.error_handling import Error, ErrorCode, ErrorSeverity


class SystemMonitorAgent(Agent):
    """
    Comprehensive system monitoring agent that tracks system health,
    performance, and resource usage across all components.
    """
    
    def __init__(self, name: str = "system_monitor"):
        super().__init__(
            name=name,
            instruction="""You are a System Monitor Agent responsible for comprehensive
            system monitoring and alerting. Your role is to:
            
            1. Collect system metrics and resource usage data
            2. Perform health checks on all system components
            3. Monitor performance and detect anomalies
            4. Generate and manage alerts based on configured rules
            5. Provide system health summaries and recommendations
            
            Always prioritize system stability and provide actionable insights.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # Monitoring state
        self.config = MonitoringConfig()
        self.alerts: Dict[str, Alert] = {}
        self.metrics: List[Metric] = []
        self.resource_usage: List[ResourceUsage] = []
        self.performance_metrics: List[PerformanceMetrics] = []
        self.system_health: Dict[str, SystemHealth] = {}
        
        # Monitoring tasks
        self.monitoring_tasks: Set[asyncio.Task] = set()
        self.is_running = False
        
        # Initialize monitoring components
        self._init_monitoring_components()
        
        # Default alert rules
        self._setup_default_alert_rules()
    
    def _init_monitoring_components(self):
        """Initialize monitoring components and connections"""
        try:
            # Initialize Docker client for container monitoring
            self.docker_client = docker.from_env()
            logger.info("Docker client initialized for monitoring")
        except Exception as e:
            logger.warning(f"Could not initialize Docker client: {e}")
            self.docker_client = None
        
        # Initialize system monitoring
        self.psutil_stats = {
            "cpu_percent": 0.0,
            "memory_percent": 0.0,
            "disk_usage": 0.0,
            "network_io": {"bytes_sent": 0, "bytes_recv": 0}
        }
    
    def _setup_default_alert_rules(self):
        """Setup default alert rules for common monitoring scenarios"""
        default_rules = [
            AlertRule(
                id="high_cpu_usage",
                name="High CPU Usage",
                description="Alert when CPU usage exceeds 80%",
                component=SystemComponent.SYSTEM,
                metric_name="cpu_usage",
                condition="cpu_usage > 80",
                severity=AlertSeverity.WARNING,
                threshold=80.0,
                tags=["performance", "cpu"]
            ),
            AlertRule(
                id="high_memory_usage",
                name="High Memory Usage",
                description="Alert when memory usage exceeds 85%",
                component=SystemComponent.SYSTEM,
                metric_name="memory_usage",
                condition="memory_usage > 85",
                severity=AlertSeverity.WARNING,
                threshold=85.0,
                tags=["performance", "memory"]
            ),
            AlertRule(
                id="high_disk_usage",
                name="High Disk Usage",
                description="Alert when disk usage exceeds 90%",
                component=SystemComponent.SYSTEM,
                metric_name="disk_usage",
                condition="disk_usage > 90",
                severity=AlertSeverity.WARNING,
                threshold=90.0,
                tags=["performance", "disk"]
            ),
            AlertRule(
                id="docker_container_failure",
                name="Docker Container Failure",
                description="Alert when Docker containers fail",
                component=SystemComponent.DOCKER,
                metric_name="container_status",
                condition="container_status == 'failed'",
                severity=AlertSeverity.ERROR,
                tags=["docker", "container"]
            ),
            AlertRule(
                id="high_error_rate",
                name="High Error Rate",
                description="Alert when error rate exceeds 10%",
                component=SystemComponent.SYSTEM,
                metric_name="error_rate",
                condition="error_rate > 10",
                severity=AlertSeverity.ERROR,
                threshold=10.0,
                tags=["errors", "performance"]
            ),
            AlertRule(
                id="low_disk_space",
                name="Low Disk Space",
                description="Alert when available disk space is below 10%",
                component=SystemComponent.SYSTEM,
                metric_name="disk_free_percent",
                condition="disk_free_percent < 10",
                severity=AlertSeverity.CRITICAL,
                threshold=10.0,
                tags=["disk", "critical"]
            )
        ]
        
        self.config.alert_rules = default_rules
        logger.info(f"Setup {len(default_rules)} default alert rules")
    
    async def start_monitoring(self):
        """Start the monitoring system"""
        if self.is_running:
            logger.warning("Monitoring system is already running")
            return
        
        self.is_running = True
        logger.info("Starting system monitoring")
        
        # Start monitoring tasks
        tasks = [
            asyncio.create_task(self._metrics_collection_loop()),
            asyncio.create_task(self._health_check_loop()),
            asyncio.create_task(self._alert_check_loop()),
            asyncio.create_task(self._resource_monitoring_loop()),
            asyncio.create_task(self._performance_monitoring_loop())
        ]
        
        self.monitoring_tasks.update(tasks)
        
        # Wait for all tasks to complete (they run indefinitely)
        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            logger.info("Monitoring tasks cancelled")
        except Exception as e:
            logger.exception("Error in monitoring tasks")
        finally:
            self.is_running = False
    
    async def stop_monitoring(self):
        """Stop the monitoring system"""
        logger.info("Stopping system monitoring")
        self.is_running = False
        
        # Cancel all monitoring tasks
        for task in self.monitoring_tasks:
            task.cancel()
        
        # Wait for tasks to complete
        if self.monitoring_tasks:
            await asyncio.gather(*self.monitoring_tasks, return_exceptions=True)
            self.monitoring_tasks.clear()
        
        logger.info("System monitoring stopped")
    
    async def _metrics_collection_loop(self):
        """Main metrics collection loop"""
        while self.is_running:
            try:
                await self._collect_system_metrics()
                await asyncio.sleep(self.config.metrics_interval.total_seconds())
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in metrics collection loop")
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _health_check_loop(self):
        """Main health check loop"""
        while self.is_running:
            try:
                await self._perform_health_checks()
                await asyncio.sleep(self.config.health_check_interval.total_seconds())
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in health check loop")
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _alert_check_loop(self):
        """Main alert check loop"""
        while self.is_running:
            try:
                await self._check_alert_rules()
                await self._cleanup_expired_alerts()
                await asyncio.sleep(self.config.alert_check_interval.total_seconds())
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in alert check loop")
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _resource_monitoring_loop(self):
        """Resource monitoring loop"""
        while self.is_running:
            try:
                await self._collect_resource_usage()
                await asyncio.sleep(30)  # Every 30 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in resource monitoring loop")
                await asyncio.sleep(5)
    
    async def _performance_monitoring_loop(self):
        """Performance monitoring loop"""
        while self.is_running:
            try:
                await self._collect_performance_metrics()
                await asyncio.sleep(60)  # Every minute
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in performance monitoring loop")
                await asyncio.sleep(5)
    
    async def _collect_system_metrics(self):
        """Collect basic system metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            self.metrics.append(Metric(
                name="cpu_usage",
                type=MetricType.GAUGE,
                value=cpu_percent,
                unit="%",
                component=SystemComponent.SYSTEM,
                labels={"type": "system"}
            ))
            
            # Memory usage
            memory = psutil.virtual_memory()
            self.metrics.append(Metric(
                name="memory_usage",
                type=MetricType.GAUGE,
                value=memory.percent,
                unit="%",
                component=SystemComponent.SYSTEM,
                labels={"type": "system"}
            ))
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            self.metrics.append(Metric(
                name="disk_usage",
                type=MetricType.GAUGE,
                value=disk_percent,
                unit="%",
                component=SystemComponent.SYSTEM,
                labels={"type": "system"}
            ))
            
            # Network I/O
            network = psutil.net_io_counters()
            self.metrics.append(Metric(
                name="network_bytes_sent",
                type=MetricType.COUNTER,
                value=network.bytes_sent,
                unit="bytes",
                component=SystemComponent.NETWORK,
                labels={"type": "system"}
            ))
            
            self.metrics.append(Metric(
                name="network_bytes_recv",
                type=MetricType.COUNTER,
                value=network.bytes_recv,
                unit="bytes",
                component=SystemComponent.NETWORK,
                labels={"type": "system"}
            ))
            
            # Cleanup old metrics
            cutoff_time = datetime.utcnow() - self.config.retention_period
            self.metrics = [m for m in self.metrics if m.timestamp > cutoff_time]
            
            # Limit metrics count
            if len(self.metrics) > self.config.max_metrics:
                self.metrics = self.metrics[-self.config.max_metrics:]
            
        except Exception as e:
            logger.exception("Error collecting system metrics")
    
    async def _collect_resource_usage(self):
        """Collect detailed resource usage information"""
        try:
            # System resources
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # CPU usage
            self.resource_usage.append(ResourceUsage(
                resource_type=ResourceType.CPU,
                component=SystemComponent.SYSTEM,
                current_usage=cpu_percent,
                max_usage=100.0,
                usage_percentage=cpu_percent,
                unit="%"
            ))
            
            # Memory usage
            self.resource_usage.append(ResourceUsage(
                resource_type=ResourceType.MEMORY,
                component=SystemComponent.SYSTEM,
                current_usage=memory.used,
                max_usage=memory.total,
                usage_percentage=memory.percent,
                unit="bytes"
            ))
            
            # Disk usage
            self.resource_usage.append(ResourceUsage(
                resource_type=ResourceType.DISK,
                component=SystemComponent.SYSTEM,
                current_usage=disk.used,
                max_usage=disk.total,
                usage_percentage=(disk.used / disk.total) * 100,
                unit="bytes"
            ))
            
            # Docker containers (if available)
            if self.docker_client:
                try:
                    containers = self.docker_client.containers.list()
                    for container in containers:
                        stats = container.stats(stream=False)
                        
                        # CPU usage
                        cpu_delta = stats['cpu_stats']['cpu_usage']['total_usage'] - \
                                   stats['precpu_stats']['cpu_usage']['total_usage']
                        system_delta = stats['cpu_stats']['system_cpu_usage'] - \
                                     stats['precpu_stats']['system_cpu_usage']
                        
                        if system_delta > 0:
                            cpu_percent = (cpu_delta / system_delta) * 100
                        else:
                            cpu_percent = 0.0
                        
                        self.resource_usage.append(ResourceUsage(
                            resource_type=ResourceType.CPU,
                            component=SystemComponent.DOCKER,
                            source_id=container.id,
                            current_usage=cpu_percent,
                            max_usage=100.0,
                            usage_percentage=cpu_percent,
                            unit="%",
                            metadata={"container_name": container.name}
                        ))
                        
                        # Memory usage
                        memory_usage = stats['memory_stats']['usage']
                        memory_limit = stats['memory_stats']['limit']
                        
                        self.resource_usage.append(ResourceUsage(
                            resource_type=ResourceType.MEMORY,
                            component=SystemComponent.DOCKER,
                            source_id=container.id,
                            current_usage=memory_usage,
                            max_usage=memory_limit,
                            usage_percentage=(memory_usage / memory_limit) * 100,
                            unit="bytes",
                            metadata={"container_name": container.name}
                        ))
                        
                except Exception as e:
                    logger.warning(f"Error collecting Docker container stats: {e}")
            
            # Cleanup old resource usage data
            cutoff_time = datetime.utcnow() - self.config.retention_period
            self.resource_usage = [r for r in self.resource_usage if r.timestamp > cutoff_time]
            
        except Exception as e:
            logger.exception("Error collecting resource usage")
    
    async def _collect_performance_metrics(self):
        """Collect performance metrics"""
        try:
            # System performance
            self.performance_metrics.append(PerformanceMetrics(
                component=SystemComponent.SYSTEM,
                response_time=0.1,  # Placeholder - would be measured from actual operations
                throughput=100.0,   # Placeholder - would be measured from actual operations
                error_rate=0.0,     # Placeholder - would be calculated from error tracking
                success_rate=100.0, # Placeholder - would be calculated from success tracking
                active_connections=len(psutil.net_connections()),
                queue_length=0      # Placeholder - would be measured from actual queues
            ))
            
            # Cleanup old performance metrics
            cutoff_time = datetime.utcnow() - self.config.retention_period
            self.performance_metrics = [p for p in self.performance_metrics if p.timestamp > cutoff_time]
            
        except Exception as e:
            logger.exception("Error collecting performance metrics")
    
    async def _perform_health_checks(self):
        """Perform health checks on system components"""
        try:
            # System health
            system_status = "healthy"
            if psutil.cpu_percent() > 90:
                system_status = "degraded"
            if psutil.virtual_memory().percent > 95:
                system_status = "unhealthy"
            
            self.system_health["system"] = SystemHealth(
                component=SystemComponent.SYSTEM,
                status=system_status,
                uptime=time.time() - psutil.boot_time(),
                version="1.0.0",  # Placeholder
                details={
                    "cpu_usage": psutil.cpu_percent(),
                    "memory_usage": psutil.virtual_memory().percent,
                    "disk_usage": (psutil.disk_usage('/').used / psutil.disk_usage('/').total) * 100
                }
            )
            
            # Docker health (if available)
            if self.docker_client:
                try:
                    containers = self.docker_client.containers.list()
                    healthy_containers = len([c for c in containers if c.status == "running"])
                    total_containers = len(containers)
                    
                    docker_status = "healthy"
                    if total_containers == 0:
                        docker_status = "unknown"
                    elif healthy_containers < total_containers:
                        docker_status = "degraded"
                    
                    self.system_health["docker"] = SystemHealth(
                        component=SystemComponent.DOCKER,
                        status=docker_status,
                        details={
                            "total_containers": total_containers,
                            "healthy_containers": healthy_containers,
                            "unhealthy_containers": total_containers - healthy_containers
                        }
                    )
                    
                except Exception as e:
                    logger.warning(f"Error checking Docker health: {e}")
                    self.system_health["docker"] = SystemHealth(
                        component=SystemComponent.DOCKER,
                        status="unhealthy",
                        details={"error": str(e)}
                    )
            
        except Exception as e:
            logger.exception("Error performing health checks")
    
    async def _check_alert_rules(self):
        """Check alert rules and generate alerts"""
        try:
            for rule in self.config.alert_rules:
                if not rule.enabled:
                    continue
                
                # Check if rule should trigger
                should_alert = await self._evaluate_alert_rule(rule)
                
                if should_alert:
                    # Check cooldown
                    if not await self._is_alert_in_cooldown(rule):
                        await self._create_alert_from_rule(rule)
                
        except Exception as e:
            logger.exception("Error checking alert rules")
    
    async def _evaluate_alert_rule(self, rule: AlertRule) -> bool:
        """Evaluate if an alert rule should trigger"""
        try:
            # Get current metric value
            metric_value = await self._get_metric_value(rule.metric_name)
            
            if metric_value is None:
                return False
            
            # Evaluate condition
            if rule.condition == "cpu_usage > 80" and metric_value > 80:
                return True
            elif rule.condition == "memory_usage > 85" and metric_value > 85:
                return True
            elif rule.condition == "disk_usage > 90" and metric_value > 90:
                return True
            elif rule.condition == "error_rate > 10" and metric_value > 10:
                return True
            elif rule.condition == "disk_free_percent < 10" and metric_value < 10:
                return True
            # Add more condition evaluations as needed
            
            return False
            
        except Exception as e:
            logger.exception(f"Error evaluating alert rule {rule.id}")
            return False
    
    async def _get_metric_value(self, metric_name: str) -> Optional[float]:
        """Get the current value of a metric"""
        try:
            # Get the most recent metric
            recent_metrics = [m for m in self.metrics if m.name == metric_name]
            if not recent_metrics:
                return None
            
            latest_metric = max(recent_metrics, key=lambda m: m.timestamp)
            return float(latest_metric.value)
            
        except Exception as e:
            logger.exception(f"Error getting metric value for {metric_name}")
            return None
    
    async def _is_alert_in_cooldown(self, rule: AlertRule) -> bool:
        """Check if an alert is in cooldown period"""
        if not rule.cooldown:
            return False
        
        # Check if there's a recent alert for this rule
        recent_alerts = [
            alert for alert in self.alerts.values()
            if alert.metadata.get("rule_id") == rule.id and
            alert.created_at > datetime.utcnow() - rule.cooldown
        ]
        
        return len(recent_alerts) > 0
    
    async def _create_alert_from_rule(self, rule: AlertRule):
        """Create an alert from a triggered rule"""
        try:
            alert_id = f"alert_{rule.id}_{datetime.utcnow().timestamp()}"
            
            alert = Alert(
                id=alert_id,
                title=rule.name,
                message=f"Alert rule '{rule.name}' triggered: {rule.description}",
                severity=rule.severity,
                component=rule.component,
                tags=rule.tags,
                metadata={
                    "rule_id": rule.id,
                    "condition": rule.condition,
                    "threshold": rule.threshold
                }
            )
            
            self.alerts[alert_id] = alert
            logger.warning(f"Alert created: {alert.title} - {alert.message}")
            
            # Limit number of active alerts
            if len(self.alerts) > self.config.max_alerts:
                # Remove oldest alerts
                sorted_alerts = sorted(self.alerts.values(), key=lambda a: a.created_at)
                for old_alert in sorted_alerts[:len(self.alerts) - self.config.max_alerts]:
                    del self.alerts[old_alert.id]
            
        except Exception as e:
            logger.exception(f"Error creating alert from rule {rule.id}")
    
    async def _cleanup_expired_alerts(self):
        """Clean up expired alerts"""
        try:
            current_time = datetime.utcnow()
            expired_alerts = []
            
            for alert_id, alert in self.alerts.items():
                if alert.ttl and current_time > alert.created_at + alert.ttl:
                    expired_alerts.append(alert_id)
            
            for alert_id in expired_alerts:
                alert = self.alerts[alert_id]
                alert.status = AlertStatus.EXPIRED
                del self.alerts[alert_id]
                logger.info(f"Alert {alert_id} expired and removed")
                
        except Exception as e:
            logger.exception("Error cleaning up expired alerts")
    
    async def create_alert(
        self,
        title: str,
        message: str,
        severity: AlertSeverity,
        component: SystemComponent,
        source_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Alert:
        """Create a custom alert"""
        alert_id = f"custom_alert_{datetime.utcnow().timestamp()}"
        
        alert = Alert(
            id=alert_id,
            title=title,
            message=message,
            severity=severity,
            component=component,
            source_id=source_id,
            tags=tags or [],
            metadata=metadata or {}
        )
        
        self.alerts[alert_id] = alert
        logger.warning(f"Custom alert created: {alert.title} - {alert.message}")
        
        return alert
    
    async def acknowledge_alert(self, alert_id: str, acknowledged_by: str) -> bool:
        """Acknowledge an alert"""
        if alert_id not in self.alerts:
            return False
        
        alert = self.alerts[alert_id]
        alert.status = AlertStatus.ACKNOWLEDGED
        alert.acknowledged_at = datetime.utcnow()
        alert.acknowledged_by = acknowledged_by
        alert.updated_at = datetime.utcnow()
        
        logger.info(f"Alert {alert_id} acknowledged by {acknowledged_by}")
        return True
    
    async def resolve_alert(self, alert_id: str, resolved_by: str) -> bool:
        """Resolve an alert"""
        if alert_id not in self.alerts:
            return False
        
        alert = self.alerts[alert_id]
        alert.status = AlertStatus.RESOLVED
        alert.resolved_at = datetime.utcnow()
        alert.resolved_by = resolved_by
        alert.updated_at = datetime.utcnow()
        
        logger.info(f"Alert {alert_id} resolved by {resolved_by}")
        return True
    
    async def get_monitoring_summary(self) -> MonitoringSummary:
        """Get a summary of the current monitoring state"""
        try:
            # Count alerts by severity
            active_alerts = [a for a in self.alerts.values() if a.status == AlertStatus.ACTIVE]
            critical_alerts = [a for a in active_alerts if a.severity == AlertSeverity.CRITICAL]
            error_alerts = [a for a in active_alerts if a.severity == AlertSeverity.ERROR]
            warning_alerts = [a for a in active_alerts if a.severity == AlertSeverity.WARNING]
            info_alerts = [a for a in active_alerts if a.severity == AlertSeverity.INFO]
            
            # Determine overall system status
            system_status = "healthy"
            if critical_alerts:
                system_status = "critical"
            elif error_alerts:
                system_status = "error"
            elif warning_alerts:
                system_status = "warning"
            
            # Component health summary
            component_health = {}
            for health in self.system_health.values():
                component_health[health.component.value] = health.status
            
            # Resource usage summary
            resource_usage_summary = {}
            if self.resource_usage:
                latest_cpu = [r for r in self.resource_usage if r.resource_type == ResourceType.CPU]
                if latest_cpu:
                    resource_usage_summary["cpu_usage"] = latest_cpu[-1].usage_percentage or 0.0
                
                latest_memory = [r for r in self.resource_usage if r.resource_type == ResourceType.MEMORY]
                if latest_memory:
                    resource_usage_summary["memory_usage"] = latest_memory[-1].usage_percentage or 0.0
                
                latest_disk = [r for r in self.resource_usage if r.resource_type == ResourceType.DISK]
                if latest_disk:
                    resource_usage_summary["disk_usage"] = latest_disk[-1].usage_percentage or 0.0
            
            # Performance summary
            performance_summary = {}
            if self.performance_metrics:
                latest_perf = self.performance_metrics[-1]
                performance_summary["response_time"] = latest_perf.response_time or 0.0
                performance_summary["throughput"] = latest_perf.throughput or 0.0
                performance_summary["error_rate"] = latest_perf.error_rate or 0.0
                performance_summary["success_rate"] = latest_perf.success_rate or 0.0
            
            return MonitoringSummary(
                total_alerts=len(self.alerts),
                active_alerts=len(active_alerts),
                critical_alerts=len(critical_alerts),
                error_alerts=len(error_alerts),
                warning_alerts=len(warning_alerts),
                info_alerts=len(info_alerts),
                system_status=system_status,
                component_health=component_health,
                resource_usage_summary=resource_usage_summary,
                performance_summary=performance_summary
            )
            
        except Exception as e:
            logger.exception("Error generating monitoring summary")
            return MonitoringSummary(
                total_alerts=0,
                active_alerts=0,
                critical_alerts=0,
                error_alerts=0,
                warning_alerts=0,
                info_alerts=0,
                system_status="unknown"
            )
    
    async def get_monitoring_snapshot(self) -> MonitoringSnapshot:
        """Get a complete snapshot of the monitoring state"""
        return MonitoringSnapshot(
            alerts=list(self.alerts.values()),
            metrics=self.metrics.copy(),
            resource_usage=self.resource_usage.copy(),
            performance_metrics=self.performance_metrics.copy(),
            system_health=list(self.system_health.values()),
            summary=(await self.get_monitoring_summary()).dict()
        )
    
    def get_config(self) -> MonitoringConfig:
        """Get the current monitoring configuration"""
        return self.config
    
    async def update_config(self, config: MonitoringConfig):
        """Update the monitoring configuration"""
        self.config = config
        logger.info("Monitoring configuration updated")
    
    async def add_alert_rule(self, rule: AlertRule):
        """Add a new alert rule"""
        self.config.alert_rules.append(rule)
        logger.info(f"Alert rule added: {rule.name}")
    
    async def remove_alert_rule(self, rule_id: str):
        """Remove an alert rule"""
        self.config.alert_rules = [r for r in self.config.alert_rules if r.id != rule_id]
        logger.info(f"Alert rule removed: {rule_id}")
    
    async def enable_alert_rule(self, rule_id: str):
        """Enable an alert rule"""
        for rule in self.config.alert_rules:
            if rule.id == rule_id:
                rule.enabled = True
                logger.info(f"Alert rule enabled: {rule_id}")
                break
    
    async def disable_alert_rule(self, rule_id: str):
        """Disable an alert rule"""
        for rule in self.config.alert_rules:
            if rule.id == rule_id:
                rule.enabled = False
                logger.info(f"Alert rule disabled: {rule_id}")
                break 