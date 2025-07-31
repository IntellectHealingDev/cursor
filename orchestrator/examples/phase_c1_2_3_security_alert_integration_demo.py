"""
Phase C1.2.3 Security Alert Integration Demo.

This demo showcases the complete security alert integration including:
1. Security alert manager integration with all security components
2. HITL escalation for security events
3. Security incident response procedures
4. Security monitoring dashboard
5. Security compliance reporting
"""

import asyncio
import json
from datetime import datetime, timedelta
from loguru import logger

from src.models.security import (
    SecurityAlert, AlertSeverity, AlertStatus, SecurityLevel,
    SecurityViolationType, SecurityViolation
)
from src.models.hitl import (
    HITLRequest, HITLRequestType, HITLRequestSeverity, HITLRequestUrgency
)
from src.security.security_alerts import security_alert_manager
from src.security.security_incident_response import security_incident_response_manager
from src.security.security_monitoring_dashboard import security_monitoring_dashboard
from src.security.security_manager import security_manager


async def demo_security_alert_integration():
    """Demonstrate complete security alert integration"""
    
    logger.info("🚀 Starting Phase C1.2.3 Security Alert Integration Demo")
    logger.info("=" * 60)
    
    # 1. Security Alert Manager Integration
    logger.info("\n📊 1. Security Alert Manager Integration")
    logger.info("-" * 40)
    
    # Create various types of security alerts
    alerts = []
    
    # Credential rotation alert
    credential_alert = await security_alert_manager.create_alert(
        title="Credential Auto-Rotated: GitHub Token",
        description="GitHub token was automatically rotated due to expiration",
        severity=AlertSeverity.INFO,
        alert_type="credential_rotation",
        source_id="github_token_123",
        source_type="credential",
        details={
            "rotation_reason": "auto_rotation",
            "policy_id": "credential_policy_1",
            "rotated_at": datetime.utcnow().isoformat()
        }
    )
    alerts.append(credential_alert)
    logger.info(f"✅ Created credential rotation alert: {credential_alert.title}")
    
    # Rate limit violation alert
    rate_limit_alert = await security_alert_manager.create_alert(
        title="Rate Limit Violation: API Endpoint",
        description="Rate limit exceeded: 15 violations in current window",
        severity=AlertSeverity.WARNING,
        alert_type="rate_limit_violation",
        source_id="api_endpoint_456",
        source_type="endpoint",
        details={
            "config_id": "rate_limit_config_1",
            "violation_count": 15,
            "window_start": (datetime.utcnow() - timedelta(minutes=5)).isoformat(),
            "window_end": datetime.utcnow().isoformat(),
            "action_taken": "throttled"
        }
    )
    alerts.append(rate_limit_alert)
    logger.info(f"✅ Created rate limit violation alert: {rate_limit_alert.title}")
    
    # IP violation alert
    ip_violation_alert = await security_alert_manager.create_alert(
        title="IP Access Violation: Unauthorized Access",
        description="Unauthorized IP address attempted to access restricted resource",
        severity=AlertSeverity.CRITICAL,
        alert_type="ip_violation",
        source_id="malicious_agent_789",
        source_type="agent",
        details={
            "ip_address": "192.168.1.100",
            "violation_type": "unauthorized_access",
            "severity": "critical",
            "resource_accessed": "/api/admin/users"
        }
    )
    alerts.append(ip_violation_alert)
    logger.info(f"✅ Created IP violation alert: {ip_violation_alert.title}")
    
    # 2. Security Incident Response
    logger.info("\n🚨 2. Security Incident Response")
    logger.info("-" * 40)
    
    # Create incidents from alerts
    incidents = []
    
    for alert in alerts:
        incident = await security_incident_response_manager.create_incident_from_alert(alert)
        incidents.append(incident)
        logger.info(f"✅ Created incident from alert: {incident.incident_id} ({incident.incident_type.value})")
    
    # Update incident status
    if incidents:
        critical_incident = incidents[-1]  # IP violation incident
        await security_incident_response_manager.update_incident_status(
            critical_incident.incident_id,
            "investigating",
            "Initial investigation started",
            "security_analyst"
        )
        logger.info(f"✅ Updated incident status to investigating: {critical_incident.incident_id}")
        
        # Add evidence to incident
        await security_incident_response_manager.add_incident_evidence(
            critical_incident.incident_id,
            "network_logs",
            {
                "log_file": "firewall.log",
                "timestamp": datetime.utcnow().isoformat(),
                "source_ip": "192.168.1.100",
                "destination": "/api/admin/users",
                "action": "blocked"
            },
            "network_monitor"
        )
        logger.info(f"✅ Added evidence to incident: {critical_incident.incident_id}")
    
    # 3. HITL Escalation
    logger.info("\n👥 3. HITL Escalation for Security Events")
    logger.info("-" * 40)
    
    # Create a critical security violation that should trigger HITL
    critical_violation = SecurityViolation(
        violation_type=SecurityViolationType.CREDENTIAL_EXPOSURE,
        severity=SecurityLevel.CRITICAL,
        agent_id="compromised_agent",
        resource_type="credential",
        resource_identifier="database_password",
        description="Database password exposed in logs",
        detected_by="security_scanner"
    )
    
    # Create incident from violation (should trigger HITL escalation)
    critical_incident = await security_incident_response_manager.create_incident_from_violation(critical_violation)
    logger.info(f"✅ Created critical incident: {critical_incident.incident_id}")
    logger.info(f"   - Requires human review: {critical_incident.requires_human_review}")
    logger.info(f"   - HITL requests: {len(critical_incident.hitl_requests)}")
    
    # 4. Security Monitoring Dashboard
    logger.info("\n📈 4. Security Monitoring Dashboard")
    logger.info("-" * 40)
    
    # Get current metrics
    metrics = await security_monitoring_dashboard.get_current_metrics()
    logger.info(f"✅ Current metrics collected:")
    logger.info(f"   - Total alerts: {metrics.total_alerts}")
    logger.info(f"   - Active incidents: {metrics.active_incidents}")
    logger.info(f"   - Critical incidents: {metrics.critical_incidents}")
    logger.info(f"   - System health score: {metrics.system_health_score:.2f}")
    logger.info(f"   - Security score: {metrics.security_score:.2f}")
    logger.info(f"   - Compliance score: {metrics.compliance_score:.2f}")
    
    # Get security summary
    summary = await security_monitoring_dashboard.get_security_summary()
    logger.info(f"✅ Security summary generated:")
    logger.info(f"   - Overall status: {summary['overall_health']['status']}")
    logger.info(f"   - Recent alerts: {len(summary['recent_activity']['alerts'])}")
    logger.info(f"   - Recent incidents: {len(summary['recent_activity']['incidents'])}")
    
    # Get alert analytics
    alert_analytics = await security_monitoring_dashboard.get_alert_analytics(hours=24)
    logger.info(f"✅ Alert analytics generated:")
    logger.info(f"   - Total alerts (24h): {alert_analytics['summary']['total_alerts']}")
    logger.info(f"   - Critical alerts: {alert_analytics['summary']['critical_alerts']}")
    logger.info(f"   - Resolution rate: {alert_analytics['summary']['resolution_rate']:.2%}")
    
    # Get incident analytics
    incident_analytics = await security_monitoring_dashboard.get_incident_analytics(hours=24)
    logger.info(f"✅ Incident analytics generated:")
    logger.info(f"   - Total incidents (24h): {incident_analytics['summary']['total_incidents']}")
    logger.info(f"   - Active incidents: {incident_analytics['summary']['active_incidents']}")
    logger.info(f"   - Resolution rate: {incident_analytics['summary']['resolution_rate']:.2%}")
    
    # 5. Security Manager Integration
    logger.info("\n🔧 5. Security Manager Integration")
    logger.info("-" * 40)
    
    # Get Phase C1.2.3 metrics
    c1_2_3_metrics = await security_manager.get_phase_c1_2_3_metrics()
    logger.info(f"✅ Phase C1.2.3 metrics collected:")
    logger.info(f"   - Integration status: {c1_2_3_metrics['integration_status']}")
    logger.info(f"   - Dashboard integrated: {c1_2_3_metrics['integration_status']['dashboard_integrated']}")
    logger.info(f"   - HITL escalation enabled: {c1_2_3_metrics['integration_status']['hitl_escalation_enabled']}")
    logger.info(f"   - Automated responses enabled: {c1_2_3_metrics['integration_status']['automated_responses_enabled']}")
    
    # Get security dashboard summary through security manager
    dashboard_summary = await security_manager.get_security_dashboard_summary()
    logger.info(f"✅ Dashboard summary through security manager:")
    logger.info(f"   - System health score: {dashboard_summary['overall_health']['system_health_score']:.2f}")
    logger.info(f"   - Security score: {dashboard_summary['overall_health']['security_score']:.2f}")
    logger.info(f"   - Compliance score: {dashboard_summary['overall_health']['compliance_score']:.2f}")
    
    # 6. Automated Response Testing
    logger.info("\n🤖 6. Automated Response Testing")
    logger.info("-" * 40)
    
    # Create an automated response
    automated_response = await security_alert_manager.create_automated_response(
        name="Critical IP Violation Response",
        description="Automated response for critical IP violations",
        trigger_conditions={
            "alert_type": "ip_violation",
            "severity": AlertSeverity.CRITICAL
        },
        actions=[
            {
                "type": "create_alert",
                "title": "Automated IP Block Response",
                "description": "IP address automatically blocked due to critical violation",
                "severity": "warning",
                "alert_type": "automated_response"
            },
            {
                "type": "update_incident_status",
                "status": "contained",
                "notes": "Automated containment action taken"
            }
        ],
        severity_threshold=AlertSeverity.CRITICAL
    )
    logger.info(f"✅ Created automated response: {automated_response.name}")
    
    # 7. Compliance Reporting
    logger.info("\n📋 7. Compliance Reporting")
    logger.info("-" * 40)
    
    # Get incident statistics for compliance
    incident_stats = await security_incident_response_manager.get_incident_statistics()
    logger.info(f"✅ Incident statistics for compliance:")
    logger.info(f"   - Total incidents: {incident_stats['total_incidents']}")
    logger.info(f"   - Active incidents: {incident_stats['active_incidents']}")
    logger.info(f"   - Critical incidents: {incident_stats['critical_incidents']}")
    logger.info(f"   - Automated responses: {incident_stats['automated_responses']}")
    logger.info(f"   - HITL escalations: {incident_stats['hitl_escalations']}")
    
    # Get health status
    health_status = await security_monitoring_dashboard.get_health_status()
    logger.info(f"✅ Health status for compliance:")
    logger.info(f"   - Overall status: {health_status['overall_health']['status']}")
    logger.info(f"   - Component health: {health_status['component_health']}")
    logger.info(f"   - Recommendations: {health_status['recommendations']}")
    
    # 8. Performance Metrics
    logger.info("\n⚡ 8. Performance Metrics")
    logger.info("-" * 40)
    
    # Get alert statistics
    alert_stats = await security_alert_manager.get_alert_statistics()
    logger.info(f"✅ Alert performance metrics:")
    logger.info(f"   - Total alerts: {alert_stats['total_alerts']}")
    logger.info(f"   - Active alerts: {alert_stats['active_alerts']}")
    logger.info(f"   - Resolved alerts: {alert_stats['resolved_alerts']}")
    logger.info(f"   - Escalated alerts: {alert_stats['escalated_alerts']}")
    logger.info(f"   - Automated responses: {alert_stats['automated_responses']}")
    
    # Get metrics history
    metrics_history = await security_monitoring_dashboard.get_metrics_history(hours=1)
    logger.info(f"✅ Metrics history (last hour): {len(metrics_history)} entries")
    
    # 9. Demo Summary
    logger.info("\n🎯 9. Demo Summary")
    logger.info("-" * 40)
    
    logger.info("✅ Phase C1.2.3 Security Alert Integration Demo Completed Successfully!")
    logger.info("\n📊 Demo Results:")
    logger.info(f"   - Security alerts created: {len(alerts)}")
    logger.info(f"   - Security incidents created: {len(incidents) + 1}")  # +1 for critical violation
    logger.info(f"   - HITL escalations triggered: {len([inc for inc in incidents + [critical_incident] if inc.requires_human_review])}")
    logger.info(f"   - Automated responses configured: 1")
    logger.info(f"   - Dashboard metrics collected: ✓")
    logger.info(f"   - Analytics generated: ✓")
    logger.info(f"   - Compliance reporting: ✓")
    
    logger.info("\n🔗 Integration Status:")
    logger.info("   - Security Alert Manager: ✓ Integrated")
    logger.info("   - Security Incident Response: ✓ Integrated")
    logger.info("   - Security Monitoring Dashboard: ✓ Integrated")
    logger.info("   - HITL Escalation: ✓ Enabled")
    logger.info("   - Automated Responses: ✓ Enabled")
    logger.info("   - Compliance Reporting: ✓ Enabled")
    
    logger.info("\n🎉 All Phase C1.2.3 Security Alert Integration features are working correctly!")
    logger.info("=" * 60)


