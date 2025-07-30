"""
Phase 5.3 Monitoring and Alert System Demo.

This demo showcases the comprehensive monitoring and alert system including:
- System monitoring and metrics collection
- Alert generation and management
- Notification delivery
- Health reporting and recommendations
- Integration with existing systems
"""

import asyncio
import time
from datetime import datetime, timedelta
from loguru import logger

from src.workflows.monitoring_workflow import MonitoringWorkflow
from src.models.monitoring import (
    Alert, AlertSeverity, AlertStatus, SystemComponent
)


class MonitoringDemo:
    """Demo class for showcasing the monitoring system"""
    
    def __init__(self):
        self.monitoring_workflow = MonitoringWorkflow()
        self.demo_alerts = []
        self.demo_start_time = datetime.utcnow()
    
    async def run_demo(self):
        """Run the complete monitoring demo"""
        logger.info("🚀 Starting Phase 5.3 Monitoring and Alert System Demo")
        
        try:
            # Start the monitoring system
            await self._start_monitoring_system()
            
            # Run demo scenarios
            await self._demo_basic_monitoring()
            await self._demo_alert_generation()
            await self._demo_alert_correlation()
            await self._demo_health_reporting()
            await self._demo_alert_management()
            await self._demo_performance_optimization()
            await self._demo_integration_scenarios()
            
            # Show final status
            await self._show_final_status()
            
        except Exception as e:
            logger.exception("Error in monitoring demo")
        finally:
            # Stop the monitoring system
            await self._stop_monitoring_system()
    
    async def _start_monitoring_system(self):
        """Start the monitoring system"""
        logger.info("📊 Starting monitoring system...")
        
        # Start the monitoring workflow
        await self.monitoring_workflow.start_monitoring_system()
        
        # Wait for system to initialize
        await asyncio.sleep(5)
        
        logger.info("✅ Monitoring system started successfully")
    
    async def _stop_monitoring_system(self):
        """Stop the monitoring system"""
        logger.info("🛑 Stopping monitoring system...")
        await self.monitoring_workflow.stop_monitoring_system()
        logger.info("✅ Monitoring system stopped")
    
    async def _demo_basic_monitoring(self):
        """Demo basic monitoring functionality"""
        logger.info("\n📈 Demo 1: Basic System Monitoring")
        logger.info("=" * 50)
        
        # Wait for some metrics to be collected
        logger.info("Collecting system metrics...")
        await asyncio.sleep(10)
        
        # Get monitoring summary
        summary = await self.monitoring_workflow.system_monitor.get_monitoring_summary()
        
        logger.info(f"📊 System Status: {summary.system_status}")
        logger.info(f"📈 Metrics Collected: {len(self.monitoring_workflow.system_monitor.metrics)}")
        logger.info(f"💾 Resource Usage Data: {len(self.monitoring_workflow.system_monitor.resource_usage)}")
        logger.info(f"🏥 Health Checks: {len(self.monitoring_workflow.system_monitor.system_health)}")
        
        # Show some sample metrics
        if self.monitoring_workflow.system_monitor.metrics:
            latest_metrics = self.monitoring_workflow.system_monitor.metrics[-5:]
            logger.info("📊 Latest Metrics:")
            for metric in latest_metrics:
                logger.info(f"  - {metric.name}: {metric.value} {metric.unit}")
    
    async def _demo_alert_generation(self):
        """Demo alert generation"""
        logger.info("\n🚨 Demo 2: Alert Generation")
        logger.info("=" * 50)
        
        # Create various types of alerts
        alert_scenarios = [
            {
                "title": "High CPU Usage Detected",
                "message": "CPU usage has exceeded 85% for the last 5 minutes",
                "severity": AlertSeverity.WARNING,
                "component": SystemComponent.SYSTEM,
                "tags": ["performance", "cpu"]
            },
            {
                "title": "Docker Container Failure",
                "message": "Container 'web-app' has stopped unexpectedly",
                "severity": AlertSeverity.ERROR,
                "component": SystemComponent.DOCKER,
                "tags": ["docker", "container", "failure"]
            },
            {
                "title": "Critical System Error",
                "message": "Database connection pool exhausted",
                "severity": AlertSeverity.CRITICAL,
                "component": SystemComponent.DATABASE,
                "tags": ["database", "critical", "connection"]
            },
            {
                "title": "Network Latency High",
                "message": "Average response time exceeds 2 seconds",
                "severity": AlertSeverity.WARNING,
                "component": SystemComponent.NETWORK,
                "tags": ["network", "performance", "latency"]
            }
        ]
        
        for scenario in alert_scenarios:
            alert = await self.monitoring_workflow.create_custom_alert(
                title=scenario["title"],
                message=scenario["message"],
                severity=scenario["severity"],
                component=scenario["component"],
                tags=scenario["tags"]
            )
            
            self.demo_alerts.append(alert)
            logger.info(f"🚨 Created {alert.severity.value} alert: {alert.title}")
            await asyncio.sleep(2)  # Small delay between alerts
        
        # Show alert summary
        alert_summary = await self.monitoring_workflow.alert_manager.get_alert_summary()
        logger.info(f"\n📋 Alert Summary:")
        logger.info(f"  - Total Alerts: {alert_summary['total_alerts']}")
        logger.info(f"  - Active Alerts: {alert_summary['active_alerts']}")
        logger.info(f"  - Critical: {alert_summary['critical_alerts']}")
        logger.info(f"  - Errors: {alert_summary['error_alerts']}")
        logger.info(f"  - Warnings: {alert_summary['warning_alerts']}")
    
    async def _demo_alert_correlation(self):
        """Demo alert correlation"""
        logger.info("\n🔗 Demo 3: Alert Correlation")
        logger.info("=" * 50)
        
        # Create correlated alerts
        correlated_alerts = [
            {
                "title": "Service A High Response Time",
                "message": "Service A response time is 3.2 seconds",
                "severity": AlertSeverity.WARNING,
                "component": SystemComponent.AGENT,
                "tags": ["service", "performance", "response_time"]
            },
            {
                "title": "Service B High Response Time",
                "message": "Service B response time is 2.8 seconds",
                "severity": AlertSeverity.WARNING,
                "component": SystemComponent.AGENT,
                "tags": ["service", "performance", "response_time"]
            },
            {
                "title": "Service C High Response Time",
                "message": "Service C response time is 3.5 seconds",
                "severity": AlertSeverity.WARNING,
                "component": SystemComponent.AGENT,
                "tags": ["service", "performance", "response_time"]
            }
        ]
        
        for scenario in correlated_alerts:
            alert = await self.monitoring_workflow.create_custom_alert(
                title=scenario["title"],
                message=scenario["message"],
                severity=scenario["severity"],
                component=scenario["component"],
                tags=scenario["tags"]
            )
            await asyncio.sleep(1)
        
        # Wait for correlation analysis
        await asyncio.sleep(5)
        
        # Show correlations
        correlations = self.monitoring_workflow.alert_manager.correlations
        logger.info(f"🔗 Found {len(correlations)} alert correlations:")
        
        for corr_id, correlation in correlations.items():
            logger.info(f"  - {corr_id}: {len(correlation.alert_ids)} alerts correlated")
            logger.info(f"    Type: {correlation.correlation_type}")
            logger.info(f"    Confidence: {correlation.confidence:.2f}")
    
    async def _demo_health_reporting(self):
        """Demo health reporting"""
        logger.info("\n🏥 Demo 4: Health Reporting")
        logger.info("=" * 50)
        
        # Generate health report
        health_report = await self.monitoring_workflow._generate_health_report()
        
        logger.info(f"🏥 System Health Status: {health_report['system_status']}")
        logger.info(f"📊 Uptime: {health_report['uptime']:.1f} seconds")
        logger.info(f"📈 Metrics Collected: {health_report['metrics_collected']}")
        logger.info(f"🚨 Alerts Processed: {health_report['alerts_processed']}")
        logger.info(f"📧 Notifications Sent: {health_report['notifications_sent']}")
        
        # Show resource issues
        if health_report['resource_issues']:
            logger.info("⚠️ Resource Issues:")
            for issue in health_report['resource_issues']:
                logger.info(f"  - {issue}")
        else:
            logger.info("✅ No resource issues detected")
        
        # Show performance issues
        if health_report['performance_issues']:
            logger.info("⚠️ Performance Issues:")
            for issue in health_report['performance_issues']:
                logger.info(f"  - {issue}")
        else:
            logger.info("✅ No performance issues detected")
        
        # Show recommendations
        if health_report['recommendations']:
            logger.info("💡 Recommendations:")
            for i, rec in enumerate(health_report['recommendations'], 1):
                logger.info(f"  {i}. {rec}")
    
    async def _demo_alert_management(self):
        """Demo alert management"""
        logger.info("\n⚙️ Demo 5: Alert Management")
        logger.info("=" * 50)
        
        if not self.demo_alerts:
            logger.info("No demo alerts to manage")
            return
        
        # Acknowledge an alert
        alert_to_ack = self.demo_alerts[0]
        logger.info(f"👤 Acknowledging alert: {alert_to_ack.title}")
        
        success = await self.monitoring_workflow.acknowledge_alert(
            alert_to_ack.id, "demo_user"
        )
        
        if success:
            logger.info("✅ Alert acknowledged successfully")
        else:
            logger.error("❌ Failed to acknowledge alert")
        
        # Resolve an alert
        alert_to_resolve = self.demo_alerts[1] if len(self.demo_alerts) > 1 else alert_to_ack
        logger.info(f"✅ Resolving alert: {alert_to_resolve.title}")
        
        success = await self.monitoring_workflow.resolve_alert(
            alert_to_resolve.id, "demo_user"
        )
        
        if success:
            logger.info("✅ Alert resolved successfully")
        else:
            logger.error("❌ Failed to resolve alert")
        
        # Show updated alert summary
        alert_summary = await self.monitoring_workflow.alert_manager.get_alert_summary()
        logger.info(f"\n📋 Updated Alert Summary:")
        logger.info(f"  - Total Alerts: {alert_summary['total_alerts']}")
        logger.info(f"  - Active Alerts: {alert_summary['active_alerts']}")
        logger.info(f"  - Acknowledged: {alert_summary.get('acknowledged_alerts', 0)}")
        logger.info(f"  - Resolved: {alert_summary.get('resolved_alerts', 0)}")
    
    async def _demo_performance_optimization(self):
        """Demo performance optimization"""
        logger.info("\n⚡ Demo 6: Performance Optimization")
        logger.info("=" * 50)
        
        # Analyze monitoring performance
        performance_metrics = await self.monitoring_workflow._analyze_monitoring_performance()
        
        logger.info("📊 Monitoring Performance Analysis:")
        logger.info(f"  - System Efficiency: {performance_metrics.get('system_efficiency', 'unknown')}")
        
        if 'monitoring_overhead' in performance_metrics:
            overhead = performance_metrics['monitoring_overhead']
            logger.info(f"  - Metrics Collection Rate: {overhead.get('metrics_collection_rate', 0):.1f}/hour")
            logger.info(f"  - Alert Processing Rate: {overhead.get('alert_processing_rate', 0):.1f}/hour")
            logger.info(f"  - Notification Success Rate: {overhead.get('notification_success_rate', 0):.1f}%")
        
        if performance_metrics.get('performance_issues'):
            logger.info("⚠️ Performance Issues Detected:")
            for issue in performance_metrics['performance_issues']:
                logger.info(f"  - {issue}")
        else:
            logger.info("✅ No performance issues detected")
        
        # Show current configuration
        config = self.monitoring_workflow.system_monitor.get_config()
        logger.info(f"\n⚙️ Current Configuration:")
        logger.info(f"  - Metrics Interval: {config.metrics_interval}")
        logger.info(f"  - Health Check Interval: {config.health_check_interval}")
        logger.info(f"  - Alert Check Interval: {config.alert_check_interval}")
    
    async def _demo_integration_scenarios(self):
        """Demo integration scenarios"""
        logger.info("\n🔗 Demo 7: Integration Scenarios")
        logger.info("=" * 50)
        
        # Simulate integration with error handling workflow
        logger.info("🔧 Simulating integration with error handling workflow...")
        
        # Create a critical alert that would trigger error handling
        critical_alert = await self.monitoring_workflow.create_custom_alert(
            title="Critical Integration Test",
            message="This is a test critical alert for integration",
            severity=AlertSeverity.CRITICAL,
            component=SystemComponent.SYSTEM,
            tags=["integration", "test", "critical"]
        )
        
        logger.info(f"🚨 Created critical alert: {critical_alert.id}")
        logger.info("📋 This alert would be converted to an error and sent to error handling workflow")
        
        # Simulate integration with progress tracker
        logger.info("📊 Simulating integration with progress tracker...")
        logger.info("📈 Monitoring data would be sent to progress tracker for project state updates")
        
        # Show comprehensive status
        comprehensive_status = await self.monitoring_workflow.get_comprehensive_status()
        logger.info(f"\n📊 Comprehensive System Status:")
        logger.info(f"  - Monitoring System: {comprehensive_status['monitoring_system']['status']}")
        logger.info(f"  - System Health: {comprehensive_status['system_health']['system_status']}")
        logger.info(f"  - Components: {len(comprehensive_status['components'])}")
    
    async def _show_final_status(self):
        """Show final status"""
        logger.info("\n🎯 Demo Summary")
        logger.info("=" * 50)
        
        # Get final statistics
        demo_duration = (datetime.utcnow() - self.demo_start_time).total_seconds()
        
        comprehensive_status = await self.monitoring_workflow.get_comprehensive_status()
        alert_summary = await self.monitoring_workflow.alert_manager.get_alert_summary()
        
        logger.info(f"⏱️ Demo Duration: {demo_duration:.1f} seconds")
        logger.info(f"📊 Total Metrics Collected: {comprehensive_status['monitoring_system']['metrics_collected']}")
        logger.info(f"🚨 Total Alerts Processed: {comprehensive_status['monitoring_system']['alerts_processed']}")
        logger.info(f"📧 Total Notifications Sent: {comprehensive_status['monitoring_system']['notifications_sent']}")
        logger.info(f"🔗 Alert Correlations: {len(self.monitoring_workflow.alert_manager.correlations)}")
        logger.info(f"🏥 System Health: {comprehensive_status['system_health']['system_status']}")
        
        logger.info("\n✅ Phase 5.3 Monitoring and Alert System Demo Completed Successfully!")
        logger.info("🎉 The monitoring system is now ready for production use!")


async def main():
    """Main demo function"""
    demo = MonitoringDemo()
    await demo.run_demo()


if __name__ == "__main__":
    # Configure logging
    logger.remove()
    logger.add(
        lambda msg: print(msg, end=""),
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    
    # Run the demo
    asyncio.run(main()) 