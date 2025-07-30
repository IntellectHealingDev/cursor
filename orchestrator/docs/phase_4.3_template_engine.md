# Phase 4.3: Template Engine Implementation

## Overview

Phase 4.3 implements a comprehensive template engine system for Orchestrator AI, designed to reduce LLM inference costs by using parameterized templates for common, repetitive coding tasks. This system moves Orchestrator AI from a "generate everything" to a "generate only what is novel" paradigm.

## Architecture

### Core Components

1. **TemplateEngine** (`src/utils/template_engine.py`)
   - Main template management system
   - Jinja2-based rendering with caching
   - Template CRUD operations
   - Search and categorization

2. **TemplateValidator** (`src/utils/template_validator.py`)
   - Comprehensive validation system
   - Syntax, security, and performance checks
   - Metadata validation
   - Best practices enforcement

3. **TemplateGeneratorAgent** (`src/agents/template_generator.py`)
   - Code pattern analysis
   - Automatic template generation
   - Pattern recognition for multiple languages
   - Frequency-based template creation

### Template Repository Structure

```
templates/
├── frontend/
│   ├── react_component.jinja2
│   └── react_component.jinja2.metadata.json
├── backend/
│   ├── fastapi_endpoint.jinja2
│   └── fastapi_endpoint.jinja2.metadata.json
├── database/
├── fullstack/
├── testing/
└── deployment/
```

## Implementation Details

### 1. Template Engine Core

The `TemplateEngine` class provides the foundation for template management:

```python
class TemplateEngine:
    def __init__(self, template_dirs: Optional[List[str]] = None):
        # Initialize with template directories
        # Set up Jinja2 environment with caching
    
    def create_template(self, name: str, content: str, metadata: TemplateMetadata) -> bool:
        # Create template file and metadata
        # Update caches
    
    def render_template(self, template_name: str, context: Dict[str, Any]) -> str:
        # Render template with context
        # Handle errors gracefully
    
    def validate_template(self, template_name: str) -> TemplateValidationResult:
        # Validate template syntax and metadata
        # Return validation status
```

**Key Features:**
- Template caching for performance
- Metadata management with JSON files
- Search and categorization
- Template hashing for change detection
- Global template engine instance management

### 2. Template Metadata System

The `TemplateMetadata` model provides structured information about templates:

```python
class TemplateMetadata(BaseModel):
    name: str
    version: str = "1.0.0"
    description: str
    author: str = "orchestrator-ai"
    created_at: datetime
    updated_at: datetime
    tags: List[str]
    category: str
    complexity: str  # low, medium, high
    dependencies: List[str]
    context_dependencies: Dict[str, str]
    validation_rules: Dict[str, Any]
    examples: List[Dict[str, Any]]
```

**Validation Rules:**
- Required variables specification
- Variable type definitions
- Context dependency requirements
- Usage examples

### 3. Template Validation System

The `TemplateValidator` provides comprehensive validation:

```python
class TemplateValidator:
    def validate_template(self, template_name: str) -> TemplateValidationResult:
        # Perform all validation checks
        # Return validation status with errors/warnings
    
    def _validate_syntax(self, template_name: str, template: Template) -> List[ValidationResult]:
        # Check Jinja2 syntax
    
    def _validate_security(self, template_name: str, template: Template) -> List[ValidationResult]:
        # Check for dangerous patterns
        # Validate file system access
    
    def _validate_best_practices(self, template_name: str, template: Template) -> List[ValidationResult]:
        # Check line length, indentation
        # Validate variable usage
    
    def _validate_metadata(self, template_name: str, metadata: TemplateMetadata) -> List[ValidationResult]:
        # Validate required fields
        # Check complexity values
    
    def _validate_variables(self, template_name: str, template: Template, metadata: Optional[TemplateMetadata]) -> List[ValidationResult]:
        # Check required variables
        # Validate variable types
    
    def _validate_performance(self, template_name: str, template: Template) -> List[ValidationResult]:
        # Check template size
        # Validate nested loops
        # Analyze complex expressions
```

**Security Checks:**
- Dangerous attribute access (`__class__`, `__dict__`, etc.)
- File system access patterns
- Eval/exec usage detection
- Import access validation

