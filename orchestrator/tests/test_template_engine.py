"""
Tests for the Template Engine system.

This module tests the core template engine functionality, including
template creation, rendering, validation, and management.
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any

from src.utils.template_engine import (
    TemplateEngine, TemplateMetadata, TemplateContext, 
    TemplateValidationResult, get_template_engine, set_template_engine
)
from src.utils.template_validator import TemplateValidator, ValidationResult
from src.agents.template_generator import TemplateGeneratorAgent, CodePattern


class TestTemplateEngine:
    """Test cases for the TemplateEngine class."""
    
    @pytest.fixture
    def temp_template_dir(self):
        """Create a temporary directory for templates."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def template_engine(self, temp_template_dir):
        """Create a template engine instance."""
        return TemplateEngine([temp_template_dir])
    
    @pytest.fixture
    def sample_template_content(self):
        """Sample template content for testing."""
        return """Hello {{ name }}!

Welcome to {{ project_name }}.

{% if user_type == 'admin' %}
You have admin privileges.
{% else %}
You have standard user privileges.
{% endif %}

Your user ID is: {{ user_id }}
"""
    
    @pytest.fixture
    def sample_metadata(self):
        """Sample template metadata for testing."""
        return TemplateMetadata(
            name="welcome_message",
            description="A welcome message template",
            category="frontend",
            tags=["welcome", "user", "greeting"],
            complexity="low",
            dependencies=["jinja2"],
            context_dependencies={"project_name": "string"},
            validation_rules={
                "required_variables": ["name", "project_name", "user_type", "user_id"],
                "variable_types": {
                    "name": "string",
                    "project_name": "string",
                    "user_type": "string",
                    "user_id": "number"
                }
            }
        )
    
    def test_template_engine_initialization(self, temp_template_dir):
        """Test template engine initialization."""
        engine = TemplateEngine([temp_template_dir])
        assert engine.template_dirs == [temp_template_dir]
        assert len(engine.template_cache) == 0
        assert len(engine.metadata_cache) == 0
    
    def test_create_template(self, template_engine, sample_template_content, sample_metadata):
        """Test template creation."""
        success = template_engine.create_template("welcome_message.jinja2", sample_template_content, sample_metadata)
        assert success is True
        
        # Check that template was created
        template_path = Path(template_engine.template_dirs[0]) / "welcome_message.jinja2"
        assert template_path.exists()
        
        # Check that metadata was created
        metadata_path = template_path.with_suffix('.metadata.json')
        assert metadata_path.exists()
        
        # Check that caches were updated
        assert "welcome_message.jinja2" in template_engine.template_cache
        assert "welcome_message.jinja2" in template_engine.metadata_cache
    
    def test_get_template(self, template_engine, sample_template_content, sample_metadata):
        """Test template retrieval."""
        # Create template first
        template_engine.create_template("test_template.jinja2", sample_template_content, sample_metadata)
        
        # Get template
        template = template_engine.get_template("test_template.jinja2")
        assert template is not None
        assert template.source == sample_template_content
    
    def test_render_template(self, template_engine, sample_template_content, sample_metadata):
        """Test template rendering."""
        # Create template
        template_engine.create_template("test_template.jinja2", sample_template_content, sample_metadata)
        
        # Render with context
        context = {
            "name": "John",
            "project_name": "TestProject",
            "user_type": "admin",
            "user_id": 12345
        }
        
        result = template_engine.render_template("test_template.jinja2", context)
        
        assert "Hello John!" in result
        assert "Welcome to TestProject" in result
        assert "You have admin privileges" in result
        assert "Your user ID is: 12345" in result
    
    def test_render_template_with_metadata(self, template_engine, sample_template_content, sample_metadata):
        """Test template rendering with full context."""
        # Create template
        template_engine.create_template("test_template.jinja2", sample_template_content, sample_metadata)
        
        # Create context
        context = TemplateContext(
            variables={
                "name": "John",
                "project_name": "TestProject",
                "user_type": "admin",
                "user_id": 12345
            },
            metadata=sample_metadata,
            template_path="test_template.jinja2",
            output_path="output.txt"
        )
        
        result = template_engine.render_template_with_metadata("test_template.jinja2", context)
        
        assert "Hello John!" in result
        assert "TestProject" in result
        assert "admin" in result
    
    def test_validate_template(self, template_engine, sample_template_content, sample_metadata):
        """Test template validation."""
        # Create template
        template_engine.create_template("test_template.jinja2", sample_template_content, sample_metadata)
        
        # Validate template
        result = template_engine.validate_template("test_template.jinja2")
        
        assert result.is_valid is True
        assert len(result.errors) == 0
        assert result.metadata is not None
        assert result.metadata.name == "welcome_message"
    
    def test_list_templates(self, template_engine, sample_template_content, sample_metadata):
        """Test template listing."""
        # Create multiple templates
        template_engine.create_template("template1.jinja2", sample_template_content, sample_metadata)
        template_engine.create_template("template2.jinja2", sample_template_content, sample_metadata)
        
        # List all templates
        templates = template_engine.list_templates()
        assert len(templates) == 2
        assert "template1.jinja2" in templates
        assert "template2.jinja2" in templates
        
        # List by category
        frontend_templates = template_engine.list_templates(category="frontend")
        assert len(frontend_templates) == 2
    
    def test_search_templates(self, template_engine, sample_template_content, sample_metadata):
        """Test template search functionality."""
        # Create template
        template_engine.create_template("welcome_message.jinja2", sample_template_content, sample_metadata)
        
        # Search by name
        results = template_engine.search_templates("welcome")
        assert len(results) == 1
        assert "welcome_message.jinja2" in results
        
        # Search by description
        results = template_engine.search_templates("welcome message")
        assert len(results) == 1
        
        # Search by tag
        results = template_engine.search_templates("greeting")
        assert len(results) == 1
    
    def test_update_template(self, template_engine, sample_template_content, sample_metadata):
        """Test template updating."""
        # Create template
        template_engine.create_template("test_template.jinja2", sample_template_content, sample_metadata)
        
        # Update content
        new_content = "Updated template content: {{ name }}"
        success = template_engine.update_template("test_template.jinja2", content=new_content)
        assert success is True
        
        # Verify update
        template = template_engine.get_template("test_template.jinja2")
        assert template.source == new_content
    
    def test_delete_template(self, template_engine, sample_template_content, sample_metadata):
        """Test template deletion."""
        # Create template
        template_engine.create_template("test_template.jinja2", sample_template_content, sample_metadata)
        
        # Verify template exists
        assert "test_template.jinja2" in template_engine.list_templates()
        
        # Delete template
        success = template_engine.delete_template("test_template.jinja2")
        assert success is True
        
        # Verify deletion
        assert "test_template.jinja2" not in template_engine.list_templates()
        assert "test_template.jinja2" not in template_engine.template_cache
        assert "test_template.jinja2" not in template_engine.metadata_cache
    
    def test_get_template_hash(self, template_engine, sample_template_content, sample_metadata):
        """Test template hash generation."""
        # Create template
        template_engine.create_template("test_template.jinja2", sample_template_content, sample_metadata)
        
        # Get hash
        hash_value = template_engine.get_template_hash("test_template.jinja2")
        assert len(hash_value) == 64  # SHA256 hash length
        assert hash_value != ""
    
    def test_template_error_handling(self, template_engine):
        """Test error handling for invalid templates."""
        # Try to get non-existent template
        with pytest.raises(Exception):
            template_engine.get_template("non_existent.jinja2")
        
        # Try to render with missing variables
        invalid_content = "Hello {{ undefined_variable }}!"
        metadata = TemplateMetadata(
            name="invalid_template",
            description="Invalid template",
            category="test"
        )
        
        template_engine.create_template("invalid_template.jinja2", invalid_content, metadata)
        
        with pytest.raises(Exception):
            template_engine.render_template("invalid_template.jinja2", {})
    
    def test_global_template_engine(self):
        """Test global template engine functionality."""
        # Test get_template_engine
        engine1 = get_template_engine()
        engine2 = get_template_engine()
        assert engine1 is engine2  # Should be the same instance
        
        # Test set_template_engine
        new_engine = TemplateEngine()
        set_template_engine(new_engine)
        engine3 = get_template_engine()
        assert engine3 is new_engine


