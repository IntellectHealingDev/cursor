"""
Tests for Enhanced Template Validation System (Phase C1.3.3)

This module tests the comprehensive template validation enhancements including:
- Security validation
- Performance optimization
- Template caching and optimization
- Template quality metrics
- Template versioning system
"""

import pytest
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

from src.utils.template_validator import (
    TemplateValidator, ValidationSeverity, ValidationCategory,
    ValidationRule, ValidationResult, TemplateQualityMetrics,
    TemplateVersionInfo
)
from src.utils.template_engine import TemplateEngine, TemplateMetadata


class TestTemplateValidationEnhancement:
    """Test enhanced template validation functionality."""
    
    @pytest.fixture
    def template_engine(self):
        """Create template engine for testing."""
        return TemplateEngine(template_dirs=["templates"])
    
    @pytest.fixture
    def validator(self, template_engine):
        """Create template validator for testing."""
        return TemplateValidator(template_engine)
    
    @pytest.fixture
    def sample_template_content(self):
        """Sample template content for testing."""
        return """
        {% set user_name = "test_user" %}
        {% set user_email = "test@example.com" %}
        
        <div class="user-profile">
            <h1>Welcome {{ user_name }}</h1>
            <p>Email: {{ user_email }}</p>
            
            {% if user_name %}
                <p>Hello {{ user_name }}!</p>
            {% endif %}
            
            {% for item in items %}
                <div class="item">
                    <span>{{ item.name }}</span>
                    <span>{{ item.value }}</span>
                </div>
            {% endfor %}
        </div>
        """
    
    @pytest.fixture
    def sample_metadata(self):
        """Sample template metadata for testing."""
        return TemplateMetadata(
            name="test_template",
            version="1.0.0",
            description="A test template for validation",
            category="frontend",
            complexity="medium",
            tags=["test", "validation"],
            validation_rules={
                "required_variables": ["user_name", "user_email", "items"],
                "variable_types": {
                    "user_name": "string",
                    "user_email": "string",
                    "items": "list"
                }
            }
        )
    
    def test_validation_severity_enum(self):
        """Test validation severity enum values."""
        assert ValidationSeverity.ERROR == "error"
        assert ValidationSeverity.WARNING == "warning"
        assert ValidationSeverity.INFO == "info"
        assert ValidationSeverity.CRITICAL == "critical"
    
    def test_validation_category_enum(self):
        """Test validation category enum values."""
        assert ValidationCategory.SYNTAX == "syntax"
        assert ValidationCategory.SECURITY == "security"
        assert ValidationCategory.PERFORMANCE == "performance"
        assert ValidationCategory.QUALITY == "quality"
        assert ValidationCategory.METADATA == "metadata"
        assert ValidationCategory.VARIABLES == "variables"
        assert ValidationCategory.STRUCTURE == "structure"
        assert ValidationCategory.STYLE == "style"
        assert ValidationCategory.COMPLIANCE == "compliance"
    
    def test_validation_rule_creation(self):
        """Test validation rule creation."""
        rule = ValidationRule(
            rule_type="security",
            rule_name="test_rule",
            description="Test validation rule",
            severity=ValidationSeverity.ERROR,
            category=ValidationCategory.SECURITY,
            enabled=True,
            version="1.0.0",
            tags=["test", "security"]
        )
        
        assert rule.rule_name == "test_rule"
        assert rule.severity == ValidationSeverity.ERROR
        assert rule.category == ValidationCategory.SECURITY
        assert rule.enabled is True
    
    def test_validation_result_creation(self):
        """Test validation result creation."""
        result = ValidationResult(
            rule_name="test_rule",
            rule_type="security",
            severity=ValidationSeverity.ERROR,
            message="Test error message",
            line_number=10,
            category=ValidationCategory.SECURITY,
            confidence=0.9,
            suggestion="Fix the issue"
        )
        
        assert result.rule_name == "test_rule"
        assert result.severity == ValidationSeverity.ERROR
        assert result.category == ValidationCategory.SECURITY
        assert result.confidence == 0.9
    
    def test_template_quality_metrics_creation(self):
        """Test template quality metrics creation."""
        metrics = TemplateQualityMetrics(
            total_checks=10,
            passed_checks=8,
            failed_checks=2,
            error_count=1,
            warning_count=1,
            info_count=0,
            critical_count=0,
            security_score=0.9,
            performance_score=0.8,
            quality_score=0.85,
            compliance_score=0.95,
            validation_duration=0.5,
            cache_hit=False
        )
        
        assert metrics.total_checks == 10
        assert metrics.passed_checks == 8
        assert metrics.security_score == 0.9
        assert metrics.validation_duration == 0.5
    
    def test_template_version_info_creation(self):
        """Test template version info creation."""
        version_info = TemplateVersionInfo(
            current_version="1.0.0",
            previous_version="0.9.0",
            version_history=["0.9.0", "1.0.0"],
            last_validated=datetime.now(),
            validation_changes={"added": "new feature"},
            breaking_changes=["API change"],
            deprecation_warnings=["Old method deprecated"]
        )
        
        assert version_info.current_version == "1.0.0"
        assert version_info.previous_version == "0.9.0"
        assert len(version_info.version_history) == 2
        assert len(version_info.breaking_changes) == 1
    
    def test_template_content_validation(self, validator, sample_template_content):
        """Test template content validation."""
        results = validator.validate_template_content(sample_template_content)
        
        # Should have some validation results
        assert len(results) > 0
        
        # Check that results have proper structure
        for result in results:
            assert isinstance(result, ValidationResult)
            assert result.rule_name
            assert result.severity in ValidationSeverity
            assert result.category in ValidationCategory
            assert result.confidence >= 0.0 and result.confidence <= 1.0
    
    def test_security_validation(self, validator):
        """Test security validation patterns."""
        # Test dangerous patterns
        dangerous_template = """
        {{ user.__class__ }}
        {{ user.__dict__ }}
        {{ eval(user_input) }}
        {{ exec(user_code) }}
        """
        
        results = validator.validate_template_content(dangerous_template)
        
        # Should detect security issues
        security_results = [r for r in results if r.category == ValidationCategory.SECURITY]
        assert len(security_results) > 0
        
        # Check for critical security issues
        critical_results = [r for r in security_results if r.severity == ValidationSeverity.CRITICAL]
        assert len(critical_results) > 0
    
    def test_performance_validation(self, validator):
        """Test performance validation."""
        # Test performance issues
        performance_template = """
        {% for item in items %}
            {% for subitem in item.subitems %}
                {% for detail in subitem.details %}
                    {{ detail.value }}
                {% endfor %}
            {% endfor %}
        {% endfor %}
        """
        
        results = validator.validate_template_content(performance_template)
        
        # Should detect performance issues
        performance_results = [r for r in results if r.category == ValidationCategory.PERFORMANCE]
        assert len(performance_results) > 0
    
    def test_compliance_validation(self, validator):
        """Test compliance validation."""
        # Test GDPR compliance
        gdpr_template = """
        {{ user.personal_data }}
        {{ user.email }}
        {{ user.phone_number }}
        {{ user.address }}
        """
        
        results = validator.validate_template_content(gdpr_template)
        
        # Should detect compliance considerations
        compliance_results = [r for r in results if r.category == ValidationCategory.COMPLIANCE]
        assert len(compliance_results) > 0
    
    def test_quality_metrics_calculation(self, validator, sample_template_content):
        """Test quality metrics calculation."""
        results = validator.validate_template_content(sample_template_content, include_metrics=True)
        
        # Get quality metrics from cache
        metrics = validator.get_quality_metrics("inline")
        assert metrics is not None
        
        # Check metrics structure
        assert metrics.total_checks > 0
        assert metrics.security_score >= 0.0 and metrics.security_score <= 1.0
        assert metrics.performance_score >= 0.0 and metrics.performance_score <= 1.0
        assert metrics.quality_score >= 0.0 and metrics.quality_score <= 1.0
        assert metrics.compliance_score >= 0.0 and metrics.compliance_score <= 1.0
    
    def test_caching_functionality(self, validator, sample_template_content):
        """Test caching functionality."""
        # First validation (cache miss)
        results1 = validator.validate_template_content(sample_template_content)
        
        # Second validation (should be cached)
        results2 = validator.validate_template_content(sample_template_content)
        
        # Results should be the same
        assert len(results1) == len(results2)
        
        # Check cache stats
        cache_stats = validator.get_cache_stats()
        assert cache_stats['cache_hits'] >= 0
        assert cache_stats['cache_misses'] >= 0
    
    def test_cache_optimization(self, validator):
        """Test cache optimization."""
        # Add some templates to cache
        for i in range(10):
            template_content = f"Template {i}: {{ variable_{i} }}"
            validator.validate_template_content(template_content)
        
        # Optimize cache
        optimization_result = validator.optimize_cache(max_size=5)
        
        # Should have optimized
        assert optimization_result['optimized'] is True
        assert optimization_result['cache_size'] <= 5
        assert optimization_result['evicted'] > 0
    
    def test_validation_rules_management(self, validator):
        """Test validation rules management."""
        # Get rules by category
        security_rules = validator.get_validation_rules_by_category(ValidationCategory.SECURITY)
        assert len(security_rules) > 0
        
        # Test enabling/disabling rules
        rule_name = security_rules[0].rule_name
        assert validator.disable_validation_rule(rule_name) is True
        assert validator.enable_validation_rule(rule_name) is True
        
        # Test adding custom rule
        custom_rule = ValidationRule(
            rule_type="custom",
            rule_name="custom_rule",
            description="Custom validation rule",
            severity=ValidationSeverity.WARNING,
            category=ValidationCategory.QUALITY
        )
        validator.add_custom_validation_rule(custom_rule)
        
        # Test removing rule
        assert validator.remove_validation_rule("custom_rule") is True
    
    def test_export_validation_report(self, validator, sample_template_content):
        """Test validation report export."""
        # Validate template first
        validator.validate_template_content(sample_template_content)
        
        # Export JSON report
        json_report = validator.export_validation_report("inline", format="json")
        report_data = json.loads(json_report)
        
        assert "template_name" in report_data
        assert "validation_result" in report_data
        assert "timestamp" in report_data
        
        # Export Markdown report
        md_report = validator.export_validation_report("inline", format="markdown")
        assert "# Template Validation Report" in md_report
        assert "Validation Summary" in md_report
    
    def test_batch_validation(self, validator):
        """Test batch validation functionality."""
        templates = [
            "Template 1: {{ var1 }}",
            "Template 2: {{ var2 }}",
            "Template 3: {{ var3 }}"
        ]
        
        # Validate batch
        results = validator.validate_template_batch(templates)
        
        assert len(results) == 3
        for template_name, result in results.items():
            assert isinstance(result.is_valid, bool)
    
    def test_version_tracking(self, validator, sample_template_content, sample_metadata):
        """Test version tracking functionality."""
        # First validation
        validator.validate_template_content(sample_template_content)
        
        # Get version info
        version_info = validator.get_template_version_info("inline")
        assert version_info is not None
        assert version_info.current_version == "N/A"  # No metadata provided
        
        # Second validation with metadata
        validator.validate_template_content(sample_template_content, metadata=sample_metadata)
        
        # Check version info updated
        version_info = validator.get_template_version_info("inline")
        assert version_info.current_version == "1.0.0"
    
    def test_performance_statistics(self, validator, sample_template_content):
        """Test performance statistics."""
        # Run some validations
        for i in range(5):
            validator.validate_template_content(sample_template_content)
        
        # Get performance stats
        stats = validator.get_validation_performance_stats()
        
        assert "total_validations" in stats
        assert "average_validation_time" in stats
        assert "rule_performance" in stats
    
    def test_validation_with_metadata(self, validator, sample_template_content, sample_metadata):
        """Test validation with metadata."""
        results = validator.validate_template_content(sample_template_content, metadata=sample_metadata)
        
        # Should have metadata validation results
        metadata_results = [r for r in results if r.category == ValidationCategory.METADATA]
        assert len(metadata_results) > 0
        
        # Should have variable validation results
        variable_results = [r for r in results if r.category == ValidationCategory.VARIABLES]
        assert len(variable_results) > 0
    
    def test_error_handling(self, validator):
        """Test error handling in validation."""
        # Test with invalid template
        invalid_template = """
        {% if condition %}
            {{ variable
        {% endif %}
        """
        
        results = validator.validate_template_content(invalid_template)
        
        # Should have syntax errors
        syntax_results = [r for r in results if r.category == ValidationCategory.SYNTAX]
        assert len(syntax_results) > 0
    
    def test_validation_categories_coverage(self, validator, sample_template_content):
        """Test that all validation categories are covered."""
        results = validator.validate_template_content(sample_template_content)
        
        categories_found = set(r.category for r in results)
        
        # Should have multiple categories
        assert len(categories_found) > 1
        
        # Should include core categories
        expected_categories = {
            ValidationCategory.SYNTAX,
            ValidationCategory.SECURITY,
            ValidationCategory.PERFORMANCE,
            ValidationCategory.QUALITY,
            ValidationCategory.STYLE
        }
        
        # At least some expected categories should be present
        assert len(categories_found.intersection(expected_categories)) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 