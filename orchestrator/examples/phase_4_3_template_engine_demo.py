#!/usr/bin/env python3
"""
Phase 4.3: Template Engine Demo

This demo showcases the complete template engine system implemented in Phase 4.3,
including template creation, rendering, validation, and generation from code patterns.
"""

import asyncio
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any

from src.utils.template_engine import (
    TemplateEngine, TemplateMetadata, TemplateContext, get_template_engine
)
from src.utils.template_validator import TemplateValidator
from src.agents.template_generator import TemplateGeneratorAgent, TemplateGenerationTask
from src.models.task import Task, TaskStatus


class TemplateEngineDemo:
    """Demo class for showcasing the template engine functionality."""
    
    def __init__(self):
        self.temp_dir = tempfile.mkdtemp()
        self.template_engine = TemplateEngine([self.temp_dir])
        self.template_validator = TemplateValidator(self.template_engine)
        self.generator_agent = TemplateGeneratorAgent()
        
        print(f"🚀 Template Engine Demo initialized in: {self.temp_dir}")
    
    def cleanup(self):
        """Clean up temporary files."""
        shutil.rmtree(self.temp_dir)
        print("🧹 Cleanup completed")
    
    def demo_basic_template_operations(self):
        """Demo basic template operations."""
        print("\n" + "="*60)
        print("📝 DEMO 1: Basic Template Operations")
        print("="*60)
        
        # Create a simple template
        template_content = """Hello {{ name }}!

Welcome to {{ project_name }}.

{% if user_type == 'admin' %}
You have admin privileges.
{% else %}
You have standard user privileges.
{% endif %}

Your user ID is: {{ user_id }}
"""
        
        metadata = TemplateMetadata(
            name="welcome_message",
            description="A welcome message template for new users",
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
        
        # Create template
        print("Creating template...")
        success = self.template_engine.create_template("welcome_message.jinja2", template_content, metadata)
        print(f"✅ Template creation: {'Success' if success else 'Failed'}")
        
        # List templates
        print("\nListing templates...")
        templates = self.template_engine.list_templates()
        print(f"📋 Available templates: {templates}")
        
        # Render template
        print("\nRendering template...")
        context = {
            "name": "John Doe",
            "project_name": "OrchestratorAI",
            "user_type": "admin",
            "user_id": 12345
        }
        
        rendered = self.template_engine.render_template("welcome_message.jinja2", context)
        print("📄 Rendered output:")
        print("-" * 40)
        print(rendered)
        print("-" * 40)
        
        # Search templates
        print("\nSearching templates...")
        search_results = self.template_engine.search_templates("welcome")
        print(f"🔍 Search results for 'welcome': {search_results}")
        
        # Get template hash
        template_hash = self.template_engine.get_template_hash("welcome_message.jinja2")
        print(f"🔐 Template hash: {template_hash[:16]}...")
    
    def demo_template_validation(self):
        """Demo template validation functionality."""
        print("\n" + "="*60)
        print("✅ DEMO 2: Template Validation")
        print("="*60)
        
        # Create a valid template
        valid_content = """Hello {{ name }}!

{% if user_type == 'admin' %}
You have admin privileges.
{% else %}
You have standard privileges.
{% endif %}

Your ID: {{ user_id }}
"""
        
        valid_metadata = TemplateMetadata(
            name="valid_template",
            description="A valid template for testing",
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
        
        self.template_engine.create_template("valid_template.jinja2", valid_content, valid_metadata)
        
        # Validate valid template
        print("Validating valid template...")
        validation_result = self.template_validator.validate_template("valid_template.jinja2")
        print(f"✅ Valid template validation: {'Passed' if validation_result.is_valid else 'Failed'}")
        print(f"   Errors: {len(validation_result.errors)}")
        print(f"   Warnings: {len(validation_result.warnings)}")
        
        # Create an invalid template
        invalid_content = """Hello {{ name }}

{% if user_type == 'admin' %}
You have admin privileges.
{% else %}
You have standard privileges.
{% endif %}

{{ user.__class__ }}  <!-- Security issue -->

{% if condition %}
    Missing endif  <!-- Syntax issue -->
"""
        
        invalid_metadata = TemplateMetadata(
            name="invalid_template",
            description="",  # Empty description
            category="",  # Empty category
            complexity="invalid"  # Invalid complexity
        )
        
        self.template_engine.create_template("invalid_template.jinja2", invalid_content, invalid_metadata)
        
        # Validate invalid template
        print("\nValidating invalid template...")
        validation_result = self.template_validator.validate_template("invalid_template.jinja2")
        print(f"❌ Invalid template validation: {'Passed' if validation_result.is_valid else 'Failed'}")
        print(f"   Errors: {len(validation_result.errors)}")
        print(f"   Warnings: {len(validation_result.warnings)}")
        
        if validation_result.errors:
            print("   Error details:")
            for error in validation_result.errors[:3]:  # Show first 3 errors
                print(f"     - {error}")
        
        # Validate all templates
        print("\nValidating all templates...")
        all_results = self.template_validator.validate_all_templates()
        print(f"📊 Validation summary:")
        for template_name, result in all_results.items():
            status = "✅" if result['is_valid'] else "❌"
            print(f"   {status} {template_name}: {result['error_count']} errors, {result['warning_count']} warnings")
    
    def demo_template_generation(self):
        """Demo template generation from code patterns."""
        print("\n" + "="*60)
        print("🔧 DEMO 3: Template Generation from Code Patterns")
        print("="*60)
        
        # Create sample source code
        source_code_dir = Path(self.temp_dir) / "source_code"
        source_code_dir.mkdir()
        
        # Python code
        python_code = """
def calculate_total(items, tax_rate):
    subtotal = sum(item['price'] for item in items)
    tax = subtotal * tax_rate
    return subtotal + tax

def create_user(username, email, is_admin=False):
    user = {
        'id': generate_id(),
        'username': username,
        'email': email,
        'is_admin': is_admin
    }
    return user

class UserManager:
    def __init__(self, db_connection):
        self.db = db_connection
    
    def get_user(self, user_id):
        return self.db.query(f"SELECT * FROM users WHERE id = {user_id}")
"""
        
        python_file = source_code_dir / "user_management.py"
        python_file.write_text(python_code)
        
        # TypeScript/React code
        ts_code = """
interface User {
    id: string;
    username: string;
    email: string;
    isAdmin: boolean;
}

function createUser(username: string, email: string, isAdmin: boolean = false): User {
    return {
        id: generateId(),
        username,
        email,
        isAdmin
    };
}

const UserCard: React.FC<UserCardProps> = ({ user, onEdit, onDelete }) => {
    return (
        <div className="user-card">
            <h3>{user.username}</h3>
            <p>{user.email}</p>
            <div className="actions">
                <button onClick={() => onEdit(user)}>Edit</button>
                <button onClick={() => onDelete(user.id)}>Delete</button>
            </div>
        </div>
    );
};
"""
        
        ts_file = source_code_dir / "user_components.tsx"
        ts_file.write_text(ts_code)
        
        print(f"📁 Created sample source code in: {source_code_dir}")
        print("   - user_management.py (Python functions and classes)")
        print("   - user_components.tsx (TypeScript/React components)")
        
        # Analyze patterns manually
        print("\nAnalyzing code patterns...")
        
        # Python patterns
        python_patterns = self.generator_agent._analyze_python_patterns(python_code, python_file)
        print(f"🐍 Python patterns found: {len(python_patterns)}")
        for pattern in python_patterns:
            print(f"   - {pattern.pattern_type}: {len(pattern.variables)} variables, {pattern.complexity} complexity")
        
        # TypeScript patterns
        ts_patterns = self.generator_agent._analyze_typescript_patterns(ts_code, ts_file)
        print(f"📘 TypeScript patterns found: {len(ts_patterns)}")
        for pattern in ts_patterns:
            print(f"   - {pattern.pattern_type}: {len(pattern.variables)} variables, {pattern.complexity} complexity")
        
        # Group patterns
        all_patterns = python_patterns + ts_patterns
        grouped_patterns = self.generator_agent._group_similar_patterns(all_patterns)
        print(f"\n📊 Grouped patterns: {len(grouped_patterns)}")
        
        # Generate templates from patterns
        print("\nGenerating templates from patterns...")
        generated_templates = []
        
        for i, pattern in enumerate(grouped_patterns[:3]):  # Generate first 3 templates
            template_name = f"auto_generated_{pattern.pattern_type}_{i+1}"
            success = self.generator_agent._generate_template_from_pattern(
                pattern, template_name, pattern.category
            )
            if success:
                generated_templates.append(template_name)
                print(f"   ✅ Generated: {template_name}")
            else:
                print(f"   ❌ Failed to generate: {template_name}")
        
        # List generated templates
        print(f"\n📋 Generated templates: {generated_templates}")
        
        # Show template content
        if generated_templates:
            print("\n📄 Sample generated template content:")
            template_name = generated_templates[0]
            template = self.template_engine.get_template(template_name)
            print("-" * 40)
            print(template.source[:200] + "..." if len(template.source) > 200 else template.source)
            print("-" * 40)
    
    async def demo_async_template_generation(self):
        """Demo async template generation using the agent."""
        print("\n" + "="*60)
        print("🤖 DEMO 4: Async Template Generation with Agent")
        print("="*60)
        
        # Create a task for template generation
        task = Task(
            id="demo_template_generation",
            description="Generate templates from sample source code",
            expected_outputs=["generated_templates"],
            success_criteria=["At least 2 templates generated successfully"],
            context={
                "template_generation": {
                    "source_code_path": str(Path(self.temp_dir) / "source_code"),
                    "output_template_name": "demo_generated",
                    "template_category": "demo",
                    "pattern_threshold": 1,
                    "complexity_filter": None
                }
            }
        )
        
        print("🚀 Starting async template generation...")
        
        # Execute the task
        result = await self.generator_agent.execute_task(task)
        
        print(f"📊 Task status: {result.status}")
        if result.status == TaskStatus.COMPLETED:
            print(f"✅ Templates generated: {result.outputs.get('templates_created', 0)}")
            print(f"📈 Patterns analyzed: {result.outputs.get('patterns_analyzed', 0)}")
            print(f"📋 Generated templates: {result.outputs.get('generated_templates', [])}")
        else:
            print(f"❌ Task failed: {result.error}")
    
    def demo_advanced_features(self):
        """Demo advanced template engine features."""
        print("\n" + "="*60)
        print("🚀 DEMO 5: Advanced Features")
        print("="*60)
        
        # Demo template with metadata context
        print("Rendering template with full metadata context...")
        
        context = TemplateContext(
            variables={
                "name": "Alice",
                "project_name": "AdvancedDemo",
                "user_type": "developer",
                "user_id": 98765
            },
            metadata=TemplateMetadata(
                name="advanced_template",
                description="Advanced template with metadata",
                category="advanced",
                tags=["advanced", "demo"]
            ),
            template_path="welcome_message.jinja2",
            output_path="output.txt"
        )
        
        rendered = self.template_engine.render_template_with_metadata("welcome_message.jinja2", context)
        print("📄 Rendered with metadata context:")
        print("-" * 40)
        print(rendered[:300] + "..." if len(rendered) > 300 else rendered)
        print("-" * 40)
        
        # Demo template search with categories
        print("\nSearching templates by category...")
        frontend_templates = self.template_engine.list_templates(category="frontend")
        print(f"🎨 Frontend templates: {frontend_templates}")
        
        # Demo template update
        print("\nUpdating template...")
        new_content = "Updated template: Hello {{ name }}! Welcome to {{ project_name }}!"
        success = self.template_engine.update_template("welcome_message.jinja2", content=new_content)
        print(f"✅ Template update: {'Success' if success else 'Failed'}")
        
        # Verify update
        updated_template = self.template_engine.get_template("welcome_message.jinja2")
        print(f"📄 Updated content preview: {updated_template.source[:50]}...")
        
        # Demo template deletion
        print("\nDeleting test template...")
        success = self.template_engine.delete_template("invalid_template.jinja2")
        print(f"🗑️ Template deletion: {'Success' if success else 'Failed'}")
        
        # Final template count
        final_templates = self.template_engine.list_templates()
        print(f"📊 Final template count: {len(final_templates)}")
    
    def run_demo(self):
        """Run the complete demo."""
        print("🎯 ORCHESTRATOR AI - PHASE 4.3 TEMPLATE ENGINE DEMO")
        print("=" * 60)
        print("This demo showcases the complete template engine system")
        print("implemented in Phase 4.3 of Orchestrator AI.")
        print("=" * 60)
        
        try:
            # Run all demos
            self.demo_basic_template_operations()
            self.demo_template_validation()
            self.demo_template_generation()
            
            # Run async demo
            asyncio.run(self.demo_async_template_generation())
            
            self.demo_advanced_features()
            
            print("\n" + "="*60)
            print("🎉 DEMO COMPLETED SUCCESSFULLY!")
            print("="*60)
            print("The template engine system is now fully operational with:")
            print("✅ Jinja2 templating system")
            print("✅ Template repository management")
            print("✅ Template generation from code patterns")
            print("✅ Comprehensive validation mechanisms")
            print("✅ Advanced search and categorization")
            print("✅ Security and performance validation")
            print("✅ Async template generation with agents")
            
        except Exception as e:
            print(f"\n❌ Demo failed with error: {e}")
            raise
        finally:
            self.cleanup()


def main():
    """Main function to run the demo."""
    demo = TemplateEngineDemo()
    demo.run_demo()


if __name__ == "__main__":
    main() 