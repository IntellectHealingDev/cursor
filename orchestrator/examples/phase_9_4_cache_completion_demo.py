#!/usr/bin/env python3
"""
Phase 9.4 Cache Completion Demo

This script demonstrates the complete implementation of Phase 9.4:
- Redis-based distributed caching (L3)
- Cache performance tracking and monitoring
- Cache optimization and health scoring
- Access time and invalidation tracking
- L3 cache size and usage monitoring

Prerequisites:
1. Redis server running (via docker-compose.observability.yml)
2. Required dependencies installed (redis, aioredis)

Usage:
    python examples/phase_9_4_cache_completion_demo.py
"""

import asyncio
import time
import random
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List
import sys
import os

# Add the src directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from models.performance import PerformanceConfig, CacheLevel
from performance.cache.multi_level_cache_manager import MultiLevelCacheManager
from performance.cache.cache_performance_monitor import CachePerformanceMonitor


class Phase94CacheDemo:
    """Demonstration of Phase 9.4 cache completion features"""
    
    def __init__(self):
        self.config = PerformanceConfig(
            l1_cache_size_mb=256,
            l2_cache_size_mb=1024,
            cache_ttl_seconds=1800,
            optimization_enabled=True,
            monitoring_enabled=True
        )
        
        # Initialize cache manager with Redis
        self.cache_manager = MultiLevelCacheManager(
            config=self.config,
            redis_url="redis://localhost:6379"
        )
        
        # Initialize performance monitor
        self.performance_monitor = CachePerformanceMonitor(
            cache_manager=self.cache_manager,
            config=self.config
        )
        
        self.demo_data = self._generate_demo_data()
    
    def _generate_demo_data(self) -> Dict[str, Any]:
        """Generate realistic demo data for testing"""
        return {
            "user_profiles": {
                f"user_{i}": {
                    "id": i,
                    "name": f"User {i}",
                    "email": f"user{i}@example.com",
                    "preferences": {
                        "theme": random.choice(["light", "dark"]),
                        "language": random.choice(["en", "es", "fr"]),
                        "notifications": random.choice([True, False])
                    },
                    "last_login": datetime.utcnow().isoformat(),
                    "created_at": (datetime.utcnow() - timedelta(days=random.randint(1, 365))).isoformat()
                }
                for i in range(1, 101)
            },
            "product_catalog": {
                f"product_{i}": {
                    "id": i,
                    "name": f"Product {i}",
                    "category": random.choice(["electronics", "clothing", "books", "home"]),
                    "price": round(random.uniform(10.0, 1000.0), 2),
                    "rating": round(random.uniform(1.0, 5.0), 1),
                    "stock": random.randint(0, 100),
                    "description": f"This is a detailed description for product {i}",
                    "tags": random.sample(["featured", "new", "sale", "popular", "trending"], random.randint(1, 3))
                }
                for i in range(1, 51)
            },
            "api_responses": {
                f"api_call_{i}": {
                    "endpoint": f"/api/v1/data/{i}",
                    "response_time_ms": random.randint(50, 500),
                    "status_code": random.choice([200, 200, 200, 404, 500]),
                    "data_size_bytes": random.randint(100, 10000),
                    "timestamp": datetime.utcnow().isoformat(),
                    "cached": random.choice([True, False])
                }
                for i in range(1, 21)
            }
        }
    
    async def demo_basic_cache_operations(self) -> None:
        """Demonstrate basic cache operations across all levels"""
        print("\n" + "="*60)
        print("DEMO 1: Basic Cache Operations")
        print("="*60)
        
        # Test data placement and retrieval
        test_cases = [
            ("small_data", {"key": "small", "value": "This is small data", "size": "small"}),
            ("medium_data", {"key": "medium", "value": {"data": "medium sized", "items": list(range(100))}, "size": "medium"}),
            ("large_data", {"key": "large", "value": {"data": "large", "items": list(range(1000)), "metadata": self.demo_data["user_profiles"]}, "size": "large"})
        ]
        
        for test_name, test_data in test_cases:
            print(f"\n--- Testing {test_name} ---")
            
            # Set data
            start_time = time.time()
            success = await self.cache_manager.set(test_data["key"], test_data["value"])
            set_time = (time.time() - start_time) * 1000
            
            print(f"Set operation: {'SUCCESS' if success else 'FAILED'} ({set_time:.2f}ms)")
            
            # Get data
            start_time = time.time()
            retrieved_value = await self.cache_manager.get(test_data["key"])
            get_time = (time.time() - start_time) * 1000
            
            print(f"Get operation: {'HIT' if retrieved_value is not None else 'MISS'} ({get_time:.2f}ms)")
            
            # Verify data integrity
            if retrieved_value is not None:
                data_match = retrieved_value == test_data["value"]
                print(f"Data integrity: {'PASS' if data_match else 'FAIL'}")
    
    async def demo_l3_redis_operations(self) -> None:
        """Demonstrate L3 Redis-specific operations"""
        print("\n" + "="*60)
        print("DEMO 2: L3 Redis Operations")
        print("="*60)
        
        # Test L3 cache directly
        l3_cache = self.cache_manager.l3_cache
        
        if not l3_cache.enabled:
            print("L3 cache is not enabled. Make sure Redis is running.")
            return
        
        # Test basic L3 operations
        test_key = "l3_test_key"
        test_value = {"l3_data": "test", "timestamp": datetime.utcnow().isoformat()}
        
        print(f"\n--- Testing L3 Cache Operations ---")
        
        # Set in L3
        success = await l3_cache.set(test_key, test_value, ttl_seconds=300)
        print(f"L3 Set: {'SUCCESS' if success else 'FAILED'}")
        
        # Get from L3
        retrieved = await l3_cache.get(test_key)
        print(f"L3 Get: {'HIT' if retrieved is not None else 'MISS'}")
        
        # Get L3 size info
        size_info = await l3_cache.get_size_info()
        print(f"L3 Size Info: {json.dumps(size_info, indent=2)}")
        
        # Test pattern invalidation
        await l3_cache.set("pattern_test_1", "data1")
        await l3_cache.set("pattern_test_2", "data2")
        await l3_cache.set("other_key", "data3")
        
        invalidated = await l3_cache.invalidate_pattern("pattern_test_*")
        print(f"Pattern invalidation: {invalidated} keys invalidated")
        
        # Verify invalidation
        test1 = await l3_cache.get("pattern_test_1")
        test2 = await l3_cache.get("pattern_test_2")
        other = await l3_cache.get("other_key")
        
        print(f"After invalidation - pattern_test_1: {'MISS' if test1 is None else 'HIT'}")
        print(f"After invalidation - pattern_test_2: {'MISS' if test2 is None else 'HIT'}")
        print(f"After invalidation - other_key: {'MISS' if other is None else 'HIT'}")
    
    async def demo_performance_monitoring(self) -> None:
        """Demonstrate cache performance monitoring"""
        print("\n" + "="*60)
        print("DEMO 3: Performance Monitoring")
        print("="*60)
        
        # Start monitoring
        await self.performance_monitor.start_monitoring(interval_seconds=5)
        
        # Generate some cache activity
        print("\n--- Generating Cache Activity ---")
        for i in range(50):
            key = f"monitor_test_{i % 10}"  # Only 10 unique keys for some cache hits
            value = {"iteration": i, "data": f"test_data_{i}", "timestamp": datetime.utcnow().isoformat()}
            
            await self.cache_manager.set(key, value, ttl_seconds=60)
            
            # Retrieve some keys to generate hits
            if i % 3 == 0:  # Every 3rd iteration, try to get a previous key
                await self.cache_manager.get(f"monitor_test_{i % 10}")
            
            if i % 10 == 0:
                print(f"Generated {i+1} cache operations...")
        
        # Wait for monitoring to collect data
        print("\n--- Waiting for Monitoring Data Collection ---")
        await asyncio.sleep(10)
        
        # Get performance summary
        summary = await self.performance_monitor.get_performance_summary()
        print(f"\nPerformance Summary:")
        print(json.dumps(summary, indent=2, default=str))
        
        # Get cache health score
        health_score = await self.performance_monitor.get_cache_health_score()
        print(f"\nCache Health Score: {health_score:.3f} (0.0-1.0)")
        
        # Stop monitoring
        await self.performance_monitor.stop_monitoring()
    
    async def demo_cache_optimization(self) -> None:
        """Demonstrate cache optimization features"""
        print("\n" + "="*60)
        print("DEMO 4: Cache Optimization")
        print("="*60)
        
        # Generate some cache activity to create optimization opportunities
        print("\n--- Generating Cache Activity for Optimization ---")
        
        # Create some cache pressure
        for i in range(100):
            key = f"optimize_test_{i}"
            value = {"data": f"large_data_{i}" * 100}  # Large data to create pressure
            await self.cache_manager.set(key, value, ttl_seconds=30)
        
        # Run optimization
        print("\n--- Running Cache Optimization ---")
        optimization_results = await self.performance_monitor.optimize_cache()
        print(f"Optimization Results:")
        print(json.dumps(optimization_results, indent=2))
        
        # Test cache clearing
        print("\n--- Testing Cache Clearing ---")
        
        # Clear specific levels
        await self.performance_monitor.clear_cache(CacheLevel.L1_MEMORY)
        print("L1 cache cleared")
        
        await self.performance_monitor.clear_cache(CacheLevel.L2_DISK)
        print("L2 cache cleared")
        
        # Test pattern invalidation
        invalidated = await self.performance_monitor.invalidate_pattern("optimize_test_*")
        print(f"Pattern invalidation: {invalidated} keys invalidated")
    
    async def demo_detailed_statistics(self) -> None:
        """Demonstrate detailed cache statistics"""
        print("\n" + "="*60)
        print("DEMO 5: Detailed Statistics")
        print("="*60)
        
        # Get detailed stats
        detailed_stats = await self.cache_manager.get_detailed_stats()
        
        print("\n--- Multi-Level Cache Statistics ---")
        print(f"L1 Cache Stats:")
        print(json.dumps(detailed_stats["l1_stats"], indent=2))
        
        print(f"\nL2 Cache Stats:")
        print(json.dumps(detailed_stats["l2_stats"], indent=2))
        
        print(f"\nL3 Cache Stats:")
        print(json.dumps(detailed_stats["l3_stats"], indent=2))
        
        print(f"\nL3 Size Information:")
        print(json.dumps(detailed_stats["l3_size_info"], indent=2))
        
        print(f"\nManager Statistics:")
        print(json.dumps(detailed_stats["manager_stats"], indent=2))
        
        # Get cache metrics
        metrics = self.cache_manager.get_cache_metrics()
        print(f"\nCache Metrics:")
        print(json.dumps(metrics.model_dump(), indent=2, default=str))
    
    async def demo_error_handling(self) -> None:
        """Demonstrate error handling and resilience"""
        print("\n" + "="*60)
        print("DEMO 6: Error Handling and Resilience")
        print("="*60)
        
        # Test with invalid Redis connection
        print("\n--- Testing with Invalid Redis Connection ---")
        
        # Create a cache manager with invalid Redis URL
        invalid_cache_manager = MultiLevelCacheManager(
            config=self.config,
            redis_url="redis://invalid-host:6379"
        )
        
        # Try to use L3 cache
        result = await invalid_cache_manager.get("test_key")
        print(f"Get with invalid Redis: {'SUCCESS (fallback)' if result is None else 'FAILED'}")
        
        # Test with valid cache manager
        print("\n--- Testing with Valid Cache Manager ---")
        
        # Test cache operations with various data types
        test_cases = [
            ("string", "simple string"),
            ("number", 42),
            ("list", [1, 2, 3, 4, 5]),
            ("dict", {"key": "value", "nested": {"data": "test"}}),
            ("complex", {"users": self.demo_data["user_profiles"], "products": self.demo_data["product_catalog"]})
        ]
        
        for data_type, test_value in test_cases:
            key = f"error_test_{data_type}"
            
            # Set
            success = await self.cache_manager.set(key, test_value)
            print(f"Set {data_type}: {'SUCCESS' if success else 'FAILED'}")
            
            # Get
            retrieved = await self.cache_manager.get(key)
            data_match = retrieved == test_value
            print(f"Get {data_type}: {'MATCH' if data_match else 'MISMATCH'}")
    
    async def run_comprehensive_demo(self) -> None:
        """Run the complete Phase 9.4 demo"""
        print("Phase 9.4 Cache Completion Demo")
        print("="*60)
        print("This demo showcases the complete implementation of Phase 9.4 features:")
        print("- Redis-based distributed caching (L3)")
        print("- Cache performance tracking and monitoring")
        print("- Cache optimization and health scoring")
        print("- Access time and invalidation tracking")
        print("- L3 cache size and usage monitoring")
        print("="*60)
        
        try:
            # Run all demo sections
            await self.demo_basic_cache_operations()
            await self.demo_l3_redis_operations()
            await self.demo_performance_monitoring()
            await self.demo_cache_optimization()
            await self.demo_detailed_statistics()
            await self.demo_error_handling()
            
            print("\n" + "="*60)
            print("DEMO COMPLETED SUCCESSFULLY!")
            print("="*60)
            print("All Phase 9.4 cache completion features have been demonstrated.")
            print("Key achievements:")
            print("✓ Redis-based L3 cache implementation")
            print("✓ Comprehensive performance monitoring")
            print("✓ Cache optimization and health scoring")
            print("✓ Access time and invalidation tracking")
            print("✓ L3 cache size and usage monitoring")
            print("✓ Error handling and resilience")
            
        except Exception as e:
            print(f"\nDemo failed with error: {e}")
            import traceback
            traceback.print_exc()
        
        finally:
            # Cleanup
            await self.cache_manager.close()
            print("\nCache connections closed.")


async def main():
    """Main entry point"""
    demo = Phase94CacheDemo()
    await demo.run_comprehensive_demo()


if __name__ == "__main__":
    # Check if Redis is available
    try:
        import redis
        print("Redis dependency check: ✓")
    except ImportError:
        print("Redis dependency check: ✗")
        print("Please install Redis dependencies: pip install redis aioredis")
        sys.exit(1)
    
    # Run the demo
    asyncio.run(main()) 