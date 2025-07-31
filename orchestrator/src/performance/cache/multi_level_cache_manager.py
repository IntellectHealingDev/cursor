"""
Multi-Level Cache Manager for Phase 8.3.

This module implements a sophisticated multi-level caching system with L1 (memory),
L2 (disk), and L3 (distributed) cache levels for optimal performance and cost efficiency.
"""

import asyncio
import json
import hashlib
import pickle
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union, Tuple
from pathlib import Path
import os
import shutil
from collections import OrderedDict
from loguru import logger

try:
    import aioredis
    from aioredis import Redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    logger.warning("Redis not available. L3 cache will be disabled.")

from ..models.performance import CacheMetrics, CacheLevel, PerformanceConfig


class CacheEntry:
    """Represents a cache entry with metadata"""
    
    def __init__(self, key: str, value: Any, ttl_seconds: int = 3600):
        self.key = key
        self.value = value
        self.created_at = datetime.utcnow()
        self.last_accessed = datetime.utcnow()
        self.access_count = 0
        self.ttl_seconds = ttl_seconds
        self.size_bytes = self._calculate_size()
    
    def _calculate_size(self) -> int:
        """Calculate the size of the cache entry in bytes"""
        try:
            if isinstance(self.value, (str, bytes)):
                return len(self.value)
            elif isinstance(self.value, dict):
                return len(json.dumps(self.value, default=str).encode())
            else:
                return len(pickle.dumps(self.value))
        except:
            return 1024  # Default size estimate
    
    def is_expired(self) -> bool:
        """Check if the cache entry has expired"""
        return (datetime.utcnow() - self.created_at).total_seconds() > self.ttl_seconds
    
    def access(self) -> None:
        """Mark the entry as accessed"""
        self.last_accessed = datetime.utcnow()
        self.access_count += 1
    
    def get_age_seconds(self) -> float:
        """Get the age of the entry in seconds"""
        return (datetime.utcnow() - self.created_at).total_seconds()


class L1MemoryCache:
    """L1 Memory Cache using LRU eviction"""
    
    def __init__(self, max_size_mb: int = 512):
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.current_size_bytes = 0
        self.cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self.stats = {
            "hits": 0,
            "misses": 0,
            "evictions": 0,
            "sets": 0
        }
    
    def get(self, key: str) -> Optional[Any]:
        """Get a value from the cache"""
        if key in self.cache:
            entry = self.cache[key]
            if entry.is_expired():
                del self.cache[key]
                self.current_size_bytes -= entry.size_bytes
                self.stats["misses"] += 1
                return None
            
            # Move to end (LRU)
            self.cache.move_to_end(key)
            entry.access()
            self.stats["hits"] += 1
            return entry.value
        
        self.stats["misses"] += 1
        return None
    
    def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> bool:
        """Set a value in the cache"""
        entry = CacheEntry(key, value, ttl_seconds)
        
        # Remove existing entry if it exists
        if key in self.cache:
            old_entry = self.cache[key]
            self.current_size_bytes -= old_entry.size_bytes
        
        # Evict entries if necessary
        while self.current_size_bytes + entry.size_bytes > self.max_size_bytes:
            if not self._evict_lru():
                return False  # Entry too large for cache
        
        self.cache[key] = entry
        self.current_size_bytes += entry.size_bytes
        self.stats["sets"] += 1
        return True
    
    def _evict_lru(self) -> bool:
        """Evict the least recently used entry"""
        if not self.cache:
            return False
        
        # Remove the first (oldest) entry
        key, entry = self.cache.popitem(last=False)
        self.current_size_bytes -= entry.size_bytes
        self.stats["evictions"] += 1
        return True
    
    def clear(self) -> None:
        """Clear all entries from the cache"""
        self.cache.clear()
        self.current_size_bytes = 0
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        total_requests = self.stats["hits"] + self.stats["misses"]
        hit_ratio = self.stats["hits"] / total_requests if total_requests > 0 else 0
        
        return {
            "hits": self.stats["hits"],
            "misses": self.stats["misses"],
            "evictions": self.stats["evictions"],
            "sets": self.stats["sets"],
            "hit_ratio": hit_ratio,
            "current_size_bytes": self.current_size_bytes,
            "max_size_bytes": self.max_size_bytes,
            "usage_percent": (self.current_size_bytes / self.max_size_bytes) * 100,
            "entry_count": len(self.cache)
        }


