"""
Alert Manager Agent for Phase 5.3.

This agent is responsible for managing alerts including:
- Alert processing and routing
- Notification delivery
- Alert escalation
- Alert correlation and deduplication
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from enum import Enum
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.monitoring import (
    Alert, AlertSeverity, AlertStatus, SystemComponent
)
from ..utils.error_handling import Error, ErrorCode, ErrorSeverity
from pydantic import BaseModel, Field


class NotificationChannel(str, Enum):
    """Types of notification channels"""
    LOG = "log"
    EMAIL = "email"
    SLACK = "slack"
    WEBHOOK = "webhook"
    HITL = "hitl"


class NotificationPriority(str, Enum):
    """Notification priority levels"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class AlertNotification(BaseModel):
    """Alert notification model"""
    id: str = Field(description="Unique notification identifier")
    alert_id: str = Field(description="Associated alert ID")
    channel: NotificationChannel = Field(description="Notification channel")
    priority: NotificationPriority = Field(description="Notification priority")
    message: str = Field(description="Notification message")
    recipients: List[str] = Field(default_factory=list, description="Notification recipients")
    sent_at: Optional[datetime] = Field(default=None, description="When notification was sent")
    delivered: bool = Field(default=False, description="Whether notification was delivered")
    delivery_error: Optional[str] = Field(default=None, description="Delivery error message")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional notification metadata")


class AlertCorrelation(BaseModel):
    """Alert correlation model"""
    id: str = Field(description="Unique correlation identifier")
    alert_ids: List[str] = Field(description="Correlated alert IDs")
    correlation_type: str = Field(description="Type of correlation")
    confidence: float = Field(description="Correlation confidence (0-1)")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Correlation creation timestamp")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Correlation metadata")


