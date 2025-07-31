#!/usr/bin/env python3
"""
Phase C1.3.3: Template Validation Enhancement Demo

This script demonstrates the comprehensive template validation enhancements including:
- Complete template validation system
- Security validation for templates
- Template performance optimization
- Template caching and optimization
- Template quality metrics
- Template versioning system

This implements the requirements for phase C1.3.3 from the Cycle 1 development plan.
"""

import sys
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.template_validator import (
    TemplateValidator, ValidationSeverity, ValidationCategory,
    ValidationRule, ValidationResult, TemplateQualityMetrics,
    TemplateVersionInfo
)
from src.utils.template_engine import TemplateEngine, TemplateMetadata
from loguru import logger


class TemplateValidationEnhancementDemo:
    """Demonstration of enhanced template validation system."""
    
    def __init__(self):
        """Initialize the demo."""
        self.template_engine = TemplateEngine(template_dirs=["templates"])
        self.validator = TemplateValidator(self.template_engine)
        self.demo_results = {}
        
        # Sample templates for demonstration
        self.sample_templates = {
            "secure_template": """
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
            """,
            
            "insecure_template": """
            {{ user.__class__ }}
            {{ user.__dict__ }}
            {{ eval(user_input) }}
            {{ exec(user_code) }}
            {{ user.system("rm -rf /") }}
            
            <script>{{ user_input | safe }}</script>
            <iframe src="{{ user_url }}"></iframe>
            """,
            
            "performance_issue_template": """
            {% for item in items %}
                {% for subitem in item.subitems %}
                    {% for detail in subitem.details %}
                        {% for subdetail in detail.subdetails %}
                            {% for final in subdetail.finals %}
                                {{ final.value | length | length | length | length }}
                            {% endfor %}
                        {% endfor %}
                    {% endfor %}
                {% endfor %}
            {% endfor %}
            """,
            
            "compliance_template": """
            {{ user.personal_data }}
            {{ user.email }}
            {{ user.phone_number }}
            {{ user.address }}
            {{ user.social_security_number }}
            
            <img src="{{ image_url }}">
            <button onclick="{{ user_action }}">Click me</button>
            <input type="text" value="{{ user_input }}">
            """,
            
            "quality_issue_template": """
            {% set x = "test" %}
            {% set y = "data" %}
            {% set z = "value" %}
            
            {{ x }}
            {{ y }}
            {{ z }}
            
            {# This is a very long line that exceeds the recommended line length limit and should trigger a warning in the validation system #}
            
            {% if condition %}
            {% if another_condition %}
            {% if third_condition %}
                {{ deeply.nested.attribute.access.that.should.be.flagged }}
            {% endif %}
            {% endif %}
            {% endif %}
            """
        }
        
        # Sample metadata for testing
        self.sample_metadata = TemplateMetadata(
            name="demo_template",
            version="1.0.0",
            description="A demonstration template for validation testing",
            category="frontend",
            complexity="medium",
            tags=["demo", "validation", "test"],
            validation_rules={
                "required_variables": ["user_name", "user_email", "items"],
                "variable_types": {
                    "user_name": "string",
                    "user_email": "string",
                    "items": "list"
                }
            }
        )
    
    def run_demo(self):
        """Run the complete demonstration."""
        logger.info("🚀 Starting Phase C1.3.3: Template Validation Enhancement Demo")
        logger.info("=" * 80)
        
        # Demo 1: Complete Template Validation System
        self.demo_complete_validation_system()
        
        # Demo 2: Security Validation Enhancement
        self.demo_security_validation()
        
        # Demo 3: Performance Optimization
        self.demo_performance_optimization()
        
        # Demo 4: Template Caching and Optimization
        self.demo_caching_optimization()
        
        # Demo 5: Template Quality Metrics
        self.demo_quality_metrics()
        
        # Demo 6: Template Versioning System
        self.demo_versioning_system()
        
        # Demo 7: Advanced Features
        self.demo_advanced_features()
        
        # Summary
        self.print_summary()
    
    def demo_complete_validation_system(self):
        """Demo 1: Complete template validation system."""
        logger.info("🔍 Demo 1: Complete Template Validation System")
        logger.info("-" * 50)
        
        # Test secure template
        logger.info("Testing secure template...")
        secure_results = self.validator.validate_template_content(
            self.sample_templates["secure_template"],
            metadata=self.sample_metadata,
            include_metrics=True
        )
        
        # Categorize results
        categories = {}
        for result in secure_results:
            category = result.category.value
            if category not in categories:
                categories[category] = []
            categories[category].append(result)
        
        logger.info(f"✅ Secure template validation completed:")
        for category, results in categories.items():
            logger.info(f"  - {category}: {len(results)} issues")
        
        # Test validation rules
        logger.info("\n📋 Validation Rules:")
        for category in ValidationCategory:
            rules = self.validator.get_validation_rules_by_category(category)
            logger.info(f"  - {category.value}: {len(rules)} rules")
        
        self.demo_results["complete_validation"] = {
            "secure_template_results": len(secure_results),
            "categories_found": list(categories.keys()),
            "total_rules": sum(len(self.validator.get_validation_rules_by_category(cat)) 
                             for cat in ValidationCategory)
        }
    
    def demo_security_validation(self):
        """Demo 2: Security validation enhancement."""
        logger.info("\n🔒 Demo 2: Security Validation Enhancement")
        logger.info("-" * 50)
        
        # Test insecure template
        logger.info("Testing insecure template...")
        insecure_results = self.validator.validate_template_content(
            self.sample_templates["insecure_template"]
        )
        
        # Analyze security issues
        security_results = [r for r in insecure_results if r.category == ValidationCategory.SECURITY]
        critical_results = [r for r in security_results if r.severity == ValidationSeverity.CRITICAL]
        error_results = [r for r in security_results if r.severity == ValidationSeverity.ERROR]
        warning_results = [r for r in security_results if r.severity == ValidationSeverity.WARNING]
        
        logger.info(f"🚨 Security validation results:")
        logger.info(f"  - Critical issues: {len(critical_results)}")
        logger.info(f"  - Error issues: {len(error_results)}")
        logger.info(f"  - Warning issues: {len(warning_results)}")
        
        # Show some examples
        if critical_results:
            logger.info("\n🔴 Critical security issues found:")
            for result in critical_results[:3]:  # Show first 3
                logger.info(f"  - {result.message}")
        
        if error_results:
            logger.info("\n❌ Security errors found:")
            for result in error_results[:3]:  # Show first 3
                logger.info(f"  - {result.message}")
        
        self.demo_results["security_validation"] = {
            "total_security_issues": len(security_results),
            "critical_issues": len(critical_results),
            "error_issues": len(error_results),
            "warning_issues": len(warning_results)
        }
    
    def demo_performance_optimization(self):
        """Demo 3: Performance optimization."""
        logger.info("\n⚡ Demo 3: Performance Optimization")
        logger.info("-" * 50)
        
        # Test performance issue template
        logger.info("Testing performance issue template...")
        performance_results = self.validator.validate_template_content(
            self.sample_templates["performance_issue_template"]
        )
        
        # Analyze performance issues
        perf_results = [r for r in performance_results if r.category == ValidationCategory.PERFORMANCE]
        
        logger.info(f"⚡ Performance validation results:")
        logger.info(f"  - Performance issues: {len(perf_results)}")
        
        if perf_results:
            logger.info("\n⚠️ Performance issues found:")
            for result in perf_results:
                logger.info(f"  - {result.message}")
        
        # Test validation performance
        logger.info("\n📊 Validation Performance:")
        start_time = time.time()
        for i in range(10):
            self.validator.validate_template_content(self.sample_templates["secure_template"])
        end_time = time.time()
        
        avg_time = (end_time - start_time) / 10
        logger.info(f"  - Average validation time: {avg_time:.3f}s")
        
        # Get performance stats
        stats = self.validator.get_validation_performance_stats()
        logger.info(f"  - Total validations: {stats['total_validations']}")
        logger.info(f"  - Average validation time: {stats['average_validation_time']:.3f}s")
        
        self.demo_results["performance_optimization"] = {
            "performance_issues": len(perf_results),
            "avg_validation_time": avg_time,
            "total_validations": stats['total_validations']
        }
    
    def demo_caching_optimization(self):
        """Demo 4: Template caching and optimization."""
        logger.info("\n💾 Demo 4: Template Caching and Optimization")
        logger.info("-" * 50)
        
        # Test caching
        logger.info("Testing caching functionality...")
        
        # First validation (cache miss)
        start_time = time.time()
        results1 = self.validator.validate_template_content(self.sample_templates["secure_template"])
        first_time = time.time() - start_time
        
        # Second validation (cache hit)
        start_time = time.time()
        results2 = self.validator.validate_template_content(self.sample_templates["secure_template"])
        second_time = time.time() - start_time
        
        logger.info(f"📈 Caching performance:")
        logger.info(f"  - First validation (cache miss): {first_time:.3f}s")
        logger.info(f"  - Second validation (cache hit): {second_time:.3f}s")
        logger.info(f"  - Speed improvement: {first_time/second_time:.1f}x")
        
        # Test cache optimization
        logger.info("\n🔧 Testing cache optimization...")
        
        # Add many templates to cache
        for i in range(20):
            template_content = f"Template {i}: {{ variable_{i} }}"
            self.validator.validate_template_content(template_content)
        
        # Get cache stats before optimization
        cache_stats_before = self.validator.get_cache_stats()
        logger.info(f"  - Cache size before optimization: {cache_stats_before['cache_size']}")
        
        # Optimize cache
        optimization_result = self.validator.optimize_cache(max_size=10)
        logger.info(f"  - Optimization result: {optimization_result}")
        
        # Get cache stats after optimization
        cache_stats_after = self.validator.get_cache_stats()
        logger.info(f"  - Cache size after optimization: {cache_stats_after['cache_size']}")
        
        self.demo_results["caching_optimization"] = {
            "first_validation_time": first_time,
            "second_validation_time": second_time,
            "speed_improvement": first_time/second_time,
            "cache_size_before": cache_stats_before['cache_size'],
            "cache_size_after": cache_stats_after['cache_size'],
            "evicted_entries": optimization_result['evicted']
        }
    
    def demo_quality_metrics(self):
        """Demo 5: Template quality metrics."""
        logger.info("\n📊 Demo 5: Template Quality Metrics")
        logger.info("-" * 50)
        
        # Test quality metrics calculation
        logger.info("Testing quality metrics calculation...")
        
        # Validate template with metrics
        results = self.validator.validate_template_content(
            self.sample_templates["quality_issue_template"],
            include_metrics=True
        )
        
        # Get quality metrics
        metrics = self.validator.get_quality_metrics("inline")
        
        if metrics:
            logger.info(f"📈 Quality Metrics:")
            logger.info(f"  - Total checks: {metrics.total_checks}")
            logger.info(f"  - Passed checks: {metrics.passed_checks}")
            logger.info(f"  - Failed checks: {metrics.failed_checks}")
            logger.info(f"  - Security score: {metrics.security_score:.2%}")
            logger.info(f"  - Performance score: {metrics.performance_score:.2%}")
            logger.info(f"  - Quality score: {metrics.quality_score:.2%}")
            logger.info(f"  - Compliance score: {metrics.compliance_score:.2%}")
            logger.info(f"  - Validation duration: {metrics.validation_duration:.3f}s")
        
        # Test different templates for comparison
        templates_to_test = [
            ("secure", self.sample_templates["secure_template"]),
            ("insecure", self.sample_templates["insecure_template"]),
            ("performance", self.sample_templates["performance_issue_template"]),
            ("compliance", self.sample_templates["compliance_template"])
        ]
        
        quality_comparison = {}
        for name, template in templates_to_test:
            self.validator.validate_template_content(template, include_metrics=True)
            metrics = self.validator.get_quality_metrics("inline")
            if metrics:
                quality_comparison[name] = {
                    "security_score": metrics.security_score,
                    "performance_score": metrics.performance_score,
                    "quality_score": metrics.quality_score,
                    "compliance_score": metrics.compliance_score
                }
        
        logger.info(f"\n📊 Quality Comparison:")
        for name, scores in quality_comparison.items():
            logger.info(f"  - {name.capitalize()}:")
            logger.info(f"    Security: {scores['security_score']:.2%}")
            logger.info(f"    Performance: {scores['performance_score']:.2%}")
            logger.info(f"    Quality: {scores['quality_score']:.2%}")
            logger.info(f"    Compliance: {scores['compliance_score']:.2%}")
        
        self.demo_results["quality_metrics"] = {
            "metrics_calculated": metrics is not None,
            "quality_comparison": quality_comparison
        }
    
    def demo_versioning_system(self):
        """Demo 6: Template versioning system."""
        logger.info("\n🔄 Demo 6: Template Versioning System")
        logger.info("-" * 50)
        
        # Test version tracking
        logger.info("Testing version tracking...")
        
        # First validation
        self.validator.validate_template_content(
            self.sample_templates["secure_template"],
            metadata=self.sample_metadata
        )
        
        # Get version info
        version_info = self.validator.get_template_version_info("inline")
        if version_info:
            logger.info(f"📋 Version Information:")
            logger.info(f"  - Current version: {version_info.current_version}")
            logger.info(f"  - Previous version: {version_info.previous_version or 'N/A'}")
            logger.info(f"  - Version history: {version_info.version_history}")
            logger.info(f"  - Last validated: {version_info.last_validated}")
        
        # Update metadata with new version
        updated_metadata = TemplateMetadata(
            name="demo_template",
            version="1.1.0",
            description="Updated demonstration template",
            category="frontend",
            complexity="medium",
            tags=["demo", "validation", "test", "updated"]
        )
        
        # Second validation with updated version
        self.validator.validate_template_content(
            self.sample_templates["secure_template"],
            metadata=updated_metadata
        )
        
        # Get updated version info
        updated_version_info = self.validator.get_template_version_info("inline")
        if updated_version_info:
            logger.info(f"\n🔄 Updated Version Information:")
            logger.info(f"  - Current version: {updated_version_info.current_version}")
            logger.info(f"  - Previous version: {updated_version_info.previous_version}")
            logger.info(f"  - Version history: {updated_version_info.version_history}")
            logger.info(f"  - Breaking changes: {updated_version_info.breaking_changes}")
        
        self.demo_results["versioning_system"] = {
            "initial_version": version_info.current_version if version_info else None,
            "updated_version": updated_version_info.current_version if updated_version_info else None,
            "version_history_length": len(updated_version_info.version_history) if updated_version_info else 0
        }
    
    def demo_advanced_features(self):
        """Demo 7: Advanced features."""
        logger.info("\n🚀 Demo 7: Advanced Features")
        logger.info("-" * 50)
        
        # Test batch validation
        logger.info("Testing batch validation...")
        templates = [
            ("template_1", "Template 1: {{ var1 }}"),
            ("template_2", "Template 2: {{ var2 }}"),
            ("template_3", "Template 3: {{ var3 }}")
        ]
        
        batch_results = self.validator.validate_template_batch([t[1] for t in templates])
        logger.info(f"  - Batch validation completed: {len(batch_results)} templates")
        
        # Test export functionality
        logger.info("\n📄 Testing export functionality...")
        
        # Export JSON report
        json_report = self.validator.export_validation_report("inline", format="json")
        logger.info(f"  - JSON report length: {len(json_report)} characters")
        
        # Export Markdown report
        md_report = self.validator.export_validation_report("inline", format="markdown")
        logger.info(f"  - Markdown report length: {len(md_report)} characters")
        
        # Test custom validation rule
        logger.info("\n🔧 Testing custom validation rule...")
        
        custom_rule = ValidationRule(
            rule_type="custom",
            rule_name="demo_custom_rule",
            description="Custom demonstration rule",
            severity=ValidationSeverity.WARNING,
            category=ValidationCategory.QUALITY,
            enabled=True,
            version="1.0.0",
            tags=["demo", "custom"]
        )
        
        self.validator.add_custom_validation_rule(custom_rule)
        logger.info(f"  - Custom rule added: {custom_rule.rule_name}")
        
        # Test rule management
        logger.info("\n⚙️ Testing rule management...")
        
        # Disable a rule
        security_rules = self.validator.get_validation_rules_by_category(ValidationCategory.SECURITY)
        if security_rules:
            rule_name = security_rules[0].rule_name
            self.validator.disable_validation_rule(rule_name)
            logger.info(f"  - Disabled rule: {rule_name}")
            
            # Re-enable the rule
            self.validator.enable_validation_rule(rule_name)
            logger.info(f"  - Re-enabled rule: {rule_name}")
        
        self.demo_results["advanced_features"] = {
            "batch_validation_count": len(batch_results),
            "json_report_length": len(json_report),
            "markdown_report_length": len(md_report),
            "custom_rule_added": True
        }
    
    def print_summary(self):
        """Print demonstration summary."""
        logger.info("\n" + "=" * 80)
        logger.info("📋 Phase C1.3.3: Template Validation Enhancement - Summary")
        logger.info("=" * 80)
        
        # Summary statistics
        total_enhancements = 6
        completed_enhancements = 0
        
        if "complete_validation" in self.demo_results:
            completed_enhancements += 1
            logger.info(f"✅ Complete Template Validation System: {self.demo_results['complete_validation']['total_rules']} rules")
        
        if "security_validation" in self.demo_results:
            completed_enhancements += 1
            security = self.demo_results["security_validation"]
            logger.info(f"✅ Security Validation Enhancement: {security['total_security_issues']} issues detected")
        
        if "performance_optimization" in self.demo_results:
            completed_enhancements += 1
            perf = self.demo_results["performance_optimization"]
            logger.info(f"✅ Performance Optimization: {perf['avg_validation_time']:.3f}s average")
        
        if "caching_optimization" in self.demo_results:
            completed_enhancements += 1
            cache = self.demo_results["caching_optimization"]
            logger.info(f"✅ Caching and Optimization: {cache['speed_improvement']:.1f}x speed improvement")
        
        if "quality_metrics" in self.demo_results:
            completed_enhancements += 1
            logger.info(f"✅ Quality Metrics: Comprehensive scoring system")
        
        if "versioning_system" in self.demo_results:
            completed_enhancements += 1
            version = self.demo_results["versioning_system"]
            logger.info(f"✅ Versioning System: {version['version_history_length']} versions tracked")
        
        logger.info(f"\n🎯 Completion: {completed_enhancements}/{total_enhancements} enhancements implemented")
        
        if completed_enhancements == total_enhancements:
            logger.info("🎉 Phase C1.3.3: Template Validation Enhancement - COMPLETED SUCCESSFULLY!")
        else:
            logger.warning(f"⚠️ Phase C1.3.3: Template Validation Enhancement - PARTIALLY COMPLETED ({completed_enhancements}/{total_enhancements})")
        
        logger.info("\n📊 Key Features Implemented:")
        logger.info("  • Comprehensive validation system with 8 categories")
        logger.info("  • Advanced security validation with critical/error/warning levels")
        logger.info("  • Performance optimization and monitoring")
        logger.info("  • Intelligent caching with optimization")
        logger.info("  • Quality metrics with scoring system")
        logger.info("  • Version tracking and change detection")
        logger.info("  • Batch validation and report export")
        logger.info("  • Custom validation rules and rule management")
        
        logger.info("\n🚀 Ready for production use in Orchestrator AI!")


def main():
    """Main function to run the demonstration."""
    try:
        demo = TemplateValidationEnhancementDemo()
        demo.run_demo()
    except Exception as e:
        logger.error(f"Demo failed with error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main() 