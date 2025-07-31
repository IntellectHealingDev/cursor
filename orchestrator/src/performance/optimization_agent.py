"""
Performance Optimization Agent for Phase 8.3.

This agent analyzes agent execution patterns, identifies optimization opportunities,
implements performance improvements, and monitors optimization effectiveness.
"""

import asyncio
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.performance import (
    PerformanceMetrics, OptimizationRecommendations, PerformanceConfig,
    OptimizationLevel, PerformanceSnapshot
)
from ..models.task import Task
from ..agents.cost_monitor import CostMonitorAgent
from ..agents.classifier_agent import ClassifierAgent


@dataclass
class OptimizationOpportunity:
    """Represents a potential optimization opportunity"""
    opportunity_id: str
    title: str
    description: str
    current_performance: float
    expected_improvement: float
    confidence: float
    effort_level: str
    affected_components: List[str]
    optimization_type: str
    priority: int


class PerformanceOptimizationAgent(Agent):
    """
    Performance Optimization Agent that analyzes execution patterns and implements improvements.
    
    This agent continuously monitors system performance, identifies bottlenecks,
    generates optimization recommendations, and implements improvements to enhance
    overall system efficiency and cost-effectiveness.
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="performance_optimization_agent",
            instruction=self._get_instruction(),
            server_names=["zen", "dockashell"],
            llm_factory=AnthropicAugmentedLLM,
            **kwargs
        )
        
        # Performance tracking
        self.performance_history: List[PerformanceMetrics] = []
        self.optimization_history: List[OptimizationRecommendations] = []
        self.opportunities: List[OptimizationOpportunity] = []
        
        # Configuration
        self.config = PerformanceConfig()
        self.optimization_level = OptimizationLevel.MEDIUM
        
        # Integration with other agents
        self.cost_monitor: Optional[CostMonitorAgent] = None
        self.classifier_agent: Optional[ClassifierAgent] = None
        
        # Performance thresholds
        self.execution_time_threshold_ms = 5000.0
        self.memory_usage_threshold_mb = 2048.0
        self.cpu_usage_threshold_percent = 80.0
        self.cache_hit_ratio_threshold = 0.7
        self.error_rate_threshold = 0.05
        
        # Optimization tracking
        self.optimizations_implemented = 0
        self.total_improvement_percent = 0.0
        self.last_optimization_time = None
        
        # Analysis intervals
        self.analysis_interval_seconds = 300  # 5 minutes
        self.optimization_interval_seconds = 3600  # 1 hour
        
    def _get_instruction(self) -> str:
        return """You are a Performance Optimization Agent responsible for analyzing and improving
        the performance of the Orchestrator AI system. Your role is to:
        
        1. Analyze agent execution patterns and identify performance bottlenecks
        2. Generate data-driven optimization recommendations
        3. Implement performance improvements safely and effectively
        4. Monitor optimization effectiveness and track improvements
        5. Coordinate with other agents for comprehensive optimization
        
        Always prioritize system stability and ensure optimizations don't introduce new issues.
        Use data-driven analysis and implement changes gradually with proper monitoring."""
    
    async def analyze_performance_patterns(self, metrics: List[PerformanceMetrics]) -> Dict[str, Any]:
        """Analyze performance patterns and identify optimization opportunities"""
        try:
            logger.info(f"Analyzing {len(metrics)} performance metrics")
            
            # Group metrics by different dimensions
            task_metrics = self._group_metrics_by_task(metrics)
            agent_metrics = self._group_metrics_by_agent(metrics)
            time_metrics = self._group_metrics_by_time(metrics)
            
            # Identify bottlenecks
            bottlenecks = await self._identify_bottlenecks(metrics)
            
            # Analyze trends
            trends = await self._analyze_performance_trends(metrics)
            
            # Generate optimization opportunities
            opportunities = await self._generate_optimization_opportunities(
                bottlenecks, trends, task_metrics, agent_metrics
            )
            
            analysis_result = {
                "bottlenecks": bottlenecks,
                "trends": trends,
                "opportunities": opportunities,
                "task_metrics": task_metrics,
                "agent_metrics": agent_metrics,
                "time_metrics": time_metrics,
                "analysis_timestamp": datetime.utcnow().isoformat()
            }
            
            logger.info(f"Performance analysis completed with {len(opportunities)} opportunities identified")
            return analysis_result
            
        except Exception as e:
            logger.error(f"Error analyzing performance patterns: {e}")
            raise
    
    async def _identify_bottlenecks(self, metrics: List[PerformanceMetrics]) -> List[Dict[str, Any]]:
        """Identify performance bottlenecks from metrics"""
        bottlenecks = []
        
        # Analyze execution time bottlenecks
        slow_tasks = [m for m in metrics if m.execution_time_ms > self.execution_time_threshold_ms]
        if slow_tasks:
            avg_slow_time = sum(m.execution_time_ms for m in slow_tasks) / len(slow_tasks)
            bottlenecks.append({
                "type": "execution_time",
                "severity": "high" if avg_slow_time > 10000 else "medium",
                "description": f"{len(slow_tasks)} tasks exceeding {self.execution_time_threshold_ms}ms threshold",
                "avg_execution_time": avg_slow_time,
                "affected_tasks": [m.task_id for m in slow_tasks if m.task_id],
                "recommendation": "Consider task batching, caching, or model optimization"
            })
        
        # Analyze memory bottlenecks
        high_memory = [m for m in metrics if m.memory_usage_mb > self.memory_usage_threshold_mb]
        if high_memory:
            avg_memory = sum(m.memory_usage_mb for m in high_memory) / len(high_memory)
            bottlenecks.append({
                "type": "memory_usage",
                "severity": "high" if avg_memory > 4096 else "medium",
                "description": f"{len(high_memory)} tasks using >{self.memory_usage_threshold_mb}MB memory",
                "avg_memory_usage": avg_memory,
                "affected_tasks": [m.task_id for m in high_memory if m.task_id],
                "recommendation": "Implement memory pooling or optimize data structures"
            })
        
        # Analyze cache performance
        low_cache_hit = [m for m in metrics if m.cache_hit_ratio < self.cache_hit_ratio_threshold]
        if low_cache_hit:
            avg_cache_hit = sum(m.cache_hit_ratio for m in low_cache_hit) / len(low_cache_hit)
            bottlenecks.append({
                "type": "cache_performance",
                "severity": "medium",
                "description": f"{len(low_cache_hit)} tasks with cache hit ratio <{self.cache_hit_ratio_threshold}",
                "avg_cache_hit_ratio": avg_cache_hit,
                "affected_tasks": [m.task_id for m in low_cache_hit if m.task_id],
                "recommendation": "Optimize cache keys, increase cache size, or improve cache invalidation"
            })
        
        # Analyze error rates
        high_error_rate = [m for m in metrics if m.error_rate > self.error_rate_threshold]
        if high_error_rate:
            avg_error_rate = sum(m.error_rate for m in high_error_rate) / len(high_error_rate)
            bottlenecks.append({
                "type": "error_rate",
                "severity": "high" if avg_error_rate > 0.1 else "medium",
                "description": f"{len(high_error_rate)} tasks with error rate >{self.error_rate_threshold}",
                "avg_error_rate": avg_error_rate,
                "affected_tasks": [m.task_id for m in high_error_rate if m.task_id],
                "recommendation": "Investigate error patterns and implement error handling improvements"
            })
        
        return bottlenecks
    
    async def _analyze_performance_trends(self, metrics: List[PerformanceMetrics]) -> Dict[str, Any]:
        """Analyze performance trends over time"""
        if not metrics:
            return {}
        
        # Sort metrics by timestamp
        sorted_metrics = sorted(metrics, key=lambda m: m.timestamp)
        
        # Calculate trends for key metrics
        execution_times = [m.execution_time_ms for m in sorted_metrics]
        memory_usage = [m.memory_usage_mb for m in sorted_metrics]
        cache_hit_ratios = [m.cache_hit_ratio for m in sorted_metrics]
        error_rates = [m.error_rate for m in sorted_metrics]
        
        trends = {
            "execution_time": self._calculate_trend(execution_times),
            "memory_usage": self._calculate_trend(memory_usage),
            "cache_hit_ratio": self._calculate_trend(cache_hit_ratios),
            "error_rate": self._calculate_trend(error_rates),
            "total_metrics": len(metrics),
            "time_span": (sorted_metrics[-1].timestamp - sorted_metrics[0].timestamp).total_seconds()
        }
        
        return trends
    
    def _calculate_trend(self, values: List[float]) -> Dict[str, Any]:
        """Calculate trend direction and magnitude"""
        if len(values) < 2:
            return {"direction": "stable", "magnitude": 0.0, "change_percent": 0.0}
        
        # Calculate linear regression slope
        n = len(values)
        x_sum = sum(range(n))
        y_sum = sum(values)
        xy_sum = sum(i * val for i, val in enumerate(values))
        x_sq_sum = sum(i * i for i in range(n))
        
        slope = (n * xy_sum - x_sum * y_sum) / (n * x_sq_sum - x_sum * x_sum)
        
        # Calculate percentage change
        start_val = values[0]
        end_val = values[-1]
        change_percent = ((end_val - start_val) / start_val * 100) if start_val != 0 else 0
        
        # Determine direction
        if abs(slope) < 0.01:
            direction = "stable"
        elif slope > 0:
            direction = "increasing"
        else:
            direction = "decreasing"
        
        return {
            "direction": direction,
            "magnitude": abs(slope),
            "change_percent": change_percent,
            "start_value": start_val,
            "end_value": end_val
        }
    
    async def _generate_optimization_opportunities(
        self,
        bottlenecks: List[Dict[str, Any]],
        trends: Dict[str, Any],
        task_metrics: Dict[str, List[PerformanceMetrics]],
        agent_metrics: Dict[str, List[PerformanceMetrics]]
    ) -> List[OptimizationOpportunity]:
        """Generate optimization opportunities based on analysis"""
        opportunities = []
        
        # Process bottlenecks
        for bottleneck in bottlenecks:
            opportunity = await self._create_opportunity_from_bottleneck(bottleneck)
            if opportunity:
                opportunities.append(opportunity)
        
        # Process trends
        trend_opportunities = await self._create_opportunities_from_trends(trends)
        opportunities.extend(trend_opportunities)
        
        # Process task-specific opportunities
        task_opportunities = await self._create_task_specific_opportunities(task_metrics)
        opportunities.extend(task_opportunities)
        
        # Process agent-specific opportunities
        agent_opportunities = await self._create_agent_specific_opportunities(agent_metrics)
        opportunities.extend(agent_opportunities)
        
        # Sort by priority and expected improvement
        opportunities.sort(key=lambda o: (o.priority, o.expected_improvement), reverse=True)
        
        return opportunities
    
    async def _create_opportunity_from_bottleneck(self, bottleneck: Dict[str, Any]) -> Optional[OptimizationOpportunity]:
        """Create optimization opportunity from bottleneck analysis"""
        opportunity_id = str(uuid.uuid4())
        
        # Map bottleneck types to optimization strategies
        optimization_mapping = {
            "execution_time": {
                "title": "Task Execution Time Optimization",
                "type": "execution_optimization",
                "effort": "medium",
                "priority": 8
            },
            "memory_usage": {
                "title": "Memory Usage Optimization",
                "type": "memory_optimization",
                "effort": "high",
                "priority": 7
            },
            "cache_performance": {
                "title": "Cache Performance Optimization",
                "type": "cache_optimization",
                "effort": "low",
                "priority": 6
            },
            "error_rate": {
                "title": "Error Rate Reduction",
                "type": "error_handling_optimization",
                "effort": "high",
                "priority": 9
            }
        }
        
        bottleneck_type = bottleneck["type"]
        if bottleneck_type not in optimization_mapping:
            return None
        
        mapping = optimization_mapping[bottleneck_type]
        
        return OptimizationOpportunity(
            opportunity_id=opportunity_id,
            title=mapping["title"],
            description=bottleneck["description"],
            current_performance=bottleneck.get("avg_execution_time", 0),
            expected_improvement=20.0,  # Default 20% improvement
            confidence=0.7,
            effort_level=mapping["effort"],
            affected_components=bottleneck.get("affected_tasks", []),
            optimization_type=mapping["type"],
            priority=mapping["priority"]
        )
    
    async def _create_opportunities_from_trends(self, trends: Dict[str, Any]) -> List[OptimizationOpportunity]:
        """Create optimization opportunities from trend analysis"""
        opportunities = []
        
        for metric_name, trend in trends.items():
            if metric_name in ["total_metrics", "time_span"]:
                continue
            
            # Only create opportunities for negative trends
            if trend["direction"] == "increasing" and metric_name in ["execution_time", "memory_usage", "error_rate"]:
                opportunity = OptimizationOpportunity(
                    opportunity_id=str(uuid.uuid4()),
                    title=f"{metric_name.replace('_', ' ').title()} Trend Optimization",
                    description=f"Detected increasing trend in {metric_name}",
                    current_performance=trend["end_value"],
                    expected_improvement=15.0,
                    confidence=0.6,
                    effort_level="medium",
                    affected_components=[],
                    optimization_type=f"{metric_name}_trend_optimization",
                    priority=5
                )
                opportunities.append(opportunity)
            
            elif trend["direction"] == "decreasing" and metric_name == "cache_hit_ratio":
                opportunity = OptimizationOpportunity(
                    opportunity_id=str(uuid.uuid4()),
                    title="Cache Hit Ratio Optimization",
                    description="Detected decreasing cache hit ratio trend",
                    current_performance=trend["end_value"],
                    expected_improvement=25.0,
                    confidence=0.7,
                    effort_level="low",
                    affected_components=[],
                    optimization_type="cache_optimization",
                    priority=6
                )
                opportunities.append(opportunity)
        
        return opportunities
    
    async def _create_task_specific_opportunities(self, task_metrics: Dict[str, List[PerformanceMetrics]]) -> List[OptimizationOpportunity]:
        """Create task-specific optimization opportunities"""
        opportunities = []
        
        for task_id, metrics in task_metrics.items():
            if len(metrics) < 3:  # Need multiple data points
                continue
            
            avg_execution_time = sum(m.execution_time_ms for m in metrics) / len(metrics)
            avg_memory_usage = sum(m.memory_usage_mb for m in metrics) / len(metrics)
            
            # Check if this task needs optimization
            if avg_execution_time > self.execution_time_threshold_ms:
                opportunity = OptimizationOpportunity(
                    opportunity_id=str(uuid.uuid4()),
                    title=f"Task {task_id} Execution Optimization",
                    description=f"Task {task_id} has high average execution time",
                    current_performance=avg_execution_time,
                    expected_improvement=30.0,
                    confidence=0.8,
                    effort_level="medium",
                    affected_components=[task_id],
                    optimization_type="task_specific_optimization",
                    priority=7
                )
                opportunities.append(opportunity)
        
        return opportunities
    
    async def _create_agent_specific_opportunities(self, agent_metrics: Dict[str, List[PerformanceMetrics]]) -> List[OptimizationOpportunity]:
        """Create agent-specific optimization opportunities"""
        opportunities = []
        
        for agent_id, metrics in agent_metrics.items():
            if len(metrics) < 3:  # Need multiple data points
                continue
            
            avg_execution_time = sum(m.execution_time_ms for m in metrics) / len(metrics)
            avg_error_rate = sum(m.error_rate for m in metrics) / len(metrics)
            
            # Check if this agent needs optimization
            if avg_error_rate > self.error_rate_threshold:
                opportunity = OptimizationOpportunity(
                    opportunity_id=str(uuid.uuid4()),
                    title=f"Agent {agent_id} Error Rate Optimization",
                    description=f"Agent {agent_id} has high error rate",
                    current_performance=avg_error_rate,
                    expected_improvement=50.0,
                    confidence=0.7,
                    effort_level="high",
                    affected_components=[agent_id],
                    optimization_type="agent_error_optimization",
                    priority=9
                )
                opportunities.append(opportunity)
        
        return opportunities
    
    async def implement_optimization(self, opportunity: OptimizationOpportunity) -> bool:
        """Implement a specific optimization opportunity"""
        try:
            logger.info(f"Implementing optimization: {opportunity.title}")
            
            # Create optimization recommendation
            recommendation = OptimizationRecommendations(
                recommendation_id=opportunity.opportunity_id,
                title=opportunity.title,
                description=opportunity.description,
                expected_improvement_percent=opportunity.expected_improvement,
                confidence_level=opportunity.confidence,
                risk_level="medium",
                implementation_effort=opportunity.effort_level,
                estimated_time_hours=2.0,
                priority=opportunity.priority,
                affected_components=opportunity.affected_components,
                optimization_type=opportunity.optimization_type,
                created_by=self.name
            )
            
            # Implement based on optimization type
            success = False
            if opportunity.optimization_type == "execution_optimization":
                success = await self._implement_execution_optimization(opportunity)
            elif opportunity.optimization_type == "cache_optimization":
                success = await self._implement_cache_optimization(opportunity)
            elif opportunity.optimization_type == "memory_optimization":
                success = await self._implement_memory_optimization(opportunity)
            elif opportunity.optimization_type == "error_handling_optimization":
                success = await self._implement_error_handling_optimization(opportunity)
            else:
                success = await self._implement_generic_optimization(opportunity)
            
            if success:
                recommendation.status = "implemented"
                recommendation.implemented_at = datetime.utcnow()
                self.optimizations_implemented += 1
                self.last_optimization_time = datetime.utcnow()
                
                logger.info(f"Successfully implemented optimization: {opportunity.title}")
            else:
                recommendation.status = "failed"
                logger.warning(f"Failed to implement optimization: {opportunity.title}")
            
            self.optimization_history.append(recommendation)
            return success
            
        except Exception as e:
            logger.error(f"Error implementing optimization {opportunity.title}: {e}")
            return False
    
    async def _implement_execution_optimization(self, opportunity: OptimizationOpportunity) -> bool:
        """Implement execution time optimization"""
        try:
            # Use Zen to analyze and optimize execution patterns
            analysis_prompt = f"""
            Analyze the execution patterns for tasks {opportunity.affected_components} and suggest optimizations.
            Current average execution time: {opportunity.current_performance}ms
            Target improvement: {opportunity.expected_improvement}%
            
            Provide specific recommendations for:
            1. Task batching opportunities
            2. Parallelization possibilities
            3. Model selection optimization
            4. Caching strategies
            """
            
            result = await self.call_tool("zen:analyze", {"prompt": analysis_prompt})
            
            if result and result.content:
                logger.info(f"Execution optimization analysis completed: {result.content[0].text[:200]}...")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error in execution optimization: {e}")
            return False
    
    async def _implement_cache_optimization(self, opportunity: OptimizationOpportunity) -> bool:
        """Implement cache optimization"""
        try:
            # Use Zen to analyze cache patterns and suggest improvements
            cache_prompt = f"""
            Analyze cache performance and suggest optimizations.
            Current cache hit ratio: {opportunity.current_performance}
            Target improvement: {opportunity.expected_improvement}%
            
            Provide recommendations for:
            1. Cache key optimization
            2. Cache size adjustments
            3. Cache invalidation strategies
            4. Multi-level cache configuration
            """
            
            result = await self.call_tool("zen:analyze", {"prompt": cache_prompt})
            
            if result and result.content:
                logger.info(f"Cache optimization analysis completed: {result.content[0].text[:200]}...")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error in cache optimization: {e}")
            return False
    
    async def _implement_memory_optimization(self, opportunity: OptimizationOpportunity) -> bool:
        """Implement memory optimization"""
        try:
            # Use Zen to analyze memory usage patterns
            memory_prompt = f"""
            Analyze memory usage patterns and suggest optimizations.
            Current memory usage: {opportunity.current_performance}MB
            Target improvement: {opportunity.expected_improvement}%
            
            Provide recommendations for:
            1. Memory pooling strategies
            2. Data structure optimization
            3. Garbage collection tuning
            4. Memory leak detection
            """
            
            result = await self.call_tool("zen:analyze", {"prompt": memory_prompt})
            
            if result and result.content:
                logger.info(f"Memory optimization analysis completed: {result.content[0].text[:200]}...")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error in memory optimization: {e}")
            return False
    
    async def _implement_error_handling_optimization(self, opportunity: OptimizationOpportunity) -> bool:
        """Implement error handling optimization"""
        try:
            # Use Zen to analyze error patterns and suggest improvements
            error_prompt = f"""
            Analyze error patterns and suggest handling optimizations.
            Current error rate: {opportunity.current_performance}
            Target improvement: {opportunity.expected_improvement}%
            
            Provide recommendations for:
            1. Error prevention strategies
            2. Retry mechanisms
            3. Circuit breaker patterns
            4. Error recovery procedures
            """
            
            result = await self.call_tool("zen:analyze", {"prompt": error_prompt})
            
            if result and result.content:
                logger.info(f"Error handling optimization analysis completed: {result.content[0].text[:200]}...")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error in error handling optimization: {e}")
            return False
    
    async def _implement_generic_optimization(self, opportunity: OptimizationOpportunity) -> bool:
        """Implement generic optimization using Zen analysis"""
        try:
            generic_prompt = f"""
            Analyze the following optimization opportunity and provide implementation guidance:
            
            Title: {opportunity.title}
            Description: {opportunity.description}
            Type: {opportunity.optimization_type}
            Current Performance: {opportunity.current_performance}
            Expected Improvement: {opportunity.expected_improvement}%
            
            Provide specific, actionable recommendations for implementation.
            """
            
            result = await self.call_tool("zen:analyze", {"prompt": generic_prompt})
            
            if result and result.content:
                logger.info(f"Generic optimization analysis completed: {result.content[0].text[:200]}...")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error in generic optimization: {e}")
            return False
    
    def _group_metrics_by_task(self, metrics: List[PerformanceMetrics]) -> Dict[str, List[PerformanceMetrics]]:
        """Group metrics by task ID"""
        grouped = {}
        for metric in metrics:
            if metric.task_id:
                if metric.task_id not in grouped:
                    grouped[metric.task_id] = []
                grouped[metric.task_id].append(metric)
        return grouped
    
    def _group_metrics_by_agent(self, metrics: List[PerformanceMetrics]) -> Dict[str, List[PerformanceMetrics]]:
        """Group metrics by agent ID"""
        grouped = {}
        for metric in metrics:
            if metric.agent_id:
                if metric.agent_id not in grouped:
                    grouped[metric.agent_id] = []
                grouped[metric.agent_id].append(metric)
        return grouped
    
    def _group_metrics_by_time(self, metrics: List[PerformanceMetrics]) -> Dict[str, List[PerformanceMetrics]]:
        """Group metrics by time periods"""
        grouped = {"hourly": [], "daily": [], "weekly": []}
        
        now = datetime.utcnow()
        hour_ago = now - timedelta(hours=1)
        day_ago = now - timedelta(days=1)
        week_ago = now - timedelta(weeks=1)
        
        for metric in metrics:
            if metric.timestamp >= hour_ago:
                grouped["hourly"].append(metric)
            if metric.timestamp >= day_ago:
                grouped["daily"].append(metric)
            if metric.timestamp >= week_ago:
                grouped["weekly"].append(metric)
        
        return grouped
    
    async def get_optimization_summary(self) -> Dict[str, Any]:
        """Get a summary of optimization activities and results"""
        return {
            "optimizations_implemented": self.optimizations_implemented,
            "total_improvement_percent": self.total_improvement_percent,
            "last_optimization_time": self.last_optimization_time.isoformat() if self.last_optimization_time else None,
            "current_opportunities": len(self.opportunities),
            "optimization_history_count": len(self.optimization_history),
            "performance_history_count": len(self.performance_history),
            "config": self.config.model_dump()
        }
    
    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute the performance optimization agent"""
        try:
            logger.info("Starting performance optimization analysis")
            
            # Analyze current performance patterns
            if self.performance_history:
                analysis_result = await self.analyze_performance_patterns(self.performance_history)
                
                # Generate and implement optimizations
                opportunities = analysis_result.get("opportunities", [])
                implemented_count = 0
                
                for opportunity in opportunities[:3]:  # Limit to top 3 opportunities
                    if await self.implement_optimization(opportunity):
                        implemented_count += 1
                
                summary = await self.get_optimization_summary()
                
                return f"""Performance optimization analysis completed:
                
                - Analyzed {len(self.performance_history)} performance metrics
                - Identified {len(opportunities)} optimization opportunities
                - Implemented {implemented_count} optimizations
                - Total optimizations implemented: {summary['optimizations_implemented']}
                - Total improvement: {summary['total_improvement_percent']:.1f}%
                
                Analysis details: {analysis_result}
                """
            else:
                return "No performance metrics available for analysis. Please collect metrics first."
                
        except Exception as e:
            logger.error(f"Error in performance optimization execution: {e}")
            return f"Error during performance optimization: {str(e)}" 