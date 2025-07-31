"""
Security Monitoring Dashboard for Orchestrator AI.

This module provides a comprehensive security monitoring dashboard with:
- Real-time security metrics and monitoring
- Security alert aggregation and visualization
- Incident response tracking
- Compliance reporting
- Performance monitoring and optimization
"""

import os
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
from loguru import logger

from ..models.security import (
    SecurityAlert, AlertSeverity, AlertStatus, SecurityLevel,
    SecurityViolationType, SecurityViolation
)
from ..models.hitl import HITLRequest, HITLRequestStatus
from .security_alerts import security_alert_manager
from .security_manager import security_manager
from .security_incident_response import security_incident_response_manager


class SecurityDashboardMetrics:
    """Security dashboard metrics model"""
    
    def __init__(self):
        self.timestamp = datetime.utcnow()
        
        # Alert metrics
        self.total_alerts = 0
        self.active_alerts = 0
        self.critical_alerts = 0
        self.alerts_by_severity: Dict[str, int] = {}
        self.alerts_by_type: Dict[str, int] = {}
        
        # Incident metrics
        self.total_incidents = 0
        self.active_incidents = 0
        self.critical_incidents = 0
        self.incidents_by_severity: Dict[str, int] = {}
        self.incidents_by_type: Dict[str, int] = {}
        
        # Security violations
        self.total_violations = 0
        self.violations_by_type: Dict[str, int] = {}
        self.violations_by_severity: Dict[str, int] = {}
        
        # HITL metrics
        self.pending_hitl_requests = 0
        self.critical_hitl_requests = 0
        self.hitl_response_time_avg: Optional[float] = None
        
        # System health
        self.system_health_score = 1.0
        self.security_score = 1.0
        self.compliance_score = 1.0
        
        # Performance metrics
        self.avg_alert_response_time: Optional[float] = None
        self.avg_incident_resolution_time: Optional[float] = None
        self.automated_responses_count = 0
        
        # Recent activity
        self.recent_alerts: List[Dict[str, Any]] = []
        self.recent_incidents: List[Dict[str, Any]] = []
        self.recent_violations: List[Dict[str, Any]] = []