class AlertManagerAgent(Agent):
    """
    Alert Manager Agent that handles alert processing, notification,
    and escalation across the system.
    """
    
    def __init__(self, name: str = "alert_manager"):
        super().__init__(
            name=name,
            instruction="""You are an Alert Manager Agent responsible for comprehensive
            alert management and notification. Your role is to:
            
            1. Process and route alerts to appropriate channels
            2. Correlate related alerts to reduce noise
            3. Escalate critical alerts to human intervention
            4. Manage notification delivery and tracking
            5. Provide alert analytics and insights
            
            Always prioritize critical alerts and ensure timely delivery.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # Alert management state
        self.alerts: Dict[str, Alert] = {}
        self.notifications: Dict[str, AlertNotification] = {}
        self.correlations: Dict[str, AlertCorrelation] = {}
        self.escalation_rules: Dict[str, Dict[str, Any]] = {}
        
        # Notification channels
        self.notification_channels: Dict[NotificationChannel, bool] = {
            NotificationChannel.LOG: True,
            NotificationChannel.EMAIL: False,
            NotificationChannel.SLACK: False,
            NotificationChannel.WEBHOOK: False,
            NotificationChannel.HITL: True
        }
        
        # Processing tasks
        self.processing_tasks: Set[asyncio.Task] = set()
        self.is_running = False
        
        # Setup default escalation rules
        self._setup_default_escalation_rules()
    
    def _setup_default_escalation_rules(self):
        """Setup default escalation rules"""
        self.escalation_rules = {
            "critical_immediate": {
                "severity": AlertSeverity.CRITICAL,
                "delay": timedelta(minutes=0),
                "channels": [NotificationChannel.HITL, NotificationChannel.LOG],
                "priority": NotificationPriority.URGENT
            },
            "error_escalation": {
                "severity": AlertSeverity.ERROR,
                "delay": timedelta(minutes=5),
                "channels": [NotificationChannel.HITL, NotificationChannel.LOG],
                "priority": NotificationPriority.HIGH
            },
            "warning_escalation": {
                "severity": AlertSeverity.WARNING,
                "delay": timedelta(minutes=15),
                "channels": [NotificationChannel.LOG],
                "priority": NotificationPriority.NORMAL
            },
            "info_logging": {
                "severity": AlertSeverity.INFO,
                "delay": timedelta(minutes=0),
                "channels": [NotificationChannel.LOG],
                "priority": NotificationPriority.LOW
            }
        }
    
    async def start_alert_processing(self):
        """Start the alert processing system"""
        if self.is_running:
            logger.warning("Alert processing system is already running")
            return
        
        self.is_running = True
        logger.info("Starting alert processing system")
        
        # Start processing tasks
        tasks = [
            asyncio.create_task(self._alert_processing_loop()),
            asyncio.create_task(self._correlation_analysis_loop()),
            asyncio.create_task(self._notification_delivery_loop()),
            asyncio.create_task(self._escalation_check_loop())
        ]
        
        self.processing_tasks.update(tasks)
        
        # Wait for all tasks to complete (they run indefinitely)
        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            logger.info("Alert processing tasks cancelled")
        except Exception as e:
            logger.exception("Error in alert processing tasks")
        finally:
            self.is_running = False
    
    async def stop_alert_processing(self):
        """Stop the alert processing system"""
        logger.info("Stopping alert processing system")
        self.is_running = False
        
        # Cancel all processing tasks
        for task in self.processing_tasks:
            task.cancel()
        
        # Wait for tasks to complete
        if self.processing_tasks:
            await asyncio.gather(*self.processing_tasks, return_exceptions=True)
            self.processing_tasks.clear()
        
        logger.info("Alert processing system stopped")
    
    async def _alert_processing_loop(self):
        """Main alert processing loop"""
        while self.is_running:
            try:
                # Process any new alerts
                await self._process_new_alerts()
                await asyncio.sleep(5)  # Check every 5 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in alert processing loop")
                await asyncio.sleep(5)
    
    async def _correlation_analysis_loop(self):
        """Alert correlation analysis loop"""
        while self.is_running:
            try:
                await self._analyze_alert_correlations()
                await asyncio.sleep(30)  # Check every 30 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in correlation analysis loop")
                await asyncio.sleep(5)
    
    async def _notification_delivery_loop(self):
        """Notification delivery loop"""
        while self.is_running:
            try:
                await self._deliver_pending_notifications()
                await asyncio.sleep(10)  # Check every 10 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in notification delivery loop")
                await asyncio.sleep(5)
    
    async def _escalation_check_loop(self):
        """Alert escalation check loop"""
        while self.is_running:
            try:
                await self._check_escalations()
                await asyncio.sleep(60)  # Check every minute
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in escalation check loop")
                await asyncio.sleep(5)
    
    async def process_alert(self, alert: Alert) -> str:
        """Process a new alert"""
        try:
            # Store the alert
            self.alerts[alert.id] = alert
            
            # Check for correlation with existing alerts
            await self._check_alert_correlation(alert)
            
            # Determine escalation strategy
            escalation_rule = self._get_escalation_rule(alert.severity)
            
            # Create notifications based on escalation rule
            notification_ids = []
            for channel in escalation_rule["channels"]:
                if self.notification_channels.get(channel, False):
                    notification = await self._create_notification(
                        alert, channel, escalation_rule["priority"]
                    )
                    notification_ids.append(notification.id)
            
            logger.info(f"Processed alert {alert.id}: {len(notification_ids)} notifications created")
            return alert.id
            
        except Exception as e:
            logger.exception(f"Error processing alert {alert.id}")
            raise
    
    async def _process_new_alerts(self):
        """Process any new alerts in the queue"""
        # This would typically check a queue or receive alerts from the system monitor
        # For now, we'll just process any alerts that haven't been processed yet
        pass
    
    async def _check_alert_correlation(self, alert: Alert):
        """Check if an alert correlates with existing alerts"""
        try:
            # Find similar alerts based on component, severity, and tags
            similar_alerts = []
            for existing_alert in self.alerts.values():
                if existing_alert.id == alert.id:
                    continue
                
                # Check for correlation based on component and tags
                if (existing_alert.component == alert.component and
                    existing_alert.severity == alert.severity and
                    existing_alert.status == AlertStatus.ACTIVE):
                    
                    # Check for tag overlap
                    common_tags = set(existing_alert.tags) & set(alert.tags)
                    if common_tags:
                        similar_alerts.append(existing_alert)
            
            # If we found similar alerts, create a correlation
            if similar_alerts:
                correlation_id = f"correlation_{len(self.correlations) + 1}"
                correlation = AlertCorrelation(
                    id=correlation_id,
                    alert_ids=[alert.id] + [a.id for a in similar_alerts],
                    correlation_type="similar_alerts",
                    confidence=0.8,  # High confidence for similar alerts
                    metadata={
                        "common_tags": list(set(alert.tags) & set(similar_alerts[0].tags)),
                        "component": alert.component.value,
                        "severity": alert.severity.value
                    }
                )
                
                self.correlations[correlation_id] = correlation
                logger.info(f"Created correlation {correlation_id} for {len(correlation.alert_ids)} alerts")
                
        except Exception as e:
            logger.exception(f"Error checking alert correlation for {alert.id}")
    
    async def _analyze_alert_correlations(self):
        """Analyze and update alert correlations"""
        try:
            # This would perform more sophisticated correlation analysis
            # For now, we'll just clean up old correlations
            cutoff_time = datetime.utcnow() - timedelta(hours=24)
            old_correlations = [
                corr_id for corr_id, correlation in self.correlations.items()
                if correlation.created_at < cutoff_time
            ]
            
            for corr_id in old_correlations:
                del self.correlations[corr_id]
                
        except Exception as e:
            logger.exception("Error analyzing alert correlations")
    
    def _get_escalation_rule(self, severity: AlertSeverity) -> Dict[str, Any]:
        """Get the appropriate escalation rule for an alert severity"""
        if severity == AlertSeverity.CRITICAL:
            return self.escalation_rules["critical_immediate"]
        elif severity == AlertSeverity.ERROR:
            return self.escalation_rules["error_escalation"]
        elif severity == AlertSeverity.WARNING:
            return self.escalation_rules["warning_escalation"]
        else:
            return self.escalation_rules["info_logging"]
    
    async def _create_notification(
        self,
        alert: Alert,
        channel: NotificationChannel,
        priority: NotificationPriority
    ) -> AlertNotification:
        """Create a notification for an alert"""
        notification_id = f"notification_{alert.id}_{channel.value}_{datetime.utcnow().timestamp()}"
        
        # Generate notification message
        message = await self._generate_notification_message(alert, channel, priority)
        
        # Determine recipients
        recipients = await self._get_notification_recipients(alert, channel, priority)
        
        notification = AlertNotification(
            id=notification_id,
            alert_id=alert.id,
            channel=channel,
            priority=priority,
            message=message,
            recipients=recipients,
            metadata={
                "alert_severity": alert.severity.value,
                "alert_component": alert.component.value,
                "alert_tags": alert.tags
            }
        )
        
        self.notifications[notification_id] = notification
        logger.info(f"Created notification {notification_id} for alert {alert.id}")
        
        return notification
    
    async def _generate_notification_message(
        self,
        alert: Alert,
        channel: NotificationChannel,
        priority: NotificationPriority
    ) -> str:
        """Generate a notification message for an alert"""
        try:
            # Use LLM to generate appropriate message based on channel and priority
            prompt = f"""
            Generate a notification message for an alert with the following details:
            
            Alert Title: {alert.title}
            Alert Message: {alert.message}
            Severity: {alert.severity.value}
            Component: {alert.component.value}
            Channel: {channel.value}
            Priority: {priority.value}
            Tags: {', '.join(alert.tags)}
            
            Generate a clear, concise message appropriate for the {channel.value} channel
            with {priority.value} priority. Include relevant details and any recommended actions.
            """
            
            response = await self.llm.generate_str(
                message=prompt,
                request_params=self.llm.RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.3
                )
            )
            
            return response.strip()
            
        except Exception as e:
            logger.exception(f"Error generating notification message for alert {alert.id}")
            # Fallback message
            return f"[{alert.severity.value.upper()}] {alert.title}: {alert.message}"
    
    async def _get_notification_recipients(
        self,
        alert: Alert,
        channel: NotificationChannel,
        priority: NotificationPriority
    ) -> List[str]:
        """Get notification recipients based on alert and channel"""
        # This would typically look up recipients from configuration
        # For now, return default recipients based on severity and channel
        
        if channel == NotificationChannel.HITL:
            return ["human_operator"]
        elif channel == NotificationChannel.EMAIL:
            if alert.severity in [AlertSeverity.CRITICAL, AlertSeverity.ERROR]:
                return ["admin@example.com", "ops@example.com"]
            else:
                return ["ops@example.com"]
        elif channel == NotificationChannel.SLACK:
            if alert.severity == AlertSeverity.CRITICAL:
                return ["#alerts-critical", "#ops"]
            elif alert.severity == AlertSeverity.ERROR:
                return ["#alerts", "#ops"]
            else:
                return ["#alerts"]
        else:
            return []
    
    async def _deliver_pending_notifications(self):
        """Deliver pending notifications"""
        try:
            pending_notifications = [
                notif for notif in self.notifications.values()
                if not notif.delivered and not notif.sent_at
            ]
            
            for notification in pending_notifications:
                try:
                    await self._deliver_notification(notification)
                    notification.sent_at = datetime.utcnow()
                    notification.delivered = True
                    logger.info(f"Delivered notification {notification.id}")
                    
                except Exception as e:
                    notification.delivery_error = str(e)
                    logger.error(f"Failed to deliver notification {notification.id}: {e}")
                    
        except Exception as e:
            logger.exception("Error delivering pending notifications")
    
    async def _deliver_notification(self, notification: AlertNotification):
        """Deliver a notification through the specified channel"""
        try:
            if notification.channel == NotificationChannel.LOG:
                await self._deliver_log_notification(notification)
            elif notification.channel == NotificationChannel.EMAIL:
                await self._deliver_email_notification(notification)
            elif notification.channel == NotificationChannel.SLACK:
                await self._deliver_slack_notification(notification)
            elif notification.channel == NotificationChannel.WEBHOOK:
                await self._deliver_webhook_notification(notification)
            elif notification.channel == NotificationChannel.HITL:
                await self._deliver_hitl_notification(notification)
            else:
                raise ValueError(f"Unknown notification channel: {notification.channel}")
                
        except Exception as e:
            logger.exception(f"Error delivering notification {notification.id}")
            raise
    
    async def _deliver_log_notification(self, notification: AlertNotification):
        """Deliver notification via logging"""
        log_level = "warning"
        if notification.priority == NotificationPriority.URGENT:
            log_level = "error"
        elif notification.priority == NotificationPriority.LOW:
            log_level = "info"
        
        getattr(logger, log_level)(
            f"[ALERT] {notification.message}",
            extra={
                "notification_id": notification.id,
                "alert_id": notification.alert_id,
                "priority": notification.priority.value,
                "recipients": notification.recipients
            }
        )
    
    async def _deliver_email_notification(self, notification: AlertNotification):
        """Deliver notification via email"""
        # This would integrate with an email service
        # For now, just log the email notification
        logger.info(f"EMAIL NOTIFICATION: {notification.message} to {notification.recipients}")
    
    async def _deliver_slack_notification(self, notification: AlertNotification):
        """Deliver notification via Slack"""
        # This would integrate with Slack API
        # For now, just log the Slack notification
        logger.info(f"SLACK NOTIFICATION: {notification.message} to {notification.recipients}")
    
    async def _deliver_webhook_notification(self, notification: AlertNotification):
        """Deliver notification via webhook"""
        # This would make HTTP requests to configured webhooks
        # For now, just log the webhook notification
        logger.info(f"WEBHOOK NOTIFICATION: {notification.message}")
    
    async def _deliver_hitl_notification(self, notification: AlertNotification):
        """Deliver notification via Human-in-the-Loop system"""
        # This would integrate with the HITL system
        # For now, just log the HITL notification
        logger.info(f"HITL NOTIFICATION: {notification.message} to {notification.recipients}")
    
    async def _check_escalations(self):
        """Check for alerts that need escalation"""
        try:
            current_time = datetime.utcnow()
            
            for alert in self.alerts.values():
                if alert.status != AlertStatus.ACTIVE:
                    continue
                
                # Check if alert should be escalated
                escalation_rule = self._get_escalation_rule(alert.severity)
                escalation_delay = escalation_rule["delay"]
                
                if current_time > alert.created_at + escalation_delay:
                    # Check if already escalated
                    existing_notifications = [
                        n for n in self.notifications.values()
                        if n.alert_id == alert.id and n.channel == NotificationChannel.HITL
                    ]
                    
                    if not existing_notifications:
                        # Create escalation notification
                        escalation_notification = await self._create_notification(
                            alert,
                            NotificationChannel.HITL,
                            NotificationPriority.HIGH
                        )
                        
                        logger.warning(f"Escalated alert {alert.id} to HITL")
                        
        except Exception as e:
            logger.exception("Error checking escalations")
    
    async def get_alert_summary(self) -> Dict[str, Any]:
        """Get a summary of alert management state"""
        try:
            active_alerts = [a for a in self.alerts.values() if a.status == AlertStatus.ACTIVE]
            
            # Count by severity
            severity_counts = {}
            for severity in AlertSeverity:
                severity_counts[severity.value] = len([
                    a for a in active_alerts if a.severity == severity
                ])
            
            # Count by component
            component_counts = {}
            for component in SystemComponent:
                component_counts[component.value] = len([
                    a for a in active_alerts if a.component == component
                ])
            
            # Notification statistics
            total_notifications = len(self.notifications)
            delivered_notifications = len([
                n for n in self.notifications.values() if n.delivered
            ])
            failed_notifications = len([
                n for n in self.notifications.values() if n.delivery_error
            ])
            
            return {
                "total_alerts": len(self.alerts),
                "active_alerts": len(active_alerts),
                "severity_distribution": severity_counts,
                "component_distribution": component_counts,
                "total_notifications": total_notifications,
                "delivered_notifications": delivered_notifications,
                "failed_notifications": failed_notifications,
                "active_correlations": len(self.correlations),
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.exception("Error generating alert summary")
            return {"error": str(e)}
    
    async def acknowledge_alert(self, alert_id: str, acknowledged_by: str) -> bool:
        """Acknowledge an alert"""
        if alert_id not in self.alerts:
            return False
        
        alert = self.alerts[alert_id]
        alert.status = AlertStatus.ACKNOWLEDGED
        alert.acknowledged_at = datetime.utcnow()
        alert.acknowledged_by = acknowledged_by
        alert.updated_at = datetime.utcnow()
        
        # Create acknowledgment notification
        ack_notification = await self._create_notification(
            alert,
            NotificationChannel.LOG,
            NotificationPriority.LOW
        )
        
        logger.info(f"Alert {alert_id} acknowledged by {acknowledged_by}")
        return True
    
    async def resolve_alert(self, alert_id: str, resolved_by: str) -> bool:
        """Resolve an alert"""
        if alert_id not in self.alerts:
            return False
        
        alert = self.alerts[alert_id]
        alert.status = AlertStatus.RESOLVED
        alert.resolved_at = datetime.utcnow()
        alert.resolved_by = resolved_by
        alert.updated_at = datetime.utcnow()
        
        # Create resolution notification
        resolution_notification = await self._create_notification(
            alert,
            NotificationChannel.LOG,
            NotificationPriority.LOW
        )
        
        logger.info(f"Alert {alert_id} resolved by {resolved_by}")
        return True
    
    def enable_notification_channel(self, channel: NotificationChannel):
        """Enable a notification channel"""
        self.notification_channels[channel] = True
        logger.info(f"Enabled notification channel: {channel.value}")
    
    def disable_notification_channel(self, channel: NotificationChannel):
        """Disable a notification channel"""
        self.notification_channels[channel] = False
        logger.info(f"Disabled notification channel: {channel.value}")
    
    async def add_escalation_rule(self, rule_name: str, rule_config: Dict[str, Any]):
        """Add a new escalation rule"""
        self.escalation_rules[rule_name] = rule_config
        logger.info(f"Added escalation rule: {rule_name}")
    
    async def remove_escalation_rule(self, rule_name: str):
        """Remove an escalation rule"""
        if rule_name in self.escalation_rules:
            del self.escalation_rules[rule_name]
            logger.info(f"Removed escalation rule: {rule_name}")
    
    def get_notification_channels(self) -> Dict[NotificationChannel, bool]:
        """Get the current notification channel status"""
        return self.notification_channels.copy()
    
    def get_escalation_rules(self) -> Dict[str, Dict[str, Any]]:
        """Get the current escalation rules"""
        return self.escalation_rules.copy() 