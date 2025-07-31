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
import json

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
        """Check for timed out requests and execute default actions"""
        try:
            now = datetime.utcnow()
            timed_out_requests = [
                request_id for request_id, request in self.requests.items()
                if request.timeout_at and request.timeout_at < now and request.status == HITLRequestStatus.PENDING
            ]
            
            for request_id in timed_out_requests:
                await self._handle_timeout(request_id)
                
        except Exception as e:
            logger.error(f"Error checking timeouts: {e}")
    
    async def _handle_timeout(self, request_id: str):
        """Handle a timed out request"""
        try:
            request = self.requests[request_id]
            logger.warning(f"HITL request timed out: {request_id}")
            
            # Update request status
            request.status = HITLRequestStatus.TIMEOUT
            request.completed_at = datetime.utcnow()
            
            # Execute default action if available
            if request.default_action:
                await self._execute_default_action(request)
            
            # Send escalation notification if configured
            if self.config.escalation_enabled:
                await self._send_timeout_escalation_notification(request)
            
            # Remove from active requests
            self.active_requests.discard(request_id)
            self.timed_out_requests.add(request_id)
            
            logger.info(f"Timeout handled for request {request_id}")
            
        except Exception as e:
            logger.error(f"Error handling timeout for {request_id}: {e}")
    
    async def _execute_default_action(self, request: HITLRequest):
        """Execute default action for timed out request"""
        try:
            logger.info(f"Executing default action for {request.id}: {request.default_action}")
            
            # Create a response with the default action
            response = HITLResponse(
                id=str(uuid.uuid4()),
                request_id=request.id,
                type=HITLResponseType.APPROVED,  # Default to approved for safety
                decision=request.default_action,
                reasoning="Default action executed due to timeout",
                responder_id="system",
                responder_name="System (Default Action)",
                confidence=request.default_action_confidence
            )
            
            # Store the response
            self.responses[request.id] = response
            
            # Update request
            request.status = HITLRequestStatus.COMPLETED
            request.completed_at = datetime.utcnow()
            
            logger.info(f"Default action executed for {request.id}")
            
        except Exception as e:
            logger.error(f"Failed to execute default action for {request.id}: {e}")
    
    async def _send_timeout_escalation_notification(self, request: HITLRequest):
        """Send escalation notification for timed out request"""
        try:
            # This would integrate with the notification system
            # For now, we'll log it
            logger.warning(f"Timeout escalation notification should be sent for request {request.id}")
            
        except Exception as e:
            logger.error(f"Failed to send timeout escalation notification: {e}")
    
    async def _check_escalations(self):
        """Check for requests that need escalation"""
        try:
            now = datetime.utcnow()
            escalation_candidates = [
                request_id for request_id, request in self.requests.items()
                if (request.status == HITLRequestStatus.PENDING and 
                    request.timeout_at and 
                    request.timeout_at - now < self.config.escalation_delay and
                    request.severity in [HITLRequestSeverity.HIGH, HITLRequestSeverity.CRITICAL])
            ]
            
            for request_id in escalation_candidates:
                await self._escalate_request(request_id)
                
        except Exception as e:
            logger.error(f"Error checking escalations: {e}")
    
    async def _escalate_request(self, request_id: str):
        """Escalation notification mechanisms"""
        try:
            request = self.requests[request_id]
            
            # Determine escalation level
            escalation_level = self._calculate_escalation_level(request)
            
            if escalation_level <= self.config.max_escalation_levels:
                # Update request with escalation info
                request.tags.append(f"escalated_level_{escalation_level}")
                
                # Find emergency operator
                emergency_operator = await self._find_emergency_operator()
                if emergency_operator:
                    request.assigned_to = emergency_operator
                    await self._notify_operator(emergency_operator, request, escalated=True)
                    logger.info(f"Request {request_id} escalated to emergency operator {emergency_operator}")
                else:
                    logger.warning(f"No emergency operator available for escalation of {request_id}")
                
                # Send escalation notification
                await self._send_escalation_notification(request, escalation_level)
                
        except Exception as e:
            logger.error(f"Error escalating request {request_id}: {e}")
    
    def _calculate_escalation_level(self, request: HITLRequest) -> int:
        """Calculate escalation level based on request characteristics"""
        base_level = 1
        
        # Increase level based on severity
        if request.severity == HITLRequestSeverity.CRITICAL:
            base_level += 2
        elif request.severity == HITLRequestSeverity.HIGH:
            base_level += 1
        
        # Increase level based on urgency
        if request.urgency == HITLRequestUrgency.URGENT:
            base_level += 1
        elif request.urgency == HITLRequestUrgency.HIGH:
            base_level += 1
        
        # Increase level based on time waiting
        if request.timeout_at:
            time_waiting = datetime.utcnow() - request.created_at
            if time_waiting > timedelta(minutes=30):
                base_level += 1
            elif time_waiting > timedelta(minutes=15):
                base_level += 1
        
        return min(base_level, self.config.max_escalation_levels)
    
    async def _find_emergency_operator(self) -> Optional[str]:
        """Find available emergency operator"""
        try:
            emergency_operators = [
                op_id for op_id, op in self.operators.items()
                if (op.is_available and 
                    "emergency" in op.specializations and
                    op.current_requests < op.max_concurrent_requests)
            ]
            
            if emergency_operators:
                # Return the least loaded emergency operator
                return min(emergency_operators, 
                          key=lambda op_id: self.operators[op_id].current_requests)
            
            return None
            
        except Exception as e:
            logger.error(f"Error finding emergency operator: {e}")
            return None
    
    async def _send_escalation_notification(self, request: HITLRequest, escalation_level: int):
        """Send escalation notification"""
        try:
            # This would integrate with the notification system
            escalation_message = f"""
            ESCALATION NOTIFICATION - Level {escalation_level}
            
            Request ID: {request.id}
            Title: {request.title}
            Severity: {request.severity}
            Urgency: {request.urgency}
            Time Waiting: {datetime.utcnow() - request.created_at}
            
            This request requires immediate attention.
            """
            
            logger.warning(escalation_message)
            
        except Exception as e:
            logger.error(f"Failed to send escalation notification: {e}")
    
    async def _metrics_collection_loop(self):
        """Collect and update HITL performance metrics"""
        while self.is_running:
            try:
                await self._update_system_metrics()
                await asyncio.sleep(60)  # Update every minute
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in metrics collection: {e}")
                await asyncio.sleep(60)
    
    async def _update_system_metrics(self):
        """Update system-wide HITL metrics"""
        try:
            now = datetime.utcnow()
            
            # Calculate basic metrics
            total_requests = len(self.requests)
            active_requests = len(self.active_requests)
            pending_requests = len([r for r in self.requests.values() if r.status == HITLRequestStatus.PENDING])
            completed_requests = len([r for r in self.requests.values() if r.status == HITLRequestStatus.COMPLETED])
            timed_out_requests = len(self.timed_out_requests)
            
            # Calculate performance metrics
            response_times = []
            for request_id, response in self.responses.items():
                if request.completed_at and request.created_at:
                    response_time = (request.completed_at - request.created_at).total_seconds()
                    response_times.append(response_time)
            
            average_response_time = sum(response_times) / len(response_times) if response_times else None
            
            # Calculate queue time (time from creation to assignment)
            queue_times = []
            for request in self.requests.values():
                if request.assigned_to and request.created_at:
                    # Estimate assignment time as creation time for now
                    # In a real implementation, you'd track actual assignment time
                    queue_time = 0  # Placeholder
                    queue_times.append(queue_time)
            
            average_queue_time = sum(queue_times) / len(queue_times) if queue_times else None
            
            # Calculate throughput (requests per hour in last 24 hours)
            requests_24h = [
                r for r in self.requests.values()
                if r.created_at and (now - r.created_at) < timedelta(hours=24)
            ]
            throughput_24h = len(requests_24h) / 24.0
            
            # Calculate severity and urgency distributions
            severity_distribution = {}
            urgency_distribution = {}
            type_distribution = {}
            
            for request in self.requests.values():
                severity_distribution[request.severity.value] = severity_distribution.get(request.severity.value, 0) + 1
                urgency_distribution[request.urgency.value] = urgency_distribution.get(request.urgency.value, 0) + 1
                type_distribution[request.type.value] = type_distribution.get(request.type.value, 0) + 1
            
            # Calculate human workload metrics
            active_operators = len([op for op in self.operators.values() if op.is_available])
            total_operators = len(self.operators)
            operator_utilization = sum(op.current_requests / op.max_concurrent_requests for op in self.operators.values()) / total_operators if total_operators > 0 else 0.0
            
            # Update system metrics
            self.system_metrics = HITLSystemMetrics(
                total_requests=total_requests,
                active_requests=active_requests,
                pending_requests=pending_requests,
                completed_requests=completed_requests,
                timed_out_requests=timed_out_requests,
                average_response_time=average_response_time,
                average_queue_time=average_queue_time,
                throughput_24h=throughput_24h,
                severity_distribution=severity_distribution,
                urgency_distribution=urgency_distribution,
                type_distribution=type_distribution,
                active_operators=active_operators,
                total_operators=total_operators,
                operator_utilization=operator_utilization,
                timestamp=now
            )
            
            self.last_metrics_update = now
            
        except Exception as e:
            logger.error(f"Error updating system metrics: {e}")
    
    async def _update_operator_metrics(self, operator_id: str, response_time: float):
        """Update operator-specific metrics"""
        try:
            if operator_id in self.operators:
                operator = self.operators[operator_id]
                
                # Update response time average
                if operator.response_time_24h is None:
                    operator.response_time_24h = response_time
                else:
                    # Simple moving average
                    operator.response_time_24h = (operator.response_time_24h + response_time) / 2
                
                # Update completion rate
                total_requests = operator.pending_requests + operator.in_progress_requests + operator.completed_today
                if total_requests > 0:
                    operator.completion_rate = operator.completed_today / total_requests
                
                operator.last_activity = datetime.utcnow()
                
        except Exception as e:
            logger.error(f"Error updating operator metrics for {operator_id}: {e}")
    
    async def _cleanup_loop(self):
        """Clean up old data and maintain system health"""
        while self.is_running:
            try:
                await self._cleanup_old_data()
                await asyncio.sleep(3600)  # Clean up every hour
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
                await asyncio.sleep(3600)
    
    async def _cleanup_old_data(self):
        """Clean up old requests and responses"""
        try:
            now = datetime.utcnow()
            cutoff_date = now - timedelta(days=30)  # Keep data for 30 days
            
            # Clean up old requests
            old_requests = [
                request_id for request_id, request in self.requests.items()
                if request.created_at and request.created_at < cutoff_date
            ]
            
            for request_id in old_requests:
                del self.requests[request_id]
                self.responses.pop(request_id, None)
                self.active_requests.discard(request_id)
                self.timed_out_requests.discard(request_id)
            
            # Clean up old responses
            old_responses = [
                response_id for response_id, response in self.responses.items()
                if response.created_at and response.created_at < cutoff_date
            ]
            
            for response_id in old_responses:
                del self.responses[response_id]
            
            if old_requests or old_responses:
                logger.info(f"Cleaned up {len(old_requests)} old requests and {len(old_responses)} old responses")
                
        except Exception as e:
            logger.error(f"Error cleaning up old data: {e}")
    
    def _calculate_priority_score(self, severity: HITLRequestSeverity, urgency: HITLRequestUrgency) -> float:
        """Calculate priority score for request prioritization"""
        # Base score from severity
        severity_scores = {
            HITLRequestSeverity.LOW: 0.1,
            HITLRequestSeverity.MEDIUM: 0.3,
            HITLRequestSeverity.HIGH: 0.7,
            HITLRequestSeverity.CRITICAL: 1.0
        }
        
        # Urgency multiplier
        urgency_multipliers = {
            HITLRequestUrgency.LOW: 0.5,
            HITLRequestUrgency.NORMAL: 1.0,
            HITLRequestUrgency.HIGH: 1.5,
            HITLRequestUrgency.URGENT: 2.0
        }
        
        base_score = severity_scores.get(severity, 0.5)
        multiplier = urgency_multipliers.get(urgency, 1.0)
        
        return min(base_score * multiplier, 1.0)
    
    def _sort_pending_queue(self):
        """Sort pending queue by priority score"""
        def get_priority_score(request_id: str) -> float:
            request = self.requests[request_id]
            return request.priority_score
        
        self.pending_queue.sort(key=get_priority_score, reverse=True)
    
    async def _notify_operator(self, operator_id: str, request: HITLRequest, escalated: bool = False):
        """Notify operator about new request assignment"""
        try:
            notification_type = "escalation" if escalated else "new_request"
            
            # Create notification message
            message = f"""
            HITL Request Assignment - {notification_type.upper()}
            
            Request ID: {request.id}
            Title: {request.title}
            Type: {request.type.value}
            Severity: {request.severity.value}
            Urgency: {request.urgency.value}
            Priority Score: {request.priority_score:.2f}
            
            Description:
            {request.description}
            
            Context:
            {json.dumps(request.context, indent=2)}
            
            Timeout: {request.timeout_at.isoformat() if request.timeout_at else 'No timeout'}
            Default Action: {request.default_action or 'None'}
            
            Please respond within the timeout period.
            """
            
            # Send notification (this would integrate with the notification system)
            logger.info(f"Notification sent to operator {operator_id}: {message}")
            
            # Update operator workload
            if operator_id in self.operators:
                self.operators[operator_id].current_requests += 1
                self.operators[operator_id].last_activity = datetime.utcnow()
            
        except Exception as e:
            logger.error(f"Error notifying operator {operator_id}: {e}")
    
    def _send_console_notification(self, operator_id: str, title: str, message: str, request_id: str):
        """Send console notification for debugging"""
        try:
            logger.info(f"CONSOLE NOTIFICATION for {operator_id}:")
            logger.info(f"Title: {title}")
            logger.info(f"Request ID: {request_id}")
            logger.info(f"Message: {message}")
            
        except Exception as e:
            logger.error(f"Error sending console notification: {e}")
    
    async def get_request_summary(self, request_id: str) -> Optional[HITLRequestSummary]:
        """Get comprehensive summary of HITL request processing"""
        try:
            request = self.requests.get(request_id)
            if not request:
                return None
            
            response = self.responses.get(request_id)
            
            # Calculate processing time
            processing_time = None
            if request.completed_at and request.created_at:
                processing_time = (request.completed_at - request.created_at).total_seconds()
            
            # Calculate human interaction time
            human_interaction_time = None
            if response and response.created_at and request.created_at:
                human_interaction_time = (response.created_at - request.created_at).total_seconds()
            
            # Determine outcome
            outcome = "Unknown"
            if request.status == HITLRequestStatus.COMPLETED:
                outcome = f"Completed successfully via {response.type.value if response else 'default action'}"
            elif request.status == HITLRequestStatus.TIMEOUT:
                outcome = f"Timed out, default action executed: {request.default_action}"
            elif request.status == HITLRequestStatus.CANCELLED:
                outcome = "Cancelled by user"
            elif request.status == HITLRequestStatus.ESCALATED:
                outcome = f"Escalated to level {len([tag for tag in request.tags if tag.startswith('escalated_level_')])}"
            
            # Generate recommendations
            recommendations = []
            if request.status == HITLRequestStatus.TIMEOUT:
                recommendations.append("Consider reducing timeout duration for similar requests")
                recommendations.append("Review default action appropriateness")
            if request.status == HITLRequestStatus.ESCALATED:
                recommendations.append("Consider increasing initial operator capacity")
                recommendations.append("Review request prioritization logic")
            if processing_time and processing_time > 300:  # 5 minutes
                recommendations.append("Consider optimizing request processing workflow")
            
            return HITLRequestSummary(
                request_id=request_id,
                status=request.status,
                processing_time=processing_time,
                human_interaction_time=human_interaction_time,
                outcome=outcome,
                recommendations=recommendations,
                metadata={
                    "priority_score": request.priority_score,
                    "escalation_level": len([tag for tag in request.tags if tag.startswith('escalated_level_')]),
                    "assigned_operator": request.assigned_to,
                    "tags": request.tags
                }
            )
            
        except Exception as e:
            logger.error(f"Error getting request summary for {request_id}: {e}")
            return None
    
    async def get_performance_metrics(self) -> Dict[str, Any]:
        """Get comprehensive performance metrics"""
        try:
            # Get system metrics
            system_metrics = await self.get_system_metrics()
            
            # Get operator metrics
            operator_metrics = await self.get_all_operator_metrics()
            
            # Calculate additional performance indicators
            response_time_percentiles = self._calculate_response_time_percentiles()
            queue_time_percentiles = self._calculate_queue_time_percentiles()
            
            # Calculate SLA compliance
            sla_metrics = self._calculate_sla_metrics()
            
            return {
                "system_metrics": system_metrics.dict(),
                "operator_metrics": {op_id: op.dict() for op_id, op in operator_metrics.items()},
                "response_time_percentiles": response_time_percentiles,
                "queue_time_percentiles": queue_time_percentiles,
                "sla_metrics": sla_metrics,
                "last_updated": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting performance metrics: {e}")
            return {}
    
    def _calculate_response_time_percentiles(self) -> Dict[str, float]:
        """Calculate response time percentiles"""
        try:
            response_times = []
            for request_id, response in self.responses.items():
                request = self.requests.get(request_id)
                if request and request.completed_at and request.created_at:
                    response_time = (request.completed_at - request.created_at).total_seconds()
                    response_times.append(response_time)
            
            if not response_times:
                return {}
            
            response_times.sort()
            n = len(response_times)
            
            return {
                "p50": response_times[n // 2],
                "p90": response_times[int(n * 0.9)],
                "p95": response_times[int(n * 0.95)],
                "p99": response_times[int(n * 0.99)] if n > 100 else response_times[-1]
            }
            
        except Exception as e:
            logger.error(f"Error calculating response time percentiles: {e}")
            return {}
    
    def _calculate_queue_time_percentiles(self) -> Dict[str, float]:
        """Calculate queue time percentiles"""
        try:
            # This would calculate actual queue times
            # For now, return empty dict as placeholder
            return {}
            
        except Exception as e:
            logger.error(f"Error calculating queue time percentiles: {e}")
            return {}
    
    def _calculate_sla_metrics(self) -> Dict[str, Any]:
        """Calculate SLA compliance metrics"""
        try:
            total_requests = len(self.requests)
            if total_requests == 0:
                return {}
            
            # Calculate SLA compliance based on response time
            sla_threshold = 300  # 5 minutes
            sla_compliant = 0
            
            for request_id, response in self.responses.items():
                request = self.requests.get(request_id)
                if request and request.completed_at and request.created_at:
                    response_time = (request.completed_at - request.created_at).total_seconds()
                    if response_time <= sla_threshold:
                        sla_compliant += 1
            
            sla_compliance_rate = sla_compliant / total_requests if total_requests > 0 else 0.0
            
            return {
                "sla_threshold_seconds": sla_threshold,
                "sla_compliant_requests": sla_compliant,
                "sla_compliance_rate": sla_compliance_rate,
                "total_requests": total_requests
            }
            
        except Exception as e:
            logger.error(f"Error calculating SLA metrics: {e}")
            return {} 