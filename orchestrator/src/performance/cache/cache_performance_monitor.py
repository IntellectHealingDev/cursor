"""
Cache Performance Monitor for Phase 9.4.

This module provides comprehensive monitoring and optimization for the multi-level cache system,
including Redis-based L3 cache performance tracking, access time monitoring, and cache optimization.
"""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from loguru import logger

from ..models.performance import CacheMetrics, PerformanceAlert, PerformanceConfig
from .multi_level_cache_manager import MultiLevelCacheManager, CacheLevel


@dataclass
class CachePerformanceSnapshot:
    """Snapshot of cache performance at a specific time"""
    timestamp: datetime
    metrics: CacheMetrics
    l3_size_info: Dict[str, Any]
    optimization_recommendations: List[str]
    alerts: List[PerformanceAlert]


class CachePerformanceMonitor:
    """
    Comprehensive cache performance monitoring and optimization system.
    
    This monitor tracks cache performance across all levels (L1, L2, L3),
    provides real-time metrics, generates alerts, and suggests optimizations.
    """
    
    def __init__(self, cache_manager: MultiLevelCacheManager, config: PerformanceConfig):
        self.cache_manager = cache_manager
        self.config = config
        
        # Performance tracking
        self.performance_history: List[CachePerformanceSnapshot] = []
        self.max_history_size = 1000
        
        # Alert tracking
        self.active_alerts: List[PerformanceAlert] = []
        self.alert_history: List[PerformanceAlert] = []
        
        # Optimization tracking
        self.optimization_history: List[Dict[str, Any]] = []
        self.last_optimization_time: Optional[datetime] = None
        
        # Monitoring state
        self.is_monitoring = False
        self.monitoring_task: Optional[asyncio.Task] = None
        
        # Performance thresholds
        self.thresholds = {
            "low_hit_ratio": 0.5,
            "high_latency_ms": 100.0,
            "high_memory_usage_percent": 80.0,
            "high_error_rate": 0.05,
            "low_l3_hit_ratio": 0.3
        }
    
    async def start_monitoring(self, interval_seconds: int = 30) -> None:
        """Start continuous cache performance monitoring"""
        if self.is_monitoring:
            logger.warning("Cache performance monitoring is already running")
            return
        
        self.is_monitoring = True
        self.monitoring_task = asyncio.create_task(
            self._monitoring_loop(interval_seconds)
        )
        logger.info(f"Started cache performance monitoring with {interval_seconds}s interval")
    
    async def stop_monitoring(self) -> None:
        """Stop continuous cache performance monitoring"""
        if not self.is_monitoring:
            return
        
        self.is_monitoring = False
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        logger.info("Stopped cache performance monitoring")
    
    async def _monitoring_loop(self, interval_seconds: int) -> None:
        """Main monitoring loop"""
        while self.is_monitoring:
            try:
                await self._collect_performance_snapshot()
                await asyncio.sleep(interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cache monitoring loop: {e}")
                await asyncio.sleep(interval_seconds)
    
    async def _collect_performance_snapshot(self) -> None:
        """Collect a performance snapshot and analyze it"""
        try:
            # Get detailed cache statistics
            detailed_stats = await self.cache_manager.get_detailed_stats()
            metrics = self.cache_manager.get_cache_metrics()
            l3_size_info = detailed_stats.get("l3_size_info", {})
            
            # Generate optimization recommendations
            recommendations = await self._generate_optimization_recommendations(metrics, l3_size_info)
            
            # Check for alerts
            alerts = await self._check_for_alerts(metrics, l3_size_info)
            
            # Create snapshot
            snapshot = CachePerformanceSnapshot(
                timestamp=datetime.utcnow(),
                metrics=metrics,
                l3_size_info=l3_size_info,
                optimization_recommendations=recommendations,
                alerts=alerts
            )
            
            # Store snapshot
            self.performance_history.append(snapshot)
            if len(self.performance_history) > self.max_history_size:
                self.performance_history.pop(0)
            
            # Update active alerts
            self._update_active_alerts(alerts)
            
            # Log significant events
            await self._log_significant_events(snapshot)
            
        except Exception as e:
            logger.error(f"Error collecting performance snapshot: {e}")
    
    async def _generate_optimization_recommendations(
        self, 
        metrics: CacheMetrics, 
        l3_size_info: Dict[str, Any]
    ) -> List[str]:
        """Generate optimization recommendations based on current performance"""
        recommendations = []
        
        # L1 cache recommendations
        if metrics.l1_hit_ratio < self.thresholds["low_hit_ratio"]:
            recommendations.append(
                f"L1 cache hit ratio ({metrics.l1_hit_ratio:.2%}) is below threshold. "
                "Consider increasing L1 cache size or adjusting promotion thresholds."
            )
        
        if metrics.l1_usage_percent > self.thresholds["high_memory_usage_percent"]:
            recommendations.append(
                f"L1 cache usage ({metrics.l1_usage_percent:.1f}%) is high. "
                "Consider increasing L1 cache size or adjusting eviction policy."
            )
        
        # L2 cache recommendations
        if metrics.l2_hit_ratio < self.thresholds["low_hit_ratio"]:
            recommendations.append(
                f"L2 cache hit ratio ({metrics.l2_hit_ratio:.2%}) is below threshold. "
                "Consider increasing L2 cache size or optimizing data placement."
            )
        
        if metrics.l2_usage_percent > self.thresholds["high_memory_usage_percent"]:
            recommendations.append(
                f"L2 cache usage ({metrics.l2_usage_percent:.1f}%) is high. "
                "Consider increasing L2 cache size or cleaning up old entries."
            )
        
        # L3 cache recommendations
        if metrics.l3_hit_ratio < self.thresholds["low_l3_hit_ratio"]:
            recommendations.append(
                f"L3 cache hit ratio ({metrics.l3_hit_ratio:.2%}) is very low. "
                "Consider adjusting TTL values or optimizing cache keys."
            )
        
        # Check L3 memory usage
        if l3_size_info and "memory_usage_percent" in l3_size_info:
            l3_usage = l3_size_info["memory_usage_percent"]
            if l3_usage > self.thresholds["high_memory_usage_percent"]:
                recommendations.append(
                    f"L3 cache memory usage ({l3_usage:.1f}%) is high. "
                    "Consider increasing Redis memory limit or optimizing data size."
                )
        
        # Overall performance recommendations
        if metrics.avg_access_time_ms > self.thresholds["high_latency_ms"]:
            recommendations.append(
                f"Average cache access time ({metrics.avg_access_time_ms:.2f}ms) is high. "
                "Consider optimizing cache placement or network configuration."
            )
        
        if metrics.overall_hit_ratio < self.thresholds["low_hit_ratio"]:
            recommendations.append(
                f"Overall cache hit ratio ({metrics.overall_hit_ratio:.2%}) is below threshold. "
                "Consider reviewing cache strategy and data access patterns."
            )
        
        return recommendations
    
    async def _check_for_alerts(
        self, 
        metrics: CacheMetrics, 
        l3_size_info: Dict[str, Any]
    ) -> List[PerformanceAlert]:
        """Check for performance alerts based on current metrics"""
        alerts = []
        
        # Critical alerts
        if metrics.overall_hit_ratio < 0.2:
            alerts.append(PerformanceAlert(
                alert_id=f"cache_critical_hit_ratio_{int(time.time())}",
                title="Critical: Very Low Cache Hit Ratio",
                message=f"Overall cache hit ratio is critically low: {metrics.overall_hit_ratio:.2%}",
                severity="critical",
                alert_type="cache_performance",
                metric_name="overall_hit_ratio",
                current_value=metrics.overall_hit_ratio,
                threshold_value=self.thresholds["low_hit_ratio"],
                affected_components=["cache_system"],
                recommendations=["Review cache strategy", "Check data access patterns", "Consider cache warming"]
            ))
        
        # High latency alerts
        if metrics.avg_access_time_ms > 500:
            alerts.append(PerformanceAlert(
                alert_id=f"cache_high_latency_{int(time.time())}",
                title="High Cache Access Latency",
                message=f"Average cache access time is very high: {metrics.avg_access_time_ms:.2f}ms",
                severity="high",
                alert_type="cache_performance",
                metric_name="avg_access_time_ms",
                current_value=metrics.avg_access_time_ms,
                threshold_value=self.thresholds["high_latency_ms"],
                affected_components=["cache_system"],
                recommendations=["Check network connectivity", "Optimize cache placement", "Review cache size"]
            ))
        
        # L3 cache alerts
        if l3_size_info and "memory_usage_percent" in l3_size_info:
            l3_usage = l3_size_info["memory_usage_percent"]
            if l3_usage > 90:
                alerts.append(PerformanceAlert(
                    alert_id=f"cache_l3_memory_critical_{int(time.time())}",
                    title="Critical: L3 Cache Memory Usage",
                    message=f"L3 cache memory usage is critical: {l3_usage:.1f}%",
                    severity="critical",
                    alert_type="cache_performance",
                    metric_name="l3_memory_usage_percent",
                    current_value=l3_usage,
                    threshold_value=90.0,
                    affected_components=["redis_cache"],
                    recommendations=["Increase Redis memory limit", "Clear old cache entries", "Optimize data size"]
                ))
        
        # High eviction rate alerts
        if metrics.eviction_count > 1000:  # Threshold for high eviction rate
            alerts.append(PerformanceAlert(
                alert_id=f"cache_high_evictions_{int(time.time())}",
                title="High Cache Eviction Rate",
                message=f"Cache eviction count is high: {metrics.eviction_count}",
                severity="medium",
                alert_type="cache_performance",
                metric_name="eviction_count",
                current_value=metrics.eviction_count,
                threshold_value=1000,
                affected_components=["cache_system"],
                recommendations=["Increase cache size", "Review cache TTL", "Optimize data placement"]
            ))
        
        return alerts
    
    def _update_active_alerts(self, new_alerts: List[PerformanceAlert]) -> None:
        """Update the list of active alerts"""
        # Add new alerts
        for alert in new_alerts:
            if not any(a.alert_id == alert.alert_id for a in self.active_alerts):
                self.active_alerts.append(alert)
                self.alert_history.append(alert)
        
        # Remove resolved alerts (alerts that are no longer in new_alerts)
        resolved_alerts = []
        for alert in self.active_alerts[:]:
            if not any(a.alert_id == alert.alert_id for a in new_alerts):
                alert.status = "resolved"
                alert.resolved_at = datetime.utcnow()
                resolved_alerts.append(alert)
                self.active_alerts.remove(alert)
        
        # Log alert changes
        if new_alerts:
            logger.info(f"Generated {len(new_alerts)} new cache performance alerts")
        if resolved_alerts:
            logger.info(f"Resolved {len(resolved_alerts)} cache performance alerts")
    
    async def _log_significant_events(self, snapshot: CachePerformanceSnapshot) -> None:
        """Log significant performance events"""
        # Log critical performance issues
        if snapshot.metrics.overall_hit_ratio < 0.3:
            logger.warning(f"Low cache hit ratio detected: {snapshot.metrics.overall_hit_ratio:.2%}")
        
        if snapshot.metrics.avg_access_time_ms > 200:
            logger.warning(f"High cache latency detected: {snapshot.metrics.avg_access_time_ms:.2f}ms")
        
        # Log L3 cache issues
        if snapshot.l3_size_info and "memory_usage_percent" in snapshot.l3_size_info:
            l3_usage = snapshot.l3_size_info["memory_usage_percent"]
            if l3_usage > 80:
                logger.warning(f"High L3 cache memory usage: {l3_usage:.1f}%")
    
    async def get_performance_summary(self) -> Dict[str, Any]:
        """Get a comprehensive performance summary"""
        if not self.performance_history:
            return {"error": "No performance data available"}
        
        latest_snapshot = self.performance_history[-1]
        
        # Calculate trends
        if len(self.performance_history) >= 2:
            previous_snapshot = self.performance_history[-2]
            hit_ratio_trend = latest_snapshot.metrics.overall_hit_ratio - previous_snapshot.metrics.overall_hit_ratio
            latency_trend = latest_snapshot.metrics.avg_access_time_ms - previous_snapshot.metrics.avg_access_time_ms
        else:
            hit_ratio_trend = 0.0
            latency_trend = 0.0
        
        return {
            "current_metrics": latest_snapshot.metrics.model_dump(),
            "l3_size_info": latest_snapshot.l3_size_info,
            "active_alerts_count": len(self.active_alerts),
            "optimization_recommendations": latest_snapshot.optimization_recommendations,
            "trends": {
                "hit_ratio_change": hit_ratio_trend,
                "latency_change": latency_trend
            },
            "monitoring_status": {
                "is_active": self.is_monitoring,
                "snapshots_collected": len(self.performance_history),
                "last_optimization": self.last_optimization_time.isoformat() if self.last_optimization_time else None
            }
        }
    
    async def optimize_cache(self) -> Dict[str, Any]:
        """Perform cache optimization based on current performance"""
        try:
            # Run cache manager optimization
            optimization_results = await self.cache_manager.optimize_cache()
            
            # Apply additional optimizations based on monitoring data
            if self.performance_history:
                latest_snapshot = self.performance_history[-1]
                
                # Adjust thresholds based on performance
                if latest_snapshot.metrics.overall_hit_ratio < 0.4:
                    # Lower thresholds for better performance
                    self.thresholds["low_hit_ratio"] = max(0.3, self.thresholds["low_hit_ratio"] - 0.05)
                    optimization_results["threshold_adjustment"] = f"Lowered hit ratio threshold to {self.thresholds['low_hit_ratio']}"
                
                if latest_snapshot.metrics.avg_access_time_ms > 150:
                    # Lower latency threshold
                    self.thresholds["high_latency_ms"] = max(50, self.thresholds["high_latency_ms"] - 10)
                    optimization_results["threshold_adjustment"] = f"Lowered latency threshold to {self.thresholds['high_latency_ms']}ms"
            
            # Record optimization
            self.last_optimization_time = datetime.utcnow()
            self.optimization_history.append({
                "timestamp": self.last_optimization_time.isoformat(),
                "results": optimization_results
            })
            
            logger.info(f"Cache optimization completed: {optimization_results}")
            return optimization_results
            
        except Exception as e:
            logger.error(f"Error during cache optimization: {e}")
            return {"error": str(e)}
    
    async def get_cache_health_score(self) -> float:
        """Calculate overall cache health score (0.0-1.0)"""
        if not self.performance_history:
            return 0.0
        
        latest_snapshot = self.performance_history[-1]
        metrics = latest_snapshot.metrics
        
        # Calculate individual scores
        hit_ratio_score = min(1.0, metrics.overall_hit_ratio / 0.8)  # Target 80% hit ratio
        latency_score = max(0.0, 1.0 - (metrics.avg_access_time_ms / 1000))  # Target <1s latency
        error_score = 1.0  # No error tracking in current metrics
        
        # L3 cache score
        l3_score = 1.0
        if latest_snapshot.l3_size_info and "memory_usage_percent" in latest_snapshot.l3_size_info:
            l3_usage = latest_snapshot.l3_size_info["memory_usage_percent"]
            l3_score = max(0.0, 1.0 - (l3_usage / 100))
        
        # Weighted average
        health_score = (
            hit_ratio_score * 0.4 +
            latency_score * 0.3 +
            error_score * 0.1 +
            l3_score * 0.2
        )
        
        return max(0.0, min(1.0, health_score))
    
    async def clear_cache(self, level: Optional[CacheLevel] = None) -> bool:
        """Clear cache entries and record the action"""
        try:
            await self.cache_manager.clear(level)
            
            # Record the action
            logger.info(f"Cache cleared: {level.value if level else 'all levels'}")
            
            # Add to optimization history
            self.optimization_history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "action": "cache_clear",
                "level": level.value if level else "all"
            })
            
            return True
            
        except Exception as e:
            logger.error(f"Error clearing cache: {e}")
            return False
    
    async def invalidate_pattern(self, pattern: str, level: Optional[CacheLevel] = None) -> int:
        """Invalidate cache entries matching a pattern"""
        try:
            invalidated_count = await self.cache_manager.invalidate_pattern(pattern, level)
            
            logger.info(f"Invalidated {invalidated_count} cache entries matching pattern: {pattern}")
            
            # Add to optimization history
            self.optimization_history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "action": "pattern_invalidation",
                "pattern": pattern,
                "level": level.value if level else "all",
                "invalidated_count": invalidated_count
            })
            
            return invalidated_count
            
        except Exception as e:
            logger.error(f"Error invalidating cache pattern: {e}")
            return 0 