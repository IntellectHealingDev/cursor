"""
Human-in-the-Loop MCP Server for Phase 9.1.

This MCP server provides tools for human-in-the-loop interactions,
including notification delivery, request management, and operator coordination.
"""

import asyncio
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
import logging

from mcp import StdioServerParameters
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.types import (
    CallToolRequest, CallToolResult, ListToolsRequest, ListToolsResult,
    Tool, TextContent, ImageContent, EmbeddedResource
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HITLMCPServer:
    """
    Human-in-the-Loop MCP Server for Phase 9.1.
    
    This server provides tools for:
    - Sending notifications to human operators
    - Managing HITL requests and responses
    - Coordinating operator workload
    - Handling escalation procedures
    - Providing real-time status updates
    """
    
    def __init__(self):
        """Initialize the HITL MCP server"""
        self.operators: Dict[str, Dict[str, Any]] = {}
        self.requests: Dict[str, Dict[str, Any]] = {}
        self.notifications: Dict[str, Dict[str, Any]] = {}
        self.escalation_queue: List[Dict[str, Any]] = []
        
        # Notification channels
        self.notification_channels = {
            "console": self._send_console_notification,
            "file": self._send_file_notification,
            "webhook": self._send_webhook_notification,
            "email": self._send_email_notification
        }
        
        # Initialize default operators
        self._setup_default_operators()
        
        # Tools available through this MCP server
        self.tools = [
            Tool(
                name="send_operator_notification",
                description="Send a notification to a specific human operator",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "operator_id": {
                            "type": "string",
                            "description": "ID of the operator to notify"
                        },
                        "notification_type": {
                            "type": "string",
                            "enum": ["new_request", "escalation", "reminder", "timeout_warning", "urgent"],
                            "description": "Type of notification"
                        },
                        "title": {
                            "type": "string",
                            "description": "Notification title"
                        },
                        "message": {
                            "type": "string",
                            "description": "Notification message"
                        },
                        "request_id": {
                            "type": "string",
                            "description": "Associated HITL request ID"
                        },
                        "priority": {
                            "type": "string",
                            "enum": ["low", "normal", "high", "urgent"],
                            "description": "Notification priority"
                        },
                        "channels": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Notification channels to use"
                        },
                        "timeout_seconds": {
                            "type": "integer",
                            "description": "Notification timeout in seconds"
                        }
                    },
                    "required": ["operator_id", "notification_type", "title", "message"]
                }
            ),
            Tool(
                name="create_hitl_request",
                description="Create a new HITL request for human review",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_type": {
                            "type": "string",
                            "enum": ["approval", "decision", "clarification", "review", "emergency"],
                            "description": "Type of HITL request"
                        },
                        "title": {
                            "type": "string",
                            "description": "Request title"
                        },
                        "description": {
                            "type": "string",
                            "description": "Detailed request description"
                        },
                        "source_agent_id": {
                            "type": "string",
                            "description": "ID of the agent making the request"
                        },
                        "severity": {
                            "type": "string",
                            "enum": ["low", "medium", "high", "critical"],
                            "description": "Request severity"
                        },
                        "urgency": {
                            "type": "string",
                            "enum": ["low", "normal", "high", "urgent"],
                            "description": "Request urgency"
                        },
                        "timeout_minutes": {
                            "type": "integer",
                            "description": "Request timeout in minutes"
                        },
                        "default_action": {
                            "type": "string",
                            "description": "Default action if timeout occurs"
                        },
                        "context": {
                            "type": "object",
                            "description": "Additional request context"
                        }
                    },
                    "required": ["request_type", "title", "description", "source_agent_id"]
                }
            ),
            Tool(
                name="submit_hitl_response",
                description="Submit a human response to a HITL request",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_id": {
                            "type": "string",
                            "description": "ID of the HITL request"
                        },
                        "response_type": {
                            "type": "string",
                            "enum": ["approved", "rejected", "modified", "deferred"],
                            "description": "Type of response"
                        },
                        "decision": {
                            "type": "string",
                            "description": "Human decision or response"
                        },
                        "responder_id": {
                            "type": "string",
                            "description": "ID of the human responder"
                        },
                        "reasoning": {
                            "type": "string",
                            "description": "Reasoning behind the decision"
                        },
                        "modifications": {
                            "type": "object",
                            "description": "Any modifications to the original request"
                        }
                    },
                    "required": ["request_id", "response_type", "decision", "responder_id"]
                }
            ),
            Tool(
                name="escalate_request",
                description="Escalate a HITL request to emergency operators",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_id": {
                            "type": "string",
                            "description": "ID of the HITL request to escalate"
                        },
                        "escalation_reason": {
                            "type": "string",
                            "description": "Reason for escalation"
                        },
                        "urgency_level": {
                            "type": "string",
                            "enum": ["high", "urgent", "emergency"],
                            "description": "Escalation urgency level"
                        },
                        "target_operators": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Specific operators to escalate to"
                        }
                    },
                    "required": ["request_id", "escalation_reason", "urgency_level"]
                }
            ),
            Tool(
                name="get_request_status",
                description="Get the current status of a HITL request",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "request_id": {
                            "type": "string",
                            "description": "ID of the HITL request"
                        }
                    },
                    "required": ["request_id"]
                }
            ),
            Tool(
                name="get_operator_workload",
                description="Get current workload for a specific operator",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "operator_id": {
                            "type": "string",
                            "description": "ID of the operator"
                        }
                    },
                    "required": ["operator_id"]
                }
            ),
            Tool(
                name="register_operator",
                description="Register a new human operator",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "operator_id": {
                            "type": "string",
                            "description": "Unique operator ID"
                        },
                        "name": {
                            "type": "string",
                            "description": "Operator name"
                        },
                        "specializations": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Areas of specialization"
                        },
                        "max_concurrent_requests": {
                            "type": "integer",
                            "description": "Maximum concurrent requests"
                        },
                        "notification_channels": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Preferred notification channels"
                        }
                    },
                    "required": ["operator_id", "name"]
                }
            ),
            Tool(
                name="update_operator_status",
                description="Update operator availability status",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "operator_id": {
                            "type": "string",
                            "description": "ID of the operator"
                        },
                        "is_available": {
                            "type": "boolean",
                            "description": "Whether operator is available"
                        },
                        "status_message": {
                            "type": "string",
                            "description": "Status message"
                        }
                    },
                    "required": ["operator_id", "is_available"]
                }
            )
        ]
    
    def _setup_default_operators(self):
        """Setup default human operators"""
        default_operators = [
            {
                "operator_id": "operator_1",
                "name": "Primary Operator",
                "specializations": ["approval", "decision", "review"],
                "max_concurrent_requests": 5,
                "notification_channels": ["console", "file"],
                "is_available": True,
                "current_requests": 0,
                "last_activity": datetime.utcnow()
            },
            {
                "operator_id": "operator_2",
                "name": "Secondary Operator",
                "specializations": ["clarification", "configuration"],
                "max_concurrent_requests": 3,
                "notification_channels": ["console", "file"],
                "is_available": True,
                "current_requests": 0,
                "last_activity": datetime.utcnow()
            },
            {
                "operator_id": "emergency_operator",
                "name": "Emergency Operator",
                "specializations": ["emergency", "critical"],
                "max_concurrent_requests": 10,
                "notification_channels": ["console", "file", "webhook"],
                "is_available": True,
                "current_requests": 0,
                "last_activity": datetime.utcnow()
            }
        ]
        
        for op_config in default_operators:
            self.operators[op_config["operator_id"]] = op_config
    
    async def list_tools(self, request: ListToolsRequest) -> ListToolsResult:
        """List available HITL tools"""
        return ListToolsResult(tools=self.tools)
    
    async def call_tool(self, request: CallToolRequest) -> CallToolResult:
        """Call HITL tool"""
        try:
            tool_name = request.name
            arguments = request.arguments or {}
            
            if tool_name == "send_operator_notification":
                result = await self._send_operator_notification(arguments)
            elif tool_name == "create_hitl_request":
                result = await self._create_hitl_request(arguments)
            elif tool_name == "submit_hitl_response":
                result = await self._submit_hitl_response(arguments)
            elif tool_name == "escalate_request":
                result = await self._escalate_request(arguments)
            elif tool_name == "get_request_status":
                result = await self._get_request_status(arguments)
            elif tool_name == "get_operator_workload":
                result = await self._get_operator_workload(arguments)
            elif tool_name == "register_operator":
                result = await self._register_operator(arguments)
            elif tool_name == "update_operator_status":
                result = await self._update_operator_status(arguments)
            else:
                raise ValueError(f"Unknown tool: {tool_name}")
            
            return CallToolResult(content=[TextContent(type="text", text=result)])
            
        except Exception as e:
            logger.error(f"Error calling HITL tool {request.name}: {e}")
            return CallToolResult(
                content=[TextContent(type="text", text=f"Error: {str(e)}")],
                isError=True
            )
    
    async def _send_operator_notification(self, arguments: Dict[str, Any]) -> str:
        """Send notification to a specific operator"""
        try:
            operator_id = arguments["operator_id"]
            notification_type = arguments["notification_type"]
            title = arguments["title"]
            message = arguments["message"]
            request_id = arguments.get("request_id")
            priority = arguments.get("priority", "normal")
            channels = arguments.get("channels", ["console"])
            timeout_seconds = arguments.get("timeout_seconds", 300)
            
            # Validate operator exists
            if operator_id not in self.operators:
                raise ValueError(f"Operator {operator_id} not found")
            
            # Create notification
            notification_id = str(uuid.uuid4())
            notification = {
                "notification_id": notification_id,
                "operator_id": operator_id,
                "notification_type": notification_type,
                "title": title,
                "message": message,
                "request_id": request_id,
                "priority": priority,
                "channels": channels,
                "timeout_seconds": timeout_seconds,
                "created_at": datetime.utcnow().isoformat(),
                "status": "pending"
            }
            
            self.notifications[notification_id] = notification
            
            # Send notification through specified channels
            sent_channels = []
            for channel in channels:
                if channel in self.notification_channels:
                    try:
                        await self.notification_channels[channel](notification)
                        sent_channels.append(channel)
                    except Exception as e:
                        logger.error(f"Failed to send notification via {channel}: {e}")
            
            # Update notification status
            notification["status"] = "sent" if sent_channels else "failed"
            notification["sent_channels"] = sent_channels
            
            return f"Notification sent to operator {operator_id} via channels: {', '.join(sent_channels)}. Notification ID: {notification_id}"
            
        except Exception as e:
            logger.error(f"Error sending operator notification: {e}")
            raise
    
    async def _create_hitl_request(self, arguments: Dict[str, Any]) -> str:
        """Create a new HITL request"""
        try:
            request_type = arguments["request_type"]
            title = arguments["title"]
            description = arguments["description"]
            source_agent_id = arguments["source_agent_id"]
            severity = arguments.get("severity", "medium")
            urgency = arguments.get("urgency", "normal")
            timeout_minutes = arguments.get("timeout_minutes", 15)
            default_action = arguments.get("default_action")
            context = arguments.get("context", {})
            
            # Create request
            request_id = str(uuid.uuid4())
            request = {
                "request_id": request_id,
                "request_type": request_type,
                "title": title,
                "description": description,
                "source_agent_id": source_agent_id,
                "severity": severity,
                "urgency": urgency,
                "timeout_minutes": timeout_minutes,
                "default_action": default_action,
                "context": context,
                "status": "pending",
                "created_at": datetime.utcnow().isoformat(),
                "assigned_to": None,
                "response": None
            }
            
            self.requests[request_id] = request
            
            # Find available operator
            operator_id = await self._find_available_operator(request)
            if operator_id:
                request["assigned_to"] = operator_id
                request["status"] = "assigned"
                
                # Update operator workload
                self.operators[operator_id]["current_requests"] += 1
                self.operators[operator_id]["last_activity"] = datetime.utcnow()
                
                # Send notification to operator
                await self._send_operator_notification({
                    "operator_id": operator_id,
                    "notification_type": "new_request",
                    "title": f"New HITL Request: {title}",
                    "message": f"New {request_type} request assigned to you. Description: {description}",
                    "request_id": request_id,
                    "priority": severity,
                    "channels": self.operators[operator_id]["notification_channels"]
                })
            
            return f"HITL request created. Request ID: {request_id}. Assigned to: {operator_id or 'No available operator'}"
            
        except Exception as e:
            logger.error(f"Error creating HITL request: {e}")
            raise
    
    async def _submit_hitl_response(self, arguments: Dict[str, Any]) -> str:
        """Submit a human response to a HITL request"""
        try:
            request_id = arguments["request_id"]
            response_type = arguments["response_type"]
            decision = arguments["decision"]
            responder_id = arguments["responder_id"]
            reasoning = arguments.get("reasoning")
            modifications = arguments.get("modifications")
            
            # Validate request exists
            if request_id not in self.requests:
                raise ValueError(f"HITL request {request_id} not found")
            
            request = self.requests[request_id]
            
            # Create response
            response = {
                "response_id": str(uuid.uuid4()),
                "request_id": request_id,
                "response_type": response_type,
                "decision": decision,
                "responder_id": responder_id,
                "reasoning": reasoning,
                "modifications": modifications,
                "created_at": datetime.utcnow().isoformat()
            }
            
            # Update request
            request["response"] = response
            request["status"] = "completed"
            request["completed_at"] = datetime.utcnow().isoformat()
            
            # Update operator workload
            if request["assigned_to"]:
                operator_id = request["assigned_to"]
                if operator_id in self.operators:
                    self.operators[operator_id]["current_requests"] = max(0, self.operators[operator_id]["current_requests"] - 1)
                    self.operators[operator_id]["last_activity"] = datetime.utcnow()
            
            return f"HITL response submitted. Request {request_id} completed with {response_type} decision."
            
        except Exception as e:
            logger.error(f"Error submitting HITL response: {e}")
            raise
    
    async def _escalate_request(self, arguments: Dict[str, Any]) -> str:
        """Escalate a HITL request to emergency operators"""
        try:
            request_id = arguments["request_id"]
            escalation_reason = arguments["escalation_reason"]
            urgency_level = arguments["urgency_level"]
            target_operators = arguments.get("target_operators", [])
            
            # Validate request exists
            if request_id not in self.requests:
                raise ValueError(f"HITL request {request_id} not found")
            
            request = self.requests[request_id]
            
            # Find emergency operators
            emergency_operators = []
            for op_id, operator in self.operators.items():
                if "emergency" in operator["specializations"] or "critical" in operator["specializations"]:
                    if not target_operators or op_id in target_operators:
                        emergency_operators.append(op_id)
            
            if not emergency_operators:
                raise ValueError("No emergency operators available")
            
            # Update request status
            request["status"] = "escalated"
            request["escalation_reason"] = escalation_reason
            request["escalation_urgency"] = urgency_level
            request["escalated_at"] = datetime.utcnow().isoformat()
            
            # Send escalation notifications
            notifications_sent = []
            for operator_id in emergency_operators:
                notification_result = await self._send_operator_notification({
                    "operator_id": operator_id,
                    "notification_type": "escalation",
                    "title": f"ESCALATION: {request['title']}",
                    "message": f"Request {request_id} escalated. Reason: {escalation_reason}. Urgency: {urgency_level}",
                    "request_id": request_id,
                    "priority": "urgent",
                    "channels": self.operators[operator_id]["notification_channels"]
                })
                notifications_sent.append(notification_result)
            
            return f"Request {request_id} escalated to {len(emergency_operators)} emergency operators. Notifications sent: {len(notifications_sent)}"
            
        except Exception as e:
            logger.error(f"Error escalating request: {e}")
            raise
    
    async def _get_request_status(self, arguments: Dict[str, Any]) -> str:
        """Get the current status of a HITL request"""
        try:
            request_id = arguments["request_id"]
            
            if request_id not in self.requests:
                return f"HITL request {request_id} not found"
            
            request = self.requests[request_id]
            status_info = {
                "request_id": request_id,
                "status": request["status"],
                "title": request["title"],
                "assigned_to": request["assigned_to"],
                "created_at": request["created_at"],
                "completed_at": request.get("completed_at")
            }
            
            if request["response"]:
                status_info["response"] = {
                    "type": request["response"]["response_type"],
                    "decision": request["response"]["decision"],
                    "responder_id": request["response"]["responder_id"]
                }
            
            return json.dumps(status_info, indent=2)
            
        except Exception as e:
            logger.error(f"Error getting request status: {e}")
            raise
    
    async def _get_operator_workload(self, arguments: Dict[str, Any]) -> str:
        """Get current workload for a specific operator"""
        try:
            operator_id = arguments["operator_id"]
            
            if operator_id not in self.operators:
                return f"Operator {operator_id} not found"
            
            operator = self.operators[operator_id]
            workload_info = {
                "operator_id": operator_id,
                "name": operator["name"],
                "is_available": operator["is_available"],
                "current_requests": operator["current_requests"],
                "max_concurrent_requests": operator["max_concurrent_requests"],
                "utilization": operator["current_requests"] / operator["max_concurrent_requests"],
                "last_activity": operator["last_activity"],
                "specializations": operator["specializations"]
            }
            
            return json.dumps(workload_info, indent=2)
            
        except Exception as e:
            logger.error(f"Error getting operator workload: {e}")
            raise
    
    async def _register_operator(self, arguments: Dict[str, Any]) -> str:
        """Register a new human operator"""
        try:
            operator_id = arguments["operator_id"]
            name = arguments["name"]
            specializations = arguments.get("specializations", [])
            max_concurrent_requests = arguments.get("max_concurrent_requests", 5)
            notification_channels = arguments.get("notification_channels", ["console"])
            
            if operator_id in self.operators:
                raise ValueError(f"Operator {operator_id} already exists")
            
            # Create new operator
            operator = {
                "operator_id": operator_id,
                "name": name,
                "specializations": specializations,
                "max_concurrent_requests": max_concurrent_requests,
                "notification_channels": notification_channels,
                "is_available": True,
                "current_requests": 0,
                "last_activity": datetime.utcnow()
            }
            
            self.operators[operator_id] = operator
            
            return f"Operator {operator_id} ({name}) registered successfully"
            
        except Exception as e:
            logger.error(f"Error registering operator: {e}")
            raise
    
    async def _update_operator_status(self, arguments: Dict[str, Any]) -> str:
        """Update operator availability status"""
        try:
            operator_id = arguments["operator_id"]
            is_available = arguments["is_available"]
            status_message = arguments.get("status_message", "")
            
            if operator_id not in self.operators:
                raise ValueError(f"Operator {operator_id} not found")
            
            operator = self.operators[operator_id]
            operator["is_available"] = is_available
            operator["last_activity"] = datetime.utcnow()
            
            if status_message:
                operator["status_message"] = status_message
            
            return f"Operator {operator_id} status updated. Available: {is_available}"
            
        except Exception as e:
            logger.error(f"Error updating operator status: {e}")
            raise
    
    async def _find_available_operator(self, request: Dict[str, Any]) -> Optional[str]:
        """Find an available operator for a request"""
        available_operators = []
        
        for operator_id, operator in self.operators.items():
            # Check if operator is available
            if not operator["is_available"]:
                continue
            
            # Check if operator has capacity
            if operator["current_requests"] >= operator["max_concurrent_requests"]:
                continue
            
            # Check if operator has required specializations
            if not self._operator_matches_request(operator, request):
                continue
            
            # Calculate operator score
            score = self._calculate_operator_score(operator, request)
            available_operators.append((operator_id, score))
        
        if not available_operators:
            return None
        
        # Return operator with highest score
        available_operators.sort(key=lambda x: x[1], reverse=True)
        return available_operators[0][0]
    
    def _operator_matches_request(self, operator: Dict[str, Any], request: Dict[str, Any]) -> bool:
        """Check if operator has required specializations for request"""
        if not operator["specializations"]:
            return True
        
        # Check if request type matches operator specializations
        if request["request_type"] in operator["specializations"]:
            return True
        
        # Check if request severity matches operator specializations
        if request["severity"] in operator["specializations"]:
            return True
        
        return False
    
    def _calculate_operator_score(self, operator: Dict[str, Any], request: Dict[str, Any]) -> float:
        """Calculate operator score for request assignment"""
        score = 0.0
        
        # Base score from current workload (lower is better)
        workload_ratio = operator["current_requests"] / operator["max_concurrent_requests"]
        score += (1.0 - workload_ratio) * 0.4
        
        # Specialization bonus
        if request["request_type"] in operator["specializations"]:
            score += 0.3
        if request["severity"] in operator["specializations"]:
            score += 0.2
        
        return score
    
    async def _send_console_notification(self, notification: Dict[str, Any]) -> None:
        """Send notification to console"""
        print(f"\n{'='*60}")
        print(f"HITL NOTIFICATION")
        print(f"{'='*60}")
        print(f"Operator: {notification['operator_id']}")
        print(f"Type: {notification['notification_type'].upper()}")
        print(f"Priority: {notification['priority'].upper()}")
        print(f"Title: {notification['title']}")
        print(f"Message: {notification['message']}")
        if notification.get('request_id'):
            print(f"Request ID: {notification['request_id']}")
        print(f"Timestamp: {notification['created_at']}")
        print(f"{'='*60}\n")
    
    async def _send_file_notification(self, notification: Dict[str, Any]) -> None:
        """Send notification to file"""
        notification_dir = Path("hitl_notifications")
        notification_dir.mkdir(exist_ok=True)
        
        notification_file = notification_dir / f"notification_{notification['notification_id']}.json"
        with open(notification_file, 'w') as f:
            json.dump(notification, f, indent=2)
    
    async def _send_webhook_notification(self, notification: Dict[str, Any]) -> None:
        """Send notification via webhook (placeholder)"""
        # This would integrate with actual webhook services
        logger.info(f"Webhook notification sent: {notification['notification_id']}")
    
    async def _send_email_notification(self, notification: Dict[str, Any]) -> None:
        """Send notification via email (placeholder)"""
        # This would integrate with actual email services
        logger.info(f"Email notification sent: {notification['notification_id']}")


async def create_hitl_mcp_server() -> Server:
    """Create HITL MCP server"""
    server = Server(StdioServerParameters())
    hitl_server = HITLMCPServer()
    
    @server.list_tools()
    async def handle_list_tools(request: ListToolsRequest) -> ListToolsResult:
        return await hitl_server.list_tools(request)
    
    @server.call_tool()
    async def handle_call_tool(request: CallToolRequest) -> CallToolResult:
        return await hitl_server.call_tool(request)
    
    @server.on_initialize()
    async def handle_initialize(init_options: InitializationOptions) -> None:
        logger.info("HITL MCP Server initialized")
    
    return server


async def main():
    """Main entry point for HITL MCP server"""
    server = await create_hitl_mcp_server()
    async with server.run_stdio() as streams:
        await server.run(
            streams.stdin,
            streams.stdout,
        )


if __name__ == "__main__":
    asyncio.run(main()) 