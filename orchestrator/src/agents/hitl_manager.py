"""
HITL Manager Agent for Phase 6.1.

This agent is responsible for managing the Human-in-the-Loop system including:
- Request processing and routing
- Load balancing across human operators
- Timeout management and default actions
- Escalation handling
- Metrics collection and reporting
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.hitl import (
    HITLRequest, HITLResponse, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLRequestType, HITLResponseType,
    HITLWorkloadMetrics, HITLSystemMetrics, HITLConfiguration,
    HITLRequestContext, HITLRequestSummary
)
from ..utils.error_handling import Error, ErrorCode, ErrorSeverity


class HITLManagerAgent(Agent):
    """
    HITL Manager Agent that coordinates all human-in-the-loop operations.
    
    This agent serves as the central coordinator for the HITL system,
    managing requests, load balancing, timeouts, and human operator coordination.
    """
    
    def __init__(self, name: str = "hitl_manager"):
        super().__init__(
            name=name,
            instruction="""You are the HITL Manager Agent responsible for comprehensive
            human-in-the-loop system management. Your role is to:
            
            1. Process and route HITL requests to appropriate human operators
            2. Manage request prioritization and load balancing
            3. Handle timeouts and execute default actions
            4. Coordinate escalation procedures
            5. Collect and report system metrics
            6. Ensure efficient human operator utilization
            
            Always prioritize critical requests and maintain system responsiveness.""",
            server_names=["zen", "dockashell", "github", "hitl"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # HITL system state
        self.requests: Dict[str, HITLRequest] = {}
        self.responses: Dict[str, HITLResponse] = {}
        self.operators: Dict[str, HITLWorkloadMetrics] = {}
        self.templates: Dict[str, Any] = {}
        
        # Configuration
        self.config = HITLConfiguration()
        
        # Processing state
        self.is_running = False
        self.processing_task: Optional[asyncio.Task] = None
        self.metrics_task: Optional[asyncio.Task] = None
        self.cleanup_task: Optional[asyncio.Task] = None
        
        # Queues and priorities
        self.pending_queue: List[str] = []
        self.active_requests: Set[str] = set()
        self.timed_out_requests: Set[str] = set()
        
        # Metrics
        self.system_metrics = HITLSystemMetrics()
        self.last_metrics_update = datetime.utcnow()
        
        # Initialize default operators
        self._setup_default_operators()
        self._setup_default_templates()
    
    def _setup_default_operators(self):
        """Setup default human operators"""
        default_operators = [
            {
                "id": "operator_1",
                "name": "Primary Operator",
                "specializations": ["approval", "decision", "review"],
                "max_concurrent_requests": 5
            },
            {
                "id": "operator_2", 
                "name": "Secondary Operator",
                "specializations": ["clarification", "configuration"],
                "max_concurrent_requests": 3
            },
            {
                "id": "emergency_operator",
                "name": "Emergency Operator",
                "specializations": ["emergency", "critical"],
                "max_concurrent_requests": 10
            }
        ]
        
        for op_config in default_operators:
            self.operators[op_config["id"]] = HITLWorkloadMetrics(
                operator_id=op_config["id"],
                operator_name=op_config["name"],
                specializations=op_config["specializations"],
                max_concurrent_requests=op_config["max_concurrent_requests"]
            )
    
    def _setup_default_templates(self):
        """Setup default HITL request templates"""
        self.templates = {
            "approval": {
                "title_template": "Approval Required: {title}",
                "description_template": "Please review and approve the following request:\n\n{description}\n\nContext: {context}",
                "default_severity": HITLRequestSeverity.MEDIUM,
                "default_urgency": HITLRequestUrgency.NORMAL,
                "default_timeout": timedelta(minutes=15)
            },
            "decision": {
                "title_template": "Decision Required: {title}",
                "description_template": "Please make a decision on the following:\n\n{description}\n\nOptions: {options}\n\nContext: {context}",
                "default_severity": HITLRequestSeverity.HIGH,
                "default_urgency": HITLRequestUrgency.HIGH,
                "default_timeout": timedelta(minutes=10)
            },
            "clarification": {
                "title_template": "Clarification Needed: {title}",
                "description_template": "Please provide clarification on:\n\n{description}\n\nContext: {context}",
                "default_severity": HITLRequestSeverity.LOW,
                "default_urgency": HITLRequestUrgency.LOW,
                "default_timeout": timedelta(hours=1)
            },
            "emergency": {
                "title_template": "EMERGENCY: {title}",
                "description_template": "URGENT ACTION REQUIRED:\n\n{description}\n\nContext: {context}",
                "default_severity": HITLRequestSeverity.CRITICAL,
                "default_urgency": HITLRequestUrgency.URGENT,
                "default_timeout": timedelta(minutes=5)
            }
        }
    
    async def start(self):
        """Start the HITL manager"""
        if self.is_running:
            logger.warning("HITL Manager is already running")
            return
        
        self.is_running = True
        
        # Start background tasks
        self.processing_task = asyncio.create_task(self._request_processing_loop())
        self.metrics_task = asyncio.create_task(self._metrics_collection_loop())
        self.cleanup_task = asyncio.create_task(self._cleanup_loop())
        
        logger.info("HITL Manager started successfully")
    
    async def stop(self):
        """Stop the HITL manager"""
        if not self.is_running:
            logger.warning("HITL Manager is not running")
            return
        
        self.is_running = False
        
        # Cancel background tasks
        if self.processing_task:
            self.processing_task.cancel()
        if self.metrics_task:
            self.metrics_task.cancel()
        if self.cleanup_task:
            self.cleanup_task.cancel()
        
        # Wait for tasks to complete
        await asyncio.gather(
            self.processing_task, self.metrics_task, self.cleanup_task,
            return_exceptions=True
        )
        
        logger.info("HITL Manager stopped successfully")
    
    async def create_request(
        self,
        request_type: HITLRequestType,
        title: str,
        description: str,
        source_agent_id: str,
        severity: Optional[HITLRequestSeverity] = None,
        urgency: Optional[HITLRequestUrgency] = None,
        timeout: Optional[timedelta] = None,
        default_action: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        source_task_id: Optional[str] = None,
        source_workflow_id: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> HITLRequest:
        """Create a new HITL request"""
        try:
            # Generate request ID
            request_id = str(uuid.uuid4())
            
            # Get template defaults
            template = self.templates.get(request_type.value, {})
            
            # Set defaults
            if severity is None:
                severity = template.get("default_severity", HITLRequestSeverity.MEDIUM)
            if urgency is None:
                urgency = template.get("default_urgency", HITLRequestUrgency.NORMAL)
            if timeout is None:
                timeout = template.get("default_timeout", self.config.default_timeout)
            if context is None:
                context = {}
            if tags is None:
                tags = []
            
            # Calculate timeout timestamp
            timeout_at = datetime.utcnow() + timeout
            
            # Calculate priority score
            priority_score = self._calculate_priority_score(severity, urgency)
            
            # Create request
            request = HITLRequest(
                id=request_id,
                type=request_type,
                severity=severity,
                urgency=urgency,
                title=title,
                description=description,
                context=context,
                source_agent_id=source_agent_id,
                source_task_id=source_task_id,
                source_workflow_id=source_workflow_id,
                timeout_at=timeout_at,
                default_action=default_action,
                tags=tags
            )
            
            # Store request
            self.requests[request_id] = request
            self.pending_queue.append(request_id)
            
            # Sort queue by priority
            self._sort_pending_queue()
            
            logger.info(f"Created HITL request {request_id}: {title}")
            
            return request
            
        except Exception as e:
            logger.exception(f"Error creating HITL request: {e}")
            raise Error(
                code=ErrorCode.INTERNAL_ERROR,
                message=f"Failed to create HITL request: {str(e)}",
                severity=ErrorSeverity.HIGH
            )
    
    async def get_request(self, request_id: str) -> Optional[HITLRequest]:
        """Get a HITL request by ID"""
        return self.requests.get(request_id)
    
    async def get_response(self, request_id: str) -> Optional[HITLResponse]:
        """Get a HITL response by request ID"""
        return self.responses.get(request_id)
    
    async def submit_response(
        self,
        request_id: str,
        response_type: HITLResponseType,
        decision: str,
        responder_id: str,
        reasoning: Optional[str] = None,
        modifications: Optional[Dict[str, Any]] = None,
        responder_name: Optional[str] = None
    ) -> HITLResponse:
        """Submit a response to a HITL request"""
        try:
            # Get request
            request = self.requests.get(request_id)
            if not request:
                raise Error(
                    code=ErrorCode.NOT_FOUND,
                    message=f"HITL request {request_id} not found",
                    severity=ErrorSeverity.MEDIUM
                )
            
            # Check if request is still active
            if request.status not in [HITLRequestStatus.PENDING, HITLRequestStatus.IN_PROGRESS]:
                raise Error(
                    code=ErrorCode.INVALID_STATE,
                    message=f"HITL request {request_id} is not active",
                    severity=ErrorSeverity.MEDIUM
                )
            
            # Calculate response time
            response_time = (datetime.utcnow() - request.created_at).total_seconds()
            
            # Create response
            response = HITLResponse(
                id=str(uuid.uuid4()),
                request_id=request_id,
                type=response_type,
                decision=decision,
                reasoning=reasoning,
                modifications=modifications,
                responder_id=responder_id,
                responder_name=responder_name,
                response_time=response_time
            )
            
            # Store response
            self.responses[request_id] = response
            
            # Update request status
            request.status = HITLRequestStatus.COMPLETED
            request.completed_at = datetime.utcnow()
            request.updated_at = datetime.utcnow()
            
            # Remove from active requests
            self.active_requests.discard(request_id)
            
            # Update operator metrics
            await self._update_operator_metrics(request.assigned_to, response_time)
            
            logger.info(f"Response submitted for HITL request {request_id}")
            
            return response
            
        except Exception as e:
            logger.exception(f"Error submitting HITL response: {e}")
            raise Error(
                code=ErrorCode.INTERNAL_ERROR,
                message=f"Failed to submit HITL response: {str(e)}",
                severity=ErrorSeverity.HIGH
            )
    
    async def get_system_metrics(self) -> HITLSystemMetrics:
        """Get current system metrics"""
        return self.system_metrics
    
    async def get_operator_metrics(self, operator_id: str) -> Optional[HITLWorkloadMetrics]:
        """Get metrics for a specific operator"""
        return self.operators.get(operator_id)
    
    async def get_all_operator_metrics(self) -> Dict[str, HITLWorkloadMetrics]:
        """Get metrics for all operators"""
        return self.operators.copy()
    
    async def _request_processing_loop(self):
        """Main request processing loop"""
        while self.is_running:
            try:
                # Process pending requests
                await self._process_pending_requests()
                
                # Check for timeouts
                await self._check_timeouts()
                
                # Check for escalations
                await self._check_escalations()
                
                # Sleep before next iteration
                await asyncio.sleep(1)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in request processing loop")
                await asyncio.sleep(5)
    
    async def _process_pending_requests(self):
        """Process pending requests in the queue"""
        while self.pending_queue and len(self.active_requests) < self.config.max_queue_size:
            request_id = self.pending_queue.pop(0)
            request = self.requests[request_id]
            
            # Find available operator
            operator_id = await self._find_available_operator(request)
            
            if operator_id:
                # Assign request to operator
                request.assigned_to = operator_id
                request.status = HITLRequestStatus.IN_PROGRESS
                request.updated_at = datetime.utcnow()
                
                self.active_requests.add(request_id)
                
                # Update operator metrics
                operator = self.operators[operator_id]
                operator.in_progress_requests += 1
                
                logger.info(f"Assigned HITL request {request_id} to operator {operator_id}")
                
                # Send notification to operator via HITL MCP server
                await self._notify_operator(operator_id, request)
            else:
                # No available operators, put back in queue
                self.pending_queue.insert(0, request_id)
                break
    
    async def _find_available_operator(self, request: HITLRequest) -> Optional[str]:
        """Find an available operator for a request"""
        available_operators = []
        
        for operator_id, operator in self.operators.items():
            # Check if operator is available
            if not operator.is_available:
                continue
            
            # Check if operator has capacity
            if operator.in_progress_requests >= operator.max_concurrent_requests:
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
    
    def _operator_matches_request(self, operator: HITLWorkloadMetrics, request: HITLRequest) -> bool:
        """Check if operator has required specializations for request"""
        if not operator.specializations:
            return True
        
        # Check if request type matches operator specializations
        if request.type.value in operator.specializations:
            return True
        
        # Check if request severity matches operator specializations
        if request.severity.value in operator.specializations:
            return True
        
        return False
    
    def _calculate_operator_score(self, operator: HITLWorkloadMetrics, request: HITLRequest) -> float:
        """Calculate operator score for request assignment"""
        score = 0.0
        
        # Base score from current workload (lower is better)
        workload_ratio = operator.in_progress_requests / operator.max_concurrent_requests
        score += (1.0 - workload_ratio) * 0.4
        
        # Specialization bonus
        if request.type.value in operator.specializations:
            score += 0.3
        if request.severity.value in operator.specializations:
            score += 0.2
        
        # Performance bonus
        if operator.average_response_time:
            # Lower response time is better
            response_time_score = max(0, 1.0 - (operator.average_response_time / 300))  # 5 minutes max
            score += response_time_score * 0.1
        
        return score
    
    async def _check_timeouts(self):
        """Check for timed out requests"""
        current_time = datetime.utcnow()
        timed_out = []
        
        for request_id in list(self.active_requests):
            request = self.requests[request_id]
            
            if request.timeout_at and current_time > request.timeout_at:
                timed_out.append(request_id)
        
        for request_id in timed_out:
            await self._handle_timeout(request_id)
    
    async def _handle_timeout(self, request_id: str):
        """Handle a timed out request"""
        request = self.requests[request_id]
        
        # Update request status
        request.status = HITLRequestStatus.TIMEOUT
        request.updated_at = datetime.utcnow()
        
        # Remove from active requests
        self.active_requests.discard(request_id)
        self.timed_out_requests.add(request_id)
        
        # Update operator metrics
        if request.assigned_to:
            operator = self.operators[request.assigned_to]
            operator.in_progress_requests = max(0, operator.in_progress_requests - 1)
        
        # Execute default action if available
        if request.default_action:
            await self._execute_default_action(request)
        
        logger.warning(f"HITL request {request_id} timed out")
    
    async def _execute_default_action(self, request: HITLRequest):
        """Execute the default action for a timed out request"""
        try:
            # Create a default response
            response = HITLResponse(
                id=str(uuid.uuid4()),
                request_id=request.id,
                type=HITLResponseType.APPROVED,  # Default to approved
                decision=request.default_action,
                reasoning="Default action executed due to timeout",
                responder_id="system",
                responder_name="System (Default Action)",
                confidence=request.default_action_confidence
            )
            
            self.responses[request.id] = response
            
            logger.info(f"Executed default action for HITL request {request.id}")
            
        except Exception as e:
            logger.exception(f"Error executing default action for request {request.id}")
    
    async def _check_escalations(self):
        """Check for requests that need escalation"""
        if not self.config.escalation_enabled:
            return
        
        current_time = datetime.utcnow()
        escalation_delay = self.config.escalation_delay
        
        for request_id in list(self.active_requests):
            request = self.requests[request_id]
            
            # Check if request should be escalated
            if (request.status == HITLRequestStatus.IN_PROGRESS and
                request.assigned_to and
                current_time > request.updated_at + escalation_delay):
                
                await self._escalate_request(request_id)
    
    async def _escalate_request(self, request_id: str):
        """Escalate a request to a higher priority operator"""
        request = self.requests[request_id]
        
        # Find emergency operator
        emergency_operator = None
        for operator_id, operator in self.operators.items():
            if "emergency" in operator.specializations or "critical" in operator.specializations:
                emergency_operator = operator_id
                break
        
        if emergency_operator and emergency_operator != request.assigned_to:
            # Reassign to emergency operator
            old_operator = request.assigned_to
            
            # Update old operator metrics
            if old_operator:
                old_op = self.operators[old_operator]
                old_op.in_progress_requests = max(0, old_op.in_progress_requests - 1)
            
            # Assign to emergency operator
            request.assigned_to = emergency_operator
            request.updated_at = datetime.utcnow()
            
            # Update emergency operator metrics
            emergency_op = self.operators[emergency_operator]
            emergency_op.in_progress_requests += 1
            
            logger.warning(f"Escalated HITL request {request_id} to emergency operator {emergency_operator}")
            
            # Send escalation notification
            await self._notify_operator(emergency_operator, request, escalated=True)
    
    async def _metrics_collection_loop(self):
        """Collect system metrics periodically"""
        while self.is_running:
            try:
                await self._update_system_metrics()
                await asyncio.sleep(self.config.metrics_collection_interval.total_seconds())
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in metrics collection loop")
                await asyncio.sleep(30)
    
    async def _update_system_metrics(self):
        """Update system metrics"""
        try:
            # Count requests by status
            total_requests = len(self.requests)
            active_requests = len(self.active_requests)
            pending_requests = len(self.pending_queue)
            completed_requests = len([r for r in self.requests.values() if r.status == HITLRequestStatus.COMPLETED])
            timed_out_requests = len(self.timed_out_requests)
            
            # Calculate performance metrics
            response_times = []
            for response in self.responses.values():
                if response.response_time:
                    response_times.append(response.response_time)
            
            average_response_time = sum(response_times) / len(response_times) if response_times else None
            
            # Calculate throughput (requests per hour in last 24 hours)
            now = datetime.utcnow()
            requests_24h = [
                r for r in self.requests.values()
                if r.created_at > now - timedelta(hours=24)
            ]
            throughput_24h = len(requests_24h) / 24.0
            
            # Count by severity and urgency
            severity_distribution = {}
            urgency_distribution = {}
            type_distribution = {}
            
            for request in self.requests.values():
                severity_distribution[request.severity.value] = severity_distribution.get(request.severity.value, 0) + 1
                urgency_distribution[request.urgency.value] = urgency_distribution.get(request.urgency.value, 0) + 1
                type_distribution[request.type.value] = type_distribution.get(request.type.value, 0) + 1
            
            # Calculate operator metrics
            active_operators = len([op for op in self.operators.values() if op.is_available])
            total_operators = len(self.operators)
            
            total_operator_requests = sum(op.in_progress_requests for op in self.operators.values())
            total_operator_capacity = sum(op.max_concurrent_requests for op in self.operators.values())
            operator_utilization = total_operator_requests / total_operator_capacity if total_operator_capacity > 0 else 0.0
            
            # Update system metrics
            self.system_metrics = HITLSystemMetrics(
                total_requests=total_requests,
                active_requests=active_requests,
                pending_requests=pending_requests,
                completed_requests=completed_requests,
                timed_out_requests=timed_out_requests,
                average_response_time=average_response_time,
                throughput_24h=throughput_24h,
                severity_distribution=severity_distribution,
                urgency_distribution=urgency_distribution,
                type_distribution=type_distribution,
                active_operators=active_operators,
                total_operators=total_operators,
                operator_utilization=operator_utilization
            )
            
            self.last_metrics_update = datetime.utcnow()
            
        except Exception as e:
            logger.exception("Error updating system metrics")
    
    async def _update_operator_metrics(self, operator_id: str, response_time: float):
        """Update metrics for a specific operator"""
        if operator_id not in self.operators:
            return
        
        operator = self.operators[operator_id]
        
        # Update response time metrics
        if operator.average_response_time is None:
            operator.average_response_time = response_time
        else:
            # Simple moving average
            operator.average_response_time = (operator.average_response_time + response_time) / 2
        
        # Update completion metrics
        operator.completed_today += 1
        
        # Update last activity
        operator.last_activity = datetime.utcnow()
    
    async def _cleanup_loop(self):
        """Clean up old requests and responses"""
        while self.is_running:
            try:
                await self._cleanup_old_data()
                await asyncio.sleep(self.config.request_cleanup_interval.total_seconds())
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in cleanup loop")
                await asyncio.sleep(300)  # 5 minutes
    
    async def _cleanup_old_data(self):
        """Clean up old requests and responses"""
        try:
            cutoff_time = datetime.utcnow() - timedelta(days=7)  # Keep 7 days
            
            # Clean up old requests
            old_request_ids = [
                req_id for req_id, req in self.requests.items()
                if req.created_at < cutoff_time and req.status in [HITLRequestStatus.COMPLETED, HITLRequestStatus.TIMEOUT]
            ]
            
            for req_id in old_request_ids:
                del self.requests[req_id]
                self.responses.pop(req_id, None)
                self.active_requests.discard(req_id)
                self.timed_out_requests.discard(req_id)
            
            if old_request_ids:
                logger.info(f"Cleaned up {len(old_request_ids)} old HITL requests")
                
        except Exception as e:
            logger.exception("Error cleaning up old data")
    
    def _calculate_priority_score(self, severity: HITLRequestSeverity, urgency: HITLRequestUrgency) -> float:
        """Calculate priority score for a request"""
        severity_weights = {
            HITLRequestSeverity.LOW: 0.25,
            HITLRequestSeverity.MEDIUM: 0.5,
            HITLRequestSeverity.HIGH: 0.75,
            HITLRequestSeverity.CRITICAL: 1.0
        }
        
        urgency_weights = {
            HITLRequestUrgency.LOW: 0.25,
            HITLRequestUrgency.NORMAL: 0.5,
            HITLRequestUrgency.HIGH: 0.75,
            HITLRequestUrgency.URGENT: 1.0
        }
        
        severity_score = severity_weights.get(severity, 0.5)
        urgency_score = urgency_weights.get(urgency, 0.5)
        
        return (severity_score + urgency_score) / 2
    
    def _sort_pending_queue(self):
        """Sort pending queue by priority score"""
        def get_priority_score(request_id: str) -> float:
            request = self.requests[request_id]
            return request.priority_score
        
        self.pending_queue.sort(key=get_priority_score, reverse=True)
    
    async def _notify_operator(self, operator_id: str, request: HITLRequest, escalated: bool = False):
        """Notify operator about new request"""
        try:
            # Get operator details
            operator = self.operators.get(operator_id)
            if not operator:
                logger.error(f"Operator {operator_id} not found")
                return
            
            # Determine notification type and content
            if escalated:
                notification_type = "escalation"
                title = f"ESCALATION: {request.title}"
                message = f"Request {request.id} has been escalated to you. Reason: Request timeout or critical priority."
                priority = "urgent"
            else:
                notification_type = "new_request"
                title = f"New HITL Request: {request.title}"
                message = f"New {request.type.value} request assigned to you. Description: {request.description}"
                priority = request.severity.value
            
            # Send notification via HITL MCP server
            if hasattr(self, 'context') and self.context:
                # Use MCP server if available
                try:
                    result = await self.call_tool(
                        name="send_operator_notification",
                        arguments={
                            "operator_id": operator_id,
                            "notification_type": notification_type,
                            "title": title,
                            "message": message,
                            "request_id": request.id,
                            "priority": priority,
                            "channels": operator.get("notification_channels", ["console"]),
                            "timeout_seconds": 300
                        },
                        server_name="hitl"
                    )
                    logger.info(f"Notification sent to operator {operator_id}: {result}")
                except Exception as e:
                    logger.error(f"Failed to send notification via MCP server: {e}")
                    # Fallback to console notification
                    self._send_console_notification(operator_id, title, message, request.id)
            else:
                # Fallback to console notification
                self._send_console_notification(operator_id, title, message, request.id)
                
        except Exception as e:
            logger.error(f"Error notifying operator {operator_id}: {e}")
    
    def _send_console_notification(self, operator_id: str, title: str, message: str, request_id: str):
        """Send fallback console notification"""
        print(f"\n{'='*60}")
        print(f"HITL NOTIFICATION (Fallback)")
        print(f"{'='*60}")
        print(f"Operator: {operator_id}")
        print(f"Title: {title}")
        print(f"Message: {message}")
        print(f"Request ID: {request_id}")
        print(f"Timestamp: {datetime.utcnow()}")
        print(f"{'='*60}\n")
    
    async def get_request_summary(self, request_id: str) -> Optional[HITLRequestSummary]:
        """Get a summary of request processing"""
        request = self.requests.get(request_id)
        if not request:
            return None
        
        response = self.responses.get(request_id)
        
        # Calculate processing times
        processing_time = None
        human_interaction_time = None
        
        if request.completed_at:
            processing_time = (request.completed_at - request.created_at).total_seconds()
        
        if response and response.response_time:
            human_interaction_time = response.response_time
        
        # Determine outcome
        if request.status == HITLRequestStatus.COMPLETED:
            outcome = f"Completed successfully with response: {response.type.value}"
        elif request.status == HITLRequestStatus.TIMEOUT:
            outcome = "Timed out, default action executed"
        elif request.status == HITLRequestStatus.CANCELLED:
            outcome = "Cancelled"
        else:
            outcome = f"Status: {request.status.value}"
        
        # Generate recommendations
        recommendations = []
        if request.status == HITLRequestStatus.TIMEOUT:
            recommendations.append("Consider increasing timeout duration for similar requests")
        if human_interaction_time and human_interaction_time > 300:  # 5 minutes
            recommendations.append("Consider simplifying request complexity")
        
        return HITLRequestSummary(
            request_id=request_id,
            status=request.status,
            processing_time=processing_time,
            human_interaction_time=human_interaction_time,
            outcome=outcome,
            recommendations=recommendations
        ) 