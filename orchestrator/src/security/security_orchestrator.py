"""
Security Orchestrator for Orchestrator AI.

This module provides a centralized orchestrator for coordinating
all security components and managing security operations.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from loguru import logger

from ..models.security import (
    SecurityLevel, SecurityViolationType, SecurityViolation, AlertSeverity,
    SecurityAlert, SecurityMetrics, ResourceType, PermissionType
)
from .ip_access_control import IPAccessControlManager
from .rate_limiter import RateLimiter
from .credential_rotation import CredentialRotationManager
from .permission_revocation import PermissionRevocationManager
from .access_control import AccessControlManager
from .security_manager import SecurityManager
from .security_alerts import SecurityAlertManager


class SecurityOrchestrator:
    """
    Centralized security orchestrator for coordinating all security components.
    
    Features:
    - Unified security operations
    - Cross-component coordination
    - Security event processing
    - Automated response coordination
    - Security metrics aggregation
    - Policy enforcement coordination
    """
    
    def __init__(self):
        """Initialize the security orchestrator"""
        # Initialize all security components
        self.ip_access_control = IPAccessControlManager()
        self.rate_limiter = RateLimiter()
        self.credential_rotation = CredentialRotationManager()
        self.permission_revocation = PermissionRevocationManager()
        self.access_control = AccessControlManager()
        self.security_manager = SecurityManager()
        self.alert_manager = SecurityAlertManager()
        
        # Security metrics tracking
        self._security_metrics: Dict[str, SecurityMetrics] = {}
        self._active_security_events: Set[str] = set()
        
        # Start background tasks
        asyncio.create_task(self._security_monitor())
        asyncio.create_task(self._metrics_aggregator())
        asyncio.create_task(self._event_processor())
        
        logger.info("Security Orchestrator initialized successfully")
    
    async def validate_request(
        self,
        agent_id: str,
        ip_address: str,
        resource_type: ResourceType,
        resource_identifier: str,
        required_permissions: List[PermissionType],
        rate_limit_type: str = "requests_per_minute"
    ) -> Dict[str, Any]:
        """
        Comprehensive request validation across all security components.
        
        Args:
            agent_id: ID of the requesting agent
            ip_address: IP address of the request
            resource_type: Type of resource being accessed
            resource_identifier: Specific resource identifier
            required_permissions: Permissions required for the request
            rate_limit_type: Type of rate limiting to apply
            
        Returns:
            Validation result with details
        """
        try:
            validation_result = {
                "allowed": True,
                "reason": "all_checks_passed",
                "details": {},
                "violations": []
            }
            
            # 1. IP Access Control Check
            ip_check = await self.ip_access_control.validate_ip_access(
                ip_address=ip_address,
                agent_id=agent_id,
                resource_type=resource_type.value,
                resource_identifier=resource_identifier
            )
            
            if not ip_check["allowed"]:
                validation_result["allowed"] = False
                validation_result["reason"] = "ip_access_denied"
                validation_result["details"]["ip_check"] = ip_check
                validation_result["violations"].append({
                    "type": SecurityViolationType.IP_VIOLATION,
                    "severity": SecurityLevel.HIGH,
                    "details": ip_check
                })
                return validation_result
            
            # 2. Permission Check
            permission_check = await self.access_control.check_permission(
                agent_id=agent_id,
                resource_type=resource_type,
                resource_identifier=resource_identifier,
                required_permissions=required_permissions
            )
            
            if not permission_check:
                validation_result["allowed"] = False
                validation_result["reason"] = "permission_denied"
                validation_result["details"]["permission_check"] = {
                    "has_permissions": False,
                    "required_permissions": [p.value for p in required_permissions]
                }
                validation_result["violations"].append({
                    "type": SecurityViolationType.PERMISSION_VIOLATION,
                    "severity": SecurityLevel.MEDIUM,
                    "details": {"required_permissions": [p.value for p in required_permissions]}
                })
                return validation_result
            
            # 3. Rate Limit Check
            rate_limit_check = await self.rate_limiter.check_rate_limit(
                target_type="agent",
                target_identifier=agent_id,
                rate_limit_type=rate_limit_type,
                value=1,
                agent_id=agent_id
            )
            
            if not rate_limit_check["allowed"]:
                validation_result["allowed"] = False
                validation_result["reason"] = "rate_limit_exceeded"
                validation_result["details"]["rate_limit_check"] = rate_limit_check
                validation_result["violations"].append({
                    "type": SecurityViolationType.RATE_LIMIT_VIOLATION,
                    "severity": SecurityLevel.MEDIUM,
                    "details": rate_limit_check
                })
                return validation_result
            
            # 4. Record the request for rate limiting
            await self.rate_limiter.record_request(
                target_type="agent",
                target_identifier=agent_id,
                rate_limit_type=rate_limit_type,
                value=1,
                agent_id=agent_id
            )
            
            # All checks passed
            validation_result["details"] = {
                "ip_check": ip_check,
                "permission_check": {"has_permissions": True},
                "rate_limit_check": rate_limit_check
            }
            
            return validation_result
            
        except Exception as e:
            logger.error(f"Error in request validation: {e}")
            return {
                "allowed": False,
                "reason": "validation_error",
                "details": {"error": str(e)},
                "violations": []
            }
    
    async def process_security_event(
        self,
        event_type: str,
        event_data: Dict[str, Any],
        source_agent_id: str = None
    ) -> Dict[str, Any]:
        """
        Process a security event and coordinate responses.
        
        Args:
            event_type: Type of security event
            event_data: Event data
            source_agent_id: ID of the source agent
            
        Returns:
            Processing result
        """
        try:
            event_id = f"{event_type}_{datetime.utcnow().timestamp()}"
            self._active_security_events.add(event_id)
            
            processing_result = {
                "event_id": event_id,
                "processed": True,
                "actions_taken": [],
                "alerts_created": [],
                "escalations": []
            }
            
            # Process based on event type
            if event_type == "security_violation":
                result = await self._process_security_violation(event_data, source_agent_id)
                processing_result["actions_taken"].extend(result.get("actions", []))
                processing_result["alerts_created"].extend(result.get("alerts", []))
                
            elif event_type == "credential_expiration":
                result = await self._process_credential_expiration(event_data, source_agent_id)
                processing_result["actions_taken"].extend(result.get("actions", []))
                processing_result["alerts_created"].extend(result.get("alerts", []))
                
            elif event_type == "permission_violation":
                result = await self._process_permission_violation(event_data, source_agent_id)
                processing_result["actions_taken"].extend(result.get("actions", []))
                processing_result["alerts_created"].extend(result.get("alerts", []))
                
            elif event_type == "rate_limit_violation":
                result = await self._process_rate_limit_violation(event_data, source_agent_id)
                processing_result["actions_taken"].extend(result.get("actions", []))
                processing_result["alerts_created"].extend(result.get("alerts", []))
                
            elif event_type == "ip_violation":
                result = await self._process_ip_violation(event_data, source_agent_id)
                processing_result["actions_taken"].extend(result.get("actions", []))
                processing_result["alerts_created"].extend(result.get("alerts", []))
                
            else:
                # Generic event processing
                result = await self._process_generic_event(event_type, event_data, source_agent_id)
                processing_result["actions_taken"].extend(result.get("actions", []))
                processing_result["alerts_created"].extend(result.get("alerts", []))
            
            # Check for escalations
            if any(alert.get("severity") == AlertSeverity.CRITICAL for alert in processing_result["alerts_created"]):
                processing_result["escalations"].append({
                    "type": "critical_alert",
                    "timestamp": datetime.utcnow().isoformat(),
                    "description": "Critical security event detected"
                })
            
            # Remove from active events
            self._active_security_events.discard(event_id)
            
            return processing_result
            
        except Exception as e:
            logger.error(f"Error processing security event: {e}")
            return {
                "event_id": event_id if 'event_id' in locals() else "unknown",
                "processed": False,
                "error": str(e),
                "actions_taken": [],
                "alerts_created": [],
                "escalations": []
            }
    
    async def get_security_metrics(
        self,
        hours: int = 24
    ) -> SecurityMetrics:
        """
        Get comprehensive security metrics.
        
        Args:
            hours: Number of hours to analyze
            
        Returns:
            Security metrics
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            # Aggregate metrics from all components
            metrics = SecurityMetrics(
                timestamp=datetime.utcnow(),
                total_violations=0,
                violations_by_type={},
                violations_by_severity={},
                active_credentials=0,
                expired_credentials=0,
                active_permissions=0,
                security_audits_completed=0,
                average_security_score=0.0,
                system_health_score=1.0,
                active_alerts=0,
                rate_limit_violations=0,
                ip_violations=0
            )
            
            # Get IP violations
            ip_violations = await self.ip_access_control.get_ip_violations(hours=hours)
            metrics.ip_violations = len(ip_violations)
            
            # Get rate limit violations
            rate_limit_violations = await self.rate_limiter.get_rate_limit_violations(hours=hours)
            metrics.rate_limit_violations = len(rate_limit_violations)
            
            # Get credential metrics
            credentials_needing_rotation = await self.credential_rotation.get_credentials_needing_rotation(days_ahead=30)
            metrics.expired_credentials = len([c for c in credentials_needing_rotation if c["days_until_expiry"] <= 0])
            
            # Get permission metrics
            # This would require integration with access control manager
            # For now, we'll use placeholder values
            metrics.active_permissions = 0  # Placeholder
            
            # Calculate system health score
            total_violations = metrics.ip_violations + metrics.rate_limit_violations
            if total_violations > 0:
                metrics.system_health_score = max(0.0, 1.0 - (total_violations / 100.0))
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error getting security metrics: {e}")
            return SecurityMetrics(
                timestamp=datetime.utcnow(),
                system_health_score=0.0
            )
    
    async def _process_security_violation(
        self,
        event_data: Dict[str, Any],
        source_agent_id: str
    ) -> Dict[str, Any]:
        """Process a security violation event"""
        try:
            actions = []
            alerts = []
            
            violation_type = event_data.get("violation_type")
            severity = event_data.get("severity", SecurityLevel.MEDIUM)
            
            # Create security alert
            alert = SecurityAlert(
                title=f"Security Violation: {violation_type}",
                description=event_data.get("description", "Security violation detected"),
                severity=severity,
                alert_type="security_violation",
                source_id=source_agent_id or "unknown",
                source_type="agent",
                details=event_data
            )
            alerts.append(alert)
            
            # Take action based on violation type
            if violation_type == SecurityViolationType.IP_VIOLATION:
                # Block IP address
                ip_address = event_data.get("ip_address")
                if ip_address:
                    block_result = await self.ip_access_control.block_ip_address(
                        ip_address=ip_address,
                        reason=f"Security violation: {violation_type}",
                        blocked_by="system",
                        duration_hours=24
                    )
                    actions.append({"type": "ip_block", "result": block_result})
            
            elif violation_type == SecurityViolationType.PERMISSION_VIOLATION:
                # Revoke permissions
                if source_agent_id:
                    revoke_result = await self.permission_revocation.revoke_permissions(
                        agent_id=source_agent_id,
                        revocation_reason=f"Security violation: {violation_type}",
                        revoked_by="system"
                    )
                    actions.append({"type": "permission_revocation", "result": revoke_result})
            
            elif violation_type == SecurityViolationType.RATE_LIMIT_VIOLATION:
                # Apply rate limiting
                target_identifier = event_data.get("target_identifier")
                if target_identifier:
                    throttle_result = await self.rate_limiter.throttle_request(
                        target_type="agent",
                        target_identifier=target_identifier,
                        rate_limit_type="requests_per_minute"
                    )
                    actions.append({"type": "rate_limit_throttle", "result": throttle_result})
            
            return {
                "actions": actions,
                "alerts": alerts
            }
            
        except Exception as e:
            logger.error(f"Error processing security violation: {e}")
            return {"actions": [], "alerts": []}
    
    async def _process_credential_expiration(
        self,
        event_data: Dict[str, Any],
        source_agent_id: str
    ) -> Dict[str, Any]:
        """Process a credential expiration event"""
        try:
            actions = []
            alerts = []
            
            credential_id = event_data.get("credential_id")
            credential_name = event_data.get("credential_name")
            days_until_expiry = event_data.get("days_until_expiry", 0)
            
            # Create alert
            alert = SecurityAlert(
                title=f"Credential Expiration: {credential_name}",
                description=f"Credential expires in {days_until_expiry} days",
                severity=AlertSeverity.WARNING if days_until_expiry > 0 else AlertSeverity.CRITICAL,
                alert_type="credential_expiration",
                source_id=credential_id,
                source_type="credential",
                details=event_data
            )
            alerts.append(alert)
            
            # Auto-rotate if critical
            if days_until_expiry <= 0:
                # This would trigger automatic rotation
                actions.append({"type": "credential_rotation", "status": "triggered"})
            
            return {
                "actions": actions,
                "alerts": alerts
            }
            
        except Exception as e:
            logger.error(f"Error processing credential expiration: {e}")
            return {"actions": [], "alerts": []}
    
    async def _process_permission_violation(
        self,
        event_data: Dict[str, Any],
        source_agent_id: str
    ) -> Dict[str, Any]:
        """Process a permission violation event"""
        try:
            actions = []
            alerts = []
            
            # Create alert
            alert = SecurityAlert(
                title=f"Permission Violation: {source_agent_id}",
                description="Permission violation detected",
                severity=AlertSeverity.WARNING,
                alert_type="permission_violation",
                source_id=source_agent_id,
                source_type="agent",
                details=event_data
            )
            alerts.append(alert)
            
            # Revoke permissions
            if source_agent_id:
                revoke_result = await self.permission_revocation.revoke_permissions(
                    agent_id=source_agent_id,
                    revocation_reason="Permission violation",
                    revoked_by="system"
                )
                actions.append({"type": "permission_revocation", "result": revoke_result})
            
            return {
                "actions": actions,
                "alerts": alerts
            }
            
        except Exception as e:
            logger.error(f"Error processing permission violation: {e}")
            return {"actions": [], "alerts": []}
    
    async def _process_rate_limit_violation(
        self,
        event_data: Dict[str, Any],
        source_agent_id: str
    ) -> Dict[str, Any]:
        """Process a rate limit violation event"""
        try:
            actions = []
            alerts = []
            
            target_identifier = event_data.get("target_identifier")
            violation_count = event_data.get("violation_count", 1)
            
            # Create alert
            alert = SecurityAlert(
                title=f"Rate Limit Violation: {target_identifier}",
                description=f"Rate limit exceeded: {violation_count} violations",
                severity=AlertSeverity.WARNING,
                alert_type="rate_limit_violation",
                source_id=target_identifier,
                source_type="agent",
                details=event_data
            )
            alerts.append(alert)
            
            # Apply throttling
            if target_identifier:
                throttle_result = await self.rate_limiter.throttle_request(
                    target_type="agent",
                    target_identifier=target_identifier,
                    rate_limit_type="requests_per_minute"
                )
                actions.append({"type": "rate_limit_throttle", "result": throttle_result})
            
            return {
                "actions": actions,
                "alerts": alerts
            }
            
        except Exception as e:
            logger.error(f"Error processing rate limit violation: {e}")
            return {"actions": [], "alerts": []}
    
    async def _process_ip_violation(
        self,
        event_data: Dict[str, Any],
        source_agent_id: str
    ) -> Dict[str, Any]:
        """Process an IP violation event"""
        try:
            actions = []
            alerts = []
            
            ip_address = event_data.get("ip_address")
            violation_type = event_data.get("violation_type")
            
            # Create alert
            alert = SecurityAlert(
                title=f"IP Violation: {ip_address}",
                description=f"IP violation detected: {violation_type}",
                severity=AlertSeverity.WARNING,
                alert_type="ip_violation",
                source_id=ip_address,
                source_type="ip",
                details=event_data
            )
            alerts.append(alert)
            
            # Block IP address
            if ip_address:
                block_result = await self.ip_access_control.block_ip_address(
                    ip_address=ip_address,
                    reason=f"IP violation: {violation_type}",
                    blocked_by="system",
                    duration_hours=24
                )
                actions.append({"type": "ip_block", "result": block_result})
            
            return {
                "actions": actions,
                "alerts": alerts
            }
            
        except Exception as e:
            logger.error(f"Error processing IP violation: {e}")
            return {"actions": [], "alerts": []}
    
    async def _process_generic_event(
        self,
        event_type: str,
        event_data: Dict[str, Any],
        source_agent_id: str
    ) -> Dict[str, Any]:
        """Process a generic security event"""
        try:
            actions = []
            alerts = []
            
            # Create generic alert
            alert = SecurityAlert(
                title=f"Security Event: {event_type}",
                description=f"Security event detected: {event_type}",
                severity=AlertSeverity.INFO,
                alert_type=event_type,
                source_id=source_agent_id or "unknown",
                source_type="system",
                details=event_data
            )
            alerts.append(alert)
            
            return {
                "actions": actions,
                "alerts": alerts
            }
            
        except Exception as e:
            logger.error(f"Error processing generic event: {e}")
            return {"actions": [], "alerts": []}
    
    async def _security_monitor(self):
        """Monitor security components and coordinate responses"""
        while True:
            try:
                await asyncio.sleep(30)  # Run every 30 seconds
                
                # Monitor system health
                metrics = await self.get_security_metrics(hours=1)
                
                # Check for critical conditions
                if metrics.system_health_score < 0.5:
                    await self.process_security_event(
                        event_type="system_health_degraded",
                        event_data={
                            "health_score": metrics.system_health_score,
                            "total_violations": metrics.total_violations
                        }
                    )
                
            except Exception as e:
                logger.error(f"Error in security monitor: {e}")
    
    async def _metrics_aggregator(self):
        """Aggregate security metrics periodically"""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                # Store metrics
                metrics = await self.get_security_metrics(hours=1)
                self._security_metrics[datetime.utcnow().isoformat()] = metrics
                
                # Clean up old metrics (keep last 24 hours)
                cutoff_time = datetime.utcnow() - timedelta(hours=24)
                self._security_metrics = {
                    k: v for k, v in self._security_metrics.items()
                    if datetime.fromisoformat(k) > cutoff_time
                }
                
            except Exception as e:
                logger.error(f"Error in metrics aggregator: {e}")
    
    async def _event_processor(self):
        """Process security events in background"""
        while True:
            try:
                await asyncio.sleep(10)  # Run every 10 seconds
                
                # Process any pending events
                # This would integrate with an event queue system
                
            except Exception as e:
                logger.error(f"Error in event processor: {e}")


# Global instance
security_orchestrator = SecurityOrchestrator() 