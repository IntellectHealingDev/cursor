"""
Template Engine for Orchestrator AI

This module provides a comprehensive templating system for generating boilerplate code
and reducing LLM inference costs by using parameterized templates for common tasks.
"""

import os
import json
import yaml
import time
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional, Union, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
from functools import lru_cache
import asyncio
from concurrent.futures import ThreadPoolExecutor

from jinja2 import Environment, FileSystemLoader, Template, TemplateError, TemplateSyntaxError
from pydantic import BaseModel, Field, validator
from loguru import logger

# Performance monitoring
from .observability import get_tracer, get_meter


class TemplateMetadata(BaseModel):
    """Metadata for a template including version, dependencies, and validation info."""
    name: str = Field(..., description="Template name")
    version: str = Field(default="1.0.0", description="Template version")
    description: str = Field(..., description="Template description")
    author: str = Field(default="orchestrator-ai", description="Template author")
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=datetime.now, description="Last update timestamp")
    tags: List[str] = Field(default_factory=list, description="Template tags for categorization")
    category: str = Field(..., description="Template category (e.g., 'frontend', 'backend', 'database')")
    complexity: str = Field(default="medium", description="Template complexity level")
    dependencies: List[str] = Field(default_factory=list, description="Required dependencies")
    context_dependencies: Dict[str, str] = Field(default_factory=dict, description="Context requirements")
    validation_rules: Dict[str, Any] = Field(default_factory=dict, description="Validation rules")
    examples: List[Dict[str, Any]] = Field(default_factory=list, description="Usage examples")
    performance_metrics: Dict[str, Any] = Field(default_factory=dict, description="Performance metrics")
    
    @validator('complexity')
    def validate_complexity(cls, v):
        allowed = ['low', 'medium', 'high']
        if v not in allowed:
            raise ValueError(f'Complexity must be one of: {allowed}')
        return v


class TemplateValidationResult(BaseModel):
    """Result of template validation."""
    is_valid: bool = Field(..., description="Whether template is valid")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    metadata: Optional[TemplateMetadata] = Field(None, description="Template metadata")
    quality_metrics: Optional[Dict[str, Any]] = Field(None, description="Quality metrics from validation")


@dataclass
class TemplateContext:
    """Context for template rendering."""
    variables: Dict[str, Any]
    metadata: TemplateMetadata
    template_path: str
    output_path: Optional[str] = None


class TemplatePerformanceMetrics:
    """Performance metrics for template operations."""
    
    def __init__(self):
        self.render_times: List[float] = []
        self.cache_hits: int = 0
        self.cache_misses: int = 0
        self.compilation_times: List[float] = []
        self.last_accessed: Optional[datetime] = None
        self.access_count: int = 0
    
    def record_render_time(self, render_time: float):
        """Record template render time."""
        self.render_times.append(render_time)
        if len(self.render_times) > 100:  # Keep only last 100 measurements
            self.render_times.pop(0)
    
    def record_compilation_time(self, compilation_time: float):
        """Record template compilation time."""
        self.compilation_times.append(compilation_time)
        if len(self.compilation_times) > 50:  # Keep only last 50 measurements
            self.compilation_times.pop(0)
    
    def record_cache_hit(self):
        """Record cache hit."""
        self.cache_hits += 1
    
    def record_cache_miss(self):
        """Record cache miss."""
        self.cache_misses += 1
    
    def record_access(self):
        """Record template access."""
        self.access_count += 1
        self.last_accessed = datetime.now()
    
    def get_average_render_time(self) -> float:
        """Get average render time."""
        return sum(self.render_times) / len(self.render_times) if self.render_times else 0
    
    def get_average_compilation_time(self) -> float:
        """Get average compilation time."""
        return sum(self.compilation_times) / len(self.compilation_times) if self.compilation_times else 0
    
    def get_cache_hit_rate(self) -> float:
        """Get cache hit rate."""
        total = self.cache_hits + self.cache_misses
        return self.cache_hits / total if total > 0 else 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'render_times': self.render_times,
            'cache_hits': self.cache_hits,
            'cache_misses': self.cache_misses,
            'compilation_times': self.compilation_times,
            'last_accessed': self.last_accessed.isoformat() if self.last_accessed else None,
            'access_count': self.access_count,
            'average_render_time': self.get_average_render_time(),
            'average_compilation_time': self.get_average_compilation_time(),
            'cache_hit_rate': self.get_cache_hit_rate()
        }


