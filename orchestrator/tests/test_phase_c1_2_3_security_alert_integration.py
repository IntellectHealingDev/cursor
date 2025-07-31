"""
Test suite for Phase C1.2.3 Security Alert Integration.

This test suite verifies the complete security alert integration including:
- Security alert manager integration
- HITL escalation for security events
- Security incident response procedures
- Security monitoring dashboard
- Security compliance reporting
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock

from ..src.models.security import (
    SecurityAlert, AlertSeverity, AlertStatus, SecurityLevel,
    SecurityViolationType, SecurityViolation
)
from ..src.models.hitl import (
    HITLRequest, HITLRequestType, HITLRequestSeverity, HITLRequestUrgency
)
from ..src.security.security_alerts import SecurityAlertManager
from ..src.security.security_incident_response import (
    SecurityIncidentResponseManager, SecurityIncident, IncidentType, IncidentSeverity, IncidentStatus
)
from ..src.security.security_monitoring_dashboard import (
    SecurityMonitoringDashboard, SecurityDashboardMetrics
)
from ..src.security.security_manager import SecurityManager


class TestSecurityAlertIntegration:
    """Test security alert integration functionality"""
    
    @pytest.fixture
    async def security_alert_manager(self):
        """Create security alert manager instance"""
        manager = SecurityAlertManager()
        yield manager
    
    @pytest.fixture
    async def security_incident_response_manager(self):
        """Create security incident response manager instance"""
        manager = SecurityIncidentResponseManager()
        yield manager
    
    @pytest.fixture
    async def security_monitoring_dashboard(self):
        """Create security monitoring dashboard instance"""
        dashboard = SecurityMonitoringDashboard()
        yield dashboard
    
    @pytest.fixture
    async def security_manager(self):
        """Create security manager instance"""
        manager = SecurityManager()
        yield manager
    
    @pytest.mark.asyncio
    async def test_security_alert_creation(self, security_alert_manager):
        """Test security alert creation"""
        # Create a test alert
        alert = await security_alert_manager.create_alert(
            title="Test Security Alert",
            description="Test alert for integration testing",
            severity=AlertSeverity.WARNING,
            alert_type="test_alert",
            source_id="test_agent",
            source_type="agent",
            details={"test": True}
        )
        
        assert alert is not None
        assert alert.title == "Test Security Alert"
        assert alert.severity == AlertSeverity.WARNING
        assert alert.alert_type == "test_alert"
        assert alert.source_id == "test_agent"
        assert alert.status == AlertStatus.ACTIVE
    
    @pytest.mark.asyncio
    async def test_security_alert_filtering(self, security_alert_manager):
        """Test security alert filtering"""
        # Create multiple alerts
        await security_alert_manager.create_alert(
            title="Critical Alert",
            description="Critical test alert",
            severity=AlertSeverity.CRITICAL,
            alert_type="critical_test",
            source_id="test_agent",
            source_type="agent"
        )
        
        await security_alert_manager.create_alert(
            title="Warning Alert",
            description="Warning test alert",
            severity=AlertSeverity.WARNING,
            alert_type="warning_test",
            source_id="test_agent",
            source_type="agent"
        )
        
        # Test filtering by severity
        critical_alerts = await security_alert_manager.get_alerts(severity=AlertSeverity.CRITICAL)
        assert len(critical_alerts) >= 1
        
        # Test filtering by type
        warning_alerts = await security_alert_manager.get_alerts(alert_type="warning_test")
        assert len(warning_alerts) >= 1
    
    @pytest.mark.asyncio
    async def test_security_alert_acknowledgment(self, security_alert_manager):
        """Test security alert acknowledgment"""
        # Create an alert
        alert = await security_alert_manager.create_alert(
            title="Test Alert",
            description="Test alert",
            severity=AlertSeverity.INFO,
            alert_type="test",
            source_id="test",
            source_type="test"
        )
        
        # Acknowledge the alert
        success = await security_alert_manager.acknowledge_alert(
            alert.id,
            "test_user",
            "Test acknowledgment"
        )
        
        assert success is True
        
        # Verify acknowledgment
        alerts = await security_alert_manager.get_alerts(status=AlertStatus.ACKNOWLEDGED)
        assert any(a.id == alert.id for a in alerts)
    
    @pytest.mark.asyncio
    async def test_security_alert_escalation(self, security_alert_manager):
        """Test security alert escalation"""
        # Create an alert
        alert = await security_alert_manager.create_alert(
            title="Test Alert",
            description="Test alert",
            severity=AlertSeverity.ERROR,
            alert_type="test",
            source_id="test",
            source_type="test"
        )
        
        # Escalate the alert
        success = await security_alert_manager.escalate_alert(
            alert.id,
            "Test escalation reason",
            "test_user"
        )
        
        assert success is True
        
        # Verify escalation
        alerts = await security_alert_manager.get_alerts(status=AlertStatus.ESCALATED)
        assert any(a.id == alert.id for a in alerts)
    
    @pytest.mark.asyncio
    async def test_automated_response_creation(self, security_alert_manager):
        """Test automated response creation"""
        # Create an automated response
        response = await security_alert_manager.create_automated_response(
            name="Test Response",
            description="Test automated response",
            trigger_conditions={
                "alert_type": "test_alert",
                "severity": AlertSeverity.WARNING
            },
            actions=[
                {
                    "type": "create_alert",
                    "title": "Follow-up Alert",
                    "description": "Automated follow-up",
                    "severity": "info",
                    "alert_type": "follow_up"
                }
            ],
            severity_threshold=AlertSeverity.WARNING
        )
        
        assert response is not None
        assert response.name == "Test Response"
        assert response.is_active is True
    
    @pytest.mark.asyncio
    async def test_alert_statistics(self, security_alert_manager):
        """Test alert statistics collection"""
        # Create some test alerts
        for i in range(3):
            await security_alert_manager.create_alert(
                title=f"Test Alert {i}",
                description=f"Test alert {i}",
                severity=AlertSeverity.INFO,
                alert_type="test",
                source_id=f"test_{i}",
                source_type="agent"
            )
        
        # Get statistics
        stats = await security_alert_manager.get_alert_statistics()
        
        assert stats is not None
        assert "total_alerts" in stats
        assert "active_alerts" in stats
        assert "severity_distribution" in stats
        assert "type_distribution" in stats


class TestSecurityIncidentResponse:
    """Test security incident response functionality"""
    
    @pytest.fixture
    async def incident_response_manager(self):
        """Create incident response manager instance"""
        manager = SecurityIncidentResponseManager()
        yield manager
    
    @pytest.mark.asyncio
    async def test_incident_creation_from_alert(self, incident_response_manager):
        """Test incident creation from alert"""
        # Create a test alert
        alert = SecurityAlert(
            title="Test Security Alert",
            description="Test alert for incident creation",
            severity=AlertSeverity.WARNING,
            alert_type="test_alert",
            source_id="test_agent",
            source_type="agent"
        )
        
        # Create incident from alert
        incident = await incident_response_manager.create_incident_from_alert(alert)
        
        assert incident is not None
        assert incident.incident_id.startswith("incident_")
        assert incident.incident_type in [IncidentType.UNAUTHORIZED_ACCESS, IncidentType.RATE_LIMIT_ABUSE]
        assert incident.severity == IncidentSeverity.MEDIUM
        assert incident.status == IncidentStatus.OPEN
        assert incident.source_alert is not None
    
    @pytest.mark.asyncio
    async def test_incident_creation_from_violation(self, incident_response_manager):
        """Test incident creation from violation"""
        # Create a test violation
        violation = SecurityViolation(
            violation_type=SecurityViolationType.UNAUTHORIZED_ACCESS,
            severity=SecurityLevel.HIGH,
            agent_id="test_agent",
            resource_type="api_endpoint",
            resource_identifier="/api/test",
            description="Test unauthorized access violation",
            detected_by="security_scanner"
        )
        
        # Create incident from violation
        incident = await incident_response_manager.create_incident_from_violation(violation)
        
        assert incident is not None
        assert incident.incident_id.startswith("incident_violation_")
        assert incident.incident_type == IncidentType.UNAUTHORIZED_ACCESS
        assert incident.severity == IncidentSeverity.HIGH
        assert incident.source_violation is not None
    
    @pytest.mark.asyncio
    async def test_incident_status_update(self, incident_response_manager):
        """Test incident status update"""
        # Create a test incident
        alert = SecurityAlert(
            title="Test Alert",
            description="Test alert",
            severity=AlertSeverity.INFO,
            alert_type="test",
            source_id="test",
            source_type="test"
        )
        
        incident = await incident_response_manager.create_incident_from_alert(alert)
        
        # Update status
        success = await incident_response_manager.update_incident_status(
            incident.incident_id,
            IncidentStatus.INVESTIGATING,
            "Test status update",
            "test_user"
        )
        
        assert success is True
        
        # Verify status update
        incidents = await incident_response_manager.get_active_incidents()
        updated_incident = next((inc for inc in incidents if inc.incident_id == incident.incident_id), None)
        assert updated_incident is not None
        assert updated_incident.status == IncidentStatus.INVESTIGATING
    
    @pytest.mark.asyncio
    async def test_incident_evidence_addition(self, incident_response_manager):
        """Test incident evidence addition"""
        # Create a test incident
        alert = SecurityAlert(
            title="Test Alert",
            description="Test alert",
            severity=AlertSeverity.INFO,
            alert_type="test",
            source_id="test",
            source_type="test"
        )
        
        incident = await incident_response_manager.create_incident_from_alert(alert)
        
        # Add evidence
        success = await incident_response_manager.add_incident_evidence(
            incident.incident_id,
            "log_analysis",
            {"log_file": "test.log", "lines": [1, 2, 3]},
            "security_analyst"
        )
        
        assert success is True
        
        # Verify evidence was added
        incidents = await incident_response_manager.get_active_incidents()
        updated_incident = next((inc for inc in incidents if inc.incident_id == incident.incident_id), None)
        assert updated_incident is not None
        assert len(updated_incident.evidence) > 0
        assert updated_incident.evidence[0]["type"] == "log_analysis"
    
    @pytest.mark.asyncio
    async def test_response_playbook_execution(self, incident_response_manager):
        """Test response playbook execution"""
        # Create a test incident
        alert = SecurityAlert(
            title="Test Alert",
            description="Test alert",
            severity=AlertSeverity.WARNING,
            alert_type="test",
            source_id="test",
            source_type="test"
        )
        
        incident = await incident_response_manager.create_incident_from_alert(alert)
        
        # Execute playbook
        result = await incident_response_manager.execute_response_playbook(
            incident.incident_id,
            "general_security_incident_response"
        )
        
        assert result is not None
        assert "success" in result
        assert "playbook" in result
        assert "steps_executed" in result
    
    @pytest.mark.asyncio
    async def test_incident_statistics(self, incident_response_manager):
        """Test incident statistics collection"""
        # Create some test incidents
        for i in range(2):
            alert = SecurityAlert(
                title=f"Test Alert {i}",
                description=f"Test alert {i}",
                severity=AlertSeverity.INFO,
                alert_type="test",
                source_id=f"test_{i}",
                source_type="test"
            )
            await incident_response_manager.create_incident_from_alert(alert)
        
        # Get statistics
        stats = await incident_response_manager.get_incident_statistics()
        
        assert stats is not None
        assert "total_incidents" in stats
        assert "active_incidents" in stats
        assert "critical_incidents" in stats
        assert "automated_responses" in stats


class TestSecurityMonitoringDashboard:
    """Test security monitoring dashboard functionality"""
    
    @pytest.fixture
    async def monitoring_dashboard(self):
        """Create monitoring dashboard instance"""
        dashboard = SecurityMonitoringDashboard()
        yield dashboard
    
    @pytest.mark.asyncio
    async def test_metrics_collection(self, monitoring_dashboard):
        """Test metrics collection"""
        # Get current metrics
        metrics = await monitoring_dashboard.get_current_metrics()
        
        assert metrics is not None
        assert isinstance(metrics, SecurityDashboardMetrics)
        assert hasattr(metrics, 'total_alerts')
        assert hasattr(metrics, 'total_incidents')
        assert hasattr(metrics, 'system_health_score')
        assert hasattr(metrics, 'security_score')
        assert hasattr(metrics, 'compliance_score')
    
    @pytest.mark.asyncio
    async def test_security_summary(self, monitoring_dashboard):
        """Test security summary generation"""
        # Get security summary
        summary = await monitoring_dashboard.get_security_summary()
        
        assert summary is not None
        assert "timestamp" in summary
        assert "overall_health" in summary
        assert "alerts" in summary
        assert "incidents" in summary
        assert "violations" in summary
        assert "hitl" in summary
        assert "performance" in summary
        assert "recent_activity" in summary
    
    @pytest.mark.asyncio
    async def test_alert_analytics(self, monitoring_dashboard):
        """Test alert analytics"""
        # Get alert analytics
        analytics = await monitoring_dashboard.get_alert_analytics(hours=24)
        
        assert analytics is not None
        assert "period" in analytics
        assert "summary" in analytics
        assert "distribution" in analytics
        assert "trends" in analytics
    
    @pytest.mark.asyncio
    async def test_incident_analytics(self, monitoring_dashboard):
        """Test incident analytics"""
        # Get incident analytics
        analytics = await monitoring_dashboard.get_incident_analytics(hours=24)
        
        assert analytics is not None
        assert "period" in analytics
        assert "summary" in analytics
        assert "distribution" in analytics
        assert "performance" in analytics
    
    @pytest.mark.asyncio
    async def test_health_status(self, monitoring_dashboard):
        """Test health status"""
        # Get health status
        health = await monitoring_dashboard.get_health_status()
        
        assert health is not None
        assert "timestamp" in health
        assert "overall_health" in health
        assert "component_health" in health
        assert "recommendations" in health
    
    @pytest.mark.asyncio
    async def test_alert_threshold_setting(self, monitoring_dashboard):
        """Test alert threshold setting"""
        # Set alert threshold
        success = await monitoring_dashboard.set_alert_threshold(
            "test_threshold",
            5,
            "alert"
        )
        
        assert success is True
    
    @pytest.mark.asyncio
    async def test_metrics_history(self, monitoring_dashboard):
        """Test metrics history"""
        # Get metrics history
        history = await monitoring_dashboard.get_metrics_history(hours=24)
        
        assert history is not None
        assert isinstance(history, list)
        
        # Test with details
        detailed_history = await monitoring_dashboard.get_metrics_history(hours=24, include_details=True)
        assert detailed_history is not None
        assert isinstance(detailed_history, list)


class TestSecurityManagerIntegration:
    """Test security manager integration"""
    
    @pytest.fixture
    async def security_manager(self):
        """Create security manager instance"""
        manager = SecurityManager()
        yield manager
    
    @pytest.mark.asyncio
    async def test_phase_c1_2_3_metrics(self, security_manager):
        """Test Phase C1.2.3 metrics collection"""
        # Get C1.2.3 metrics
        metrics = await security_manager.get_phase_c1_2_3_metrics()
        
        assert metrics is not None
        assert "incident_response" in metrics
        assert "dashboard_summary" in metrics
        assert "alert_analytics" in metrics
        assert "incident_analytics" in metrics
        assert "health_status" in metrics
        assert "integration_status" in metrics
        assert "timestamp" in metrics
        
        # Check integration status
        integration_status = metrics["integration_status"]
        assert integration_status["alert_manager_integrated"] is True
        assert integration_status["incident_response_integrated"] is True
        assert integration_status["dashboard_integrated"] is True
        assert integration_status["hitl_escalation_enabled"] is True
        assert integration_status["automated_responses_enabled"] is True
    
    @pytest.mark.asyncio
    async def test_security_dashboard_summary(self, security_manager):
        """Test security dashboard summary through security manager"""
        # Get dashboard summary
        summary = await security_manager.get_security_dashboard_summary()
        
        assert summary is not None
        assert "timestamp" in summary
        assert "overall_health" in summary
        assert "alerts" in summary
        assert "incidents" in summary
    
    @pytest.mark.asyncio
    async def test_security_health_status(self, security_manager):
        """Test security health status through security manager"""
        # Get health status
        health = await security_manager.get_security_health_status()
        
        assert health is not None
        assert "timestamp" in health
        assert "overall_health" in health
        assert "component_health" in health
        assert "recommendations" in health
    
    @pytest.mark.asyncio
    async def test_incident_creation_from_alert(self, security_manager):
        """Test incident creation from alert through security manager"""
        # Create a test alert
        alert = SecurityAlert(
            title="Test Alert",
            description="Test alert",
            severity=AlertSeverity.WARNING,
            alert_type="test",
            source_id="test",
            source_type="test"
        )
        
        # Create incident from alert
        result = await security_manager.create_security_incident_from_alert(alert)
        
        assert result is not None
        assert "success" in result
        if result["success"]:
            assert "incident_id" in result
            assert "incident_type" in result
            assert "severity" in result
            assert "status" in result


class TestHITLIntegration:
    """Test HITL integration for security events"""
    
    @pytest.mark.asyncio
    async def test_hitl_escalation_for_critical_incidents(self):
        """Test HITL escalation for critical incidents"""
        # This test would verify that critical incidents trigger HITL requests
        # The actual HITL integration would be tested with the HITL workflow
        
        # For now, we'll test the HITL request creation logic
        incident_response_manager = SecurityIncidentResponseManager()
        
        # Create a critical alert
        alert = SecurityAlert(
            title="Critical Security Alert",
            description="Critical test alert",
            severity=AlertSeverity.CRITICAL,
            alert_type="credential_compromise",
            source_id="test_agent",
            source_type="agent"
        )
        
        # Create incident from alert (should trigger HITL escalation)
        incident = await incident_response_manager.create_incident_from_alert(alert)
        
        assert incident is not None
        assert incident.severity == IncidentSeverity.CRITICAL
        assert incident.requires_human_review is True
    
    @pytest.mark.asyncio
    async def test_hitl_escalation_for_credential_compromise(self):
        """Test HITL escalation for credential compromise"""
        incident_response_manager = SecurityIncidentResponseManager()
        
        # Create a credential compromise alert
        alert = SecurityAlert(
            title="Credential Compromise",
            description="Credential compromise detected",
            severity=AlertSeverity.ERROR,
            alert_type="credential_compromise",
            source_id="test_agent",
            source_type="agent"
        )
        
        # Create incident from alert (should trigger HITL escalation)
        incident = await incident_response_manager.create_incident_from_alert(alert)
        
        assert incident is not None
        assert incident.incident_type == IncidentType.CREDENTIAL_COMPROMISE
        assert incident.requires_human_review is True


class TestComplianceReporting:
    """Test compliance reporting functionality"""
    
    @pytest.mark.asyncio
    async def test_compliance_report_generation(self):
        """Test compliance report generation"""
        incident_response_manager = SecurityIncidentResponseManager()
        
        # Create some test incidents for compliance reporting
        for i in range(3):
            alert = SecurityAlert(
                title=f"Compliance Test Alert {i}",
                description=f"Compliance test alert {i}",
                severity=AlertSeverity.INFO,
                alert_type="compliance_test",
                source_id=f"test_{i}",
                source_type="test"
            )
            await incident_response_manager.create_incident_from_alert(alert)
        
        # The compliance reporter runs in the background
        # We can test that incidents are properly tracked for compliance
        incidents = await incident_response_manager.get_active_incidents()
        assert len(incidents) >= 3
        
        # Test incident statistics for compliance
        stats = await incident_response_manager.get_incident_statistics()
        assert stats is not None
        assert "total_incidents" in stats
        assert "active_incidents" in stats


if __name__ == "__main__":
    pytest.main([__file__]) 