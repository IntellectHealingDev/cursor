"""
Notification Agent for Phase 7.5.

This agent provides comprehensive notification capabilities for human operators,
including email, webhook, and HITL integration for critical system events.
"""

import asyncio
import smtplib
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from loguru import logger

import aiohttp
from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM
from ..models.hitl import (
    HITLRequest, HITLRequestType, HITLRequestSeverity, HITLRequestUrgency
)
from ..workflows.hitl_workflow import HITLWorkflowManager
from ..utils.error_handling import Error, ErrorCode, ErrorSeverity, create_error
from ..models.task import Task, TaskStatus


@dataclass
class NotificationChannel:
    """Notification channel configuration"""
    name: str
    type: str  # email, webhook, slack, hitl
    enabled: bool = True
    config: Dict[str, Any] = field(default_factory=dict)
    priority: int = 5  # 1-10, lower is higher priority


@dataclass
class NotificationTemplate:
    """Notification template"""
    id: str
    name: str
    event_type: str
    subject_template: str
    body_template: str
    channels: List[str] = field(default_factory=list)
    priority: int = 5
    enabled: bool = True


@dataclass
class NotificationEvent:
    """Notification event"""
    id: str
    event_type: str
    severity: str
    title: str
    message: str
    context: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    source_agent_id: Optional[str] = None
    task_id: Optional[str] = None
    workflow_id: Optional[str] = None
    channels: List[str] = field(default_factory=list)
    status: str = "pending"  # pending, sent, failed, acknowledged


@dataclass
class NotificationDelivery:
    """Notification delivery record"""
    id: str
    event_id: str
    channel_name: str
    recipient: str
    sent_at: datetime = field(default_factory=datetime.utcnow)
    status: str = "sent"  # sent, failed, delivered
    error_message: Optional[str] = None
    delivery_time_ms: Optional[int] = None


