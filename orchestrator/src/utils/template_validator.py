"""
Template Validator for Orchestrator AI

This module provides comprehensive validation for templates, including syntax checking,
metadata validation, security validation, performance optimization, and usage verification.
"""

import re
import json
import ast
import hashlib
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Set, Union
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from jinja2 import Environment, Template, TemplateError, TemplateSyntaxError
from pydantic import BaseModel, Field, validator
from loguru import logger

from .template_engine import TemplateEngine, TemplateMetadata, TemplateValidationResult


class ValidationSeverity(str, Enum):
    """Validation severity levels."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    CRITICAL = "critical"


class ValidationCategory(str, Enum):
    """Validation categories."""
    SYNTAX = "syntax"
    SECURITY = "security"
    PERFORMANCE = "performance"
    QUALITY = "quality"
    METADATA = "metadata"
    VARIABLES = "variables"
    STRUCTURE = "structure"
    STYLE = "style"
    COMPLIANCE = "compliance"


class ValidationRule(BaseModel):
    """A validation rule for templates."""
    rule_type: str = Field(..., description="Type of validation rule")
    rule_name: str = Field(..., description="Name of the validation rule")
    description: str = Field(..., description="Description of the rule")
    severity: ValidationSeverity = Field(default=ValidationSeverity.ERROR, description="Severity level")
    enabled: bool = Field(default=True, description="Whether the rule is enabled")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Rule parameters")
    category: ValidationCategory = Field(..., description="Validation category")
    version: str = Field(default="1.0.0", description="Rule version")
    tags: List[str] = Field(default_factory=list, description="Rule tags")


class ValidationResult(BaseModel):
    """Result of a single validation check."""
    rule_name: str = Field(..., description="Name of the validation rule")
    rule_type: str = Field(..., description="Type of validation rule")
    severity: ValidationSeverity = Field(..., description="Severity level")
    message: str = Field(..., description="Validation message")
    line_number: Optional[int] = Field(None, description="Line number if applicable")
    column_number: Optional[int] = Field(None, description="Column number if applicable")
    context: Dict[str, Any] = Field(default_factory=dict, description="Additional context")
    suggestion: Optional[str] = Field(None, description="Suggested fix")
    category: ValidationCategory = Field(..., description="Validation category")
    confidence: float = Field(default=1.0, description="Confidence level (0.0-1.0)")
    rule_version: str = Field(default="1.0.0", description="Rule version used")


class TemplateQualityMetrics(BaseModel):
    """Quality metrics for template validation."""
    total_checks: int = Field(..., description="Total number of validation checks")
    passed_checks: int = Field(..., description="Number of passed checks")
    failed_checks: int = Field(..., description="Number of failed checks")
    error_count: int = Field(..., description="Number of errors")
    warning_count: int = Field(..., description="Number of warnings")
    info_count: int = Field(..., description="Number of info messages")
    critical_count: int = Field(..., description="Number of critical issues")
    security_score: float = Field(..., description="Security score (0.0-1.0)")
    performance_score: float = Field(..., description="Performance score (0.0-1.0)")
    quality_score: float = Field(..., description="Overall quality score (0.0-1.0)")
    compliance_score: float = Field(..., description="Compliance score (0.0-1.0)")
    validation_duration: float = Field(..., description="Validation duration in seconds")
    cache_hit: bool = Field(default=False, description="Whether result was from cache")


class TemplateVersionInfo(BaseModel):
    """Version information for templates."""
    current_version: str = Field(..., description="Current template version")
    previous_version: Optional[str] = Field(None, description="Previous version")
    version_history: List[str] = Field(default_factory=list, description="Version history")
    last_validated: datetime = Field(default_factory=datetime.now, description="Last validation timestamp")
    validation_changes: Dict[str, Any] = Field(default_factory=dict, description="Changes since last validation")
    breaking_changes: List[str] = Field(default_factory=list, description="Breaking changes")
    deprecation_warnings: List[str] = Field(default_factory=list, description="Deprecation warnings")


class TemplateValidator:
    """
    Comprehensive template validator for Orchestrator AI.
    
    Validates templates for syntax, metadata, security, performance, and best practices.
    Includes advanced features like caching, versioning, and quality metrics.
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
        self.compliance_patterns = self._load_compliance_patterns()
        
        # Create a minimal Jinja2 environment for validation
        self.jinja_env = Environment(
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True
        )
        
        # Enhanced caching for validation results
        self._validation_cache: Dict[str, Tuple[datetime, List[ValidationResult], TemplateQualityMetrics]] = {}
        self._cache_ttl = 300  # 5 minutes
        self._cache_stats = {
            'hits': 0,
            'misses': 0,
            'evictions': 0
        }
        
        # Version tracking
        self._version_cache: Dict[str, TemplateVersionInfo] = {}
        
        # Performance monitoring
        self._validation_times: Dict[str, List[float]] = {}
        self._rule_performance: Dict[str, List[float]] = {}
    
    def validate_template(self, template_name: str, force_refresh: bool = False, 
                         include_metrics: bool = True) -> TemplateValidationResult:
        """
        Perform comprehensive validation of a template.
        
        Args:
            template_name: Name of the template to validate
            force_refresh: Force refresh of cached validation results
            include_metrics: Whether to include quality metrics
            
        Returns:
            TemplateValidationResult with validation status
        """
        start_time = datetime.now()
        
        # Check cache first
        if not force_refresh and template_name in self._validation_cache:
            cache_time, cached_results, cached_metrics = self._validation_cache[template_name]
            if (datetime.now() - cache_time).seconds < self._cache_ttl:
                self._cache_stats['hits'] += 1
                if include_metrics:
                    cached_metrics.cache_hit = True
                    cached_metrics.validation_duration = (datetime.now() - start_time).total_seconds()
                return self._build_validation_result(cached_results, cached_metrics)
        
        self._cache_stats['misses'] += 1
        
        errors = []
        warnings = []
        metadata = None
        validation_results = []
        quality_metrics = None
        
        try:
            # Get template and metadata
            template = self.template_engine.get_template(template_name)
            metadata = self.template_engine.metadata_cache.get(template_name)
            
            # Perform all validation checks
            validation_results = self._perform_validation_checks(template_name, template, metadata)
            
            # Calculate quality metrics
            if include_metrics:
                quality_metrics = self._calculate_quality_metrics(validation_results, start_time)
            
            # Cache results
            self._validation_cache[template_name] = (datetime.now(), validation_results, quality_metrics)
            
            # Update version tracking
            self._update_version_info(template_name, validation_results, metadata)
            
            # Categorize results
            for result in validation_results:
                if result.severity == ValidationSeverity.ERROR:
                    errors.append(result.message)
                elif result.severity == ValidationSeverity.WARNING:
                    warnings.append(result.message)
            
            # Check if template is valid (no errors)
            is_valid = len(errors) == 0
            
        except Exception as e:
            errors.append(f"Validation failed: {e}")
            is_valid = False
            validation_results = [ValidationResult(
                rule_name="validation_error",
                rule_type="system",
                severity=ValidationSeverity.ERROR,
                message=f"Validation failed: {e}",
                category=ValidationCategory.SYNTAX
            )]
        
        return TemplateValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            metadata=metadata
        )
    
    def validate_template_content(self, content: str, metadata: Optional[TemplateMetadata] = None,
                                include_metrics: bool = True) -> List[ValidationResult]:
        """
        Validate template content without requiring it to be saved.
        
        Args:
            content: Template content to validate
            metadata: Optional template metadata
            include_metrics: Whether to include quality metrics
            
        Returns:
            List of validation results
        """
        start_time = datetime.now()
        
        try:
            # Parse template
            template = self.jinja_env.from_string(content)
            
            # Perform validation checks
            results = self._perform_validation_checks("inline", template, metadata)
            
            # Calculate quality metrics if requested
            if include_metrics:
                quality_metrics = self._calculate_quality_metrics(results, start_time)
                logger.info(f"Template validation completed in {quality_metrics.validation_duration:.3f}s")
            
            return results
            
        except Exception as e:
            return [ValidationResult(
                rule_name="template_parsing",
                rule_type="syntax",
                severity=ValidationSeverity.ERROR,
                message=f"Failed to parse template: {e}",
                category=ValidationCategory.SYNTAX
            )]
    
    def _perform_validation_checks(self, template_name: str, template: Template, 
                                 metadata: Optional[TemplateMetadata]) -> List[ValidationResult]:
        """Perform all validation checks on a template."""
        results = []
        
        # Execute validation rules based on category
        validation_categories = [
            (ValidationCategory.SYNTAX, self._validate_syntax),
            (ValidationCategory.SECURITY, self._validate_security),
            (ValidationCategory.PERFORMANCE, self._validate_performance),
            (ValidationCategory.QUALITY, self._validate_code_quality),
            (ValidationCategory.STRUCTURE, self._validate_template_structure),
            (ValidationCategory.COMPLIANCE, self._validate_compliance),
            (ValidationCategory.STYLE, self._validate_best_practices),
        ]
        
        for category, validation_func in validation_categories:
            try:
                category_results = validation_func(template_name, template)
                results.extend(category_results)
            except Exception as e:
                logger.error(f"Error in {category} validation: {e}")
                results.append(ValidationResult(
                    rule_name=f"{category}_validation_error",
                    rule_type="system",
                    severity=ValidationSeverity.ERROR,
                    message=f"Validation error in {category}: {e}",
                    category=category
                ))
        
        # Metadata validation
        if metadata:
            try:
                results.extend(self._validate_metadata(template_name, metadata))
            except Exception as e:
                logger.error(f"Error in metadata validation: {e}")
                results.append(ValidationResult(
                    rule_name="metadata_validation_error",
                    rule_type="system",
                    severity=ValidationSeverity.ERROR,
                    message=f"Metadata validation error: {e}",
                    category=ValidationCategory.METADATA
                ))
        
        # Variable validation
        try:
            results.extend(self._validate_variables(template_name, template, metadata))
        except Exception as e:
            logger.error(f"Error in variable validation: {e}")
            results.append(ValidationResult(
                rule_name="variable_validation_error",
                rule_type="system",
                severity=ValidationSeverity.ERROR,
                message=f"Variable validation error: {e}",
                category=ValidationCategory.VARIABLES
            ))
        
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
                severity=ValidationSeverity.ERROR,
                message=f"Syntax error: {e.message}",
                line_number=e.lineno,
                column_number=getattr(e, 'lineno', None),
                suggestion="Check Jinja2 syntax and ensure all blocks are properly closed",
                category=ValidationCategory.SYNTAX,
                confidence=1.0
            ))
            
        except Exception as e:
            results.append(ValidationResult(
                rule_name="syntax_check",
                rule_type="syntax",
                severity=ValidationSeverity.ERROR,
                message=f"Template syntax error: {e}",
                suggestion="Review template structure and variable usage",
                category=ValidationCategory.SYNTAX,
                confidence=0.8
            ))
        
        return results
    
    def _validate_security(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template for security issues."""
        results = []
        template_source = template.source
        
        # Enhanced security pattern checking
        for pattern, rule_name, message, severity in self.security_patterns:
            matches = re.finditer(pattern, template_source, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                line_number = template_source[:match.start()].count('\n') + 1
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="security",
                    severity=ValidationSeverity(severity),
                    message=f"Security issue: {message}",
                    line_number=line_number,
                    suggestion="Review and remove potentially dangerous code patterns",
                    category=ValidationCategory.SECURITY,
                    confidence=0.9
                ))
        
        # Advanced SQL injection detection
        sql_patterns = [
            (r'{{\s*.*\.execute\(.*}}', 'sql_execution', 'Direct SQL execution detected'),
            (r'{{\s*.*\.raw\(.*}}', 'raw_sql', 'Raw SQL query detected'),
            (r'{{\s*.*\.query\(.*}}', 'sql_query', 'SQL query construction detected'),
            (r'{{\s*.*\.cursor\(.*}}', 'cursor_usage', 'Database cursor usage detected'),
            (r'{{\s*.*\.connection\(.*}}', 'connection_usage', 'Database connection usage detected'),
        ]
        
        for pattern, rule_name, message in sql_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="security",
                    severity=ValidationSeverity.WARNING,
                    message=f"Security warning: {message}",
                    suggestion="Use parameterized queries to prevent SQL injection",
                    category=ValidationCategory.SECURITY,
                    confidence=0.8
                ))
        
        # Enhanced XSS vulnerability detection
        xss_patterns = [
            (r'{{\s*.*\|safe\s*}}', 'xss_safe_filter', 'Unsafe content rendering'),
            (r'<script[^>]*>{{.*}}</script>', 'xss_script_injection', 'Script injection detected'),
            (r'<iframe[^>]*>{{.*}}</iframe>', 'xss_iframe_injection', 'Iframe injection detected'),
            (r'on\w+\s*=\s*["\']{{.*}}["\']', 'xss_event_handler', 'Event handler injection detected'),
            (r'javascript:{{.*}}', 'xss_javascript_protocol', 'JavaScript protocol injection detected'),
        ]
        
        for pattern, rule_name, message in xss_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="security",
                    severity=ValidationSeverity.ERROR,
                    message=f"XSS vulnerability: {message}",
                    suggestion="Sanitize user input and avoid rendering raw HTML",
                    category=ValidationCategory.SECURITY,
                    confidence=0.9
                ))
        
        # Command injection detection
        cmd_patterns = [
            (r'{{\s*.*\.system\(.*}}', 'system_call', 'System command execution detected'),
            (r'{{\s*.*\.popen\(.*}}', 'popen_call', 'Process execution detected'),
            (r'{{\s*.*\.subprocess\(.*}}', 'subprocess_call', 'Subprocess execution detected'),
        ]
        
        for pattern, rule_name, message in cmd_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="security",
                    severity=ValidationSeverity.CRITICAL,
                    message=f"Command injection risk: {message}",
                    suggestion="Avoid executing system commands in templates",
                    category=ValidationCategory.SECURITY,
                    confidence=1.0
                ))
        
        return results
    
    def _validate_compliance(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template for compliance issues."""
        results = []
        template_source = template.source
        
        # GDPR compliance checks
        gdpr_patterns = [
            (r'{{\s*.*personal.*data.*}}', 'gdpr_personal_data', 'Personal data handling detected'),
            (r'{{\s*.*email.*}}', 'gdpr_email', 'Email data processing detected'),
            (r'{{\s*.*phone.*}}', 'gdpr_phone', 'Phone number processing detected'),
            (r'{{\s*.*address.*}}', 'gdpr_address', 'Address data processing detected'),
        ]
        
        for pattern, rule_name, message in gdpr_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="compliance",
                    severity=ValidationSeverity.WARNING,
                    message=f"Compliance consideration: {message}",
                    suggestion="Ensure GDPR compliance for personal data processing",
                    category=ValidationCategory.COMPLIANCE,
                    confidence=0.7
                ))
        
        # Accessibility compliance
        accessibility_patterns = [
            (r'<img[^>]*>(?!.*alt=)', 'accessibility_alt_missing', 'Image missing alt attribute'),
            (r'<button[^>]*>(?!.*aria-label=)', 'accessibility_button_label', 'Button missing aria-label'),
            (r'<input[^>]*>(?!.*aria-label=)', 'accessibility_input_label', 'Input missing aria-label'),
        ]
        
        for pattern, rule_name, message in accessibility_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="compliance",
                    severity=ValidationSeverity.WARNING,
                    message=f"Accessibility issue: {message}",
                    suggestion="Add appropriate accessibility attributes",
                    category=ValidationCategory.COMPLIANCE,
                    confidence=0.8
                ))
        
        return results
    
    def _validate_performance(self, template_name: str, template: Template) -> List[ValidationResult]:
        """Validate template for performance issues."""
        results = []
        template_source = template.source
        
        # Enhanced nested loop detection
        loop_depth = 0
        lines = template_source.split('\n')
        for i, line in enumerate(lines, 1):
            if '{% for' in line:
                loop_depth += 1
                if loop_depth > 2:
                    results.append(ValidationResult(
                        rule_name="nested_loops",
                        rule_type="performance",
                        severity=ValidationSeverity.WARNING,
                        message=f"Deeply nested loop detected at line {i}",
                        line_number=i,
                        suggestion="Consider refactoring to reduce loop nesting",
                        category=ValidationCategory.PERFORMANCE,
                        confidence=0.8
                    ))
            elif '{% endfor' in line:
                loop_depth = max(0, loop_depth - 1)
        
        # Template size optimization
        if len(template_source) > 10000:
            results.append(ValidationResult(
                rule_name="template_size",
                rule_type="performance",
                severity=ValidationSeverity.WARNING,
                message="Template is very large, consider breaking it into smaller parts",
                suggestion="Split large templates into smaller, reusable components",
                category=ValidationCategory.PERFORMANCE,
                confidence=0.9
            ))
        
        # Complex expression detection
        for pattern, rule_name, message in self.performance_patterns:
            if re.search(pattern, template_source):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="performance",
                    severity=ValidationSeverity.INFO,
                    message=f"Performance consideration: {message}",
                    suggestion="Consider simplifying complex expressions",
                    category=ValidationCategory.PERFORMANCE,
                    confidence=0.7
                ))
        
        # Redundant operations detection
        redundant_patterns = [
            (r'{{\s*.*\|length\s*}}.*{{\s*.*\|length\s*}}', 'redundant_length', 'Redundant length calculations'),
            (r'{%\s*if\s+.*%}.*{%\s*if\s+.*%}', 'nested_conditions', 'Nested conditions that could be simplified'),
            (r'{{\s*.*\|default\s*}}.*{{\s*.*\|default\s*}}', 'redundant_defaults', 'Redundant default values'),
        ]
        
        for pattern, rule_name, message in redundant_patterns:
            if re.search(pattern, template_source, re.DOTALL):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="performance",
                    severity=ValidationSeverity.INFO,
                    message=f"Performance optimization: {message}",
                    suggestion="Consider combining or simplifying conditions",
                    category=ValidationCategory.PERFORMANCE,
                    confidence=0.6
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
                    severity=ValidationSeverity.WARNING,
                    message=f"Line {i} is too long ({len(line)} characters)",
                    line_number=i,
                    suggestion="Break long lines for better readability",
                    category=ValidationCategory.STYLE,
                    confidence=0.8
                ))
        
        # Check for proper indentation
        for i, line in enumerate(lines, 1):
            if line.strip() and not line.startswith(' ') and not line.startswith('\t'):
                # Check if this should be indented
                if any(keyword in line for keyword in ['{% if', '{% for', '{% block', '{% macro']):
                    results.append(ValidationResult(
                        rule_name="indentation",
                        rule_type="style",
                        severity=ValidationSeverity.WARNING,
                        message=f"Line {i} should be properly indented",
                        line_number=i,
                        suggestion="Use consistent indentation (4 spaces recommended)",
                        category=ValidationCategory.STYLE,
                        confidence=0.7
                    ))
        
        # Check for unused variables
        used_vars = set(re.findall(r'{{\s*(\w+)\s*}}', template_source))
        declared_vars = set(re.findall(r'{%\s*set\s+(\w+)\s*=', template_source))
        
        unused_declared = declared_vars - used_vars
        for var in unused_declared:
            results.append(ValidationResult(
                rule_name="unused_variable",
                rule_type="style",
                severity=ValidationSeverity.WARNING,
                message=f"Unused variable declared: {var}",
                suggestion="Remove unused variable declarations",
                category=ValidationCategory.STYLE,
                confidence=0.9
            ))
        
        # Check for hardcoded values
        hardcoded_patterns = [
            (r'{{\s*["\'](?:password|secret|key|token)["\']\s*}}', 'hardcoded_secrets', 'Hardcoded secret detected'),
            (r'{{\s*\d{4,}\s*}}', 'hardcoded_numbers', 'Large hardcoded number detected'),
            (r'{{\s*["\'](?:localhost|127\.0\.0\.1)["\']\s*}}', 'hardcoded_localhost', 'Hardcoded localhost detected'),
            (r'{{\s*["\'](?:admin|root)["\']\s*}}', 'hardcoded_admin', 'Hardcoded admin credentials detected'),
        ]
        
        for pattern, rule_name, message in hardcoded_patterns:
            if re.search(pattern, template_source, re.IGNORECASE):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="style",
                    severity=ValidationSeverity.WARNING,
                    message=f"Best practice issue: {message}",
                    suggestion="Use variables or configuration for dynamic values",
                    category=ValidationCategory.STYLE,
                    confidence=0.8
                ))
        
        # Check for consistent naming conventions
        naming_patterns = [
            (r'{{\s*([A-Z][a-z]+[A-Z][a-z]*)\s*}}', 'camel_case_variable', 'CamelCase variable detected'),
            (r'{{\s*([a-z]+_[a-z]+_[a-z]+)\s*}}', 'snake_case_variable', 'snake_case variable detected'),
        ]
        
        for pattern, rule_name, message in naming_patterns:
            matches = re.finditer(pattern, template_source)
            for match in matches:
                var_name = match.group(1)
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="style",
                    severity=ValidationSeverity.INFO,
                    message=f"Style consideration: {message} - {var_name}",
                    suggestion="Use consistent naming conventions throughout the template",
                    category=ValidationCategory.STYLE,
                    confidence=0.6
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
                    rule_type="quality",
                    severity=ValidationSeverity.INFO,
                    message=f"Code quality: {message}",
                    suggestion="Use consistent spacing around template expressions",
                    category=ValidationCategory.QUALITY,
                    confidence=0.8
                ))
        
        # Check for meaningful variable names
        var_pattern = r'{{\s*(\w+)\s*}}'
        for match in re.finditer(var_pattern, template_source):
            var_name = match.group(1)
            if len(var_name) < 2 or var_name in ['x', 'y', 'z', 'i', 'j', 'k']:
                results.append(ValidationResult(
                    rule_name="variable_naming",
                    rule_type="quality",
                    severity=ValidationSeverity.WARNING,
                    message=f"Variable name is too short or generic: {var_name}",
                    suggestion="Use descriptive variable names",
                    category=ValidationCategory.QUALITY,
                    confidence=0.7
                ))
        
        # Check for comments
        if not re.search(r'{#.*#}', template_source):
            results.append(ValidationResult(
                rule_name="documentation",
                rule_type="quality",
                severity=ValidationSeverity.INFO,
                message="Template lacks comments",
                suggestion="Add comments to explain complex template logic",
                category=ValidationCategory.QUALITY,
                confidence=0.6
            ))
        
        # Check for code duplication
        lines = template_source.split('\n')
        line_counts = {}
        for line in lines:
            line = line.strip()
            if line and len(line) > 10:  # Only check meaningful lines
                line_counts[line] = line_counts.get(line, 0) + 1
        
        for line, count in line_counts.items():
            if count > 2:  # More than 2 occurrences
                results.append(ValidationResult(
                    rule_name="code_duplication",
                    rule_type="quality",
                    severity=ValidationSeverity.WARNING,
                    message=f"Code duplication detected: {line[:50]}...",
                    suggestion="Consider extracting duplicated code into macros or includes",
                    category=ValidationCategory.QUALITY,
                    confidence=0.8
                ))
        
        # Check for complex expressions
        complex_patterns = [
            (r'{{\s*.*\..*\..*\..*\..*}}', 'deep_nesting', 'Deeply nested attribute access'),
            (r'{{\s*.*\|.*\|.*\|.*\|.*}}', 'filter_chaining', 'Excessive filter chaining'),
            (r'{%\s*if\s+.*and\s+.*and\s+.*%}', 'complex_condition', 'Complex conditional logic'),
        ]
        
        for pattern, rule_name, message in complex_patterns:
            if re.search(pattern, template_source):
                results.append(ValidationResult(
                    rule_name=rule_name,
                    rule_type="quality",
                    severity=ValidationSeverity.WARNING,
                    message=f"Code quality issue: {message}",
                    suggestion="Simplify complex expressions for better maintainability",
                    category=ValidationCategory.QUALITY,
                    confidence=0.7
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
                severity=ValidationSeverity.ERROR,
                message="Mismatched block tags",
                suggestion="Ensure all blocks have corresponding endblock tags",
                category=ValidationCategory.STRUCTURE,
                confidence=0.9
            ))
        
        # Check for proper macro structure
        macros = re.findall(r'{%\s*macro\s+(\w+)\s*\(', template_source)
        macro_ends = re.findall(r'{%\s*endmacro\s*%}', template_source)
        
        if len(macros) != len(macro_ends):
            results.append(ValidationResult(
                rule_name="macro_structure",
                rule_type="structure",
                severity=ValidationSeverity.ERROR,
                message="Mismatched macro tags",
                suggestion="Ensure all macros have corresponding endmacro tags",
                category=ValidationCategory.STRUCTURE,
                confidence=0.9
            ))
        
        # Check for proper include/import structure
        includes = re.findall(r'{%\s*(?:include|import)\s+["\']([^"\']+)["\']', template_source)
        for include in includes:
            if not include.endswith('.jinja2'):
                results.append(ValidationResult(
                    rule_name="include_format",
                    rule_type="structure",
                    severity=ValidationSeverity.WARNING,
                    message=f"Include file should have .jinja2 extension: {include}",
                    suggestion="Use .jinja2 extension for template files",
                    category=ValidationCategory.STRUCTURE,
                    confidence=0.7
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
                    severity=ValidationSeverity.ERROR,
                    message=f"Missing required metadata field: {field}",
                    suggestion=f"Add the required {field} field to metadata",
                    category=ValidationCategory.METADATA,
                    confidence=0.9
                ))
        
        # Validate complexity
        if metadata.complexity not in ['low', 'medium', 'high']:
            results.append(ValidationResult(
                rule_name="complexity_validation",
                rule_type="metadata",
                severity=ValidationSeverity.ERROR,
                message=f"Invalid complexity value: {metadata.complexity}",
                suggestion="Use one of: low, medium, high",
                category=ValidationCategory.METADATA,
                confidence=0.8
            ))
        
        # Check for reasonable description length
        if len(metadata.description) < 10:
            results.append(ValidationResult(
                rule_name="description_length",
                rule_type="metadata",
                severity=ValidationSeverity.WARNING,
                message="Description is too short",
                suggestion="Provide a more detailed description",
                category=ValidationCategory.METADATA,
                confidence=0.7
            ))
        
        # Validate tags
        if not metadata.tags:
            results.append(ValidationResult(
                rule_name="tags_validation",
                rule_type="metadata",
                severity=ValidationSeverity.WARNING,
                message="No tags specified",
                suggestion="Add relevant tags for better categorization",
                category=ValidationCategory.METADATA,
                confidence=0.6
            ))
        
        # Check version format
        if not re.match(r'^\d+\.\d+\.\d+$', metadata.version):
            results.append(ValidationResult(
                rule_name="version_format",
                rule_type="metadata",
                severity=ValidationSeverity.WARNING,
                message=f"Version format should be semantic (e.g., 1.0.0): {metadata.version}",
                suggestion="Use semantic versioning format (major.minor.patch)",
                category=ValidationCategory.METADATA,
                confidence=0.8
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
                    severity=ValidationSeverity.ERROR,
                    message=f"Missing required variable: {var}",
                    suggestion=f"Add {{{{ {var} }}}} to the template",
                    category=ValidationCategory.VARIABLES,
                    confidence=0.9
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
                    severity=ValidationSeverity.WARNING,
                    message=f"Variable used but not declared as required: {var}",
                    suggestion=f"Add {var} to the required_variables list in metadata",
                    category=ValidationCategory.VARIABLES,
                    confidence=0.7
                ))
        
        # Check for variable naming conventions
        for var in template_vars:
            if not re.match(r'^[a-z_][a-z0-9_]*$', var):
                results.append(ValidationResult(
                    rule_name="variable_naming",
                    rule_type="variables",
                    severity=ValidationSeverity.WARNING,
                    message=f"Variable name should follow snake_case: {var}",
                    suggestion="Use snake_case naming convention for variables",
                    category=ValidationCategory.VARIABLES,
                    confidence=0.8
                ))
        
        return results
    
    def _calculate_quality_metrics(self, validation_results: List[ValidationResult], start_time: datetime) -> TemplateQualityMetrics:
        """Calculate quality metrics from validation results."""
        total_checks = len(validation_results)
        passed_checks = sum(1 for r in validation_results if r.severity in [ValidationSeverity.INFO, ValidationSeverity.WARNING])
        failed_checks = sum(1 for r in validation_results if r.severity == ValidationSeverity.ERROR)
        error_count = sum(1 for r in validation_results if r.severity == ValidationSeverity.ERROR)
        warning_count = sum(1 for r in validation_results if r.severity == ValidationSeverity.WARNING)
        info_count = sum(1 for r in validation_results if r.severity == ValidationSeverity.INFO)
        critical_count = sum(1 for r in validation_results if r.severity == ValidationSeverity.CRITICAL)
        
        # Simple scoring (example)
        security_score = 1.0 - (critical_count / total_checks) if total_checks > 0 else 0.0
        performance_score = 1.0 - (failed_checks / total_checks) if total_checks > 0 else 0.0
        quality_score = 1.0 - (failed_checks / total_checks) if total_checks > 0 else 0.0
        compliance_score = 1.0 - (failed_checks / total_checks) if total_checks > 0 else 0.0
        
        return TemplateQualityMetrics(
            total_checks=total_checks,
            passed_checks=passed_checks,
            failed_checks=failed_checks,
            error_count=error_count,
            warning_count=warning_count,
            info_count=info_count,
            critical_count=critical_count,
            security_score=security_score,
            performance_score=performance_score,
            quality_score=quality_score,
            compliance_score=compliance_score,
            validation_duration=(datetime.now() - start_time).total_seconds()
        )
    
    def _update_version_info(self, template_name: str, validation_results: List[ValidationResult], 
                             metadata: Optional[TemplateMetadata]) -> None:
        """Update version information for a template."""
        current_version = metadata.version if metadata else "N/A"
        last_validated = datetime.now()
        
        if template_name in self._version_cache:
            version_info = self._version_cache[template_name]
            version_info.previous_version = version_info.current_version
            version_info.current_version = current_version
            version_info.version_history.append(current_version)
            version_info.last_validated = last_validated
            
            # Check for breaking changes
            if version_info.previous_version:
                if current_version.split('.')[0] != version_info.previous_version.split('.')[0]:
                    version_info.breaking_changes.append(f"Major version change from {version_info.previous_version} to {current_version}")
                elif current_version.split('.')[1] != version_info.previous_version.split('.')[1]:
                    version_info.breaking_changes.append(f"Minor version change from {version_info.previous_version} to {current_version}")
                elif current_version.split('.')[2] != version_info.previous_version.split('.')[2]:
                    version_info.breaking_changes.append(f"Patch version change from {version_info.previous_version} to {current_version}")
            
            # Check for deprecation warnings
            for result in validation_results:
                if result.severity == ValidationSeverity.WARNING and result.category == ValidationCategory.COMPLIANCE:
                    version_info.deprecation_warnings.append(result.message)
        
        else:
            self._version_cache[template_name] = TemplateVersionInfo(
                current_version=current_version,
                previous_version=None,
                version_history=[current_version],
                last_validated=last_validated,
                validation_changes={},
                breaking_changes=[],
                deprecation_warnings=[]
            )
    
    def _build_validation_result(self, validation_results: List[ValidationResult], 
                                 quality_metrics: Optional[TemplateQualityMetrics] = None) -> TemplateValidationResult:
        """Build TemplateValidationResult from validation results."""
        errors = [r.message for r in validation_results if r.severity == ValidationSeverity.ERROR]
        warnings = [r.message for r in validation_results if r.severity == ValidationSeverity.WARNING]
        
        # Convert quality_metrics to dict if provided
        quality_metrics_dict = None
        if quality_metrics:
            quality_metrics_dict = quality_metrics.dict()
        
        return TemplateValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            metadata=None,  # This would need to be passed separately
            quality_metrics=quality_metrics_dict
        )
    
    def _load_validation_rules(self) -> List[ValidationRule]:
        """Load validation rules from configuration."""
        return [
            ValidationRule(
                rule_type="syntax",
                rule_name="syntax_check",
                description="Check template syntax",
                severity=ValidationSeverity.ERROR,
                enabled=True,
                category=ValidationCategory.SYNTAX,
                version="1.0.0",
                tags=["basic", "syntax"]
            ),
            ValidationRule(
                rule_type="security",
                rule_name="security_check",
                description="Check for security issues",
                severity=ValidationSeverity.ERROR,
                enabled=True,
                category=ValidationCategory.SECURITY,
                version="1.0.0",
                tags=["security", "injection"]
            ),
            ValidationRule(
                rule_type="style",
                rule_name="style_check",
                description="Check coding style",
                severity=ValidationSeverity.WARNING,
                enabled=True,
                category=ValidationCategory.STYLE,
                version="1.0.0",
                tags=["best_practice", "code_quality"]
            ),
            ValidationRule(
                rule_type="metadata",
                rule_name="metadata_check",
                description="Validate metadata",
                severity=ValidationSeverity.ERROR,
                enabled=True,
                category=ValidationCategory.METADATA,
                version="1.0.0",
                tags=["metadata", "versioning"]
            ),
            ValidationRule(
                rule_type="variables",
                rule_name="variables_check",
                description="Validate template variables",
                severity=ValidationSeverity.WARNING,
                enabled=True,
                category=ValidationCategory.VARIABLES,
                version="1.0.0",
                tags=["variables", "required"]
            ),
            ValidationRule(
                rule_type="performance",
                rule_name="performance_check",
                description="Check for performance issues",
                severity=ValidationSeverity.INFO,
                enabled=True,
                category=ValidationCategory.PERFORMANCE,
                version="1.0.0",
                tags=["performance", "optimization"]
            ),
            ValidationRule(
                rule_type="quality",
                rule_name="quality_check",
                description="Check code quality",
                severity=ValidationSeverity.INFO,
                enabled=True,
                category=ValidationCategory.QUALITY,
                version="1.0.0",
                tags=["code_quality", "style"]
            ),
            ValidationRule(
                rule_type="structure",
                rule_name="structure_check",
                description="Check template structure",
                severity=ValidationSeverity.ERROR,
                enabled=True,
                category=ValidationCategory.STRUCTURE,
                version="1.0.0",
                tags=["template_structure", "block"]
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
    
    def _load_compliance_patterns(self) -> List[Tuple[str, str, str]]:
        """Load compliance patterns for validation."""
        return [
            (r'{{\s*.*personal.*data.*}}', 'gdpr_personal_data', 'Personal data handling detected'),
            (r'{{\s*.*email.*}}', 'gdpr_email', 'Email data processing detected'),
            (r'{{\s*.*phone.*}}', 'gdpr_phone', 'Phone number processing detected'),
            (r'{{\s*.*address.*}}', 'gdpr_address', 'Address data processing detected'),
            (r'<img[^>]*>(?!.*alt=)', 'accessibility_alt_missing', 'Image missing alt attribute'),
            (r'<button[^>]*>(?!.*aria-label=)', 'accessibility_button_label', 'Button missing aria-label'),
            (r'<input[^>]*>(?!.*aria-label=)', 'accessibility_input_label', 'Input missing aria-label'),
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
            'metadata': validation_result.metadata.dict() if validation_result.metadata else None,
            'quality_metrics': validation_result.quality_metrics.dict() if validation_result.quality_metrics else None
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
        self._version_cache.clear()
        self._cache_stats = {
            'hits': 0,
            'misses': 0,
            'evictions': 0
        }
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            'cache_size': len(self._validation_cache),
            'cache_ttl': self._cache_ttl,
            'cached_templates': list(self._validation_cache.keys()),
            'cache_hits': self._cache_stats['hits'],
            'cache_misses': self._cache_stats['misses'],
            'cache_evictions': self._cache_stats['evictions']
        } 
    
    def get_template_version_info(self, template_name: str) -> Optional[TemplateVersionInfo]:
        """
        Get version information for a template.
        
        Args:
            template_name: Name of the template
            
        Returns:
            TemplateVersionInfo if available, None otherwise
        """
        return self._version_cache.get(template_name)
    
    def get_quality_metrics(self, template_name: str) -> Optional[TemplateQualityMetrics]:
        """
        Get quality metrics for a template.
        
        Args:
            template_name: Name of the template
            
        Returns:
            TemplateQualityMetrics if available, None otherwise
        """
        if template_name in self._validation_cache:
            _, _, metrics = self._validation_cache[template_name]
            return metrics
        return None
    
    def get_validation_performance_stats(self) -> Dict[str, Any]:
        """
        Get validation performance statistics.
        
        Returns:
            Dictionary with performance statistics
        """
        stats = {
            'total_validations': sum(len(times) for times in self._validation_times.values()),
            'average_validation_time': 0.0,
            'slowest_template': None,
            'fastest_template': None,
            'rule_performance': {}
        }
        
        if self._validation_times:
            all_times = []
            for template_name, times in self._validation_times.items():
                all_times.extend(times)
                avg_time = sum(times) / len(times)
                if not stats['slowest_template'] or avg_time > stats['slowest_template'][1]:
                    stats['slowest_template'] = (template_name, avg_time)
                if not stats['fastest_template'] or avg_time < stats['fastest_template'][1]:
                    stats['fastest_template'] = (template_name, avg_time)
            
            if all_times:
                stats['average_validation_time'] = sum(all_times) / len(all_times)
        
        # Rule performance statistics
        for rule_name, times in self._rule_performance.items():
            if times:
                stats['rule_performance'][rule_name] = {
                    'average_time': sum(times) / len(times),
                    'total_executions': len(times),
                    'min_time': min(times),
                    'max_time': max(times)
                }
        
        return stats
    
    def optimize_cache(self, max_size: int = 100) -> Dict[str, Any]:
        """
        Optimize the validation cache by removing least recently used entries.
        
        Args:
            max_size: Maximum number of cached entries
            
        Returns:
            Dictionary with optimization results
        """
        if len(self._validation_cache) <= max_size:
            return {
                'optimized': False,
                'cache_size': len(self._validation_cache),
                'evicted': 0
            }
        
        # Sort by access time (oldest first)
        sorted_cache = sorted(
            self._validation_cache.items(),
            key=lambda x: x[1][0]  # Sort by timestamp
        )
        
        # Remove oldest entries
        to_remove = len(sorted_cache) - max_size
        for i in range(to_remove):
            template_name, _ = sorted_cache[i]
            del self._validation_cache[template_name]
            self._cache_stats['evictions'] += 1
        
        return {
            'optimized': True,
            'cache_size': len(self._validation_cache),
            'evicted': to_remove
        }
    
    def export_validation_report(self, template_name: str, format: str = "json") -> str:
        """
        Export a comprehensive validation report for a template.
        
        Args:
            template_name: Name of the template
            format: Export format ("json" or "markdown")
            
        Returns:
            Validation report as string
        """
        validation_result = self.validate_template(template_name, include_metrics=True)
        version_info = self.get_template_version_info(template_name)
        quality_metrics = self.get_quality_metrics(template_name)
        
        if format.lower() == "json":
            report = {
                'template_name': template_name,
                'validation_result': validation_result.dict(),
                'version_info': version_info.dict() if version_info else None,
                'quality_metrics': quality_metrics.dict() if quality_metrics else None,
                'timestamp': datetime.now().isoformat()
            }
            return json.dumps(report, indent=2)
        
        elif format.lower() == "markdown":
            report_lines = [
                f"# Template Validation Report: {template_name}",
                f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                "",
                "## Validation Summary",
                f"- **Status:** {'✅ Valid' if validation_result.is_valid else '❌ Invalid'}",
                f"- **Errors:** {len(validation_result.errors)}",
                f"- **Warnings:** {len(validation_result.warnings)}",
                ""
            ]
            
            if quality_metrics:
                report_lines.extend([
                    "## Quality Metrics",
                    f"- **Security Score:** {quality_metrics.security_score:.2%}",
                    f"- **Performance Score:** {quality_metrics.performance_score:.2%}",
                    f"- **Quality Score:** {quality_metrics.quality_score:.2%}",
                    f"- **Compliance Score:** {quality_metrics.compliance_score:.2%}",
                    f"- **Validation Duration:** {quality_metrics.validation_duration:.3f}s",
                    ""
                ])
            
            if version_info:
                report_lines.extend([
                    "## Version Information",
                    f"- **Current Version:** {version_info.current_version}",
                    f"- **Previous Version:** {version_info.previous_version or 'N/A'}",
                    f"- **Last Validated:** {version_info.last_validated.strftime('%Y-%m-%d %H:%M:%S')}",
                    ""
                ])
            
            if validation_result.errors:
                report_lines.extend([
                    "## Errors",
                    ""
                ])
                for error in validation_result.errors:
                    report_lines.append(f"- ❌ {error}")
                report_lines.append("")
            
            if validation_result.warnings:
                report_lines.extend([
                    "## Warnings",
                    ""
                ])
                for warning in validation_result.warnings:
                    report_lines.append(f"- ⚠️ {warning}")
                report_lines.append("")
            
            return "\n".join(report_lines)
        
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def validate_template_batch(self, template_names: List[str], 
                              max_concurrent: int = 5) -> Dict[str, TemplateValidationResult]:
        """
        Validate multiple templates concurrently.
        
        Args:
            template_names: List of template names to validate
            max_concurrent: Maximum number of concurrent validations
            
        Returns:
            Dictionary mapping template names to validation results
        """
        results = {}
        
        async def validate_single(template_name: str) -> Tuple[str, TemplateValidationResult]:
            # Simulate async validation (in real implementation, this would be async)
            result = self.validate_template(template_name, include_metrics=True)
            return template_name, result
        
        # For now, run sequentially (can be enhanced with asyncio)
        for template_name in template_names:
            try:
                result = self.validate_template(template_name, include_metrics=True)
                results[template_name] = result
            except Exception as e:
                logger.error(f"Error validating template {template_name}: {e}")
                results[template_name] = TemplateValidationResult(
                    is_valid=False,
                    errors=[f"Validation failed: {e}"],
                    warnings=[],
                    metadata=None
                )
        
        return results
    
    def get_validation_rules_by_category(self, category: ValidationCategory) -> List[ValidationRule]:
        """
        Get validation rules for a specific category.
        
        Args:
            category: Validation category
            
        Returns:
            List of validation rules for the category
        """
        return [rule for rule in self.validation_rules if rule.category == category]
    
    def enable_validation_rule(self, rule_name: str) -> bool:
        """
        Enable a validation rule.
        
        Args:
            rule_name: Name of the rule to enable
            
        Returns:
            True if rule was found and enabled, False otherwise
        """
        for rule in self.validation_rules:
            if rule.rule_name == rule_name:
                rule.enabled = True
                return True
        return False
    
    def disable_validation_rule(self, rule_name: str) -> bool:
        """
        Disable a validation rule.
        
        Args:
            rule_name: Name of the rule to disable
            
        Returns:
            True if rule was found and disabled, False otherwise
        """
        for rule in self.validation_rules:
            if rule.rule_name == rule_name:
                rule.enabled = False
                return True
        return False
    
    def add_custom_validation_rule(self, rule: ValidationRule) -> None:
        """
        Add a custom validation rule.
        
        Args:
            rule: Custom validation rule to add
        """
        self.validation_rules.append(rule)
    
    def remove_validation_rule(self, rule_name: str) -> bool:
        """
        Remove a validation rule.
        
        Args:
            rule_name: Name of the rule to remove
            
        Returns:
            True if rule was found and removed, False otherwise
        """
        for i, rule in enumerate(self.validation_rules):
            if rule.rule_name == rule_name:
                del self.validation_rules[i]
                return True
        return False 