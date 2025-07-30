"""
Template Validator for Orchestrator AI

This module provides comprehensive validation for templates, including syntax checking,
metadata validation, and usage verification.
"""

import re
import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass

from jinja2 import Environment, Template, TemplateError, TemplateSyntaxError
from pydantic import BaseModel, Field, validator
from loguru import logger

from .template_engine import TemplateEngine, TemplateMetadata, TemplateValidationResult


class ValidationRule(BaseModel):
    """A validation rule for templates."""
    rule_type: str = Field(..., description="Type of validation rule")
    rule_name: str = Field(..., description="Name of the validation rule")
    description: str = Field(..., description="Description of the rule")
    severity: str = Field(default="error", description="Severity level (error, warning, info)")
    enabled: bool = Field(default=True, description="Whether the rule is enabled")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Rule parameters")


class ValidationResult(BaseModel):
    """Result of a single validation check."""
    rule_name: str = Field(..., description="Name of the validation rule")
    rule_type: str = Field(..., description="Type of validation rule")
    severity: str = Field(..., description="Severity level")
    message: str = Field(..., description="Validation message")
    line_number: Optional[int] = Field(None, description="Line number if applicable")
    column_number: Optional[int] = Field(None, description="Column number if applicable")
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context")


class TemplateValidator:
    """
    Comprehensive template validator for Orchestrator AI.
    
    Validates templates for syntax, metadata, security, and best practices.
    """
    
    def __init__(self, template_engine: TemplateEngine):
        """
        Initialize the template validator.
        
        Args:
            template_engine: Template engine instance
        """
        self.template_engine = template_engine
        self.validation_rules = self._load_validation_rules()
        
        # Create a minimal Jinja2 environment for validation
        self.jinja_env = Environment(
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True
        )
    
    def validate_template(self, template_name: str) -> TemplateValidationResult:
        """
        Perform comprehensive validation of a template.
        
        Args:
            template_name: Name of the template to validate
            
        Returns:
            TemplateValidationResult with validation status
        """
        errors = []
        warnings = []
        metadata = None
        
        try:
            # Get template and metadata
            template = self.template_engine.get_template(template_name)
            metadata = self.template_engine.metadata_cache.get(template_name)
            
            # Perform all validation checks
            validation_results = self._perform_validation_checks(template_name, template, metadata)
            
            # Categorize results
            for result in validation_results:
                if result.severity == "error":
                    errors.append(result.message)
                elif result.severity == "warning":
                    warnings.append(result.message)
            
            # Check if template is valid (no errors)
            is_valid = len(errors) == 0
            
        except Exception as e:
            errors.append(f"Validation failed: {e}")
            is_valid = False
        
        return TemplateValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            metadata=metadata
        )
    
    def validate_template_content(self, content: str, metadata: Optional[TemplateMetadata] = None) -> List[ValidationResult]:
        """
        Validate template content without requiring it to be saved.
        
        Args:
            content: Template content to validate
            metadata: Optional template metadata
            
        Returns:
            List of validation results
        """
        try:
            # Parse template
            template = self.jinja_env.from_string(content)
            
            # Perform validation checks
            return self._perform_validation_checks("inline", template, metadata)
            
        except Exception as e:
            return [ValidationResult(
                rule_name="template_parsing",
                rule_type="syntax",
                severity="error",
                message=f"Failed to parse template: {e}"
            )]
    
    def _perform_validation_checks(self, template_name: str, template: Template, 
                                 metadata: Optional[TemplateMetadata]) -> List[ValidationResult]:
        """Perform all validation checks on a template."""
        results = []
        
        # Syntax validation
        results.extend(self._validate_syntax(template_name, template))
        
        # Security validation
        results.extend(self._validate_security(template_name, template))
        
        # Best practices validation
        results.extend(self._validate_best_practices(template_name, template))
        
        # Metadata validation
        if metadata:
            results.extend(self._validate_metadata(template_name, metadata))
        
        # Variable validation
        results.extend(self._validate_variables(template_name, template, metadata))
        
        # Performance validation
        results.extend(self._validate_performance(template_name, template))
        
        return results
    
    def _validate_syntax(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template syntax."""
        results = []
        
        try:
            # Try to render with empty context
            template.render()
            
        except TemplateSyntaxError as e:
            results.append(ValidationResult(
                rule_name="syntax_check",
                rule_type="syntax",
                severity="error",
                message=f"Syntax error: {e.message}",
                line_number=e.lineno,
                column_number=getattr(e, 'lineno', None)
            ))
            
        except Exception as e:
            results.append(ValidationResult(
                rule_name="syntax_check",
                rule_type="syntax",
                severity="error",
                message=f"Template syntax error: {e}"
            ))
        
        return results
    
    def _validate_security(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template for security issues."""
        results = []
        template_source = template.source
        
        # Check for potentially dangerous patterns
        dangerous_patterns = [
            (r'{{\s*.*\.__class__.*}}', 'class_access', 'Access to __class__ attribute'),
            (r'{{\s*.*\.__dict__.*}}', 'dict_access', 'Access to __dict__ attribute'),
            (r'{{\s*.*\.__globals__.*}}', 'globals_access', 'Access to __globals__ attribute'),
            (r'{{\s*.*\.__builtins__.*}}', 'builtins_access', 'Access to __builtins__ attribute'),
            (r'{{\s*.*\.__import__.*}}', 'import_access', 'Access to __import__ function'),
            (r'{{\s*.*\.eval\(.*}}', 'eval_usage', 'Usage of eval function'),
            (r'{{\s*.*\.exec\(.*}}', 'exec_usage', 'Usage of exec function'),
        ]
        
        for pattern, rule_name, message in dangerous_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="security",
                    severity="error",
                    message=f"Security issue: {message}"
                ))
        
        # Check for file system access
        file_patterns = [
            (r'{{\s*.*\.open\(.*}}', 'file_access', 'File system access detected'),
            (r'{{\s*.*\.read\(.*}}', 'file_read', 'File read operation detected'),
            (r'{{\s*.*\.write\(.*}}', 'file_write', 'File write operation detected'),
        ]
        
        for pattern, rule_name, message in file_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="security",
                    severity="warning",
                    message=f"Security warning: {message}"
                ))
        
        return results
    
    def _validate_best_practices(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template for best practices."""
        results = []
        template_source = template.source
        
        # Check for long lines
        lines = template_source.split('\n')
        for i, line in enumerate(lines, 1):
            if len(line) > 120:
                results.append(ValidationResult(
                    rule_name="line_length",
                    rule_type="style",
                    severity="warning",
                    message=f"Line {i} is too long ({len(line)} characters)",
                    line_number=i
                ))
        
        # Check for proper indentation
        for i, line in enumerate(lines, 1):
            if line.strip() and not line.startswith(' ') and not line.startswith('\t'):
                # Check if this should be indented
                if any(keyword in line for keyword in ['{% if', '{% for', '{% block', '{% macro']):
                    results.append(ValidationResult(
                        rule_name="indentation",
                        rule_type="style",
                        severity="warning",
                        message=f"Line {i} should be properly indented",
                        line_number=i
                    ))
        
        # Check for unused variables
        used_vars = set(re.findall(r'{{\s*(\w+)\s*}}', template_source))
        declared_vars = set(re.findall(r'{%\s*set\s+(\w+)\s*=', template_source))
        
        unused_declared = declared_vars - used_vars
        for var in unused_declared:
            results.append(ValidationResult(
                rule_name="unused_variable",
                rule_type="style",
                severity="warning",
                message=f"Unused variable declared: {var}"
            ))
        
        return results
    
    def _validate_metadata(self, template_name: str, metadata: TemplateMetadata) -> List[ValidationResult]:
        """Validate template metadata."""
        results = []
        
        # Check required fields
        required_fields = ['name', 'description', 'category']
        for field in required_fields:
            if not getattr(metadata, field, None):
                results.append(ValidationResult(
                    rule_name="required_metadata",
                    rule_type="metadata",
                    severity="error",
                    message=f"Missing required metadata field: {field}"
                ))
        
        # Validate complexity
        if metadata.complexity not in ['low', 'medium', 'high']:
            results.append(ValidationResult(
                rule_name="complexity_validation",
                rule_type="metadata",
                severity="error",
                message=f"Invalid complexity value: {metadata.complexity}"
            ))
        
        # Check for reasonable description length
        if len(metadata.description) < 10:
            results.append(ValidationResult(
                rule_name="description_length",
                rule_type="metadata",
                severity="warning",
                message="Description is too short"
            ))
        
        # Validate tags
        if not metadata.tags:
            results.append(ValidationResult(
                rule_name="tags_validation",
                rule_type="metadata",
                severity="warning",
                message="No tags specified"
            ))
        
        return results
    
    def _validate_variables(self, template_name: str, template: Template, 
                          metadata: Optional[TemplateMetadata]) -> List[ValidationResult]:
        """Validate template variables."""
        results = []
        template_source = template.source
        
        # Extract variables from template
        template_vars = set(re.findall(r'{{\s*(\w+)\s*}}', template_source))
        
        if metadata and metadata.validation_rules:
            # Check required variables
            required_vars = metadata.validation_rules.get('required_variables', [])
            missing_vars = set(required_vars) - template_vars
            for var in missing_vars:
                results.append(ValidationResult(
                    rule_name="missing_required_variable",
                    rule_type="variables",
                    severity="error",
                    message=f"Missing required variable: {var}"
                ))
            
            # Check variable types if specified
            var_types = metadata.validation_rules.get('variable_types', {})
            for var, expected_type in var_types.items():
                if var in template_vars:
                    # This is a basic check - could be enhanced with more sophisticated type checking
                    pass
        
        # Check for undefined variables (variables used but not in required list)
        if metadata and metadata.validation_rules:
            required_vars = set(metadata.validation_rules.get('required_variables', []))
            undefined_vars = template_vars - required_vars
            for var in undefined_vars:
                results.append(ValidationResult(
                    rule_name="undefined_variable",
                    rule_type="variables",
                    severity="warning",
                    message=f"Variable used but not declared as required: {var}"
                ))
        
        return results
    
    def _validate_performance(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template for performance issues."""
        results = []
        template_source = template.source
        
        # Check for nested loops
        loop_depth = 0
        lines = template_source.split('\n')
        for i, line in enumerate(lines, 1):
            if '{% for' in line:
                loop_depth += 1
                if loop_depth > 2:
                    results.append(ValidationResult(
                        rule_name="nested_loops",
                        rule_type="performance",
                        severity="warning",
                        message=f"Deeply nested loop detected at line {i}",
                        line_number=i
                    ))
            elif '{% endfor' in line:
                loop_depth = max(0, loop_depth - 1)
        
        # Check for large templates
        if len(template_source) > 10000:
            results.append(ValidationResult(
                rule_name="template_size",
                rule_type="performance",
                severity="warning",
                message="Template is very large, consider breaking it into smaller parts"
            ))
        
        # Check for complex expressions
        complex_patterns = [
            (r'{{\s*.*\..*\..*\..*}}', 'deep_attribute_access', 'Deep attribute access'),
            (r'{{\s*.*\[.*\]\[.*\]}}', 'nested_indexing', 'Nested indexing'),
        ]
        
        for pattern, rule_name, message in complex_patterns:
            if re.search(pattern, template_source):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="performance",
                    severity="info",
                    message=f"Performance consideration: {message}"
                ))
        
        return results
    
    def _load_validation_rules(self) -> List[ValidationRule]:
        """Load validation rules from configuration."""
        # This could be loaded from a configuration file
        # For now, return default rules
        return [
            ValidationRule(
                rule_type="syntax",
                rule_name="syntax_check",
                description="Check template syntax",
                severity="error",
                enabled=True
            ),
            ValidationRule(
                rule_type="security",
                rule_name="security_check",
                description="Check for security issues",
                severity="error",
                enabled=True
            ),
            ValidationRule(
                rule_type="style",
                rule_name="style_check",
                description="Check coding style",
                severity="warning",
                enabled=True
            ),
            ValidationRule(
                rule_type="metadata",
                rule_name="metadata_check",
                description="Validate metadata",
                severity="error",
                enabled=True
            ),
            ValidationRule(
                rule_type="variables",
                rule_name="variables_check",
                description="Validate template variables",
                severity="warning",
                enabled=True
            ),
            ValidationRule(
                rule_type="performance",
                rule_name="performance_check",
                description="Check for performance issues",
                severity="info",
                enabled=True
            )
        ]
    
    def get_validation_summary(self, template_name: str) -> Dict[str, Any]:
        """
        Get a summary of validation results for a template.
        
        Args:
            template_name: Name of the template
            
        Returns:
            Dictionary with validation summary
        """
        validation_result = self.validate_template(template_name)
        
        return {
            'template_name': template_name,
            'is_valid': validation_result.is_valid,
            'error_count': len(validation_result.errors),
            'warning_count': len(validation_result.warnings),
            'errors': validation_result.errors,
            'warnings': validation_result.warnings,
            'metadata': validation_result.metadata.dict() if validation_result.metadata else None
        }
    
    def validate_all_templates(self) -> Dict[str, Dict[str, Any]]:
        """
        Validate all templates in the repository.
        
        Returns:
            Dictionary mapping template names to validation summaries
        """
        results = {}
        templates = self.template_engine.list_templates()
        
        for template_name in templates:
            results[template_name] = self.get_validation_summary(template_name)
        
        return results 