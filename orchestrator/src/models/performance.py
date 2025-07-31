"""
Performance models for Phase 8.3 Performance Optimization.

This module defines the data models used for performance optimization,
monitoring, caching, and benchmarking throughout the Orchestrator AI system.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from enum import Enum
from pydantic import BaseModel, Field, validator
import json


class PerformanceMetricType(str, Enum):
    """Types of performance metrics"""
    EXECUTION_TIME = "execution_time"
    THROUGHPUT = "throughput"
    LATENCY = "latency"
    MEMORY_USAGE = "memory_usage"
    CPU_USAGE = "cpu_usage"
    NETWORK_IO = "network_io"
    DISK_IO = "disk_io"
    CACHE_HIT_RATIO = "cache_hit_ratio"
    ERROR_RATE = "error_rate"
    TOKEN_USAGE = "token_usage"
    COST = "cost"


class OptimizationLevel(str, Enum):
    """Levels of optimization"""
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    AGGRESSIVE = "aggressive"


class CacheLevel(str, Enum):
    """Cache levels in the multi-level cache system"""
    L1_MEMORY = "l1_memory"
    L2_DISK = "l2_disk"
    L3_DISTRIBUTED = "l3_distributed"


class LoadTestType(str, Enum):
    """Types of load tests"""
    STRESS = "stress"
    SPIKE = "spike"
    SOAK = "soak"
    BREAKPOINT = "breakpoint"
    SCALABILITY = "scalability"


class PerformanceMetrics(BaseModel):
    """Comprehensive performance metrics collection"""
    
    # Basic metrics
    execution_time_ms: float = Field(description="Task execution time in milliseconds")
    throughput_tps: float = Field(description="Throughput in tasks per second")
    latency_ms: float = Field(description="Average latency in milliseconds")
    
    # Resource usage
    memory_usage_mb: float = Field(description="Memory usage in MB")
    cpu_usage_percent: float = Field(description="CPU usage percentage")
    network_io_mbps: float = Field(description="Network I/O in Mbps")
    disk_io_mbps: float = Field(description="Disk I/O in Mbps")
    
    # LLM-specific metrics
    token_usage: int = Field(description="Number of tokens used")
    cost_usd: float = Field(description="Cost in USD")
    model_name: Optional[str] = Field(description="LLM model used")
    
    # Cache metrics
    cache_hit_ratio: float = Field(description="Cache hit ratio (0.0-1.0)")
    cache_misses: int = Field(description="Number of cache misses")
    cache_hits: int = Field(description="Number of cache hits")
    
    # Error metrics
    error_rate: float = Field(description="Error rate (0.0-1.0)")
    error_count: int = Field(description="Number of errors")
    success_count: int = Field(description="Number of successful operations")
    
    # Metadata
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    task_id: Optional[str] = Field(description="Associated task ID")
    agent_id: Optional[str] = Field(description="Associated agent ID")
    workflow_id: Optional[str] = Field(description="Associated workflow ID")
    
    # Tags for categorization
    tags: List[str] = Field(default_factory=list, description="Tags for categorization")
    
    @validator('cache_hit_ratio')
    def validate_cache_hit_ratio(cls, v):
        if v < 0.0 or v > 1.0:
            raise ValueError('Cache hit ratio must be between 0.0 and 1.0')
        return v
    
    @validator('error_rate')
    def validate_error_rate(cls, v):
        if v < 0.0 or v > 1.0:
            raise ValueError('Error rate must be between 0.0 and 1.0')
        return v


class CacheMetrics(BaseModel):
    """Cache performance metrics"""
    
    # Cache levels
    l1_hit_ratio: float = Field(description="L1 cache hit ratio")
    l2_hit_ratio: float = Field(description="L2 cache hit ratio")
    l3_hit_ratio: float = Field(description="L3 cache hit ratio")
    overall_hit_ratio: float = Field(description="Overall cache hit ratio")
    
    # Cache operations
    total_requests: int = Field(description="Total cache requests")
    total_hits: int = Field(description="Total cache hits")
    total_misses: int = Field(description="Total cache misses")
    
    # Cache size and usage
    l1_size_mb: float = Field(description="L1 cache size in MB")
    l2_size_mb: float = Field(description="L2 cache size in MB")
    l3_size_mb: float = Field(description="L3 cache size in MB")
    l1_usage_percent: float = Field(description="L1 cache usage percentage")
    l2_usage_percent: float = Field(description="L2 cache usage percentage")
    l3_usage_percent: float = Field(description="L3 cache usage percentage")
    
    # Cache performance
    avg_access_time_ms: float = Field(description="Average cache access time")
    eviction_count: int = Field(description="Number of cache evictions")
    invalidation_count: int = Field(description="Number of cache invalidations")
    
    # Metadata
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    cache_type: str = Field(description="Type of cache (template, llm, etc.)")
    
    @validator('l1_hit_ratio', 'l2_hit_ratio', 'l3_hit_ratio', 'overall_hit_ratio')
    def validate_hit_ratios(cls, v):
        if v < 0.0 or v > 1.0:
            raise ValueError('Hit ratio must be between 0.0 and 1.0')
        return v


class LoadTestResults(BaseModel):
    """Load testing results"""
    
    # Test configuration
    test_type: LoadTestType = Field(description="Type of load test")
    duration_seconds: int = Field(description="Test duration in seconds")
    concurrent_users: int = Field(description="Number of concurrent users")
    requests_per_second: float = Field(description="Requests per second")
    
    # Performance results
    avg_response_time_ms: float = Field(description="Average response time")
    p95_response_time_ms: float = Field(description="95th percentile response time")
    p99_response_time_ms: float = Field(description="99th percentile response time")
    max_response_time_ms: float = Field(description="Maximum response time")
    
    # Throughput results
    total_requests: int = Field(description="Total requests processed")
    successful_requests: int = Field(description="Successful requests")
    failed_requests: int = Field(description="Failed requests")
    throughput_tps: float = Field(description="Throughput in transactions per second")
    
    # Error metrics
    error_rate: float = Field(description="Error rate")
    error_details: Dict[str, int] = Field(default_factory=dict, description="Error breakdown")
    
    # Resource usage during test
    peak_memory_mb: float = Field(description="Peak memory usage")
    avg_cpu_percent: float = Field(description="Average CPU usage")
    peak_cpu_percent: float = Field(description="Peak CPU usage")
    
    # Scalability metrics
    max_concurrent_users: Optional[int] = Field(description="Maximum concurrent users before failure")
    breaking_point: Optional[Dict[str, Any]] = Field(description="System breaking point details")
    
    # Metadata
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    test_id: str = Field(description="Unique test identifier")
    test_name: str = Field(description="Test name")
    
    @validator('error_rate')
    def validate_error_rate(cls, v):
        if v < 0.0 or v > 1.0:
            raise ValueError('Error rate must be between 0.0 and 1.0')
        return v


class OptimizationRecommendations(BaseModel):
    """Performance optimization recommendations"""
    
    # Recommendation details
    recommendation_id: str = Field(description="Unique recommendation identifier")
    title: str = Field(description="Recommendation title")
    description: str = Field(description="Detailed description")
    
    # Impact assessment
    expected_improvement_percent: float = Field(description="Expected improvement percentage")
    confidence_level: float = Field(description="Confidence level (0.0-1.0)")
    risk_level: str = Field(description="Risk level (low, medium, high, critical)")
    
    # Implementation details
    implementation_effort: str = Field(description="Implementation effort (low, medium, high)")
    estimated_time_hours: float = Field(description="Estimated implementation time")
    priority: int = Field(description="Priority level (1-10, 10 being highest)")
    
    # Affected components
    affected_components: List[str] = Field(description="Components affected by this optimization")
    optimization_type: str = Field(description="Type of optimization")
    
    # Dependencies
    dependencies: List[str] = Field(default_factory=list, description="Dependencies for implementation")
    prerequisites: List[str] = Field(default_factory=list, description="Prerequisites for implementation")
    
    # Status tracking
    status: str = Field(default="pending", description="Implementation status")
    implemented_at: Optional[datetime] = Field(description="When the optimization was implemented")
    actual_improvement_percent: Optional[float] = Field(description="Actual improvement achieved")
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: str = Field(description="Who created this recommendation")
    
    @validator('confidence_level')
    def validate_confidence_level(cls, v):
        if v < 0.0 or v > 1.0:
            raise ValueError('Confidence level must be between 0.0 and 1.0')
        return v
    
    @validator('expected_improvement_percent')
    def validate_improvement_percent(cls, v):
        if v < 0.0:
            raise ValueError('Expected improvement must be non-negative')
        return v


class PerformanceAlert(BaseModel):
    """Performance-related alerts"""
    
    # Alert details
    alert_id: str = Field(description="Unique alert identifier")
    title: str = Field(description="Alert title")
    message: str = Field(description="Alert message")
    
    # Severity and type
    severity: str = Field(description="Alert severity (low, medium, high, critical)")
    alert_type: str = Field(description="Type of performance alert")
    
    # Performance context
    metric_name: str = Field(description="Name of the metric that triggered the alert")
    current_value: float = Field(description="Current metric value")
    threshold_value: float = Field(description="Threshold value")
    baseline_value: Optional[float] = Field(description="Baseline value for comparison")
    
    # Affected components
    affected_components: List[str] = Field(description="Components affected by this issue")
    task_id: Optional[str] = Field(description="Associated task ID")
    agent_id: Optional[str] = Field(description="Associated agent ID")
    
    # Status tracking
    status: str = Field(default="active", description="Alert status")
    acknowledged_at: Optional[datetime] = Field(description="When the alert was acknowledged")
    resolved_at: Optional[datetime] = Field(description="When the alert was resolved")
    acknowledged_by: Optional[str] = Field(description="Who acknowledged the alert")
    resolved_by: Optional[str] = Field(description="Who resolved the alert")
    
    # Recommendations
    recommendations: List[str] = Field(default_factory=list, description="Recommended actions")
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class ResourceUsage(BaseModel):
    """System resource usage metrics"""
    
    # CPU metrics
    cpu_usage_percent: float = Field(description="Current CPU usage percentage")
    cpu_load_1min: float = Field(description="1-minute CPU load average")
    cpu_load_5min: float = Field(description="5-minute CPU load average")
    cpu_load_15min: float = Field(description="15-minute CPU load average")
    
    # Memory metrics
    memory_total_mb: float = Field(description="Total memory in MB")
    memory_used_mb: float = Field(description="Used memory in MB")
    memory_available_mb: float = Field(description="Available memory in MB")
    memory_usage_percent: float = Field(description="Memory usage percentage")
    
    # Disk metrics
    disk_total_gb: float = Field(description="Total disk space in GB")
    disk_used_gb: float = Field(description="Used disk space in GB")
    disk_available_gb: float = Field(description="Available disk space in GB")
    disk_usage_percent: float = Field(description="Disk usage percentage")
    
    # Network metrics
    network_rx_mbps: float = Field(description="Network receive rate in Mbps")
    network_tx_mbps: float = Field(description="Network transmit rate in Mbps")
    network_connections: int = Field(description="Number of active network connections")
    
    # Process metrics
    active_processes: int = Field(description="Number of active processes")
    active_threads: int = Field(description="Number of active threads")
    
    # Metadata
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    node_id: str = Field(description="Node identifier")
    
    @validator('cpu_usage_percent', 'memory_usage_percent', 'disk_usage_percent')
    def validate_percentages(cls, v):
        if v < 0.0 or v > 100.0:
            raise ValueError('Percentage must be between 0.0 and 100.0')
        return v


class PerformanceSnapshot(BaseModel):
    """Comprehensive performance snapshot"""
    
    # Basic metrics
    metrics: PerformanceMetrics = Field(description="Performance metrics")
    cache_metrics: Optional[CacheMetrics] = Field(description="Cache metrics")
    resource_usage: ResourceUsage = Field(description="Resource usage")
    
    # Load test results (if applicable)
    load_test_results: Optional[LoadTestResults] = Field(description="Load test results")
    
    # Active alerts
    active_alerts: List[PerformanceAlert] = Field(default_factory=list, description="Active performance alerts")
    
    # Optimization recommendations
    recommendations: List[OptimizationRecommendations] = Field(default_factory=list, description="Optimization recommendations")
    
    # System health
    system_health_score: float = Field(description="Overall system health score (0.0-1.0)")
    performance_score: float = Field(description="Performance score (0.0-1.0)")
    efficiency_score: float = Field(description="Efficiency score (0.0-1.0)")
    
    # Metadata
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    snapshot_id: str = Field(description="Unique snapshot identifier")
    
    @validator('system_health_score', 'performance_score', 'efficiency_score')
    def validate_scores(cls, v):
        if v < 0.0 or v > 1.0:
            raise ValueError('Score must be between 0.0 and 1.0')
        return v


class PerformanceConfig(BaseModel):
    """Configuration for performance optimization"""
    
    # General settings
    optimization_enabled: bool = Field(default=True, description="Enable performance optimization")
    monitoring_enabled: bool = Field(default=True, description="Enable performance monitoring")
    caching_enabled: bool = Field(default=True, description="Enable caching")
    
    # Optimization levels
    optimization_level: OptimizationLevel = Field(default=OptimizationLevel.MEDIUM, description="Optimization aggressiveness")
    auto_optimize: bool = Field(default=False, description="Enable automatic optimization")
    
    # Monitoring settings
    metrics_collection_interval: int = Field(default=30, description="Metrics collection interval in seconds")
    alert_check_interval: int = Field(default=60, description="Alert check interval in seconds")
    
    # Cache settings
    l1_cache_size_mb: int = Field(default=512, description="L1 cache size in MB")
    l2_cache_size_mb: int = Field(default=2048, description="L2 cache size in MB")
    cache_ttl_seconds: int = Field(default=3600, description="Default cache TTL in seconds")
    
    # Load testing settings
    load_test_enabled: bool = Field(default=False, description="Enable load testing")
    max_concurrent_load_tests: int = Field(default=1, description="Maximum concurrent load tests")
    
    # Thresholds
    cpu_threshold_percent: float = Field(default=80.0, description="CPU usage threshold")
    memory_threshold_percent: float = Field(default=85.0, description="Memory usage threshold")
    latency_threshold_ms: float = Field(default=5000.0, description="Latency threshold in ms")
    error_rate_threshold: float = Field(default=0.05, description="Error rate threshold")
    
    # Resource limits
    max_memory_usage_mb: int = Field(default=8192, description="Maximum memory usage in MB")
    max_cpu_usage_percent: float = Field(default=90.0, description="Maximum CPU usage percentage")
    
    @validator('cpu_threshold_percent', 'memory_threshold_percent', 'max_cpu_usage_percent')
    def validate_percentages(cls, v):
        if v < 0.0 or v > 100.0:
            raise ValueError('Percentage must be between 0.0 and 100.0')
        return v
    
    @validator('error_rate_threshold')
    def validate_error_rate(cls, v):
        if v < 0.0 or v > 1.0:
            raise ValueError('Error rate must be between 0.0 and 1.0')
        return v 