class TestTemplateValidator:
    """Test cases for the TemplateValidator class."""
    
    @pytest.fixture
    def temp_template_dir(self):
        """Create a temporary directory for templates."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def template_engine(self, temp_template_dir):
        """Create a template engine instance."""
        return TemplateEngine([temp_template_dir])
    
    @pytest.fixture
    def template_validator(self, template_engine):
        """Create a template validator instance."""
        return TemplateValidator(template_engine)
    
    @pytest.fixture
    def valid_template_content(self):
        """Valid template content for testing."""
        return """Hello {{ name }}!

{% if user_type == 'admin' %}
You have admin privileges.
{% else %}
You have standard privileges.
{% endif %}

Your ID: {{ user_id }}
"""
    
    @pytest.fixture
    def valid_metadata(self):
        """Valid template metadata for testing."""
        return TemplateMetadata(
            name="test_template",
            description="A test template for validation",
            category="test",
            tags=["test", "validation"],
            complexity="low",
            validation_rules={
                "required_variables": ["name", "user_type", "user_id"],
                "variable_types": {
                    "name": "string",
                    "user_type": "string",
                    "user_id": "number"
                }
            }
        )
    
    def test_validate_valid_template(self, template_validator, template_engine, valid_template_content, valid_metadata):
        """Test validation of a valid template."""
        # Create template
        template_engine.create_template("valid_template.jinja2", valid_template_content, valid_metadata)
        
        # Validate
        result = template_validator.validate_template("valid_template.jinja2")
        
        assert result.is_valid is True
        assert len(result.errors) == 0
        assert result.metadata is not None
    
    def test_validate_invalid_syntax(self, template_validator):
        """Test validation of template with invalid syntax."""
        invalid_content = """Hello {{ name }}