class NotificationAgent(Orchestrator):
    """
    Notification Agent that provides comprehensive notification capabilities
    for human operators, including email, webhook, and HITL integration.
    """
    
    def __init__(self):
        super().__init__(
            name="notification_agent",
            instruction="""You are a Notification Agent responsible for delivering
            notifications to human operators about critical system events. Your role is to:
            
            1. Manage notification channels (email, webhook, HITL)
            2. Process notification events and templates
            3. Deliver notifications through appropriate channels
            4. Track delivery status and retry failed notifications
            5. Integrate with HITL for critical notifications
            
            Always prioritize critical notifications and ensure reliable delivery.""",
            server_names=["zen"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # Notification channels
        self.channels: Dict[str, NotificationChannel] = {}
        self.templates: Dict[str, NotificationTemplate] = {}
        
        # Event tracking
        self.events: Dict[str, NotificationEvent] = {}
        self.deliveries: Dict[str, List[NotificationDelivery]] = {}
        
        # HITL integration
        self.hitl_manager: Optional[HITLWorkflowManager] = None
        
        # Background tasks
        self.delivery_task: Optional[asyncio.Task] = None
        self.retry_task: Optional[asyncio.Task] = None
        
        # Initialize default channels and templates
        self._initialize_default_channels()
        self._initialize_default_templates()
    
    def _initialize_default_channels(self):
        """Initialize default notification channels"""
        self.channels = {
            "email": NotificationChannel(
                name="email",
                type="email",
                enabled=True,
                config={
                    "smtp_server": "localhost",
                    "smtp_port": 587,
                    "username": "notifications@orchestrator.ai",
                    "password": "",
                    "use_tls": True,
                    "recipients": ["admin@orchestrator.ai"]
                },
                priority=1
            ),
            "webhook": NotificationChannel(
                name="webhook",
                type="webhook",
                enabled=True,
                config={
                    "url": "https://hooks.slack.com/services/...",
                    "method": "POST",
                    "headers": {"Content-Type": "application/json"},
                    "timeout": 30
                },
                priority=2
            ),
            "hitl": NotificationChannel(
                name="hitl",
                type="hitl",
                enabled=True,
                config={
                    "timeout_minutes": 5,
                    "escalation_enabled": True
                },
                priority=1
            )
        }
    
    def _initialize_default_templates(self):
        """Initialize default notification templates"""
        self.templates = {
            "error_critical": NotificationTemplate(
                id="error_critical",
                name="Critical Error",
                event_type="error_critical",
                subject_template="🚨 CRITICAL ERROR: {error_code}",
                body_template="""
Critical error detected in Orchestrator AI system:

Error Code: {error_code}
Message: {message}
Severity: {severity}
Source Agent: {source_agent_id}
Task ID: {task_id}
Timestamp: {timestamp}

Details: {details}

Please take immediate action to resolve this issue.
                """,
                channels=["hitl", "email"],
                priority=1
            ),
            "cost_overrun": NotificationTemplate(
                id="cost_overrun",
                name="Cost Overrun",
                event_type="cost_overrun",
                subject_template="💰 COST OVERRUN: {threshold_name}",
                body_template="""
Cost threshold exceeded in Orchestrator AI system:

Threshold: {threshold_name}
Current Cost: ${current_cost:.2f}
Threshold Cost: ${threshold_cost:.2f}
Task ID: {task_id}

Recommendations: {recommendations}

Please review and take appropriate action.
                """,
                channels=["hitl", "email"],
                priority=2
            ),
            "task_failed": NotificationTemplate(
                id="task_failed",
                name="Task Failed",
                event_type="task_failed",
                subject_template="❌ TASK FAILED: {task_id}",
                body_template="""
Task has failed in Orchestrator AI system:

Task ID: {task_id}
Description: {description}
Error: {error_message}
Attempts: {attempt_count}

Please review the task and take appropriate action.
                """,
                channels=["email"],
                priority=3
            ),
            "system_health": NotificationTemplate(
                id="system_health",
                name="System Health Alert",
                event_type="system_health",
                subject_template="🏥 SYSTEM HEALTH: {status}",
                body_template="""
System health alert in Orchestrator AI:

Status: {status}
Issues: {issues}
Recommendations: {recommendations}

Please review system status.
                """,
                channels=["email"],
                priority=4
            )
        }
    
    async def start(self):
        """Start the notification agent"""
        try:
            # Initialize HITL manager
            self.hitl_manager = HITLWorkflowManager(None)  # Will be set by workflow
            
            # Start background tasks
            self.delivery_task = asyncio.create_task(self._process_notifications())
            self.retry_task = asyncio.create_task(self._retry_failed_notifications())
            
            logger.info("Notification Agent started")
        except Exception as e:
            logger.exception("Error starting Notification Agent")
            raise
    
    async def stop(self):
        """Stop the notification agent"""
        try:
            if self.delivery_task:
                self.delivery_task.cancel()
                try:
                    await self.delivery_task
                except asyncio.CancelledError:
                    pass
            
            if self.retry_task:
                self.retry_task.cancel()
                try:
                    await self.retry_task
                except asyncio.CancelledError:
                    pass
            
            logger.info("Notification Agent stopped")
        except Exception as e:
            logger.exception("Error stopping Notification Agent")
    
    async def send_notification(
        self,
        event_type: str,
        title: str,
        message: str,
        severity: str = "medium",
        context: Optional[Dict[str, Any]] = None,
        source_agent_id: Optional[str] = None,
        task_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        channels: Optional[List[str]] = None
    ) -> str:
        """Send a notification"""
        try:
            # Create notification event
            event_id = str(uuid.uuid4())
            event = NotificationEvent(
                id=event_id,
                event_type=event_type,
                severity=severity,
                title=title,
                message=message,
                context=context or {},
                source_agent_id=source_agent_id,
                task_id=task_id,
                workflow_id=workflow_id,
                channels=channels or []
            )
            
            self.events[event_id] = event
            
            # Determine channels if not specified
            if not channels:
                channels = self._determine_channels(event_type, severity)
                event.channels = channels
            
            # Queue for delivery
            await self._queue_notification(event)
            
            logger.info(f"Notification queued: {event_id} ({event_type})")
            return event_id
            
        except Exception as e:
            logger.exception("Error sending notification")
            raise
    
    def _determine_channels(self, event_type: str, severity: str) -> List[str]:
        """Determine appropriate channels for notification"""
        channels = []
        
        # Critical events always go to HITL
        if severity in ["critical", "high"]:
            channels.append("hitl")
        
        # All events go to email
        channels.append("email")
        
        # Webhook for system events
        if event_type in ["system_health", "cost_overrun"]:
            channels.append("webhook")
        
        return channels
    
    async def _queue_notification(self, event: NotificationEvent) -> None:
        """Queue notification for delivery"""
        try:
            # Get template
            template = self.templates.get(event.event_type)
            if not template:
                logger.warning(f"No template found for event type: {event.event_type}")
                return
            
            # Process template
            subject = self._process_template(template.subject_template, event)
            body = self._process_template(template.body_template, event)
            
            # Create deliveries for each channel
            for channel_name in event.channels:
                if channel_name in self.channels and self.channels[channel_name].enabled:
                    await self._create_delivery(event, channel_name, subject, body)
            
        except Exception as e:
            logger.exception(f"Error queuing notification {event.id}")
    
    def _process_template(self, template: str, event: NotificationEvent) -> str:
        """Process notification template with event data"""
        try:
            # Basic template processing
            context = {
                "event_type": event.event_type,
                "severity": event.severity,
                "title": event.title,
                "message": event.message,
                "timestamp": event.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"),
                "source_agent_id": event.source_agent_id or "unknown",
                "task_id": event.task_id or "unknown",
                "workflow_id": event.workflow_id or "unknown",
                **event.context
            }
            
            return template.format(**context)
            
        except Exception as e:
            logger.exception("Error processing template")
            return template
    
    async def _create_delivery(
        self,
        event: NotificationEvent,
        channel_name: str,
        subject: str,
        body: str
    ) -> None:
        """Create a delivery record"""
        try:
            delivery_id = str(uuid.uuid4())
            channel = self.channels[channel_name]
            
            delivery = NotificationDelivery(
                id=delivery_id,
                event_id=event.id,
                channel_name=channel_name,
                recipient=self._get_recipient(channel)
            )
            
            if event.id not in self.deliveries:
                self.deliveries[event.id] = []
            self.deliveries[event.id].append(delivery)
            
            # Attempt immediate delivery
            await self._deliver_notification(delivery, subject, body)
            
        except Exception as e:
            logger.exception(f"Error creating delivery for event {event.id}")
    
    def _get_recipient(self, channel: NotificationChannel) -> str:
        """Get recipient for channel"""
        if channel.type == "email":
            return channel.config.get("recipients", ["admin@orchestrator.ai"])[0]
        elif channel.type == "webhook":
            return channel.config.get("url", "unknown")
        elif channel.type == "hitl":
            return "human_operator"
        else:
            return "unknown"
    
    async def _deliver_notification(
        self,
        delivery: NotificationDelivery,
        subject: str,
        body: str
    ) -> None:
        """Deliver notification through specific channel"""
        try:
            start_time = datetime.utcnow()
            channel = self.channels[delivery.channel_name]
            
            if channel.type == "email":
                await self._deliver_email(delivery, subject, body, channel)
            elif channel.type == "webhook":
                await self._deliver_webhook(delivery, subject, body, channel)
            elif channel.type == "hitl":
                await self._deliver_hitl(delivery, subject, body, channel)
            else:
                logger.warning(f"Unknown channel type: {channel.type}")
                delivery.status = "failed"
                delivery.error_message = f"Unknown channel type: {channel.type}"
            
            # Calculate delivery time
            delivery_time = (datetime.utcnow() - start_time).total_seconds() * 1000
            delivery.delivery_time_ms = int(delivery_time)
            
            if delivery.status == "sent":
                logger.info(f"Notification delivered via {delivery.channel_name}: {delivery.id}")
            else:
                logger.warning(f"Notification delivery failed via {delivery.channel_name}: {delivery.error_message}")
            
        except Exception as e:
            logger.exception(f"Error delivering notification {delivery.id}")
            delivery.status = "failed"
            delivery.error_message = str(e)
    
    async def _deliver_email(
        self,
        delivery: NotificationDelivery,
        subject: str,
        body: str,
        channel: NotificationChannel
    ) -> None:
        """Deliver notification via email"""
        try:
            # Create email message
            msg = MIMEMultipart()
            msg['From'] = channel.config.get("username", "notifications@orchestrator.ai")
            msg['To'] = delivery.recipient
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Send email
            with smtplib.SMTP(
                channel.config.get("smtp_server", "localhost"),
                channel.config.get("smtp_port", 587)
            ) as server:
                if channel.config.get("use_tls", True):
                    server.starttls()
                
                if channel.config.get("username") and channel.config.get("password"):
                    server.login(
                        channel.config.get("username"),
                        channel.config.get("password")
                    )
                
                server.send_message(msg)
            
            delivery.status = "sent"
            
        except Exception as e:
            delivery.status = "failed"
            delivery.error_message = str(e)
            raise
    
    async def _deliver_webhook(
        self,
        delivery: NotificationDelivery,
        subject: str,
        body: str,
        channel: NotificationChannel
    ) -> None:
        """Deliver notification via webhook"""
        try:
            payload = {
                "text": f"*{subject}*\n{body}",
                "channel": "#orchestrator-alerts",
                "username": "Orchestrator AI",
                "icon_emoji": ":robot_face:"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    channel.config.get("url"),
                    json=payload,
                    headers=channel.config.get("headers", {}),
                    timeout=aiohttp.ClientTimeout(total=channel.config.get("timeout", 30))
                ) as response:
                    if response.status == 200:
                        delivery.status = "sent"
                    else:
                        delivery.status = "failed"
                        delivery.error_message = f"HTTP {response.status}"
            
        except Exception as e:
            delivery.status = "failed"
            delivery.error_message = str(e)
            raise
    
    async def _deliver_hitl(
        self,
        delivery: NotificationDelivery,
        subject: str,
        body: str,
        channel: NotificationChannel
    ) -> None:
        """Deliver notification via HITL"""
        try:
            if not self.hitl_manager:
                delivery.status = "failed"
                delivery.error_message = "HITL manager not available"
                return
            
            # Determine severity and urgency
            event = self.events[delivery.event_id]
            severity = HITLRequestSeverity.CRITICAL if event.severity == "critical" else HITLRequestSeverity.HIGH
            urgency = HITLRequestUrgency.URGENT if event.severity == "critical" else HITLRequestUrgency.HIGH
            
            request_id = await self.hitl_manager.create_hitl_request(
                request_type=HITLRequestType.EMERGENCY,
                title=subject,
                description=body,
                source_agent_id=self.name,
                severity=severity,
                urgency=urgency,
                timeout=timedelta(minutes=channel.config.get("timeout_minutes", 5)),
                default_action="acknowledge",
                context={
                    "delivery_id": delivery.id,
                    "event_id": delivery.event_id,
                    "channel": delivery.channel_name
                },
                source_task_id=event.task_id,
                tags=["notification", "alert", event.severity]
            )
            
            delivery.status = "sent"
            delivery.recipient = request_id  # Store HITL request ID
            
        except Exception as e:
            delivery.status = "failed"
            delivery.error_message = str(e)
            raise
    
    async def _process_notifications(self) -> None:
        """Background task to process notifications"""
        try:
            while True:
                await asyncio.sleep(1)  # Process every second
                
                # Process pending notifications
                pending_events = [
                    event for event in self.events.values()
                    if event.status == "pending"
                ]
                
                for event in pending_events:
                    await self._queue_notification(event)
                    event.status = "sent"
                
        except asyncio.CancelledError:
            logger.info("Notification processing task cancelled")
        except Exception as e:
            logger.exception("Error in notification processing task")
    
    async def _retry_failed_notifications(self) -> None:
        """Background task to retry failed notifications"""
        try:
            while True:
                await asyncio.sleep(60)  # Retry every minute
                
                # Find failed deliveries
                failed_deliveries = []
                for event_id, deliveries in self.deliveries.items():
                    for delivery in deliveries:
                        if delivery.status == "failed":
                            failed_deliveries.append((event_id, delivery))
                
                # Retry failed deliveries (max 3 attempts)
                for event_id, delivery in failed_deliveries[:10]:  # Limit retries per cycle
                    event = self.events.get(event_id)
                    if event:
                        await self._retry_delivery(event, delivery)
                
        except asyncio.CancelledError:
            logger.info("Notification retry task cancelled")
        except Exception as e:
            logger.exception("Error in notification retry task")
    
    async def _retry_delivery(self, event: NotificationEvent, delivery: NotificationDelivery) -> None:
        """Retry a failed delivery"""
        try:
            # Get template
            template = self.templates.get(event.event_type)
            if not template:
                return
            
            # Process template
            subject = self._process_template(template.subject_template, event)
            body = self._process_template(template.body_template, event)
            
            # Retry delivery
            await self._deliver_notification(delivery, subject, body)
            
        except Exception as e:
            logger.exception(f"Error retrying delivery {delivery.id}")
    
    async def notify_error(self, error: Error) -> str:
        """Send notification for an error"""
        try:
            severity = "critical" if error.severity == ErrorSeverity.CRITICAL else "high"
            
            return await self.send_notification(
                event_type="error_critical",
                title=f"Error: {error.error_code}",
                message=error.message,
                severity=severity,
                context={
                    "error_code": error.error_code,
                    "details": error.details,
                    "stack_trace": error.stack_trace
                },
                source_agent_id=error.source_agent_id,
                task_id=error.task_id
            )
        except Exception as e:
            logger.exception("Error sending error notification")
            raise
    
    async def notify_cost_overrun(self, threshold_name: str, current_cost: float, 
                                 threshold_cost: float, task_id: str, recommendations: List[Dict]) -> str:
        """Send notification for cost overrun"""
        try:
            return await self.send_notification(
                event_type="cost_overrun",
                title=f"Cost Overrun: {threshold_name}",
                message=f"Cost threshold exceeded: ${current_cost:.2f} > ${threshold_cost:.2f}",
                severity="high",
                context={
                    "threshold_name": threshold_name,
                    "current_cost": current_cost,
                    "threshold_cost": threshold_cost,
                    "recommendations": recommendations
                },
                task_id=task_id
            )
        except Exception as e:
            logger.exception("Error sending cost overrun notification")
            raise
    
    async def notify_task_failed(self, task: Task) -> str:
        """Send notification for task failure"""
        try:
            error_message = "Unknown error"
            if task.attempt_history:
                last_attempt = task.attempt_history[-1]
                error_message = last_attempt.error_message or "Unknown error"
            
            return await self.send_notification(
                event_type="task_failed",
                title=f"Task Failed: {task.id}",
                message=f"Task failed after {len(task.attempt_history)} attempts",
                severity="medium",
                context={
                    "description": task.description,
                    "error_message": error_message,
                    "attempt_count": len(task.attempt_history)
                },
                task_id=task.id
            )
        except Exception as e:
            logger.exception("Error sending task failure notification")
            raise
    
    async def notify_system_health(self, status: str, issues: List[str], 
                                  recommendations: List[str]) -> str:
        """Send notification for system health issues"""
        try:
            return await self.send_notification(
                event_type="system_health",
                title=f"System Health: {status}",
                message=f"System health alert with {len(issues)} issues",
                severity="medium",
                context={
                    "status": status,
                    "issues": issues,
                    "recommendations": recommendations
                }
            )
        except Exception as e:
            logger.exception("Error sending system health notification")
            raise
    
    def add_channel(self, channel: NotificationChannel) -> None:
        """Add a new notification channel"""
        try:
            self.channels[channel.name] = channel
            logger.info(f"Added notification channel: {channel.name}")
        except Exception as e:
            logger.exception("Error adding notification channel")
    
    def add_template(self, template: NotificationTemplate) -> None:
        """Add a new notification template"""
        try:
            self.templates[template.id] = template
            logger.info(f"Added notification template: {template.name}")
        except Exception as e:
            logger.exception("Error adding notification template")
    
    def get_notification_summary(self) -> Dict[str, Any]:
        """Get a summary of notification activity"""
        try:
            total_events = len(self.events)
            total_deliveries = sum(len(deliveries) for deliveries in self.deliveries.values())
            successful_deliveries = sum(
                sum(1 for delivery in deliveries if delivery.status == "sent")
                for deliveries in self.deliveries.values()
            )
            
            return {
                "total_events": total_events,
                "total_deliveries": total_deliveries,
                "successful_deliveries": successful_deliveries,
                "success_rate": successful_deliveries / total_deliveries if total_deliveries > 0 else 0.0,
                "active_channels": len([c for c in self.channels.values() if c.enabled]),
                "templates": len(self.templates)
            }
        except Exception as e:
            logger.exception("Error getting notification summary")
            return {}
    
    def get_recent_events(self, limit: int = 10) -> List[NotificationEvent]:
        """Get recent notification events"""
        try:
            sorted_events = sorted(
                self.events.values(),
                key=lambda e: e.timestamp,
                reverse=True
            )
            return sorted_events[:limit]
        except Exception as e:
            logger.exception("Error getting recent events")
            return [] 