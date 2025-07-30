"""
HITL Load Balancer Agent for Phase 6.1.

This agent is responsible for load balancing HITL requests across human operators,
monitoring workload, and optimizing request distribution for maximum efficiency.
"""

import asyncio
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Any, Tuple
from loguru import logger
from pydantic import BaseModel, Field

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.hitl import (
    HITLRequest, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLWorkloadMetrics, HITLConfiguration
)
from ..utils.error_handling import Error, ErrorCode, ErrorSeverity


class LoadBalancingStrategy(str, Enum):
    """Load balancing strategies"""
    ROUND_ROBIN = "round_robin"
    LEAST_LOADED = "least_loaded"
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"
    SPECIALIZATION_BASED = "specialization_based"
    PERFORMANCE_BASED = "performance_based"
    HYBRID = "hybrid"


class OperatorState(str, Enum):
    """Operator states"""
    AVAILABLE = "available"
    BUSY = "busy"
    OVERLOADED = "overloaded"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"


class LoadBalancerMetrics(BaseModel):
    """Load balancer metrics"""
    total_requests_processed: int = Field(description="Total requests processed")
    requests_distributed: int = Field(description="Requests successfully distributed")
    requests_rejected: int = Field(description="Requests rejected due to overload")
    average_distribution_time: Optional[float] = Field(default=None, description="Average time to distribute request")
    operator_utilization: Dict[str, float] = Field(default_factory=dict, description="Utilization by operator")
    strategy_effectiveness: Dict[str, float] = Field(default_factory=dict, description="Effectiveness by strategy")
    last_optimization: Optional[datetime] = Field(default=None, description="Last optimization timestamp")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metrics metadata")


