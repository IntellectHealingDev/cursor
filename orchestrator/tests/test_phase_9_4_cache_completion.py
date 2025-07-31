#!/usr/bin/env python3
"""
Tests for Phase 9.4 Cache Completion

This module provides comprehensive tests for the Phase 9.4 cache completion features:
- Redis-based distributed caching (L3)
- Cache performance tracking and monitoring
- Cache optimization and health scoring
- Access time and invalidation tracking
- L3 cache size and usage monitoring

Prerequisites:
1. Redis server running (via docker-compose.observability.yml)
2. Required dependencies installed (redis, aioredis)

Usage:
    pytest tests/test_phase_9_4_cache_completion.py -v
"""

import pytest
import asyncio
import time
import json
import tempfile
import shutil
from datetime import datetime, timedelta
from typing import Dict, Any, List
import sys
import os

# Add the src directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from models.performance import PerformanceConfig, CacheLevel
from performance.cache.multi_level_cache_manager import (
    MultiLevelCacheManager, 
    L1MemoryCache, 
    L2DiskCache, 
    L3DistributedCache,
    CacheEntry
)
from performance.cache.cache_performance_monitor import CachePerformanceMonitor


class TestPhase94CacheCompletion:
    """Test suite for Phase 9.4 cache completion features"""
    
    @pytest.fixture
    def temp_cache_dir(self):
        """Create a temporary directory for L2 cache testing"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def performance_config(self):
        """Create a performance configuration for testing"""
        return PerformanceConfig(
            l1_cache_size_mb=128,
            l2_cache_size_mb=512,
            cache_ttl_seconds=900,
            optimization_enabled=True,
            monitoring_enabled=True
        )
    
    @pytest.fixture
    def cache_manager(self, performance_config):
        """Create a cache manager for testing"""
        return MultiLevelCacheManager(
            config=performance_config,
            redis_url="redis://localhost:6379"
        )
    
    @pytest.fixture
    def performance_monitor(self, cache_manager, performance_config):
        """Create a performance monitor for testing"""
        return CachePerformanceMonitor(
            cache_manager=cache_manager,
            config=performance_config
        )
    
    @pytest.fixture
    async def l3_cache(self):
        """Create an L3 cache instance for testing"""
        cache = L3DistributedCache("redis://localhost:6379")
        yield cache
        await cache.close()
    
    # Test L1 Memory Cache
    def test_l1_memory_cache_basic_operations(self):
        """Test basic L1 memory cache operations"""
        cache = L1MemoryCache(max_size_mb=64)
        
        # Test set and get
        assert cache.set("test_key", "test_value")
        assert cache.get("test_key") == "test_value"
        
        # Test miss
        assert cache.get("nonexistent_key") is None
        
        # Test stats
        stats = cache.get_stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["sets"] == 1
        assert stats["hit_ratio"] == 0.5
    
    def test_l1_memory_cache_eviction(self):
        """Test L1 memory cache LRU eviction"""
        cache = L1MemoryCache(max_size_mb=1)  # Small cache to trigger eviction
        
        # Fill cache with large data
        large_data = "x" * (512 * 1024)  # 512KB per entry
        
        # Add entries until eviction occurs
        for i in range(5):
            cache.set(f"key_{i}", large_data)
        
        # Check that some entries were evicted
        stats = cache.get_stats()
        assert stats["evictions"] > 0
    
    def test_l1_memory_cache_expiration(self):
        """Test L1 memory cache expiration"""
        cache = L1MemoryCache()
        
        # Set entry with short TTL
        cache.set("expire_key", "expire_value", ttl_seconds=1)
        
        # Should be available immediately
        assert cache.get("expire_key") == "expire_value"
        
        # Wait for expiration
        time.sleep(2)
        
        # Should be expired
        assert cache.get("expire_key") is None
    
    # Test L2 Disk Cache
    def test_l2_disk_cache_basic_operations(self, temp_cache_dir):
        """Test basic L2 disk cache operations"""
        cache = L2DiskCache(cache_dir=temp_cache_dir, max_size_mb=64)
        
        # Test set and get
        test_data = {"key": "value", "number": 42, "list": [1, 2, 3]}
        assert cache.set("test_key", test_data)
        assert cache.get("test_key") == test_data
        
        # Test miss
        assert cache.get("nonexistent_key") is None
        
        # Test stats
        stats = cache.get_stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["sets"] == 1
    
    def test_l2_disk_cache_persistence(self, temp_cache_dir):
        """Test L2 disk cache persistence across instances"""
        # Create first cache instance
        cache1 = L2DiskCache(cache_dir=temp_cache_dir)
        cache1.set("persistent_key", "persistent_value")
        
        # Create second cache instance (should see same data)
        cache2 = L2DiskCache(cache_dir=temp_cache_dir)
        assert cache2.get("persistent_key") == "persistent_value"
    
    def test_l2_disk_cache_eviction(self, temp_cache_dir):
        """Test L2 disk cache eviction"""
        cache = L2DiskCache(cache_dir=temp_cache_dir, max_size_mb=1)
        
        # Add large data to trigger eviction
        large_data = "x" * (256 * 1024)  # 256KB per entry
        
        for i in range(10):
            cache.set(f"large_key_{i}", large_data)
        
        # Check that evictions occurred
        stats = cache.get_stats()
        assert stats["evictions"] > 0
    
    # Test L3 Distributed Cache
    @pytest.mark.asyncio
    async def test_l3_distributed_cache_basic_operations(self, l3_cache):
        """Test basic L3 distributed cache operations"""
        if not l3_cache.enabled:
            pytest.skip("L3 cache not enabled (Redis not available)")
        
        # Test set and get
        test_data = {"l3_key": "l3_value", "timestamp": datetime.utcnow().isoformat()}
        assert await l3_cache.set("test_l3_key", test_data)
        
        retrieved = await l3_cache.get("test_l3_key")
        assert retrieved == test_data
        
        # Test miss
        assert await l3_cache.get("nonexistent_l3_key") is None
        
        # Test stats
        stats = l3_cache.get_stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["sets"] == 1
    
    @pytest.mark.asyncio
    async def test_l3_distributed_cache_ttl(self, l3_cache):
        """Test L3 distributed cache TTL functionality"""
        if not l3_cache.enabled:
            pytest.skip("L3 cache not enabled (Redis not available)")
        
        # Set with short TTL
        await l3_cache.set("ttl_test_key", "ttl_test_value", ttl_seconds=2)
        
        # Should be available immediately
        assert await l3_cache.get("ttl_test_key") == "ttl_test_value"
        
        # Wait for expiration
        await asyncio.sleep(3)
        
        # Should be expired
        assert await l3_cache.get("ttl_test_key") is None
    
    @pytest.mark.asyncio
    async def test_l3_distributed_cache_pattern_invalidation(self, l3_cache):
        """Test L3 distributed cache pattern invalidation"""
        if not l3_cache.enabled:
            pytest.skip("L3 cache not enabled (Redis not available)")
        
        # Set multiple keys
        await l3_cache.set("pattern_test_1", "data1")
        await l3_cache.set("pattern_test_2", "data2")
        await l3_cache.set("other_key", "data3")
        
        # Invalidate pattern
        invalidated = await l3_cache.invalidate_pattern("pattern_test_*")
        assert invalidated == 2
        
        # Verify invalidation
        assert await l3_cache.get("pattern_test_1") is None
        assert await l3_cache.get("pattern_test_2") is None
        assert await l3_cache.get("other_key") == "data3"
    
    @pytest.mark.asyncio
    async def test_l3_distributed_cache_size_info(self, l3_cache):
        """Test L3 distributed cache size information"""
        if not l3_cache.enabled:
            pytest.skip("L3 cache not enabled (Redis not available)")
        
        # Get size info
        size_info = await l3_cache.get_size_info()
        
        # Check required fields
        assert "total_keys" in size_info
        assert "memory_usage_bytes" in size_info
        assert "memory_usage_mb" in size_info
        assert "max_memory_bytes" in size_info
        assert "max_memory_mb" in size_info
        assert "memory_usage_percent" in size_info
        
        # Values should be non-negative
        assert size_info["total_keys"] >= 0
        assert size_info["memory_usage_bytes"] >= 0
        assert size_info["memory_usage_mb"] >= 0
    
    @pytest.mark.asyncio
    async def test_l3_distributed_cache_clear(self, l3_cache):
        """Test L3 distributed cache clear functionality"""
        if not l3_cache.enabled:
            pytest.skip("L3 cache not enabled (Redis not available)")
        
        # Set some data
        await l3_cache.set("clear_test_1", "data1")
        await l3_cache.set("clear_test_2", "data2")
        
        # Verify data exists
        assert await l3_cache.get("clear_test_1") == "data1"
        assert await l3_cache.get("clear_test_2") == "data2"
        
        # Clear cache
        assert await l3_cache.clear()
        
        # Verify data is gone
        assert await l3_cache.get("clear_test_1") is None
        assert await l3_cache.get("clear_test_2") is None
    
    # Test Multi-Level Cache Manager
    @pytest.mark.asyncio
    async def test_multi_level_cache_basic_operations(self, cache_manager):
        """Test basic multi-level cache operations"""
        # Test set and get
        test_data = {"multi_level": "test", "data": [1, 2, 3, 4, 5]}
        success = await cache_manager.set("multi_test_key", test_data)
        assert success
        
        retrieved = await cache_manager.get("multi_test_key")
        assert retrieved == test_data
        
        # Test miss
        assert await cache_manager.get("nonexistent_multi_key") is None
    
    @pytest.mark.asyncio
    async def test_multi_level_cache_promotion(self, cache_manager):
        """Test cache promotion between levels"""
        # Set data in L2 (by using large data)
        large_data = {"large": "data", "items": list(range(1000))}
        await cache_manager.set("promotion_test", large_data)
        
        # Access multiple times to trigger promotion
        for _ in range(5):
            await cache_manager.get("promotion_test")
        
        # Check promotion occurred
        stats = cache_manager.stats
        assert stats["promotions"] > 0
    
    @pytest.mark.asyncio
    async def test_multi_level_cache_clear(self, cache_manager):
        """Test multi-level cache clearing"""
        # Set data in different levels
        await cache_manager.set("clear_test_l1", "small_data")
        await cache_manager.set("clear_test_l2", {"large": "data" * 1000})
        
        # Clear specific level
        await cache_manager.clear(CacheLevel.L1_MEMORY)
        
        # L1 should be cleared, L2 should still have data
        assert await cache_manager.get("clear_test_l1") is None
        assert await cache_manager.get("clear_test_l2") is not None
        
        # Clear all levels
        await cache_manager.clear()
        assert await cache_manager.get("clear_test_l2") is None
    
    @pytest.mark.asyncio
    async def test_multi_level_cache_pattern_invalidation(self, cache_manager):
        """Test multi-level cache pattern invalidation"""
        # Set data with patterns
        await cache_manager.set("pattern_multi_1", "data1")
        await cache_manager.set("pattern_multi_2", "data2")
        await cache_manager.set("other_multi_key", "data3")
        
        # Invalidate pattern
        invalidated = await cache_manager.invalidate_pattern("pattern_multi_*")
        assert invalidated >= 0  # May be 0 if L3 is disabled
        
        # Verify invalidation (L3 level)
        if cache_manager.l3_cache.enabled:
            assert await cache_manager.l3_cache.get("pattern_multi_1") is None
            assert await cache_manager.l3_cache.get("pattern_multi_2") is None
            assert await cache_manager.l3_cache.get("other_multi_key") == "data3"
    
    @pytest.mark.asyncio
    async def test_multi_level_cache_metrics(self, cache_manager):
        """Test multi-level cache metrics collection"""
        # Generate some cache activity
        for i in range(10):
            await cache_manager.set(f"metrics_test_{i}", f"data_{i}")
            await cache_manager.get(f"metrics_test_{i}")
        
        # Get metrics
        metrics = cache_manager.get_cache_metrics()
        
        # Check required fields
        assert hasattr(metrics, 'l1_hit_ratio')
        assert hasattr(metrics, 'l2_hit_ratio')
        assert hasattr(metrics, 'l3_hit_ratio')
        assert hasattr(metrics, 'overall_hit_ratio')
        assert hasattr(metrics, 'total_requests')
        assert hasattr(metrics, 'total_hits')
        assert hasattr(metrics, 'total_misses')
        assert hasattr(metrics, 'avg_access_time_ms')
        assert hasattr(metrics, 'eviction_count')
        assert hasattr(metrics, 'invalidation_count')
    
    @pytest.mark.asyncio
    async def test_multi_level_cache_detailed_stats(self, cache_manager):
        """Test multi-level cache detailed statistics"""
        # Generate some activity
        await cache_manager.set("detailed_test", "test_data")
        await cache_manager.get("detailed_test")
        
        # Get detailed stats
        detailed_stats = await cache_manager.get_detailed_stats()
        
        # Check structure
        assert "metrics" in detailed_stats
        assert "l1_stats" in detailed_stats
        assert "l2_stats" in detailed_stats
        assert "l3_stats" in detailed_stats
        assert "l3_size_info" in detailed_stats
        assert "manager_stats" in detailed_stats
        assert "config" in detailed_stats
    
    @pytest.mark.asyncio
    async def test_multi_level_cache_optimization(self, cache_manager):
        """Test multi-level cache optimization"""
        # Generate cache activity for optimization
        for i in range(20):
            await cache_manager.set(f"optimize_test_{i}", f"data_{i}")
            if i % 3 == 0:
                await cache_manager.get(f"optimize_test_{i}")
        
        # Run optimization
        optimization_results = await cache_manager.optimize_cache()
        
        # Check that optimization ran
        assert isinstance(optimization_results, dict)
    
    # Test Cache Performance Monitor
    @pytest.mark.asyncio
    async def test_performance_monitor_basic(self, performance_monitor):
        """Test basic performance monitor functionality"""
        # Start monitoring
        await performance_monitor.start_monitoring(interval_seconds=1)
        
        # Wait for some data collection
        await asyncio.sleep(3)
        
        # Get performance summary
        summary = await performance_monitor.get_performance_summary()
        assert "current_metrics" in summary
        assert "l3_size_info" in summary
        assert "active_alerts_count" in summary
        
        # Stop monitoring
        await performance_monitor.stop_monitoring()
    
    @pytest.mark.asyncio
    async def test_performance_monitor_health_score(self, performance_monitor):
        """Test performance monitor health scoring"""
        # Generate some cache activity
        for i in range(10):
            await performance_monitor.cache_manager.set(f"health_test_{i}", f"data_{i}")
            await performance_monitor.cache_manager.get(f"health_test_{i}")
        
        # Wait for monitoring
        await asyncio.sleep(2)
        
        # Get health score
        health_score = await performance_monitor.get_cache_health_score()
        
        # Health score should be between 0 and 1
        assert 0.0 <= health_score <= 1.0
    
    @pytest.mark.asyncio
    async def test_performance_monitor_optimization(self, performance_monitor):
        """Test performance monitor optimization"""
        # Generate cache activity
        for i in range(15):
            await performance_monitor.cache_manager.set(f"monitor_opt_{i}", f"data_{i}")
        
        # Run optimization
        optimization_results = await performance_monitor.optimize_cache()
        
        # Check results
        assert isinstance(optimization_results, dict)
    
    @pytest.mark.asyncio
    async def test_performance_monitor_cache_operations(self, performance_monitor):
        """Test performance monitor cache operations"""
        # Test cache clearing
        await performance_monitor.cache_manager.set("clear_monitor_test", "data")
        assert await performance_monitor.cache_manager.get("clear_monitor_test") == "data"
        
        success = await performance_monitor.clear_cache(CacheLevel.L1_MEMORY)
        assert success
        
        # Test pattern invalidation
        await performance_monitor.cache_manager.set("pattern_monitor_1", "data1")
        await performance_monitor.cache_manager.set("pattern_monitor_2", "data2")
        
        invalidated = await performance_monitor.invalidate_pattern("pattern_monitor_*")
        assert invalidated >= 0
    
    # Test Error Handling
    @pytest.mark.asyncio
    async def test_cache_manager_invalid_redis(self, performance_config):
        """Test cache manager with invalid Redis connection"""
        # Create cache manager with invalid Redis URL
        invalid_cache_manager = MultiLevelCacheManager(
            config=performance_config,
            redis_url="redis://invalid-host:6379"
        )
        
        # Should still work (fallback to L1/L2)
        success = await invalid_cache_manager.set("fallback_test", "data")
        assert success
        
        result = await invalid_cache_manager.get("fallback_test")
        assert result == "data"
        
        # Cleanup
        await invalid_cache_manager.close()
    
    @pytest.mark.asyncio
    async def test_cache_manager_data_types(self, cache_manager):
        """Test cache manager with various data types"""
        test_cases = [
            ("string", "simple string"),
            ("number", 42),
            ("float", 3.14159),
            ("list", [1, 2, 3, 4, 5]),
            ("dict", {"key": "value", "nested": {"data": "test"}}),
            ("bool", True),
            ("none", None),
            ("complex", {"users": {"user1": {"name": "John"}}, "products": [{"id": 1, "name": "Product"}]})
        ]
        
        for data_type, test_value in test_cases:
            key = f"type_test_{data_type}"
            
            # Set
            success = await cache_manager.set(key, test_value)
            assert success, f"Failed to set {data_type}"
            
            # Get
            retrieved = await cache_manager.get(key)
            assert retrieved == test_value, f"Data mismatch for {data_type}"
    
    # Test Integration
    @pytest.mark.asyncio
    async def test_full_integration(self, cache_manager, performance_monitor):
        """Test full integration of all components"""
        # Start monitoring
        await performance_monitor.start_monitoring(interval_seconds=1)
        
        # Generate comprehensive cache activity
        for i in range(25):
            # Set data
            await cache_manager.set(f"integration_test_{i}", {
                "id": i,
                "data": f"integration_data_{i}",
                "timestamp": datetime.utcnow().isoformat(),
                "metadata": {"source": "test", "iteration": i}
            })
            
            # Get data (some hits, some misses)
            if i % 2 == 0:
                await cache_manager.get(f"integration_test_{i}")
            
            # Access previous data for hits
            if i > 0 and i % 3 == 0:
                await cache_manager.get(f"integration_test_{i-1}")
        
        # Wait for monitoring
        await asyncio.sleep(3)
        
        # Get comprehensive statistics
        metrics = cache_manager.get_cache_metrics()
        detailed_stats = await cache_manager.get_detailed_stats()
        performance_summary = await performance_monitor.get_performance_summary()
        health_score = await performance_monitor.get_cache_health_score()
        
        # Verify all components are working
        assert metrics.total_requests > 0
        assert detailed_stats["manager_stats"]["total_requests"] > 0
        assert "current_metrics" in performance_summary
        assert 0.0 <= health_score <= 1.0
        
        # Run optimization
        optimization_results = await performance_monitor.optimize_cache()
        assert isinstance(optimization_results, dict)
        
        # Stop monitoring
        await performance_monitor.stop_monitoring()
    
    # Cleanup
    @pytest.mark.asyncio
    async def test_cleanup(self, cache_manager, performance_monitor):
        """Test proper cleanup of resources"""
        # Generate some data
        await cache_manager.set("cleanup_test", "cleanup_data")
        
        # Close cache manager
        await cache_manager.close()
        
        # Verify cleanup
        assert cache_manager.l3_cache.redis is None


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"]) 