class TemplateEngine:
    """
    Core template engine for Orchestrator AI.
    
    Handles template loading, rendering, validation, and management with performance optimizations.
    """
    
    def __init__(self, template_dirs: Optional[List[str]] = None, 
                 max_cache_size: int = 1000,
                 cache_ttl: int = 3600,
                 enable_compilation: bool = True,
                 enable_async: bool = True):
        """
        Initialize the template engine.
        
        Args:
            template_dirs: List of directories to search for templates
            max_cache_size: Maximum number of templates to cache
            cache_ttl: Cache time-to-live in seconds
            enable_compilation: Enable template compilation for performance
            enable_async: Enable async operations
        """
        self.template_dirs = template_dirs or [os.path.join(os.getcwd(), "templates")]
        self.max_cache_size = max_cache_size
        self.cache_ttl = cache_ttl
        self.enable_compilation = enable_compilation
        self.enable_async = enable_async
        
        # Initialize Jinja2 environment with optimizations
        self.env = Environment(
            loader=FileSystemLoader(self.template_dirs),
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
            cache_size=max_cache_size,
            auto_reload=False,  # Disable auto-reload for performance
            bytecode_cache=None  # We'll implement our own caching
        )
        
        # Caching system
        self.template_cache: Dict[str, Template] = {}
        self.metadata_cache: Dict[str, TemplateMetadata] = {}
        self.compiled_cache: Dict[str, Callable] = {}
        self.performance_metrics: Dict[str, TemplatePerformanceMetrics] = {}
        self.cache_timestamps: Dict[str, datetime] = {}
        
        # Thread safety
        self._cache_lock = threading.RLock()
        
        # Performance monitoring
        self.tracer = get_tracer(__name__)
        self.meter = get_meter(__name__)
        
        # Metrics
        self.render_counter = self.meter.create_counter("template_renders", "Number of template renders")
        self.cache_hit_counter = self.meter.create_counter("template_cache_hits", "Number of cache hits")
        self.cache_miss_counter = self.meter.create_counter("template_cache_misses", "Number of cache misses")
        self.render_duration = self.meter.create_histogram("template_render_duration", "Template render duration")
        
        # Async support
        if self.enable_async:
            self.executor = ThreadPoolExecutor(max_workers=4)
        
        # Ensure template directories exist
        for template_dir in self.template_dirs:
            Path(template_dir).mkdir(parents=True, exist_ok=True)
    
    def get_template(self, template_name: str) -> Template:
        """
        Get a template by name, with advanced caching.
        
        Args:
            template_name: Name of the template to load
            
        Returns:
            Jinja2 Template object
            
        Raises:
            TemplateError: If template cannot be loaded
        """
        with self._cache_lock:
            # Check cache first
            if template_name in self.template_cache:
                # Check if cache is still valid
                if template_name in self.cache_timestamps:
                    cache_time = self.cache_timestamps[template_name]
                    if datetime.now() - cache_time < timedelta(seconds=self.cache_ttl):
                        self._record_cache_hit(template_name)
                        return self.template_cache[template_name]
                    else:
                        # Cache expired, remove it
                        self._remove_from_cache(template_name)
            
            # Cache miss, load template
            self._record_cache_miss(template_name)
            
            try:
                start_time = time.time()
                template = self.env.get_template(template_name)
                compilation_time = time.time() - start_time
                
                # Record performance metrics
                self._record_compilation_time(template_name, compilation_time)
                
                # Add to cache
                self._add_to_cache(template_name, template)
                
                logger.debug(f"Loaded template: {template_name} (compilation time: {compilation_time:.4f}s)")
                return template
                
            except TemplateError as e:
                logger.error(f"Failed to load template {template_name}: {e}")
                raise
    
    def render_template(self, template_name: str, context: Dict[str, Any]) -> str:
        """
        Render a template with the given context.
        
        Args:
            template_name: Name of the template to render
            context: Variables to pass to the template
            
        Returns:
            Rendered template string
            
        Raises:
            TemplateError: If template rendering fails
        """
        with self.tracer.start_as_current_span("template_render") as span:
            span.set_attribute("template.name", template_name)
            span.set_attribute("template.context_size", len(str(context)))
            
            try:
                start_time = time.time()
                template = self.get_template(template_name)
                result = template.render(**context)
                render_time = time.time() - start_time
                
                # Record performance metrics
                self._record_render_time(template_name, render_time)
                self.render_counter.add(1, {"template": template_name})
                self.render_duration.record(render_time, {"template": template_name})
                
                span.set_attribute("template.render_time", render_time)
                span.set_attribute("template.result_size", len(result))
                
                logger.debug(f"Rendered template {template_name} successfully (render time: {render_time:.4f}s)")
                return result
                
            except TemplateError as e:
                span.record_exception(e)
                logger.error(f"Failed to render template {template_name}: {e}")
                raise
    
    async def render_template_async(self, template_name: str, context: Dict[str, Any]) -> str:
        """
        Render a template asynchronously.
        
        Args:
            template_name: Name of the template to render
            context: Variables to pass to the template
            
        Returns:
            Rendered template string
        """
        if not self.enable_async:
            return self.render_template(template_name, context)
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor, 
            self.render_template, 
            template_name, 
            context
        )
    
    def render_template_with_metadata(self, template_name: str, context: TemplateContext) -> str:
        """
        Render a template with full context including metadata.
        
        Args:
            template_name: Name of the template to render
            context: Full template context including metadata
            
        Returns:
            Rendered template string
        """
        # Add metadata to context
        full_context = {
            **context.variables,
            'metadata': context.metadata.dict(),
            'template_path': context.template_path,
            'output_path': context.output_path,
            'timestamp': datetime.now().isoformat()
        }
        
        return self.render_template(template_name, full_context)
    
    def get_compiled_template(self, template_name: str) -> Callable:
        """
        Get a compiled template function for maximum performance.
        
        Args:
            template_name: Name of the template to compile
            
        Returns:
            Compiled template function
        """
        if not self.enable_compilation:
            template = self.get_template(template_name)
            return lambda context: template.render(**context)
        
        with self._cache_lock:
            if template_name in self.compiled_cache:
                return self.compiled_cache[template_name]
            
            # Compile template
            template = self.get_template(template_name)
            compiled_func = template.render
            
            # Cache compiled function
            self.compiled_cache[template_name] = compiled_func
            
            return compiled_func
    
    def render_template_compiled(self, template_name: str, context: Dict[str, Any]) -> str:
        """
        Render a template using compiled version for maximum performance.
        
        Args:
            template_name: Name of the template to render
            context: Variables to pass to the template
            
        Returns:
            Rendered template string
        """
        compiled_func = self.get_compiled_template(template_name)
        return compiled_func(**context)
    
    def validate_template(self, template_name: str) -> TemplateValidationResult:
        """
        Validate a template for syntax and metadata.
        
        Args:
            template_name: Name of the template to validate
            
        Returns:
            TemplateValidationResult with validation status
        """
        errors = []
        warnings = []
        
        try:
            # Check if template exists and can be loaded
            template = self.get_template(template_name)
            
            # Validate template syntax
            try:
                template.render()
            except Exception as e:
                errors.append(f"Template syntax error: {e}")
            
            # Check for metadata file
            metadata_path = self._get_metadata_path(template_name)
            if metadata_path.exists():
                try:
                    metadata = self._load_metadata(metadata_path)
                    self.metadata_cache[template_name] = metadata
                except Exception as e:
                    errors.append(f"Metadata validation error: {e}")
            else:
                warnings.append("No metadata file found")
            
            # Check for required template variables
            required_vars = self._extract_required_variables(template)
            if required_vars:
                warnings.append(f"Template requires variables: {', '.join(required_vars)}")
            
        except TemplateError as e:
            errors.append(f"Template loading error: {e}")
        
        is_valid = len(errors) == 0
        metadata = self.metadata_cache.get(template_name)
        
        return TemplateValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            metadata=metadata
        )
    
    def _get_metadata_path(self, template_name: str) -> Path:
        """Get the path to the metadata file for a template."""
        template_path = Path(template_name)
        return template_path.with_suffix('.metadata.json')
    
    def _load_metadata(self, metadata_path: Path) -> TemplateMetadata:
        """Load metadata from a JSON file."""
        with open(metadata_path, 'r') as f:
            data = json.load(f)
        return TemplateMetadata(**data)
    
    def _extract_required_variables(self, template: Template) -> List[str]:
        """Extract required variables from a template."""
        # This is a simplified implementation
        # In a full implementation, you'd parse the template AST
        required_vars = []
        try:
            # Try to render with empty context to see what's missing
            template.render()
        except Exception as e:
            # Parse error message to extract variable names
            # This is a basic approach - could be enhanced
            pass
        return required_vars
    
    def list_templates(self, category: Optional[str] = None) -> List[str]:
        """
        List available templates, optionally filtered by category.
        
        Args:
            category: Optional category filter
            
        Returns:
            List of template names
        """
        templates = []
        for template_dir in self.template_dirs:
            template_path = Path(template_dir)
            if template_path.exists():
                for file_path in template_path.rglob("*.jinja2"):
                    template_name = str(file_path.relative_to(template_path))
                    if category:
                        metadata = self.metadata_cache.get(template_name)
                        if metadata and metadata.category == category:
                            templates.append(template_name)
                    else:
                        templates.append(template_name)
        return templates
    
    def create_template(self, name: str, content: str, metadata: TemplateMetadata) -> bool:
        """
        Create a new template with metadata.
        
        Args:
            name: Template name
            content: Template content
            metadata: Template metadata
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Create template file
            template_path = Path(self.template_dirs[0]) / name
            template_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(template_path, 'w') as f:
                f.write(content)
            
            # Create metadata file
            metadata_path = self._get_metadata_path(template_path)
            with open(metadata_path, 'w') as f:
                json.dump(metadata.dict(), f, indent=2, default=str)
            
            # Update caches
            self._add_to_cache(name, self.env.get_template(name))
            self.metadata_cache[name] = metadata
            
            logger.info(f"Created template: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create template {name}: {e}")
            return False
    
    def update_template(self, name: str, content: Optional[str] = None, 
                       metadata: Optional[TemplateMetadata] = None) -> bool:
        """
        Update an existing template.
        
        Args:
            name: Template name
            content: New template content (optional)
            metadata: New metadata (optional)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            template_path = Path(self.template_dirs[0]) / name
            
            if content is not None:
                with open(template_path, 'w') as f:
                    f.write(content)
                # Clear cache
                self._remove_from_cache(name)
            
            if metadata is not None:
                metadata_path = self._get_metadata_path(template_path)
                with open(metadata_path, 'w') as f:
                    json.dump(metadata.dict(), f, indent=2, default=str)
                self.metadata_cache[name] = metadata
            
            logger.info(f"Updated template: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update template {name}: {e}")
            return False
    
    def delete_template(self, name: str) -> bool:
        """
        Delete a template and its metadata.
        
        Args:
            name: Template name
            
        Returns:
            True if successful, False otherwise
        """
        try:
            template_path = Path(self.template_dirs[0]) / name
            metadata_path = self._get_metadata_path(template_path)
            
            if template_path.exists():
                template_path.unlink()
            
            if metadata_path.exists():
                metadata_path.unlink()
            
            # Clear caches
            self._remove_from_cache(name)
            
            logger.info(f"Deleted template: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete template {name}: {e}")
            return False
    
    def get_template_hash(self, template_name: str) -> str:
        """
        Get a hash of the template content for change detection.
        
        Args:
            template_name: Name of the template
            
        Returns:
            SHA256 hash of template content
        """
        try:
            template_path = Path(self.template_dirs[0]) / template_name
            with open(template_path, 'rb') as f:
                content = f.read()
            return hashlib.sha256(content).hexdigest()
        except Exception as e:
            logger.error(f"Failed to get hash for template {template_name}: {e}")
            return ""
    
    def search_templates(self, query: str, category: Optional[str] = None) -> List[str]:
        """
        Search for templates by name, description, or tags.
        
        Args:
            query: Search query
            category: Optional category filter
            
        Returns:
            List of matching template names
        """
        results = []
        query_lower = query.lower()
        
        for template_name in self.list_templates():
            # Check if query matches template name
            if query_lower in template_name.lower():
                results.append(template_name)
                continue
            
            # Check metadata
            metadata = self.metadata_cache.get(template_name)
            if metadata:
                # Apply category filter
                if category and metadata.category != category:
                    continue
                
                # Check description and tags
                if (query_lower in metadata.description.lower() or
                    any(query_lower in tag.lower() for tag in metadata.tags)):
                    results.append(template_name)
        
        return results
    
    def get_performance_metrics(self, template_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Get performance metrics for templates.
        
        Args:
            template_name: Optional template name to get metrics for
            
        Returns:
            Performance metrics dictionary
        """
        if template_name:
            metrics = self.performance_metrics.get(template_name)
            return metrics.to_dict() if metrics else {}
        
        # Return aggregate metrics
        total_metrics = TemplatePerformanceMetrics()
        for metrics in self.performance_metrics.values():
            total_metrics.render_times.extend(metrics.render_times)
            total_metrics.cache_hits += metrics.cache_hits
            total_metrics.cache_misses += metrics.cache_misses
            total_metrics.compilation_times.extend(metrics.compilation_times)
            total_metrics.access_count += metrics.access_count
        
        return total_metrics.to_dict()
    
    def clear_cache(self) -> None:
        """Clear all caches."""
        with self._cache_lock:
            self.template_cache.clear()
            self.metadata_cache.clear()
            self.compiled_cache.clear()
            self.performance_metrics.clear()
            self.cache_timestamps.clear()
    
    def optimize_cache(self) -> Dict[str, Any]:
        """
        Optimize cache by removing least used templates.
        
        Returns:
            Optimization statistics
        """
        with self._cache_lock:
            if len(self.template_cache) <= self.max_cache_size:
                return {"status": "no_optimization_needed"}
            
            # Sort by access count and last accessed time
            template_stats = []
            for name in self.template_cache.keys():
                metrics = self.performance_metrics.get(name, TemplatePerformanceMetrics())
                template_stats.append({
                    'name': name,
                    'access_count': metrics.access_count,
                    'last_accessed': metrics.last_accessed or datetime.min
                })
            
            # Sort by access count (ascending) and last accessed time (ascending)
            template_stats.sort(key=lambda x: (x['access_count'], x['last_accessed']))
            
            # Remove least used templates
            to_remove = template_stats[:len(template_stats) - self.max_cache_size]
            removed_count = 0
            
            for template_info in to_remove:
                name = template_info['name']
                if self._remove_from_cache(name):
                    removed_count += 1
            
            return {
                "status": "optimized",
                "removed_count": removed_count,
                "remaining_count": len(self.template_cache)
            }
    
    def _add_to_cache(self, template_name: str, template: Template) -> None:
        """Add template to cache with size management."""
        with self._cache_lock:
            # Remove oldest entries if cache is full
            if len(self.template_cache) >= self.max_cache_size:
                oldest_template = min(self.cache_timestamps.keys(), 
                                    key=lambda k: self.cache_timestamps[k])
                self._remove_from_cache(oldest_template)
            
            self.template_cache[template_name] = template
            self.cache_timestamps[template_name] = datetime.now()
            
            # Initialize performance metrics if not exists
            if template_name not in self.performance_metrics:
                self.performance_metrics[template_name] = TemplatePerformanceMetrics()
    
    def _remove_from_cache(self, template_name: str) -> bool:
        """Remove template from cache."""
        with self._cache_lock:
            removed = False
            if template_name in self.template_cache:
                del self.template_cache[template_name]
                removed = True
            
            if template_name in self.cache_timestamps:
                del self.cache_timestamps[template_name]
            
            if template_name in self.compiled_cache:
                del self.compiled_cache[template_name]
            
            if template_name in self.performance_metrics:
                del self.performance_metrics[template_name]
            
            return removed
    
    def _record_cache_hit(self, template_name: str) -> None:
        """Record cache hit."""
        if template_name in self.performance_metrics:
            self.performance_metrics[template_name].record_cache_hit()
            self.performance_metrics[template_name].record_access()
        self.cache_hit_counter.add(1, {"template": template_name})
    
    def _record_cache_miss(self, template_name: str) -> None:
        """Record cache miss."""
        if template_name in self.performance_metrics:
            self.performance_metrics[template_name].record_cache_miss()
        self.cache_miss_counter.add(1, {"template": template_name})
    
    def _record_render_time(self, template_name: str, render_time: float) -> None:
        """Record render time."""
        if template_name in self.performance_metrics:
            self.performance_metrics[template_name].record_render_time(render_time)
    
    def _record_compilation_time(self, template_name: str, compilation_time: float) -> None:
        """Record compilation time."""
        if template_name in self.performance_metrics:
            self.performance_metrics[template_name].record_compilation_time(compilation_time)


# Global template engine instance
_template_engine: Optional[TemplateEngine] = None


def get_template_engine() -> TemplateEngine:
    """Get the global template engine instance."""
    global _template_engine
    if _template_engine is None:
        _template_engine = TemplateEngine()
    return _template_engine


def set_template_engine(engine: TemplateEngine) -> None:
    """Set the global template engine instance."""
    global _template_engine
    _template_engine = engine 