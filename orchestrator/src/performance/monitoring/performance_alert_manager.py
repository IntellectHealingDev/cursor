"""
Performance Alert Manager for Phase 8.3.

This agent manages performance-related alerts, implements alert escalation,
provides performance recommendations, and tracks alert resolution.
"""

from datetime import datetime
from typing import Dict, List, Optional, Any
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ...models.performance import PerformanceAlert


class PerformanceAlertManager(Agent):
    """
    Performance Alert Manager for handling performance alerts and recommendations.
    
    This agent manages the lifecycle of performance alerts, implements escalation
    procedures, and provides actionable recommendations for performance issues.
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="performance_alert_manager",
            instruction=self._get_instruction(),
            server_names=["zen"],
            llm_factory=AnthropicAugmentedLLM,
            **kwargs
        )
        
        # Alert management state
        self.active_alerts: List[PerformanceAlert] = []
        self.resolved_alerts: List[PerformanceAlert] = []
        self.escalation_threshold = 3  # Number of alerts before escalation
        
    def _get_instruction(self) -> str:
        return """You are a Performance Alert Manager responsible for managing
        performance-related alerts and providing actionable recommendations.
        
        Your role is to:
        1. Manage performance alert lifecycle
        2. Implement alert escalation procedures
        3. Provide performance recommendations
        4. Track alert resolution and effectiveness
        5. Coordinate with other agents for alert handling
        
        Always provide clear, actionable recommendations and ensure alerts are
        properly tracked and resolved."""
    
    async def add_alert(self, alert: PerformanceAlert) -> None:
        """Add a new performance alert"""
        self.active_alerts.append(alert)
        logger.info(f"Added performance alert: {alert.title}")
        
        # Check for escalation
        await self._check_escalation()
    
    async def resolve_alert(self, alert_id: str, resolved_by: str) -> bool:
        """Resolve a performance alert"""
        for i, alert in enumerate(self.active_alerts):
            if alert.alert_id == alert_id:
                alert.status = "resolved"
                alert.resolved_at = datetime.utcnow()
                alert.resolved_by = resolved_by
                
                self.resolved_alerts.append(alert)
                self.active_alerts.pop(i)
                
                logger.info(f"Resolved performance alert: {alert.title}")
                return True
        
        return False
    
    async def _check_escalation(self) -> None:
        """Check if alerts need escalation"""
        critical_alerts = [a for a in self.active_alerts if a.severity == "critical"]
        high_alerts = [a for a in self.active_alerts if a.severity == "high"]
        
        if len(critical_alerts) >= self.escalation_threshold:
            await self._escalate_alerts(critical_alerts, "critical")
        elif len(high_alerts) >= self.escalation_threshold:
            await self._escalate_alerts(high_alerts, "high")
    
    async def _escalate_alerts(self, alerts: List[PerformanceAlert], severity: str) -> None:
        """Escalate alerts to higher priority"""
        logger.warning(f"Escalating {len(alerts)} {severity} alerts")
        
        # This would integrate with HITL system for human intervention
        # For now, just log the escalation
    
    async def get_alert_summary(self) -> Dict[str, Any]:
        """Get a summary of alert status"""
        return {
            "active_alerts": len(self.active_alerts),
            "resolved_alerts": len(self.resolved_alerts),
            "critical_alerts": len([a for a in self.active_alerts if a.severity == "critical"]),
            "high_alerts": len([a for a in self.active_alerts if a.severity == "high"]),
            "medium_alerts": len([a for a in self.active_alerts if a.severity == "medium"]),
            "low_alerts": len([a for a in self.active_alerts if a.severity == "low"])
        }
    
    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute the performance alert manager"""
        try:
            summary = await self.get_alert_summary()
            
            return f"""Performance alert management status:
            
            Active Alerts: {summary['active_alerts']}
            Resolved Alerts: {summary['resolved_alerts']}
            
            Alert Breakdown:
            - Critical: {summary['critical_alerts']}
            - High: {summary['high_alerts']}
            - Medium: {summary['medium_alerts']}
            - Low: {summary['low_alerts']}
            """
            
        except Exception as e:
            logger.error(f"Error in performance alert manager execution: {e}")
            return f"Error during alert management: {str(e)}" 