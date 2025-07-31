"""
Cost-Monitoring-Agent for LLM token usage tracking and budget management.

This agent monitors LLM token consumption, tracks costs, and manages budget limits
with HITL escalation for budget overruns.
"""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
from pydantic import BaseModel, Field
from loguru import logger
import json
import os

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM, RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.task import Task, CostMetrics
from ..models.hitl import HITLRequest, HITLRequestType, HITLRequestSeverity
from ..agents.hitl_manager import HITLManagerAgent


class BudgetPeriod(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    PROJECT = "project"


class CostAlertType(str, Enum):
    BUDGET_WARNING = "budget_warning"
    BUDGET_EXCEEDED = "budget_exceeded"
    UNUSUAL_SPIKE = "unusual_spike"
    INEFFICIENT_USAGE = "inefficient_usage"
    MODEL_OVERUSE = "model_overuse"


class CostAlert(BaseModel):
    """Cost alert for budget monitoring"""
    alert_type: CostAlertType
    severity: str = Field(description="low, medium, high, critical")
    message: str
    current_cost: float
    budget_limit: float
    period: BudgetPeriod
    task_id: Optional[str] = None
    agent_id: Optional[str] = None
    model_used: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    resolved: bool = False


class BudgetConfig(BaseModel):
    """Budget configuration for cost monitoring"""
    period: BudgetPeriod
    limit_usd: float
    warning_threshold: float = Field(default=0.8, ge=0.0, le=1.0)
    critical_threshold: float = Field(default=0.95, ge=0.0, le=1.0)
    auto_pause: bool = False
    require_approval: bool = False


class CostMetrics(BaseModel):
    """Detailed cost metrics for monitoring"""
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    model_breakdown: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    task_breakdown: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    agent_breakdown: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    period_metrics: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    efficiency_score: float = Field(default=1.0, ge=0.0, le=1.0)


class CostMonitorAgent(Agent):
    """
    Cost-Monitoring-Agent for LLM token usage tracking and budget management.
    
    This agent monitors costs across all tasks and agents, provides real-time
    cost tracking, and manages budget limits with intelligent alerts and HITL escalation.
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="cost_monitor_agent",
            instruction=self._get_instruction(),
            server_names=["zen"],
            **kwargs
        )
        
        # Budget configurations
        self.budget_configs: Dict[str, BudgetConfig] = {}
        
        # Cost tracking
        self.cost_metrics = CostMetrics()
        self.active_tasks: Dict[str, Task] = {}
        self.cost_history: List[Dict[str, Any]] = []
        
        # Alert tracking
        self.active_alerts: List[CostAlert] = []
        self.alert_history: List[CostAlert] = []
        
        # HITL integration
        self.hitl_manager = HITLManagerAgent()
        
        # Performance tracking
        self.start_time = datetime.utcnow()
        self.last_cleanup = datetime.utcnow()
        
        # Load existing cost data
        self._load_cost_data()

    def _get_instruction(self) -> str:
        """Get the instruction for the cost monitor agent."""
        return """
        You are a Cost-Monitoring-Agent responsible for tracking LLM token usage and managing budgets.
        
        Your role is to:
        1. Monitor LLM token consumption across all tasks and agents
        2. Track costs in real-time and maintain historical data
        3. Enforce budget limits and generate alerts for overruns
        4. Identify inefficient usage patterns and suggest optimizations
        5. Escalate to human operators when budget limits are exceeded
        6. Provide cost analysis and recommendations for optimization
        
        Key responsibilities:
        - Real-time cost tracking and monitoring
        - Budget limit enforcement with configurable thresholds
        - Intelligent alert generation and HITL escalation
        - Cost efficiency analysis and optimization recommendations
        - Historical cost data management and reporting
        
        Always prioritize cost efficiency while maintaining system functionality.
        """

    async def register_task(self, task: Task) -> None:
        """Register a task for cost monitoring."""
        self.active_tasks[task.id] = task
        logger.info(f"Registered task {task.id} for cost monitoring")

    async def update_task_cost(self, task_id: str, cost_metrics: CostMetrics) -> None:
        """Update cost metrics for a specific task."""
        if task_id not in self.active_tasks:
            logger.warning(f"Task {task_id} not found in active tasks")
            return
        
        task = self.active_tasks[task_id]
        
        # Update task cost metrics
        task.total_cost_metrics = cost_metrics
        
        # Update global metrics
        self.cost_metrics.total_tokens += cost_metrics.llm_tokens_used
        self.cost_metrics.total_cost_usd += cost_metrics.estimated_cost_usd
        
        # Update model breakdown
        if cost_metrics.model_used:
            if cost_metrics.model_used not in self.cost_metrics.model_breakdown:
                self.cost_metrics.model_breakdown[cost_metrics.model_used] = {
                    "tokens": 0,
                    "cost": 0.0,
                    "tasks": 0
                }
            self.cost_metrics.model_breakdown[cost_metrics.model_used]["tokens"] += cost_metrics.llm_tokens_used
            self.cost_metrics.model_breakdown[cost_metrics.model_used]["cost"] += cost_metrics.estimated_cost_usd
            self.cost_metrics.model_breakdown[cost_metrics.model_used]["tasks"] += 1
        
        # Update task breakdown
        self.cost_metrics.task_breakdown[task_id] = {
            "tokens": cost_metrics.llm_tokens_used,
            "cost": cost_metrics.estimated_cost_usd,
            "model": cost_metrics.model_used,
            "execution_time": cost_metrics.execution_time_seconds,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Update agent breakdown
        if task.assigned_agent_id:
            if task.assigned_agent_id not in self.cost_metrics.agent_breakdown:
                self.cost_metrics.agent_breakdown[task.assigned_agent_id] = {
                    "tokens": 0,
                    "cost": 0.0,
                    "tasks": 0
                }
            self.cost_metrics.agent_breakdown[task.assigned_agent_id]["tokens"] += cost_metrics.llm_tokens_used
            self.cost_metrics.agent_breakdown[task.assigned_agent_id]["cost"] += cost_metrics.estimated_cost_usd
            self.cost_metrics.agent_breakdown[task.assigned_agent_id]["tasks"] += 1
        
        # Check budget limits
        await self._check_budget_limits(task_id, cost_metrics)
        
        # Update efficiency score
        self._update_efficiency_score()
        
        logger.info(f"Updated cost for task {task_id}: ${cost_metrics.estimated_cost_usd:.4f}")

    async def set_budget_config(self, config: BudgetConfig) -> None:
        """Set budget configuration for cost monitoring."""
        self.budget_configs[config.period.value] = config
        logger.info(f"Set budget config for {config.period.value}: ${config.limit_usd}")

    async def get_cost_summary(self) -> Dict[str, Any]:
        """Get current cost summary."""
        return {
            "total_cost_usd": self.cost_metrics.total_cost_usd,
            "total_tokens": self.cost_metrics.total_tokens,
            "active_tasks": len(self.active_tasks),
            "model_breakdown": self.cost_metrics.model_breakdown,
            "efficiency_score": self.cost_metrics.efficiency_score,
            "active_alerts": len(self.active_alerts),
            "uptime_hours": (datetime.utcnow() - self.start_time).total_seconds() / 3600
        }

    async def get_budget_status(self) -> Dict[str, Any]:
        """Get current budget status for all periods."""
        status = {}
        
        for period, config in self.budget_configs.items():
            current_cost = self._get_period_cost(period)
            percentage = (current_cost / config.limit_usd) * 100 if config.limit_usd > 0 else 0
            
            status[period] = {
                "current_cost": current_cost,
                "limit": config.limit_usd,
                "percentage": percentage,
                "warning_threshold": config.warning_threshold * 100,
                "critical_threshold": config.critical_threshold * 100,
                "status": self._get_budget_status_level(percentage, config)
            }
        
        return status

    async def get_cost_analysis(self) -> Dict[str, Any]:
        """Get detailed cost analysis and recommendations."""
        analysis = {
            "summary": await self.get_cost_summary(),
            "budget_status": await self.get_budget_status(),
            "efficiency_analysis": self._analyze_efficiency(),
            "optimization_recommendations": self._generate_recommendations(),
            "alerts": [alert.dict() for alert in self.active_alerts],
            "top_cost_drivers": self._identify_cost_drivers()
        }
        
        return analysis

    async def _check_budget_limits(self, task_id: str, cost_metrics: CostMetrics) -> None:
        """Check if task cost exceeds budget limits and generate alerts."""
        for period, config in self.budget_configs.items():
            current_cost = self._get_period_cost(period)
            percentage = current_cost / config.limit_usd if config.limit_usd > 0 else 0
            
            # Check warning threshold
            if percentage >= config.warning_threshold and percentage < config.critical_threshold:
                await self._create_alert(
                    CostAlertType.BUDGET_WARNING,
                    f"Budget warning: {percentage:.1%} of {period} budget used",
                    current_cost,
                    config.limit_usd,
                    period,
                    task_id,
                    cost_metrics.model_used
                )
            
            # Check critical threshold
            elif percentage >= config.critical_threshold:
                await self._create_alert(
                    CostAlertType.BUDGET_EXCEEDED,
                    f"Budget exceeded: {percentage:.1%} of {period} budget used",
                    current_cost,
                    config.limit_usd,
                    period,
                    task_id,
                    cost_metrics.model_used
                )
                
                # Escalate to HITL if required
                if config.require_approval:
                    await self._escalate_to_hitl(period, current_cost, config.limit_usd, percentage)

    async def _create_alert(self, alert_type: CostAlertType, message: str, current_cost: float,
                          budget_limit: float, period: BudgetPeriod, task_id: Optional[str] = None,
                          model_used: Optional[str] = None) -> None:
        """Create a cost alert."""
        # Check if similar alert already exists
        for alert in self.active_alerts:
            if (alert.alert_type == alert_type and 
                alert.period == period and 
                not alert.resolved):
                return  # Alert already exists
        
        severity = "high" if alert_type == CostAlertType.BUDGET_EXCEEDED else "medium"
        
        alert = CostAlert(
            alert_type=alert_type,
            severity=severity,
            message=message,
            current_cost=current_cost,
            budget_limit=budget_limit,
            period=period,
            task_id=task_id,
            model_used=model_used
        )
        
        self.active_alerts.append(alert)
        logger.warning(f"Cost alert created: {message}")

    async def _escalate_to_hitl(self, period: BudgetPeriod, current_cost: float, 
                              budget_limit: float, percentage: float) -> None:
        """Escalate budget issue to human-in-the-loop."""
        try:
            request = HITLRequest(
                request_type=HITLRequestType.APPROVAL,
                title=f"Budget Limit Exceeded - {period.value.title()}",
                description=f"""
                The {period.value} budget limit has been exceeded.
                
                Current cost: ${current_cost:.2f}
                Budget limit: ${budget_limit:.2f}
                Usage: {percentage:.1%}
                
                Please review and approve continued spending or set new limits.
                """,
                severity=HITLRequestSeverity.HIGH,
                urgency="high",
                context={
                    "period": period.value,
                    "current_cost": current_cost,
                    "budget_limit": budget_limit,
                    "percentage": percentage
                }
            )
            
            await self.hitl_manager.create_request(request)
            logger.info(f"Escalated budget issue to HITL for {period.value}")
            
        except Exception as e:
            logger.exception(f"Failed to escalate budget issue to HITL: {e}")

    def _get_period_cost(self, period: str) -> float:
        """Get cost for a specific period."""
        now = datetime.utcnow()
        
        if period == BudgetPeriod.DAILY:
            start_time = now - timedelta(days=1)
        elif period == BudgetPeriod.WEEKLY:
            start_time = now - timedelta(weeks=1)
        elif period == BudgetPeriod.MONTHLY:
            start_time = now - timedelta(days=30)
        elif period == BudgetPeriod.PROJECT:
            start_time = self.start_time
        else:
            return self.cost_metrics.total_cost_usd
        
        # Calculate cost for the period
        period_cost = 0.0
        for task_data in self.cost_metrics.task_breakdown.values():
            task_time = datetime.fromisoformat(task_data["timestamp"])
            if task_time >= start_time:
                period_cost += task_data["cost"]
        
        return period_cost

    def _get_budget_status_level(self, percentage: float, config: BudgetConfig) -> str:
        """Get budget status level."""
        if percentage >= config.critical_threshold:
            return "critical"
        elif percentage >= config.warning_threshold:
            return "warning"
        else:
            return "normal"

    def _update_efficiency_score(self) -> None:
        """Update efficiency score based on cost patterns."""
        if self.cost_metrics.total_tokens == 0:
            self.cost_metrics.efficiency_score = 1.0
            return
        
        # Calculate efficiency based on cost per token and task completion
        avg_cost_per_token = self.cost_metrics.total_cost_usd / self.cost_metrics.total_tokens
        
        # Normalize efficiency score (lower cost per token = higher efficiency)
        # Assuming $0.001 per token as baseline for 1.0 efficiency
        baseline_cost_per_token = 0.001
        efficiency = max(0.0, min(1.0, baseline_cost_per_token / avg_cost_per_token))
        
        self.cost_metrics.efficiency_score = efficiency

    def _analyze_efficiency(self) -> Dict[str, Any]:
        """Analyze cost efficiency patterns."""
        analysis = {
            "overall_efficiency": self.cost_metrics.efficiency_score,
            "cost_per_token": self.cost_metrics.total_cost_usd / max(self.cost_metrics.total_tokens, 1),
            "model_efficiency": {},
            "agent_efficiency": {}
        }
        
        # Analyze model efficiency
        for model, data in self.cost_metrics.model_breakdown.items():
            if data["tokens"] > 0:
                cost_per_token = data["cost"] / data["tokens"]
                analysis["model_efficiency"][model] = {
                    "cost_per_token": cost_per_token,
                    "total_cost": data["cost"],
                    "total_tokens": data["tokens"]
                }
        
        # Analyze agent efficiency
        for agent, data in self.cost_metrics.agent_breakdown.items():
            if data["tokens"] > 0:
                cost_per_token = data["cost"] / data["tokens"]
                analysis["agent_efficiency"][agent] = {
                    "cost_per_token": cost_per_token,
                    "total_cost": data["cost"],
                    "total_tokens": data["tokens"],
                    "tasks_completed": data["tasks"]
                }
        
        return analysis

    def _generate_recommendations(self) -> List[str]:
        """Generate cost optimization recommendations."""
        recommendations = []
        
        # Check for expensive models
        for model, data in self.cost_metrics.model_breakdown.items():
            if data["cost"] > self.cost_metrics.total_cost_usd * 0.5:  # More than 50% of total cost
                recommendations.append(f"Consider using cheaper models for tasks currently using {model}")
        
        # Check for inefficient agents
        for agent, data in self.cost_metrics.agent_breakdown.items():
            if data["tokens"] > 0:
                cost_per_token = data["cost"] / data["tokens"]
                if cost_per_token > 0.002:  # High cost per token
                    recommendations.append(f"Agent {agent} has high cost per token (${cost_per_token:.4f}), consider optimization")
        
        # Check for budget overruns
        for period, config in self.budget_configs.items():
            current_cost = self._get_period_cost(period)
            if current_cost > config.limit_usd:
                recommendations.append(f"Budget exceeded for {period.value} period, consider reducing costs or increasing limit")
        
        # General recommendations
        if self.cost_metrics.efficiency_score < 0.7:
            recommendations.append("Overall efficiency is low, consider reviewing model selection and task complexity")
        
        if len(recommendations) == 0:
            recommendations.append("Cost efficiency is good, continue current practices")
        
        return recommendations

    def _identify_cost_drivers(self) -> List[Dict[str, Any]]:
        """Identify top cost drivers."""
        drivers = []
        
        # Top models by cost
        for model, data in sorted(
            self.cost_metrics.model_breakdown.items(),
            key=lambda x: x[1]["cost"],
            reverse=True
        )[:5]:
            drivers.append({
                "type": "model",
                "name": model,
                "cost": data["cost"],
                "percentage": (data["cost"] / self.cost_metrics.total_cost_usd) * 100
            })
        
        # Top agents by cost
        for agent, data in sorted(
            self.cost_metrics.agent_breakdown.items(),
            key=lambda x: x[1]["cost"],
            reverse=True
        )[:5]:
            drivers.append({
                "type": "agent",
                "name": agent,
                "cost": data["cost"],
                "percentage": (data["cost"] / self.cost_metrics.total_cost_usd) * 100
            })
        
        # Top tasks by cost
        for task_id, data in sorted(
            self.cost_metrics.task_breakdown.items(),
            key=lambda x: x[1]["cost"],
            reverse=True
        )[:5]:
            drivers.append({
                "type": "task",
                "name": task_id,
                "cost": data["cost"],
                "percentage": (data["cost"] / self.cost_metrics.total_cost_usd) * 100
            })
        
        return sorted(drivers, key=lambda x: x["cost"], reverse=True)

    def _load_cost_data(self) -> None:
        """Load existing cost data from storage."""
        try:
            cost_file = "cost_data.json"
            if os.path.exists(cost_file):
                with open(cost_file, 'r') as f:
                    data = json.load(f)
                    self.cost_metrics = CostMetrics(**data.get("metrics", {}))
                    self.active_alerts = [CostAlert(**alert) for alert in data.get("alerts", [])]
                    logger.info("Loaded existing cost data")
        except Exception as e:
            logger.warning(f"Failed to load cost data: {e}")

    async def _save_cost_data(self) -> None:
        """Save cost data to storage."""
        try:
            cost_file = "cost_data.json"
            data = {
                "metrics": self.cost_metrics.dict(),
                "alerts": [alert.dict() for alert in self.active_alerts],
                "timestamp": datetime.utcnow().isoformat()
            }
            with open(cost_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save cost data: {e}")

    async def cleanup_completed_tasks(self) -> None:
        """Clean up completed tasks from active tracking."""
        completed_tasks = []
        for task_id, task in self.active_tasks.items():
            if task.status.value in ["completed", "failed", "cancelled"]:
                completed_tasks.append(task_id)
        
        for task_id in completed_tasks:
            del self.active_tasks[task_id]
        
        if completed_tasks:
            logger.info(f"Cleaned up {len(completed_tasks)} completed tasks")
            await self._save_cost_data()

    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute the cost monitor agent."""
        # Parse command from task input
        if "summary" in task_input.lower():
            summary = await self.get_cost_summary()
            return f"Cost Summary: {json.dumps(summary, indent=2)}"
        elif "budget" in task_input.lower():
            status = await self.get_budget_status()
            return f"Budget Status: {json.dumps(status, indent=2)}"
        elif "analysis" in task_input.lower():
            analysis = await self.get_cost_analysis()
            return f"Cost Analysis: {json.dumps(analysis, indent=2)}"
        else:
            return "Available commands: summary, budget, analysis" 