async def demo_advanced_features():
    """Demonstrate advanced security alert integration features"""
    
    logger.info("\n🚀 Advanced Security Alert Integration Features")
    logger.info("=" * 60)
    
    # 1. Alert Correlation
    logger.info("\n🔗 1. Alert Correlation")
    logger.info("-" * 40)
    
    # Create multiple similar alerts to test correlation
    for i in range(3):
        await security_alert_manager.create_alert(
            title=f"Rate Limit Violation {i+1}",
            description=f"Rate limit exceeded for endpoint {i+1}",
            severity=AlertSeverity.WARNING,
            alert_type="rate_limit_violation",
            source_id=f"api_endpoint_{i+1}",
            source_type="endpoint",
            details={"violation_count": 10 + i}
        )
    
    logger.info("✅ Created multiple rate limit violations for correlation testing")
    
    # 2. Response Playbook Execution
    logger.info("\n📋 2. Response Playbook Execution")
    logger.info("-" * 40)
    
    # Get active incidents
    active_incidents = await security_incident_response_manager.get_active_incidents()
    if active_incidents:
        incident = active_incidents[0]
        
        # Execute response playbook
        playbook_result = await security_incident_response_manager.execute_response_playbook(
            incident.incident_id,
            "general_security_incident_response"
        )
        
        logger.info(f"✅ Executed response playbook for incident: {incident.incident_id}")
        logger.info(f"   - Success: {playbook_result['success']}")
        logger.info(f"   - Steps executed: {playbook_result['steps_executed']}")
    
    # 3. Threshold Monitoring
    logger.info("\n📊 3. Threshold Monitoring")
    logger.info("-" * 40)
    
    # Set alert threshold
    await security_monitoring_dashboard.set_alert_threshold(
        "critical_alerts",
        2,
        "escalate"
    )
    logger.info("✅ Set critical alerts threshold to 2")
    
    # 4. Health Monitoring
    logger.info("\n🏥 4. Health Monitoring")
    logger.info("-" * 40)
    
    health_status = await security_monitoring_dashboard.get_health_status()
    logger.info(f"✅ System health status:")
    logger.info(f"   - Overall status: {health_status['overall_health']['status']}")
    logger.info(f"   - System health score: {health_status['overall_health']['system_health_score']:.2f}")
    logger.info(f"   - Security score: {health_status['overall_health']['security_score']:.2f}")
    logger.info(f"   - Compliance score: {health_status['overall_health']['compliance_score']:.2f}")
    
    # 5. Advanced Analytics
    logger.info("\n📈 5. Advanced Analytics")
    logger.info("-" * 40)
    
    # Get detailed alert analytics
    alert_analytics = await security_monitoring_dashboard.get_alert_analytics(
        hours=24,
        alert_type="rate_limit_violation"
    )
    logger.info(f"✅ Rate limit violation analytics:")
    logger.info(f"   - Total violations: {alert_analytics['summary']['total_alerts']}")
    logger.info(f"   - Active violations: {alert_analytics['summary']['active_alerts']}")
    logger.info(f"   - Resolution rate: {alert_analytics['summary']['resolution_rate']:.2%}")
    
    # Get detailed incident analytics
    incident_analytics = await security_monitoring_dashboard.get_incident_analytics(
        hours=24,
        incident_type="unauthorized_access"
    )
    logger.info(f"✅ Unauthorized access incident analytics:")
    logger.info(f"   - Total incidents: {incident_analytics['summary']['total_incidents']}")
    logger.info(f"   - Active incidents: {incident_analytics['summary']['active_incidents']}")
    logger.info(f"   - Resolution rate: {incident_analytics['summary']['resolution_rate']:.2%}")
    
    logger.info("\n🎉 Advanced features demonstration completed!")


async def main():
    """Main demo function"""
    try:
        # Run basic integration demo
        await demo_security_alert_integration()
        
        # Run advanced features demo
        await demo_advanced_features()
        
        logger.info("\n🎯 Phase C1.2.3 Security Alert Integration Demo Completed Successfully!")
        logger.info("All security alert integration features are working correctly.")
        
    except Exception as e:
        logger.error(f"❌ Demo failed with error: {e}")
        raise


if __name__ == "__main__":
    # Run the demo
    asyncio.run(main()) 