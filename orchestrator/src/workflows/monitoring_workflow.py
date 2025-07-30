"""
Monitoring Workflow for Phase 5.3.

This workflow orchestrates the comprehensive monitoring and alert system,
coordinating between the System Monitor Agent and Alert Manager Agent.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger

from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..agents.system_monitor import SystemMonitorAgent
from ..agents.alert_manager import AlertManagerAgent
from ..models.monitoring import (
    Alert, AlertSeverity, AlertStatus, Metric, ResourceUsage, 
    PerformanceMetrics, SystemHealth, MonitoringConfig, MonitoringSummary,
    MonitoringSnapshot
)


class MonitoringWorkflow(Orchestrator):
    """
    Comprehensive Monitoring Workflow that coordinates system monitoring
    and alert management across the entire Orchestrator AI system.
    """
    
    def __init__(self):
        super().__init__(
            name="monitoring_workflow",
            instruction="""You are a Monitoring Workflow responsible for orchestrating
            comprehensive system monitoring and alert management. Your role is to:
            
            1. Coordinate system monitoring and metrics collection
            2. Manage alert processing and notification delivery
            3. Integrate monitoring with existing error handling systems
            4. Provide system health insights and recommendations
            5. Ensure monitoring system reliability and performance
            
            Always prioritize system stability and provide actionable monitoring insights.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # Initialize monitoring components
        self.system_monitor = SystemMonitorAgent()
        self.alert_manager = AlertManagerAgent()
        
        # Monitoring state
        self.is_running = False
        self.monitoring_tasks: List[asyncio.Task] = []
        
        # Integration with existing systems
        self.error_handling_workflow = None  # Will be set by external system
        self.progress_tracker = None  # Will be set by external system
        
        # Performance tracking
        self.start_time = datetime.utcnow()
        self.metrics_collected = 0
        self.alerts_processed = 0
        self.notifications_sent = 0
    
    async def start_monitoring_system(self):
        """Start the complete monitoring system"""
        if self.is_running:
            logger.warning("Monitoring system is already running")
            return
        
        self.is_running = True
        logger.info("Starting comprehensive monitoring system")
        
        try:
            # Start system monitoring
            system_monitor_task = asyncio.create_task(
                self.system_monitor.start_monitoring()
            )
            
            # Start alert processing
            alert_manager_task = asyncio.create_task(
                self.alert_manager.start_alert_processing()
            )
            
            # Start coordination tasks
            coordination_tasks = [
                asyncio.create_task(self._monitoring_coordination_loop()),
                asyncio.create_task(self._alert_integration_loop()),
                asyncio.create_task(self._health_reporting_loop()),
                asyncio.create_task(self._performance_optimization_loop())
            ]
            
            self.monitoring_tasks = [
                system_monitor_task,
                alert_manager_task
            ] + coordination_tasks
            
            logger.info("Monitoring system started successfully")
            
        except Exception as e:
            logger.exception("Error starting monitoring system")
            self.is_running = False
            raise
    
    async def stop_monitoring_system(self):
        """Stop the complete monitoring system"""
        logger.info("Stopping comprehensive monitoring system")
        self.is_running = False
        
        # Stop system monitor
        await self.system_monitor.stop_monitoring()
        
        # Stop alert manager
        await self.alert_manager.stop_alert_processing()
        
        # Cancel coordination tasks
        for task in self.monitoring_tasks:
            task.cancel()
        
        # Wait for all tasks to complete
        if self.monitoring_tasks:
            await asyncio.gather(*self.monitoring_tasks, return_exceptions=True)
            self.monitoring_tasks.clear()
        
        logger.info("Monitoring system stopped")
    
    async def _monitoring_coordination_loop(self):
        """Coordinate between system monitor and alert manager"""
        while self.is_running:
            try:
                # Get latest alerts from system monitor
                system_alerts = list(self.system_monitor.alerts.values())
                
                # Process new alerts through alert manager
                for alert in system_alerts:
                    if alert.id not in self.alert_manager.alerts:
                        await self.alert_manager.process_alert(alert)
                        self.alerts_processed += 1
                
                # Update metrics
                self.metrics_collected = len(self.system_monitor.metrics)
                self.notifications_sent = len([
                    n for n in self.alert_manager.notifications.values() 
                    if n.delivered
                ])
                
                await asyncio.sleep(10)  # Check every 10 seconds
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in monitoring coordination loop")
                await asyncio.sleep(5)
    
    async def _alert_integration_loop(self):
        """Integrate alerts with existing error handling system"""
        while self.is_running:
            try:
                # Get critical alerts that need immediate attention
                critical_alerts = [
                    alert for alert in self.alert_manager.alerts.values()
                    if (alert.severity == AlertSeverity.CRITICAL and 
                        alert.status == AlertStatus.ACTIVE)
                ]
                
                # Integrate with error handling workflow if available
                if self.error_handling_workflow and critical_alerts:
                    for alert in critical_alerts:
                        # Create error object for error handling workflow
                        error = self._create_error_from_alert(alert)
                        await self.error_handling_workflow.handle_error(error, {
                            "source": "monitoring_system",
                            "alert_id": alert.id
                        })
                
                await asyncio.sleep(30)  # Check every 30 seconds
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in alert integration loop")
                await asyncio.sleep(5)
    
    async def _health_reporting_loop(self):
        """Generate and report system health insights"""
        while self.is_running:
            try:
                # Generate comprehensive health report
                health_report = await self._generate_health_report()
                
                # Log health report
                logger.info(f"System Health Report: {health_report['system_status']}")
                
                # Update progress tracker if available
                if self.progress_tracker:
                    await self.progress_tracker.update_project_state({
                        "monitoring_health": health_report
                    })
                
                # Create health alerts if needed
                if health_report["system_status"] == "critical":
                    await self._create_health_alert(health_report)
                
                await asyncio.sleep(300)  # Report every 5 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in health reporting loop")
                await asyncio.sleep(5)
    
    async def _performance_optimization_loop(self):
        """Optimize monitoring system performance"""
        while self.is_running:
            try:
                # Analyze monitoring system performance
                performance_metrics = await self._analyze_monitoring_performance()
                
                # Optimize based on performance analysis
                await self._optimize_monitoring_system(performance_metrics)
                
                await asyncio.sleep(600)  # Optimize every 10 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in performance optimization loop")
                await asyncio.sleep(5)
    
    def _create_error_from_alert(self, alert: Alert):
        """Create an error object from an alert for error handling workflow"""
        from ..utils.error_handling import Error, ErrorCode, ErrorSeverity
        
        # Map alert severity to error severity
        severity_mapping = {
            AlertSeverity.CRITICAL: ErrorSeverity.CRITICAL,
            AlertSeverity.ERROR: ErrorSeverity.HIGH,
            AlertSeverity.WARNING: ErrorSeverity.MEDIUM,
            AlertSeverity.INFO: ErrorSeverity.LOW
        }
        
        # Map alert component to error code
        error_code_mapping = {
            SystemComponent.SYSTEM: ErrorCode.SYSTEM_ERROR,
            SystemComponent.DOCKER: ErrorCode.RESOURCE_ERROR,
            SystemComponent.NETWORK: ErrorCode.NETWORK_ERROR,
            SystemComponent.DATABASE: ErrorCode.DATABASE_ERROR,
            SystemComponent.MCP_SERVER: ErrorCode.API_ERROR,
            SystemComponent.TEMPORAL: ErrorCode.WORKFLOW_ERROR,
            SystemComponent.ORCHESTRATOR: ErrorCode.ORCHESTRATION_ERROR,
            SystemComponent.AGENT: ErrorCode.AGENT_ERROR,
            SystemComponent.WORKFLOW: ErrorCode.WORKFLOW_ERROR
        }
        
        return Error(
            error_code=error_code_mapping.get(alert.component, ErrorCode.UNKNOWN_ERROR),
            message=alert.message,
            details={
                "alert_id": alert.id,
                "alert_title": alert.title,
                "component": alert.component.value,
                "tags": alert.tags,
                "metadata": alert.metadata
            },
            severity=severity_mapping.get(alert.severity, ErrorSeverity.MEDIUM),
            source_agent_id="monitoring_system",
            task_id=f"monitoring_alert_{alert.id}"
        )
    
    async def _generate_health_report(self) -> Dict[str, Any]:
        """Generate a comprehensive system health report"""
        try:
            # Get monitoring summaries
            monitoring_summary = await self.system_monitor.get_monitoring_summary()
            alert_summary = await self.alert_manager.get_alert_summary()
            
            # Analyze system health
            system_status = "healthy"
            if monitoring_summary.critical_alerts > 0:
                system_status = "critical"
            elif monitoring_summary.error_alerts > 0:
                system_status = "error"
            elif monitoring_summary.warning_alerts > 0:
                system_status = "warning"
            
            # Check resource usage
            resource_issues = []
            for resource, usage in monitoring_summary.resource_usage_summary.items():
                if resource == "cpu_usage" and usage > 90:
                    resource_issues.append(f"High CPU usage: {usage:.1f}%")
                elif resource == "memory_usage" and usage > 95:
                    resource_issues.append(f"High memory usage: {usage:.1f}%")
                elif resource == "disk_usage" and usage > 95:
                    resource_issues.append(f"High disk usage: {usage:.1f}%")
            
            # Performance analysis
            performance_issues = []
            for metric, value in monitoring_summary.performance_summary.items():
                if metric == "error_rate" and value > 5:
                    performance_issues.append(f"High error rate: {value:.1f}%")
                elif metric == "response_time" and value > 1.0:
                    performance_issues.append(f"Slow response time: {value:.2f}s")
            
            # Generate recommendations
            recommendations = await self._generate_health_recommendations(
                system_status, resource_issues, performance_issues
            )
            
            return {
                "system_status": system_status,
                "monitoring_summary": monitoring_summary.dict(),
                "alert_summary": alert_summary,
                "resource_issues": resource_issues,
                "performance_issues": performance_issues,
                "recommendations": recommendations,
                "uptime": (datetime.utcnow() - self.start_time).total_seconds(),
                "metrics_collected": self.metrics_collected,
                "alerts_processed": self.alerts_processed,
                "notifications_sent": self.notifications_sent,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.exception("Error generating health report")
            return {
                "system_status": "unknown",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
    
    async def _generate_health_recommendations(
        self,
        system_status: str,
        resource_issues: List[str],
        performance_issues: List[str]
    ) -> List[str]:
        """Generate health recommendations based on system state"""
        try:
            prompt = f"""
            Generate actionable recommendations for system health based on:
            
            System Status: {system_status}
            Resource Issues: {', '.join(resource_issues) if resource_issues else 'None'}
            Performance Issues: {', '.join(performance_issues) if performance_issues else 'None'}
            
            Provide 3-5 specific, actionable recommendations to improve system health.
            Focus on immediate actions that can be taken.
            """
            
            response = await self.llm.generate_str(
                message=prompt,
                request_params=self.llm.RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.3
                )
            )
            
            # Parse recommendations (simple line-based parsing)
            recommendations = [
                line.strip() for line in response.split('\n')
                if line.strip() and not line.strip().startswith('#')
            ]
            
            return recommendations[:5]  # Limit to 5 recommendations
            
        except Exception as e:
            logger.exception("Error generating health recommendations")
            return ["Unable to generate recommendations due to system error"]
    
    async def _create_health_alert(self, health_report: Dict[str, Any]):
        """Create a health alert based on health report"""
        try:
            alert = await self.system_monitor.create_alert(
                title="System Health Critical",
                message=f"System health is critical: {health_report['system_status']}. "
                        f"Resource issues: {len(health_report['resource_issues'])}. "
                        f"Performance issues: {len(health_report['performance_issues'])}.",
                severity=AlertSeverity.CRITICAL,
                component=SystemComponent.SYSTEM,
                tags=["health", "critical", "system"],
                metadata={
                    "health_report": health_report,
                    "resource_issues": health_report["resource_issues"],
                    "performance_issues": health_report["performance_issues"]
                }
            )
            
            logger.warning(f"Created health alert: {alert.id}")
            
        except Exception as e:
            logger.exception("Error creating health alert")
    
    async def _analyze_monitoring_performance(self) -> Dict[str, Any]:
        """Analyze monitoring system performance"""
        try:
            # Calculate monitoring overhead
            monitoring_overhead = {
                "metrics_collection_rate": self.metrics_collected / max(
                    (datetime.utcnow() - self.start_time).total_seconds() / 3600, 1
                ),
                "alert_processing_rate": self.alerts_processed / max(
                    (datetime.utcnow() - self.start_time).total_seconds() / 3600, 1
                ),
                "notification_success_rate": (
                    self.notifications_sent / max(len(self.alert_manager.notifications), 1)
                ) * 100
            }
            
            # Check for performance issues
            performance_issues = []
            if monitoring_overhead["metrics_collection_rate"] > 1000:  # More than 1000 metrics per hour
                performance_issues.append("High metrics collection rate")
            if monitoring_overhead["alert_processing_rate"] > 100:  # More than 100 alerts per hour
                performance_issues.append("High alert processing rate")
            if monitoring_overhead["notification_success_rate"] < 95:
                performance_issues.append("Low notification success rate")
            
            return {
                "monitoring_overhead": monitoring_overhead,
                "performance_issues": performance_issues,
                "system_efficiency": "good" if not performance_issues else "degraded"
            }
            
        except Exception as e:
            logger.exception("Error analyzing monitoring performance")
            return {"error": str(e)}
    
    async def _optimize_monitoring_system(self, performance_metrics: Dict[str, Any]):
        """Optimize monitoring system based on performance analysis"""
        try:
            if performance_metrics.get("system_efficiency") == "degraded":
                # Adjust monitoring intervals
                current_config = self.system_monitor.get_config()
                
                # Increase intervals to reduce overhead
                current_config.metrics_interval = timedelta(seconds=60)  # From 30s to 60s
                current_config.health_check_interval = timedelta(minutes=2)  # From 1m to 2m
                current_config.alert_check_interval = timedelta(seconds=20)  # From 10s to 20s
                
                await self.system_monitor.update_config(current_config)
                logger.info("Optimized monitoring intervals to reduce overhead")
            
        except Exception as e:
            logger.exception("Error optimizing monitoring system")
    
    async def get_comprehensive_status(self) -> Dict[str, Any]:
        """Get comprehensive monitoring system status"""
        try:
            monitoring_summary = await self.system_monitor.get_monitoring_summary()
            alert_summary = await self.alert_manager.get_alert_summary()
            health_report = await self._generate_health_report()
            performance_metrics = await self._analyze_monitoring_performance()
            
            return {
                "monitoring_system": {
                    "status": "running" if self.is_running else "stopped",
                    "uptime": (datetime.utcnow() - self.start_time).total_seconds(),
                    "metrics_collected": self.metrics_collected,
                    "alerts_processed": self.alerts_processed,
                    "notifications_sent": self.notifications_sent
                },
                "system_health": health_report,
                "monitoring_summary": monitoring_summary.dict(),
                "alert_summary": alert_summary,
                "performance_metrics": performance_metrics,
                "components": {
                    "system_monitor": {
                        "status": "running" if self.system_monitor.is_running else "stopped",
                        "metrics_count": len(self.system_monitor.metrics),
                        "alerts_count": len(self.system_monitor.alerts)
                    },
                    "alert_manager": {
                        "status": "running" if self.alert_manager.is_running else "stopped",
                        "alerts_count": len(self.alert_manager.alerts),
                        "notifications_count": len(self.alert_manager.notifications)
                    }
                },
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.exception("Error getting comprehensive status")
            return {
                "error": str(e),
                "status": "error",
                "timestamp": datetime.utcnow().isoformat()
            }
    
    async def create_custom_alert(
        self,
        title: str,
        message: str,
        severity: AlertSeverity,
        component: SystemComponent,
        source_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Alert:
        """Create a custom alert through the monitoring system"""
        try:
            # Create alert in system monitor
            alert = await self.system_monitor.create_alert(
                title=title,
                message=message,
                severity=severity,
                component=component,
                source_id=source_id,
                tags=tags or [],
                metadata=metadata or {}
            )
            
            # Process through alert manager
            await self.alert_manager.process_alert(alert)
            
            logger.info(f"Created custom alert: {alert.id}")
            return alert
            
        except Exception as e:
            logger.exception("Error creating custom alert")
            raise
    
    async def acknowledge_alert(self, alert_id: str, acknowledged_by: str) -> bool:
        """Acknowledge an alert"""
        try:
            # Acknowledge in both system monitor and alert manager
            system_result = await self.system_monitor.acknowledge_alert(alert_id, acknowledged_by)
            alert_result = await self.alert_manager.acknowledge_alert(alert_id, acknowledged_by)
            
            return system_result and alert_result
            
        except Exception as e:
            logger.exception(f"Error acknowledging alert {alert_id}")
            return False
    
    async def resolve_alert(self, alert_id: str, resolved_by: str) -> bool:
        """Resolve an alert"""
        try:
            # Resolve in both system monitor and alert manager
            system_result = await self.system_monitor.resolve_alert(alert_id, resolved_by)
            alert_result = await self.alert_manager.resolve_alert(alert_id, resolved_by)
            
            return system_result and alert_result
            
        except Exception as e:
            logger.exception(f"Error resolving alert {alert_id}")
            return False
    
    def set_error_handling_workflow(self, workflow):
        """Set the error handling workflow for integration"""
        self.error_handling_workflow = workflow
        logger.info("Error handling workflow integrated with monitoring system")
    
    def set_progress_tracker(self, tracker):
        """Set the progress tracker for integration"""
        self.progress_tracker = tracker
        logger.info("Progress tracker integrated with monitoring system")
    
    async def export_monitoring_data(self, file_path: str):
        """Export all monitoring data to a file"""
        try:
            # Get comprehensive snapshot
            system_snapshot = await self.system_monitor.get_monitoring_snapshot()
            
            # Get alert summary
            alert_summary = await self.alert_manager.get_alert_summary()
            
            # Get comprehensive status
            comprehensive_status = await self.get_comprehensive_status()
            
            # Combine all data
            export_data = {
                "export_timestamp": datetime.utcnow().isoformat(),
                "system_snapshot": system_snapshot.__dict__,
                "alert_summary": alert_summary,
                "comprehensive_status": comprehensive_status,
                "monitoring_config": self.system_monitor.get_config().dict(),
                "alert_manager_config": {
                    "notification_channels": self.alert_manager.get_notification_channels(),
                    "escalation_rules": self.alert_manager.get_escalation_rules()
                }
            }
            
            # Export to file
            import json
            with open(file_path, 'w') as f:
                json.dump(export_data, f, indent=2, default=str)
            
            logger.info(f"Monitoring data exported to {file_path}")
            
        except Exception as e:
            logger.exception(f"Error exporting monitoring data to {file_path}")
            raise 