**Performance Checks:**
- Template size limits
- Nested loop detection
- Complex expression analysis
- Deep attribute access warnings

### 4. Template Generation System

The `TemplateGeneratorAgent` analyzes code patterns and generates templates:

```python
class TemplateGeneratorAgent(BaseAgent):
    def __init__(self):
        # Initialize pattern analyzers for different languages
    
    async def execute_task(self, task: Task) -> Task:
        # Execute template generation task
        # Analyze source code for patterns
        # Generate templates from patterns
    
    def _analyze_source_code(self, source_path: str, threshold: int) -> List[CodePattern]:
        # Find source files
        # Analyze patterns by language
        # Group similar patterns
    
    def _analyze_python_patterns(self, content: str, file_path: Path) -> List[CodePattern]:
        # Parse Python AST
        # Extract function and class patterns
        # Identify variables and complexity
    
    def _analyze_typescript_patterns(self, content: str, file_path: Path) -> List[CodePattern]:
        # Use regex patterns for TypeScript
        # Extract interface and function patterns
        # Identify React components
    
    def _generate_template_from_pattern(self, pattern: CodePattern, template_name: str, category: str) -> bool:
        # Convert pattern to Jinja2 template
        # Create metadata
        # Save template and metadata
```

**Supported Languages:**
- Python (functions, classes, imports)
- TypeScript (interfaces, functions)
- JavaScript (arrow functions)
- React (components, props)

**Pattern Recognition:**
- Function definitions with parameters
- Class definitions with methods
- Interface definitions with properties
- React component patterns
- Import statements

### 5. Template Context System

The `TemplateContext` provides rich context for template rendering:

```python
@dataclass
class TemplateContext:
    variables: Dict[str, Any]
    metadata: TemplateMetadata
    template_path: str
    output_path: Optional[str] = None
```

This allows templates to access:
- Template variables
- Metadata information
- File paths
- Timestamps
- Additional context

## Usage Examples

### 1. Creating a Template

```python
from src.utils.template_engine import TemplateEngine, TemplateMetadata

# Initialize template engine
engine = TemplateEngine()

# Create template metadata
metadata = TemplateMetadata(
    name="user_card",
    description="A user card component for React",
    category="frontend",
    tags=["react", "component", "user"],
    complexity="low",
    validation_rules={
        "required_variables": ["user", "onEdit"],
        "variable_types": {
            "user": "User",
            "onEdit": "function"
        }
    }
)

# Create template
template_content = """
const UserCard: React.FC<UserCardProps> = ({ {{ user }}, {{ onEdit }}) => {
    return (
        <div className="user-card">
            <h3>{{ user.name }}</h3>
            <p>{{ user.email }}</p>
            <button onClick={() => {{ onEdit }}({{ user }})}>Edit</button>
        </div>
    );
};
"""

success = engine.create_template("user_card.jinja2", template_content, metadata)
```

### 2. Rendering a Template

```python
# Render template with context
context = {
    "user": "user",
    "onEdit": "onEdit"
}

rendered = engine.render_template("user_card.jinja2", context)
print(rendered)
```

### 3. Validating Templates

```python
from src.utils.template_validator import TemplateValidator

validator = TemplateValidator(engine)
result = validator.validate_template("user_card.jinja2")

if result.is_valid:
    print("Template is valid!")
else:
    print("Template has errors:")
    for error in result.errors:
        print(f"  - {error}")
```

### 4. Generating Templates from Code

```python
from src.agents.template_generator import TemplateGeneratorAgent
from src.models.task import Task, TaskStatus

# Create template generation task
task = Task(
    id="generate_templates",
    description="Generate templates from source code",
    context={
        "template_generation": {
            "source_code_path": "/path/to/source",
            "output_template_name": "auto_generated",
            "template_category": "frontend",
            "pattern_threshold": 2
        }
    }
)

# Execute task
agent = TemplateGeneratorAgent()
result = await agent.execute_task(task)

if result.status == TaskStatus.COMPLETED:
    print(f"Generated {result.outputs['templates_created']} templates")
```

## Integration with Orchestrator AI

