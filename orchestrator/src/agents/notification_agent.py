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
    HITLRequest, HITLRequestType, HITLRequestSeverity, HITLRequestUrgency,
    HITLWorkloadMetrics, HITLSystemMetrics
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
    escalation_level: int = 0  # 0 = no escalation, 1+ = escalation level
    timeout_at: Optional[datetime] = None
    default_action: Optional[str] = None


@dataclass
class NotificationDelivery:
    """Notification delivery record"""
    id: str
    event_id: str
    channel_name: str
    recipient: str
    sent_at: datetime = field(default_factory=datetime.utcnow)
    status: str = "sent"  # sent, failed, delivered, acknowledged
    error_message: Optional[str] = None
    delivery_time_ms: Optional[int] = None
    acknowledgment_at: Optional[datetime] = None
    escalation_level: int = 0


@dataclass
class OperatorWorkload:
    """Operator workload tracking"""
    operator_id: str
    operator_name: str
    current_requests: int = 0
    max_requests: int = 5
    response_time_avg: Optional[float] = None
    last_activity: Optional[datetime] = None
    is_available: bool = True
    specializations: List[str] = field(default_factory=list)
    workload_score: float = 0.0  # 0.0 = no load, 1.0 = overloaded


@dataclass
class NotificationMetrics:
    """Notification system metrics"""
    total_events: int = 0
    events_sent: int = 0
    events_failed: int = 0
    events_acknowledged: int = 0
    average_delivery_time: Optional[float] = None
    escalation_count: int = 0
    timeout_count: int = 0
    operator_utilization: Dict[str, float] = field(default_factory=dict)
    last_updated: datetime = field(default_factory=datetime.utcnow)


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
            6. Handle escalation notifications and operator workload balancing
            7. Manage timeout handling and default actions
            8. Provide performance monitoring and metrics
            
            Always prioritize critical notifications and ensure timely delivery.""",
            server_names=["zen", "dockashell", "github", "hitl"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # Notification state
        self.channels: Dict[str, NotificationChannel] = {}
        self.templates: Dict[str, NotificationTemplate] = {}
        self.events: Dict[str, NotificationEvent] = {}
        self.deliveries: Dict[str, NotificationDelivery] = {}
        self.operators: Dict[str, OperatorWorkload] = {}
        
        # HITL integration
        self.hitl_manager: Optional[HITLWorkflowManager] = None
        
        # Processing state
        self.is_running = False
        self.processing_task: Optional[asyncio.Task] = None
        self.metrics_task: Optional[asyncio.Task] = None
        self.workload_task: Optional[asyncio.Task] = None
        self.timeout_task: Optional[asyncio.Task] = None
        
        # Metrics
        self.metrics = NotificationMetrics()
        
        # Configuration
        self.default_timeout = timedelta(minutes=15)
        self.escalation_delay = timedelta(minutes=5)
        self.max_escalation_levels = 3
        self.operator_overload_threshold = 0.8
        
        # Initialize default configuration
        self._initialize_default_channels()
        self._initialize_default_templates()
        self._initialize_default_operators()
    
    def _initialize_default_channels(self):
        """Initialize default notification channels"""
        default_channels = [
            NotificationChannel(
                name="email",
                type="email",
                config={
                    "smtp_server": "localhost",
                    "smtp_port": 587,
                    "use_tls": True,
                    "username": "notifications@orchestrator.ai",
                    "password": "password"
                },
                priority=3
            ),
            NotificationChannel(
                name="webhook",
                type="webhook",
                config={
                    "url": "http://localhost:8000/webhook",
                    "method": "POST",
                    "headers": {"Content-Type": "application/json"}
                },
                priority=2
            ),
            NotificationChannel(
                name="hitl",
                type="hitl",
                config={
                    "timeout": 900,  # 15 minutes
                    "escalation_delay": 300,  # 5 minutes
                    "max_escalation_levels": 3
                },
                priority=1
            ),
            NotificationChannel(
                name="console",
                type="console",
                config={},
                priority=4
            )
        ]
        
        for channel in default_channels:
            self.channels[channel.name] = channel
    
    def _initialize_default_templates(self):
        """Initialize default notification templates"""
        default_templates = [
            NotificationTemplate(
                id="escalation_notification",
                name="Escalation Notification",
                event_type="escalation",
                subject_template="🚨 ESCALATION: {title}",
                body_template="""
                **Escalation Notification**
                
                **Request ID:** {request_id}
                **Reason:** {escalation_reason}
                **Urgency:** {urgency_level}
                **Timestamp:** {timestamp}
                
                **Context:**
                {context}
                
                **Required Action:** {required_action}
                
                Please respond within {timeout_minutes} minutes.
                """,
                channels=["hitl", "email"],
                priority=1
            ),
            NotificationTemplate(
                id="timeout_warning",
                name="Timeout Warning",
                event_type="timeout_warning",
                subject_template="⏰ TIMEOUT WARNING: {title}",
                body_template="""
                **Timeout Warning**
                
                **Request ID:** {request_id}
                **Time Remaining:** {time_remaining}
                **Default Action:** {default_action}
                
                Please respond before timeout to override default action.
                """,
                channels=["hitl", "email"],
                priority=2
            ),
            NotificationTemplate(
                id="operator_assignment",
                name="Operator Assignment",
                event_type="operator_assignment",
                subject_template="📋 NEW ASSIGNMENT: {title}",
                body_template="""
                **New HITL Request Assignment**
                
                **Request ID:** {request_id}
                **Type:** {request_type}
                **Severity:** {severity}
                **Description:** {description}
                
                Please review and respond within {timeout_minutes} minutes.
                """,
                channels=["hitl", "email"],
                priority=3
            ),
            NotificationTemplate(
                id="workload_alert",
                name="Workload Alert",
                event_type="workload_alert",
                subject_template="⚖️ WORKLOAD ALERT: {title}",
                body_template="""
                **Operator Workload Alert**
                
                **Operator:** {operator_name}
                **Current Load:** {current_load}/{max_load}
                **Utilization:** {utilization_percent}%
                
                **Recommendation:** {recommendation}
                """,
                channels=["email"],
                priority=4
            ),
            NotificationTemplate(
                id="performance_alert",
                name="Performance Alert",
                event_type="performance_alert",
                subject_template="📊 PERFORMANCE ALERT: {title}",
                body_template="""
                **HITL Performance Alert**
                
                **Metric:** {metric_name}
                **Current Value:** {current_value}
                **Threshold:** {threshold}
                **Impact:** {impact}
                
                **Recommendation:** {recommendation}
                """,
                channels=["email"],
                priority=4
            )
        ]
        
        for template in default_templates:
            self.templates[template.id] = template
    
    def _initialize_default_operators(self):
        """Initialize default operators"""
        default_operators = [
            OperatorWorkload(
                operator_id="operator_1",
                operator_name="Primary Operator",
                max_requests=5,
                specializations=["approval", "decision", "review"]
            ),
            OperatorWorkload(
                operator_id="operator_2",
                operator_name="Secondary Operator", 
                max_requests=3,
                specializations=["clarification", "configuration"]
            ),
            OperatorWorkload(
                operator_id="emergency_operator",
                operator_name="Emergency Operator",
                max_requests=10,
                specializations=["emergency", "critical", "escalation"]
            )
        ]
        
        for operator in default_operators:
            self.operators[operator.operator_id] = operator
    
    async def start(self):
        """Start the notification agent"""
        if self.is_running:
            return
            
        logger.info("Starting Notification Agent")
        
        # Initialize HITL manager
        try:
            # Note: In a real implementation, this would connect to Temporal
            # For now, we'll use a mock implementation
            self.hitl_manager = None  # Mock for now
        except Exception as e:
            logger.warning(f"Failed to initialize HITL manager: {e}")
        
        # Start processing tasks
        self.is_running = True
        self.processing_task = asyncio.create_task(self._processing_loop())
        self.metrics_task = asyncio.create_task(self._metrics_collection_loop())
        self.workload_task = asyncio.create_task(self._workload_monitoring_loop())
        self.timeout_task = asyncio.create_task(self._timeout_monitoring_loop())
        
        logger.info("Notification Agent started")
    
    async def stop(self):
        """Stop the notification agent"""
        if not self.is_running:
            return
            
        logger.info("Stopping Notification Agent")
        
        self.is_running = False
        
        # Cancel tasks
        if self.processing_task:
            self.processing_task.cancel()
        if self.metrics_task:
            self.metrics_task.cancel()
        if self.workload_task:
            self.workload_task.cancel()
        if self.timeout_task:
            self.timeout_task.cancel()
        
        # Wait for tasks to complete
        await asyncio.gather(
            self.processing_task, self.metrics_task, 
            self.workload_task, self.timeout_task,
            return_exceptions=True
        )
        
        logger.info("Notification Agent stopped")
    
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
        channels: Optional[List[str]] = None,
        timeout: Optional[timedelta] = None,
        default_action: Optional[str] = None,
        escalation_level: int = 0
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
                channels=channels or self._determine_channels(event_type, severity),
                escalation_level=escalation_level,
                timeout_at=datetime.utcnow() + (timeout or self.default_timeout),
                default_action=default_action
            )
            
            self.events[event_id] = event
            
            # Queue for processing
            await self._queue_notification(event)
            
            logger.info(f"Notification queued: {event_id} ({event_type})")
            return event_id
            
        except Exception as e:
            logger.error(f"Failed to send notification: {e}")
            raise
    
    async def send_escalation_notification(
        self,
        request_id: str,
        escalation_reason: str,
        urgency_level: str = "high",
        additional_context: Optional[Dict[str, Any]] = None
    ) -> str:
        """Send an escalation notification"""
        try:
            # Determine escalation level
            escalation_level = self._calculate_escalation_level(urgency_level)
            
            # Create escalation context
            context = {
                "request_id": request_id,
                "escalation_reason": escalation_reason,
                "urgency_level": urgency_level,
                "escalation_level": escalation_level,
                "timestamp": datetime.utcnow().isoformat(),
                **(additional_context or {})
            }
            
            # Send escalation notification
            event_id = await self.send_notification(
                event_type="escalation",
                title=f"Escalation: {escalation_reason}",
                message=f"Request {request_id} has been escalated due to: {escalation_reason}",
                severity="high" if urgency_level in ["high", "urgent"] else "critical",
                context=context,
                channels=["hitl", "email"],
                timeout=timedelta(minutes=5 if urgency_level == "emergency" else 10),
                default_action="Auto-escalate to emergency operator",
                escalation_level=escalation_level
            )
            
            logger.info(f"Escalation notification sent: {event_id}")
            return event_id
            
        except Exception as e:
            logger.error(f"Failed to send escalation notification: {e}")
            raise
    
    async def notify_operator_workload(
        self,
        operator_id: str,
        current_load: int,
        max_load: int,
        recommendation: str
    ) -> str:
        """Notify about operator workload"""
        try:
            utilization = (current_load / max_load) * 100
            
            context = {
                "operator_id": operator_id,
                "current_load": current_load,
                "max_load": max_load,
                "utilization_percent": round(utilization, 2),
                "recommendation": recommendation,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            event_id = await self.send_notification(
                event_type="workload_alert",
                title=f"Workload Alert: {operator_id}",
                message=f"Operator {operator_id} utilization: {utilization:.1f}%",
                severity="medium" if utilization > 80 else "low",
                context=context,
                channels=["email"]
            )
            
            logger.info(f"Workload notification sent: {event_id}")
            return event_id
            
        except Exception as e:
            logger.error(f"Failed to send workload notification: {e}")
            raise
    
    async def notify_performance_alert(
        self,
        metric_name: str,
        current_value: float,
        threshold: float,
        impact: str,
        recommendation: str
    ) -> str:
        """Notify about performance alerts"""
        try:
            context = {
                "metric_name": metric_name,
                "current_value": current_value,
                "threshold": threshold,
                "impact": impact,
                "recommendation": recommendation,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            severity = "high" if current_value > threshold * 1.5 else "medium"
            
            event_id = await self.send_notification(
                event_type="performance_alert",
                title=f"Performance Alert: {metric_name}",
                message=f"{metric_name}: {current_value} (threshold: {threshold})",
                severity=severity,
                context=context,
                channels=["email"]
            )
            
            logger.info(f"Performance notification sent: {event_id}")
            return event_id
            
        except Exception as e:
            logger.error(f"Failed to send performance notification: {e}")
            raise
    
    def _determine_channels(self, event_type: str, severity: str) -> List[str]:
        """Determine which channels to use for a notification"""
        channels = []
        
        # Always include console for debugging
        channels.append("console")
        
        # Add channels based on severity
        if severity in ["critical", "high"]:
            channels.extend(["hitl", "email"])
        elif severity == "medium":
            channels.extend(["email"])
        else:
            channels.append("email")
        
        # Add webhook for certain event types
        if event_type in ["escalation", "timeout_warning", "performance_alert"]:
            channels.append("webhook")
        
        return list(set(channels))  # Remove duplicates
    
    def _calculate_escalation_level(self, urgency_level: str) -> int:
        """Calculate escalation level based on urgency"""
        escalation_map = {
            "low": 1,
            "normal": 1,
            "high": 2,
            "urgent": 3,
            "emergency": 3
        }
        return escalation_map.get(urgency_level, 1)
    
    async def _queue_notification(self, event: NotificationEvent) -> None:
        """Queue a notification for processing"""
        try:
            # Process immediately for high priority events
            if event.severity in ["critical", "high"]:
                await self._process_notification(event)
            else:
                # Queue for batch processing
                # In a real implementation, this would use a proper queue
                await self._process_notification(event)
                
        except Exception as e:
            logger.error(f"Failed to queue notification {event.id}: {e}")
            event.status = "failed"
    
    def _process_template(self, template: str, event: NotificationEvent) -> str:
        """Process a notification template"""
        try:
            # Simple template processing
            processed = template
            
            # Replace basic placeholders
            replacements = {
                "{title}": event.title,
                "{message}": event.message,
                "{timestamp}": event.timestamp.isoformat(),
                "{severity}": event.severity,
                "{event_type}": event.event_type,
                "{request_id}": event.context.get("request_id", "N/A"),
                "{escalation_reason}": event.context.get("escalation_reason", "N/A"),
                "{urgency_level}": event.context.get("urgency_level", "N/A"),
                "{context}": json.dumps(event.context, indent=2),
                "{timeout_minutes}": str(int((event.timeout_at - datetime.utcnow()).total_seconds() / 60)) if event.timeout_at else "15",
                "{default_action}": event.default_action or "No default action",
                "{time_remaining}": str(int((event.timeout_at - datetime.utcnow()).total_seconds() / 60)) + " minutes" if event.timeout_at else "Unknown",
                "{operator_name}": event.context.get("operator_name", "Unknown"),
                "{current_load}": str(event.context.get("current_load", 0)),
                "{max_load}": str(event.context.get("max_load", 0)),
                "{utilization_percent}": str(event.context.get("utilization_percent", 0)),
                "{recommendation}": event.context.get("recommendation", "No recommendation"),
                "{metric_name}": event.context.get("metric_name", "Unknown"),
                "{current_value}": str(event.context.get("current_value", 0)),
                "{threshold}": str(event.context.get("threshold", 0)),
                "{impact}": event.context.get("impact", "Unknown"),
                "{required_action}": event.context.get("required_action", "Review and respond")
            }
            
            for placeholder, value in replacements.items():
                processed = processed.replace(placeholder, str(value))
            
            return processed
            
        except Exception as e:
            logger.error(f"Failed to process template: {e}")
            return f"Template processing failed: {str(e)}"
    
    async def _create_delivery(
        self,
        event: NotificationEvent,
        channel_name: str,
        subject: str,
        body: str
    ) -> None:
        """Create a notification delivery record"""
        try:
            delivery_id = str(uuid.uuid4())
            delivery = NotificationDelivery(
                id=delivery_id,
                event_id=event.id,
                channel_name=channel_name,
                recipient=self._get_recipient(self.channels[channel_name]),
                escalation_level=event.escalation_level
            )
            
            self.deliveries[delivery_id] = delivery
            
            # Deliver the notification
            await self._deliver_notification(delivery, subject, body)
            
        except Exception as e:
            logger.error(f"Failed to create delivery for {event.id}: {e}")
    
    def _get_recipient(self, channel: NotificationChannel) -> str:
        """Get recipient for a channel"""
        if channel.type == "email":
            return channel.config.get("username", "notifications@orchestrator.ai")
        elif channel.type == "webhook":
            return channel.config.get("url", "http://localhost:8000/webhook")
        elif channel.type == "hitl":
            return "hitl_system"
        else:
            return "console"
    
    async def _deliver_notification(
        self,
        delivery: NotificationDelivery,
        subject: str,
        body: str
    ) -> None:
        """Deliver a notification through the specified channel"""
        try:
            start_time = datetime.utcnow()
            channel = self.channels[delivery.channel_name]
            
            if channel.type == "email":
                await self._deliver_email(delivery, subject, body, channel)
            elif channel.type == "webhook":
                await self._deliver_webhook(delivery, subject, body, channel)
            elif channel.type == "hitl":
                await self._deliver_hitl(delivery, subject, body, channel)
            elif channel.type == "console":
                await self._deliver_console(delivery, subject, body, channel)
            else:
                raise ValueError(f"Unknown channel type: {channel.type}")
            
            # Update delivery record
            delivery.delivery_time_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            delivery.status = "sent"
            
            logger.info(f"Notification delivered: {delivery.id} via {delivery.channel_name}")
            
        except Exception as e:
            logger.error(f"Failed to deliver notification {delivery.id}: {e}")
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
            # Create message
            msg = MIMEMultipart()
            msg['From'] = channel.config.get("username", "notifications@orchestrator.ai")
            msg['To'] = delivery.recipient
            msg['Subject'] = subject
            
            # Add body
            msg.attach(MIMEText(body, 'plain'))
            
            # Send email (mock implementation)
            logger.info(f"Email notification sent to {delivery.recipient}: {subject}")
            
        except Exception as e:
            logger.error(f"Failed to send email notification: {e}")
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
                "subject": subject,
                "body": body,
                "recipient": delivery.recipient,
                "timestamp": datetime.utcnow().isoformat(),
                "delivery_id": delivery.id
            }
            
            # Send webhook (mock implementation)
            logger.info(f"Webhook notification sent to {delivery.recipient}: {subject}")
            
        except Exception as e:
            logger.error(f"Failed to send webhook notification: {e}")
            raise
    
    async def _deliver_hitl(
        self,
        delivery: NotificationDelivery,
        subject: str,
        body: str,
        channel: NotificationChannel
    ) -> None:
        """Deliver notification via HITL system"""
        try:
            # Create HITL request
            if self.hitl_manager:
                request_id = await self.hitl_manager.create_hitl_request(
                    request_type=HITLRequestType.REVIEW,
                    title=subject,
                    description=body,
                    source_agent_id=self.name,
                    severity=HITLRequestSeverity.HIGH,
                    urgency=HITLRequestUrgency.HIGH,
                    timeout=timedelta(seconds=channel.config.get("timeout", 900)),
                    default_action=delivery.context.get("default_action"),
                    context={
                        "delivery_id": delivery.id,
                        "channel": delivery.channel_name,
                        "escalation_level": delivery.escalation_level
                    }
                )
                
                logger.info(f"HITL notification sent: {request_id}")
            else:
                logger.warning("HITL manager not available, skipping HITL delivery")
            
        except Exception as e:
            logger.error(f"Failed to send HITL notification: {e}")
            raise
    
    async def _deliver_console(
        self,
        delivery: NotificationDelivery,
        subject: str,
        body: str,
        channel: NotificationChannel
    ) -> None:
        """Deliver notification via console"""
        try:
            logger.info(f"CONSOLE NOTIFICATION:")
            logger.info(f"Subject: {subject}")
            logger.info(f"Body: {body}")
            logger.info(f"Recipient: {delivery.recipient}")
            logger.info(f"Delivery ID: {delivery.id}")
            
        except Exception as e:
            logger.error(f"Failed to send console notification: {e}")
            raise
    
    async def _process_notifications(self) -> None:
        """Process pending notifications"""
        try:
            pending_events = [
                event for event in self.events.values()
                if event.status == "pending"
            ]
            
            for event in pending_events:
                try:
                    await self._process_notification(event)
                except Exception as e:
                    logger.error(f"Failed to process notification {event.id}: {e}")
                    event.status = "failed"
                    
        except Exception as e:
            logger.error(f"Error in notification processing: {e}")
    
    async def _process_notification(self, event: NotificationEvent) -> None:
        """Process a single notification event"""
        try:
            # Find appropriate template
            template = self._find_template(event.event_type)
            if not template:
                logger.warning(f"No template found for event type: {event.event_type}")
                return
            
            # Process template
            subject = self._process_template(template.subject_template, event)
            body = self._process_template(template.body_template, event)
            
            # Deliver to each channel
            for channel_name in event.channels:
                if channel_name in self.channels:
                    await self._create_delivery(event, channel_name, subject, body)
                else:
                    logger.warning(f"Unknown channel: {channel_name}")
            
            event.status = "sent"
            
        except Exception as e:
            logger.error(f"Failed to process notification {event.id}: {e}")
            event.status = "failed"
    
    def _find_template(self, event_type: str) -> Optional[NotificationTemplate]:
        """Find template for event type"""
        for template in self.templates.values():
            if template.event_type == event_type and template.enabled:
                return template
        return None
    
    async def _retry_failed_notifications(self) -> None:
        """Retry failed notifications"""
        try:
            failed_events = [
                event for event in self.events.values()
                if event.status == "failed"
            ]
            
            for event in failed_events:
                # Check if we should retry
                if self._should_retry(event):
                    logger.info(f"Retrying failed notification: {event.id}")
                    event.status = "pending"
                    await self._process_notification(event)
                    
        except Exception as e:
            logger.error(f"Error retrying failed notifications: {e}")
    
    def _should_retry(self, event: NotificationEvent) -> bool:
        """Determine if a failed notification should be retried"""
        # Simple retry logic - retry once for non-critical events
        if event.severity in ["critical", "high"]:
            return True
        return False
    
    async def _retry_delivery(self, event: NotificationEvent, delivery: NotificationDelivery) -> None:
        """Retry a failed delivery"""
        try:
            logger.info(f"Retrying delivery: {delivery.id}")
            
            # Reset delivery status
            delivery.status = "pending"
            delivery.error_message = None
            
            # Re-process the notification
            await self._process_notification(event)
            
        except Exception as e:
            logger.error(f"Failed to retry delivery {delivery.id}: {e}")
    
    async def _processing_loop(self):
        """Main processing loop"""
        while self.is_running:
            try:
                await self._process_notifications()
                await self._retry_failed_notifications()
                await asyncio.sleep(1)  # Process every second
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in processing loop: {e}")
                await asyncio.sleep(5)  # Wait before retrying
    
    async def _metrics_collection_loop(self):
        """Collect and update metrics"""
        while self.is_running:
            try:
                await self._update_metrics()
                await asyncio.sleep(60)  # Update every minute
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in metrics collection: {e}")
                await asyncio.sleep(60)
    
    async def _workload_monitoring_loop(self):
        """Monitor operator workload"""
        while self.is_running:
            try:
                await self._update_operator_workload()
                await asyncio.sleep(30)  # Update every 30 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in workload monitoring: {e}")
                await asyncio.sleep(30)
    
    async def _timeout_monitoring_loop(self):
        """Monitor notification timeouts"""
        while self.is_running:
            try:
                await self._check_timeouts()
                await asyncio.sleep(10)  # Check every 10 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in timeout monitoring: {e}")
                await asyncio.sleep(10)
    
    async def _update_metrics(self):
        """Update notification metrics"""
        try:
            total_events = len(self.events)
            events_sent = len([e for e in self.events.values() if e.status == "sent"])
            events_failed = len([e for e in self.events.values() if e.status == "failed"])
            events_acknowledged = len([d for d in self.deliveries.values() if d.status == "acknowledged"])
            
            # Calculate average delivery time
            delivery_times = [d.delivery_time_ms for d in self.deliveries.values() if d.delivery_time_ms]
            avg_delivery_time = sum(delivery_times) / len(delivery_times) if delivery_times else None
            
            # Count escalations and timeouts
            escalation_count = len([e for e in self.events.values() if e.escalation_level > 0])
            timeout_count = len([e for e in self.events.values() if e.timeout_at and e.timeout_at < datetime.utcnow()])
            
            # Calculate operator utilization
            operator_utilization = {}
            for operator_id, operator in self.operators.items():
                utilization = (operator.current_requests / operator.max_requests) if operator.max_requests > 0 else 0
                operator_utilization[operator_id] = utilization
            
            # Update metrics
            self.metrics = NotificationMetrics(
                total_events=total_events,
                events_sent=events_sent,
                events_failed=events_failed,
                events_acknowledged=events_acknowledged,
                average_delivery_time=avg_delivery_time,
                escalation_count=escalation_count,
                timeout_count=timeout_count,
                operator_utilization=operator_utilization,
                last_updated=datetime.utcnow()
            )
            
        except Exception as e:
            logger.error(f"Error updating metrics: {e}")
    
    async def _update_operator_workload(self):
        """Update operator workload tracking"""
        try:
            for operator_id, operator in self.operators.items():
                # Calculate workload score
                utilization = (operator.current_requests / operator.max_requests) if operator.max_requests > 0 else 0
                operator.workload_score = min(utilization, 1.0)
                
                # Check for overload
                if operator.workload_score > self.operator_overload_threshold:
                    await self.notify_operator_workload(
                        operator_id=operator_id,
                        current_load=operator.current_requests,
                        max_load=operator.max_requests,
                        recommendation="Consider redistributing workload or adding operators"
                    )
                
        except Exception as e:
            logger.error(f"Error updating operator workload: {e}")
    
    async def _check_timeouts(self):
        """Check for timed out notifications"""
        try:
            now = datetime.utcnow()
            timed_out_events = [
                event for event in self.events.values()
                if event.timeout_at and event.timeout_at < now and event.status == "pending"
            ]
            
            for event in timed_out_events:
                logger.warning(f"Notification timed out: {event.id}")
                event.status = "timeout"
                
                # Execute default action if available
                if event.default_action:
                    await self._execute_default_action(event)
                
                # Send timeout notification
                await self.send_notification(
                    event_type="timeout_warning",
                    title=f"Timeout: {event.title}",
                    message=f"Notification {event.id} has timed out. Default action: {event.default_action}",
                    severity="medium",
                    context={"original_event_id": event.id, "default_action": event.default_action}
                )
                
        except Exception as e:
            logger.error(f"Error checking timeouts: {e}")
    
    async def _execute_default_action(self, event: NotificationEvent):
        """Execute default action for timed out notification"""
        try:
            logger.info(f"Executing default action for {event.id}: {event.default_action}")
            
            # In a real implementation, this would execute the actual default action
            # For now, we'll just log it
            
            # Update event status
            event.status = "default_action_executed"
            
        except Exception as e:
            logger.error(f"Failed to execute default action for {event.id}: {e}")
    
    async def notify_error(self, error: Error) -> str:
        """Notify about an error"""
        try:
            severity = "critical" if error.severity == ErrorSeverity.CRITICAL else "high"
            
            event_id = await self.send_notification(
                event_type="error",
                title=f"Error: {error.code.value}",
                message=error.message,
                severity=severity,
                context={
                    "error_code": error.code.value,
                    "error_severity": error.severity.value,
                    "error_details": error.details,
                    "source_agent_id": error.source_agent_id,
                    "task_id": error.task_id
                },
                channels=["hitl", "email"]
            )
            
            return event_id
            
        except Exception as e:
            logger.error(f"Failed to notify about error: {e}")
            raise
    
    async def notify_cost_overrun(self, threshold_name: str, current_cost: float, 
                                threshold_cost: float, task_id: str, recommendations: List[Dict]) -> str:
        """Notify about cost overrun"""
        try:
            event_id = await self.send_notification(
                event_type="cost_overrun",
                title=f"Cost Overrun: {threshold_name}",
                message=f"Current cost: ${current_cost:.2f}, Threshold: ${threshold_cost:.2f}",
                severity="high",
                context={
                    "threshold_name": threshold_name,
                    "current_cost": current_cost,
                    "threshold_cost": threshold_cost,
                    "task_id": task_id,
                    "recommendations": recommendations
                },
                channels=["hitl", "email"]
            )
            
            return event_id
            
        except Exception as e:
            logger.error(f"Failed to notify about cost overrun: {e}")
            raise
    
    async def notify_task_failed(self, task: Task) -> str:
        """Notify about task failure"""
        try:
            event_id = await self.send_notification(
                event_type="task_failed",
                title=f"Task Failed: {task.id}",
                message=f"Task {task.id} has failed: {task.description}",
                severity="high",
                context={
                    "task_id": task.id,
                    "task_description": task.description,
                    "task_status": task.status.value,
                    "attempt_history": task.attempt_history
                },
                channels=["hitl", "email"]
            )
            
            return event_id
            
        except Exception as e:
            logger.error(f"Failed to notify about task failure: {e}")
            raise
    
    async def notify_system_health(self, status: str, issues: List[str], 
                                recommendations: List[str]) -> str:
        """Notify about system health"""
        try:
            severity = "critical" if status == "critical" else "medium"
            
            event_id = await self.send_notification(
                event_type="system_health",
                title=f"System Health: {status}",
                message=f"System status: {status}. Issues: {len(issues)}. Recommendations: {len(recommendations)}",
                severity=severity,
                context={
                    "status": status,
                    "issues": issues,
                    "recommendations": recommendations
                },
                channels=["email"]
            )
            
            return event_id
            
        except Exception as e:
            logger.error(f"Failed to notify about system health: {e}")
            raise
    
    def add_channel(self, channel: NotificationChannel) -> None:
        """Add a notification channel"""
        self.channels[channel.name] = channel
    
    def add_template(self, template: NotificationTemplate) -> None:
        """Add a notification template"""
        self.templates[template.id] = template
    
    def get_notification_summary(self) -> Dict[str, Any]:
        """Get notification system summary"""
        return {
            "total_events": len(self.events),
            "events_by_status": {
                status: len([e for e in self.events.values() if e.status == status])
                for status in ["pending", "sent", "failed", "timeout"]
            },
            "events_by_severity": {
                severity: len([e for e in self.events.values() if e.severity == severity])
                for severity in ["low", "medium", "high", "critical"]
            },
            "channels": list(self.channels.keys()),
            "templates": list(self.templates.keys()),
            "operators": list(self.operators.keys()),
            "metrics": self.metrics.__dict__
        }
    
    def get_recent_events(self, limit: int = 10) -> List[NotificationEvent]:
        """Get recent notification events"""
        sorted_events = sorted(
            self.events.values(),
            key=lambda x: x.timestamp,
            reverse=True
        )
        return sorted_events[:limit]
    
    async def get_operator_workload(self, operator_id: str) -> Optional[OperatorWorkload]:
        """Get operator workload"""
        return self.operators.get(operator_id)
    
    async def update_operator_workload(self, operator_id: str, current_requests: int) -> None:
        """Update operator workload"""
        if operator_id in self.operators:
            self.operators[operator_id].current_requests = current_requests
            self.operators[operator_id].last_activity = datetime.utcnow()
    
    async def get_performance_metrics(self) -> Dict[str, Any]:
        """Get performance metrics"""
        return {
            "notification_metrics": self.metrics.__dict__,
            "operator_workloads": {
                op_id: {
                    "current_requests": op.current_requests,
                    "max_requests": op.max_requests,
                    "workload_score": op.workload_score,
                    "is_available": op.is_available,
                    "last_activity": op.last_activity.isoformat() if op.last_activity else None
                }
                for op_id, op in self.operators.items()
            },
            "channel_status": {
                name: {"enabled": channel.enabled, "type": channel.type}
                for name, channel in self.channels.items()
            }
        } 