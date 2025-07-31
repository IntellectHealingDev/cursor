"""
Template Cache Manager for Phase 8.3.

This manager caches generated templates and code, implements template versioning,
handles template invalidation, and optimizes template generation performance.
"""

from typing import Dict, List, Optional, Any
from loguru import logger


class TemplateCacheManager:
    """
    Template Cache Manager for caching templates and generated code.
    
    This manager provides efficient caching for templates and generated code,
    including versioning, invalidation, and performance optimization.
    """
    
    def __init__(self):
        self.template_cache: Dict[str, Any] = {}
        self.version_cache: Dict[str, str] = {}
        
    async def cache_template(self, template_id: str, template_content: str, 
                           version: str = "1.0") -> bool:
        """Cache a template with versioning"""
        cache_key = f"{template_id}_{version}"
        self.template_cache[cache_key] = template_content
        self.version_cache[template_id] = version
        
        logger.debug(f"Cached template {template_id} version {version}")
        return True
    
    async def get_template(self, template_id: str, version: Optional[str] = None) -> Optional[str]:
        """Get a cached template"""
        if version is None:
            version = self.version_cache.get(template_id, "1.0")
        
        cache_key = f"{template_id}_{version}"
        return self.template_cache.get(cache_key)
    
    async def invalidate_template(self, template_id: str) -> bool:
        """Invalidate a template cache"""
        # Remove all versions of the template
        keys_to_remove = [k for k in self.template_cache.keys() if k.startswith(f"{template_id}_")]
        for key in keys_to_remove:
            del self.template_cache[key]
        
        if template_id in self.version_cache:
            del self.version_cache[template_id]
        
        logger.debug(f"Invalidated template {template_id}")
        return True
    
    async def get_cache_stats(self) -> Dict[str, Any]:
        """Get template cache statistics"""
        return {
            "cached_templates": len(self.template_cache),
            "template_versions": len(self.version_cache),
            "cache_size": len(str(self.template_cache))
        } 