class L2DiskCache:
    """L2 Disk Cache with file-based storage"""
    
    def __init__(self, cache_dir: str = "/tmp/orchestrator_cache", max_size_mb: int = 2048):
        self.cache_dir = Path(cache_dir)
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.stats = {
            "hits": 0,
            "misses": 0,
            "evictions": 0,
            "sets": 0,
            "errors": 0
        }
        
        # Clean up expired entries on startup
        self._cleanup_expired()
    
    def _get_cache_path(self, key: str) -> Path:
        """Get the file path for a cache key"""
        # Create a hash of the key for the filename
        key_hash = hashlib.md5(key.encode()).hexdigest()
        return self.cache_dir / f"{key_hash}.cache"
    
    def _get_metadata_path(self, key: str) -> Path:
        """Get the metadata file path for a cache key"""
        key_hash = hashlib.md5(key.encode()).hexdigest()
        return self.cache_dir / f"{key_hash}.meta"
    
    def get(self, key: str) -> Optional[Any]:
        """Get a value from the disk cache"""
        try:
            cache_path = self._get_cache_path(key)
            meta_path = self._get_metadata_path(key)
            
            if not cache_path.exists() or not meta_path.exists():
                self.stats["misses"] += 1
                return None
            
            # Load metadata
            with open(meta_path, 'r') as f:
                metadata = json.load(f)
            
            # Check expiration
            created_at = datetime.fromisoformat(metadata["created_at"])
            ttl_seconds = metadata["ttl_seconds"]
            
            if (datetime.utcnow() - created_at).total_seconds() > ttl_seconds:
                self._remove_entry(key)
                self.stats["misses"] += 1
                return None
            
            # Load value
            with open(cache_path, 'rb') as f:
                value = pickle.load(f)
            
            # Update access metadata
            metadata["last_accessed"] = datetime.utcnow().isoformat()
            metadata["access_count"] += 1
            
            with open(meta_path, 'w') as f:
                json.dump(metadata, f)
            
            self.stats["hits"] += 1
            return value
            
        except Exception as e:
            logger.error(f"Error reading from L2 cache: {e}")
            self.stats["errors"] += 1
            self.stats["misses"] += 1
            return None
    
    def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> bool:
        """Set a value in the disk cache"""
        try:
            cache_path = self._get_cache_path(key)
            meta_path = self._get_metadata_path(key)
            
            # Check cache size and evict if necessary
            entry_size = len(pickle.dumps(value))
            if entry_size > self.max_size_bytes:
                return False  # Entry too large
            
            while self._get_cache_size() + entry_size > self.max_size_bytes:
                if not self._evict_lru():
                    return False
            
            # Save value
            with open(cache_path, 'wb') as f:
                pickle.dump(value, f)
            
            # Save metadata
            metadata = {
                "key": key,
                "created_at": datetime.utcnow().isoformat(),
                "last_accessed": datetime.utcnow().isoformat(),
                "access_count": 0,
                "ttl_seconds": ttl_seconds,
                "size_bytes": entry_size
            }
            
            with open(meta_path, 'w') as f:
                json.dump(metadata, f)
            
            self.stats["sets"] += 1
            return True
            
        except Exception as e:
            logger.error(f"Error writing to L2 cache: {e}")
            self.stats["errors"] += 1
            return False
    
    def _get_cache_size(self) -> int:
        """Get the current size of the disk cache"""
        total_size = 0
        for file_path in self.cache_dir.glob("*.cache"):
            total_size += file_path.stat().st_size
        return total_size
    
    def _evict_lru(self) -> bool:
        """Evict the least recently used entry from disk cache"""
        try:
            oldest_entry = None
            oldest_time = datetime.utcnow()
            
            # Find the oldest entry
            for meta_path in self.cache_dir.glob("*.meta"):
                try:
                    with open(meta_path, 'r') as f:
                        metadata = json.load(f)
                    
                    last_accessed = datetime.fromisoformat(metadata["last_accessed"])
                    if last_accessed < oldest_time:
                        oldest_time = last_accessed
                        oldest_entry = metadata["key"]
                        
                except Exception:
                    continue
            
            if oldest_entry:
                self._remove_entry(oldest_entry)
                self.stats["evictions"] += 1
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error evicting from L2 cache: {e}")
            return False
    
    def _remove_entry(self, key: str) -> None:
        """Remove a cache entry"""
        try:
            cache_path = self._get_cache_path(key)
            meta_path = self._get_metadata_path(key)
            
            if cache_path.exists():
                cache_path.unlink()
            if meta_path.exists():
                meta_path.unlink()
                
        except Exception as e:
            logger.error(f"Error removing cache entry: {e}")
    
    def _cleanup_expired(self) -> None:
        """Clean up expired entries"""
        try:
            for meta_path in self.cache_dir.glob("*.meta"):
                try:
                    with open(meta_path, 'r') as f:
                        metadata = json.load(f)
                    
                    created_at = datetime.fromisoformat(metadata["created_at"])
                    ttl_seconds = metadata["ttl_seconds"]
                    
                    if (datetime.utcnow() - created_at).total_seconds() > ttl_seconds:
                        self._remove_entry(metadata["key"])
                        
                except Exception:
                    continue
                    
        except Exception as e:
            logger.error(f"Error cleaning up expired entries: {e}")
    
    def clear(self) -> None:
        """Clear all entries from the disk cache"""
        try:
            shutil.rmtree(self.cache_dir)
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            logger.error(f"Error clearing L2 cache: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        total_requests = self.stats["hits"] + self.stats["misses"]
        hit_ratio = self.stats["hits"] / total_requests if total_requests > 0 else 0
        
        return {
            "hits": self.stats["hits"],
            "misses": self.stats["misses"],
            "evictions": self.stats["evictions"],
            "sets": self.stats["sets"],
            "errors": self.stats["errors"],
            "hit_ratio": hit_ratio,
            "current_size_bytes": self._get_cache_size(),
            "max_size_bytes": self.max_size_bytes,
            "usage_percent": (self._get_cache_size() / self.max_size_bytes) * 100,
            "entry_count": len(list(self.cache_dir.glob("*.cache")))
        }


class L3DistributedCache:
    """L3 Distributed Cache using Redis"""
    
    def __init__(self, redis_url: Optional[str] = None):
        self.redis_url = redis_url or "redis://localhost:6379"
        self.enabled = redis_url is not None and REDIS_AVAILABLE
        self.redis: Optional[Redis] = None
        self.connection_pool = None
        
        # Performance tracking
        self.access_times: List[float] = []
        self.invalidation_count = 0
        
        # Statistics
        self.stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "errors": 0,
            "invalidations": 0,
            "total_access_time_ms": 0.0
        }
        
        if self.enabled:
            logger.info(f"L3 distributed cache enabled with Redis URL: {self.redis_url}")
        else:
            logger.info("L3 distributed cache disabled (no Redis URL provided or Redis not available)")
    
    async def _ensure_connection(self) -> bool:
        """Ensure Redis connection is established"""
        if not self.enabled:
            return False
        
        try:
            if self.redis is None:
                self.redis = await aioredis.from_url(
                    self.redis_url,
                    encoding="utf-8",
                    decode_responses=False,  # We need binary data for pickle
                    max_connections=20,
                    retry_on_timeout=True,
                    socket_keepalive=True
                )
                logger.info("Redis connection established")
            
            # Test connection
            await self.redis.ping()
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.stats["errors"] += 1
            return False
    
    async def get(self, key: str) -> Optional[Any]:
        """Get a value from the distributed cache"""
        if not self.enabled:
            self.stats["misses"] += 1
            return None
        
        start_time = time.time()
        
        try:
            if not await self._ensure_connection():
                self.stats["misses"] += 1
                return None
            
            # Get value from Redis
            value_bytes = await self.redis.get(key)
            
            if value_bytes is None:
                self.stats["misses"] += 1
                return None
            
            # Deserialize value
            value = pickle.loads(value_bytes)
            
            # Update access time tracking
            access_time = (time.time() - start_time) * 1000  # Convert to milliseconds
            self.access_times.append(access_time)
            self.stats["total_access_time_ms"] += access_time
            
            # Keep only last 1000 access times for performance tracking
            if len(self.access_times) > 1000:
                self.access_times = self.access_times[-1000:]
            
            self.stats["hits"] += 1
            return value
            
        except Exception as e:
            logger.error(f"Error reading from L3 cache: {e}")
            self.stats["errors"] += 1
            self.stats["misses"] += 1
            return None
    
    async def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> bool:
        """Set a value in the distributed cache"""
        if not self.enabled:
            return False
        
        try:
            if not await self._ensure_connection():
                return False
            
            # Serialize value
            value_bytes = pickle.dumps(value)
            
            # Store in Redis with TTL
            await self.redis.setex(key, ttl_seconds, value_bytes)
            
            self.stats["sets"] += 1
            return True
            
        except Exception as e:
            logger.error(f"Error writing to L3 cache: {e}")
            self.stats["errors"] += 1
            return False
    
    async def clear(self) -> bool:
        """Clear all entries from the distributed cache"""
        if not self.enabled:
            return False
        
        try:
            if not await self._ensure_connection():
                return False
            
            # Clear all keys (use with caution in production)
            await self.redis.flushdb()
            logger.info("L3 cache cleared")
            return True
            
        except Exception as e:
            logger.error(f"Error clearing L3 cache: {e}")
            self.stats["errors"] += 1
            return False
    
    async def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate cache entries matching a pattern"""
        if not self.enabled:
            return 0
        
        try:
            if not await self._ensure_connection():
                return 0
            
            # Find keys matching pattern
            keys = []
            async for key in self.redis.scan_iter(match=pattern):
                keys.append(key)
            
            if keys:
                # Delete keys in batches
                deleted_count = await self.redis.delete(*keys)
                self.stats["invalidations"] += deleted_count
                self.invalidation_count += deleted_count
                logger.info(f"Invalidated {deleted_count} cache entries matching pattern: {pattern}")
                return deleted_count
            
            return 0
            
        except Exception as e:
            logger.error(f"Error invalidating cache pattern {pattern}: {e}")
            self.stats["errors"] += 1
            return 0
    
    async def get_size_info(self) -> Dict[str, Any]:
        """Get Redis cache size information"""
        if not self.enabled:
            return {
                "total_keys": 0,
                "memory_usage_bytes": 0,
                "memory_usage_mb": 0,
                "max_memory_bytes": 0,
                "max_memory_mb": 0,
                "memory_usage_percent": 0.0
            }
        
        try:
            if not await self._ensure_connection():
                return {"error": "Connection failed"}
            
            # Get Redis info
            info = await self.redis.info()
            
            total_keys = info.get("db0", {}).get("keys", 0)
            memory_usage = info.get("used_memory", 0)
            max_memory = info.get("maxmemory", 0)
            
            memory_usage_mb = memory_usage / (1024 * 1024)
            max_memory_mb = max_memory / (1024 * 1024) if max_memory > 0 else 0
            memory_usage_percent = (memory_usage / max_memory * 100) if max_memory > 0 else 0
            
            return {
                "total_keys": total_keys,
                "memory_usage_bytes": memory_usage,
                "memory_usage_mb": memory_usage_mb,
                "max_memory_bytes": max_memory,
                "max_memory_mb": max_memory_mb,
                "memory_usage_percent": memory_usage_percent
            }
            
        except Exception as e:
            logger.error(f"Error getting Redis size info: {e}")
            return {"error": str(e)}
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        total_requests = self.stats["hits"] + self.stats["misses"]
        hit_ratio = self.stats["hits"] / total_requests if total_requests > 0 else 0
        
        # Calculate average access time
        avg_access_time = 0.0
        if self.access_times:
            avg_access_time = sum(self.access_times) / len(self.access_times)
        
        return {
            "hits": self.stats["hits"],
            "misses": self.stats["misses"],
            "sets": self.stats["sets"],
            "errors": self.stats["errors"],
            "invalidations": self.stats["invalidations"],
            "hit_ratio": hit_ratio,
            "enabled": self.enabled,
            "avg_access_time_ms": avg_access_time,
            "total_access_time_ms": self.stats["total_access_time_ms"],
            "access_count": len(self.access_times)
        }
    
    async def close(self) -> None:
        """Close Redis connection"""
        if self.redis:
            await self.redis.close()
            self.redis = None
            logger.info("Redis connection closed")


class MultiLevelCacheManager:
    """
    Multi-Level Cache Manager that coordinates L1, L2, and L3 caches.
    
    This manager implements intelligent cache placement, automatic promotion/demotion
    of entries between levels, and comprehensive cache performance monitoring.
    """
    
    def __init__(self, config: PerformanceConfig, redis_url: Optional[str] = None):
        self.config = config
        
        # Initialize cache levels
        self.l1_cache = L1MemoryCache(config.l1_cache_size_mb)
        self.l2_cache = L2DiskCache(max_size_mb=config.l2_cache_size_mb)
        self.l3_cache = L3DistributedCache(redis_url)
        
        # Cache placement strategy
        self.placement_strategy = "adaptive"  # adaptive, l1_first, l2_first
        
        # Promotion/demotion thresholds
        self.l1_promotion_threshold = 3  # Access count to promote to L1
        self.l1_demotion_threshold = 1   # Access count to demote from L1
        
        # Performance tracking
        self.access_times: List[float] = []
        self.invalidation_count = 0
        
        # Statistics
        self.stats = {
            "total_requests": 0,
            "l1_hits": 0,
            "l2_hits": 0,
            "l3_hits": 0,
            "total_misses": 0,
            "promotions": 0,
            "demotions": 0,
            "total_access_time_ms": 0.0
        }
    
    async def get(self, key: str) -> Optional[Any]:
        """Get a value from the multi-level cache"""
        start_time = time.time()
        self.stats["total_requests"] += 1
        
        # Try L1 cache first
        value = self.l1_cache.get(key)
        if value is not None:
            self.stats["l1_hits"] += 1
            self._record_access_time(start_time)
            return value
        
        # Try L2 cache
        value = self.l2_cache.get(key)
        if value is not None:
            self.stats["l2_hits"] += 1
            # Consider promoting to L1
            await self._consider_promotion(key, value)
            self._record_access_time(start_time)
            return value
        
        # Try L3 cache
        value = await self.l3_cache.get(key)
        if value is not None:
            self.stats["l3_hits"] += 1
            # Promote to L2
            self.l2_cache.set(key, value)
            self._record_access_time(start_time)
            return value
        
        self.stats["total_misses"] += 1
        self._record_access_time(start_time)
        return None
    
    async def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> bool:
        """Set a value in the multi-level cache"""
        if ttl_seconds is None:
            ttl_seconds = self.config.cache_ttl_seconds
        
        # Determine initial placement based on strategy
        if self.placement_strategy == "l1_first":
            success = self.l1_cache.set(key, value, ttl_seconds)
            if not success:
                success = self.l2_cache.set(key, value, ttl_seconds)
        elif self.placement_strategy == "l2_first":
            success = self.l2_cache.set(key, value, ttl_seconds)
        else:  # adaptive
            # Place in L1 if small, L2 if large
            entry_size = len(pickle.dumps(value))
            if entry_size < 1024 * 1024:  # 1MB threshold
                success = self.l1_cache.set(key, value, ttl_seconds)
                if not success:
                    success = self.l2_cache.set(key, value, ttl_seconds)
            else:
                success = self.l2_cache.set(key, value, ttl_seconds)
        
        return success
    
    def _record_access_time(self, start_time: float) -> None:
        """Record access time for performance tracking"""
        access_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        self.access_times.append(access_time)
        self.stats["total_access_time_ms"] += access_time
        
        # Keep only last 1000 access times
        if len(self.access_times) > 1000:
            self.access_times = self.access_times[-1000:]
    
    async def _consider_promotion(self, key: str, value: Any) -> None:
        """Consider promoting a value from L2 to L1"""
        # Get access count from L2 metadata
        try:
            meta_path = self.l2_cache._get_metadata_path(key)
            if meta_path.exists():
                with open(meta_path, 'r') as f:
                    metadata = json.load(f)
                
                access_count = metadata.get("access_count", 0)
                
                if access_count >= self.l1_promotion_threshold:
                    # Promote to L1
                    if self.l1_cache.set(key, value):
                        self.stats["promotions"] += 1
                        # Remove from L2
                        self.l2_cache._remove_entry(key)
                        
        except Exception as e:
            logger.error(f"Error considering promotion: {e}")
    
    async def _consider_demotion(self, key: str) -> None:
        """Consider demoting a value from L1 to L2"""
        try:
            entry = self.l1_cache.cache.get(key)
            if entry and entry.access_count <= self.l1_demotion_threshold:
                # Demote to L2
                if self.l2_cache.set(key, entry.value, entry.ttl_seconds):
                    self.stats["demotions"] += 1
                    # Remove from L1
                    del self.l1_cache.cache[key]
                    self.l1_cache.current_size_bytes -= entry.size_bytes
                    
        except Exception as e:
            logger.error(f"Error considering demotion: {e}")
    
    async def clear(self, level: Optional[CacheLevel] = None) -> None:
        """Clear cache entries"""
        if level == CacheLevel.L1_MEMORY or level is None:
            self.l1_cache.clear()
        if level == CacheLevel.L2_DISK or level is None:
            self.l2_cache.clear()
        if level == CacheLevel.L3_DISTRIBUTED or level is None:
            await self.l3_cache.clear()
    
    async def invalidate_pattern(self, pattern: str, level: Optional[CacheLevel] = None) -> int:
        """Invalidate cache entries matching a pattern"""
        total_invalidated = 0
        
        if level == CacheLevel.L3_DISTRIBUTED or level is None:
            invalidated = await self.l3_cache.invalidate_pattern(pattern)
            total_invalidated += invalidated
            self.invalidation_count += invalidated
        
        # Note: L1 and L2 don't support pattern invalidation in this implementation
        # They would need to be enhanced to support it
        
        return total_invalidated
    
    def get_cache_metrics(self) -> CacheMetrics:
        """Get comprehensive cache metrics"""
        l1_stats = self.l1_cache.get_stats()
        l2_stats = self.l2_cache.get_stats()
        l3_stats = self.l3_cache.get_stats()
        
        total_requests = self.stats["total_requests"]
        total_hits = self.stats["l1_hits"] + self.stats["l2_hits"] + self.stats["l3_hits"]
        total_misses = self.stats["total_misses"]
        
        overall_hit_ratio = total_hits / total_requests if total_requests > 0 else 0
        
        # Calculate average access time
        avg_access_time = 0.0
        if self.access_times:
            avg_access_time = sum(self.access_times) / len(self.access_times)
        
        # Get L3 size info
        l3_size_mb = 0
        l3_usage_percent = 0
        
        return CacheMetrics(
            l1_hit_ratio=l1_stats["hit_ratio"],
            l2_hit_ratio=l2_stats["hit_ratio"],
            l3_hit_ratio=l3_stats["hit_ratio"],
            overall_hit_ratio=overall_hit_ratio,
            total_requests=total_requests,
            total_hits=total_hits,
            total_misses=total_misses,
            l1_size_mb=l1_stats["current_size_bytes"] / (1024 * 1024),
            l2_size_mb=l2_stats["current_size_bytes"] / (1024 * 1024),
            l3_size_mb=l3_size_mb,
            l1_usage_percent=l1_stats["usage_percent"],
            l2_usage_percent=l2_stats["usage_percent"],
            l3_usage_percent=l3_usage_percent,
            avg_access_time_ms=avg_access_time,
            eviction_count=l1_stats["evictions"] + l2_stats["evictions"],
            invalidation_count=self.invalidation_count,
            cache_type="multi_level"
        )
    
    async def get_detailed_stats(self) -> Dict[str, Any]:
        """Get detailed cache statistics"""
        metrics = self.get_cache_metrics()
        
        # Get L3 size info asynchronously
        l3_size_info = await self.l3_cache.get_size_info()
        
        return {
            "metrics": metrics.model_dump(),
            "l1_stats": self.l1_cache.get_stats(),
            "l2_stats": self.l2_cache.get_stats(),
            "l3_stats": self.l3_cache.get_stats(),
            "l3_size_info": l3_size_info,
            "manager_stats": self.stats,
            "config": {
                "l1_size_mb": self.config.l1_cache_size_mb,
                "l2_size_mb": self.config.l2_cache_size_mb,
                "cache_ttl_seconds": self.config.cache_ttl_seconds,
                "placement_strategy": self.placement_strategy
            }
        }
    
    async def optimize_cache(self) -> Dict[str, Any]:
        """Optimize cache performance"""
        optimization_results = {}
        
        # Analyze hit ratios and adjust placement strategy
        l1_hit_ratio = self.l1_cache.get_stats()["hit_ratio"]
        l2_hit_ratio = self.l2_cache.get_stats()["hit_ratio"]
        l3_hit_ratio = self.l3_cache.get_stats()["hit_ratio"]
        
        if l1_hit_ratio < 0.5 and l2_hit_ratio > 0.7:
            # L2 is performing better, consider L2-first strategy
            self.placement_strategy = "l2_first"
            optimization_results["placement_strategy"] = "changed_to_l2_first"
        
        elif l1_hit_ratio > 0.8:
            # L1 is performing well, use L1-first strategy
            self.placement_strategy = "l1_first"
            optimization_results["placement_strategy"] = "changed_to_l1_first"
        
        # Adjust promotion/demotion thresholds based on performance
        if self.stats["promotions"] > self.stats["demotions"] * 2:
            # Too many promotions, increase threshold
            self.l1_promotion_threshold = min(10, self.l1_promotion_threshold + 1)
            optimization_results["promotion_threshold"] = f"increased_to_{self.l1_promotion_threshold}"
        
        elif self.stats["demotions"] > self.stats["promotions"] * 2:
            # Too many demotions, decrease threshold
            self.l1_promotion_threshold = max(1, self.l1_promotion_threshold - 1)
            optimization_results["promotion_threshold"] = f"decreased_to_{self.l1_promotion_threshold}"
        
        # L3 cache optimization
        if l3_hit_ratio < 0.3:
            # L3 cache is not performing well, consider adjusting TTL
            optimization_results["l3_performance"] = "low_hit_ratio_detected"
        
        return optimization_results
    
    async def close(self) -> None:
        """Close all cache connections"""
        await self.l3_cache.close() 