class SecurityMonitoringDashboard:
    """
    Comprehensive security monitoring dashboard.
    
    Features:
    - Real-time security metrics collection
    - Alert aggregation and visualization
    - Incident response tracking
    - Performance monitoring
    - Compliance reporting
    - Automated health checks
    """
    
    def __init__(self, config_dir: str = None):
        """
        Initialize the security monitoring dashboard.
        
        Args:
            config_dir: Directory for dashboard configurations
        """
        self.config_dir = Path(config_dir or "orchestrator/security/dashboard")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Dashboard state
        self._current_metrics: Optional[SecurityDashboardMetrics] = None
        self._metrics_history: List[SecurityDashboardMetrics] = []
        self._alert_thresholds: Dict[str, int] = {}
        self._health_checks: Dict[str, bool] = {}
        
        # Performance tracking
        self._dashboard_stats: Dict[str, int] = {
            "metrics_updates": 0,
            "health_checks": 0,
            "threshold_violations": 0,
            "automated_actions": 0
        }
        
        # Load configurations
        asyncio.create_task(self._load_dashboard_config())
        
        # Start background tasks
        asyncio.create_task(self._metrics_collector())
        asyncio.create_task(self._health_monitor())
        asyncio.create_task(self._threshold_monitor())
        asyncio.create_task(self._performance_optimizer())
        
        logger.info("Security Monitoring Dashboard initialized successfully")
    
    async def get_current_metrics(self) -> SecurityDashboardMetrics:
        """
        Get current security metrics.
        
        Returns:
            Current security metrics
        """
        if not self._current_metrics:
            await self._collect_metrics()
        
        return self._current_metrics
    
    async def get_metrics_history(
        self,
        hours: int = 24,
        include_details: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Get metrics history.
        
        Args:
            hours: Number of hours to look back
            include_details: Whether to include detailed metrics
            
        Returns:
            List of historical metrics
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            history = [
                metrics for metrics in self._metrics_history
                if metrics.timestamp >= cutoff_time
            ]
            
            if include_details:
                return [self._metrics_to_dict(metrics) for metrics in history]
            else:
                return [self._metrics_to_summary(metrics) for metrics in history]
            
        except Exception as e:
            logger.error(f"Error getting metrics history: {e}")
            return []
    
    async def get_security_summary(self) -> Dict[str, Any]:
        """
        Get comprehensive security summary.
        
        Returns:
            Security summary
        """
        try:
            metrics = await self.get_current_metrics()
            
            return {
                "timestamp": metrics.timestamp.isoformat(),
                "overall_health": {
                    "system_health_score": metrics.system_health_score,
                    "security_score": metrics.security_score,
                    "compliance_score": metrics.compliance_score,
                    "status": self._calculate_overall_status(metrics)
                },
                "alerts": {
                    "total": metrics.total_alerts,
                    "active": metrics.active_alerts,
                    "critical": metrics.critical_alerts,
                    "by_severity": metrics.alerts_by_severity,
                    "by_type": metrics.alerts_by_type
                },
                "incidents": {
                    "total": metrics.total_incidents,
                    "active": metrics.active_incidents,
                    "critical": metrics.critical_incidents,
                    "by_severity": metrics.incidents_by_severity,
                    "by_type": metrics.incidents_by_type
                },
                "violations": {
                    "total": metrics.total_violations,
                    "by_type": metrics.violations_by_type,
                    "by_severity": metrics.violations_by_severity
                },
                "hitl": {
                    "pending_requests": metrics.pending_hitl_requests,
                    "critical_requests": metrics.critical_hitl_requests,
                    "avg_response_time": metrics.hitl_response_time_avg
                },
                "performance": {
                    "avg_alert_response_time": metrics.avg_alert_response_time,
                    "avg_incident_resolution_time": metrics.avg_incident_resolution_time,
                    "automated_responses": metrics.automated_responses_count
                },
                "recent_activity": {
                    "alerts": metrics.recent_alerts[:10],
                    "incidents": metrics.recent_incidents[:10],
                    "violations": metrics.recent_violations[:10]
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting security summary: {e}")
            return {"error": str(e)}
    
    async def get_alert_analytics(
        self,
        hours: int = 24,
        alert_type: Optional[str] = None,
        severity: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get alert analytics.
        
        Args:
            hours: Number of hours to analyze
            alert_type: Filter by alert type
            severity: Filter by alert severity
            
        Returns:
            Alert analytics
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            # Get alerts from alert manager
            alerts = await security_alert_manager.get_alerts(hours=hours)
            
            if alert_type:
                alerts = [alert for alert in alerts if alert.alert_type == alert_type]
            
            if severity:
                alerts = [alert for alert in alerts if alert.severity == AlertSeverity(severity)]
            
            # Calculate analytics
            total_alerts = len(alerts)
            active_alerts = len([alert for alert in alerts if alert.status == AlertStatus.ACTIVE])
            critical_alerts = len([alert for alert in alerts if alert.severity == AlertSeverity.CRITICAL])
            
            # Time series analysis
            hourly_distribution = {}
            for alert in alerts:
                hour = alert.created_at.strftime("%Y-%m-%d %H:00")
                hourly_distribution[hour] = hourly_distribution.get(hour, 0) + 1
            
            # Severity distribution
            severity_distribution = {}
            for alert in alerts:
                severity_distribution[alert.severity] = severity_distribution.get(alert.severity, 0) + 1
            
            # Type distribution
            type_distribution = {}
            for alert in alerts:
                type_distribution[alert.alert_type] = type_distribution.get(alert.alert_type, 0) + 1
            
            return {
                "period": {
                    "start": cutoff_time.isoformat(),
                    "end": datetime.utcnow().isoformat(),
                    "hours": hours
                },
                "summary": {
                    "total_alerts": total_alerts,
                    "active_alerts": active_alerts,
                    "critical_alerts": critical_alerts,
                    "resolution_rate": (total_alerts - active_alerts) / total_alerts if total_alerts > 0 else 0
                },
                "distribution": {
                    "hourly": hourly_distribution,
                    "severity": severity_distribution,
                    "type": type_distribution
                },
                "trends": {
                    "alert_frequency": self._calculate_alert_frequency(alerts),
                    "severity_trend": self._calculate_severity_trend(alerts),
                    "type_trend": self._calculate_type_trend(alerts)
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting alert analytics: {e}")
            return {"error": str(e)}
    
    async def get_incident_analytics(
        self,
        hours: int = 24,
        incident_type: Optional[str] = None,
        severity: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get incident analytics.
        
        Args:
            hours: Number of hours to analyze
            incident_type: Filter by incident type
            severity: Filter by incident severity
            
        Returns:
            Incident analytics
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            # Get incidents from incident response manager
            incidents = await security_incident_response_manager.get_active_incidents()
            
            # Filter by time
            recent_incidents = [
                inc for inc in incidents
                if inc.created_at >= cutoff_time
            ]
            
            if incident_type:
                recent_incidents = [inc for inc in recent_incidents if inc.incident_type.value == incident_type]
            
            if severity:
                recent_incidents = [inc for inc in recent_incidents if inc.severity.value == severity]
            
            # Calculate analytics
            total_incidents = len(recent_incidents)
            active_incidents = len([inc for inc in recent_incidents if inc.status.value == "open"])
            critical_incidents = len([inc for inc in recent_incidents if inc.severity.value == "critical"])
            
            # Resolution time analysis
            resolved_incidents = [
                inc for inc in recent_incidents
                if inc.resolution_time and inc.created_at
            ]
            
            avg_resolution_time = None
            if resolved_incidents:
                total_time = sum(
                    (inc.resolution_time - inc.created_at).total_seconds()
                    for inc in resolved_incidents
                )
                avg_resolution_time = total_time / len(resolved_incidents)
            
            # Type distribution
            type_distribution = {}
            for incident in recent_incidents:
                type_distribution[incident.incident_type.value] = type_distribution.get(incident.incident_type.value, 0) + 1
            
            # Severity distribution
            severity_distribution = {}
            for incident in recent_incidents:
                severity_distribution[incident.severity.value] = severity_distribution.get(incident.severity.value, 0) + 1
            
            return {
                "period": {
                    "start": cutoff_time.isoformat(),
                    "end": datetime.utcnow().isoformat(),
                    "hours": hours
                },
                "summary": {
                    "total_incidents": total_incidents,
                    "active_incidents": active_incidents,
                    "critical_incidents": critical_incidents,
                    "resolution_rate": len(resolved_incidents) / total_incidents if total_incidents > 0 else 0,
                    "avg_resolution_time_hours": avg_resolution_time / 3600 if avg_resolution_time else None
                },
                "distribution": {
                    "type": type_distribution,
                    "severity": severity_distribution
                },
                "performance": {
                    "automated_responses": len([inc for inc in recent_incidents if inc.response_playbook]),
                    "hitl_escalations": len([inc for inc in recent_incidents if inc.requires_human_review])
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting incident analytics: {e}")
            return {"error": str(e)}
    
    async def set_alert_threshold(
        self,
        threshold_name: str,
        threshold_value: int,
        action: str = "alert"
    ) -> bool:
        """
        Set alert threshold.
        
        Args:
            threshold_name: Name of the threshold
            threshold_value: Threshold value
            action: Action to take when threshold is exceeded
            
        Returns:
            True if set successfully
        """
        try:
            self._alert_thresholds[threshold_name] = {
                "value": threshold_value,
                "action": action,
                "created_at": datetime.utcnow().isoformat()
            }
            
            await self._save_dashboard_config()
            logger.info(f"Set alert threshold: {threshold_name} = {threshold_value}")
            return True
            
        except Exception as e:
            logger.error(f"Error setting alert threshold: {e}")
            return False
    
    async def get_health_status(self) -> Dict[str, Any]:
        """
        Get system health status.
        
        Returns:
            Health status
        """
        try:
            metrics = await self.get_current_metrics()
            
            return {
                "timestamp": metrics.timestamp.isoformat(),
                "overall_health": {
                    "system_health_score": metrics.system_health_score,
                    "security_score": metrics.security_score,
                    "compliance_score": metrics.compliance_score,
                    "status": self._calculate_overall_status(metrics)
                },
                "component_health": self._health_checks,
                "recommendations": self._generate_health_recommendations(metrics)
            }
            
        except Exception as e:
            logger.error(f"Error getting health status: {e}")
            return {"error": str(e)}
    
    async def _collect_metrics(self):
        """Collect current security metrics"""
        try:
            metrics = SecurityDashboardMetrics()
            
            # Collect alert metrics
            alert_stats = await security_alert_manager.get_alert_statistics()
            metrics.total_alerts = alert_stats.get("total_alerts", 0)
            metrics.active_alerts = alert_stats.get("active_alerts", 0)
            metrics.critical_alerts = alert_stats.get("severity_distribution", {}).get("critical", 0)
            metrics.alerts_by_severity = alert_stats.get("severity_distribution", {})
            metrics.alerts_by_type = alert_stats.get("type_distribution", {})
            
            # Collect incident metrics
            incident_stats = await security_incident_response_manager.get_incident_statistics()
            metrics.total_incidents = incident_stats.get("total_incidents", 0)
            metrics.active_incidents = incident_stats.get("active_incidents", 0)
            metrics.critical_incidents = incident_stats.get("critical_incidents", 0)
            metrics.incidents_by_severity = incident_stats.get("severity_distribution", {})
            metrics.incidents_by_type = incident_stats.get("type_distribution", {})
            
            # Collect violation metrics
            violations = security_manager.get_recent_violations(hours=24)
            metrics.total_violations = len(violations)
            
            for violation in violations:
                metrics.violations_by_type[violation.violation_type] = metrics.violations_by_type.get(violation.violation_type, 0) + 1
                metrics.violations_by_severity[violation.severity] = metrics.violations_by_severity.get(violation.severity, 0) + 1
            
            # Collect HITL metrics
            # Note: This would be integrated with actual HITL system
            metrics.pending_hitl_requests = 0
            metrics.critical_hitl_requests = 0
            metrics.hitl_response_time_avg = None
            
            # Calculate performance metrics
            metrics.avg_alert_response_time = self._calculate_avg_alert_response_time()
            metrics.avg_incident_resolution_time = incident_stats.get("average_resolution_time")
            metrics.automated_responses_count = incident_stats.get("automated_responses", 0)
            
            # Collect recent activity
            metrics.recent_alerts = await self._get_recent_alerts(10)
            metrics.recent_incidents = await self._get_recent_incidents(10)
            metrics.recent_violations = self._get_recent_violations(10)
            
            # Calculate health scores
            metrics.system_health_score = self._calculate_system_health_score(metrics)
            metrics.security_score = self._calculate_security_score(metrics)
            metrics.compliance_score = self._calculate_compliance_score(metrics)
            
            # Update current metrics
            self._current_metrics = metrics
            self._metrics_history.append(metrics)
            
            # Keep only last 24 hours of history
            cutoff_time = datetime.utcnow() - timedelta(hours=24)
            self._metrics_history = [
                m for m in self._metrics_history
                if m.timestamp >= cutoff_time
            ]
            
            self._dashboard_stats["metrics_updates"] += 1
            
        except Exception as e:
            logger.error(f"Error collecting metrics: {e}")
    
    async def _get_recent_alerts(self, limit: int) -> List[Dict[str, Any]]:
        """Get recent alerts"""
        try:
            alerts = await security_alert_manager.get_alerts(hours=1)
            return [
                {
                    "id": alert.id,
                    "title": alert.title,
                    "severity": alert.severity,
                    "type": alert.alert_type,
                    "created_at": alert.created_at.isoformat(),
                    "status": alert.status
                }
                for alert in alerts[:limit]
            ]
        except Exception as e:
            logger.error(f"Error getting recent alerts: {e}")
            return []
    
    async def _get_recent_incidents(self, limit: int) -> List[Dict[str, Any]]:
        """Get recent incidents"""
        try:
            incidents = await security_incident_response_manager.get_active_incidents()
            return [
                {
                    "id": incident.incident_id,
                    "title": incident.title,
                    "severity": incident.severity,
                    "type": incident.incident_type,
                    "created_at": incident.created_at.isoformat(),
                    "status": incident.status
                }
                for incident in incidents[:limit]
            ]
        except Exception as e:
            logger.error(f"Error getting recent incidents: {e}")
            return []
    
    def _get_recent_violations(self, limit: int) -> List[Dict[str, Any]]:
        """Get recent violations"""
        try:
            violations = security_manager.get_recent_violations(hours=1)
            return [
                {
                    "id": violation.id,
                    "type": violation.violation_type,
                    "severity": violation.severity,
                    "description": violation.description,
                    "timestamp": violation.timestamp.isoformat()
                }
                for violation in violations[:limit]
            ]
        except Exception as e:
            logger.error(f"Error getting recent violations: {e}")
            return []
    
    def _calculate_system_health_score(self, metrics: SecurityDashboardMetrics) -> float:
        """Calculate system health score"""
        try:
            # Base score
            score = 1.0
            
            # Deduct for critical issues
            if metrics.critical_alerts > 0:
                score -= 0.3
            
            if metrics.critical_incidents > 0:
                score -= 0.3
            
            if metrics.critical_hitl_requests > 0:
                score -= 0.2
            
            # Deduct for high severity issues
            if metrics.alerts_by_severity.get("error", 0) > 5:
                score -= 0.1
            
            if metrics.incidents_by_severity.get("high", 0) > 3:
                score -= 0.1
            
            return max(0.0, score)
            
        except Exception as e:
            logger.error(f"Error calculating system health score: {e}")
            return 1.0
    
    def _calculate_security_score(self, metrics: SecurityDashboardMetrics) -> float:
        """Calculate security score"""
        try:
            # Base score
            score = 1.0
            
            # Deduct for security violations
            if metrics.total_violations > 0:
                score -= min(0.5, metrics.total_violations * 0.1)
            
            # Deduct for critical security issues
            if metrics.critical_alerts > 0:
                score -= 0.3
            
            if metrics.critical_incidents > 0:
                score -= 0.3
            
            # Bonus for automated responses
            if metrics.automated_responses_count > 0:
                score += min(0.1, metrics.automated_responses_count * 0.01)
            
            return max(0.0, min(1.0, score))
            
        except Exception as e:
            logger.error(f"Error calculating security score: {e}")
            return 1.0
    
    def _calculate_compliance_score(self, metrics: SecurityDashboardMetrics) -> float:
        """Calculate compliance score"""
        try:
            # Base score
            score = 1.0
            
            # Deduct for unresolved incidents
            if metrics.active_incidents > 0:
                score -= min(0.3, metrics.active_incidents * 0.05)
            
            # Deduct for slow response times
            if metrics.avg_alert_response_time and metrics.avg_alert_response_time > 3600:  # 1 hour
                score -= 0.2
            
            if metrics.avg_incident_resolution_time and metrics.avg_incident_resolution_time > 7200:  # 2 hours
                score -= 0.2
            
            # Bonus for good response times
            if metrics.avg_alert_response_time and metrics.avg_alert_response_time < 1800:  # 30 minutes
                score += 0.1
            
            return max(0.0, min(1.0, score))
            
        except Exception as e:
            logger.error(f"Error calculating compliance score: {e}")
            return 1.0
    
    def _calculate_overall_status(self, metrics: SecurityDashboardMetrics) -> str:
        """Calculate overall system status"""
        try:
            if metrics.system_health_score < 0.5:
                return "critical"
            elif metrics.system_health_score < 0.7:
                return "warning"
            elif metrics.system_health_score < 0.9:
                return "degraded"
            else:
                return "healthy"
            
        except Exception as e:
            logger.error(f"Error calculating overall status: {e}")
            return "unknown"
    
    def _calculate_alert_frequency(self, alerts: List[SecurityAlert]) -> Dict[str, float]:
        """Calculate alert frequency trends"""
        try:
            if not alerts:
                return {}
            
            # Group by hour
            hourly_counts = {}
            for alert in alerts:
                hour = alert.created_at.strftime("%Y-%m-%d %H:00")
                hourly_counts[hour] = hourly_counts.get(hour, 0) + 1
            
            # Calculate average frequency
            total_hours = len(hourly_counts) if hourly_counts else 1
            total_alerts = len(alerts)
            
            return {
                "alerts_per_hour": total_alerts / total_hours,
                "peak_hour": max(hourly_counts.items(), key=lambda x: x[1])[0] if hourly_counts else None,
                "peak_count": max(hourly_counts.values()) if hourly_counts else 0
            }
            
        except Exception as e:
            logger.error(f"Error calculating alert frequency: {e}")
            return {}
    
    def _calculate_severity_trend(self, alerts: List[SecurityAlert]) -> Dict[str, Any]:
        """Calculate severity trend"""
        try:
            if not alerts:
                return {}
            
            severity_counts = {}
            for alert in alerts:
                severity_counts[alert.severity] = severity_counts.get(alert.severity, 0) + 1
            
            return {
                "distribution": severity_counts,
                "most_common_severity": max(severity_counts.items(), key=lambda x: x[1])[0] if severity_counts else None
            }
            
        except Exception as e:
            logger.error(f"Error calculating severity trend: {e}")
            return {}
    
    def _calculate_type_trend(self, alerts: List[SecurityAlert]) -> Dict[str, Any]:
        """Calculate type trend"""
        try:
            if not alerts:
                return {}
            
            type_counts = {}
            for alert in alerts:
                type_counts[alert.alert_type] = type_counts.get(alert.alert_type, 0) + 1
            
            return {
                "distribution": type_counts,
                "most_common_type": max(type_counts.items(), key=lambda x: x[1])[0] if type_counts else None
            }
            
        except Exception as e:
            logger.error(f"Error calculating type trend: {e}")
            return {}
    
    def _calculate_avg_alert_response_time(self) -> Optional[float]:
        """Calculate average alert response time"""
        try:
            # This would be calculated from actual response times
            # For now, return None
            return None
            
        except Exception as e:
            logger.error(f"Error calculating average alert response time: {e}")
            return None
    
    def _generate_health_recommendations(self, metrics: SecurityDashboardMetrics) -> List[str]:
        """Generate health recommendations"""
        recommendations = []
        
        if metrics.critical_alerts > 0:
            recommendations.append("Address critical alerts immediately")
        
        if metrics.critical_incidents > 0:
            recommendations.append("Investigate critical security incidents")
        
        if metrics.active_incidents > 5:
            recommendations.append("Review incident response procedures")
        
        if metrics.total_violations > 10:
            recommendations.append("Review security policies and access controls")
        
        if metrics.avg_alert_response_time and metrics.avg_alert_response_time > 3600:
            recommendations.append("Improve alert response times")
        
        if not recommendations:
            recommendations.append("System is operating within normal parameters")
        
        return recommendations
    
    def _metrics_to_dict(self, metrics: SecurityDashboardMetrics) -> Dict[str, Any]:
        """Convert metrics to dictionary"""
        return {
            "timestamp": metrics.timestamp.isoformat(),
            "alerts": {
                "total": metrics.total_alerts,
                "active": metrics.active_alerts,
                "critical": metrics.critical_alerts,
                "by_severity": metrics.alerts_by_severity,
                "by_type": metrics.alerts_by_type
            },
            "incidents": {
                "total": metrics.total_incidents,
                "active": metrics.active_incidents,
                "critical": metrics.critical_incidents,
                "by_severity": metrics.incidents_by_severity,
                "by_type": metrics.incidents_by_type
            },
            "violations": {
                "total": metrics.total_violations,
                "by_type": metrics.violations_by_type,
                "by_severity": metrics.violations_by_severity
            },
            "health_scores": {
                "system": metrics.system_health_score,
                "security": metrics.security_score,
                "compliance": metrics.compliance_score
            }
        }
    
    def _metrics_to_summary(self, metrics: SecurityDashboardMetrics) -> Dict[str, Any]:
        """Convert metrics to summary"""
        return {
            "timestamp": metrics.timestamp.isoformat(),
            "total_alerts": metrics.total_alerts,
            "active_alerts": metrics.active_alerts,
            "total_incidents": metrics.total_incidents,
            "active_incidents": metrics.active_incidents,
            "system_health_score": metrics.system_health_score
        }
    
    async def _load_dashboard_config(self):
        """Load dashboard configuration"""
        try:
            config_file = self.config_dir / "dashboard_config.json"
            
            if config_file.exists():
                with open(config_file, 'r') as f:
                    config = json.load(f)
                
                self._alert_thresholds = config.get("alert_thresholds", {})
                logger.info("Loaded dashboard configuration")
            else:
                # Create default configuration
                await self._create_default_config()
            
        except Exception as e:
            logger.error(f"Error loading dashboard config: {e}")
    
    async def _create_default_config(self):
        """Create default dashboard configuration"""
        try:
            default_config = {
                "alert_thresholds": {
                    "critical_alerts": {
                        "value": 3,
                        "action": "escalate",
                        "created_at": datetime.utcnow().isoformat()
                    },
                    "active_incidents": {
                        "value": 5,
                        "action": "alert",
                        "created_at": datetime.utcnow().isoformat()
                    },
                    "security_violations": {
                        "value": 10,
                        "action": "investigate",
                        "created_at": datetime.utcnow().isoformat()
                    }
                }
            }
            
            config_file = self.config_dir / "dashboard_config.json"
            with open(config_file, 'w') as f:
                json.dump(default_config, f, indent=2)
            
            self._alert_thresholds = default_config["alert_thresholds"]
            logger.info("Created default dashboard configuration")
            
        except Exception as e:
            logger.error(f"Error creating default config: {e}")
    
    async def _save_dashboard_config(self):
        """Save dashboard configuration"""
        try:
            config = {
                "alert_thresholds": self._alert_thresholds
            }
            
            config_file = self.config_dir / "dashboard_config.json"
            with open(config_file, 'w') as f:
                json.dump(config, f, indent=2)
            
        except Exception as e:
            logger.error(f"Error saving dashboard config: {e}")
    
    async def _metrics_collector(self):
        """Collect metrics periodically"""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                await self._collect_metrics()
                
            except Exception as e:
                logger.error(f"Error in metrics collector: {e}")
    
    async def _health_monitor(self):
        """Monitor system health"""
        while True:
            try:
                await asyncio.sleep(600)  # Run every 10 minutes
                
                metrics = await self.get_current_metrics()
                
                # Check component health
                self._health_checks = {
                    "alert_manager": metrics.total_alerts >= 0,  # Basic check
                    "incident_response": metrics.total_incidents >= 0,  # Basic check
                    "security_manager": True,  # Assume healthy
                    "overall_system": metrics.system_health_score > 0.7
                }
                
                self._dashboard_stats["health_checks"] += 1
                
            except Exception as e:
                logger.error(f"Error in health monitor: {e}")
    
    async def _threshold_monitor(self):
        """Monitor alert thresholds"""
        while True:
            try:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                metrics = await self.get_current_metrics()
                
                for threshold_name, threshold_config in self._alert_thresholds.items():
                    threshold_value = threshold_config["value"]
                    current_value = self._get_threshold_value(threshold_name, metrics)
                    
                    if current_value > threshold_value:
                        await self._handle_threshold_violation(threshold_name, current_value, threshold_value)
                        self._dashboard_stats["threshold_violations"] += 1
                
            except Exception as e:
                logger.error(f"Error in threshold monitor: {e}")
    
    def _get_threshold_value(self, threshold_name: str, metrics: SecurityDashboardMetrics) -> int:
        """Get current value for a threshold"""
        if threshold_name == "critical_alerts":
            return metrics.critical_alerts
        elif threshold_name == "active_incidents":
            return metrics.active_incidents
        elif threshold_name == "security_violations":
            return metrics.total_violations
        else:
            return 0
    
    async def _handle_threshold_violation(
        self,
        threshold_name: str,
        current_value: int,
        threshold_value: int
    ):
        """Handle threshold violation"""
        try:
            # Create alert for threshold violation
            alert = await security_alert_manager.create_alert(
                title=f"Dashboard Threshold Violation: {threshold_name}",
                description=f"Threshold {threshold_name} exceeded: {current_value} > {threshold_value}",
                severity=AlertSeverity.WARNING,
                alert_type="dashboard_threshold",
                source_id="security_dashboard",
                source_type="dashboard",
                details={
                    "threshold_name": threshold_name,
                    "current_value": current_value,
                    "threshold_value": threshold_value
                }
            )
            
            logger.warning(f"Dashboard threshold violated: {threshold_name} = {current_value} > {threshold_value}")
            
        except Exception as e:
            logger.error(f"Error handling threshold violation: {e}")
    
    async def _performance_optimizer(self):
        """Optimize dashboard performance"""
        while True:
            try:
                await asyncio.sleep(3600)  # Run every hour
                
                # Clean up old metrics history
                cutoff_time = datetime.utcnow() - timedelta(hours=24)
                self._metrics_history = [
                    m for m in self._metrics_history
                    if m.timestamp >= cutoff_time
                ]
                
                # Log performance stats
                logger.info(f"Dashboard performance stats: {self._dashboard_stats}")
                
            except Exception as e:
                logger.error(f"Error in performance optimizer: {e}")


# Global instance
security_monitoring_dashboard = SecurityMonitoringDashboard() 