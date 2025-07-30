"""
Enhanced Sandbox Manager for Orchestrator AI.

This module provides fine-grained container isolation, security controls,
and resource management for agent execution in Docker containers.
"""

import os
import json
import docker
import subprocess
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import asyncio
from loguru import logger
import re

from ..models.security import (
    SandboxConfig, SecurityLevel, SecurityViolation, SecurityViolationType
)
from ..models.task import Task


class SandboxManager:
    """
    Enhanced sandbox manager for secure agent execution.
    
    Features:
    - Fine-grained container isolation
    - Resource limits and quotas
    - Network security policies
    - File system access control
    - Security context management
    - Behavioral monitoring
    - Automatic cleanup and recovery
    """
    
    def __init__(self, sandbox_dir: str = None):
        """
        Initialize the sandbox manager.
        
        Args:
            sandbox_dir: Directory to store sandbox configurations
        """
        self.sandbox_dir = Path(sandbox_dir or "orchestrator/security/sandboxes")
        self.sandbox_dir.mkdir(parents=True, exist_ok=True)
        
        # Docker client
        try:
            self.docker_client = docker.from_env()
        except Exception as e:
            logger.error(f"Failed to initialize Docker client: {e}")
            self.docker_client = None
        
        # Sandbox configurations
        self._sandbox_configs: Dict[str, SandboxConfig] = {}
        self._active_containers: Dict[str, Dict[str, Any]] = {}
        self._container_monitors: Dict[str, asyncio.Task] = {}
        
        # Security policies
        self._default_security_policies = self._load_default_security_policies()
        self._resource_limits = self._load_resource_limits()
        
        # Monitoring and logging
        self._sandbox_logs: List[Dict[str, Any]] = []
        self._violations: List[SecurityViolation] = []
        
        # Load existing configurations
        asyncio.create_task(self._load_sandbox_configs())
        
        # Start background tasks
        asyncio.create_task(self._sandbox_monitor())
        asyncio.create_task(self._cleanup_expired_containers())
        
        logger.info("Sandbox Manager initialized successfully")
    
    def _load_default_security_policies(self) -> Dict[str, Dict[str, Any]]:
        """Load default security policies for different agent types"""
        return {
            "development": {
                "network_policy": {
                    "allowed_ports": [22, 80, 443, 3000, 8000, 8080],
                    "allowed_protocols": ["tcp", "udp"],
                    "blocked_hosts": ["0.0.0.0/0"],
                    "allowed_hosts": ["github.com", "api.github.com", "pypi.org", "registry.npmjs.org"]
                },
                "file_system_policy": {
                    "read_only_paths": ["/etc", "/var/log", "/proc", "/sys"],
                    "writable_paths": ["/workspace", "/tmp", "/home"],
                    "blocked_paths": ["/root", "/etc/passwd", "/etc/shadow"],
                    "max_file_size": 100 * 1024 * 1024  # 100MB
                },
                "resource_limits": {
                    "cpu_limit": "2.0",
                    "memory_limit": "4g",
                    "disk_limit": "10g",
                    "network_limit": "100m"
                },
                "security_context": {
                    "user": "vscode",
                    "group": "vscode",
                    "capabilities_drop": ["ALL"],
                    "readonly_rootfs": False,
                    "no_new_privileges": True
                }
            },
            "testing": {
                "network_policy": {
                    "allowed_ports": [22, 80, 443, 3000, 8000, 8080, 5432, 6379],
                    "allowed_protocols": ["tcp", "udp"],
                    "blocked_hosts": ["0.0.0.0/0"],
                    "allowed_hosts": ["localhost", "127.0.0.1"]
                },
                "file_system_policy": {
                    "read_only_paths": ["/etc", "/var/log", "/proc", "/sys"],
                    "writable_paths": ["/workspace", "/tmp", "/home"],
                    "blocked_paths": ["/root", "/etc/passwd", "/etc/shadow"],
                    "max_file_size": 50 * 1024 * 1024  # 50MB
                },
                "resource_limits": {
                    "cpu_limit": "1.0",
                    "memory_limit": "2g",
                    "disk_limit": "5g",
                    "network_limit": "50m"
                },
                "security_context": {
                    "user": "vscode",
                    "group": "vscode",
                    "capabilities_drop": ["ALL"],
                    "readonly_rootfs": False,
                    "no_new_privileges": True
                }
            },
            "deployment": {
                "network_policy": {
                    "allowed_ports": [22, 80, 443, 3000, 8000, 8080],
                    "allowed_protocols": ["tcp"],
                    "blocked_hosts": ["0.0.0.0/0"],
                    "allowed_hosts": ["github.com", "registry.docker.io", "quay.io"]
                },
                "file_system_policy": {
                    "read_only_paths": ["/etc", "/var/log", "/proc", "/sys", "/workspace"],
                    "writable_paths": ["/tmp", "/home"],
                    "blocked_paths": ["/root", "/etc/passwd", "/etc/shadow"],
                    "max_file_size": 200 * 1024 * 1024  # 200MB
                },
                "resource_limits": {
                    "cpu_limit": "4.0",
                    "memory_limit": "8g",
                    "disk_limit": "20g",
                    "network_limit": "200m"
                },
                "security_context": {
                    "user": "vscode",
                    "group": "vscode",
                    "capabilities_drop": ["ALL"],
                    "readonly_rootfs": True,
                    "no_new_privileges": True
                }
            }
        }
    
    def _load_resource_limits(self) -> Dict[str, Dict[str, Any]]:
        """Load resource limits for different security levels"""
        return {
            SecurityLevel.LOW: {
                "cpu_limit": "1.0",
                "memory_limit": "2g",
                "disk_limit": "5g",
                "network_limit": "50m",
                "max_processes": 100,
                "max_open_files": 1000
            },
            SecurityLevel.MEDIUM: {
                "cpu_limit": "2.0",
                "memory_limit": "4g",
                "disk_limit": "10g",
                "network_limit": "100m",
                "max_processes": 200,
                "max_open_files": 2000
            },
            SecurityLevel.HIGH: {
                "cpu_limit": "1.0",
                "memory_limit": "2g",
                "disk_limit": "5g",
                "network_limit": "50m",
                "max_processes": 50,
                "max_open_files": 500
            },
            SecurityLevel.CRITICAL: {
                "cpu_limit": "0.5",
                "memory_limit": "1g",
                "disk_limit": "2g",
                "network_limit": "25m",
                "max_processes": 20,
                "max_open_files": 200
            }
        }
    
    async def create_sandbox(
        self,
        agent_id: str,
        agent_type: str = "development",
        security_level: SecurityLevel = SecurityLevel.MEDIUM,
        base_image: str = "dockashell/default-dev:latest",
        custom_config: Dict[str, Any] = None
    ) -> SandboxConfig:
        """
        Create a sandbox configuration for an agent.
        
        Args:
            agent_id: ID of the agent
            agent_type: Type of agent (development, testing, deployment)
            security_level: Security level for the sandbox
            base_image: Base Docker image to use
            custom_config: Custom configuration overrides
            
        Returns:
            Sandbox configuration
        """
        try:
            # Get default policy for agent type
            default_policy = self._default_security_policies.get(agent_type, self._default_security_policies["development"])
            
            # Get resource limits for security level
            resource_limits = self._resource_limits.get(security_level, self._resource_limits[SecurityLevel.MEDIUM])
            
            # Merge configurations
            container_config = {
                "image": base_image,
                "command": ["/bin/bash"],
                "working_dir": "/workspace",
                "environment": {
                    "AGENT_ID": agent_id,
                    "SANDBOX_ID": f"sandbox_{agent_id}",
                    "SECURITY_LEVEL": security_level.value
                },
                "volumes": {
                    "/workspace": {"bind": f"/tmp/sandbox_{agent_id}", "mode": "rw"},
                    "/tmp": {"bind": "/tmp", "mode": "rw"}
                },
                "network_mode": "bridge",
                "detach": True,
                "remove": True
            }
            
            # Apply security policies
            network_policy = default_policy["network_policy"]
            file_system_policy = default_policy["file_system_policy"]
            security_context = default_policy["security_context"]
            
            # Apply resource limits
            container_config.update({
                "cpu_quota": int(float(resource_limits["cpu_limit"]) * 100000),
                "cpu_period": 100000,
                "mem_limit": resource_limits["memory_limit"],
                "ulimits": [
                    docker.types.Ulimit(name="nproc", soft=resource_limits["max_processes"], hard=resource_limits["max_processes"]),
                    docker.types.Ulimit(name="nofile", soft=resource_limits["max_open_files"], hard=resource_limits["max_open_files"])
                ]
            })
            
            # Apply security context
            container_config.update({
                "user": security_context["user"],
                "read_only": security_context.get("readonly_rootfs", False),
                "security_opt": ["no-new-privileges"] if security_context.get("no_new_privileges", True) else []
            })
            
            # Apply custom configuration if provided
            if custom_config:
                container_config.update(custom_config)
            
            # Create sandbox configuration
            sandbox_config = SandboxConfig(
                agent_id=agent_id,
                container_config=container_config,
                network_policy=network_policy,
                file_system_policy=file_system_policy,
                resource_limits=resource_limits,
                security_context=security_context
            )
            
            # Store configuration
            await self._store_sandbox_config(sandbox_config)
            
            # Update cache
            self._sandbox_configs[agent_id] = sandbox_config
            
            logger.info(f"Sandbox configuration created for agent {agent_id}")
            return sandbox_config
            
        except Exception as e:
            logger.error(f"Failed to create sandbox for agent {agent_id}: {e}")
            raise
    
    async def start_sandbox(
        self,
        agent_id: str,
        command: str = None,
        environment: Dict[str, str] = None
    ) -> str:
        """
        Start a sandbox container for an agent.
        
        Args:
            agent_id: ID of the agent
            command: Command to run in the container
            environment: Additional environment variables
            
        Returns:
            Container ID
        """
        try:
            if not self.docker_client:
                raise RuntimeError("Docker client not available")
            
            # Get sandbox configuration
            sandbox_config = self._sandbox_configs.get(agent_id)
            if not sandbox_config:
                sandbox_config = await self.create_sandbox(agent_id)
            
            # Prepare container configuration
            container_config = sandbox_config.container_config.copy()
            
            # Override command if provided
            if command:
                container_config["command"] = ["/bin/bash", "-c", command]
            
            # Add environment variables
            if environment:
                container_config["environment"].update(environment)
            
            # Create and start container
            container = self.docker_client.containers.run(**container_config)
            
            # Store container information
            self._active_containers[agent_id] = {
                "container_id": container.id,
                "container": container,
                "started_at": datetime.utcnow(),
                "sandbox_config": sandbox_config,
                "status": "running"
            }
            
            # Start monitoring
            self._container_monitors[agent_id] = asyncio.create_task(
                self._monitor_container(agent_id, container.id)
            )
            
            # Log sandbox start
            await self._log_sandbox_event(
                agent_id, "start", f"Sandbox started: {container.id}"
            )
            
            logger.info(f"Sandbox started for agent {agent_id}: {container.id}")
            return container.id
            
        except Exception as e:
            logger.error(f"Failed to start sandbox for agent {agent_id}: {e}")
            raise
    
    async def stop_sandbox(self, agent_id: str, force: bool = False) -> bool:
        """
        Stop a sandbox container.
        
        Args:
            agent_id: ID of the agent
            force: Whether to force stop the container
            
        Returns:
            True if sandbox was stopped successfully
        """
        try:
            if not self.docker_client:
                return False
            
            container_info = self._active_containers.get(agent_id)
            if not container_info:
                logger.warning(f"No active sandbox found for agent {agent_id}")
                return False
            
            container = container_info["container"]
            
            # Stop container
            if force:
                container.kill()
            else:
                container.stop(timeout=30)
            
            # Remove container
            container.remove()
            
            # Update status
            container_info["status"] = "stopped"
            container_info["stopped_at"] = datetime.utcnow()
            
            # Stop monitoring
            if agent_id in self._container_monitors:
                self._container_monitors[agent_id].cancel()
                del self._container_monitors[agent_id]
            
            # Log sandbox stop
            await self._log_sandbox_event(
                agent_id, "stop", f"Sandbox stopped: {container.id}"
            )
            
            logger.info(f"Sandbox stopped for agent {agent_id}: {container.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to stop sandbox for agent {agent_id}: {e}")
            return False
    
    async def execute_in_sandbox(
        self,
        agent_id: str,
        command: str,
        timeout: int = 300
    ) -> Dict[str, Any]:
        """
        Execute a command in a sandbox container.
        
        Args:
            agent_id: ID of the agent
            command: Command to execute
            timeout: Command timeout in seconds
            
        Returns:
            Execution results
        """
        try:
            container_info = self._active_containers.get(agent_id)
            if not container_info:
                raise ValueError(f"No active sandbox found for agent {agent_id}")
            
            container = container_info["container"]
            
            # Validate command against security policies
            if not await self._validate_command(agent_id, command):
                await self._log_violation(
                    SecurityViolationType.SANDBOX_VIOLATION,
                    SecurityLevel.HIGH,
                    agent_id,
                    "container",
                    container.id,
                    f"Command blocked by security policy: {command}"
                )
                return {
                    "success": False,
                    "error": "Command blocked by security policy",
                    "exit_code": -1,
                    "stdout": "",
                    "stderr": "Command execution blocked"
                }
            
            # Execute command
            exec_result = container.exec_run(
                command,
                timeout=timeout,
                user="vscode"
            )
            
            # Log execution
            await self._log_sandbox_event(
                agent_id, "execute", f"Command executed: {command}"
            )
            
            # Monitor for violations
            await self._check_execution_violations(agent_id, command, exec_result)
            
            return {
                "success": exec_result.exit_code == 0,
                "exit_code": exec_result.exit_code,
                "stdout": exec_result.output.decode() if exec_result.output else "",
                "stderr": "",
                "execution_time": getattr(exec_result, 'execution_time', 0)
            }
            
        except Exception as e:
            logger.error(f"Failed to execute command in sandbox for agent {agent_id}: {e}")
            return {
                "success": False,
                "error": str(e),
                "exit_code": -1,
                "stdout": "",
                "stderr": str(e)
            }
    
    async def get_sandbox_status(self, agent_id: str) -> Dict[str, Any]:
        """
        Get status of a sandbox.
        
        Args:
            agent_id: ID of the agent
            
        Returns:
            Sandbox status information
        """
        try:
            container_info = self._active_containers.get(agent_id)
            if not container_info:
                return {"status": "not_found"}
            
            container = container_info["container"]
            
            # Get container stats
            try:
                stats = container.stats(stream=False)
            except:
                stats = {}
            
            # Get container logs
            try:
                logs = container.logs(tail=100).decode()
            except:
                logs = ""
            
            return {
                "status": container_info["status"],
                "container_id": container.id,
                "started_at": container_info["started_at"].isoformat(),
                "stopped_at": container_info.get("stopped_at", ""),
                "image": container.image.tags[0] if container.image.tags else container.image.id,
                "stats": stats,
                "logs": logs,
                "sandbox_config": container_info["sandbox_config"].dict()
            }
            
        except Exception as e:
            logger.error(f"Failed to get sandbox status for agent {agent_id}: {e}")
            return {"status": "error", "error": str(e)}
    
    async def _validate_command(self, agent_id: str, command: str) -> bool:
        """Validate command against security policies"""
        try:
            sandbox_config = self._sandbox_configs.get(agent_id)
            if not sandbox_config:
                return False
            
            # Check for blocked commands
            blocked_commands = [
                "rm -rf /",
                "dd if=",
                ":(){ :|:& };:",
                "wget",
                "curl",
                "nc",
                "ncat",
                "telnet",
                "ssh",
                "scp",
                "sftp"
            ]
            
            for blocked in blocked_commands:
                if blocked in command.lower():
                    return False
            
            # Check for suspicious patterns
            suspicious_patterns = [
                r"rm\s+-rf\s+/",
                r"dd\s+if=",
                r":\(\)\{\s*:\|\:&\s*\};:",
                r"wget\s+.*\|\s*bash",
                r"curl\s+.*\|\s*bash",
                r"nc\s+-l",
                r"ncat\s+-l",
                r"telnet",
                r"ssh\s+-R",
                r"ssh\s+-D",
            ]
            
            for pattern in suspicious_patterns:
                if re.search(pattern, command, re.IGNORECASE):
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Command validation failed: {e}")
            return False
    
    async def _check_execution_violations(
        self,
        agent_id: str,
        command: str,
        exec_result: Any
    ):
        """Check for security violations during command execution"""
        try:
            sandbox_config = self._sandbox_configs.get(agent_id)
            if not sandbox_config:
                return
            
            # Check for privilege escalation attempts
            if "sudo" in command or "su" in command:
                await self._log_violation(
                    SecurityViolationType.SANDBOX_VIOLATION,
                    SecurityLevel.HIGH,
                    agent_id,
                    "container",
                    "privilege_escalation",
                    f"Privilege escalation attempt: {command}"
                )
            
            # Check for network violations
            if any(net_cmd in command for net_cmd in ["nc", "ncat", "telnet", "ssh", "scp"]):
                await self._log_violation(
                    SecurityViolationType.NETWORK_VIOLATION,
                    SecurityLevel.HIGH,
                    agent_id,
                    "container",
                    "network_access",
                    f"Unauthorized network access attempt: {command}"
                )
            
            # Check for file system violations
            if "rm -rf /" in command or "dd if=" in command:
                await self._log_violation(
                    SecurityViolationType.SANDBOX_VIOLATION,
                    SecurityLevel.CRITICAL,
                    agent_id,
                    "container",
                    "file_system_destruction",
                    f"File system destruction attempt: {command}"
                )
            
        except Exception as e:
            logger.error(f"Failed to check execution violations: {e}")
    
    async def _monitor_container(self, agent_id: str, container_id: str):
        """Monitor a container for security violations and resource usage"""
        try:
            container_info = self._active_containers.get(agent_id)
            if not container_info:
                return
            
            container = container_info["container"]
            
            while True:
                try:
                    # Get container stats
                    stats = container.stats(stream=False)
                    
                    # Check resource usage
                    await self._check_resource_usage(agent_id, stats)
                    
                    # Check container health
                    container.reload()
                    if container.status != "running":
                        logger.warning(f"Container {container_id} is not running: {container.status}")
                        break
                    
                    await asyncio.sleep(30)  # Check every 30 seconds
                    
                except Exception as e:
                    logger.error(f"Error monitoring container {container_id}: {e}")
                    break
            
        except Exception as e:
            logger.error(f"Container monitoring failed for {agent_id}: {e}")
    
    async def _check_resource_usage(self, agent_id: str, stats: Dict[str, Any]):
        """Check resource usage against limits"""
        try:
            sandbox_config = self._sandbox_configs.get(agent_id)
            if not sandbox_config:
                return
            
            # Check memory usage
            if "memory_stats" in stats:
                memory_usage = stats["memory_stats"].get("usage", 0)
                memory_limit = stats["memory_stats"].get("limit", 0)
                
                if memory_limit > 0:
                    memory_percentage = (memory_usage / memory_limit) * 100
                    if memory_percentage > 90:
                        await self._log_violation(
                            SecurityViolationType.RESOURCE_ERROR,
                            SecurityLevel.MEDIUM,
                            agent_id,
                            "container",
                            "memory_usage",
                            f"High memory usage: {memory_percentage:.1f}%"
                        )
            
            # Check CPU usage
            if "cpu_stats" in stats and "precpu_stats" in stats:
                cpu_delta = stats["cpu_stats"]["cpu_usage"]["total_usage"] - stats["precpu_stats"]["cpu_usage"]["total_usage"]
                system_delta = stats["cpu_stats"]["system_cpu_usage"] - stats["precpu_stats"]["system_cpu_usage"]
                
                if system_delta > 0:
                    cpu_percentage = (cpu_delta / system_delta) * 100
                    if cpu_percentage > 90:
                        await self._log_violation(
                            SecurityViolationType.RESOURCE_ERROR,
                            SecurityLevel.MEDIUM,
                            agent_id,
                            "container",
                            "cpu_usage",
                            f"High CPU usage: {cpu_percentage:.1f}%"
                        )
            
        except Exception as e:
            logger.error(f"Failed to check resource usage: {e}")
    
    async def _store_sandbox_config(self, sandbox_config: SandboxConfig):
        """Store sandbox configuration to file"""
        try:
            config_file = self.sandbox_dir / f"sandbox_{sandbox_config.agent_id}.json"
            
            with open(config_file, 'w') as f:
                json.dump(sandbox_config.dict(), f, indent=2, default=str)
                
        except Exception as e:
            logger.error(f"Failed to store sandbox config: {e}")
            raise
    
    async def _load_sandbox_configs(self):
        """Load sandbox configurations from storage"""
        try:
            for config_file in self.sandbox_dir.glob("sandbox_*.json"):
                try:
                    with open(config_file, 'r') as f:
                        config_data = json.load(f)
                    
                    sandbox_config = SandboxConfig(**config_data)
                    self._sandbox_configs[sandbox_config.agent_id] = sandbox_config
                    
                except Exception as e:
                    logger.error(f"Failed to load sandbox config from {config_file}: {e}")
                    continue
            
            logger.info(f"Loaded {len(self._sandbox_configs)} sandbox configurations")
            
        except Exception as e:
            logger.error(f"Failed to load sandbox configs: {e}")
    
    async def _log_sandbox_event(
        self,
        agent_id: str,
        event_type: str,
        description: str
    ):
        """Log sandbox events"""
        try:
            log_entry = {
                "timestamp": datetime.utcnow().isoformat(),
                "agent_id": agent_id,
                "event_type": event_type,
                "description": description
            }
            
            self._sandbox_logs.append(log_entry)
            
            # Keep log size manageable
            if len(self._sandbox_logs) > 10000:
                self._sandbox_logs = self._sandbox_logs[-5000:]
                
        except Exception as e:
            logger.error(f"Failed to log sandbox event: {e}")
    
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
                detected_by="sandbox_manager"
            )
            
            self._violations.append(violation)
            
            # Save violation to file
            violations_file = self.sandbox_dir / "sandbox_violations.json"
            
            violations = []
            if violations_file.exists():
                with open(violations_file, 'r') as f:
                    violations = json.load(f)
            
            violations.append(violation.dict())
            
            with open(violations_file, 'w') as f:
                json.dump(violations, f, indent=2, default=str)
            
            logger.warning(f"Sandbox violation logged: {violation_type} - {description}")
            
        except Exception as e:
            logger.error(f"Failed to log sandbox violation: {e}")
    
    async def _sandbox_monitor(self):
        """Monitor all active sandboxes"""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                
                # Check for containers that have been running too long
                max_runtime = timedelta(hours=24)
                now = datetime.utcnow()
                
                for agent_id, container_info in list(self._active_containers.items()):
                    if container_info["status"] == "running":
                        runtime = now - container_info["started_at"]
                        if runtime > max_runtime:
                            logger.warning(f"Container for agent {agent_id} has been running too long: {runtime}")
                            
                            # Optionally stop the container
                            # await self.stop_sandbox(agent_id, force=True)
                
            except Exception as e:
                logger.error(f"Error in sandbox monitor: {e}")
    
    async def _cleanup_expired_containers(self):
        """Clean up expired containers"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Remove sandbox logs older than 7 days
                cutoff = datetime.utcnow() - timedelta(days=7)
                self._sandbox_logs = [
                    log for log in self._sandbox_logs
                    if datetime.fromisoformat(log["timestamp"]) > cutoff
                ]
                
            except Exception as e:
                logger.error(f"Error in cleanup: {e}")
    
    def get_sandbox_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent sandbox logs"""
        return self._sandbox_logs[-limit:]
    
    def get_recent_violations(self, hours: int = 24) -> List[SecurityViolation]:
        """Get recent sandbox violations"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return [
            v for v in self._violations
            if v.timestamp > cutoff
        ]
    
    def get_sandbox_summary(self) -> Dict[str, Any]:
        """Get a summary of all sandboxes"""
        try:
            summary = {
                "total_configs": len(self._sandbox_configs),
                "active_containers": len([c for c in self._active_containers.values() if c["status"] == "running"]),
                "stopped_containers": len([c for c in self._active_containers.values() if c["status"] == "stopped"]),
                "recent_logs": self.get_sandbox_logs(50),
                "recent_violations": len(self.get_recent_violations(24))
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"Failed to get sandbox summary: {e}")
            return {}


# Global sandbox manager instance
sandbox_manager = SandboxManager() 