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
        """Get load balancing recommendations based on current state"""
        try:
            recommendations = []
            
            # Check for overloaded operators
            overloaded_operators = [
                op_id for op_id, op in self.operators.items()
                if op.workload_score > self.overload_threshold
            ]
            
            if overloaded_operators:
                recommendations.append(f"Operators {overloaded_operators} are overloaded. Consider redistributing workload.")
            
            # Check for underutilized operators
            underutilized_operators = [
                op_id for op_id, op in self.operators.items()
                if op.workload_score < self.underload_threshold and op.is_available
            ]
            
            if underutilized_operators:
                recommendations.append(f"Operators {underutilized_operators} are underutilized. Consider assigning more requests.")
            
            # Check strategy effectiveness
            if self.metrics.strategy_effectiveness:
                best_strategy = max(self.metrics.strategy_effectiveness.items(), key=lambda x: x[1])
                recommendations.append(f"Strategy '{best_strategy[0]}' is performing best with {best_strategy[1]:.2f} effectiveness.")
            
            # Check for operator availability issues
            unavailable_operators = [
                op_id for op_id, op in self.operators.items()
                if not op.is_available
            ]
            
            if unavailable_operators:
                recommendations.append(f"Operators {unavailable_operators} are unavailable. Consider activating backup operators.")
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error getting load balancing recommendations: {e}")
            return []
    
    async def get_performance_metrics(self) -> Dict[str, Any]:
        """Get comprehensive performance metrics for HITL load balancing"""
        try:
            # Calculate operator performance metrics
            operator_performance = {}
            for op_id, op in self.operators.items():
                operator_performance[op_id] = {
                    "workload_score": op.workload_score,
                    "current_requests": op.current_requests,
                    "max_requests": op.max_requests,
                    "utilization_percent": (op.current_requests / op.max_requests * 100) if op.max_requests > 0 else 0,
                    "is_available": op.is_available,
                    "response_time_avg": op.response_time_avg,
                    "completion_rate": op.completion_rate,
                    "last_activity": op.last_activity.isoformat() if op.last_activity else None,
                    "specializations": op.specializations
                }
            
            # Calculate distribution metrics
            total_requests = sum(op.current_requests for op in self.operators.values())
            distribution_metrics = {
                "total_active_requests": total_requests,
                "requests_per_operator": {op_id: op.current_requests for op_id, op in self.operators.items()},
                "average_requests_per_operator": total_requests / len(self.operators) if self.operators else 0,
                "operator_count": len(self.operators),
                "available_operator_count": len([op for op in self.operators.values() if op.is_available])
            }
            
            # Calculate efficiency metrics
            efficiency_metrics = {
                "overall_utilization": sum(op.workload_score for op in self.operators.values()) / len(self.operators) if self.operators else 0,
                "load_balance_score": self._calculate_load_balance_score(),
                "strategy_effectiveness": self.metrics.strategy_effectiveness,
                "average_distribution_time": self.metrics.average_distribution_time,
                "requests_rejected_rate": self.metrics.requests_rejected / max(self.metrics.total_requests_processed, 1)
            }
            
            # Calculate SLA metrics
            sla_metrics = self._calculate_sla_metrics()
            
            return {
                "operator_performance": operator_performance,
                "distribution_metrics": distribution_metrics,
                "efficiency_metrics": efficiency_metrics,
                "sla_metrics": sla_metrics,
                "load_balancer_metrics": self.metrics.dict(),
                "last_optimization": self.last_optimization.isoformat(),
                "current_strategy": self.strategy.value,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting performance metrics: {e}")
            return {}
    
    def _calculate_load_balance_score(self) -> float:
        """Calculate how well the load is balanced across operators"""
        try:
            if not self.operators:
                return 0.0
            
            workloads = [op.workload_score for op in self.operators.values() if op.is_available]
            if not workloads:
                return 0.0
            
            # Calculate coefficient of variation (lower is better)
            mean_workload = sum(workloads) / len(workloads)
            if mean_workload == 0:
                return 1.0  # Perfect balance if no workload
            
            variance = sum((w - mean_workload) ** 2 for w in workloads) / len(workloads)
            std_dev = variance ** 0.5
            cv = std_dev / mean_workload
            
            # Convert to a score where 1.0 is perfect balance
            balance_score = max(0.0, 1.0 - cv)
            return balance_score
            
        except Exception as e:
            logger.error(f"Error calculating load balance score: {e}")
            return 0.0
    
    def _calculate_sla_metrics(self) -> Dict[str, Any]:
        """Calculate SLA compliance metrics"""
        try:
            # Calculate response time SLA compliance
            response_times = []
            for op in self.operators.values():
                if op.response_time_avg:
                    response_times.append(op.response_time_avg)
            
            if not response_times:
                return {"sla_compliance_rate": 0.0, "average_response_time": None}
            
            sla_threshold = 300  # 5 minutes
            compliant_operators = len([rt for rt in response_times if rt <= sla_threshold])
            sla_compliance_rate = compliant_operators / len(response_times)
            
            return {
                "sla_compliance_rate": sla_compliance_rate,
                "average_response_time": sum(response_times) / len(response_times),
                "sla_threshold_seconds": sla_threshold,
                "compliant_operators": compliant_operators,
                "total_operators": len(response_times)
            }
            
        except Exception as e:
            logger.error(f"Error calculating SLA metrics: {e}")
            return {"sla_compliance_rate": 0.0, "average_response_time": None}
    
    async def get_optimization_recommendations(self) -> List[Dict[str, Any]]:
        """Get specific optimization recommendations"""
        try:
            recommendations = []
            
            # Analyze operator utilization
            for op_id, op in self.operators.items():
                if op.workload_score > self.overload_threshold:
                    recommendations.append({
                        "type": "overload_warning",
                        "operator_id": op_id,
                        "severity": "high",
                        "message": f"Operator {op_id} is overloaded ({op.workload_score:.2f})",
                        "suggestion": "Consider redistributing requests or adding capacity",
                        "impact": "High response times and potential SLA violations"
                    })
                
                elif op.workload_score < self.underload_threshold and op.is_available:
                    recommendations.append({
                        "type": "underutilization",
                        "operator_id": op_id,
                        "severity": "medium",
                        "message": f"Operator {op_id} is underutilized ({op.workload_score:.2f})",
                        "suggestion": "Assign more requests to improve efficiency",
                        "impact": "Reduced system efficiency"
                    })
            
            # Analyze strategy performance
            if self.metrics.strategy_effectiveness:
                best_strategy = max(self.metrics.strategy_effectiveness.items(), key=lambda x: x[1])
                current_effectiveness = self.metrics.strategy_effectiveness.get(self.strategy.value, 0.0)
                
                if best_strategy[0] != self.strategy.value and best_strategy[1] > current_effectiveness * 1.1:
                    recommendations.append({
                        "type": "strategy_optimization",
                        "severity": "medium",
                        "message": f"Strategy '{best_strategy[0]}' performs {best_strategy[1]/current_effectiveness:.1f}x better than current",
                        "suggestion": f"Consider switching to {best_strategy[0]} strategy",
                        "impact": "Improved load distribution efficiency"
                    })
            
            # Analyze response time patterns
            slow_operators = [
                op_id for op_id, op in self.operators.items()
                if op.response_time_avg and op.response_time_avg > 600  # 10 minutes
            ]
            
            if slow_operators:
                recommendations.append({
                    "type": "performance_issue",
                    "severity": "high",
                    "message": f"Operators {slow_operators} have slow response times",
                    "suggestion": "Investigate performance issues and consider training or reassignment",
                    "impact": "SLA violations and poor user experience"
                })
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error getting optimization recommendations: {e}")
            return []
    
    async def get_workload_forecast(self, hours_ahead: int = 24) -> Dict[str, Any]:
        """Forecast workload for the next N hours"""
        try:
            # Simple forecasting based on historical patterns
            # In a real implementation, this would use more sophisticated time series analysis
            
            current_total_requests = sum(op.current_requests for op in self.operators.values())
            current_utilization = sum(op.workload_score for op in self.operators.values()) / len(self.operators) if self.operators else 0
            
            # Estimate future workload based on current trends
            # This is a simplified model - real implementation would use historical data
            forecast_requests = current_total_requests
            forecast_utilization = current_utilization
            
            # Add some variation based on time of day (simplified)
            hour = datetime.utcnow().hour
            if 9 <= hour <= 17:  # Business hours
                forecast_requests *= 1.2
                forecast_utilization *= 1.1
            elif 0 <= hour <= 6:  # Off hours
                forecast_requests *= 0.7
                forecast_utilization *= 0.8
            
            # Calculate capacity requirements
            total_capacity = sum(op.max_concurrent_requests for op in self.operators.values())
            capacity_needed = forecast_requests / 0.8  # Assume 80% utilization target
            
            return {
                "current_state": {
                    "total_requests": current_total_requests,
                    "utilization": current_utilization,
                    "capacity": total_capacity
                },
                "forecast": {
                    "hours_ahead": hours_ahead,
                    "predicted_requests": int(forecast_requests),
                    "predicted_utilization": forecast_utilization,
                    "capacity_needed": int(capacity_needed),
                    "capacity_surplus": int(total_capacity - capacity_needed)
                },
                "recommendations": self._generate_forecast_recommendations(
                    current_total_requests, forecast_requests, total_capacity, capacity_needed
                )
            }
            
        except Exception as e:
            logger.error(f"Error generating workload forecast: {e}")
            return {}
    
    def _generate_forecast_recommendations(self, current_requests: int, forecast_requests: float, 
                                         current_capacity: int, needed_capacity: int) -> List[str]:
        """Generate recommendations based on workload forecast"""
        recommendations = []
        
        if needed_capacity > current_capacity * 1.2:
            recommendations.append("Significant capacity increase needed. Consider adding operators or increasing limits.")
        elif needed_capacity > current_capacity:
            recommendations.append("Moderate capacity increase recommended.")
        elif needed_capacity < current_capacity * 0.7:
            recommendations.append("Excess capacity detected. Consider reducing operator limits or reassigning operators.")
        
        if forecast_requests > current_requests * 1.5:
            recommendations.append("Expected workload increase. Prepare for higher request volume.")
        elif forecast_requests < current_requests * 0.5:
            recommendations.append("Expected workload decrease. Consider maintenance activities.")
        
        return recommendations
    
    async def get_operator_performance_report(self, operator_id: str) -> Dict[str, Any]:
        """Get detailed performance report for a specific operator"""
        try:
            operator = self.operators.get(operator_id)
            if not operator:
                return {"error": f"Operator {operator_id} not found"}
            
            # Calculate performance metrics
            utilization_percent = (operator.current_requests / operator.max_concurrent_requests * 100) if operator.max_concurrent_requests > 0 else 0
            
            # Get recent request history
            recent_requests = [
                req for req_id, req in self._get_recent_requests_for_operator(operator_id)
            ]
            
            # Calculate performance trends
            performance_trends = self._calculate_operator_trends(operator_id)
            
            return {
                "operator_info": {
                    "id": operator_id,
                    "name": operator.operator_name,
                    "specializations": operator.specializations,
                    "max_concurrent_requests": operator.max_concurrent_requests,
                    "is_available": operator.is_available
                },
                "current_metrics": {
                    "current_requests": operator.current_requests,
                    "utilization_percent": utilization_percent,
                    "workload_score": operator.workload_score,
                    "response_time_avg": operator.response_time_avg,
                    "completion_rate": operator.completion_rate,
                    "last_activity": operator.last_activity.isoformat() if operator.last_activity else None
                },
                "recent_activity": {
                    "recent_requests": len(recent_requests),
                    "request_types": self._categorize_requests(recent_requests)
                },
                "performance_trends": performance_trends,
                "recommendations": self._generate_operator_recommendations(operator)
            }
            
        except Exception as e:
            logger.error(f"Error generating operator performance report for {operator_id}: {e}")
            return {"error": str(e)}
    
    def _get_recent_requests_for_operator(self, operator_id: str) -> List[tuple]:
        """Get recent requests assigned to an operator"""
        try:
            # This would query the actual request history
            # For now, return empty list as placeholder
            return []
        except Exception as e:
            logger.error(f"Error getting recent requests for operator {operator_id}: {e}")
            return []
    
    def _categorize_requests(self, requests: List) -> Dict[str, int]:
        """Categorize requests by type"""
        try:
            categories = {}
            for request in requests:
                # This would categorize based on actual request data
                # For now, return empty dict as placeholder
                pass
            return categories
        except Exception as e:
            logger.error(f"Error categorizing requests: {e}")
            return {}
    
    def _calculate_operator_trends(self, operator_id: str) -> Dict[str, Any]:
        """Calculate performance trends for an operator"""
        try:
            # This would calculate actual trends from historical data
            # For now, return placeholder data
            return {
                "response_time_trend": "stable",
                "utilization_trend": "increasing",
                "completion_rate_trend": "stable"
            }
        except Exception as e:
            logger.error(f"Error calculating trends for operator {operator_id}: {e}")
            return {}
    
    def _generate_operator_recommendations(self, operator: HITLWorkloadMetrics) -> List[str]:
        """Generate recommendations for operator improvement"""
        recommendations = []
        
        if operator.workload_score > self.overload_threshold:
            recommendations.append("Consider reducing workload to prevent burnout")
        
        if operator.response_time_avg and operator.response_time_avg > 600:
            recommendations.append("Response time is high - consider additional training or support")
        
        if operator.completion_rate < 0.8:
            recommendations.append("Completion rate is low - review task complexity and provide support")
        
        if not operator.last_activity or (datetime.utcnow() - operator.last_activity) > timedelta(hours=1):
            recommendations.append("No recent activity - check availability and engagement")
        
        return recommendations 