"""
Security Scanning and Audit System for Orchestrator AI.

This module provides comprehensive security scanning, vulnerability assessment,
and audit capabilities for the entire system.
"""

import os
import json
import re
import subprocess
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import asyncio
from loguru import logger

from ..models.security import (
    SecurityViolation, SecurityViolationType, SecurityLevel,
    SecurityAudit, SecurityMetrics, OutputValidationRule
)
from ..models.task import Task


class SecurityScanner:
    """
    Comprehensive security scanning and audit system.
    
    Features:
    - Code security scanning
    - Dependency vulnerability assessment
    - Configuration security analysis
    - Behavioral monitoring
    - Output validation and sanitization
    - Automated security audits
    """
    
    def __init__(self, scan_results_dir: str = None):
        """
        Initialize the security scanner.
        
        Args:
            scan_results_dir: Directory to store scan results
        """
        self.scan_results_dir = Path(scan_results_dir or "orchestrator/security/scan_results")
        self.scan_results_dir.mkdir(parents=True, exist_ok=True)
        
        # Security rules and patterns
        self._security_patterns = self._load_security_patterns()
        self._output_validation_rules = self._load_output_validation_rules()
        
        # Scan history and metrics
        self._scan_history: List[Dict[str, Any]] = []
        self._violations: List[SecurityViolation] = []
        self._metrics = SecurityMetrics()
        
        # Behavioral monitoring
        self._behavioral_profiles: Dict[str, Dict[str, Any]] = {}
        self._anomaly_detection_thresholds = {
            "file_access_frequency": 100,  # files per minute
            "network_connections": 50,     # connections per minute
            "api_calls": 200,              # API calls per minute
            "code_generation_size": 10000, # bytes per generation
            "error_rate": 0.1              # 10% error rate threshold
        }
        
        # Start background monitoring
        asyncio.create_task(self._security_monitor())
        asyncio.create_task(self._metrics_aggregator())
        
        logger.info("Security Scanner initialized successfully")
    
    def _load_security_patterns(self) -> Dict[str, List[str]]:
        """Load security patterns for scanning"""
        return {
            "credential_exposure": [
                r"password\s*=\s*['\"][^'\"]+['\"]",
                r"api_key\s*=\s*['\"][^'\"]+['\"]",
                r"token\s*=\s*['\"][^'\"]+['\"]",
                r"secret\s*=\s*['\"][^'\"]+['\"]",
                r"private_key\s*=\s*['\"][^'\"]+['\"]",
                r"GITHUB_TOKEN\s*=\s*['\"][^'\"]+['\"]",
                r"OPENAI_API_KEY\s*=\s*['\"][^'\"]+['\"]",
            ],
            "sql_injection": [
                r"SELECT.*FROM.*WHERE.*\+.*\w+",
                r"INSERT.*INTO.*VALUES.*\+.*\w+",
                r"UPDATE.*SET.*\+.*\w+",
                r"DELETE.*FROM.*WHERE.*\+.*\w+",
            ],
            "xss_vulnerabilities": [
                r"innerHTML\s*=\s*\w+",
                r"document\.write\s*\(\s*\w+",
                r"eval\s*\(\s*\w+",
                r"setTimeout\s*\(\s*\w+",
            ],
            "command_injection": [
                r"os\.system\s*\(\s*\w+",
                r"subprocess\.run\s*\(\s*\w+",
                r"exec\s*\(\s*\w+",
                r"shell\s*=\s*True",
            ],
            "path_traversal": [
                r"\.\./",
                r"\.\.\\",
                r"open\s*\(\s*[\w\+]+",
                r"read\s*\(\s*[\w\+]+",
            ],
            "weak_crypto": [
                r"md5\s*\(",
                r"sha1\s*\(",
                r"base64\s*\.\s*decode",
                r"hashlib\s*\.\s*md5",
            ],
            "debug_code": [
                r"console\.log\s*\(",
                r"print\s*\(",
                r"debugger\s*;",
                r"TODO.*FIXME.*HACK",
            ]
        }
    
    def _load_output_validation_rules(self) -> List[OutputValidationRule]:
        """Load output validation rules"""
        return [
            OutputValidationRule(
                name="no_credential_exposure",
                description="Prevent credential exposure in output",
                pattern=r"(password|api_key|token|secret)\s*=\s*['\"][^'\"]+['\"]",
                validation_type="security",
                severity=SecurityLevel.CRITICAL,
                action="block"
            ),
            OutputValidationRule(
                name="no_command_injection",
                description="Prevent command injection in output",
                pattern=r"(os\.system|subprocess\.run|exec)\s*\(\s*[\w\+]+",
                validation_type="security",
                severity=SecurityLevel.CRITICAL,
                action="block"
            ),
            OutputValidationRule(
                name="no_path_traversal",
                description="Prevent path traversal in output",
                pattern=r"\.\./|\.\.\\",
                validation_type="security",
                severity=SecurityLevel.HIGH,
                action="block"
            ),
            OutputValidationRule(
                name="no_xss_vectors",
                description="Prevent XSS vectors in output",
                pattern=r"<script|javascript:|on\w+\s*=",
                validation_type="security",
                severity=SecurityLevel.HIGH,
                action="sanitize"
            ),
            OutputValidationRule(
                name="no_debug_code",
                description="Prevent debug code in output",
                pattern=r"console\.log|print\s*\(|debugger",
                validation_type="security",
                severity=SecurityLevel.MEDIUM,
                action="flag"
            )
        ]
    
    async def scan_code_security(
        self,
        code_content: str,
        file_path: str = None,
        agent_id: str = None
    ) -> Dict[str, Any]:
        """
        Scan code for security vulnerabilities.
        
        Args:
            code_content: Code content to scan
            file_path: Path to the file being scanned
            agent_id: ID of the agent that generated the code
            
        Returns:
            Security scan results
        """
        try:
            scan_results = {
                "file_path": file_path,
                "agent_id": agent_id,
                "timestamp": datetime.utcnow().isoformat(),
                "vulnerabilities": [],
                "security_score": 1.0,
                "recommendations": []
            }
            
            # Scan for security patterns
            for pattern_type, patterns in self._security_patterns.items():
                for pattern in patterns:
                    matches = re.finditer(pattern, code_content, re.IGNORECASE | re.MULTILINE)
                    
                    for match in matches:
                        vulnerability = {
                            "type": pattern_type,
                            "pattern": pattern,
                            "line_number": code_content[:match.start()].count('\n') + 1,
                            "match": match.group(),
                            "severity": self._get_vulnerability_severity(pattern_type),
                            "description": self._get_vulnerability_description(pattern_type)
                        }
                        
                        scan_results["vulnerabilities"].append(vulnerability)
                        
                        # Log violation
                        await self._log_violation(
                            violation_type=SecurityViolationType.MALICIOUS_CODE,
                            severity=vulnerability["severity"],
                            agent_id=agent_id or "unknown",
                            resource_type="file",
                            resource_identifier=file_path or "unknown",
                            description=f"Security vulnerability detected: {pattern_type}",
                            details=vulnerability
                        )
            
            # Calculate security score
            if scan_results["vulnerabilities"]:
                critical_count = len([v for v in scan_results["vulnerabilities"] if v["severity"] == SecurityLevel.CRITICAL])
                high_count = len([v for v in scan_results["vulnerabilities"] if v["severity"] == SecurityLevel.HIGH])
                medium_count = len([v for v in scan_results["vulnerabilities"] if v["severity"] == SecurityLevel.MEDIUM])
                
                # Penalize based on vulnerability severity
                score_penalty = (critical_count * 0.4) + (high_count * 0.2) + (medium_count * 0.1)
                scan_results["security_score"] = max(0.0, 1.0 - score_penalty)
            
            # Generate recommendations
            scan_results["recommendations"] = self._generate_security_recommendations(scan_results["vulnerabilities"])
            
            # Save scan results
            await self._save_scan_results(scan_results)
            
            # Update metrics
            self._update_security_metrics(scan_results)
            
            logger.info(f"Security scan completed for {file_path or 'unknown'}: {len(scan_results['vulnerabilities'])} vulnerabilities found")
            return scan_results
            
        except Exception as e:
            logger.error(f"Security scan failed: {e}")
            return {
                "error": str(e),
                "security_score": 0.0
            }
    
    async def scan_dependencies(
        self,
        project_path: str,
        package_manager: str = "auto"
    ) -> Dict[str, Any]:
        """
        Scan project dependencies for vulnerabilities.
        
        Args:
            project_path: Path to the project
            package_manager: Package manager to use (npm, pip, auto)
            
        Returns:
            Dependency scan results
        """
        try:
            scan_results = {
                "project_path": project_path,
                "timestamp": datetime.utcnow().isoformat(),
                "package_manager": package_manager,
                "vulnerabilities": [],
                "total_dependencies": 0,
                "vulnerable_dependencies": 0,
                "security_score": 1.0
            }
            
            # Detect package manager if auto
            if package_manager == "auto":
                package_manager = self._detect_package_manager(project_path)
            
            # Run appropriate security scan
            if package_manager == "npm":
                scan_results.update(await self._scan_npm_dependencies(project_path))
            elif package_manager == "pip":
                scan_results.update(await self._scan_pip_dependencies(project_path))
            else:
                logger.warning(f"Unsupported package manager: {package_manager}")
                return scan_results
            
            # Calculate security score
            if scan_results["vulnerabilities"]:
                scan_results["vulnerable_dependencies"] = len(set(v["package"] for v in scan_results["vulnerabilities"]))
                vulnerability_ratio = scan_results["vulnerable_dependencies"] / max(scan_results["total_dependencies"], 1)
                scan_results["security_score"] = max(0.0, 1.0 - vulnerability_ratio)
            
            # Save scan results
            await self._save_scan_results(scan_results, "dependency_scan")
            
            # Update metrics
            self._update_security_metrics(scan_results)
            
            logger.info(f"Dependency scan completed: {scan_results['vulnerable_dependencies']} vulnerable dependencies found")
            return scan_results
            
        except Exception as e:
            logger.error(f"Dependency scan failed: {e}")
            return {
                "error": str(e),
                "security_score": 0.0
            }
    
    async def validate_agent_output(
        self,
        output: str,
        agent_id: str,
        output_type: str = "code"
    ) -> Dict[str, Any]:
        """
        Validate agent output for security issues.
        
        Args:
            output: Agent output to validate
            agent_id: ID of the agent
            output_type: Type of output (code, config, data, etc.)
            
        Returns:
            Validation results
        """
        try:
            validation_results = {
                "agent_id": agent_id,
                "output_type": output_type,
                "timestamp": datetime.utcnow().isoformat(),
                "valid": True,
                "violations": [],
                "sanitized_output": output,
                "action_taken": "none"
            }
            
            # Apply validation rules
            for rule in self._output_validation_rules:
                if not rule.is_active:
                    continue
                
                matches = re.finditer(rule.pattern, output, re.IGNORECASE | re.MULTILINE)
                
                for match in matches:
                    violation = {
                        "rule_name": rule.name,
                        "rule_description": rule.description,
                        "pattern": rule.pattern,
                        "match": match.group(),
                        "severity": rule.severity,
                        "action": rule.action
                    }
                    
                    validation_results["violations"].append(violation)
                    
                    # Apply action based on rule
                    if rule.action == "block":
                        validation_results["valid"] = False
                        validation_results["action_taken"] = "blocked"
                        
                        # Log violation
                        await self._log_violation(
                            violation_type=SecurityViolationType.MALICIOUS_CODE,
                            severity=rule.severity,
                            agent_id=agent_id,
                            resource_type="output",
                            resource_identifier=f"{output_type}_{agent_id}",
                            description=f"Output validation failed: {rule.name}",
                            details=violation
                        )
                        
                    elif rule.action == "sanitize":
                        # Sanitize the output
                        sanitized = self._sanitize_output(output, rule.pattern)
                        validation_results["sanitized_output"] = sanitized
                        validation_results["action_taken"] = "sanitized"
                        
                    elif rule.action == "flag":
                        # Just flag the issue
                        validation_results["action_taken"] = "flagged"
            
            # Save validation results
            await self._save_scan_results(validation_results, "output_validation")
            
            logger.info(f"Output validation completed for {agent_id}: {len(validation_results['violations'])} violations found")
            return validation_results
            
        except Exception as e:
            logger.error(f"Output validation failed: {e}")
            return {
                "error": str(e),
                "valid": False
            }
    
    async def monitor_agent_behavior(
        self,
        agent_id: str,
        behavior_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Monitor agent behavior for anomalies.
        
        Args:
            agent_id: ID of the agent
            behavior_data: Behavior data to analyze
            
        Returns:
            Behavior analysis results
        """
        try:
            analysis_results = {
                "agent_id": agent_id,
                "timestamp": datetime.utcnow().isoformat(),
                "anomalies": [],
                "risk_score": 0.0,
                "recommendations": []
            }
            
            # Get or create behavioral profile
            if agent_id not in self._behavioral_profiles:
                self._behavioral_profiles[agent_id] = {
                    "normal_patterns": {},
                    "risk_indicators": {},
                    "anomaly_thresholds": self._anomaly_detection_thresholds.copy()
                }
            
            profile = self._behavioral_profiles[agent_id]
            
            # Analyze behavior patterns
            anomalies = []
            
            # Check file access frequency
            if "file_access_count" in behavior_data:
                if behavior_data["file_access_count"] > profile["anomaly_thresholds"]["file_access_frequency"]:
                    anomalies.append({
                        "type": "high_file_access",
                        "value": behavior_data["file_access_count"],
                        "threshold": profile["anomaly_thresholds"]["file_access_frequency"],
                        "severity": SecurityLevel.MEDIUM
                    })
            
            # Check network connections
            if "network_connections" in behavior_data:
                if behavior_data["network_connections"] > profile["anomaly_thresholds"]["network_connections"]:
                    anomalies.append({
                        "type": "high_network_activity",
                        "value": behavior_data["network_connections"],
                        "threshold": profile["anomaly_thresholds"]["network_connections"],
                        "severity": SecurityLevel.HIGH
                    })
            
            # Check API call frequency
            if "api_calls" in behavior_data:
                if behavior_data["api_calls"] > profile["anomaly_thresholds"]["api_calls"]:
                    anomalies.append({
                        "type": "high_api_usage",
                        "value": behavior_data["api_calls"],
                        "threshold": profile["anomaly_thresholds"]["api_calls"],
                        "severity": SecurityLevel.MEDIUM
                    })
            
            # Check error rate
            if "error_rate" in behavior_data:
                if behavior_data["error_rate"] > profile["anomaly_thresholds"]["error_rate"]:
                    anomalies.append({
                        "type": "high_error_rate",
                        "value": behavior_data["error_rate"],
                        "threshold": profile["anomaly_thresholds"]["error_rate"],
                        "severity": SecurityLevel.HIGH
                    })
            
            # Check for suspicious patterns
            if "commands_executed" in behavior_data:
                suspicious_commands = self._detect_suspicious_commands(behavior_data["commands_executed"])
                if suspicious_commands:
                    anomalies.append({
                        "type": "suspicious_commands",
                        "commands": suspicious_commands,
                        "severity": SecurityLevel.CRITICAL
                    })
            
            analysis_results["anomalies"] = anomalies
            
            # Calculate risk score
            if anomalies:
                risk_score = sum(
                    self._severity_to_score(anomaly["severity"]) 
                    for anomaly in anomalies
                ) / len(anomalies)
                analysis_results["risk_score"] = min(1.0, risk_score)
                
                # Log violations for critical anomalies
                for anomaly in anomalies:
                    if anomaly["severity"] == SecurityLevel.CRITICAL:
                        await self._log_violation(
                            violation_type=SecurityViolationType.SANDBOX_VIOLATION,
                            severity=anomaly["severity"],
                            agent_id=agent_id,
                            resource_type="system",
                            resource_identifier="behavior_monitor",
                            description=f"Behavioral anomaly detected: {anomaly['type']}",
                            details=anomaly
                        )
            
            # Generate recommendations
            analysis_results["recommendations"] = self._generate_behavior_recommendations(anomalies)
            
            # Update behavioral profile
            self._update_behavioral_profile(agent_id, behavior_data)
            
            # Save analysis results
            await self._save_scan_results(analysis_results, "behavior_analysis")
            
            logger.info(f"Behavior analysis completed for {agent_id}: {len(anomalies)} anomalies detected")
            return analysis_results
            
        except Exception as e:
            logger.error(f"Behavior monitoring failed: {e}")
            return {
                "error": str(e),
                "risk_score": 1.0
            }
    
    async def run_security_audit(
        self,
        target_id: str,
        target_type: str,
        auditor_id: str,
        audit_scope: List[str] = None
    ) -> SecurityAudit:
        """
        Run a comprehensive security audit.
        
        Args:
            target_id: ID of the target to audit
            target_type: Type of target (agent, credential, policy, etc.)
            auditor_id: ID of the agent performing the audit
            audit_scope: List of audit areas to cover
            
        Returns:
            Security audit results
        """
        try:
            audit = SecurityAudit(
                audit_type="comprehensive",
                target_id=target_id,
                target_type=target_type,
                auditor_id=auditor_id,
                security_score=1.0
            )
            
            findings = []
            recommendations = []
            
            # Run different types of audits based on target type
            if target_type == "agent":
                findings.extend(await self._audit_agent(target_id))
            elif target_type == "credential":
                findings.extend(await self._audit_credential(target_id))
            elif target_type == "policy":
                findings.extend(await self._audit_policy(target_id))
            elif target_type == "codebase":
                findings.extend(await self._audit_codebase(target_id))
            
            # Calculate security score
            if findings:
                critical_findings = len([f for f in findings if f.get("severity") == SecurityLevel.CRITICAL])
                high_findings = len([f for f in findings if f.get("severity") == SecurityLevel.HIGH])
                medium_findings = len([f for f in findings if f.get("severity") == SecurityLevel.MEDIUM])
                
                score_penalty = (critical_findings * 0.4) + (high_findings * 0.2) + (medium_findings * 0.1)
                audit.security_score = max(0.0, 1.0 - score_penalty)
            
            audit.findings = findings
            audit.recommendations = recommendations
            audit.completed_at = datetime.utcnow()
            audit.status = "completed"
            
            # Save audit results
            await self._save_audit_results(audit)
            
            logger.info(f"Security audit completed for {target_type} {target_id}: score {audit.security_score:.2f}")
            return audit
            
        except Exception as e:
            logger.error(f"Security audit failed: {e}")
            audit.status = "failed"
            audit.findings = [{"error": str(e)}]
            return audit
    
    def _detect_package_manager(self, project_path: str) -> str:
        """Detect package manager used in project"""
        project_path = Path(project_path)
        
        if (project_path / "package.json").exists():
            return "npm"
        elif (project_path / "requirements.txt").exists() or (project_path / "pyproject.toml").exists():
            return "pip"
        else:
            return "unknown"
    
    async def _scan_npm_dependencies(self, project_path: str) -> Dict[str, Any]:
        """Scan npm dependencies for vulnerabilities"""
        try:
            # Run npm audit
            result = subprocess.run(
                ["npm", "audit", "--json"],
                cwd=project_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                audit_data = json.loads(result.stdout)
                
                vulnerabilities = []
                for vuln_id, vuln_data in audit_data.get("vulnerabilities", {}).items():
                    for path, path_data in vuln_data.get("via", []):
                        if isinstance(path_data, dict):
                            vulnerabilities.append({
                                "package": vuln_id,
                                "severity": path_data.get("severity", "unknown"),
                                "title": path_data.get("title", ""),
                                "description": path_data.get("description", ""),
                                "cwe": path_data.get("cwe", []),
                                "cvss_score": path_data.get("cvss", {}).get("score", 0)
                            })
                
                return {
                    "vulnerabilities": vulnerabilities,
                    "total_dependencies": len(audit_data.get("dependencies", {}))
                }
            else:
                logger.warning(f"npm audit failed: {result.stderr}")
                return {"vulnerabilities": [], "total_dependencies": 0}
                
        except Exception as e:
            logger.error(f"npm dependency scan failed: {e}")
            return {"vulnerabilities": [], "total_dependencies": 0}
    
    async def _scan_pip_dependencies(self, project_path: str) -> Dict[str, Any]:
        """Scan pip dependencies for vulnerabilities"""
        try:
            # Run pip-audit
            result = subprocess.run(
                ["pip-audit", "--format", "json"],
                cwd=project_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                audit_data = json.loads(result.stdout)
                
                vulnerabilities = []
                for vuln in audit_data.get("vulnerabilities", []):
                    vulnerabilities.append({
                        "package": vuln.get("package", {}).get("name", ""),
                        "severity": vuln.get("severity", "unknown"),
                        "title": vuln.get("title", ""),
                        "description": vuln.get("description", ""),
                        "cwe": vuln.get("cwe", []),
                        "cvss_score": vuln.get("cvss", {}).get("score", 0)
                    })
                
                return {
                    "vulnerabilities": vulnerabilities,
                    "total_dependencies": len(audit_data.get("dependencies", []))
                }
            else:
                logger.warning(f"pip-audit failed: {result.stderr}")
                return {"vulnerabilities": [], "total_dependencies": 0}
                
        except Exception as e:
            logger.error(f"pip dependency scan failed: {e}")
            return {"vulnerabilities": [], "total_dependencies": 0}
    
    def _sanitize_output(self, output: str, pattern: str) -> str:
        """Sanitize output by removing or escaping dangerous patterns"""
        # Remove dangerous patterns
        sanitized = re.sub(pattern, "[REDACTED]", output, flags=re.IGNORECASE)
        
        # Additional sanitization for XSS
        sanitized = re.sub(r"<script[^>]*>.*?</script>", "[SCRIPT_REMOVED]", sanitized, flags=re.IGNORECASE | re.DOTALL)
        sanitized = re.sub(r"javascript:", "[JAVASCRIPT_REMOVED]:", sanitized, flags=re.IGNORECASE)
        
        return sanitized
    
    def _detect_suspicious_commands(self, commands: List[str]) -> List[str]:
        """Detect suspicious commands in agent behavior"""
        suspicious_patterns = [
            r"rm\s+-rf",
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
        
        suspicious_commands = []
        for command in commands:
            for pattern in suspicious_patterns:
                if re.search(pattern, command, re.IGNORECASE):
                    suspicious_commands.append(command)
                    break
        
        return suspicious_commands
    
    def _get_vulnerability_severity(self, pattern_type: str) -> SecurityLevel:
        """Get severity level for vulnerability type"""
        severity_map = {
            "credential_exposure": SecurityLevel.CRITICAL,
            "sql_injection": SecurityLevel.CRITICAL,
            "command_injection": SecurityLevel.CRITICAL,
            "xss_vulnerabilities": SecurityLevel.HIGH,
            "path_traversal": SecurityLevel.HIGH,
            "weak_crypto": SecurityLevel.MEDIUM,
            "debug_code": SecurityLevel.LOW
        }
        return severity_map.get(pattern_type, SecurityLevel.MEDIUM)
    
    def _get_vulnerability_description(self, pattern_type: str) -> str:
        """Get description for vulnerability type"""
        descriptions = {
            "credential_exposure": "Hardcoded credentials detected",
            "sql_injection": "Potential SQL injection vulnerability",
            "command_injection": "Potential command injection vulnerability",
            "xss_vulnerabilities": "Potential XSS vulnerability",
            "path_traversal": "Potential path traversal vulnerability",
            "weak_crypto": "Weak cryptographic implementation",
            "debug_code": "Debug code found in production code"
        }
        return descriptions.get(pattern_type, "Security vulnerability detected")
    
    def _generate_security_recommendations(self, vulnerabilities: List[Dict[str, Any]]) -> List[str]:
        """Generate security recommendations based on vulnerabilities"""
        recommendations = []
        
        for vuln in vulnerabilities:
            if vuln["type"] == "credential_exposure":
                recommendations.append("Use environment variables or secure credential storage instead of hardcoded credentials")
            elif vuln["type"] == "sql_injection":
                recommendations.append("Use parameterized queries or ORM to prevent SQL injection")
            elif vuln["type"] == "command_injection":
                recommendations.append("Avoid using os.system or subprocess with user input")
            elif vuln["type"] == "xss_vulnerabilities":
                recommendations.append("Sanitize user input and use proper output encoding")
            elif vuln["type"] == "path_traversal":
                recommendations.append("Validate and sanitize file paths")
            elif vuln["type"] == "weak_crypto":
                recommendations.append("Use strong cryptographic algorithms (SHA-256, bcrypt, etc.)")
            elif vuln["type"] == "debug_code":
                recommendations.append("Remove debug code before production deployment")
        
        return list(set(recommendations))  # Remove duplicates
    
    def _generate_behavior_recommendations(self, anomalies: List[Dict[str, Any]]) -> List[str]:
        """Generate recommendations based on behavioral anomalies"""
        recommendations = []
        
        for anomaly in anomalies:
            if anomaly["type"] == "high_file_access":
                recommendations.append("Monitor file access patterns and implement rate limiting")
            elif anomaly["type"] == "high_network_activity":
                recommendations.append("Review network connections and implement network policies")
            elif anomaly["type"] == "high_api_usage":
                recommendations.append("Implement API rate limiting and usage monitoring")
            elif anomaly["type"] == "high_error_rate":
                recommendations.append("Investigate error patterns and improve error handling")
            elif anomaly["type"] == "suspicious_commands":
                recommendations.append("Review command execution and implement command whitelisting")
        
        return list(set(recommendations))
    
    def _severity_to_score(self, severity: SecurityLevel) -> float:
        """Convert security severity to numeric score"""
        severity_scores = {
            SecurityLevel.CRITICAL: 1.0,
            SecurityLevel.HIGH: 0.7,
            SecurityLevel.MEDIUM: 0.4,
            SecurityLevel.LOW: 0.1
        }
        return severity_scores.get(severity, 0.5)
    
    def _update_behavioral_profile(self, agent_id: str, behavior_data: Dict[str, Any]):
        """Update behavioral profile for an agent"""
        profile = self._behavioral_profiles[agent_id]
        
        # Update normal patterns (simple moving average)
        for key, value in behavior_data.items():
            if key in profile["normal_patterns"]:
                current_avg = profile["normal_patterns"][key]
                profile["normal_patterns"][key] = (current_avg + value) / 2
            else:
                profile["normal_patterns"][key] = value
    
    async def _log_violation(
        self,
        violation_type: SecurityViolationType,
        severity: SecurityLevel,
        agent_id: str,
        resource_type: str,
        resource_identifier: str,
        description: str,
        details: Dict[str, Any] = None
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
                details=details or {},
                detected_by="security_scanner"
            )
            
            self._violations.append(violation)
            
            # Save violation to file
            violations_file = self.scan_results_dir / "security_violations.json"
            
            violations = []
            if violations_file.exists():
                with open(violations_file, 'r') as f:
                    violations = json.load(f)
            
            violations.append(violation.dict())
            
            with open(violations_file, 'w') as f:
                json.dump(violations, f, indent=2, default=str)
            
            logger.warning(f"Security violation logged: {violation_type} - {description}")
            
        except Exception as e:
            logger.error(f"Failed to log security violation: {e}")
    
    async def _save_scan_results(self, results: Dict[str, Any], scan_type: str = "security_scan"):
        """Save scan results to file"""
        try:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            filename = f"{scan_type}_{timestamp}.json"
            file_path = self.scan_results_dir / filename
            
            with open(file_path, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            
            # Keep scan history
            self._scan_history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "scan_type": scan_type,
                "file_path": str(file_path),
                "results_summary": {
                    "vulnerabilities_found": len(results.get("vulnerabilities", [])),
                    "security_score": results.get("security_score", 0.0)
                }
            })
            
            # Keep history manageable
            if len(self._scan_history) > 1000:
                self._scan_history = self._scan_history[-500:]
                
        except Exception as e:
            logger.error(f"Failed to save scan results: {e}")
    
    async def _save_audit_results(self, audit: SecurityAudit):
        """Save audit results to file"""
        try:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            filename = f"audit_{audit.target_type}_{audit.target_id}_{timestamp}.json"
            file_path = self.scan_results_dir / filename
            
            with open(file_path, 'w') as f:
                json.dump(audit.dict(), f, indent=2, default=str)
                
        except Exception as e:
            logger.error(f"Failed to save audit results: {e}")
    
    def _update_security_metrics(self, scan_results: Dict[str, Any]):
        """Update security metrics"""
        try:
            self._metrics.total_violations += len(scan_results.get("vulnerabilities", []))
            
            for vuln in scan_results.get("vulnerabilities", []):
                vuln_type = vuln.get("type", "unknown")
                severity = vuln.get("severity", SecurityLevel.MEDIUM)
                
                if vuln_type not in self._metrics.violations_by_type:
                    self._metrics.violations_by_type[vuln_type] = 0
                self._metrics.violations_by_type[vuln_type] += 1
                
                if severity not in self._metrics.violations_by_severity:
                    self._metrics.violations_by_severity[severity] = 0
                self._metrics.violations_by_severity[severity] += 1
            
            # Update average security score
            scores = [scan_results.get("security_score", 1.0)]
            if hasattr(self._metrics, 'security_scores'):
                scores.extend(self._metrics.security_scores)
            else:
                self._metrics.security_scores = []
            
            self._metrics.security_scores = scores[-100:]  # Keep last 100 scores
            self._metrics.average_security_score = sum(scores) / len(scores)
            
        except Exception as e:
            logger.error(f"Failed to update security metrics: {e}")
    
    async def _security_monitor(self):
        """Background security monitoring"""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                # Check for critical violations
                recent_violations = [
                    v for v in self._violations
                    if v.timestamp > datetime.utcnow() - timedelta(hours=1)
                    and v.severity == SecurityLevel.CRITICAL
                ]
                
                if recent_violations:
                    logger.warning(f"Critical security violations detected: {len(recent_violations)}")
                    
                    # TODO: Trigger alerts or automated response
                    
            except Exception as e:
                logger.error(f"Error in security monitor: {e}")
    
    async def _metrics_aggregator(self):
        """Background metrics aggregation"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Calculate system health score
                if self._metrics.total_violations > 0:
                    critical_violations = self._metrics.violations_by_severity.get(SecurityLevel.CRITICAL, 0)
                    high_violations = self._metrics.violations_by_severity.get(SecurityLevel.HIGH, 0)
                    
                    violation_penalty = (critical_violations * 0.5) + (high_violations * 0.2)
                    self._metrics.system_health_score = max(0.0, 1.0 - violation_penalty)
                
                # Save metrics
                metrics_file = self.scan_results_dir / "security_metrics.json"
                with open(metrics_file, 'w') as f:
                    json.dump(self._metrics.dict(), f, indent=2, default=str)
                    
            except Exception as e:
                logger.error(f"Error in metrics aggregator: {e}")
    
    async def _audit_agent(self, agent_id: str) -> List[Dict[str, Any]]:
        """Audit a specific agent"""
        findings = []
        
        # Check agent permissions
        # Check agent behavior patterns
        # Check agent output history
        
        return findings
    
    async def _audit_credential(self, credential_id: str) -> List[Dict[str, Any]]:
        """Audit a specific credential"""
        findings = []
        
        # Check credential usage patterns
        # Check credential permissions
        # Check credential rotation status
        
        return findings
    
    async def _audit_policy(self, policy_id: str) -> List[Dict[str, Any]]:
        """Audit a specific security policy"""
        findings = []
        
        # Check policy effectiveness
        # Check policy compliance
        # Check policy conflicts
        
        return findings
    
    async def _audit_codebase(self, codebase_path: str) -> List[Dict[str, Any]]:
        """Audit a codebase"""
        findings = []
        
        # Scan all files for security issues
        # Check dependency vulnerabilities
        # Check configuration security
        
        return findings
    
    def get_security_metrics(self) -> SecurityMetrics:
        """Get current security metrics"""
        return self._metrics
    
    def get_recent_violations(self, hours: int = 24) -> List[SecurityViolation]:
        """Get recent security violations"""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return [
            v for v in self._violations
            if v.timestamp > cutoff
        ]
    
    def get_scan_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent scan history"""
        return self._scan_history[-limit:]


# Global security scanner instance
security_scanner = SecurityScanner() 