{% if user_type == 'admin' %}
You have admin privileges.
{% else %}
You have standard privileges.
{% endif %}

{{ undefined_variable }}

{% if condition %}
    Missing endif
"""
        
        results = template_validator.validate_template_content(invalid_content)
        
        # Should have syntax errors
        error_results = [r for r in results if r.severity == "error"]
        assert len(error_results) > 0
    
    def test_validate_security_issues(self, template_validator):
        """Test validation for security issues."""
        dangerous_content = """Hello {{ name }}

{{ user.__class__ }}
{{ user.__dict__ }}
{{ user.__globals__ }}
"""
        
        results = template_validator.validate_template_content(dangerous_content)
        
        # Should have security errors
        security_errors = [r for r in results if r.rule_type == "security" and r.severity == "error"]
        assert len(security_errors) > 0
    
    def test_validate_metadata(self, template_validator):
        """Test metadata validation."""
        # Test with missing required fields
        invalid_metadata = TemplateMetadata(
            name="",  # Empty name
            description="",  # Empty description
            category="",  # Empty category
            complexity="invalid"  # Invalid complexity
        )
        
        results = template_validator._validate_metadata("test", invalid_metadata)
        
        # Should have metadata errors
        metadata_errors = [r for r in results if r.rule_type == "metadata" and r.severity == "error"]
        assert len(metadata_errors) > 0
    
    def test_validate_variables(self, template_validator, template_engine, valid_template_content, valid_metadata):
        """Test variable validation."""
        # Create template
        template_engine.create_template("test_template.jinja2", valid_template_content, valid_metadata)
        
        # Get validation results
        template = template_engine.get_template("test_template.jinja2")
        results = template_validator._validate_variables("test_template.jinja2", template, valid_metadata)
        
        # Should have no variable errors for valid template
        variable_errors = [r for r in results if r.rule_type == "variables" and r.severity == "error"]
        assert len(variable_errors) == 0
    
    def test_validate_performance(self, template_validator):
        """Test performance validation."""
        # Create template with performance issues
        large_template = "Hello {{ name }}!\n" * 1000  # Very large template
        
        results = template_validator.validate_template_content(large_template)
        
        # Should have performance warnings
        performance_warnings = [r for r in results if r.rule_type == "performance"]
        assert len(performance_warnings) > 0
    
    def test_get_validation_summary(self, template_validator, template_engine, valid_template_content, valid_metadata):
        """Test validation summary generation."""
        # Create template
        template_engine.create_template("test_template.jinja2", valid_template_content, valid_metadata)
        
        # Get summary
        summary = template_validator.get_validation_summary("test_template.jinja2")
        
        assert summary['template_name'] == "test_template.jinja2"
        assert summary['is_valid'] is True
        assert summary['error_count'] == 0
        assert summary['metadata'] is not None
    
    def test_validate_all_templates(self, template_validator, template_engine, valid_template_content, valid_metadata):
        """Test validation of all templates."""
        # Create multiple templates
        template_engine.create_template("template1.jinja2", valid_template_content, valid_metadata)
        template_engine.create_template("template2.jinja2", valid_template_content, valid_metadata)
        
        # Validate all
        results = template_validator.validate_all_templates()
        
        assert len(results) == 2
        assert "template1.jinja2" in results
        assert "template2.jinja2" in results
        assert results["template1.jinja2"]["is_valid"] is True


class TestTemplateGeneratorAgent:
    """Test cases for the TemplateGeneratorAgent class."""
    
    @pytest.fixture
    def temp_source_dir(self):
        """Create a temporary directory for source code."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def temp_template_dir(self):
        """Create a temporary directory for templates."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def generator_agent(self, temp_template_dir):
        """Create a template generator agent."""
        return TemplateGeneratorAgent()
    
    @pytest.fixture
    def sample_python_code(self):
        """Sample Python code for testing."""
        return """
def calculate_total(items, tax_rate):
    subtotal = sum(item['price'] for item in items)
    tax = subtotal * tax_rate
    return subtotal + tax

