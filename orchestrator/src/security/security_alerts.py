"""
Security Alert System and Automated Response for Orchestrator AI.

This module provides comprehensive security alerting, automated response
mechanisms, and integration with all security components.
"""

import os
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any, Tuple
from pathlib import Path
from loguru import logger

from ..models.security import (
    SecurityAlert, AutomatedResponse, AlertSeverity, AlertStatus,
    SecurityLevel, SecurityViolationType, SecurityViolation
)
from .ip_access_control import ip_access_control_manager
from .rate_limiter import rate_limiter
from .credential_rotation import credential_rotation_manager
from .permission_revocation import permission_revocation_manager


class SecurityAlertManager:
    """
    Comprehensive security alert and automated response system.
    
    Features:
    - Multi-source alert aggregation
    - Automated response execution
    - Alert escalation and notification
    - Integration with all security components
    - Alert correlation and deduplication
    - Performance monitoring and optimization
    """
    
    def __init__(self, config_dir: str = None):
        """
        Initialize the security alert manager.
        
        Args:
            config_dir: Directory to store alert configurations
        """
        self.config_dir = Path(config_dir or "orchestrator/security/alerts")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Alert storage
        self._alerts: List[SecurityAlert] = []
        self._automated_responses: Dict[str, AutomatedResponse] = {}
        self._active_responses: Dict[str, AutomatedResponse] = {}
        
        # Alert correlation
        self._alert_correlation: Dict[str, List[str]] = {}  # correlation_key -> alert_ids
        self._correlation_lock = asyncio.Lock()
        
        # Performance tracking
        self._alert_stats: Dict[str, int] = {
            "total_alerts": 0,
            "active_alerts": 0,
            "resolved_alerts": 0,
            "escalated_alerts": 0,
            "automated_responses": 0
        }
        
        # Load existing configurations
        asyncio.create_task(self._load_automated_responses())
        
        # Start background tasks
        asyncio.create_task(self._alert_processor())
        asyncio.create_task(self._escalation_monitor())
        asyncio.create_task(self._stats_cleanup())
        
        logger.info("Security Alert Manager initialized successfully")
    
    async def create_alert(
        self,
        title: str,
        description: str,
        severity: AlertSeverity,
        alert_type: str,
        source_id: str,
        source_type: str,
        details: Dict[str, Any] = None,
        auto_resolve_after: Optional[datetime] = None
    ) -> SecurityAlert:
        """
        Create a new security alert.
        
        Args:
            title: Alert title
            description: Alert description
            severity: Alert severity level
            alert_type: Type of alert
            source_id: ID of the source
            source_type: Type of source
            details: Additional details
            auto_resolve_after: When to auto-resolve
            
        Returns:
            The created security alert
        """
        try:
            # Create alert
            alert = SecurityAlert(
                title=title,
                description=description,
                severity=severity,
                alert_type=alert_type,
                source_id=source_id,
                source_type=source_type,
                details=details or {},
                auto_resolve_after=auto_resolve_after
            )
            
            # Add to storage
            self._alerts.append(alert)
            self._alert_stats["total_alerts"] += 1
            self._alert_stats["active_alerts"] += 1
            
            # Check for correlation
            await self._check_alert_correlation(alert)
            
            # Check for automated responses
            await self._check_automated_responses(alert)
            
            logger.info(f"Created security alert: {alert.title} ({alert.severity})")
            return alert
            
        except Exception as e:
            logger.error(f"Error creating alert: {e}")
            raise
    
    async def get_alerts(
        self,
        status: Optional[AlertStatus] = None,
        severity: Optional[AlertSeverity] = None,
        alert_type: Optional[str] = None,
        source_id: Optional[str] = None,
        hours: int = 24
    ) -> List[SecurityAlert]:
        """
        Get alerts with optional filtering.
        
        Args:
            status: Filter by alert status
            severity: Filter by alert severity
            alert_type: Filter by alert type
            source_id: Filter by source ID
            hours: Number of hours to look back
            
        Returns:
            List of matching alerts
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            filtered_alerts = [
                alert for alert in self._alerts
                if alert.created_at >= cutoff_time
            ]
            
            if status:
                filtered_alerts = [alert for alert in filtered_alerts if alert.status == status]
            
            if severity:
                filtered_alerts = [alert for alert in filtered_alerts if alert.severity == severity]
            
            if alert_type:
                filtered_alerts = [alert for alert in filtered_alerts if alert.alert_type == alert_type]
            
            if source_id:
                filtered_alerts = [alert for alert in filtered_alerts if alert.source_id == source_id]
            
            return filtered_alerts
            
        except Exception as e:
            logger.error(f"Error getting alerts: {e}")
            return []
    
    async def acknowledge_alert(
        self,
        alert_id: str,
        acknowledged_by: str,
        notes: str = None
    ) -> bool:
        """
        Acknowledge an alert.
        
        Args:
            alert_id: ID of the alert to acknowledge
            acknowledged_by: ID of the entity acknowledging
            notes: Optional notes
            
        Returns:
            True if acknowledged successfully
        """
        try:
            alert = await self._find_alert_by_id(alert_id)
            if not alert:
                return False
            
            alert.status = AlertStatus.ACKNOWLEDGED
            alert.acknowledged_at = datetime.utcnow()
            alert.acknowledged_by = acknowledged_by
            
            if notes:
                alert.details["acknowledgment_notes"] = notes
            
            logger.info(f"Alert acknowledged: {alert.title} by {acknowledged_by}")
            return True
            
        except Exception as e:
            logger.error(f"Error acknowledging alert: {e}")
            return False
    
    async def resolve_alert(
        self,
        alert_id: str,
        resolved_by: str,
        resolution_notes: str = None
    ) -> bool:
        """
        Resolve an alert.
        
        Args:
            alert_id: ID of the alert to resolve
            resolved_by: ID of the entity resolving
            resolution_notes: Optional resolution notes
            
        Returns:
            True if resolved successfully
        """
        try:
            alert = await self._find_alert_by_id(alert_id)
            if not alert:
                return False
            
            alert.status = AlertStatus.RESOLVED
            alert.resolved_at = datetime.utcnow()
            alert.resolved_by = resolved_by
            
            if resolution_notes:
                alert.details["resolution_notes"] = resolution_notes
            
            self._alert_stats["active_alerts"] -= 1
            self._alert_stats["resolved_alerts"] += 1
            
            logger.info(f"Alert resolved: {alert.title} by {resolved_by}")
            return True
            
        except Exception as e:
            logger.error(f"Error resolving alert: {e}")
            return False
    
    async def escalate_alert(
        self,
        alert_id: str,
        escalation_reason: str,
        escalated_by: str = "system"
    ) -> bool:
        """
        Escalate an alert.
        
        Args:
            alert_id: ID of the alert to escalate
            escalation_reason: Reason for escalation
            escalated_by: ID of the entity escalating
            
        Returns:
            True if escalated successfully
        """
        try:
            alert = await self._find_alert_by_id(alert_id)
            if not alert:
                return False
            
            alert.status = AlertStatus.ESCALATED
            alert.escalation_level += 1
            alert.details["escalation_reason"] = escalation_reason
            alert.details["escalated_by"] = escalated_by
            alert.details["escalated_at"] = datetime.utcnow().isoformat()
            
            self._alert_stats["escalated_alerts"] += 1
            
            logger.warning(f"Alert escalated: {alert.title} - {escalation_reason}")
            return True
            
        except Exception as e:
            logger.error(f"Error escalating alert: {e}")
            return False
    
    async def create_automated_response(
        self,
        name: str,
        description: str,
        trigger_conditions: Dict[str, Any],
        actions: List[Dict[str, Any]],
        severity_threshold: AlertSeverity = AlertSeverity.WARNING
    ) -> AutomatedResponse:
        """
        Create an automated response configuration.
        
        Args:
            name: Name of the response
            description: Description of the response
            trigger_conditions: Conditions that trigger the response
            actions: Actions to execute
            severity_threshold: Minimum severity to trigger
            
        Returns:
            The created automated response
        """
        try:
            response = AutomatedResponse(
                name=name,
                description=description,
                trigger_conditions=trigger_conditions,
                actions=actions,
                severity_threshold=severity_threshold
            )
            
            self._automated_responses[response.id] = response
            if response.is_active:
                self._active_responses[response.id] = response
            
            await self._save_automated_response(response)
            
            logger.info(f"Created automated response: {response.name}")
            return response
            
        except Exception as e:
            logger.error(f"Error creating automated response: {e}")
            raise
    
    async def execute_automated_response(
        self,
        response_id: str,
        alert: SecurityAlert,
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Execute an automated response.
        
        Args:
            response_id: ID of the response to execute
            alert: Alert that triggered the response
            context: Additional context
            
        Returns:
            Execution result
        """
        try:
            response = self._automated_responses.get(response_id)
            if not response:
                return {
                    "success": False,
                    "reason": "response_not_found",
                    "details": {"response_id": response_id}
                }
            
            if not response.is_active:
                return {
                    "success": False,
                    "reason": "response_inactive",
                    "details": {"response_id": response_id}
                }
            
            # Execute actions
            results = []
            for action in response.actions:
                action_result = await self._execute_action(action, alert, context)
                results.append({
                    "action": action,
                    "result": action_result
                })
            
            self._alert_stats["automated_responses"] += 1
            
            return {
                "success": len(results) > 0,
                "response_id": response_id,
                "actions_executed": len(results),
                "results": results
            }
            
        except Exception as e:
            logger.error(f"Error executing automated response: {e}")
            return {
                "success": False,
                "reason": "execution_error",
                "details": {"error": str(e)}
            }
    
    async def get_alert_statistics(self) -> Dict[str, Any]:
        """
        Get alert statistics.
        
        Returns:
            Alert statistics
        """
        try:
            now = datetime.utcnow()
            
            # Calculate additional stats
            recent_alerts = [
                alert for alert in self._alerts
                if alert.created_at >= now - timedelta(hours=24)
            ]
            
            severity_counts = {}
            type_counts = {}
            
            for alert in recent_alerts:
                severity_counts[alert.severity] = severity_counts.get(alert.severity, 0) + 1
                type_counts[alert.alert_type] = type_counts.get(alert.alert_type, 0) + 1
            
            return {
                **self._alert_stats,
                "recent_alerts_24h": len(recent_alerts),
                "severity_distribution": severity_counts,
                "type_distribution": type_counts,
                "correlation_groups": len(self._alert_correlation)
            }
            
        except Exception as e:
            logger.error(f"Error getting alert statistics: {e}")
            return {}
    
    async def _find_alert_by_id(self, alert_id: str) -> Optional[SecurityAlert]:
        """Find an alert by ID"""
        for alert in self._alerts:
            if alert.id == alert_id:
                return alert
        return None
    
    async def _check_alert_correlation(self, alert: SecurityAlert):
        """Check for alert correlation"""
        try:
            # Create correlation key based on alert properties
            correlation_key = f"{alert.alert_type}:{alert.source_id}:{alert.source_type}"
            
            async with self._correlation_lock:
                if correlation_key not in self._alert_correlation:
                    self._alert_correlation[correlation_key] = []
                
                self._alert_correlation[correlation_key].append(alert.id)
                
                # Check if we have multiple similar alerts
                if len(self._alert_correlation[correlation_key]) >= 3:
                    # Create correlation alert
                    await self.create_alert(
                        title=f"Alert Correlation: {alert.alert_type}",
                        description=f"Multiple similar alerts detected for {alert.source_type} {alert.source_id}",
                        severity=AlertSeverity.WARNING,
                        alert_type="alert_correlation",
                        source_id=alert.source_id,
                        source_type=alert.source_type,
                        details={
                            "correlation_key": correlation_key,
                            "alert_count": len(self._alert_correlation[correlation_key]),
                            "related_alerts": self._alert_correlation[correlation_key]
                        }
                    )
            
        except Exception as e:
            logger.error(f"Error checking alert correlation: {e}")
    
    async def _check_automated_responses(self, alert: SecurityAlert):
        """Check for applicable automated responses"""
        try:
            for response in self._active_responses.values():
                if await self._should_trigger_response(response, alert):
                    await self.execute_automated_response(response.id, alert)
            
        except Exception as e:
            logger.error(f"Error checking automated responses: {e}")
    
    async def _should_trigger_response(
        self,
        response: AutomatedResponse,
        alert: SecurityAlert
    ) -> bool:
        """Check if a response should be triggered"""
        try:
            # Check severity threshold
            if alert.severity.value < response.severity_threshold.value:
                return False
            
            # Check trigger conditions
            conditions = response.trigger_conditions
            
            # Check alert type
            if "alert_type" in conditions and conditions["alert_type"] != alert.alert_type:
                return False
            
            # Check severity
            if "severity" in conditions and conditions["severity"] != alert.severity:
                return False
            
            # Check source type
            if "source_type" in conditions and conditions["source_type"] != alert.source_type:
                return False
            
            # Check custom conditions
            if "custom_conditions" in conditions:
                for condition in conditions["custom_conditions"]:
                    if not await self._evaluate_custom_condition(condition, alert):
                        return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking response trigger: {e}")
            return False
    
    async def _evaluate_custom_condition(
        self,
        condition: Dict[str, Any],
        alert: SecurityAlert
    ) -> bool:
        """Evaluate a custom condition"""
        try:
            condition_type = condition.get("type")
            
            if condition_type == "field_equals":
                field = condition.get("field")
                value = condition.get("value")
                return alert.details.get(field) == value
            
            elif condition_type == "field_contains":
                field = condition.get("field")
                value = condition.get("value")
                field_value = alert.details.get(field, "")
                return value in str(field_value)
            
            elif condition_type == "time_window":
                # TODO: Implement time window conditions
                return True
            
            return True
            
        except Exception as e:
            logger.error(f"Error evaluating custom condition: {e}")
            return False
    
    async def _execute_action(
        self,
        action: Dict[str, Any],
        alert: SecurityAlert,
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Execute a single action"""
        try:
            action_type = action.get("type")
            
            if action_type == "escalate_alert":
                success = await self.escalate_alert(
                    alert.id,
                    action.get("reason", "Automated escalation"),
                    "automated_response"
                )
                return {"success": success, "action": "escalate"}
            
            elif action_type == "revoke_permissions":
                agent_id = action.get("agent_id") or alert.source_id
                result = await permission_revocation_manager.revoke_permissions(
                    agent_id,
                    revocation_reason=f"Automated response to {alert.alert_type}"
                )
                return {"success": result["success"], "action": "revoke_permissions", "result": result}
            
            elif action_type == "block_ip":
                ip_address = action.get("ip_address") or alert.details.get("ip_address")
                if ip_address:
                    # Add IP to blocked list
                    # TODO: Implement IP blocking
                    return {"success": True, "action": "block_ip", "ip": ip_address}
                return {"success": False, "action": "block_ip", "reason": "no_ip_address"}
            
            elif action_type == "rate_limit":
                target_type = action.get("target_type", "agent")
                target_id = action.get("target_id") or alert.source_id
                limit_type = action.get("limit_type", "requests_per_minute")
                limit_value = action.get("limit_value", 10)
                
                # Create temporary rate limit
                # TODO: Implement dynamic rate limiting
                return {"success": True, "action": "rate_limit", "target": target_id}
            
            elif action_type == "rotate_credentials":
                credential_id = action.get("credential_id")
                if credential_id:
                    result = await credential_rotation_manager.rotate_credential(
                        credential_id,
                        "new_value",  # TODO: Generate new value
                        "automated_response",
                        "security_alert"
                    )
                    return {"success": result["success"], "action": "rotate_credentials", "result": result}
                return {"success": False, "action": "rotate_credentials", "reason": "no_credential_id"}
            
            elif action_type == "create_alert":
                # Create a follow-up alert
                follow_up_alert = await self.create_alert(
                    title=action.get("title", "Follow-up Alert"),
                    description=action.get("description", "Automated follow-up"),
                    severity=AlertSeverity(action.get("severity", "info")),
                    alert_type=action.get("alert_type", "follow_up"),
                    source_id=alert.source_id,
                    source_type=alert.source_type,
                    details=action.get("details", {})
                )
                return {"success": True, "action": "create_alert", "alert_id": follow_up_alert.id}
            
            else:
                return {"success": False, "action": action_type, "reason": "unknown_action"}
            
        except Exception as e:
            logger.error(f"Error executing action {action.get('type')}: {e}")
            return {"success": False, "action": action.get("type"), "error": str(e)}
    
    async def _alert_processor(self):
        """Process alerts and handle auto-resolution"""
        while True:
            try:
                await asyncio.sleep(60)  # Run every minute
                
                now = datetime.utcnow()
                
                # Check for auto-resolution
                for alert in self._alerts:
                    if (alert.status == AlertStatus.ACTIVE and 
                        alert.auto_resolve_after and 
                        alert.auto_resolve_after <= now):
                        await self.resolve_alert(
                            alert.id,
                            "system",
                            "Auto-resolved after timeout"
                        )
                
            except Exception as e:
                logger.error(f"Error in alert processor: {e}")
    
    async def _escalation_monitor(self):
        """Monitor for alerts that need escalation"""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                # Check for alerts that should be escalated
                for alert in self._alerts:
                    if alert.status == AlertStatus.ACTIVE:
                        # Escalate critical alerts after 30 minutes
                        if (alert.severity == AlertSeverity.CRITICAL and
                            alert.created_at <= datetime.utcnow() - timedelta(minutes=30)):
                            await self.escalate_alert(
                                alert.id,
                                "Critical alert not acknowledged within 30 minutes"
                            )
                        
                        # Escalate high severity alerts after 2 hours
                        elif (alert.severity == AlertSeverity.ERROR and
                              alert.created_at <= datetime.utcnow() - timedelta(hours=2)):
                            await self.escalate_alert(
                                alert.id,
                                "High severity alert not acknowledged within 2 hours"
                            )
                
            except Exception as e:
                logger.error(f"Error in escalation monitor: {e}")
    
    async def _stats_cleanup(self):
        """Clean up old alerts and statistics"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Remove alerts older than 90 days
                cutoff_time = datetime.utcnow() - timedelta(days=90)
                self._alerts = [
                    alert for alert in self._alerts
                    if alert.created_at >= cutoff_time
                ]
                
                # Clean up correlation data
                async with self._correlation_lock:
                    for key in list(self._alert_correlation.keys()):
                        self._alert_correlation[key] = [
                            alert_id for alert_id in self._alert_correlation[key]
                            if any(alert.id == alert_id and alert.created_at >= cutoff_time 
                                  for alert in self._alerts)
                        ]
                        if not self._alert_correlation[key]:
                            del self._alert_correlation[key]
                
            except Exception as e:
                logger.error(f"Error in stats cleanup: {e}")
    
    async def _load_automated_responses(self):
        """Load automated responses from storage"""
        try:
            for response_file in self.config_dir.glob("automated_response_*.json"):
                try:
                    with open(response_file, 'r') as f:
                        data = json.load(f)
                    
                    response = AutomatedResponse(**data)
                    self._automated_responses[response.id] = response
                    
                    if response.is_active:
                        self._active_responses[response.id] = response
                    
                except Exception as e:
                    logger.error(f"Error loading response {response_file}: {e}")
            
            logger.info(f"Loaded {len(self._automated_responses)} automated responses")
            
        except Exception as e:
            logger.error(f"Error loading automated responses: {e}")
    
    async def _save_automated_response(self, response: AutomatedResponse):
        """Save automated response to storage"""
        try:
            response_file = self.config_dir / f"automated_response_{response.id}.json"
            with open(response_file, 'w') as f:
                json.dump(response.dict(), f, indent=2, default=str)
            
        except Exception as e:
            logger.error(f"Error saving automated response: {e}")


# Global instance
security_alert_manager = SecurityAlertManager() 