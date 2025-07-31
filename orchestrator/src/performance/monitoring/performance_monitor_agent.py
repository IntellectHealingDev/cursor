"""
Performance Monitor Agent for Phase 8.3.

This agent collects real-time performance metrics, identifies performance bottlenecks,
generates performance alerts, and provides performance insights.
"""

import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Any
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ...models.performance import PerformanceMetrics, PerformanceAlert, ResourceUsage


class PerformanceMonitorAgent(Agent):
    """
    Performance Monitor Agent for real-time performance monitoring and alerting.
    
    This agent continuously monitors system performance, identifies bottlenecks,
    generates alerts, and provides actionable performance insights.
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="performance_monitor_agent",
            instruction=self._get_instruction(),
            server_names=["zen"],
            llm_factory=AnthropicAugmentedLLM,
            **kwargs
        )
        
        # Monitoring state
        self.is_monitoring = False
        self.metrics_history: List[PerformanceMetrics] = []
        self.active_alerts: List[PerformanceAlert] = []
        
        # Monitoring configuration
        self.metrics_collection_interval = 30  # seconds
        self.alert_check_interval = 60  # seconds
        
        # Performance thresholds
        self.cpu_threshold = 80.0
        self.memory_threshold = 85.0
        self.latency_threshold = 5000.0
        self.error_rate_threshold = 0.05
    
    def _get_instruction(self) -> str:
        return """You are a Performance Monitor Agent responsible for monitoring
        system performance and generating alerts when performance issues are detected.
        
        Your role is to:
        1. Collect real-time performance metrics
        2. Identify performance bottlenecks and issues
        3. Generate performance alerts with actionable recommendations
        4. Provide performance insights and trends
        5. Coordinate with other agents for performance optimization
        
        Always prioritize system stability and provide clear, actionable alerts."""
    
    async def start_monitoring(self) -> None:
        """Start continuous performance monitoring"""
        if self.is_monitoring:
            logger.warning("Performance monitoring is already running")
            return
        
        self.is_monitoring = True
        logger.info("Starting performance monitoring")
        
        # Start monitoring tasks
        asyncio.create_task(self._metrics_collection_loop())
        asyncio.create_task(self._alert_generation_loop())
    
    async def stop_monitoring(self) -> None:
        """Stop performance monitoring"""
        self.is_monitoring = False
        logger.info("Stopped performance monitoring")
    
    async def _metrics_collection_loop(self) -> None:
        """Loop for collecting performance metrics"""
        while self.is_monitoring:
            try:
                metrics = await self._collect_current_metrics()
                self.metrics_history.append(metrics)
                
                # Limit history size
                if len(self.metrics_history) > 1000:
                    self.metrics_history = self.metrics_history[-500:]
                
                await asyncio.sleep(self.metrics_collection_interval)
                
            except Exception as e:
                logger.error(f"Error in metrics collection: {e}")
                await asyncio.sleep(30)
    
    async def _alert_generation_loop(self) -> None:
        """Loop for generating performance alerts"""
        while self.is_monitoring:
            try:
                await self._check_performance_alerts()
                await asyncio.sleep(self.alert_check_interval)
                
            except Exception as e:
                logger.error(f"Error in alert generation: {e}")
                await asyncio.sleep(60)
    
    async def _collect_current_metrics(self) -> PerformanceMetrics:
        """Collect current performance metrics"""
        # Placeholder implementation
        return PerformanceMetrics(
            execution_time_ms=100.0,
            throughput_tps=10.0,
            latency_ms=50.0,
            memory_usage_mb=512.0,
            cpu_usage_percent=25.0,
            network_io_mbps=5.0,
            disk_io_mbps=2.0,
            token_usage=1000,
            cost_usd=0.01,
            cache_hit_ratio=0.8,
            error_rate=0.01
        )
    
    async def _check_performance_alerts(self) -> None:
        """Check for performance issues and generate alerts"""
        if not self.metrics_history:
            return
        
        latest_metrics = self.metrics_history[-1]
        
        # Check CPU usage
        if latest_metrics.cpu_usage_percent > self.cpu_threshold:
            await self._create_alert(
                "High CPU Usage",
                f"CPU usage is {latest_metrics.cpu_usage_percent}% (threshold: {self.cpu_threshold}%)",
                "high",
                "cpu_usage",
                latest_metrics.cpu_usage_percent,
                self.cpu_threshold
            )
        
        # Check memory usage
        if latest_metrics.memory_usage_mb > self.memory_threshold:
            await self._create_alert(
                "High Memory Usage",
                f"Memory usage is {latest_metrics.memory_usage_mb}MB (threshold: {self.memory_threshold}MB)",
                "high",
                "memory_usage",
                latest_metrics.memory_usage_mb,
                self.memory_threshold
            )
        
        # Check latency
        if latest_metrics.latency_ms > self.latency_threshold:
            await self._create_alert(
                "High Latency",
                f"Latency is {latest_metrics.latency_ms}ms (threshold: {self.latency_threshold}ms)",
                "medium",
                "latency",
                latest_metrics.latency_ms,
                self.latency_threshold
            )
        
        # Check error rate
        if latest_metrics.error_rate > self.error_rate_threshold:
            await self._create_alert(
                "High Error Rate",
                f"Error rate is {latest_metrics.error_rate} (threshold: {self.error_rate_threshold})",
                "critical",
                "error_rate",
                latest_metrics.error_rate,
                self.error_rate_threshold
            )
    
    async def _create_alert(
        self,
        title: str,
        message: str,
        severity: str,
        metric_name: str,
        current_value: float,
        threshold_value: float
    ) -> None:
        """Create a performance alert"""
        alert = PerformanceAlert(
            alert_id=f"alert_{int(datetime.utcnow().timestamp())}",
            title=title,
            message=message,
            severity=severity,
            alert_type="performance",
            metric_name=metric_name,
            current_value=current_value,
            threshold_value=threshold_value,
            affected_components=["system"],
            recommendations=["Monitor system resources", "Check for bottlenecks"]
        )
        
        self.active_alerts.append(alert)
        logger.warning(f"Performance alert created: {title}")
    
    async def get_performance_summary(self) -> Dict[str, Any]:
        """Get a summary of current performance"""
        if not self.metrics_history:
            return {"status": "no_metrics_available"}
        
        latest_metrics = self.metrics_history[-1]
        
        return {
            "current_metrics": latest_metrics.model_dump(),
            "active_alerts": len(self.active_alerts),
            "metrics_history_count": len(self.metrics_history),
            "monitoring_status": "active" if self.is_monitoring else "inactive"
        }
    
    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute the performance monitor agent"""
        try:
            if not self.is_monitoring:
                await self.start_monitoring()
            
            summary = await self.get_performance_summary()
            
            return f"""Performance monitoring status:
            
            Monitoring: {'Active' if self.is_monitoring else 'Inactive'}
            Metrics Collected: {summary.get('metrics_history_count', 0)}
            Active Alerts: {summary.get('active_alerts', 0)}
            
            Current Performance:
            - CPU Usage: {summary.get('current_metrics', {}).get('cpu_usage_percent', 0):.1f}%
            - Memory Usage: {summary.get('current_metrics', {}).get('memory_usage_mb', 0):.1f}MB
            - Latency: {summary.get('current_metrics', {}).get('latency_ms', 0):.1f}ms
            - Error Rate: {summary.get('current_metrics', {}).get('error_rate', 0):.3f}
            """
            
        except Exception as e:
            logger.error(f"Error in performance monitor execution: {e}")
            return f"Error during performance monitoring: {str(e)}" 