class UserManager:
    def __init__(self, db_connection):
        self.db = db_connection
    
    def create_user(self, username, email):
        user = {
            'id': self._generate_id(),
            'username': username,
            'email': email
        }
        return user
"""
    
    @pytest.fixture
    def sample_typescript_code(self):
        """Sample TypeScript code for testing."""
        return """
interface User {
    id: string;
    username: string;
    email: string;
}

function createUser(username: string, email: string): User {
    return {
        id: generateId(),
        username,
        email
    };
}

const UserCard: React.FC<UserCardProps> = ({ user, onEdit }) => {
    return (
        <div className="user-card">
            <h3>{user.username}</h3>
            <p>{user.email}</p>
            <button onClick={() => onEdit(user)}>Edit</button>
        </div>
    );
};
"""
    
    def test_analyze_python_patterns(self, generator_agent, temp_source_dir, sample_python_code):
        """Test Python pattern analysis."""
        # Create Python file
        python_file = Path(temp_source_dir) / "test.py"
        python_file.write_text(sample_python_code)
        
        # Analyze patterns
        patterns = generator_agent._analyze_python_patterns(sample_python_code, python_file)
        
        assert len(patterns) > 0
        
        # Check for function pattern
        function_patterns = [p for p in patterns if p.pattern_type == "function"]
        assert len(function_patterns) > 0
        
        # Check for class pattern
        class_patterns = [p for p in patterns if p.pattern_type == "class"]
        assert len(class_patterns) > 0
    
    def test_analyze_typescript_patterns(self, generator_agent, temp_source_dir, sample_typescript_code):
        """Test TypeScript pattern analysis."""
        # Create TypeScript file
        ts_file = Path(temp_source_dir) / "test.ts"
        ts_file.write_text(sample_typescript_code)
        
        # Analyze patterns
        patterns = generator_agent._analyze_typescript_patterns(sample_typescript_code, ts_file)
        
        assert len(patterns) > 0
        
        # Check for interface pattern
        interface_patterns = [p for p in patterns if p.pattern_type == "interface"]
        assert len(interface_patterns) > 0
        
        # Check for function pattern
        function_patterns = [p for p in patterns if p.pattern_type == "function"]
        assert len(function_patterns) > 0
        
        # Check for React component pattern
        react_patterns = [p for p in patterns if p.pattern_type == "react_component"]
        assert len(react_patterns) > 0
    
    def test_group_similar_patterns(self, generator_agent):
        """Test pattern grouping functionality."""
        # Create sample patterns
        pattern1 = CodePattern(
            pattern_type="function",
            code="def test1(): pass",
            variables={"test1"},
            frequency=1,
            complexity="low",
            category="python"
        )
        
        pattern2 = CodePattern(
            pattern_type="function",
            code="def test2(): pass",
            variables={"test2"},
            frequency=1,
            complexity="low",
            category="python"
        )
        
        patterns = [pattern1, pattern2]
        grouped = generator_agent._group_similar_patterns(patterns)
        
        assert len(grouped) == 1  # Should be grouped into one pattern
        assert grouped[0].frequency == 2  # Frequency should be updated
    
    def test_convert_pattern_to_template(self, generator_agent):
        """Test pattern to template conversion."""
        pattern = CodePattern(
            pattern_type="function",
            code="def calculate_total(items, tax_rate):\n    return sum(items) * tax_rate",
            variables={"items", "tax_rate"},
            frequency=1,
            complexity="medium",
            category="python"
        )
        
        template_content = generator_agent._convert_pattern_to_template(pattern)
        
        assert "{{ items }}" in template_content
        assert "{{ tax_rate }}" in template_content
        assert "def calculate_total" in template_content
    
    def test_get_dependencies_for_pattern(self, generator_agent):
        """Test dependency detection for patterns."""
        pattern = CodePattern(
            pattern_type="react_component",
            code="const Component = () => {}",
            variables={"Component"},
            frequency=1,
            complexity="medium",
            category="react"
        )
        
        dependencies = generator_agent._get_dependencies_for_pattern(pattern)
        
        assert "react" in dependencies
        assert "typescript" in dependencies
    
    def test_infer_variable_types(self, generator_agent):
        """Test variable type inference."""
        pattern = CodePattern(
            pattern_type="function",
            code="def process(user_id, items_list, is_active): pass",
            variables={"user_id", "items_list", "is_active"},
            frequency=1,
            complexity="medium",
            category="python"
        )
        
        types = generator_agent._infer_variable_types(pattern)
        
        assert types["user_id"] == "number"
        assert types["items_list"] == "array"
        assert types["is_active"] == "boolean"


if __name__ == "__main__":
    pytest.main([__file__]) 