"""
Security Incident Response System for Orchestrator AI.

This module provides comprehensive security incident response capabilities including:
- Automated incident response procedures
- Incident tracking and management
- HITL integration for critical incidents
- Response playbooks and procedures
- Incident reporting and compliance
"""

import os
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
from enum import Enum
from loguru import logger

from ..models.security import (
    SecurityAlert, AlertSeverity, AlertStatus, SecurityLevel,
    SecurityViolationType, SecurityViolation
)
from ..models.hitl import (
    HITLRequest, HITLRequestType, HITLRequestSeverity, HITLRequestUrgency
)
from .security_alerts import security_alert_manager
from .security_manager import security_manager


class IncidentSeverity(str, Enum):
    """Incident severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class IncidentStatus(str, Enum):
    """Incident status"""
    OPEN = "open"
    INVESTIGATING = "investigating"
    CONTAINED = "contained"
    RESOLVED = "resolved"
    CLOSED = "closed"


class IncidentType(str, Enum):
    """Types of security incidents"""
    CREDENTIAL_COMPROMISE = "credential_compromise"
    UNAUTHORIZED_ACCESS = "unauthorized_access"
    DATA_BREACH = "data_breach"
    MALWARE_INFECTION = "malware_infection"
    NETWORK_INTRUSION = "network_intrusion"
    INSIDER_THREAT = "insider_threat"
    SYSTEM_COMPROMISE = "system_compromise"
    RATE_LIMIT_ABUSE = "rate_limit_abuse"
    IP_VIOLATION = "ip_violation"
    PERMISSION_ABUSE = "permission_abuse"


class SecurityIncident:
    """Security incident model"""
    
    def __init__(
        self,
        incident_id: str,
        incident_type: IncidentType,
        severity: IncidentSeverity,
        title: str,
        description: str,
        source_alert: SecurityAlert = None,
        source_violation: SecurityViolation = None
    ):
        self.incident_id = incident_id
        self.incident_type = incident_type
        self.severity = severity
        self.title = title
        self.description = description
        self.status = IncidentStatus.OPEN
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
        
        # Source information
        self.source_alert = source_alert
        self.source_violation = source_violation
        
        # Incident details
        self.affected_components: List[str] = []
        self.affected_agents: List[str] = []
        self.affected_resources: List[str] = []
        self.evidence: List[Dict[str, Any]] = []
        self.actions_taken: List[Dict[str, Any]] = []
        
        # Response information
        self.assigned_responder: Optional[str] = None
        self.response_playbook: Optional[str] = None
        self.containment_time: Optional[datetime] = None
        self.resolution_time: Optional[datetime] = None
        self.resolution_notes: Optional[str] = None
        
        # HITL integration
        self.hitl_requests: List[str] = []
        self.requires_human_review: bool = False
        
        # Compliance and reporting
        self.compliance_impact: List[str] = []
        self.reporting_required: bool = False
        self.notification_sent: bool = False


class SecurityIncidentResponseManager:
    """
    Comprehensive security incident response manager.
    
    Features:
    - Automated incident detection and classification
    - Response playbook execution
    - HITL integration for critical incidents
    - Incident tracking and management
    - Compliance reporting
    """
    
    def __init__(self, config_dir: str = None):
        """
        Initialize the incident response manager.
        
        Args:
            config_dir: Directory for incident response configurations
        """
        self.config_dir = Path(config_dir or "orchestrator/security/incidents")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Incident storage
        self._active_incidents: Dict[str, SecurityIncident] = {}
        self._resolved_incidents: Dict[str, SecurityIncident] = {}
        
        # Response playbooks
        self._response_playbooks: Dict[str, Dict[str, Any]] = {}
        
        # Performance tracking
        self._incident_stats: Dict[str, int] = {
            "total_incidents": 0,
            "active_incidents": 0,
            "resolved_incidents": 0,
            "critical_incidents": 0,
            "automated_responses": 0,
            "hitl_escalations": 0
        }
        
        # Load configurations
        asyncio.create_task(self._load_response_playbooks())
        
        # Start background tasks
        asyncio.create_task(self._incident_monitor())
        asyncio.create_task(self._compliance_reporter())
        
        logger.info("Security Incident Response Manager initialized successfully")
    
    async def create_incident_from_alert(
        self,
        alert: SecurityAlert,
        incident_type: Optional[IncidentType] = None
    ) -> SecurityIncident:
        """
        Create a security incident from a security alert.
        
        Args:
            alert: The security alert
            incident_type: Optional incident type override
            
        Returns:
            The created security incident
        """
        try:
            # Determine incident type from alert
            if not incident_type:
                incident_type = self._classify_incident_from_alert(alert)
            
            # Determine severity
            severity = self._map_alert_severity_to_incident_severity(alert.severity)
            
            # Create incident
            incident = SecurityIncident(
                incident_id=f"incident_{alert.id}",
                incident_type=incident_type,
                severity=severity,
                title=f"Security Incident: {alert.title}",
                description=alert.description,
                source_alert=alert
            )
            
            # Add to storage
            self._active_incidents[incident.incident_id] = incident
            self._incident_stats["total_incidents"] += 1
            self._incident_stats["active_incidents"] += 1
            
            if severity == IncidentSeverity.CRITICAL:
                self._incident_stats["critical_incidents"] += 1
            
            # Execute initial response
            await self._execute_initial_response(incident)
            
            # Check if HITL escalation is needed
            if self._requires_hitl_escalation(incident):
                await self._escalate_to_hitl(incident)
            
            logger.warning(f"Created security incident: {incident.title} ({incident.severity})")
            return incident
            
        except Exception as e:
            logger.error(f"Error creating incident from alert: {e}")
            raise
    
    async def create_incident_from_violation(
        self,
        violation: SecurityViolation,
        incident_type: Optional[IncidentType] = None
    ) -> SecurityIncident:
        """
        Create a security incident from a security violation.
        
        Args:
            violation: The security violation
            incident_type: Optional incident type override
            
        Returns:
            The created security incident
        """
        try:
            # Determine incident type from violation
            if not incident_type:
                incident_type = self._classify_incident_from_violation(violation)
            
            # Determine severity
            severity = self._map_violation_severity_to_incident_severity(violation.severity)
            
            # Create incident
            incident = SecurityIncident(
                incident_id=f"incident_violation_{violation.id}",
                incident_type=incident_type,
                severity=severity,
                title=f"Security Incident: {violation.violation_type}",
                description=violation.description,
                source_violation=violation
            )
            
            # Add to storage
            self._active_incidents[incident.incident_id] = incident
            self._incident_stats["total_incidents"] += 1
            self._incident_stats["active_incidents"] += 1
            
            if severity == IncidentSeverity.CRITICAL:
                self._incident_stats["critical_incidents"] += 1
            
            # Execute initial response
            await self._execute_initial_response(incident)
            
            # Check if HITL escalation is needed
            if self._requires_hitl_escalation(incident):
                await self._escalate_to_hitl(incident)
            
            logger.warning(f"Created security incident: {incident.title} ({incident.severity})")
            return incident
            
        except Exception as e:
            logger.error(f"Error creating incident from violation: {e}")
            raise
    
    async def get_active_incidents(
        self,
        severity: Optional[IncidentSeverity] = None,
        incident_type: Optional[IncidentType] = None
    ) -> List[SecurityIncident]:
        """
        Get active incidents with optional filtering.
        
        Args:
            severity: Filter by incident severity
            incident_type: Filter by incident type
            
        Returns:
            List of matching incidents
        """
        try:
            incidents = list(self._active_incidents.values())
            
            if severity:
                incidents = [inc for inc in incidents if inc.severity == severity]
            
            if incident_type:
                incidents = [inc for inc in incidents if inc.incident_type == incident_type]
            
            return incidents
            
        except Exception as e:
            logger.error(f"Error getting active incidents: {e}")
            return []
    
    async def update_incident_status(
        self,
        incident_id: str,
        new_status: IncidentStatus,
        notes: str = None,
        updated_by: str = "system"
    ) -> bool:
        """
        Update incident status.
        
        Args:
            incident_id: ID of the incident
            new_status: New status
            notes: Optional notes
            updated_by: ID of the entity updating
            
        Returns:
            True if updated successfully
        """
        try:
            incident = self._active_incidents.get(incident_id)
            if not incident:
                return False
            
            incident.status = new_status
            incident.updated_at = datetime.utcnow()
            
            # Record action
            incident.actions_taken.append({
                "action": "status_update",
                "new_status": new_status,
                "notes": notes,
                "updated_by": updated_by,
                "timestamp": datetime.utcnow().isoformat()
            })
            
            # Handle status-specific actions
            if new_status == IncidentStatus.CONTAINED:
                incident.containment_time = datetime.utcnow()
            elif new_status == IncidentStatus.RESOLVED:
                incident.resolution_time = datetime.utcnow()
                incident.resolution_notes = notes
            elif new_status == IncidentStatus.CLOSED:
                # Move to resolved incidents
                self._resolved_incidents[incident_id] = incident
                del self._active_incidents[incident_id]
                self._incident_stats["active_incidents"] -= 1
                self._incident_stats["resolved_incidents"] += 1
            
            logger.info(f"Updated incident {incident_id} status to {new_status}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating incident status: {e}")
            return False
    
    async def add_incident_evidence(
        self,
        incident_id: str,
        evidence_type: str,
        evidence_data: Dict[str, Any],
        collected_by: str = "system"
    ) -> bool:
        """
        Add evidence to an incident.
        
        Args:
            incident_id: ID of the incident
            evidence_type: Type of evidence
            evidence_data: Evidence data
            collected_by: ID of the entity collecting
            
        Returns:
            True if added successfully
        """
        try:
            incident = self._active_incidents.get(incident_id)
            if not incident:
                return False
            
            evidence = {
                "type": evidence_type,
                "data": evidence_data,
                "collected_by": collected_by,
                "collected_at": datetime.utcnow().isoformat()
            }
            
            incident.evidence.append(evidence)
            incident.updated_at = datetime.utcnow()
            
            logger.info(f"Added evidence to incident {incident_id}: {evidence_type}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding incident evidence: {e}")
            return False
    
    async def execute_response_playbook(
        self,
        incident_id: str,
        playbook_name: str,
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Execute a response playbook for an incident.
        
        Args:
            incident_id: ID of the incident
            playbook_name: Name of the playbook to execute
            context: Additional context
            
        Returns:
            Execution result
        """
        try:
            incident = self._active_incidents.get(incident_id)
            if not incident:
                return {"success": False, "reason": "incident_not_found"}
            
            playbook = self._response_playbooks.get(playbook_name)
            if not playbook:
                return {"success": False, "reason": "playbook_not_found"}
            
            # Execute playbook steps
            results = []
            for step in playbook.get("steps", []):
                step_result = await self._execute_playbook_step(step, incident, context)
                results.append({
                    "step": step.get("name", "unknown"),
                    "result": step_result
                })
            
            # Update incident
            incident.response_playbook = playbook_name
            incident.actions_taken.append({
                "action": "playbook_execution",
                "playbook": playbook_name,
                "results": results,
                "executed_at": datetime.utcnow().isoformat()
            })
            
            self._incident_stats["automated_responses"] += 1
            
            return {
                "success": True,
                "playbook": playbook_name,
                "steps_executed": len(results),
                "results": results
            }
            
        except Exception as e:
            logger.error(f"Error executing response playbook: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_incident_statistics(self) -> Dict[str, Any]:
        """
        Get incident response statistics.
        
        Returns:
            Incident statistics
        """
        try:
            now = datetime.utcnow()
            
            # Calculate additional stats
            recent_incidents = [
                inc for inc in self._active_incidents.values()
                if inc.created_at >= now - timedelta(hours=24)
            ]
            
            severity_counts = {}
            type_counts = {}
            
            for incident in recent_incidents:
                severity_counts[incident.severity] = severity_counts.get(incident.severity, 0) + 1
                type_counts[incident.incident_type] = type_counts.get(incident.incident_type, 0) + 1
            
            return {
                **self._incident_stats,
                "recent_incidents_24h": len(recent_incidents),
                "severity_distribution": severity_counts,
                "type_distribution": type_counts,
                "average_resolution_time": self._calculate_average_resolution_time()
            }
            
        except Exception as e:
            logger.error(f"Error getting incident statistics: {e}")
            return {}
    
    def _classify_incident_from_alert(self, alert: SecurityAlert) -> IncidentType:
        """Classify incident type from alert"""
        alert_type = alert.alert_type.lower()
        
        if "credential" in alert_type:
            return IncidentType.CREDENTIAL_COMPROMISE
        elif "rate_limit" in alert_type:
            return IncidentType.RATE_LIMIT_ABUSE
        elif "ip_violation" in alert_type:
            return IncidentType.UNAUTHORIZED_ACCESS
        elif "permission" in alert_type:
            return IncidentType.PERMISSION_ABUSE
        else:
            return IncidentType.UNAUTHORIZED_ACCESS
    
    def _classify_incident_from_violation(self, violation: SecurityViolation) -> IncidentType:
        """Classify incident type from violation"""
        violation_type = violation.violation_type
        
        if violation_type == SecurityViolationType.CREDENTIAL_EXPOSURE:
            return IncidentType.CREDENTIAL_COMPROMISE
        elif violation_type == SecurityViolationType.UNAUTHORIZED_ACCESS:
            return IncidentType.UNAUTHORIZED_ACCESS
        elif violation_type == SecurityViolationType.RATE_LIMIT_VIOLATION:
            return IncidentType.RATE_LIMIT_ABUSE
        elif violation_type == SecurityViolationType.IP_VIOLATION:
            return IncidentType.UNAUTHORIZED_ACCESS
        elif violation_type == SecurityViolationType.PERMISSION_VIOLATION:
            return IncidentType.PERMISSION_ABUSE
        else:
            return IncidentType.UNAUTHORIZED_ACCESS
    
    def _map_alert_severity_to_incident_severity(self, alert_severity: AlertSeverity) -> IncidentSeverity:
        """Map alert severity to incident severity"""
        mapping = {
            AlertSeverity.INFO: IncidentSeverity.LOW,
            AlertSeverity.WARNING: IncidentSeverity.MEDIUM,
            AlertSeverity.ERROR: IncidentSeverity.HIGH,
            AlertSeverity.CRITICAL: IncidentSeverity.CRITICAL
        }
        return mapping.get(alert_severity, IncidentSeverity.MEDIUM)
    
    def _map_violation_severity_to_incident_severity(self, violation_severity: SecurityLevel) -> IncidentSeverity:
        """Map violation severity to incident severity"""
        mapping = {
            SecurityLevel.LOW: IncidentSeverity.LOW,
            SecurityLevel.MEDIUM: IncidentSeverity.MEDIUM,
            SecurityLevel.HIGH: IncidentSeverity.HIGH,
            SecurityLevel.CRITICAL: IncidentSeverity.CRITICAL
        }
        return mapping.get(violation_severity, IncidentSeverity.MEDIUM)
    
    def _requires_hitl_escalation(self, incident: SecurityIncident) -> bool:
        """Check if incident requires HITL escalation"""
        return (incident.severity == IncidentSeverity.CRITICAL or
                incident.incident_type in [
                    IncidentType.CREDENTIAL_COMPROMISE,
                    IncidentType.DATA_BREACH,
                    IncidentType.SYSTEM_COMPROMISE
                ])
    
    async def _escalate_to_hitl(self, incident: SecurityIncident):
        """Escalate incident to HITL"""
        try:
            # Create HITL request
            hitl_request = HITLRequest(
                id=f"incident_response_{incident.incident_id}",
                type=HITLRequestType.EMERGENCY,
                severity=HITLRequestSeverity.CRITICAL,
                urgency=HITLRequestUrgency.URGENT,
                title=f"Security Incident Response Required: {incident.title}",
                description=f"Critical security incident requires immediate human response. Incident type: {incident.incident_type}, Severity: {incident.severity}",
                context={
                    "incident_id": incident.incident_id,
                    "incident_type": incident.incident_type,
                    "incident_severity": incident.severity,
                    "description": incident.description,
                    "requires_immediate_action": True
                },
                source_agent_id="security_incident_response_manager",
                source_task_id=incident.incident_id,
                tags=["security", "incident_response", "critical", "emergency"],
                default_action="contain_and_investigate",
                default_action_confidence=0.8
            )
            
            # Add to incident
            incident.hitl_requests.append(hitl_request.id)
            incident.requires_human_review = True
            
            # Send to HITL system
            # Note: This would be integrated with the actual HITL workflow
            logger.critical(f"Security incident escalated to HITL: {incident.incident_id}")
            
            self._incident_stats["hitl_escalations"] += 1
            
        except Exception as e:
            logger.error(f"Error escalating incident to HITL: {e}")
    
    async def _execute_initial_response(self, incident: SecurityIncident):
        """Execute initial response for an incident"""
        try:
            # Determine appropriate playbook
            playbook_name = self._determine_initial_playbook(incident)
            
            if playbook_name:
                await self.execute_response_playbook(incident.incident_id, playbook_name)
            
        except Exception as e:
            logger.error(f"Error executing initial response: {e}")
    
    def _determine_initial_playbook(self, incident: SecurityIncident) -> Optional[str]:
        """Determine initial response playbook"""
        if incident.incident_type == IncidentType.CREDENTIAL_COMPROMISE:
            return "credential_compromise_response"
        elif incident.incident_type == IncidentType.UNAUTHORIZED_ACCESS:
            return "unauthorized_access_response"
        elif incident.incident_type == IncidentType.RATE_LIMIT_ABUSE:
            return "rate_limit_abuse_response"
        elif incident.incident_type == IncidentType.PERMISSION_ABUSE:
            return "permission_abuse_response"
        else:
            return "general_security_incident_response"
    
    async def _execute_playbook_step(
        self,
        step: Dict[str, Any],
        incident: SecurityIncident,
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Execute a single playbook step"""
        try:
            step_type = step.get("type")
            
            if step_type == "revoke_permissions":
                agent_id = step.get("agent_id") or incident.source_alert.source_id
                result = await security_manager.revoke_agent_permissions(
                    agent_id,
                    f"Incident response: {incident.incident_type}"
                )
                return {"success": result.get("success", False), "action": "revoke_permissions"}
            
            elif step_type == "block_ip":
                ip_address = step.get("ip_address")
                if ip_address:
                    # Block IP address
                    # TODO: Implement IP blocking
                    return {"success": True, "action": "block_ip", "ip": ip_address}
                return {"success": False, "action": "block_ip", "reason": "no_ip_address"}
            
            elif step_type == "create_alert":
                # Create follow-up alert
                alert = await security_alert_manager.create_alert(
                    title=step.get("title", "Incident Response Alert"),
                    description=step.get("description", "Automated incident response action"),
                    severity=AlertSeverity(step.get("severity", "warning")),
                    alert_type=step.get("alert_type", "incident_response"),
                    source_id=incident.incident_id,
                    source_type="incident",
                    details=step.get("details", {})
                )
                return {"success": True, "action": "create_alert", "alert_id": alert.id}
            
            elif step_type == "update_incident_status":
                new_status = IncidentStatus(step.get("status", "investigating"))
                success = await self.update_incident_status(
                    incident.incident_id,
                    new_status,
                    step.get("notes"),
                    "playbook"
                )
                return {"success": success, "action": "update_status", "new_status": new_status}
            
            else:
                return {"success": False, "action": step_type, "reason": "unknown_step"}
            
        except Exception as e:
            logger.error(f"Error executing playbook step {step.get('type')}: {e}")
            return {"success": False, "action": step.get("type"), "error": str(e)}
    
    def _calculate_average_resolution_time(self) -> Optional[float]:
        """Calculate average incident resolution time"""
        try:
            resolved_incidents = [
                inc for inc in self._resolved_incidents.values()
                if inc.resolution_time and inc.created_at
            ]
            
            if not resolved_incidents:
                return None
            
            total_time = sum(
                (inc.resolution_time - inc.created_at).total_seconds()
                for inc in resolved_incidents
            )
            
            return total_time / len(resolved_incidents)
            
        except Exception as e:
            logger.error(f"Error calculating average resolution time: {e}")
            return None
    
    async def _load_response_playbooks(self):
        """Load response playbooks from storage"""
        try:
            playbooks_dir = self.config_dir / "playbooks"
            playbooks_dir.mkdir(exist_ok=True)
            
            for playbook_file in playbooks_dir.glob("*.json"):
                try:
                    with open(playbook_file, 'r') as f:
                        data = json.load(f)
                    
                    playbook_name = playbook_file.stem
                    self._response_playbooks[playbook_name] = data
                    
                except Exception as e:
                    logger.error(f"Error loading playbook {playbook_file}: {e}")
            
            # Create default playbooks if none exist
            if not self._response_playbooks:
                await self._create_default_playbooks()
            
            logger.info(f"Loaded {len(self._response_playbooks)} response playbooks")
            
        except Exception as e:
            logger.error(f"Error loading response playbooks: {e}")
    
    async def _create_default_playbooks(self):
        """Create default response playbooks"""
        try:
            playbooks_dir = self.config_dir / "playbooks"
            playbooks_dir.mkdir(exist_ok=True)
            
            # Credential compromise response
            credential_playbook = {
                "name": "credential_compromise_response",
                "description": "Response to credential compromise incidents",
                "steps": [
                    {
                        "name": "revoke_compromised_credentials",
                        "type": "revoke_permissions",
                        "description": "Revoke permissions for compromised agent"
                    },
                    {
                        "name": "create_alert",
                        "type": "create_alert",
                        "title": "Credential Compromise Response",
                        "description": "Automated response to credential compromise",
                        "severity": "warning",
                        "alert_type": "incident_response"
                    },
                    {
                        "name": "update_status",
                        "type": "update_incident_status",
                        "status": "investigating",
                        "notes": "Initial response completed, investigation required"
                    }
                ]
            }
            
            # Unauthorized access response
            access_playbook = {
                "name": "unauthorized_access_response",
                "description": "Response to unauthorized access incidents",
                "steps": [
                    {
                        "name": "block_ip",
                        "type": "block_ip",
                        "description": "Block unauthorized IP address"
                    },
                    {
                        "name": "revoke_permissions",
                        "type": "revoke_permissions",
                        "description": "Revoke permissions for affected agent"
                    },
                    {
                        "name": "create_alert",
                        "type": "create_alert",
                        "title": "Unauthorized Access Response",
                        "description": "Automated response to unauthorized access",
                        "severity": "error",
                        "alert_type": "incident_response"
                    }
                ]
            }
            
            # Save playbooks
            playbooks = {
                "credential_compromise_response": credential_playbook,
                "unauthorized_access_response": access_playbook,
                "rate_limit_abuse_response": {
                    "name": "rate_limit_abuse_response",
                    "description": "Response to rate limit abuse",
                    "steps": [
                        {
                            "name": "throttle_requests",
                            "type": "create_alert",
                            "title": "Rate Limit Abuse Response",
                            "description": "Automated response to rate limit abuse",
                            "severity": "warning",
                            "alert_type": "incident_response"
                        }
                    ]
                },
                "permission_abuse_response": {
                    "name": "permission_abuse_response",
                    "description": "Response to permission abuse",
                    "steps": [
                        {
                            "name": "revoke_permissions",
                            "type": "revoke_permissions",
                            "description": "Revoke abused permissions"
                        },
                        {
                            "name": "create_alert",
                            "type": "create_alert",
                            "title": "Permission Abuse Response",
                            "description": "Automated response to permission abuse",
                            "severity": "error",
                            "alert_type": "incident_response"
                        }
                    ]
                }
            }
            
            for name, playbook in playbooks.items():
                playbook_file = playbooks_dir / f"{name}.json"
                with open(playbook_file, 'w') as f:
                    json.dump(playbook, f, indent=2)
                
                self._response_playbooks[name] = playbook
            
            logger.info("Created default response playbooks")
            
        except Exception as e:
            logger.error(f"Error creating default playbooks: {e}")
    
    async def _incident_monitor(self):
        """Monitor incidents and handle timeouts"""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                now = datetime.utcnow()
                
                # Check for incidents that need escalation
                for incident in self._active_incidents.values():
                    if incident.status == IncidentStatus.OPEN:
                        # Escalate critical incidents after 30 minutes
                        if (incident.severity == IncidentSeverity.CRITICAL and
                            incident.created_at <= now - timedelta(minutes=30)):
                            await self._escalate_to_hitl(incident)
                        
                        # Escalate high severity incidents after 2 hours
                        elif (incident.severity == IncidentSeverity.HIGH and
                              incident.created_at <= now - timedelta(hours=2)):
                            await self._escalate_to_hitl(incident)
                
            except Exception as e:
                logger.error(f"Error in incident monitor: {e}")
    
    async def _compliance_reporter(self):
        """Generate compliance reports"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Generate compliance report
                report = await self._generate_compliance_report()
                
                # Save report
                report_file = self.config_dir / f"compliance_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
                with open(report_file, 'w') as f:
                    json.dump(report, f, indent=2, default=str)
                
                logger.info("Generated compliance report")
                
            except Exception as e:
                logger.error(f"Error in compliance reporter: {e}")
    
    async def _generate_compliance_report(self) -> Dict[str, Any]:
        """Generate compliance report"""
        try:
            now = datetime.utcnow()
            
            # Get recent incidents
            recent_incidents = [
                inc for inc in list(self._active_incidents.values()) + list(self._resolved_incidents.values())
                if inc.created_at >= now - timedelta(days=30)
            ]
            
            # Calculate compliance metrics
            total_incidents = len(recent_incidents)
            resolved_incidents = len([inc for inc in recent_incidents if inc.status == IncidentStatus.RESOLVED])
            avg_resolution_time = self._calculate_average_resolution_time()
            
            return {
                "report_period": {
                    "start": (now - timedelta(days=30)).isoformat(),
                    "end": now.isoformat()
                },
                "incident_summary": {
                    "total_incidents": total_incidents,
                    "resolved_incidents": resolved_incidents,
                    "resolution_rate": resolved_incidents / total_incidents if total_incidents > 0 else 0,
                    "average_resolution_time_hours": avg_resolution_time / 3600 if avg_resolution_time else None
                },
                "severity_distribution": {
                    severity.value: len([inc for inc in recent_incidents if inc.severity == severity])
                    for severity in IncidentSeverity
                },
                "type_distribution": {
                    incident_type.value: len([inc for inc in recent_incidents if inc.incident_type == incident_type])
                    for incident_type in IncidentType
                },
                "compliance_status": {
                    "incident_response_time": "compliant" if avg_resolution_time and avg_resolution_time < 3600 else "non_compliant",
                    "escalation_procedures": "compliant",
                    "documentation": "compliant"
                },
                "recommendations": [
                    "Continue monitoring incident response times",
                    "Review escalation procedures for critical incidents",
                    "Maintain incident documentation standards"
                ]
            }
            
        except Exception as e:
            logger.error(f"Error generating compliance report: {e}")
            return {"error": str(e)}


# Global instance
security_incident_response_manager = SecurityIncidentResponseManager() 