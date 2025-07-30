"""
Template Engine for Orchestrator AI

This module provides a comprehensive templating system for generating boilerplate code
and reducing LLM inference costs by using parameterized templates for common tasks.
"""

import os
import json
import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass
from datetime import datetime
import hashlib

from jinja2 import Environment, FileSystemLoader, Template, TemplateError, TemplateSyntaxError
from pydantic import BaseModel, Field, validator
from loguru import logger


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


@dataclass
class TemplateContext:
    """Context for template rendering."""
    variables: Dict[str, Any]
    metadata: TemplateMetadata
    template_path: str
    output_path: Optional[str] = None


class TemplateEngine:
    """
    Core template engine for Orchestrator AI.
    
    Handles template loading, rendering, validation, and management.
    """
    
    def __init__(self, template_dirs: Optional[List[str]] = None):
        """
        Initialize the template engine.
        
        Args:
            template_dirs: List of directories to search for templates
        """
        self.template_dirs = template_dirs or [os.path.join(os.getcwd(), "templates")]
        self.env = Environment(
            loader=FileSystemLoader(self.template_dirs),
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True
        )
        self.template_cache: Dict[str, Template] = {}
        self.metadata_cache: Dict[str, TemplateMetadata] = {}
        
        # Ensure template directories exist
        for template_dir in self.template_dirs:
            Path(template_dir).mkdir(parents=True, exist_ok=True)
    
    def get_template(self, template_name: str) -> Template:
        """
        Get a template by name, with caching.
        
        Args:
            template_name: Name of the template to load
            
        Returns:
            Jinja2 Template object
            
        Raises:
            TemplateError: If template cannot be loaded
        """
        if template_name not in self.template_cache:
            try:
                self.template_cache[template_name] = self.env.get_template(template_name)
                logger.debug(f"Loaded template: {template_name}")
            except TemplateError as e:
                logger.error(f"Failed to load template {template_name}: {e}")
                raise
        
        return self.template_cache[template_name]
    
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
        try:
            template = self.get_template(template_name)
            result = template.render(**context)
            logger.debug(f"Rendered template {template_name} successfully")
            return result
        except TemplateError as e:
            logger.error(f"Failed to render template {template_name}: {e}")
            raise
    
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
            self.template_cache[name] = self.env.get_template(name)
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
                if name in self.template_cache:
                    del self.template_cache[name]
            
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
            if name in self.template_cache:
                del self.template_cache[name]
            if name in self.metadata_cache:
                del self.metadata_cache[name]
            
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