### 1. Cost Optimization

The template engine integrates with the cost optimization strategy:

- **Classifier Agent Integration**: Routes simple tasks to templates instead of LLMs
- **Template Caching**: Reduces repeated template loading
- **Pattern Recognition**: Automatically creates templates from successful code patterns

### 2. Agent Workflow Integration

Templates integrate with the agent workflow system:

- **Template Generation Phase**: After successful development, agents can templatize code
- **Template Usage**: Agents can use templates for common tasks
- **Validation Integration**: Templates are validated before use

### 3. MCP Server Integration

The template engine can be exposed as MCP tools:

```python
# Example MCP tool integration
@tool
def render_template(template_name: str, context: Dict[str, Any]) -> str:
    """Render a template with the given context."""
    engine = get_template_engine()
    return engine.render_template(template_name, context)

@tool
def search_templates(query: str, category: Optional[str] = None) -> List[str]:
    """Search for templates by query and category."""
    engine = get_template_engine()
    return engine.search_templates(query, category)
```

## Testing

### Test Coverage

The template engine includes comprehensive tests:

- **Unit Tests**: Individual component testing
- **Integration Tests**: End-to-end workflow testing
- **Security Tests**: Validation of security checks
- **Performance Tests**: Template rendering performance

### Test Structure

```python
class TestTemplateEngine:
    def test_template_creation(self):
        # Test template creation
    
    def test_template_rendering(self):
        # Test template rendering
    
    def test_template_validation(self):
        # Test validation system

class TestTemplateValidator:
    def test_syntax_validation(self):
        # Test syntax checking
    
    def test_security_validation(self):
        # Test security checks
    
    def test_performance_validation(self):
        # Test performance analysis

class TestTemplateGeneratorAgent:
    def test_pattern_analysis(self):
        # Test pattern recognition
    
    def test_template_generation(self):
        # Test template creation from patterns
```

## Demo

A comprehensive demo is available at `examples/phase_4_3_template_engine_demo.py` that showcases:

1. **Basic Template Operations**: Creation, rendering, searching
2. **Template Validation**: Syntax, security, and performance checks
3. **Template Generation**: Pattern analysis and template creation
4. **Async Generation**: Agent-based template generation
5. **Advanced Features**: Metadata context, categorization, updates

## Performance Considerations

### Optimization Strategies

1. **Template Caching**: Templates are cached in memory for fast access
2. **Lazy Loading**: Templates are loaded only when needed
3. **Pattern Grouping**: Similar patterns are grouped to reduce redundancy
4. **Validation Caching**: Validation results are cached for performance

### Monitoring

The system includes performance monitoring:

- Template rendering time
- Cache hit rates
- Validation performance
- Pattern analysis efficiency

## Security Considerations

### Security Measures

1. **Template Sandboxing**: Templates run in isolated environments
2. **Security Validation**: Automatic detection of dangerous patterns
3. **Input Validation**: All template inputs are validated
4. **Access Control**: Template access is controlled and logged

### Security Checks

- Dangerous attribute access prevention
- File system access monitoring
- Code injection prevention
- Resource usage limits

## Future Enhancements

### Planned Features

1. **Template Versioning**: Version control for templates
2. **Template Sharing**: Repository for sharing templates
3. **Advanced Pattern Recognition**: More sophisticated pattern detection
4. **Template Optimization**: Automatic template optimization
5. **Integration with Cookbook**: Template integration with the Cookbook system

### Scalability Improvements

1. **Distributed Caching**: Redis-based template caching
2. **Template CDN**: Content delivery for templates
3. **Load Balancing**: Template rendering load balancing
4. **Auto-scaling**: Automatic scaling based on usage

## Conclusion

Phase 4.3 successfully implements a comprehensive template engine system that:

- **Reduces LLM Costs**: By using templates for common tasks
- **Improves Performance**: Through caching and optimization
- **Ensures Quality**: Through comprehensive validation
- **Enables Automation**: Through pattern recognition and generation
- **Provides Security**: Through validation and sandboxing

The template engine is now ready for integration with the broader Orchestrator AI system and will significantly improve the efficiency and cost-effectiveness of autonomous development. 