class HITLLoadBalancerAgent(Agent):
    """
    HITL Load Balancer Agent that optimizes request distribution across human operators.
    
    This agent monitors operator workload, implements various load balancing strategies,
    and dynamically adjusts request distribution for optimal performance.
    """
    
    def __init__(self, name: str = "hitl_load_balancer"):
        super().__init__(
            name=name,
            instruction="""You are the HITL Load Balancer Agent responsible for optimizing
            request distribution across human operators. Your role is to:
            
            1. Monitor operator workload and availability
            2. Implement intelligent load balancing strategies
            3. Optimize request distribution for maximum efficiency
            4. Prevent operator overload and burnout
            5. Adapt to changing workload patterns
            6. Provide workload analytics and recommendations
            
            Always prioritize operator well-being and system efficiency.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # Load balancing state
        self.operators: Dict[str, HITLWorkloadMetrics] = {}
        self.operator_states: Dict[str, OperatorState] = {}
        self.request_history: List[Tuple[str, str, datetime]] = []  # (request_id, operator_id, timestamp)
        
        # Configuration
        self.config = HITLConfiguration()
        self.strategy = LoadBalancingStrategy.HYBRID
        self.overload_threshold = 0.8
        self.underload_threshold = 0.2
        
        # Metrics
        self.metrics = LoadBalancerMetrics()
        self.last_optimization = datetime.utcnow()
        
        # Processing state
        self.is_running = False
        self.monitoring_task: Optional[asyncio.Task] = None
        self.optimization_task: Optional[asyncio.Task] = None
        
        # Strategy weights for hybrid approach
        self.strategy_weights = {
            LoadBalancingStrategy.LEAST_LOADED: 0.4,
            LoadBalancingStrategy.SPECIALIZATION_BASED: 0.3,
            LoadBalancingStrategy.PERFORMANCE_BASED: 0.2,
            LoadBalancingStrategy.ROUND_ROBIN: 0.1
        }
    
    async def start(self):
        """Start the load balancer"""
        if self.is_running:
            logger.warning("HITL Load Balancer is already running")
            return
        
        self.is_running = True
        
        # Start background tasks
        self.monitoring_task = asyncio.create_task(self._workload_monitoring_loop())
        self.optimization_task = asyncio.create_task(self._optimization_loop())
        
        logger.info("HITL Load Balancer started successfully")
    
    async def stop(self):
        """Stop the load balancer"""
        if not self.is_running:
            logger.warning("HITL Load Balancer is not running")
            return
        
        self.is_running = False
        
        # Cancel background tasks
        if self.monitoring_task:
            self.monitoring_task.cancel()
        if self.optimization_task:
            self.optimization_task.cancel()
        
        # Wait for tasks to complete
        await asyncio.gather(
            self.monitoring_task, self.optimization_task,
            return_exceptions=True
        )
        
        logger.info("HITL Load Balancer stopped successfully")
    
    async def register_operator(self, operator_id: str, operator_metrics: HITLWorkloadMetrics):
        """Register a new operator with the load balancer"""
        self.operators[operator_id] = operator_metrics
        self.operator_states[operator_id] = OperatorState.AVAILABLE
        
        logger.info(f"Registered operator {operator_id} with load balancer")
    
    async def unregister_operator(self, operator_id: str):
        """Unregister an operator from the load balancer"""
        if operator_id in self.operators:
            del self.operators[operator_id]
            del self.operator_states[operator_id]
            
            logger.info(f"Unregistered operator {operator_id} from load balancer")
    
    async def select_operator(self, request: HITLRequest) -> Optional[str]:
        """Select the best operator for a request"""
        try:
            # Update metrics
            self.metrics.total_requests_processed += 1
            start_time = datetime.utcnow()
            
            # Get available operators
            available_operators = await self._get_available_operators(request)
            
            if not available_operators:
                self.metrics.requests_rejected += 1
                logger.warning(f"No available operators for request {request.id}")
                return None
            
            # Apply load balancing strategy
            selected_operator = await self._apply_load_balancing_strategy(request, available_operators)
            
            if selected_operator:
                # Update metrics
                distribution_time = (datetime.utcnow() - start_time).total_seconds()
                if self.metrics.average_distribution_time is None:
                    self.metrics.average_distribution_time = distribution_time
                else:
                    self.metrics.average_distribution_time = (
                        self.metrics.average_distribution_time + distribution_time
                    ) / 2
                
                self.metrics.requests_distributed += 1
                
                # Record request assignment
                self.request_history.append((request.id, selected_operator, datetime.utcnow()))
                
                # Update operator state
                await self._update_operator_state(selected_operator)
                
                logger.info(f"Assigned request {request.id} to operator {selected_operator}")
                return selected_operator
            else:
                self.metrics.requests_rejected += 1
                logger.warning(f"Could not select operator for request {request.id}")
                return None
                
        except Exception as e:
            logger.exception(f"Error selecting operator for request {request.id}")
            self.metrics.requests_rejected += 1
            return None
    
    async def get_operator_workload(self, operator_id: str) -> Optional[HITLWorkloadMetrics]:
        """Get current workload for a specific operator"""
        return self.operators.get(operator_id)
    
    async def get_all_operator_workloads(self) -> Dict[str, HITLWorkloadMetrics]:
        """Get workload for all operators"""
        return self.operators.copy()
    
    async def get_load_balancer_metrics(self) -> LoadBalancerMetrics:
        """Get load balancer metrics"""
        return self.metrics
    
    async def set_strategy(self, strategy: LoadBalancingStrategy):
        """Set the load balancing strategy"""
        self.strategy = strategy
        logger.info(f"Load balancing strategy changed to {strategy}")
    
    async def set_overload_threshold(self, threshold: float):
        """Set the overload threshold"""
        if 0.0 <= threshold <= 1.0:
            self.overload_threshold = threshold
            logger.info(f"Overload threshold set to {threshold}")
        else:
            raise ValueError("Overload threshold must be between 0.0 and 1.0")
    
    async def _workload_monitoring_loop(self):
        """Monitor operator workload continuously"""
        while self.is_running:
            try:
                await self._update_operator_states()
                await self._calculate_utilization_metrics()
                await asyncio.sleep(5)  # Check every 5 seconds
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in workload monitoring loop")
                await asyncio.sleep(30)
    
    async def _optimization_loop(self):
        """Periodically optimize load balancing"""
        while self.is_running:
            try:
                await self._optimize_load_balancing()
                await asyncio.sleep(60)  # Optimize every minute
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error in optimization loop")
                await asyncio.sleep(300)  # 5 minutes
    
    async def _get_available_operators(self, request: HITLRequest) -> List[Tuple[str, HITLWorkloadMetrics]]:
        """Get list of available operators for a request"""
        available_operators = []
        
        for operator_id, operator in self.operators.items():
            # Check if operator is available
            if self.operator_states.get(operator_id) != OperatorState.AVAILABLE:
                continue
            
            # Check if operator has capacity
            current_load = operator.in_progress_requests / operator.max_concurrent_requests
            if current_load >= self.overload_threshold:
                continue
            
            # Check if operator has required specializations
            if not self._operator_matches_request(operator, request):
                continue
            
            available_operators.append((operator_id, operator))
        
        return available_operators
    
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
    
    async def _apply_load_balancing_strategy(
        self,
        request: HITLRequest,
        available_operators: List[Tuple[str, HITLWorkloadMetrics]]
    ) -> Optional[str]:
        """Apply the selected load balancing strategy"""
        if self.strategy == LoadBalancingStrategy.ROUND_ROBIN:
            return await self._round_robin_strategy(available_operators)
        elif self.strategy == LoadBalancingStrategy.LEAST_LOADED:
            return await self._least_loaded_strategy(available_operators)
        elif self.strategy == LoadBalancingStrategy.WEIGHTED_ROUND_ROBIN:
            return await self._weighted_round_robin_strategy(available_operators)
        elif self.strategy == LoadBalancingStrategy.SPECIALIZATION_BASED:
            return await self._specialization_based_strategy(request, available_operators)
        elif self.strategy == LoadBalancingStrategy.PERFORMANCE_BASED:
            return await self._performance_based_strategy(available_operators)
        elif self.strategy == LoadBalancingStrategy.HYBRID:
            return await self._hybrid_strategy(request, available_operators)
        else:
            # Default to least loaded
            return await self._least_loaded_strategy(available_operators)
    
    async def _round_robin_strategy(self, available_operators: List[Tuple[str, HITLWorkloadMetrics]]) -> Optional[str]:
        """Round robin load balancing strategy"""
        if not available_operators:
            return None
        
        # Simple round robin - select next operator in list
        # In practice, you might want to maintain a counter
        return available_operators[0][0]
    
    async def _least_loaded_strategy(self, available_operators: List[Tuple[str, HITLWorkloadMetrics]]) -> Optional[str]:
        """Least loaded load balancing strategy"""
        if not available_operators:
            return None
        
        # Find operator with lowest current load
        best_operator = None
        lowest_load = float('inf')
        
        for operator_id, operator in available_operators:
            current_load = operator.in_progress_requests / operator.max_concurrent_requests
            if current_load < lowest_load:
                lowest_load = current_load
                best_operator = operator_id
        
        return best_operator
    
    async def _weighted_round_robin_strategy(self, available_operators: List[Tuple[str, HITLWorkloadMetrics]]) -> Optional[str]:
        """Weighted round robin load balancing strategy"""
        if not available_operators:
            return None
        
        # Calculate weights based on capacity
        total_capacity = sum(op.max_concurrent_requests for _, op in available_operators)
        weights = []
        
        for operator_id, operator in available_operators:
            weight = operator.max_concurrent_requests / total_capacity
            weights.append((operator_id, weight))
        
        # Select operator based on weights (simplified implementation)
        # In practice, you'd implement proper weighted selection
        return weights[0][0]
    
    async def _specialization_based_strategy(
        self,
        request: HITLRequest,
        available_operators: List[Tuple[str, HITLWorkloadMetrics]]
    ) -> Optional[str]:
        """Specialization-based load balancing strategy"""
        if not available_operators:
            return None
        
        # Find operators with exact specialization match
        exact_matches = []
        partial_matches = []
        
        for operator_id, operator in available_operators:
            if request.type.value in operator.specializations:
                exact_matches.append((operator_id, operator))
            elif request.severity.value in operator.specializations:
                partial_matches.append((operator_id, operator))
        
        # Prefer exact matches
        if exact_matches:
            # Among exact matches, choose least loaded
            return await self._least_loaded_strategy(exact_matches)
        elif partial_matches:
            # Among partial matches, choose least loaded
            return await self._least_loaded_strategy(partial_matches)
        else:
            # No specialization match, use least loaded
            return await self._least_loaded_strategy(available_operators)
    
    async def _performance_based_strategy(self, available_operators: List[Tuple[str, HITLWorkloadMetrics]]) -> Optional[str]:
        """Performance-based load balancing strategy"""
        if not available_operators:
            return None
        
        # Find operator with best performance (lowest response time)
        best_operator = None
        best_performance = float('inf')
        
        for operator_id, operator in available_operators:
            if operator.average_response_time is not None:
                if operator.average_response_time < best_performance:
                    best_performance = operator.average_response_time
                    best_operator = operator_id
        
        # If no performance data, fall back to least loaded
        if best_operator is None:
            return await self._least_loaded_strategy(available_operators)
        
        return best_operator
    
    async def _hybrid_strategy(
        self,
        request: HITLRequest,
        available_operators: List[Tuple[str, HITLWorkloadMetrics]]
    ) -> Optional[str]:
        """Hybrid load balancing strategy combining multiple approaches"""
        if not available_operators:
            return None
        
        # Calculate scores for each strategy
        scores = {}
        
        for operator_id, operator in available_operators:
            scores[operator_id] = 0.0
            
            # Least loaded score
            current_load = operator.in_progress_requests / operator.max_concurrent_requests
            load_score = 1.0 - current_load
            scores[operator_id] += load_score * self.strategy_weights[LoadBalancingStrategy.LEAST_LOADED]
            
            # Specialization score
            spec_score = 0.0
            if request.type.value in operator.specializations:
                spec_score = 1.0
            elif request.severity.value in operator.specializations:
                spec_score = 0.5
            scores[operator_id] += spec_score * self.strategy_weights[LoadBalancingStrategy.SPECIALIZATION_BASED]
            
            # Performance score
            if operator.average_response_time is not None:
                # Lower response time is better
                perf_score = max(0, 1.0 - (operator.average_response_time / 300))  # 5 minutes max
                scores[operator_id] += perf_score * self.strategy_weights[LoadBalancingStrategy.PERFORMANCE_BASED]
            
            # Round robin score (simple distribution)
            rr_score = 1.0 / len(available_operators)
            scores[operator_id] += rr_score * self.strategy_weights[LoadBalancingStrategy.ROUND_ROBIN]
        
        # Select operator with highest score
        best_operator = max(scores.items(), key=lambda x: x[1])[0]
        return best_operator
    
    async def _update_operator_states(self):
        """Update operator states based on current workload"""
        for operator_id, operator in self.operators.items():
            current_load = operator.in_progress_requests / operator.max_concurrent_requests
            
            if not operator.is_available:
                self.operator_states[operator_id] = OperatorState.OFFLINE
            elif current_load >= self.overload_threshold:
                self.operator_states[operator_id] = OperatorState.OVERLOADED
            elif current_load > 0:
                self.operator_states[operator_id] = OperatorState.BUSY
            else:
                self.operator_states[operator_id] = OperatorState.AVAILABLE
    
    async def _calculate_utilization_metrics(self):
        """Calculate utilization metrics for all operators"""
        for operator_id, operator in self.operators.items():
            utilization = operator.in_progress_requests / operator.max_concurrent_requests
            self.metrics.operator_utilization[operator_id] = utilization
    
    async def _optimize_load_balancing(self):
        """Optimize load balancing based on current metrics"""
        try:
            # Analyze current performance
            total_operators = len(self.operators)
            if total_operators == 0:
                return
            
            # Calculate average utilization
            avg_utilization = sum(self.metrics.operator_utilization.values()) / total_operators
            
            # Check for overload conditions
            overloaded_count = sum(
                1 for util in self.metrics.operator_utilization.values()
                if util >= self.overload_threshold
            )
            
            # Check for underload conditions
            underloaded_count = sum(
                1 for util in self.metrics.operator_utilization.values()
                if util <= self.underload_threshold
            )
            
            # Adjust strategy weights based on conditions
            if overloaded_count > total_operators * 0.5:
                # Many operators overloaded, prioritize least loaded
                self.strategy_weights[LoadBalancingStrategy.LEAST_LOADED] = 0.6
                self.strategy_weights[LoadBalancingStrategy.SPECIALIZATION_BASED] = 0.2
                self.strategy_weights[LoadBalancingStrategy.PERFORMANCE_BASED] = 0.1
                self.strategy_weights[LoadBalancingStrategy.ROUND_ROBIN] = 0.1
                
                logger.info("Load balancer optimized for overload conditions")
            
            elif underloaded_count > total_operators * 0.5:
                # Many operators underloaded, can prioritize specialization
                self.strategy_weights[LoadBalancingStrategy.LEAST_LOADED] = 0.2
                self.strategy_weights[LoadBalancingStrategy.SPECIALIZATION_BASED] = 0.5
                self.strategy_weights[LoadBalancingStrategy.PERFORMANCE_BASED] = 0.2
                self.strategy_weights[LoadBalancingStrategy.ROUND_ROBIN] = 0.1
                
                logger.info("Load balancer optimized for underload conditions")
            
            # Update optimization timestamp
            self.last_optimization = datetime.utcnow()
            self.metrics.last_optimization = self.last_optimization
            
            # Clean up old request history
            cutoff_time = datetime.utcnow() - timedelta(hours=24)
            self.request_history = [
                (req_id, op_id, timestamp)
                for req_id, op_id, timestamp in self.request_history
                if timestamp > cutoff_time
            ]
            
        except Exception as e:
            logger.exception("Error optimizing load balancing")
    
    async def _update_operator_state(self, operator_id: str):
        """Update state for a specific operator after assignment"""
        if operator_id in self.operators:
            operator = self.operators[operator_id]
            current_load = operator.in_progress_requests / operator.max_concurrent_requests
            
            if current_load >= self.overload_threshold:
                self.operator_states[operator_id] = OperatorState.OVERLOADED
            elif current_load > 0:
                self.operator_states[operator_id] = OperatorState.BUSY
            else:
                self.operator_states[operator_id] = OperatorState.AVAILABLE
    
    async def get_operator_state(self, operator_id: str) -> Optional[OperatorState]:
        """Get current state of a specific operator"""
        return self.operator_states.get(operator_id)
    
    async def get_all_operator_states(self) -> Dict[str, OperatorState]:
        """Get states of all operators"""
        return self.operator_states.copy()
    
    async def set_operator_availability(self, operator_id: str, is_available: bool):
        """Set availability of a specific operator"""
        if operator_id in self.operators:
            self.operators[operator_id].is_available = is_available
            if not is_available:
                self.operator_states[operator_id] = OperatorState.OFFLINE
            else:
                await self._update_operator_state(operator_id)
            
            logger.info(f"Operator {operator_id} availability set to {is_available}")
    
    async def get_load_balancing_recommendations(self) -> List[str]:
        """Get recommendations for load balancing optimization"""
        recommendations = []
        
        # Analyze operator utilization
        avg_utilization = sum(self.metrics.operator_utilization.values()) / len(self.metrics.operator_utilization) if self.metrics.operator_utilization else 0
        
        if avg_utilization > 0.8:
            recommendations.append("High system utilization detected. Consider adding more operators or increasing capacity.")
        
        if avg_utilization < 0.2:
            recommendations.append("Low system utilization detected. Consider reducing operator capacity or consolidating operators.")
        
        # Analyze request distribution
        if self.request_history:
            operator_counts = {}
            for _, operator_id, _ in self.request_history[-100:]:  # Last 100 requests
                operator_counts[operator_id] = operator_counts.get(operator_id, 0) + 1
            
            if operator_counts:
                max_requests = max(operator_counts.values())
                min_requests = min(operator_counts.values())
                
                if max_requests > min_requests * 2:
                    recommendations.append("Uneven request distribution detected. Consider adjusting load balancing strategy.")
        
        # Analyze performance
        if self.metrics.average_distribution_time and self.metrics.average_distribution_time > 1.0:
            recommendations.append("High distribution time detected. Consider optimizing load balancing algorithm.")
        
        return recommendations 