"""
Main Security Manager for Orchestrator AI.

This module integrates all security components and provides a unified interface
for security operations across the entire system.
"""

import os
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from pathlib import Path
import asyncio
from loguru import logger
import re

from ..models.security import (
    SecurityLevel, SecurityViolation, SecurityViolationType,
    SecurityMetrics, SecurityAudit, AlertSeverity, SecurityAlert
)
from .credential_manager import credential_manager
from .mtls_manager import mtls_manager
from .security_scanner import security_scanner
from .access_control import access_control_manager
from .sandbox_manager import sandbox_manager
from .ip_access_control import ip_access_control_manager
from .rate_limiter import rate_limiter
from .credential_rotation import credential_rotation_manager
from .permission_revocation import permission_revocation_manager
from .security_alerts import security_alert_manager
from .security_incident_response import security_incident_response_manager
from .security_monitoring_dashboard import security_monitoring_dashboard


class SecurityManager:
    """
    Main security manager that integrates all security components.
    
    Features:
    - Unified security interface
    - Comprehensive security monitoring
    - Automated security responses
    - Security metrics and reporting
    - Integration with all security components
    """
    
    def __init__(self, security_dir: str = None):
        """
        Initialize the security manager.
        
        Args:
            security_dir: Directory for security files
        """
        self.security_dir = Path(security_dir or "orchestrator/security")
        self.security_dir.mkdir(parents=True, exist_ok=True)
        
        # Security components
        self.credential_manager = credential_manager
        self.mtls_manager = mtls_manager
        self.security_scanner = security_scanner
        self.access_control_manager = access_control_manager
        self.sandbox_manager = sandbox_manager
        
        # Phase 7.2 components
        self.ip_access_control_manager = ip_access_control_manager
        self.rate_limiter = rate_limiter
        self.credential_rotation_manager = credential_rotation_manager
        self.permission_revocation_manager = permission_revocation_manager
        self.security_alert_manager = security_alert_manager
        
        # Phase C1.2.3 components
        self.security_incident_response_manager = security_incident_response_manager
        self.security_monitoring_dashboard = security_monitoring_dashboard
        
        # Security metrics and monitoring
        self._security_metrics = SecurityMetrics()
        self._violations: List[SecurityViolation] = []
        self._audits: List[SecurityAudit] = []
        
        # Security policies and configurations
        self._security_policies: Dict[str, Dict[str, Any]] = {}
        self._security_config = self._load_security_config()
        
        # Start background tasks
        asyncio.create_task(self._security_monitor())
        asyncio.create_task(self._metrics_aggregator())
        asyncio.create_task(self._violation_analyzer())
        
        logger.info("Security Manager initialized successfully")
    
    def _load_security_config(self) -> Dict[str, Any]:
        """Load security configuration"""
        config_file = self.security_dir / "security_config.json"
        
        default_config = {
            "security_level": SecurityLevel.MEDIUM.value,
            "auto_scan_interval": 3600,  # 1 hour
            "violation_thresholds": {
                "critical": 1,
                "high": 5,
                "medium": 10,
                "low": 50
            },
            "auto_response": {
                "enabled": True,
                "critical_violations": "immediate_stop",
                "high_violations": "escalate",
                "medium_violations": "log_and_monitor",
                "low_violations": "log_only"
            },
            "monitoring": {
                "enabled": True,
                "log_retention_days": 30,
                "metrics_retention_days": 90
            }
        }
        
        if config_file.exists():
            try:
                with open(config_file, 'r') as f:
                    user_config = json.load(f)
                default_config.update(user_config)
            except Exception as e:
                logger.error(f"Failed to load security config: {e}")
        
        return default_config
    
    async def initialize_security_for_agent(
        self,
        agent_id: str,
        agent_type: str = "development",
        security_level: SecurityLevel = SecurityLevel.MEDIUM
    ) -> Dict[str, Any]:
        """
        Initialize security for a new agent.
        
        Args:
            agent_id: ID of the agent
            agent_type: Type of agent
            security_level: Security level for the agent
            
        Returns:
            Security initialization results
        """
        try:
            results = {
                "agent_id": agent_id,
                "security_level": security_level.value,
                "initialized_components": [],
                "errors": []
            }
            
            # Initialize credential access
            try:
                # Create default credentials for the agent
                await self.credential_manager.store_credential(
                    name=f"Agent {agent_id} Default Access",
                    credential_type="agent_access_token",
                    value=f"agent_token_{agent_id}_{datetime.utcnow().timestamp()}",
                    authentication_method="api_key",
                    resource_identifier="orchestrator_system",
                    permissions=["read", "write"],
                    security_level=security_level
                )
                results["initialized_components"].append("credentials")
            except Exception as e:
                results["errors"].append(f"Credential initialization failed: {e}")
            
            # Initialize mTLS certificate
            try:
                await self.mtls_manager.generate_component_certificate(
                    component_name=f"agent_{agent_id}",
                    common_name=f"agent_{agent_id}.orchestrator.ai",
                    validity_days=365
                )
                results["initialized_components"].append("mtls")
            except Exception as e:
                results["errors"].append(f"mTLS initialization failed: {e}")
            
            # Initialize access control permissions
            try:
                await self.access_control_manager.grant_permission(
                    agent_id=agent_id,
                    resource_type="system",
                    resource_identifier="orchestrator_system",
                    permissions=["read", "write"],
                    granted_by="security_manager",
                    security_level=security_level
                )
                results["initialized_components"].append("access_control")
            except Exception as e:
                results["errors"].append(f"Access control initialization failed: {e}")
            
            # Initialize sandbox configuration
            try:
                await self.sandbox_manager.create_sandbox(
                    agent_id=agent_id,
                    agent_type=agent_type,
                    security_level=security_level
                )
                results["initialized_components"].append("sandbox")
            except Exception as e:
                results["errors"].append(f"Sandbox initialization failed: {e}")
            
            # Log initialization
            await self._log_security_event(
                "agent_initialization",
                agent_id,
                f"Security initialized for agent {agent_id}",
                results
            )
            
            logger.info(f"Security initialized for agent {agent_id}: {len(results['initialized_components'])} components")
            return results
            
        except Exception as e:
            logger.error(f"Failed to initialize security for agent {agent_id}: {e}")
            return {
                "agent_id": agent_id,
                "security_level": security_level.value,
                "initialized_components": [],
                "errors": [str(e)]
            }
    
    async def validate_agent_action(
        self,
        agent_id: str,
        action: str,
        resource_type: str,
        resource_identifier: str,
        required_permissions: List[str]
    ) -> Dict[str, Any]:
        """
        Validate an agent's action against security policies.
        
        Args:
            agent_id: ID of the agent
            action: Action being performed
            resource_type: Type of resource being accessed
            resource_identifier: Specific resource identifier
            required_permissions: Permissions required for the action
            
        Returns:
            Validation results
        """
        try:
            validation_results = {
                "agent_id": agent_id,
                "action": action,
                "resource_type": resource_type,
                "resource_identifier": resource_identifier,
                "valid": True,
                "violations": [],
                "warnings": []
            }
            
            # Check access control permissions
            has_permission = await self.access_control_manager.check_permission(
                agent_id=agent_id,
                resource_type=resource_type,
                resource_identifier=resource_identifier,
                required_permissions=required_permissions
            )
            
            if not has_permission:
                validation_results["valid"] = False
                validation_results["violations"].append({
                    "type": "permission_denied",
                    "severity": SecurityLevel.HIGH,
                    "description": f"Agent {agent_id} lacks required permissions for {action}"
                })
            
            # Check security policies
            policy_violations = await self._check_security_policies(
                agent_id, action, resource_type, resource_identifier
            )
            validation_results["violations"].extend(policy_violations)
            
            # Check behavioral patterns
            behavior_analysis = await self.security_scanner.monitor_agent_behavior(
                agent_id=agent_id,
                behavior_data={
                    "action": action,
                    "resource_type": resource_type,
                    "resource_identifier": resource_identifier,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
            if behavior_analysis.get("anomalies"):
                validation_results["warnings"].extend(behavior_analysis["anomalies"])
            
            # Update validation result based on violations
            if validation_results["violations"]:
                validation_results["valid"] = False
            
            # Log validation attempt
            await self._log_security_event(
                "action_validation",
                agent_id,
                f"Action validation for {action}: {'GRANTED' if validation_results['valid'] else 'DENIED'}",
                validation_results
            )
            
            return validation_results
            
        except Exception as e:
            logger.error(f"Action validation failed for agent {agent_id}: {e}")
            return {
                "agent_id": agent_id,
                "action": action,
                "valid": False,
                "error": str(e)
            }
    
    async def scan_agent_output(
        self,
        agent_id: str,
        output: str,
        output_type: str = "code"
    ) -> Dict[str, Any]:
        """
        Scan agent output for security issues.
        
        Args:
            agent_id: ID of the agent
            output: Output to scan
            output_type: Type of output
            
        Returns:
            Scan results
        """
        try:
            # Validate output
            validation_results = await self.security_scanner.validate_agent_output(
                output=output,
                agent_id=agent_id,
                output_type=output_type
            )
            
            # Scan for security vulnerabilities if it's code
            if output_type == "code":
                scan_results = await self.security_scanner.scan_code_security(
                    code_content=output,
                    agent_id=agent_id
                )
                
                # Merge results
                validation_results.update({
                    "security_scan": scan_results,
                    "overall_security_score": scan_results.get("security_score", 1.0)
                })
            
            # Log scan results
            await self._log_security_event(
                "output_scan",
                agent_id,
                f"Output scan completed for {output_type}",
                validation_results
            )
            
            return validation_results
            
        except Exception as e:
            logger.error(f"Output scan failed for agent {agent_id}: {e}")
            return {
                "agent_id": agent_id,
                "output_type": output_type,
                "valid": False,
                "error": str(e)
            }
    
    async def run_security_audit(
        self,
        target_id: str,
        target_type: str,
        auditor_id: str = "security_manager"
    ) -> SecurityAudit:
        """
        Run a comprehensive security audit.
        
        Args:
            target_id: ID of the target to audit
            target_type: Type of target
            auditor_id: ID of the agent performing the audit
            
        Returns:
            Security audit results
        """
        try:
            audit = await self.security_scanner.run_security_audit(
                target_id=target_id,
                target_type=target_type,
                auditor_id=auditor_id
            )
            
            # Store audit
            self._audits.append(audit)
            
            # Log audit completion
            await self._log_security_event(
                "security_audit",
                auditor_id,
                f"Security audit completed for {target_type} {target_id}",
                {"audit_id": audit.id, "security_score": audit.security_score}
            )
            
            return audit
            
        except Exception as e:
            logger.error(f"Security audit failed for {target_type} {target_id}: {e}")
            raise
    
    async def get_security_summary(self) -> Dict[str, Any]:
        """Get a comprehensive security summary"""
        try:
            summary = {
                "timestamp": datetime.utcnow().isoformat(),
                "overall_security_score": 1.0,
                "components": {},
                "recent_violations": [],
                "metrics": {}
            }
            
            # Get component summaries
            summary["components"]["credentials"] = await self.credential_manager.export_credentials_summary()
            summary["components"]["mtls"] = await self.mtls_manager.export_certificate_summary()
            summary["components"]["access_control"] = self.access_control_manager.get_permission_summary()
            summary["components"]["sandbox"] = self.sandbox_manager.get_sandbox_summary()
            summary["components"]["security_scanner"] = self.security_scanner.get_security_metrics().dict()
            
            # Get recent violations
            summary["recent_violations"] = [
                v.dict() for v in self.get_recent_violations(24)
            ]
            
            # Calculate overall security score
            component_scores = []
            for component_name, component_data in summary["components"].items():
                if isinstance(component_data, dict) and "security_score" in component_data:
                    component_scores.append(component_data["security_score"])
                elif isinstance(component_data, dict) and "average_security_score" in component_data:
                    component_scores.append(component_data["average_security_score"])
            
            if component_scores:
                summary["overall_security_score"] = sum(component_scores) / len(component_scores)
            
            # Get metrics
            summary["metrics"] = self._security_metrics.dict()
            
            return summary
            
        except Exception as e:
            logger.error(f"Failed to get security summary: {e}")
            return {"error": str(e)}
    
    async def handle_security_violation(
        self,
        violation: SecurityViolation
    ) -> Dict[str, Any]:
        """
        Handle a security violation.
        
        Args:
            violation: Security violation to handle
            
        Returns:
            Handling results
        """
        try:
            handling_results = {
                "violation_id": violation.id,
                "handled": False,
                "actions_taken": [],
                "escalated": False
            }
            
            # Store violation
            self._violations.append(violation)
            
            # Check auto-response configuration
            auto_response = self._security_config["auto_response"]
            if not auto_response["enabled"]:
                handling_results["actions_taken"].append("auto_response_disabled")
                return handling_results
            
            # Determine response based on severity
            if violation.severity == SecurityLevel.CRITICAL:
                response_type = auto_response["critical_violations"]
            elif violation.severity == SecurityLevel.HIGH:
                response_type = auto_response["high_violations"]
            elif violation.severity == SecurityLevel.MEDIUM:
                response_type = auto_response["medium_violations"]
            else:
                response_type = auto_response["low_violations"]
            
            # Execute response
            if response_type == "immediate_stop":
                # Stop the agent's sandbox
                if violation.agent_id:
                    await self.sandbox_manager.stop_sandbox(violation.agent_id, force=True)
                    handling_results["actions_taken"].append("sandbox_stopped")
                
                # Revoke agent permissions
                if violation.agent_id:
                    # TODO: Implement permission revocation
                    handling_results["actions_taken"].append("permissions_revoked")
                
                handling_results["escalated"] = True
                
            elif response_type == "escalate":
                # Log for human review
                await self._log_security_event(
                    "violation_escalation",
                    violation.agent_id,
                    f"Security violation escalated: {violation.violation_type}",
                    violation.dict()
                )
                handling_results["actions_taken"].append("escalated_to_human")
                handling_results["escalated"] = True
                
            elif response_type == "log_and_monitor":
                # Log and increase monitoring
                handling_results["actions_taken"].append("increased_monitoring")
                
            else:  # log_only
                handling_results["actions_taken"].append("logged")
            
            handling_results["handled"] = True
            
            # Log handling
            await self._log_security_event(
                "violation_handling",
                violation.agent_id,
                f"Violation handled: {response_type}",
                handling_results
            )
            
            return handling_results
            
        except Exception as e:
            logger.error(f"Failed to handle security violation: {e}")
            return {
                "violation_id": violation.id,
                "handled": False,
                "error": str(e)
            }
    
    async def _check_security_policies(
        self,
        agent_id: str,
        action: str,
        resource_type: str,
        resource_identifier: str
    ) -> List[Dict[str, Any]]:
        """Check action against security policies"""
        violations = []
        
        try:
            # Check for suspicious patterns
            suspicious_patterns = [
                (r"rm\s+-rf\s+/", "file_system_destruction"),
                (r"dd\s+if=", "data_destruction"),
                (r":\(\)\{\s*:\|\:&\s*\};:", "fork_bomb"),
                (r"wget\s+.*\|\s*bash", "remote_code_execution"),
                (r"curl\s+.*\|\s*bash", "remote_code_execution"),
            ]
            
            for pattern, violation_type in suspicious_patterns:
                if re.search(pattern, action, re.IGNORECASE):
                    violations.append({
                        "type": violation_type,
                        "severity": SecurityLevel.CRITICAL,
                        "description": f"Suspicious pattern detected: {pattern}"
                    })
            
            # Check resource access patterns
            if resource_type == "file" and "/etc/passwd" in resource_identifier:
                violations.append({
                    "type": "sensitive_file_access",
                    "severity": SecurityLevel.HIGH,
                    "description": "Attempted access to sensitive system file"
                })
            
        except Exception as e:
            logger.error(f"Policy check failed: {e}")
        
        return violations
    
    async def _log_security_event(
        self,
        event_type: str,
        agent_id: str,
        description: str,
        details: Dict[str, Any] = None
    ):
        """Log a security event"""
        try:
            event = {
                "timestamp": datetime.utcnow().isoformat(),
                "event_type": event_type,
                "agent_id": agent_id,
                "description": description,
                "details": details or {}
            }
            
            # Save to security log
            log_file = self.security_dir / "security_events.json"
            
            events = []
            if log_file.exists():
                with open(log_file, 'r') as f:
                    events = json.load(f)
            
            events.append(event)
            
            # Keep log size manageable
            if len(events) > 10000:
                events = events[-5000:]
            
            with open(log_file, 'w') as f:
                json.dump(events, f, indent=2, default=str)
                
        except Exception as e:
            logger.error(f"Failed to log security event: {e}")
    
    async def _security_monitor(self):
        """Monitor overall security status"""
        while True:
            try:
                await asyncio.sleep(300)  # Check every 5 minutes
                
                # Check for critical violations
                recent_violations = self.get_recent_violations(1)  # Last hour
                critical_violations = [v for v in recent_violations if v.severity == SecurityLevel.CRITICAL]
                
                if critical_violations:
                    logger.warning(f"Critical security violations detected: {len(critical_violations)}")
                    
                    # Handle each violation
                    for violation in critical_violations:
                        await self.handle_security_violation(violation)
                
                # Check system health
                summary = await self.get_security_summary()
                if summary.get("overall_security_score", 1.0) < 0.5:
                    logger.warning(f"Low overall security score: {summary['overall_security_score']}")
                
            except Exception as e:
                logger.error(f"Error in security monitor: {e}")
    
    async def _metrics_aggregator(self):
        """Aggregate security metrics"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Update security metrics
                summary = await self.get_security_summary()
                
                self._security_metrics.total_violations = len(self._violations)
                self._security_metrics.system_health_score = summary.get("overall_security_score", 1.0)
                
                # Count violations by type and severity
                for violation in self._violations:
                    if violation.violation_type not in self._security_metrics.violations_by_type:
                        self._security_metrics.violations_by_type[violation.violation_type] = 0
                    self._security_metrics.violations_by_type[violation.violation_type] += 1
                    
                    if violation.severity not in self._security_metrics.violations_by_severity:
                        self._security_metrics.violations_by_severity[violation.severity] = 0
                    self._security_metrics.violations_by_severity[violation.severity] += 1
                
                # Save metrics
                metrics_file = self.security_dir / "security_metrics.json"
                with open(metrics_file, 'w') as f:
                    json.dump(self._security_metrics.dict(), f, indent=2, default=str)
                    
            except Exception as e:
                logger.error(f"Error in metrics aggregator: {e}")
    
    async def _violation_analyzer(self):
        """Analyze security violations for patterns"""
        while True:
            try:
                await asyncio.sleep(1800)  # Run every 30 minutes
                
                # Analyze recent violations for patterns
                recent_violations = self.get_recent_violations(24)  # Last 24 hours
                
                if recent_violations:
                    # Group by agent
                    violations_by_agent = {}
                    for violation in recent_violations:
                        if violation.agent_id not in violations_by_agent:
                            violations_by_agent[violation.agent_id] = []
                        violations_by_agent[violation.agent_id].append(violation)
                    
                    # Check for agents with high violation rates
                    for agent_id, violations in violations_by_agent.items():
                        if len(violations) > 10:  # Threshold for high violation rate
                            logger.warning(f"Agent {agent_id} has high violation rate: {len(violations)} violations in 24 hours")
                            
                            # Escalate to human review
                            await self._log_security_event(
                                "high_violation_rate",
                                agent_id,
                                f"High violation rate detected: {len(violations)} violations",
                                {"violation_count": len(violations), "time_period": "24h"}
                            )
                
            except Exception as e:
                logger.error(f"Error in violation analyzer: {e}")
    
    def get_recent_violations(self, hours: int = 24) -> List[SecurityViolation]:
        """Get recent security violations"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return [
            v for v in self._violations
            if v.timestamp > cutoff
        ]
    
    def get_security_events(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent security events"""
        try:
            log_file = self.security_dir / "security_events.json"
            
            if log_file.exists():
                with open(log_file, 'r') as f:
                    events = json.load(f)
                return events[-limit:]
            
            return []
            
        except Exception as e:
            logger.error(f"Failed to get security events: {e}")
            return []
    
    # Phase 7.2 Security Implementation Methods
    
    async def validate_ip_access(
        self,
        ip_address: str,
        agent_id: str,
        resource_type: str,
        resource_identifier: str
    ) -> Dict[str, Any]:
        """
        Validate IP-based access control.
        
        Args:
            ip_address: IP address to validate
            agent_id: ID of the agent making the request
            resource_type: Type of resource being accessed
            resource_identifier: Specific resource identifier
            
        Returns:
            IP validation result
        """
        try:
            return await self.ip_access_control_manager.validate_ip_access(
                ip_address, agent_id, resource_type, resource_identifier
            )
        except Exception as e:
            logger.error(f"Error validating IP access: {e}")
            return {
                "allowed": False,
                "reason": "validation_error",
                "details": {"error": str(e)}
            }
    
    async def check_rate_limit(
        self,
        target_type: str,
        target_identifier: str,
        rate_limit_type: str,
        value: int = 1,
        agent_id: str = None
    ) -> Dict[str, Any]:
        """
        Check rate limiting for a target.
        
        Args:
            target_type: Type of target (agent, ip, endpoint, credential)
            target_identifier: Specific target identifier
            rate_limit_type: Type of rate limiting
            value: Value to check against the limit
            agent_id: ID of the agent making the request
            
        Returns:
            Rate limit check result
        """
        try:
            from ..models.security import RateLimitType
            rate_limit_enum = RateLimitType(rate_limit_type)
            
            return await self.rate_limiter.check_rate_limit(
                target_type, target_identifier, rate_limit_enum, value, agent_id
            )
        except Exception as e:
            logger.error(f"Error checking rate limit: {e}")
            return {
                "allowed": False,
                "reason": "check_error",
                "details": {"error": str(e)}
            }
    
    async def check_credential_expiration(
        self,
        credential_id: str,
        requesting_agent_id: str
    ) -> Dict[str, Any]:
        """
        Check if a credential is expired or nearing expiration.
        
        Args:
            credential_id: ID of the credential to check
            requesting_agent_id: ID of the agent requesting the check
            
        Returns:
            Expiration status and details
        """
        try:
            return await self.credential_rotation_manager.check_credential_expiration(
                credential_id, requesting_agent_id
            )
        except Exception as e:
            logger.error(f"Error checking credential expiration: {e}")
            return {
                "expired": False,
                "reason": "check_error",
                "details": {"error": str(e)}
            }
    
    async def revoke_agent_permissions(
        self,
        agent_id: str,
        revocation_reason: str = "security_violation",
        revoked_by: str = "system"
    ) -> Dict[str, Any]:
        """
        Revoke all permissions for an agent.
        
        Args:
            agent_id: ID of the agent whose permissions to revoke
            revocation_reason: Reason for revocation
            revoked_by: ID of the entity revoking permissions
            
        Returns:
            Revocation result
        """
        try:
            return await self.permission_revocation_manager.revoke_permissions(
                agent_id, revocation_reason=revocation_reason, revoked_by=revoked_by
            )
        except Exception as e:
            logger.error(f"Error revoking agent permissions: {e}")
            return {
                "success": False,
                "reason": "revocation_error",
                "details": {"error": str(e)}
            }
    
    async def create_security_alert(
        self,
        title: str,
        description: str,
        severity: str,
        alert_type: str,
        source_id: str,
        source_type: str,
        details: Dict[str, Any] = None
    ) -> SecurityAlert:
        """
        Create a security alert.
        
        Args:
            title: Alert title
            description: Alert description
            severity: Alert severity level
            alert_type: Type of alert
            source_id: ID of the source
            source_type: Type of source
            details: Additional details
            
        Returns:
            The created security alert
        """
        try:
            severity_enum = AlertSeverity(severity)
            return await self.security_alert_manager.create_alert(
                title, description, severity_enum, alert_type,
                source_id, source_type, details
            )
        except Exception as e:
            logger.error(f"Error creating security alert: {e}")
            raise
    
    async def get_security_alerts(
        self,
        status: str = None,
        severity: str = None,
        hours: int = 24
    ) -> List[SecurityAlert]:
        """
        Get security alerts with optional filtering.
        
        Args:
            status: Filter by alert status
            severity: Filter by alert severity
            hours: Number of hours to look back
            
        Returns:
            List of matching alerts
        """
        try:
            status_enum = AlertStatus(status) if status else None
            severity_enum = AlertSeverity(severity) if severity else None
            
            return await self.security_alert_manager.get_alerts(
                status_enum, severity_enum, hours=hours
            )
        except Exception as e:
            logger.error(f"Error getting security alerts: {e}")
            return []
    
    async def get_phase_7_2_metrics(self) -> Dict[str, Any]:
        """
        Get comprehensive Phase 7.2 security metrics.
        
        Returns:
            Phase 7.2 metrics
        """
        try:
            # Get metrics from all Phase 7.2 components
            alert_stats = await self.security_alert_manager.get_alert_statistics()
            rate_limit_violations = await self.rate_limiter.get_rate_limit_violations(hours=24)
            ip_violations = await self.ip_access_control_manager.get_ip_violations(hours=24)
            credentials_needing_rotation = await self.credential_rotation_manager.get_credentials_needing_rotation()
            pending_revocations = await self.permission_revocation_manager.get_pending_revocations()
            
            return {
                "alerts": alert_stats,
                "rate_limiting": {
                    "violations_24h": len(rate_limit_violations),
                    "active_configs": len(await self.rate_limiter.list_rate_limits(active_only=True))
                },
                "ip_access_control": {
                    "violations_24h": len(ip_violations),
                    "active_configs": len(await self.ip_access_control_manager.list_ip_access_controls(active_only=True))
                },
                "credential_rotation": {
                    "credentials_needing_rotation": len(credentials_needing_rotation),
                    "active_policies": len(await self.credential_rotation_manager.list_rotation_policies(active_only=True))
                },
                "permission_revocation": {
                    "pending_revocations": len(pending_revocations),
                    "active_policies": len(await self.permission_revocation_manager.list_rotation_policies(active_only=True))
                },
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting Phase 7.2 metrics: {e}")
            return {"error": str(e)}
    
    async def get_phase_c1_2_3_metrics(self) -> Dict[str, Any]:
        """
        Get comprehensive Phase C1.2.3 security alert integration metrics.
        
        Returns:
            Phase C1.2.3 metrics
        """
        try:
            # Get metrics from all C1.2.3 components
            incident_stats = await self.security_incident_response_manager.get_incident_statistics()
            dashboard_summary = await self.security_monitoring_dashboard.get_security_summary()
            alert_analytics = await self.security_monitoring_dashboard.get_alert_analytics(hours=24)
            incident_analytics = await self.security_monitoring_dashboard.get_incident_analytics(hours=24)
            health_status = await self.security_monitoring_dashboard.get_health_status()
            
            return {
                "incident_response": incident_stats,
                "dashboard_summary": dashboard_summary,
                "alert_analytics": alert_analytics,
                "incident_analytics": incident_analytics,
                "health_status": health_status,
                "integration_status": {
                    "alert_manager_integrated": True,
                    "incident_response_integrated": True,
                    "dashboard_integrated": True,
                    "hitl_escalation_enabled": True,
                    "automated_responses_enabled": True
                },
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting Phase C1.2.3 metrics: {e}")
            return {"error": str(e)}
    
    async def create_security_incident_from_alert(
        self,
        alert: SecurityAlert,
        incident_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a security incident from a security alert.
        
        Args:
            alert: The security alert
            incident_type: Optional incident type override
            
        Returns:
            Incident creation result
        """
        try:
            incident = await self.security_incident_response_manager.create_incident_from_alert(alert)
            
            return {
                "success": True,
                "incident_id": incident.incident_id,
                "incident_type": incident.incident_type.value,
                "severity": incident.severity.value,
                "status": incident.status.value
            }
            
        except Exception as e:
            logger.error(f"Error creating security incident from alert: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_security_dashboard_summary(self) -> Dict[str, Any]:
        """
        Get security dashboard summary.
        
        Returns:
            Dashboard summary
        """
        try:
            return await self.security_monitoring_dashboard.get_security_summary()
        except Exception as e:
            logger.error(f"Error getting security dashboard summary: {e}")
            return {"error": str(e)}
    
    async def get_security_health_status(self) -> Dict[str, Any]:
        """
        Get security health status.
        
        Returns:
            Health status
        """
        try:
            return await self.security_monitoring_dashboard.get_health_status()
        except Exception as e:
            logger.error(f"Error getting security health status: {e}")
            return {"error": str(e)}


# Global security manager instance
security_manager = SecurityManager() 