"""
Agent Profiler for Phase 8.3.

This profiler profiles agent execution performance, identifies performance bottlenecks,
generates optimization recommendations, and tracks performance improvements.
"""

import time
from datetime import datetime
from typing import Dict, List, Optional, Any
from loguru import logger

from ..models.performance import PerformanceMetrics


class AgentProfiler:
    """
    Agent Profiler for analyzing agent execution performance.
    
    This profiler provides comprehensive profiling capabilities for agents,
    including performance analysis, bottleneck identification, and optimization tracking.
    """
    
    def __init__(self):
        self.profiling_data: Dict[str, List[PerformanceMetrics]] = {}
        self.bottlenecks: List[Dict[str, Any]] = []
        self.optimization_history: List[Dict[str, Any]] = []
        
    async def profile_agent(self, agent_id: str, execution_time: float, 
                          memory_usage: float, cpu_usage: float) -> Dict[str, Any]:
        """Profile an agent's execution"""
        metrics = PerformanceMetrics(
            execution_time_ms=execution_time * 1000,
            memory_usage_mb=memory_usage,
            cpu_usage_percent=cpu_usage,
            agent_id=agent_id
        )
        
        if agent_id not in self.profiling_data:
            self.profiling_data[agent_id] = []
        
        self.profiling_data[agent_id].append(metrics)
        
        # Analyze for bottlenecks
        bottlenecks = await self._identify_bottlenecks(agent_id, metrics)
        
        return {
            "agent_id": agent_id,
            "metrics": metrics.model_dump(),
            "bottlenecks": bottlenecks
        }
    
    async def _identify_bottlenecks(self, agent_id: str, metrics: PerformanceMetrics) -> List[Dict[str, Any]]:
        """Identify performance bottlenecks for an agent"""
        bottlenecks = []
        
        if metrics.execution_time_ms > 5000:
            bottlenecks.append({
                "type": "execution_time",
                "severity": "high",
                "description": f"Agent {agent_id} has high execution time: {metrics.execution_time_ms}ms"
            })
        
        if metrics.memory_usage_mb > 1024:
            bottlenecks.append({
                "type": "memory_usage",
                "severity": "medium",
                "description": f"Agent {agent_id} has high memory usage: {metrics.memory_usage_mb}MB"
            })
        
        return bottlenecks
    
    async def get_profiling_summary(self) -> Dict[str, Any]:
        """Get a summary of profiling data"""
        total_agents = len(self.profiling_data)
        total_profiles = sum(len(profiles) for profiles in self.profiling_data.values())
        
        return {
            "total_agents_profiled": total_agents,
            "total_profiles": total_profiles,
            "bottlenecks_found": len(self.bottlenecks),
            "optimizations_tracked": len(self.optimization_history)
        } 