"""
Inter-Agent Communication Protocols for Orchestrator AI Phase 3.2

This module implements the communication protocols that define how agents communicate
with each other, including message formats, routing, and protocol handlers.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable, Union
from enum import Enum
from dataclasses import dataclass, field
from uuid import uuid4
from loguru import logger

from pydantic import BaseModel, Field

from ..models.task import Task, TaskStatus
from .communication_system import SignalType, QueryType, WorkflowSignal, WorkflowQuery
from .state_manager import StateEvent, StateEventType


class MessageType(str, Enum):
    """Types of messages that can be sent between agents"""
    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    TASK_UPDATE = "task_update"
    TASK_COMPLETION = "task_completion"
    TASK_FAILURE = "task_failure"
    HELP_REQUEST = "help_request"
    HELP_RESPONSE = "help_response"
    RESOURCE_REQUEST = "resource_request"
    RESOURCE_RESPONSE = "resource_response"
    STATUS_QUERY = "status_query"
    STATUS_RESPONSE = "status_response"
    ERROR_REPORT = "error_report"
    HUMAN_INTERVENTION_REQUEST = "human_intervention_request"
    HUMAN_INTERVENTION_RESPONSE = "human_intervention_response"
    HEARTBEAT = "heartbeat"
    SHUTDOWN_REQUEST = "shutdown_request"


class MessagePriority(str, Enum):
    """Message priority levels"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class MessageStatus(str, Enum):
    """Message delivery status"""
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    ACKNOWLEDGED = "acknowledged"
    FAILED = "failed"
    TIMEOUT = "timeout"


@dataclass
class AgentMessage:
    """Base message structure for inter-agent communication"""
    message_id: str = field(default_factory=lambda: str(uuid4()))
    message_type: MessageType = MessageType.TASK_REQUEST
    sender_id: str = ""
    receiver_id: str = ""
    priority: MessagePriority = MessagePriority.NORMAL
    timestamp: datetime = field(default_factory=datetime.utcnow)
    payload: Dict[str, Any] = field(default_factory=dict)
    correlation_id: Optional[str] = None
    reply_to_message_id: Optional[str] = None
    ttl: Optional[timedelta] = None
    status: MessageStatus = MessageStatus.PENDING
    retry_count: int = 0
    max_retries: int = 3
    
    def is_expired(self) -> bool:
        """Check if message has expired based on TTL"""
        if self.ttl is None:
            return False
        return datetime.utcnow() > self.timestamp + self.ttl
        
    def should_retry(self) -> bool:
        """Check if message should be retried"""
        return self.retry_count < self.max_retries and not self.is_expired()


@dataclass
class TaskRequestMessage(AgentMessage):
    """Message for requesting task execution"""
    message_type: MessageType = MessageType.TASK_REQUEST
    task: Task = None
    agent_capabilities: List[str] = field(default_factory=list)
    expected_duration: Optional[timedelta] = None
    resource_requirements: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskResponseMessage(AgentMessage):
    """Message for responding to task requests"""
    message_type: MessageType = MessageType.TASK_RESPONSE
    accepted: bool = False
    reason: Optional[str] = None
    estimated_duration: Optional[timedelta] = None
    resource_availability: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskUpdateMessage(AgentMessage):
    """Message for updating task progress"""
    message_type: MessageType = MessageType.TASK_UPDATE
    task_id: str = ""
    progress_percentage: float = 0.0
    status: TaskStatus = TaskStatus.IN_PROGRESS
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HelpRequestMessage(AgentMessage):
    """Message for requesting help from other agents"""
    message_type: MessageType = MessageType.HELP_REQUEST
    problem_description: str = ""
    context: Dict[str, Any] = field(default_factory=dict)
    urgency: MessagePriority = MessagePriority.NORMAL
    requested_capabilities: List[str] = field(default_factory=list)


