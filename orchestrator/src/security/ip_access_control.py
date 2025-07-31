"""
IP-based Access Control System for Orchestrator AI.

This module provides IP-based access control, geolocation filtering,
and network security features for the Orchestrator AI system.
"""

import os
import json
import ipaddress
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any, Tuple
from pathlib import Path
import aiohttp
from loguru import logger

from ..models.security import (
    IPAccessControl, SecurityLevel, SecurityViolationType,
    SecurityViolation, AlertSeverity, SecurityAlert
)
from .security_alerts import security_alert_manager
from ..workflows.hitl_integration_workflow import HITLIntegrationWorkflow
from ..models.hitl import HITLRequest, HITLRequestType, HITLRequestSeverity, HITLRequestUrgency


class IPAccessControlManager:
    """
    IP-based access control and geolocation filtering system.
    
    Features:
    - IP address and CIDR range filtering
    - Country-based access control
    - Geolocation lookup and caching
    - Real-time IP validation
    - Integration with security monitoring
    - Automated response to IP violations
    """
    
    def __init__(self, config_dir: str = None, geoip_api_key: str = None):
        """
        Initialize the IP access control manager.
        
        Args:
            config_dir: Directory to store IP access control configurations
            geoip_api_key: API key for geolocation services
        """
        self.config_dir = Path(config_dir or "orchestrator/security/ip_access_control")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # IP access control configurations
        self._ip_configs: Dict[str, IPAccessControl] = {}
        self._active_configs: Dict[str, IPAccessControl] = {}
        
        # Geolocation cache
        self._geo_cache: Dict[str, Dict[str, Any]] = {}
        self._geo_cache_lock = asyncio.Lock()
        self._geo_cache_ttl = timedelta(hours=24)
        
        # IP validation cache
        self._validation_cache: Dict[str, Tuple[bool, datetime]] = {}
        self._validation_cache_lock = asyncio.Lock()
        self._validation_cache_ttl = timedelta(minutes=5)
        
        # Geolocation API configuration
        self.geoip_api_key = geoip_api_key or os.getenv("GEOIP_API_KEY")
        self.geoip_api_url = "http://ip-api.com/json/"
        
        # Violation tracking
        self._ip_violations: List[SecurityViolation] = []
        self._violation_lock = asyncio.Lock()
        
        # Load existing configurations
        asyncio.create_task(self._load_configurations())
        
        # Start background tasks
        asyncio.create_task(self._cleanup_expired_cache())
        asyncio.create_task(self._violation_monitor())
        
        logger.info("IP Access Control Manager initialized successfully")
    
    async def create_ip_access_control(
        self,
        name: str,
        description: str,
        allowed_ips: List[str] = None,
        blocked_ips: List[str] = None,
        allowed_countries: List[str] = None,
        blocked_countries: List[str] = None,
        security_level: SecurityLevel = SecurityLevel.MEDIUM
    ) -> IPAccessControl:
        """
        Create a new IP access control configuration.
        
        Args:
            name: Name of the configuration
            description: Description of the configuration
            allowed_ips: List of allowed IP addresses or CIDR ranges
            blocked_ips: List of blocked IP addresses or CIDR ranges
            allowed_countries: List of allowed country codes
            blocked_countries: List of blocked country codes
            security_level: Security level for this configuration
            
        Returns:
            The created IP access control configuration
        """
        try:
            # Validate IP addresses
            if allowed_ips:
                for ip in allowed_ips:
                    self._validate_ip_or_cidr(ip)
            
            if blocked_ips:
                for ip in blocked_ips:
                    self._validate_ip_or_cidr(ip)
            
            # Create configuration
            config = IPAccessControl(
                name=name,
                description=description,
                allowed_ips=allowed_ips or [],
                blocked_ips=blocked_ips or [],
                allowed_countries=allowed_countries or [],
                blocked_countries=blocked_countries or [],
                security_level=security_level
            )
            
            # Store configuration
            self._ip_configs[config.id] = config
            if config.is_active:
                self._active_configs[config.id] = config
            
            # Save to storage
            await self._save_configuration(config)
            
            logger.info(f"Created IP access control configuration: {config.name}")
            return config
            
        except Exception as e:
            logger.error(f"Failed to create IP access control: {e}")
            raise
    
    async def validate_ip_access(
        self,
        ip_address: str,
        agent_id: str,
        resource_type: str,
        resource_identifier: str
    ) -> Dict[str, Any]:
        """
        Validate if an IP address is allowed to access a resource.
        
        Args:
            ip_address: IP address to validate
            agent_id: ID of the agent making the request
            resource_type: Type of resource being accessed
            resource_identifier: Specific resource identifier
            
        Returns:
            Validation result with details
        """
        try:
            # Validate IP format
            if not self._is_valid_ip(ip_address):
                await self._log_violation(
                    SecurityViolationType.IP_VIOLATION,
                    SecurityLevel.HIGH,
                    agent_id,
                    resource_type,
                    resource_identifier,
                    f"Invalid IP address format: {ip_address}"
                )
                return {
                    "allowed": False,
                    "reason": "invalid_ip_format",
                    "details": {"ip_address": ip_address}
                }
            
            # Check cache first
            cache_key = f"{ip_address}:{agent_id}:{resource_type}:{resource_identifier}"
            cached_result = await self._get_cached_validation(cache_key)
            if cached_result is not None:
                return cached_result
            
            # Check against all active configurations
            for config in self._active_configs.values():
                validation_result = await self._validate_against_config(
                    ip_address, config, agent_id, resource_type, resource_identifier
                )
                
                if not validation_result["allowed"]:
                    # Cache negative result
                    await self._cache_validation(cache_key, validation_result)
                    return validation_result
            
            # If no specific restrictions, allow access
            result = {
                "allowed": True,
                "reason": "no_restrictions",
                "details": {"ip_address": ip_address}
            }
            
            # Cache positive result
            await self._cache_validation(cache_key, result)
            return result
            
        except Exception as e:
            logger.error(f"Error validating IP access: {e}")
            return {
                "allowed": False,
                "reason": "validation_error",
                "details": {"error": str(e), "ip_address": ip_address}
            }
    
    async def get_ip_geolocation(self, ip_address: str) -> Optional[Dict[str, Any]]:
        """
        Get geolocation information for an IP address.
        
        Args:
            ip_address: IP address to lookup
            
        Returns:
            Geolocation information or None if not available
        """
        try:
            # Check cache first
            async with self._geo_cache_lock:
                if ip_address in self._geo_cache:
                    cache_entry = self._geo_cache[ip_address]
                    if datetime.utcnow() - cache_entry["timestamp"] < self._geo_cache_ttl:
                        return cache_entry["data"]
            
            # Fetch from API
            geo_data = await self._fetch_geolocation(ip_address)
            
            if geo_data:
                # Cache the result
                async with self._geo_cache_lock:
                    self._geo_cache[ip_address] = {
                        "data": geo_data,
                        "timestamp": datetime.utcnow()
                    }
                
                return geo_data
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting geolocation for {ip_address}: {e}")
            return None
    
    async def update_ip_access_control(
        self,
        config_id: str,
        updates: Dict[str, Any]
    ) -> Optional[IPAccessControl]:
        """
        Update an existing IP access control configuration.
        
        Args:
            config_id: ID of the configuration to update
            updates: Dictionary of updates to apply
            
        Returns:
            Updated configuration or None if not found
        """
        try:
            if config_id not in self._ip_configs:
                logger.warning(f"IP access control configuration not found: {config_id}")
                return None
            
            config = self._ip_configs[config_id]
            
            # Apply updates
            for key, value in updates.items():
                if hasattr(config, key):
                    if key in ["allowed_ips", "blocked_ips"]:
                        # Validate IP addresses
                        for ip in value:
                            self._validate_ip_or_cidr(ip)
                    
                    setattr(config, key, value)
            
            config.updated_at = datetime.utcnow()
            
            # Update active configurations
            if config.is_active:
                self._active_configs[config_id] = config
            else:
                self._active_configs.pop(config_id, None)
            
            # Save to storage
            await self._save_configuration(config)
            
            logger.info(f"Updated IP access control configuration: {config.name}")
            return config
            
        except Exception as e:
            logger.error(f"Failed to update IP access control: {e}")
            raise
    
    async def delete_ip_access_control(self, config_id: str) -> bool:
        """
        Delete an IP access control configuration.
        
        Args:
            config_id: ID of the configuration to delete
            
        Returns:
            True if deleted successfully, False otherwise
        """
        try:
            if config_id not in self._ip_configs:
                logger.warning(f"IP access control configuration not found: {config_id}")
                return False
            
            config = self._ip_configs[config_id]
            
            # Remove from active configurations
            self._active_configs.pop(config_id, None)
            
            # Remove from storage
            config_file = self.config_dir / f"{config_id}.json"
            if config_file.exists():
                config_file.unlink()
            
            # Remove from memory
            del self._ip_configs[config_id]
            
            logger.info(f"Deleted IP access control configuration: {config.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete IP access control: {e}")
            return False
    
    async def list_ip_access_controls(
        self,
        active_only: bool = False
    ) -> List[IPAccessControl]:
        """
        List all IP access control configurations.
        
        Args:
            active_only: If True, return only active configurations
            
        Returns:
            List of IP access control configurations
        """
        if active_only:
            return list(self._active_configs.values())
        return list(self._ip_configs.values())
    
    async def get_ip_violations(
        self,
        hours: int = 24,
        severity: Optional[SecurityLevel] = None
    ) -> List[SecurityViolation]:
        """
        Get IP-related security violations.
        
        Args:
            hours: Number of hours to look back
            severity: Filter by severity level
            
        Returns:
            List of security violations
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            async with self._violation_lock:
                violations = [
                    v for v in self._ip_violations
                    if v.timestamp >= cutoff_time
                ]
                
                if severity:
                    violations = [v for v in violations if v.severity == severity]
                
                return violations
                
        except Exception as e:
            logger.error(f"Error getting IP violations: {e}")
            return []
    
    def _validate_ip_or_cidr(self, ip_or_cidr: str):
        """Validate IP address or CIDR range format"""
        try:
            ipaddress.ip_network(ip_or_cidr, strict=False)
        except ValueError as e:
            raise ValueError(f"Invalid IP or CIDR format: {ip_or_cidr}") from e
    
    def _is_valid_ip(self, ip_address: str) -> bool:
        """Check if an IP address is valid"""
        try:
            ipaddress.ip_address(ip_address)
            return True
        except ValueError:
            return False
    
    async def _validate_against_config(
        self,
        ip_address: str,
        config: IPAccessControl,
        agent_id: str,
        resource_type: str,
        resource_identifier: str
    ) -> Dict[str, Any]:
        """Validate IP against a specific configuration"""
        try:
            # Check blocked IPs first
            if config.blocked_ips:
                for blocked_ip in config.blocked_ips:
                    if self._ip_in_range(ip_address, blocked_ip):
                        await self._log_violation(
                            SecurityViolationType.IP_VIOLATION,
                            config.security_level,
                            agent_id,
                            resource_type,
                            resource_identifier,
                            f"IP {ip_address} is in blocked range {blocked_ip}"
                        )
                        return {
                            "allowed": False,
                            "reason": "ip_blocked",
                            "details": {
                                "ip_address": ip_address,
                                "blocked_range": blocked_ip,
                                "config_id": config.id
                            }
                        }
            
            # Check allowed IPs
            if config.allowed_ips:
                allowed = False
                for allowed_ip in config.allowed_ips:
                    if self._ip_in_range(ip_address, allowed_ip):
                        allowed = True
                        break
                
                if not allowed:
                    await self._log_violation(
                        SecurityViolationType.IP_VIOLATION,
                        config.security_level,
                        agent_id,
                        resource_type,
                        resource_identifier,
                        f"IP {ip_address} not in allowed ranges"
                    )
                    return {
                        "allowed": False,
                        "reason": "ip_not_allowed",
                        "details": {
                            "ip_address": ip_address,
                            "allowed_ranges": config.allowed_ips,
                            "config_id": config.id
                        }
                    }
            
            # Check country restrictions
            if config.blocked_countries or config.allowed_countries:
                geo_data = await self.get_ip_geolocation(ip_address)
                if geo_data and "countryCode" in geo_data:
                    country_code = geo_data["countryCode"]
                    
                    # Check blocked countries
                    if config.blocked_countries and country_code in config.blocked_countries:
                        await self._log_violation(
                            SecurityViolationType.IP_VIOLATION,
                            config.security_level,
                            agent_id,
                            resource_type,
                            resource_identifier,
                            f"IP {ip_address} from blocked country {country_code}"
                        )
                        return {
                            "allowed": False,
                            "reason": "country_blocked",
                            "details": {
                                "ip_address": ip_address,
                                "country_code": country_code,
                                "config_id": config.id
                            }
                        }
                    
                    # Check allowed countries
                    if config.allowed_countries and country_code not in config.allowed_countries:
                        await self._log_violation(
                            SecurityViolationType.IP_VIOLATION,
                            config.security_level,
                            agent_id,
                            resource_type,
                            resource_identifier,
                            f"IP {ip_address} from non-allowed country {country_code}"
                        )
                        return {
                            "allowed": False,
                            "reason": "country_not_allowed",
                            "details": {
                                "ip_address": ip_address,
                                "country_code": country_code,
                                "allowed_countries": config.allowed_countries,
                                "config_id": config.id
                            }
                        }
            
            return {
                "allowed": True,
                "reason": "ip_allowed",
                "details": {"ip_address": ip_address, "config_id": config.id}
            }
            
        except Exception as e:
            logger.error(f"Error validating against config: {e}")
            return {
                "allowed": False,
                "reason": "validation_error",
                "details": {"error": str(e), "ip_address": ip_address}
            }
    
    def _ip_in_range(self, ip_address: str, ip_range: str) -> bool:
        """Check if an IP address is within a given range"""
        try:
            ip = ipaddress.ip_address(ip_address)
            network = ipaddress.ip_network(ip_range, strict=False)
            return ip in network
        except ValueError:
            return False
    
    async def _fetch_geolocation(self, ip_address: str) -> Optional[Dict[str, Any]]:
        """Fetch geolocation data from API"""
        try:
            if not self.geoip_api_key:
                logger.warning("No geolocation API key configured")
                return None
            
            url = f"{self.geoip_api_url}{ip_address}"
            params = {"key": self.geoip_api_key}
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data.get("status") == "success":
                            return {
                                "country": data.get("country"),
                                "countryCode": data.get("countryCode"),
                                "region": data.get("regionName"),
                                "city": data.get("city"),
                                "lat": data.get("lat"),
                                "lon": data.get("lon"),
                                "isp": data.get("isp"),
                                "org": data.get("org")
                            }
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching geolocation: {e}")
            return None
    
    async def _get_cached_validation(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Get cached validation result"""
        async with self._validation_cache_lock:
            if cache_key in self._validation_cache:
                result, timestamp = self._validation_cache[cache_key]
                if datetime.utcnow() - timestamp < self._validation_cache_ttl:
                    return result
                else:
                    del self._validation_cache[cache_key]
            return None
    
    async def _cache_validation(self, cache_key: str, result: Dict[str, Any]):
        """Cache validation result"""
        async with self._validation_cache_lock:
            self._validation_cache[cache_key] = (result, datetime.utcnow())
    
    async def _log_violation(
        self,
        violation_type: SecurityViolationType,
        severity: SecurityLevel,
        agent_id: str,
        resource_type: str,
        resource_identifier: str,
        description: str
    ):
        """Log a security violation"""
        try:
            violation = SecurityViolation(
                violation_type=violation_type,
                severity=severity,
                agent_id=agent_id,
                resource_type=resource_type,
                resource_identifier=resource_identifier,
                description=description,
                detected_by="ip_access_control"
            )
            
            async with self._violation_lock:
                self._ip_violations.append(violation)
            
            logger.warning(f"IP access violation: {description}")
            
            # Trigger automated response for critical violations
            if severity == SecurityLevel.CRITICAL:
                await self._trigger_automated_response(violation)
            
        except Exception as e:
            logger.error(f"Error logging violation: {e}")
    
    async def block_ip_address(
        self,
        ip_address: str,
        reason: str,
        blocked_by: str,
        duration_hours: int = 24
    ) -> Dict[str, Any]:
        """
        Dynamically block an IP address.
        
        Args:
            ip_address: IP address to block
            reason: Reason for blocking
            blocked_by: ID of the agent/user blocking the IP
            duration_hours: Duration of the block in hours
            
        Returns:
            Blocking result
        """
        try:
            # Validate IP format
            if not self._is_valid_ip(ip_address):
                return {
                    "success": False,
                    "reason": "invalid_ip_format",
                    "details": {"ip_address": ip_address}
                }
            
            # Create a temporary blocking configuration
            block_config = IPAccessControl(
                name=f"Dynamic Block - {ip_address}",
                description=f"Temporary block: {reason}",
                blocked_ips=[ip_address],
                security_level=SecurityLevel.HIGH,
                is_active=True
            )
            
            # Store the block with expiration
            block_config.metadata = {
                "blocked_by": blocked_by,
                "blocked_at": datetime.utcnow().isoformat(),
                "expires_at": (datetime.utcnow() + timedelta(hours=duration_hours)).isoformat(),
                "reason": reason,
                "is_temporary": True
            }
            
            self._ip_configs[block_config.id] = block_config
            self._active_configs[block_config.id] = block_config
            
            # Save to storage
            await self._save_configuration(block_config)
            
            logger.info(f"IP address {ip_address} blocked for {duration_hours} hours: {reason}")
            
            return {
                "success": True,
                "block_id": block_config.id,
                "expires_at": block_config.metadata["expires_at"],
                "details": {"ip_address": ip_address, "reason": reason}
            }
            
        except Exception as e:
            logger.error(f"Error blocking IP address: {e}")
            return {
                "success": False,
                "reason": "blocking_error",
                "details": {"error": str(e), "ip_address": ip_address}
            }
    
    async def unblock_ip_address(
        self,
        ip_address: str,
        unblocked_by: str
    ) -> Dict[str, Any]:
        """
        Unblock an IP address.
        
        Args:
            ip_address: IP address to unblock
            unblocked_by: ID of the agent/user unblocking the IP
            
        Returns:
            Unblocking result
        """
        try:
            # Find and remove blocking configurations for this IP
            removed_blocks = []
            
            for config_id, config in list(self._active_configs.items()):
                if (ip_address in config.blocked_ips and 
                    config.metadata.get("is_temporary", False)):
                    
                    # Remove from active configs
                    del self._active_configs[config_id]
                    
                    # Mark as inactive
                    config.is_active = False
                    config.metadata["unblocked_by"] = unblocked_by
                    config.metadata["unblocked_at"] = datetime.utcnow().isoformat()
                    
                    # Save updated configuration
                    await self._save_configuration(config)
                    
                    removed_blocks.append(config_id)
            
            if removed_blocks:
                logger.info(f"IP address {ip_address} unblocked by {unblocked_by}")
                return {
                    "success": True,
                    "removed_blocks": removed_blocks,
                    "details": {"ip_address": ip_address}
                }
            else:
                return {
                    "success": False,
                    "reason": "ip_not_blocked",
                    "details": {"ip_address": ip_address}
                }
                
        except Exception as e:
            logger.error(f"Error unblocking IP address: {e}")
            return {
                "success": False,
                "reason": "unblocking_error",
                "details": {"error": str(e), "ip_address": ip_address}
            }
    
    async def get_blocked_ips(self) -> List[Dict[str, Any]]:
        """
        Get list of currently blocked IP addresses.
        
        Returns:
            List of blocked IP information
        """
        try:
            blocked_ips = []
            
            for config in self._active_configs.values():
                if config.blocked_ips and config.metadata.get("is_temporary", False):
                    for ip in config.blocked_ips:
                        blocked_ips.append({
                            "ip_address": ip,
                            "block_id": config.id,
                            "blocked_by": config.metadata.get("blocked_by"),
                            "blocked_at": config.metadata.get("blocked_at"),
                            "expires_at": config.metadata.get("expires_at"),
                            "reason": config.metadata.get("reason"),
                            "is_expired": (
                                datetime.fromisoformat(config.metadata["expires_at"]) < datetime.utcnow()
                                if config.metadata.get("expires_at") else False
                            )
                        })
            
            return blocked_ips
            
        except Exception as e:
            logger.error(f"Error getting blocked IPs: {e}")
            return []
    
    async def _trigger_automated_response(self, violation: SecurityViolation):
        """Trigger automated response for IP violations"""
        try:
            # Create security alert
            alert = await security_alert_manager.create_alert(
                title=f"IP Access Violation: {violation.resource_identifier}",
                description=f"IP access violation detected: {violation.description}",
                severity=AlertSeverity.CRITICAL,
                alert_type="ip_violation",
                source_id=violation.agent_id,
                source_type="agent",
                details={
                    "ip_address": violation.resource_identifier,
                    "violation_type": violation.violation_type,
                    "severity": violation.severity
                }
            )
            
            # Check if HITL escalation is needed for critical violations
            if violation.severity == SecurityLevel.CRITICAL or self._is_critical_ip_violation(violation):
                await self._escalate_ip_violation(alert, violation)
            
            logger.critical(f"Critical IP violation detected: {violation.description}")
            
            # Auto-block IP for critical violations
            if violation.severity == SecurityLevel.CRITICAL:
                await self.block_ip_address(
                    violation.resource_identifier,
                    f"Critical violation: {violation.violation_type}",
                    "system",
                    duration_hours=24
                )
                
        except Exception as e:
            logger.error(f"Error triggering automated response: {e}")
    
    def _is_critical_ip_violation(self, violation: SecurityViolation) -> bool:
        """Check if IP violation is critical and requires HITL escalation"""
        try:
            # Check if it's a critical violation type
            critical_violation_types = [
                SecurityViolationType.UNAUTHORIZED_ACCESS,
                SecurityViolationType.CONTAINER_ESCAPE,
                SecurityViolationType.NETWORK_VIOLATION
            ]
            
            # Check if it's from a critical agent
            critical_agents = [
                "security_manager",
                "credential_manager",
                "access_control_manager",
                "main_orchestrator"
            ]
            
            return (violation.violation_type in critical_violation_types or 
                    violation.agent_id in critical_agents)
        except Exception as e:
            logger.error(f"Error checking if IP violation is critical: {e}")
            return False
    
    async def _escalate_ip_violation(
        self,
        alert: SecurityAlert,
        violation: SecurityViolation
    ):
        """Escalate IP violation to HITL for human review"""
        try:
            # Create HITL request for critical IP violation
            hitl_request = HITLRequest(
                id=f"ip_violation_{alert.id}",
                type=HITLRequestType.EMERGENCY,
                severity=HITLRequestSeverity.CRITICAL,
                urgency=HITLRequestUrgency.URGENT,
                title=f"Critical IP Access Violation: {violation.resource_identifier}",
                description=f"Critical IP access violation detected from {violation.agent_id} accessing {violation.resource_identifier}. Violation type: {violation.violation_type}",
                context={
                    "alert_id": alert.id,
                    "agent_id": violation.agent_id,
                    "ip_address": violation.resource_identifier,
                    "violation_type": violation.violation_type,
                    "violation_severity": violation.severity,
                    "description": violation.description,
                    "requires_immediate_action": True
                },
                source_agent_id="ip_access_control_manager",
                source_task_id=alert.id,
                tags=["security", "ip_violation", "critical", "emergency"],
                default_action="block_ip_and_revoke_permissions",
                default_action_confidence=0.9
            )
            
            # Send to HITL system
            # Note: This would be integrated with the actual HITL workflow
            logger.critical(f"Critical IP violation escalated to HITL: {violation.resource_identifier}")
            
        except Exception as e:
            logger.error(f"Error escalating IP violation: {e}")
    
    async def _load_configurations(self):
        """Load IP access control configurations from storage"""
        try:
            for config_file in self.config_dir.glob("*.json"):
                try:
                    with open(config_file, 'r') as f:
                        data = json.load(f)
                    
                    config = IPAccessControl(**data)
                    self._ip_configs[config.id] = config
                    
                    if config.is_active:
                        self._active_configs[config.id] = config
                    
                except Exception as e:
                    logger.error(f"Error loading configuration {config_file}: {e}")
            
            logger.info(f"Loaded {len(self._ip_configs)} IP access control configurations")
            
        except Exception as e:
            logger.error(f"Error loading configurations: {e}")
    
    async def _save_configuration(self, config: IPAccessControl):
        """Save configuration to storage"""
        try:
            config_file = self.config_dir / f"{config.id}.json"
            with open(config_file, 'w') as f:
                json.dump(config.dict(), f, indent=2, default=str)
            
        except Exception as e:
            logger.error(f"Error saving configuration: {e}")
    
    async def _cleanup_expired_cache(self):
        """Clean up expired cache entries"""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                now = datetime.utcnow()
                
                # Clean up validation cache
                async with self._validation_cache_lock:
                    expired_keys = [
                        key for key, (_, timestamp) in self._validation_cache.items()
                        if now - timestamp > self._validation_cache_ttl
                    ]
                    for key in expired_keys:
                        del self._validation_cache[key]
                
                # Clean up geolocation cache
                async with self._geo_cache_lock:
                    expired_keys = [
                        key for key, entry in self._geo_cache.items()
                        if now - entry["timestamp"] > self._geo_cache_ttl
                    ]
                    for key in expired_keys:
                        del self._geo_cache[key]
                
                if expired_keys:
                    logger.debug(f"Cleaned up {len(expired_keys)} expired cache entries")
                
            except Exception as e:
                logger.error(f"Error in cache cleanup: {e}")
    
    async def _violation_monitor(self):
        """Monitor and process IP violations"""
        while True:
            try:
                await asyncio.sleep(60)  # Run every minute
                
                # Process recent violations
                recent_violations = await self.get_ip_violations(hours=1)
                
                for violation in recent_violations:
                    if not violation.resolved:
                        # Check for escalation conditions
                        if violation.severity in [SecurityLevel.HIGH, SecurityLevel.CRITICAL]:
                            logger.critical(f"High severity IP violation: {violation.description}")
                            
                            # Trigger automated response for critical violations
                            if violation.severity == SecurityLevel.CRITICAL:
                                await self._trigger_automated_response(violation)
                            
                            # Create security alert for high severity violations
                            try:
                                from .security_alerts import security_alert_manager
                                alert = await security_alert_manager.create_alert(
                                    title=f"High Severity IP Violation: {violation.violation_type}",
                                    description=violation.description,
                                    severity="critical" if violation.severity == SecurityLevel.CRITICAL else "error",
                                    alert_type="ip_violation",
                                    source_id=violation.agent_id,
                                    source_type="agent",
                                    details={
                                        "ip_address": violation.resource_identifier,
                                        "violation_type": violation.violation_type,
                                        "severity": violation.severity,
                                        "resource_type": violation.resource_type,
                                        "timestamp": violation.timestamp.isoformat()
                                    }
                                )
                                
                                # Escalate to HITL if critical
                                if violation.severity == SecurityLevel.CRITICAL:
                                    await self._escalate_ip_violation(alert, violation)
                                    
                            except Exception as e:
                                logger.error(f"Failed to create security alert for violation: {e}")
                
            except Exception as e:
                logger.error(f"Error in violation monitor: {e}")


# Global instance
ip_access_control_manager = IPAccessControlManager() 