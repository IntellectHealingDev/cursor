"""
Cache Performance Monitor for Phase 8.3.

This monitor tracks cache hit/miss ratios, monitors cache performance metrics,
identifies cache optimization opportunities, and provides cache analytics.
"""

from typing import Dict, List, Optional, Any
from loguru import logger

from ...models.performance import CacheMetrics


class CachePerformanceMonitor:
    """
    Cache Performance Monitor for tracking and optimizing cache performance.
    
    This monitor provides comprehensive cache performance tracking and analytics,
    including hit/miss ratios, optimization opportunities, and performance insights.
    """
    
    def __init__(self):
        self.cache_stats: Dict[str, Dict[str, Any]] = {}
        self.performance_history: List[CacheMetrics] = []
        
    async def record_cache_access(self, cache_type: str, cache_level: str, 
                                hit: bool, access_time_ms: float) -> None:
        """Record a cache access"""
        if cache_type not in self.cache_stats:
            self.cache_stats[cache_type] = {
                "hits": 0,
                "misses": 0,
                "total_access_time": 0.0,
                "access_count": 0
            }
        
        stats = self.cache_stats[cache_type]
        stats["access_count"] += 1
        stats["total_access_time"] += access_time_ms
        
        if hit:
            stats["hits"] += 1
        else:
            stats["misses"] += 1
        
        logger.debug(f"Cache access recorded: {cache_type} {cache_level} {'hit' if hit else 'miss'}")
    
    async def get_cache_metrics(self, cache_type: str) -> CacheMetrics:
        """Get cache metrics for a specific cache type"""
        stats = self.cache_stats.get(cache_type, {})
        total_requests = stats.get("hits", 0) + stats.get("misses", 0)
        hit_ratio = stats.get("hits", 0) / total_requests if total_requests > 0 else 0.0
        
        return CacheMetrics(
            l1_hit_ratio=hit_ratio,
            l2_hit_ratio=hit_ratio,
            l3_hit_ratio=hit_ratio,
            overall_hit_ratio=hit_ratio,
            total_requests=total_requests,
            total_hits=stats.get("hits", 0),
            total_misses=stats.get("misses", 0),
            avg_access_time_ms=stats.get("total_access_time", 0) / total_requests if total_requests > 0 else 0.0,
            cache_type=cache_type
        )
    
    async def identify_optimization_opportunities(self) -> List[Dict[str, Any]]:
        """Identify cache optimization opportunities"""
        opportunities = []
        
        for cache_type, stats in self.cache_stats.items():
            total_requests = stats.get("hits", 0) + stats.get("misses", 0)
            hit_ratio = stats.get("hits", 0) / total_requests if total_requests > 0 else 0.0
            
            if hit_ratio < 0.7:
                opportunities.append({
                    "cache_type": cache_type,
                    "issue": "low_hit_ratio",
                    "current_ratio": hit_ratio,
                    "recommendation": "Optimize cache keys or increase cache size"
                })
        
        return opportunities
    
    async def get_performance_summary(self) -> Dict[str, Any]:
        """Get a summary of cache performance"""
        total_opportunities = len(await self.identify_optimization_opportunities())
        
        return {
            "cache_types_monitored": len(self.cache_stats),
            "total_cache_accesses": sum(stats.get("access_count", 0) for stats in self.cache_stats.values()),
            "optimization_opportunities": total_opportunities,
            "performance_history_count": len(self.performance_history)
        } 