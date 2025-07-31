"""
Cost Monitoring Agent for Phase 7.5.

This agent tracks LLM token usage, costs, and provides cost optimization
recommendations with HITL integration for budget overruns.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from loguru import logger

from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM
from ..models.hitl import (
    HITLRequest, HITLRequestType, HITLRequestSeverity, HITLRequestUrgency,
    HITLRequestStatus
)
from ..workflows.hitl_workflow import HITLWorkflowManager
from ..utils.error_handling import Error, ErrorCode, ErrorSeverity, create_error
from ..models.task import Task, CostMetrics


@dataclass
class CostThreshold:
    """Cost threshold configuration"""
    name: str
    threshold_usd: float
    time_window_minutes: int = 60
    severity: str = "high"
    action: str = "alert"  # alert, escalate, pause, cancel


@dataclass
class CostAlert:
    """Cost alert information"""
    id: str
    threshold_name: str
    current_cost: float
    threshold_cost: float
    task_id: Optional[str] = None
    agent_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    status: str = "active"  # active, acknowledged, resolved


@dataclass
class CostOptimizationRecommendation:
    """Cost optimization recommendation"""
    id: str
    task_id: str
    recommendation_type: str  # model_switch, task_simplification, caching, etc.
    description: str
    estimated_savings_usd: float
    confidence: float
    implementation_difficulty: str  # low, medium, high
    timestamp: datetime = field(default_factory=datetime.utcnow)


class CostMonitoringAgent(Orchestrator):
    """
    Cost Monitoring Agent that tracks LLM token usage and costs,
    provides optimization recommendations, and integrates with HITL
    for budget overruns.
    """
    
    def __init__(self):
        super().__init__(
            name="cost_monitoring_agent",
            instruction="""You are a Cost Monitoring Agent responsible for tracking
            LLM token usage and costs across the entire system. Your role is to:
            
            1. Monitor LLM token usage and calculate costs
            2. Track cost thresholds and trigger alerts
            3. Provide cost optimization recommendations
            4. Integrate with HITL for budget overruns
            5. Analyze cost patterns and trends
            
            Always prioritize cost efficiency while maintaining system performance.""",
            server_names=["zen"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # Cost tracking
        self.cost_data: Dict[str, List[CostMetrics]] = {}
        self.total_costs: Dict[str, float] = {}
        self.daily_costs: Dict[str, float] = {}
        
        # Thresholds and alerts
        self.cost_thresholds: List[CostThreshold] = []
        self.active_alerts: Dict[str, CostAlert] = {}
        
        # Optimization
        self.recommendations: List[CostOptimizationRecommendation] = []
        self.model_costs: Dict[str, float] = {
            "gpt-4": 0.03,  # per 1K tokens
            "gpt-3.5-turbo": 0.002,
            "claude-3-opus": 0.015,
            "claude-3-sonnet": 0.003,
            "claude-3-haiku": 0.00025,
            "gemini-1.5-pro": 0.0035,
            "gemini-1.5-flash": 0.000075
        }
        
        # HITL integration
        self.hitl_manager: Optional[HITLWorkflowManager] = None
        self.monitoring_task: Optional[asyncio.Task] = None
        
        # Initialize default thresholds
        self._initialize_default_thresholds()
    
    def _initialize_default_thresholds(self):
        """Initialize default cost thresholds"""
        self.cost_thresholds = [
            CostThreshold("hourly_budget", 10.0, 60, "high", "alert"),
            CostThreshold("daily_budget", 100.0, 1440, "critical", "escalate"),
            CostThreshold("task_budget", 5.0, 60, "medium", "alert"),
            CostThreshold("agent_budget", 20.0, 60, "high", "pause")
        ]
    
    async def start(self):
        """Start the cost monitoring agent"""
        try:
            # Initialize HITL manager
            self.hitl_manager = HITLWorkflowManager(None)  # Will be set by workflow
            
            # Start monitoring task
            self.monitoring_task = asyncio.create_task(self._monitor_costs())
            
            logger.info("Cost Monitoring Agent started")
        except Exception as e:
            logger.exception("Error starting Cost Monitoring Agent")
            raise
    
    async def stop(self):
        """Stop the cost monitoring agent"""
        try:
            if self.monitoring_task:
                self.monitoring_task.cancel()
                try:
                    await self.monitoring_task
                except asyncio.CancelledError:
                    pass
            
            logger.info("Cost Monitoring Agent stopped")
        except Exception as e:
            logger.exception("Error stopping Cost Monitoring Agent")
    
    async def record_cost(self, task_id: str, cost_metrics: CostMetrics) -> None:
        """Record cost metrics for a task"""
        try:
            if task_id not in self.cost_data:
                self.cost_data[task_id] = []
            
            self.cost_data[task_id].append(cost_metrics)
            
            # Update total costs
            if task_id not in self.total_costs:
                self.total_costs[task_id] = 0.0
            self.total_costs[task_id] += cost_metrics.estimated_cost_usd
            
            # Update daily costs
            today = datetime.utcnow().date().isoformat()
            if today not in self.daily_costs:
                self.daily_costs[today] = 0.0
            self.daily_costs[today] += cost_metrics.estimated_cost_usd
            
            # Check thresholds
            await self._check_thresholds(task_id, cost_metrics)
            
            # Generate optimization recommendations
            await self._generate_recommendations(task_id, cost_metrics)
            
        except Exception as e:
            logger.exception(f"Error recording cost for task {task_id}")
    
    async def _check_thresholds(self, task_id: str, cost_metrics: CostMetrics) -> None:
        """Check if any cost thresholds have been exceeded"""
        try:
            for threshold in self.cost_thresholds:
                if await self._is_threshold_exceeded(threshold, task_id):
                    await self._trigger_cost_alert(threshold, task_id, cost_metrics)
        except Exception as e:
            logger.exception("Error checking cost thresholds")
    
    async def _is_threshold_exceeded(self, threshold: CostThreshold, task_id: str) -> bool:
        """Check if a specific threshold has been exceeded"""
        try:
            if threshold.name == "task_budget":
                return self.total_costs.get(task_id, 0.0) > threshold.threshold_usd
            elif threshold.name == "hourly_budget":
                # Calculate hourly cost
                hour_ago = datetime.utcnow() - timedelta(hours=1)
                hourly_cost = sum(
                    cost.estimated_cost_usd for costs in self.cost_data.values()
                    for cost in costs
                    if cost.model_used and hasattr(cost, 'timestamp') and cost.timestamp > hour_ago
                )
                return hourly_cost > threshold.threshold_usd
            elif threshold.name == "daily_budget":
                today = datetime.utcnow().date().isoformat()
                return self.daily_costs.get(today, 0.0) > threshold.threshold_usd
            elif threshold.name == "agent_budget":
                # Calculate agent cost (simplified)
                return self.total_costs.get(task_id, 0.0) > threshold.threshold_usd
            
            return False
        except Exception as e:
            logger.exception(f"Error checking threshold {threshold.name}")
            return False
    
    async def _trigger_cost_alert(self, threshold: CostThreshold, task_id: str, cost_metrics: CostMetrics) -> None:
        """Trigger a cost alert"""
        try:
            alert_id = str(uuid.uuid4())
            current_cost = self.total_costs.get(task_id, 0.0)
            
            alert = CostAlert(
                id=alert_id,
                threshold_name=threshold.name,
                current_cost=current_cost,
                threshold_cost=threshold.threshold_usd,
                task_id=task_id,
                agent_id=cost_metrics.model_used
            )
            
            self.active_alerts[alert_id] = alert
            
            # Log the alert
            logger.warning(f"Cost alert triggered: {threshold.name} exceeded. "
                          f"Current: ${current_cost:.2f}, Threshold: ${threshold.threshold_usd:.2f}")
            
            # Take action based on threshold
            if threshold.action == "escalate":
                await self._escalate_to_hitl(alert, threshold)
            elif threshold.action == "pause":
                await self._pause_task(task_id, alert)
            elif threshold.action == "cancel":
                await self._cancel_task(task_id, alert)
            
        except Exception as e:
            logger.exception("Error triggering cost alert")
    
    async def _escalate_to_hitl(self, alert: CostAlert, threshold: CostThreshold) -> None:
        """Escalate cost alert to HITL"""
        try:
            if not self.hitl_manager:
                logger.warning("HITL manager not available for cost escalation")
                return
            
            severity = HITLRequestSeverity.CRITICAL if threshold.severity == "critical" else HITLRequestSeverity.HIGH
            urgency = HITLRequestUrgency.URGENT if threshold.severity == "critical" else HITLRequestUrgency.HIGH
            
            request_id = await self.hitl_manager.create_hitl_request(
                request_type=HITLRequestType.EMERGENCY,
                title=f"Cost Budget Exceeded: {threshold.name}",
                description=f"Cost threshold '{threshold.name}' has been exceeded. "
                           f"Current cost: ${alert.current_cost:.2f}, "
                           f"Threshold: ${alert.threshold_cost:.2f}. "
                           f"Task ID: {alert.task_id}",
                source_agent_id=self.name,
                severity=severity,
                urgency=urgency,
                timeout=timedelta(minutes=5),
                default_action="pause_task",
                context={
                    "alert_id": alert.id,
                    "threshold_name": threshold.name,
                    "current_cost": alert.current_cost,
                    "threshold_cost": alert.threshold_cost,
                    "task_id": alert.task_id,
                    "recommendations": await self._get_cost_recommendations(alert.task_id)
                },
                source_task_id=alert.task_id,
                tags=["cost", "budget", "escalation"]
            )
            
            logger.info(f"Cost alert escalated to HITL: {request_id}")
            
        except Exception as e:
            logger.exception("Error escalating cost alert to HITL")
    
    async def _pause_task(self, task_id: str, alert: CostAlert) -> None:
        """Pause a task due to cost overrun"""
        try:
            # This would integrate with the task management system
            logger.info(f"Pausing task {task_id} due to cost overrun")
            
            # Create error for task pause
            error = create_error(
                error_code=ErrorCode.RESOURCE_ERROR,
                message=f"Task paused due to cost overrun: {alert.threshold_name}",
                severity=ErrorSeverity.HIGH,
                source_agent_id=self.name,
                task_id=task_id,
                details={
                    "alert_id": alert.id,
                    "current_cost": alert.current_cost,
                    "threshold_cost": alert.threshold_cost,
                    "action": "pause"
                }
            )
            
            # This would be sent to the error handling workflow
            logger.info(f"Task {task_id} paused due to cost overrun")
            
        except Exception as e:
            logger.exception(f"Error pausing task {task_id}")
    
    async def _cancel_task(self, task_id: str, alert: CostAlert) -> None:
        """Cancel a task due to cost overrun"""
        try:
            # This would integrate with the task management system
            logger.info(f"Cancelling task {task_id} due to cost overrun")
            
            # Create error for task cancellation
            error = create_error(
                error_code=ErrorCode.RESOURCE_ERROR,
                message=f"Task cancelled due to cost overrun: {alert.threshold_name}",
                severity=ErrorSeverity.CRITICAL,
                source_agent_id=self.name,
                task_id=task_id,
                details={
                    "alert_id": alert.id,
                    "current_cost": alert.current_cost,
                    "threshold_cost": alert.threshold_cost,
                    "action": "cancel"
                }
            )
            
            # This would be sent to the error handling workflow
            logger.info(f"Task {task_id} cancelled due to cost overrun")
            
        except Exception as e:
            logger.exception(f"Error cancelling task {task_id}")
    
    async def _generate_recommendations(self, task_id: str, cost_metrics: CostMetrics) -> None:
        """Generate cost optimization recommendations"""
        try:
            # Analyze cost patterns
            task_costs = self.cost_data.get(task_id, [])
            if len(task_costs) < 2:
                return
            
            # Calculate cost trends
            total_cost = sum(cost.estimated_cost_usd for cost in task_costs)
            avg_cost_per_attempt = total_cost / len(task_costs)
            
            recommendations = []
            
            # Model switching recommendation
            if cost_metrics.model_used and cost_metrics.model_used in self.model_costs:
                current_model_cost = self.model_costs[cost_metrics.model_used]
                cheaper_models = [
                    (model, cost) for model, cost in self.model_costs.items()
                    if cost < current_model_cost * 0.7  # 30% cheaper
                ]
                
                if cheaper_models:
                    best_model, best_cost = min(cheaper_models, key=lambda x: x[1])
                    savings = (current_model_cost - best_cost) * (cost_metrics.llm_tokens_used / 1000)
                    
                    recommendations.append(CostOptimizationRecommendation(
                        id=str(uuid.uuid4()),
                        task_id=task_id,
                        recommendation_type="model_switch",
                        description=f"Switch from {cost_metrics.model_used} to {best_model} for cost savings",
                        estimated_savings_usd=savings,
                        confidence=0.8,
                        implementation_difficulty="low"
                    ))
            
            # Task simplification recommendation
            if avg_cost_per_attempt > 2.0:  # High cost per attempt
                recommendations.append(CostOptimizationRecommendation(
                    id=str(uuid.uuid4()),
                    task_id=task_id,
                    recommendation_type="task_simplification",
                    description="Break down complex task into smaller, cheaper subtasks",
                    estimated_savings_usd=avg_cost_per_attempt * 0.5,
                    confidence=0.7,
                    implementation_difficulty="medium"
                ))
            
            # Caching recommendation
            if len(task_costs) > 3:  # Multiple attempts
                recommendations.append(CostOptimizationRecommendation(
                    id=str(uuid.uuid4()),
                    task_id=task_id,
                    recommendation_type="caching",
                    description="Implement caching for repeated operations",
                    estimated_savings_usd=total_cost * 0.3,
                    confidence=0.6,
                    implementation_difficulty="high"
                ))
            
            # Add recommendations
            self.recommendations.extend(recommendations)
            
            # Log recommendations
            for rec in recommendations:
                logger.info(f"Cost optimization recommendation for task {task_id}: "
                           f"{rec.recommendation_type} - ${rec.estimated_savings_usd:.2f} savings")
            
        except Exception as e:
            logger.exception(f"Error generating recommendations for task {task_id}")
    
    async def _get_cost_recommendations(self, task_id: str) -> List[Dict[str, Any]]:
        """Get cost recommendations for a task"""
        try:
            task_recommendations = [
                rec for rec in self.recommendations
                if rec.task_id == task_id
            ]
            
            return [
                {
                    "type": rec.recommendation_type,
                    "description": rec.description,
                    "estimated_savings": rec.estimated_savings_usd,
                    "confidence": rec.confidence,
                    "difficulty": rec.implementation_difficulty
                }
                for rec in task_recommendations
            ]
        except Exception as e:
            logger.exception(f"Error getting recommendations for task {task_id}")
            return []
    
    async def _monitor_costs(self) -> None:
        """Background task to monitor costs"""
        try:
            while True:
                await asyncio.sleep(60)  # Check every minute
                
                # Clean up old alerts
                await self._cleanup_old_alerts()
                
                # Generate periodic reports
                await self._generate_cost_report()
                
        except asyncio.CancelledError:
            logger.info("Cost monitoring task cancelled")
        except Exception as e:
            logger.exception("Error in cost monitoring task")
    
    async def _cleanup_old_alerts(self) -> None:
        """Clean up old alerts"""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=24)
            expired_alerts = [
                alert_id for alert_id, alert in self.active_alerts.items()
                if alert.timestamp < cutoff_time
            ]
            
            for alert_id in expired_alerts:
                del self.active_alerts[alert_id]
                
        except Exception as e:
            logger.exception("Error cleaning up old alerts")
    
    async def _generate_cost_report(self) -> None:
        """Generate periodic cost report"""
        try:
            today = datetime.utcnow().date().isoformat()
            daily_cost = self.daily_costs.get(today, 0.0)
            
            if daily_cost > 50.0:  # High daily cost
                logger.warning(f"High daily cost detected: ${daily_cost:.2f}")
                
                # Generate detailed report
                report = await self._create_detailed_cost_report()
                logger.info(f"Cost report generated: {report}")
                
        except Exception as e:
            logger.exception("Error generating cost report")
    
    async def _create_detailed_cost_report(self) -> Dict[str, Any]:
        """Create a detailed cost report"""
        try:
            today = datetime.utcnow().date().isoformat()
            
            # Top expensive tasks
            expensive_tasks = sorted(
                self.total_costs.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
            
            # Cost by model
            model_costs = {}
            for task_costs in self.cost_data.values():
                for cost in task_costs:
                    model = cost.model_used or "unknown"
                    if model not in model_costs:
                        model_costs[model] = 0.0
                    model_costs[model] += cost.estimated_cost_usd
            
            return {
                "date": today,
                "daily_total": self.daily_costs.get(today, 0.0),
                "expensive_tasks": expensive_tasks,
                "model_costs": model_costs,
                "active_alerts": len(self.active_alerts),
                "recommendations_count": len(self.recommendations)
            }
            
        except Exception as e:
            logger.exception("Error creating detailed cost report")
            return {}
    
    def get_cost_summary(self) -> Dict[str, Any]:
        """Get a summary of current costs"""
        try:
            today = datetime.utcnow().date().isoformat()
            
            return {
                "daily_cost": self.daily_costs.get(today, 0.0),
                "total_tasks": len(self.cost_data),
                "active_alerts": len(self.active_alerts),
                "recommendations": len(self.recommendations),
                "cost_thresholds": len(self.cost_thresholds)
            }
        except Exception as e:
            logger.exception("Error getting cost summary")
            return {}
    
    def add_cost_threshold(self, threshold: CostThreshold) -> None:
        """Add a new cost threshold"""
        try:
            self.cost_thresholds.append(threshold)
            logger.info(f"Added cost threshold: {threshold.name}")
        except Exception as e:
            logger.exception("Error adding cost threshold")
    
    def get_cost_thresholds(self) -> List[CostThreshold]:
        """Get all cost thresholds"""
        return self.cost_thresholds.copy()
    
    def get_active_alerts(self) -> List[CostAlert]:
        """Get all active cost alerts"""
        return list(self.active_alerts.values())
    
    def get_recommendations(self, task_id: Optional[str] = None) -> List[CostOptimizationRecommendation]:
        """Get cost optimization recommendations"""
        if task_id:
            return [rec for rec in self.recommendations if rec.task_id == task_id]
        return self.recommendations.copy() 