@dataclass
class HelpResponseMessage(AgentMessage):
    """Message for responding to help requests"""
    message_type: MessageType = MessageType.HELP_RESPONSE
    can_help: bool = False
    solution: Optional[str] = None
    estimated_effort: Optional[str] = None
    alternative_suggestions: List[str] = field(default_factory=list)


class MessageRouter:
    """Routes messages between agents based on routing rules"""
    
    def __init__(self):
        self._routing_rules: Dict[MessageType, List[Callable]] = {}
        self._agent_registry: Dict[str, Dict[str, Any]] = {}
        self._message_queues: Dict[str, asyncio.Queue] = {}
        self._active_agents: Set[str] = set()
        
    def register_agent(self, agent_id: str, capabilities: List[str], 
                      message_types: List[MessageType], **kwargs):
        """Register an agent with the router"""
        self._agent_registry[agent_id] = {
            "capabilities": capabilities,
            "message_types": message_types,
            "status": "active",
            "last_heartbeat": datetime.utcnow(),
            **kwargs
        }
        self._active_agents.add(agent_id)
        
        if agent_id not in self._message_queues:
            self._message_queues[agent_id] = asyncio.Queue()
            
        logger.info(f"Registered agent {agent_id} with capabilities: {capabilities}")
        
    def unregister_agent(self, agent_id: str):
        """Unregister an agent from the router"""
        if agent_id in self._agent_registry:
            del self._agent_registry[agent_id]
        if agent_id in self._active_agents:
            self._active_agents.remove(agent_id)
        if agent_id in self._message_queues:
            del self._message_queues[agent_id]
            
        logger.info(f"Unregistered agent {agent_id}")
        
    def add_routing_rule(self, message_type: MessageType, rule: Callable):
        """Add a routing rule for a specific message type"""
        if message_type not in self._routing_rules:
            self._routing_rules[message_type] = []
        self._routing_rules[message_type].append(rule)
        
    async def route_message(self, message: AgentMessage) -> List[str]:
        """Route a message to appropriate agents"""
        recipients = []
        
        # Apply routing rules
        rules = self._routing_rules.get(message.message_type, [])
        for rule in rules:
            try:
                rule_recipients = await rule(message, self._agent_registry)
                recipients.extend(rule_recipients)
            except Exception as e:
                logger.error(f"Error applying routing rule: {e}")
                
        # Remove duplicates and inactive agents
        recipients = list(set(recipients))
        recipients = [r for r in recipients if r in self._active_agents]
        
        # Send message to recipients
        for recipient_id in recipients:
            await self._send_message_to_agent(recipient_id, message)
            
        return recipients
        
    async def _send_message_to_agent(self, agent_id: str, message: AgentMessage):
        """Send a message to a specific agent"""
        if agent_id in self._message_queues:
            try:
                await self._message_queues[agent_id].put(message)
                message.status = MessageStatus.SENT
                logger.debug(f"Message {message.message_id} sent to agent {agent_id}")
            except Exception as e:
                logger.error(f"Error sending message to agent {agent_id}: {e}")
                message.status = MessageStatus.FAILED
        else:
            logger.warning(f"Agent {agent_id} not found or inactive")
            message.status = MessageStatus.FAILED
            
    async def get_messages_for_agent(self, agent_id: str) -> List[AgentMessage]:
        """Get pending messages for an agent"""
        messages = []
        if agent_id in self._message_queues:
            while not self._message_queues[agent_id].empty():
                try:
                    message = await asyncio.wait_for(
                        self._message_queues[agent_id].get(), 
                        timeout=0.1
                    )
                    messages.append(message)
                except asyncio.TimeoutError:
                    break
        return messages
        
    def update_agent_heartbeat(self, agent_id: str):
        """Update agent heartbeat timestamp"""
        if agent_id in self._agent_registry:
            self._agent_registry[agent_id]["last_heartbeat"] = datetime.utcnow()
            
    def get_agent_status(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific agent"""
        return self._agent_registry.get(agent_id)
        
    def get_active_agents(self) -> List[str]:
        """Get list of active agents"""
        return list(self._active_agents)


class ProtocolHandler:
    """Handles communication protocols and message processing"""
    
    def __init__(self, router: MessageRouter):
        self.router = router
        self._protocol_handlers: Dict[MessageType, Callable] = {}
        self._message_history: List[AgentMessage] = []
        self._setup_protocol_handlers()
        
    def _setup_protocol_handlers(self):
        """Setup handlers for different message types"""
        self._protocol_handlers = {
            MessageType.TASK_REQUEST: self._handle_task_request,
            MessageType.TASK_RESPONSE: self._handle_task_response,
            MessageType.TASK_UPDATE: self._handle_task_update,
            MessageType.HELP_REQUEST: self._handle_help_request,
            MessageType.HELP_RESPONSE: self._handle_help_response,
            MessageType.STATUS_QUERY: self._handle_status_query,
            MessageType.ERROR_REPORT: self._handle_error_report,
            MessageType.HEARTBEAT: self._handle_heartbeat
        }
        
    async def process_message(self, message: AgentMessage) -> Optional[AgentMessage]:
        """Process a message according to its type"""
        # Add to history
        self._message_history.append(message)
        
        # Get handler for message type
        handler = self._protocol_handlers.get(message.message_type)
        if handler:
            try:
                response = await handler(message)
                return response
            except Exception as e:
                logger.error(f"Error processing message {message.message_id}: {e}")
                return None
        else:
            logger.warning(f"No handler for message type {message.message_type}")
            return None
            
    async def _handle_task_request(self, message: TaskRequestMessage) -> Optional[AgentMessage]:
        """Handle task request messages"""
        # Find agents with required capabilities
        suitable_agents = []
        for agent_id, agent_info in self.router._agent_registry.items():
            if agent_id in self.router._active_agents:
                agent_capabilities = agent_info.get("capabilities", [])
                if any(cap in agent_capabilities for cap in message.agent_capabilities):
                    suitable_agents.append(agent_id)
                    
        # Route to suitable agents
        if suitable_agents:
            await self.router.route_message(message)
            logger.info(f"Task request routed to {len(suitable_agents)} agents")
        else:
            logger.warning(f"No suitable agents found for task request")
            
        return None
        
    async def _handle_task_response(self, message: TaskResponseMessage) -> Optional[AgentMessage]:
        """Handle task response messages"""
        # Update message status
        message.status = MessageStatus.ACKNOWLEDGED
        
        if message.accepted:
            logger.info(f"Task accepted by agent {message.sender_id}")
        else:
            logger.info(f"Task rejected by agent {message.sender_id}: {message.reason}")
            
        return None
        
    async def _handle_task_update(self, message: TaskUpdateMessage) -> Optional[AgentMessage]:
        """Handle task update messages"""
        logger.info(f"Task {message.task_id} update: {message.progress_percentage}% complete")
        return None
        
    async def _handle_help_request(self, message: HelpRequestMessage) -> Optional[AgentMessage]:
        """Handle help request messages"""
        # Find agents that can help
        helpful_agents = []
        for agent_id, agent_info in self.router._agent_registry.items():
            if agent_id in self.router._active_agents:
                agent_capabilities = agent_info.get("capabilities", [])
                if any(cap in agent_capabilities for cap in message.requested_capabilities):
                    helpful_agents.append(agent_id)
                    
        # Route help request
        if helpful_agents:
            await self.router.route_message(message)
            logger.info(f"Help request routed to {len(helpful_agents)} agents")
        else:
            logger.warning(f"No agents found to help with request")
            
        return None
        
    async def _handle_help_response(self, message: HelpResponseMessage) -> Optional[AgentMessage]:
        """Handle help response messages"""
        if message.can_help:
            logger.info(f"Agent {message.sender_id} can help with solution")
        else:
            logger.info(f"Agent {message.sender_id} cannot help")
            
        return None
        
    async def _handle_status_query(self, message: AgentMessage) -> Optional[AgentMessage]:
        """Handle status query messages"""
        # Create status response
        response = AgentMessage(
            message_type=MessageType.STATUS_RESPONSE,
            sender_id=message.receiver_id,
            receiver_id=message.sender_id,
            reply_to_message_id=message.message_id,
            payload={
                "status": "active",
                "timestamp": datetime.utcnow().isoformat(),
                "capabilities": self.router._agent_registry.get(
                    message.receiver_id, {}
                ).get("capabilities", [])
            }
        )
        
        return response
        
    async def _handle_error_report(self, message: AgentMessage) -> Optional[AgentMessage]:
        """Handle error report messages"""
        logger.error(f"Error report from {message.sender_id}: {message.payload.get('error', 'Unknown error')}")
        return None
        
    async def _handle_heartbeat(self, message: AgentMessage) -> Optional[AgentMessage]:
        """Handle heartbeat messages"""
        self.router.update_agent_heartbeat(message.sender_id)
        return None


class CommunicationProtocol:
    """Main communication protocol orchestrator"""
    
    def __init__(self):
        self.router = MessageRouter()
        self.handler = ProtocolHandler(self.router)
        self._message_processor_task: Optional[asyncio.Task] = None
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._running = False
        
    async def start(self):
        """Start the communication protocol"""
        self._running = True
        
        # Start message processor
        self._message_processor_task = asyncio.create_task(self._process_messages())
        
        # Start heartbeat
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        
        logger.info("Communication protocol started")
        
    async def stop(self):
        """Stop the communication protocol"""
        self._running = False
        
        if self._message_processor_task:
            self._message_processor_task.cancel()
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
            
        logger.info("Communication protocol stopped")
        
    async def _process_messages(self):
        """Process messages in the background"""
        while self._running:
            try:
                # Process messages for all agents
                for agent_id in self.router.get_active_agents():
                    messages = await self.router.get_messages_for_agent(agent_id)
                    for message in messages:
                        await self.handler.process_message(message)
                        
                await asyncio.sleep(0.1)  # Small delay to prevent busy waiting
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in message processor: {e}")
                
    async def _heartbeat_loop(self):
        """Send heartbeat messages periodically"""
        while self._running:
            try:
                for agent_id in self.router.get_active_agents():
                    heartbeat = AgentMessage(
                        message_type=MessageType.HEARTBEAT,
                        sender_id=agent_id,
                        receiver_id="system",
                        payload={"timestamp": datetime.utcnow().isoformat()}
                    )
                    await self.router.route_message(heartbeat)
                    
                await asyncio.sleep(30)  # Heartbeat every 30 seconds
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in heartbeat loop: {e}")
                
    async def send_message(self, message: AgentMessage) -> List[str]:
        """Send a message through the protocol"""
        return await self.router.route_message(message)
        
    def register_agent(self, agent_id: str, capabilities: List[str], 
                      message_types: List[MessageType], **kwargs):
        """Register an agent with the protocol"""
        self.router.register_agent(agent_id, capabilities, message_types, **kwargs)
        
    def unregister_agent(self, agent_id: str):
        """Unregister an agent from the protocol"""
        self.router.unregister_agent(agent_id)
        
    def get_agent_status(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific agent"""
        return self.router.get_agent_status(agent_id)
        
    def get_active_agents(self) -> List[str]:
        """Get list of active agents"""
        return self.router.get_active_agents()


# Global communication protocol instance
communication_protocol = CommunicationProtocol()


# Export key components
__all__ = [
    "MessageType",
    "MessagePriority", 
    "MessageStatus",
    "AgentMessage",
    "TaskRequestMessage",
    "TaskResponseMessage", 
    "TaskUpdateMessage",
    "HelpRequestMessage",
    "HelpResponseMessage",
    "MessageRouter",
    "ProtocolHandler",
    "CommunicationProtocol",
    "communication_protocol"
] 