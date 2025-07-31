"""
Template Validator for Orchestrator AI

This module provides comprehensive validation for templates, including syntax checking,
metadata validation, and usage verification.
"""

import re
import json
import ast
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Set
from dataclasses import dataclass
from datetime import datetime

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
    suggestion: Optional[str] = Field(None, description="Suggested fix")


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
        self.security_patterns = self._load_security_patterns()
        self.performance_patterns = self._load_performance_patterns()
        
        # Create a minimal Jinja2 environment for validation
        self.jinja_env = Environment(
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True
        )
        
        # Cache for validation results
        self._validation_cache: Dict[str, Tuple[datetime, List[ValidationResult]]] = {}
        self._cache_ttl = 300  # 5 minutes
    
    def validate_template(self, template_name: str, force_refresh: bool = False) -> TemplateValidationResult:
        """
        Perform comprehensive validation of a template.
        
        Args:
            template_name: Name of the template to validate
            force_refresh: Force refresh of cached validation results
            
        Returns:
            TemplateValidationResult with validation status
        """
        # Check cache first
        if not force_refresh and template_name in self._validation_cache:
            cache_time, cached_results = self._validation_cache[template_name]
            if (datetime.now() - cache_time).seconds < self._cache_ttl:
                return self._build_validation_result(cached_results)
        
        errors = []
        warnings = []
        metadata = None
        
        try:
            # Get template and metadata
            template = self.template_engine.get_template(template_name)
            metadata = self.template_engine.metadata_cache.get(template_name)
            
            # Perform all validation checks
            validation_results = self._perform_validation_checks(template_name, template, metadata)
            
            # Cache results
            self._validation_cache[template_name] = (datetime.now(), validation_results)
            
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
        
        # Code quality validation
        results.extend(self._validate_code_quality(template_name, template))
        
        # Template structure validation
        results.extend(self._validate_template_structure(template_name, template))
        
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
                column_number=getattr(e, 'lineno', None),
                suggestion="Check Jinja2 syntax and ensure all blocks are properly closed"
            ))
            
        except Exception as e:
            results.append(ValidationResult(
                rule_name="syntax_check",
                rule_type="syntax",
                severity="error",
                message=f"Template syntax error: {e}",
                suggestion="Review template structure and variable usage"
            ))
        
        return results
    
    def _validate_security(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template for security issues."""
        results = []
        template_source = template.source
        
        # Check for dangerous patterns
        for pattern, rule_name, message, severity in self.security_patterns:
            matches = re.finditer(pattern, template_source, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                line_number = template_source[:match.start()].count('\n') + 1
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="security",
                    severity=severity,
                    message=f"Security issue: {message}",
                    line_number=line_number,
                    suggestion="Review and remove potentially dangerous code patterns"
                ))
        
        # Check for SQL injection patterns
        sql_patterns = [
            (r'{{\s*.*\.execute\(.*}}', 'sql_execution', 'Direct SQL execution detected'),
            (r'{{\s*.*\.raw\(.*}}', 'raw_sql', 'Raw SQL query detected'),
            (r'{{\s*.*\.query\(.*}}', 'sql_query', 'SQL query construction detected'),
        ]
        
        for pattern, rule_name, message in sql_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="security",
                    severity="warning",
                    message=f"Security warning: {message}",
                    suggestion="Use parameterized queries to prevent SQL injection"
                ))
        
        # Check for XSS vulnerabilities
        xss_patterns = [
            (r'{{\s*.*\|safe\s*}}', 'xss_safe_filter', 'Unsafe content rendering'),
            (r'<script[^>]*>{{.*}}</script>', 'xss_script_injection', 'Script injection detected'),
        ]
        
        for pattern, rule_name, message in xss_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="security",
                    severity="error",
                    message=f"XSS vulnerability: {message}",
                    suggestion="Sanitize user input and avoid rendering raw HTML"
                ))
        
        return results
    
    def _validate_best_practices(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template for best practices."""
        results = []
        template_source = template.source
        lines = template_source.split('\n')
        
        # Check for long lines
        for i, line in enumerate(lines, 1):
            if len(line) > 120:
                results.append(ValidationResult(
                    rule_name="line_length",
                    rule_type="style",
                    severity="warning",
                    message=f"Line {i} is too long ({len(line)} characters)",
                    line_number=i,
                    suggestion="Break long lines for better readability"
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
                        line_number=i,
                        suggestion="Use consistent indentation (4 spaces recommended)"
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
                message=f"Unused variable declared: {var}",
                suggestion="Remove unused variable declarations"
            ))
        
        # Check for hardcoded values
        hardcoded_patterns = [
            (r'{{\s*["\'](?:password|secret|key|token)["\']\s*}}', 'hardcoded_secrets', 'Hardcoded secret detected'),
            (r'{{\s*\d{4,}\s*}}', 'hardcoded_numbers', 'Large hardcoded number detected'),
        ]
        
        for pattern, rule_name, message in hardcoded_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="style",
                    severity="warning",
                    message=f"Best practice issue: {message}",
                    suggestion="Use variables or configuration for dynamic values"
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
                    message=f"Missing required metadata field: {field}",
                    suggestion=f"Add the required {field} field to metadata"
                ))
        
        # Validate complexity
        if metadata.complexity not in ['low', 'medium', 'high']:
            results.append(ValidationResult(
                rule_name="complexity_validation",
                rule_type="metadata",
                severity="error",
                message=f"Invalid complexity value: {metadata.complexity}",
                suggestion="Use one of: low, medium, high"
            ))
        
        # Check for reasonable description length
        if len(metadata.description) < 10:
            results.append(ValidationResult(
                rule_name="description_length",
                rule_type="metadata",
                severity="warning",
                message="Description is too short",
                suggestion="Provide a more detailed description"
            ))
        
        # Validate tags
        if not metadata.tags:
            results.append(ValidationResult(
                rule_name="tags_validation",
                rule_type="metadata",
                severity="warning",
                message="No tags specified",
                suggestion="Add relevant tags for better categorization"
            ))
        
        # Check version format
        if not re.match(r'^\d+\.\d+\.\d+$', metadata.version):
            results.append(ValidationResult(
                rule_name="version_format",
                rule_type="metadata",
                severity="warning",
                message=f"Version format should be semantic (e.g., 1.0.0): {metadata.version}",
                suggestion="Use semantic versioning format (major.minor.patch)"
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
                    message=f"Missing required variable: {var}",
                    suggestion=f"Add {{{{ {var} }}}} to the template"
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
                    message=f"Variable used but not declared as required: {var}",
                    suggestion=f"Add {var} to the required_variables list in metadata"
                ))
        
        # Check for variable naming conventions
        for var in template_vars:
            if not re.match(r'^[a-z_][a-z0-9_]*$', var):
                results.append(ValidationResult(
                    rule_name="variable_naming",
                    rule_type="variables",
                    severity="warning",
                    message=f"Variable name should follow snake_case: {var}",
                    suggestion="Use snake_case naming convention for variables"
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
                        line_number=i,
                        suggestion="Consider refactoring to reduce loop nesting"
                    ))
            elif '{% endfor' in line:
                loop_depth = max(0, loop_depth - 1)
        
        # Check for large templates
        if len(template_source) > 10000:
            results.append(ValidationResult(
                rule_name="template_size",
                rule_type="performance",
                severity="warning",
                message="Template is very large, consider breaking it into smaller parts",
                suggestion="Split large templates into smaller, reusable components"
            ))
        
        # Check for complex expressions
        for pattern, rule_name, message in self.performance_patterns:
            if re.search(pattern, template_source):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="performance",
                    severity="info",
                    message=f"Performance consideration: {message}",
                    suggestion="Consider simplifying complex expressions"
                ))
        
        # Check for redundant operations
        redundant_patterns = [
            (r'{{\s*.*\|length\s*}}.*{{\s*.*\|length\s*}}', 'redundant_length', 'Redundant length calculations'),
            (r'{%\s*if\s+.*%}.*{%\s*if\s+.*%}', 'nested_conditions', 'Nested conditions that could be simplified'),
        ]
        
        for pattern, rule_name, message in redundant_patterns:
            if re.search(pattern, template_source, re.DOTALL):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="performance",
                    severity="info",
                    message=f"Performance optimization: {message}",
                    suggestion="Consider combining or simplifying conditions"
                ))
        
        return results
    
    def _validate_code_quality(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template code quality."""
        results = []
        template_source = template.source
        
        # Check for consistent spacing
        spacing_patterns = [
            (r'{{\s*[^}]*\s*}}', 'variable_spacing', 'Inconsistent spacing around variables'),
            (r'{%\s*[^%]*\s*%}', 'block_spacing', 'Inconsistent spacing around blocks'),
        ]
        
        for pattern, rule_name, message in spacing_patterns:
            if re.search(pattern, template_source):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="style",
                    severity="info",
                    message=f"Code quality: {message}",
                    suggestion="Use consistent spacing around template expressions"
                ))
        
        # Check for meaningful variable names
        var_pattern = r'{{\s*(\w+)\s*}}'
        for match in re.finditer(var_pattern, template_source):
            var_name = match.group(1)
            if len(var_name) < 2 or var_name in ['x', 'y', 'z', 'i', 'j', 'k']:
                results.append(ValidationResult(
                    rule_name="variable_naming",
                    rule_type="style",
                    severity="warning",
                    message=f"Variable name is too short or generic: {var_name}",
                    suggestion="Use descriptive variable names"
                ))
        
        # Check for comments
        if not re.search(r'{#.*#}', template_source):
            results.append(ValidationResult(
                rule_name="documentation",
                rule_type="style",
                severity="info",
                message="Template lacks comments",
                suggestion="Add comments to explain complex template logic"
            ))
        
        return results
    
    def _validate_template_structure(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template structure and organization."""
        results = []
        template_source = template.source
        
        # Check for proper block structure
        blocks = re.findall(r'{%\s*block\s+(\w+)\s*%}', template_source)
        block_ends = re.findall(r'{%\s*endblock\s*%}', template_source)
        
        if len(blocks) != len(block_ends):
            results.append(ValidationResult(
                rule_name="block_structure",
                rule_type="structure",
                severity="error",
                message="Mismatched block tags",
                suggestion="Ensure all blocks have corresponding endblock tags"
            ))
        
        # Check for proper macro structure
        macros = re.findall(r'{%\s*macro\s+(\w+)\s*\(', template_source)
        macro_ends = re.findall(r'{%\s*endmacro\s*%}', template_source)
        
        if len(macros) != len(macro_ends):
            results.append(ValidationResult(
                rule_name="macro_structure",
                rule_type="structure",
                severity="error",
                message="Mismatched macro tags",
                suggestion="Ensure all macros have corresponding endmacro tags"
            ))
        
        # Check for proper include/import structure
        includes = re.findall(r'{%\s*(?:include|import)\s+["\']([^"\']+)["\']', template_source)
        for include in includes:
            if not include.endswith('.jinja2'):
                results.append(ValidationResult(
                    rule_name="include_format",
                    rule_type="structure",
                    severity="warning",
                    message=f"Include file should have .jinja2 extension: {include}",
                    suggestion="Use .jinja2 extension for template files"
                ))
        
        return results
    
    def _build_validation_result(self, validation_results: List[ValidationResult]) -> TemplateValidationResult:
        """Build TemplateValidationResult from validation results."""
        errors = [r.message for r in validation_results if r.severity == "error"]
        warnings = [r.message for r in validation_results if r.severity == "warning"]
        
        return TemplateValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            metadata=None  # This would need to be passed separately
        )
    
    def _load_validation_rules(self) -> List[ValidationRule]:
        """Load validation rules from configuration."""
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
            ),
            ValidationRule(
                rule_type="quality",
                rule_name="quality_check",
                description="Check code quality",
                severity="info",
                enabled=True
            ),
            ValidationRule(
                rule_type="structure",
                rule_name="structure_check",
                description="Check template structure",
                severity="error",
                enabled=True
            )
        ]
    
    def _load_security_patterns(self) -> List[Tuple[str, str, str, str]]:
        """Load security patterns for validation."""
        return [
            (r'{{\s*.*\.__class__.*}}', 'class_access', 'Access to __class__ attribute', 'error'),
            (r'{{\s*.*\.__dict__.*}}', 'dict_access', 'Access to __dict__ attribute', 'error'),
            (r'{{\s*.*\.__globals__.*}}', 'globals_access', 'Access to __globals__ attribute', 'error'),
            (r'{{\s*.*\.__builtins__.*}}', 'builtins_access', 'Access to __builtins__ attribute', 'error'),
            (r'{{\s*.*\.__import__.*}}', 'import_access', 'Access to __import__ function', 'error'),
            (r'{{\s*.*\.eval\(.*}}', 'eval_usage', 'Usage of eval function', 'error'),
            (r'{{\s*.*\.exec\(.*}}', 'exec_usage', 'Usage of exec function', 'error'),
            (r'{{\s*.*\.open\(.*}}', 'file_access', 'File system access detected', 'warning'),
            (r'{{\s*.*\.read\(.*}}', 'file_read', 'File read operation detected', 'warning'),
            (r'{{\s*.*\.write\(.*}}', 'file_write', 'File write operation detected', 'warning'),
        ]
    
    def _load_performance_patterns(self) -> List[Tuple[str, str, str]]:
        """Load performance patterns for validation."""
        return [
            (r'{{\s*.*\..*\..*\..*}}', 'deep_attribute_access', 'Deep attribute access'),
            (r'{{\s*.*\[.*\]\[.*\]}}', 'nested_indexing', 'Nested indexing'),
            (r'{{\s*.*\|.*\|.*\|.*}}', 'multiple_filters', 'Multiple filter chaining'),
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
    
    def clear_cache(self) -> None:
        """Clear the validation cache."""
        self._validation_cache.clear()
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            'cache_size': len(self._validation_cache),
            'cache_ttl': self._cache_ttl,
            'cached_templates': list(self._validation_cache.keys())
        } 