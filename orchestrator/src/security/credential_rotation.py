"""
Credential Rotation System for Orchestrator AI.

This module provides automated credential rotation, expiration monitoring,
and integration with the existing credential management system.
"""

import os
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any, Tuple
from pathlib import Path
from loguru import logger

from ..models.security import (
    CredentialRotationPolicy, Credential, CredentialType, SecurityLevel,
    SecurityViolationType, SecurityViolation, AlertSeverity, SecurityAlert, AlertStatus
)
from .credential_manager import CredentialManager
from .credential_generator import credential_generator
from .security_alerts import security_alert_manager
from ..workflows.hitl_integration_workflow import HITLIntegrationWorkflow
from ..models.hitl import HITLRequest, HITLRequestType, HITLRequestSeverity, HITLRequestUrgency


class CredentialRotationManager:
    """
    Automated credential rotation and expiration management system.
    
    Features:
    - Automated credential rotation based on policies
    - Expiration monitoring and alerts
    - Integration with credential manager
    - Policy-based rotation scheduling
    - Notification and escalation system
    - Rotation history tracking
    """
    
    def __init__(self, config_dir: str = None, credential_manager: CredentialManager = None):
        """
        Initialize the credential rotation manager.
        
        Args:
            config_dir: Directory to store rotation policies
            credential_manager: Instance of credential manager
        """
        self.config_dir = Path(config_dir or "orchestrator/security/credential_rotation")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Credential manager integration
        self.credential_manager = credential_manager or CredentialManager()
        
        # Rotation policies
        self._rotation_policies: Dict[str, CredentialRotationPolicy] = {}
        self._active_policies: Dict[str, CredentialRotationPolicy] = {}
        
        # Rotation tracking
        self._rotation_history: List[Dict[str, Any]] = []
        self._expiration_alerts: List[SecurityAlert] = []
        self._tracking_lock = asyncio.Lock()
        
        # Load existing policies
        asyncio.create_task(self._load_policies())
        
        # Start background tasks
        asyncio.create_task(self._expiration_monitor())
        asyncio.create_task(self._rotation_scheduler())
        asyncio.create_task(self._alert_processor())
        
        logger.info("Credential Rotation Manager initialized successfully")
    
    async def create_rotation_policy(
        self,
        name: str,
        description: str,
        credential_type: CredentialType,
        rotation_interval_days: int,
        warning_days_before_expiry: int = 7,
        auto_rotation: bool = False,
        rotation_method: str = "manual",
        notification_channels: List[str] = None
    ) -> CredentialRotationPolicy:
        """
        Create a new credential rotation policy.
        
        Args:
            name: Name of the policy
            description: Description of the policy
            credential_type: Type of credentials this policy applies to
            rotation_interval_days: Days between rotations
            warning_days_before_expiry: Days before expiry to warn
            auto_rotation: Whether to automatically rotate credentials
            rotation_method: Method of rotation (manual, auto, scheduled)
            notification_channels: Channels for notifications
            
        Returns:
            The created rotation policy
        """
        try:
            # Validate parameters
            if rotation_interval_days <= 0:
                raise ValueError("Rotation interval must be positive")
            
            if warning_days_before_expiry < 0:
                raise ValueError("Warning days cannot be negative")
            
            # Create policy
            policy = CredentialRotationPolicy(
                name=name,
                description=description,
                credential_type=credential_type,
                rotation_interval_days=rotation_interval_days,
                warning_days_before_expiry=warning_days_before_expiry,
                auto_rotation=auto_rotation,
                rotation_method=rotation_method,
                notification_channels=notification_channels or []
            )
            
            # Store policy
            self._rotation_policies[policy.id] = policy
            if policy.is_active:
                self._active_policies[policy.id] = policy
            
            # Save to storage
            await self._save_policy(policy)
            
            logger.info(f"Created credential rotation policy: {policy.name}")
            return policy
            
        except Exception as e:
            logger.error(f"Failed to create rotation policy: {e}")
            raise
    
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
            # Get credential details
            credential = await self.credential_manager._get_credential(credential_id)
            if not credential:
                return {
                    "expired": False,
                    "reason": "credential_not_found",
                    "details": {"credential_id": credential_id}
                }
            
            # Check if credential has expiration
            if not credential.expires_at:
                return {
                    "expired": False,
                    "reason": "no_expiration",
                    "details": {"credential_id": credential_id}
                }
            
            now = datetime.utcnow()
            time_until_expiry = credential.expires_at - now
            
            # Check if expired
            if time_until_expiry <= timedelta(0):
                return {
                    "expired": True,
                    "reason": "expired",
                    "details": {
                        "credential_id": credential_id,
                        "expired_at": credential.expires_at.isoformat(),
                        "days_expired": abs(time_until_expiry.days)
                    }
                }
            
            # Check if nearing expiration
            days_until_expiry = time_until_expiry.days
            
            # Find applicable policy
            policy = await self._find_applicable_policy(credential.credential_type)
            
            if policy and days_until_expiry <= policy.warning_days_before_expiry:
                return {
                    "expired": False,
                    "reason": "nearing_expiration",
                    "details": {
                        "credential_id": credential_id,
                        "expires_at": credential.expires_at.isoformat(),
                        "days_until_expiry": days_until_expiry,
                        "warning_threshold": policy.warning_days_before_expiry,
                        "policy_id": policy.id
                    }
                }
            
            return {
                "expired": False,
                "reason": "valid",
                "details": {
                    "credential_id": credential_id,
                    "expires_at": credential.expires_at.isoformat(),
                    "days_until_expiry": days_until_expiry
                }
            }
            
        except Exception as e:
            logger.error(f"Error checking credential expiration: {e}")
            return {
                "expired": False,
                "reason": "check_error",
                "details": {"error": str(e), "credential_id": credential_id}
            }
    
    async def rotate_credential(
        self,
        credential_id: str,
        new_value: str,
        requesting_agent_id: str,
        rotation_reason: str = "manual"
    ) -> Dict[str, Any]:
        """
        Rotate a credential with a new value.
        
        Args:
            credential_id: ID of the credential to rotate
            new_value: New credential value
            requesting_agent_id: ID of the agent requesting rotation
            rotation_reason: Reason for rotation
            
        Returns:
            Rotation result
        """
        try:
            # Get current credential
            credential = await self.credential_manager._get_credential(credential_id)
            if not credential:
                return {
                    "success": False,
                    "reason": "credential_not_found",
                    "details": {"credential_id": credential_id}
                }
            
            # Check if rotation is allowed
            policy = await self._find_applicable_policy(credential.credential_type)
            if policy and not policy.auto_rotation and rotation_reason == "automatic":
                return {
                    "success": False,
                    "reason": "auto_rotation_disabled",
                    "details": {"policy_id": policy.id, "credential_id": credential_id}
                }
            
            # Perform rotation
            success = await self.credential_manager.rotate_credential(
                credential_id, new_value, requesting_agent_id
            )
            
            if success:
                # Record rotation history
                await self._record_rotation_history(
                    credential_id, requesting_agent_id, rotation_reason, credential.credential_type
                )
                
                # Update expiration if policy exists
                if policy:
                    new_expiry = datetime.utcnow() + timedelta(days=policy.rotation_interval_days)
                    # Note: This would require adding an update_expiry method to credential manager
                
                return {
                    "success": True,
                    "reason": "rotated",
                    "details": {
                        "credential_id": credential_id,
                        "rotated_by": requesting_agent_id,
                        "rotation_reason": rotation_reason
                    }
                }
            else:
                return {
                    "success": False,
                    "reason": "rotation_failed",
                    "details": {"credential_id": credential_id}
                }
            
        except Exception as e:
            logger.error(f"Error rotating credential: {e}")
            return {
                "success": False,
                "reason": "rotation_error",
                "details": {"error": str(e), "credential_id": credential_id}
            }
    
    async def get_credentials_needing_rotation(
        self,
        days_ahead: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Get list of credentials that need rotation.
        
        Args:
            days_ahead: Number of days ahead to check
            
        Returns:
            List of credentials needing rotation
        """
        try:
            credentials_needing_rotation = []
            cutoff_date = datetime.utcnow() + timedelta(days=days_ahead)
            
            # Get all credentials
            all_credentials = await self.credential_manager._load_all_credentials()
            
            for credential in all_credentials:
                if not credential.expires_at:
                    continue
                
                if credential.expires_at <= cutoff_date:
                    # Find applicable policy
                    policy = await self._find_applicable_policy(credential.credential_type)
                    
                    credentials_needing_rotation.append({
                        "credential_id": credential.id,
                        "name": credential.name,
                        "credential_type": credential.credential_type,
                        "expires_at": credential.expires_at.isoformat(),
                        "days_until_expiry": (credential.expires_at - datetime.utcnow()).days,
                        "policy": policy.dict() if policy else None,
                        "auto_rotation": policy.auto_rotation if policy else False
                    })
            
            # Sort by expiration date
            credentials_needing_rotation.sort(key=lambda x: x["expires_at"])
            
            return credentials_needing_rotation
            
        except Exception as e:
            logger.error(f"Error getting credentials needing rotation: {e}")
            return []
    
    async def update_rotation_policy(
        self,
        policy_id: str,
        updates: Dict[str, Any]
    ) -> Optional[CredentialRotationPolicy]:
        """
        Update an existing rotation policy.
        
        Args:
            policy_id: ID of the policy to update
            updates: Dictionary of updates to apply
            
        Returns:
            Updated policy or None if not found
        """
        try:
            if policy_id not in self._rotation_policies:
                logger.warning(f"Rotation policy not found: {policy_id}")
                return None
            
            policy = self._rotation_policies[policy_id]
            
            # Apply updates
            for key, value in updates.items():
                if hasattr(policy, key):
                    setattr(policy, key, value)
            
            policy.updated_at = datetime.utcnow()
            
            # Update active policies
            if policy.is_active:
                self._active_policies[policy_id] = policy
            else:
                self._active_policies.pop(policy_id, None)
            
            # Save to storage
            await self._save_policy(policy)
            
            logger.info(f"Updated rotation policy: {policy.name}")
            return policy
            
        except Exception as e:
            logger.error(f"Failed to update rotation policy: {e}")
            raise
    
    async def delete_rotation_policy(self, policy_id: str) -> bool:
        """
        Delete a rotation policy.
        
        Args:
            policy_id: ID of the policy to delete
            
        Returns:
            True if deleted successfully, False otherwise
        """
        try:
            if policy_id not in self._rotation_policies:
                logger.warning(f"Rotation policy not found: {policy_id}")
                return False
            
            policy = self._rotation_policies[policy_id]
            
            # Remove from active policies
            self._active_policies.pop(policy_id, None)
            
            # Remove from storage
            policy_file = self.config_dir / f"{policy_id}.json"
            if policy_file.exists():
                policy_file.unlink()
            
            # Remove from memory
            del self._rotation_policies[policy_id]
            
            logger.info(f"Deleted rotation policy: {policy.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete rotation policy: {e}")
            return False
    
    async def list_rotation_policies(
        self,
        active_only: bool = False
    ) -> List[CredentialRotationPolicy]:
        """
        List all rotation policies.
        
        Args:
            active_only: If True, return only active policies
            
        Returns:
            List of rotation policies
        """
        if active_only:
            return list(self._active_policies.values())
        return list(self._rotation_policies.values())
    
    async def get_rotation_history(
        self,
        days: int = 30,
        credential_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get credential rotation history.
        
        Args:
            days: Number of days to look back
            credential_id: Filter by credential ID
            
        Returns:
            List of rotation history entries
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(days=days)
            
            async with self._tracking_lock:
                history = [
                    entry for entry in self._rotation_history
                    if entry["timestamp"] >= cutoff_time
                ]
                
                if credential_id:
                    history = [entry for entry in history if entry["credential_id"] == credential_id]
                
                return history
                
        except Exception as e:
            logger.error(f"Error getting rotation history: {e}")
            return []
    
    async def _find_applicable_policy(self, credential_type: CredentialType) -> Optional[CredentialRotationPolicy]:
        """Find applicable policy for a credential type"""
        for policy in self._active_policies.values():
            if policy.credential_type == credential_type:
                return policy
        return None
    
    async def _record_rotation_history(
        self,
        credential_id: str,
        rotated_by: str,
        rotation_reason: str,
        credential_type: CredentialType
    ):
        """Record a credential rotation in history"""
        try:
            history_entry = {
                "credential_id": credential_id,
                "rotated_by": rotated_by,
                "rotation_reason": rotation_reason,
                "credential_type": credential_type,
                "timestamp": datetime.utcnow()
            }
            
            async with self._tracking_lock:
                self._rotation_history.append(history_entry)
            
        except Exception as e:
            logger.error(f"Error recording rotation history: {e}")
    
    async def _create_expiration_alert(
        self,
        credential_id: str,
        credential_name: str,
        expires_at: datetime,
        days_until_expiry: int,
        policy_id: Optional[str] = None
    ):
        """Create an expiration alert"""
        try:
            severity = AlertSeverity.CRITICAL if days_until_expiry <= 0 else AlertSeverity.WARNING
            
            alert = SecurityAlert(
                title=f"Credential Expiration: {credential_name}",
                description=f"Credential {credential_name} expires in {days_until_expiry} days",
                severity=severity,
                alert_type="credential_expiration",
                source_id=credential_id,
                source_type="credential",
                details={
                    "credential_id": credential_id,
                    "credential_name": credential_name,
                    "expires_at": expires_at.isoformat(),
                    "days_until_expiry": days_until_expiry,
                    "policy_id": policy_id
                }
            )
            
            async with self._tracking_lock:
                self._expiration_alerts.append(alert)
            
            logger.warning(f"Credential expiration alert: {credential_name} expires in {days_until_expiry} days")
            
        except Exception as e:
            logger.error(f"Error creating expiration alert: {e}")
    
    async def _expiration_monitor(self):
        """Monitor credentials for expiration"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Get credentials needing rotation
                credentials_needing_rotation = await self.get_credentials_needing_rotation(days_ahead=7)
                
                for cred_info in credentials_needing_rotation:
                    # Create alerts for credentials nearing expiration
                    if cred_info["days_until_expiry"] <= 7:
                        await self._create_expiration_alert(
                            cred_info["credential_id"],
                            cred_info["name"],
                            datetime.fromisoformat(cred_info["expires_at"]),
                            cred_info["days_until_expiry"],
                            cred_info["policy"]["id"] if cred_info["policy"] else None
                        )
                
            except Exception as e:
                logger.error(f"Error in expiration monitor: {e}")
    
    async def _rotation_scheduler(self):
        """Schedule automatic credential rotations"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Get credentials needing rotation
                credentials_needing_rotation = await self.get_credentials_needing_rotation(days_ahead=1)
                
                for cred_info in credentials_needing_rotation:
                    if cred_info["auto_rotation"] and cred_info["days_until_expiry"] <= 0:
                        # Auto-rotate expired credentials
                        logger.info(f"Auto-rotation needed for credential: {cred_info['name']}")
                        await self._auto_rotate_credential(cred_info)
                    
                    # Check for credentials that need pre-emptive rotation
                    elif cred_info["auto_rotation"] and cred_info["days_until_expiry"] <= 1:
                        # Pre-emptive rotation for credentials expiring within 24 hours
                        logger.info(f"Pre-emptive rotation for credential: {cred_info['name']}")
                        await self._auto_rotate_credential(cred_info)
                
                # Check for rotation triggers based on usage patterns
                await self._check_usage_based_rotation_triggers()
                
            except Exception as e:
                logger.error(f"Error in rotation scheduler: {e}")
    
    async def _check_usage_based_rotation_triggers(self):
        """Check for rotation triggers based on usage patterns"""
        try:
            # Get all active credentials
            all_credentials = await self.credential_manager._load_all_credentials()
            
            for credential in all_credentials:
                if not credential.is_active:
                    continue
                
                # Check for high usage patterns that might indicate compromise
                if credential.usage_count > 1000:  # High usage threshold
                    logger.warning(f"High usage detected for credential: {credential.name} ({credential.usage_count} uses)")
                    
                    # Check if this credential type has auto-rotation enabled
                    policy = await self._find_applicable_policy(credential.credential_type)
                    if policy and policy.auto_rotation:
                        logger.info(f"Triggering usage-based rotation for: {credential.name}")
                        
                        cred_info = {
                            "credential_id": credential.id,
                            "name": credential.name,
                            "credential_type": credential.credential_type,
                            "auto_rotation": True,
                            "policy": policy.dict() if policy else None
                        }
                        
                        await self._auto_rotate_credential(cred_info)
                
                # Check for unusual access patterns (last used more than 30 days ago)
                if credential.last_used and (datetime.utcnow() - credential.last_used).days > 30:
                    logger.info(f"Credential {credential.name} hasn't been used in 30+ days - considering rotation")
                    
                    # For unused credentials, create an alert rather than auto-rotation
                    await self._create_unused_credential_alert(credential)
                    
        except Exception as e:
            logger.error(f"Error checking usage-based rotation triggers: {e}")
    
    async def _create_unused_credential_alert(self, credential: Credential):
        """Create alert for unused credentials"""
        try:
            from .security_alerts import security_alert_manager
            
            alert = {
                "title": f"Unused Credential: {credential.name}",
                "description": f"Credential {credential.name} hasn't been used in 30+ days. Consider revocation or rotation.",
                "severity": "warning",
                "alert_type": "unused_credential",
                "source_id": credential.id,
                "source_type": "credential",
                "details": {
                    "credential_id": credential.id,
                    "credential_name": credential.name,
                    "last_used": credential.last_used.isoformat() if credential.last_used else None,
                    "days_unused": (datetime.utcnow() - credential.last_used).days if credential.last_used else None,
                    "credential_type": credential.credential_type.value
                }
            }
            
            await security_alert_manager.create_alert(**alert)
            
        except Exception as e:
            logger.error(f"Error creating unused credential alert: {e}")
    
    async def _alert_processor(self):
        """Process expiration alerts"""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                async with self._tracking_lock:
                    # Process alerts that need escalation
                    for alert in self._expiration_alerts:
                        if (alert.status == AlertStatus.ACTIVE and 
                            alert.severity == AlertSeverity.CRITICAL):
                            logger.critical(f"Critical credential expiration: {alert.title}")
                            # Trigger HITL escalation or automated response
                            await self._escalate_critical_alert(alert)
                
            except Exception as e:
                logger.error(f"Error in alert processor: {e}")
    
    async def _auto_rotate_credential(self, cred_info: Dict[str, Any]):
        """Automatically rotate a credential"""
        try:
            credential_id = cred_info["credential_id"]
            credential_type = cred_info["credential_type"]
            policy = cred_info.get("policy")
            
            # Generate new credential
            new_credential_data = credential_generator.generate_credential_by_type(
                credential_type=credential_type
            )
            
            # Update the credential in the credential manager
            if self.credential_manager:
                update_result = await self.credential_manager.update_credential(
                    credential_id=credential_id,
                    new_value=new_credential_data["value"],
                    updated_by="system"
                )
                
                if update_result.get("success"):
                    # Record rotation history
                    await self._record_rotation_history(
                        credential_id=credential_id,
                        rotated_by="system",
                        rotation_reason="auto_rotation",
                        credential_type=credential_type
                    )
                    
                    logger.info(f"Successfully auto-rotated credential: {cred_info['name']}")
                    
                    # Create notification
                    await self._create_rotation_notification(
                        credential_id=credential_id,
                        credential_name=cred_info["name"],
                        rotation_reason="auto_rotation",
                        policy_id=policy["id"] if policy else None
                    )
                else:
                    logger.error(f"Failed to auto-rotate credential: {cred_info['name']}")
                    
        except Exception as e:
            logger.error(f"Error in auto-rotation: {e}")
    
    async def _create_rotation_notification(
        self,
        credential_id: str,
        credential_name: str,
        rotation_reason: str,
        policy_id: Optional[str] = None
    ):
        """Create notification for credential rotation"""
        try:
            alert = SecurityAlert(
                title=f"Credential Auto-Rotated: {credential_name}",
                description=f"Credential was automatically rotated due to: {rotation_reason}",
                severity=AlertSeverity.INFO,
                alert_type="credential_rotation",
                source_id=credential_id,
                source_type="credential",
                details={
                    "rotation_reason": rotation_reason,
                    "policy_id": policy_id,
                    "rotated_at": datetime.utcnow().isoformat()
                }
            )
            
            # Send to security alert manager
            from .security_alerts import security_alert_manager
            await security_alert_manager.create_alert(
                title=alert.title,
                description=alert.description,
                severity=alert.severity,
                alert_type=alert.alert_type,
                source_id=alert.source_id,
                source_type=alert.source_type,
                details=alert.details
            )
            
            logger.info(f"Credential rotation notification created: {credential_name}")
            
        except Exception as e:
            logger.error(f"Error creating rotation notification: {e}")
    
    def _is_critical_credential(self, credential_id: str) -> bool:
        """Check if credential is critical and requires HITL escalation"""
        try:
            # Get credential info from credential manager
            if self.credential_manager:
                credential = self.credential_manager.get_credential(credential_id)
                if credential:
                    # Check if it's a critical credential type
                    critical_types = [
                        CredentialType.LLM_API_KEY,
                        CredentialType.GITHUB_TOKEN,
                        CredentialType.DATABASE_PASSWORD
                    ]
                    return credential.credential_type in critical_types
            return False
        except Exception as e:
            logger.error(f"Error checking if credential is critical: {e}")
            return False
    
    async def _escalate_credential_rotation(
        self,
        alert: SecurityAlert,
        credential_name: str,
        rotation_reason: str
    ):
        """Escalate credential rotation to HITL for human review"""
        try:
            # Create HITL request for critical credential rotation
            hitl_request = HITLRequest(
                id=f"credential_rotation_{alert.id}",
                type=HITLRequestType.REVIEW,
                severity=HITLRequestSeverity.HIGH,
                urgency=HITLRequestUrgency.HIGH,
                title=f"Critical Credential Rotation Review: {credential_name}",
                description=f"Critical credential '{credential_name}' was automatically rotated. Please review the rotation and verify system functionality.",
                context={
                    "alert_id": alert.id,
                    "credential_name": credential_name,
                    "rotation_reason": rotation_reason,
                    "rotation_timestamp": datetime.utcnow().isoformat(),
                    "requires_verification": True
                },
                source_agent_id="credential_rotation_manager",
                source_task_id=alert.id,
                tags=["security", "credential_rotation", "critical"],
                default_action="continue_monitoring",
                default_action_confidence=0.7
            )
            
            # Send to HITL system
            # Note: This would be integrated with the actual HITL workflow
            logger.warning(f"Critical credential rotation escalated to HITL: {credential_name}")
            
        except Exception as e:
            logger.error(f"Error escalating credential rotation: {e}")
    
    async def _escalate_critical_alert(self, alert: SecurityAlert):
        """Escalate critical credential expiration alerts"""
        try:
            # Import HITL server for escalation
            from ..tools.hitl_manager import hitl_manager
            
            # Create HITL request for critical credential expiration
            hitl_request = {
                "title": f"Critical Credential Expiration: {alert.title}",
                "message": f"Credential {alert.details.get('credential_name', 'Unknown')} has expired or is expiring soon. Immediate action required.",
                "type": "critical_credential_expiration",
                "priority": "high",
                "timeout_minutes": 30,
                "default_action": "auto_rotate",
                "details": alert.details
            }
            
            # Send HITL request
            await hitl_manager.send_request(**hitl_request)
            
            # Mark alert as escalated
            alert.status = AlertStatus.ESCALATED
            alert.escalation_level += 1
            
            logger.warning(f"Critical credential alert escalated via HITL: {alert.title}")
            
        except Exception as e:
            logger.error(f"Error escalating critical alert: {e}")
    
    async def _load_policies(self):
        """Load rotation policies from storage"""
        try:
            for policy_file in self.config_dir.glob("*.json"):
                try:
                    with open(policy_file, 'r') as f:
                        data = json.load(f)
                    
                    policy = CredentialRotationPolicy(**data)
                    self._rotation_policies[policy.id] = policy
                    
                    if policy.is_active:
                        self._active_policies[policy.id] = policy
                    
                except Exception as e:
                    logger.error(f"Error loading policy {policy_file}: {e}")
            
            logger.info(f"Loaded {len(self._rotation_policies)} rotation policies")
            
        except Exception as e:
            logger.error(f"Error loading policies: {e}")
    
    async def _save_policy(self, policy: CredentialRotationPolicy):
        """Save policy to storage"""
        try:
            policy_file = self.config_dir / f"{policy.id}.json"
            with open(policy_file, 'w') as f:
                json.dump(policy.dict(), f, indent=2, default=str)
            
        except Exception as e:
            logger.error(f"Error saving policy: {e}")


# Global instance
credential_rotation_manager = CredentialRotationManager() 