"""
Template Generator Agent for Orchestrator AI

This agent analyzes existing code and generates reusable templates from it,
helping to reduce LLM inference costs by templatizing common patterns.
"""

import re
import ast
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass

from pydantic import BaseModel, Field
from loguru import logger

from ..models.task import Task, TaskStatus
from ..utils.template_engine import TemplateEngine, TemplateMetadata, TemplateContext
from .base import BaseAgent


@dataclass
class CodePattern:
    """Represents a code pattern that can be templatized."""
    pattern_type: str
    code: str
    variables: Set[str]
    frequency: int
    complexity: str
    category: str


class TemplateGenerationTask(BaseModel):
    """Task model for template generation."""
    source_code_path: str = Field(..., description="Path to source code to analyze")
    output_template_name: str = Field(..., description="Name for the generated template")
    template_category: str = Field(..., description="Category for the template")
    pattern_threshold: int = Field(default=2, description="Minimum frequency to consider a pattern")
    complexity_filter: Optional[str] = Field(None, description="Filter by complexity level")


class TemplateGeneratorAgent(BaseAgent):
    """
    Agent responsible for analyzing code and generating reusable templates.
    
    This agent implements the "templatization phase" mentioned in the blueprint,
    where successful code patterns are converted into reusable templates.
    """
    
    def __init__(self):
        super().__init__("template_generator")
        self.template_engine = TemplateEngine()
        self.pattern_analyzers = {
            'python': self._analyze_python_patterns,
            'typescript': self._analyze_typescript_patterns,
            'javascript': self._analyze_javascript_patterns,
            'react': self._analyze_react_patterns,
        }
    
    async def execute_task(self, task: Task) -> Task:
        """Execute a template generation task."""
        try:
            task.status = TaskStatus.IN_PROGRESS
            
            # Parse task data
            generation_task = TemplateGenerationTask(**task.context.get('template_generation', {}))
            
            # Analyze source code for patterns
            patterns = await self._analyze_source_code(
                generation_task.source_code_path,
                generation_task.pattern_threshold
            )
            
            # Filter patterns by complexity if specified
            if generation_task.complexity_filter:
                patterns = [p for p in patterns if p.complexity == generation_task.complexity_filter]
            
            # Generate templates from patterns
            generated_templates = []
            for pattern in patterns:
                template_name = f"{generation_task.output_template_name}_{pattern.pattern_type}"
                success = await self._generate_template_from_pattern(
                    pattern, template_name, generation_task.template_category
                )
                if success:
                    generated_templates.append(template_name)
            
            # Update task with results
            task.status = TaskStatus.COMPLETED
            task.outputs = {
                'generated_templates': generated_templates,
                'patterns_analyzed': len(patterns),
                'templates_created': len(generated_templates)
            }
            
            logger.info(f"Generated {len(generated_templates)} templates from {len(patterns)} patterns")
            
        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            logger.error(f"Template generation failed: {e}")
        
        return task
    
    async def _analyze_source_code(self, source_path: str, threshold: int) -> List[CodePattern]:
        """Analyze source code for recurring patterns."""
        patterns = []
        source_files = self._find_source_files(source_path)
        
        for file_path in source_files:
            file_extension = file_path.suffix.lower()
            language = self._get_language_from_extension(file_extension)
            
            if language in self.pattern_analyzers:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    file_patterns = self.pattern_analyzers[language](content, file_path)
                    patterns.extend(file_patterns)
                    
                except Exception as e:
                    logger.warning(f"Failed to analyze {file_path}: {e}")
        
        # Group patterns by similarity and count frequency
        grouped_patterns = self._group_similar_patterns(patterns)
        
        # Filter by threshold
        filtered_patterns = [
            pattern for pattern in grouped_patterns 
            if pattern.frequency >= threshold
        ]
        
        return filtered_patterns
    
    def _find_source_files(self, source_path: str) -> List[Path]:
        """Find all source code files in the given path."""
        source_dir = Path(source_path)
        if not source_dir.exists():
            return []
        
        source_files = []
        extensions = {'.py', '.ts', '.tsx', '.js', '.jsx', '.vue', '.jsx'}
        
        for file_path in source_dir.rglob('*'):
            if file_path.is_file() and file_path.suffix.lower() in extensions:
                source_files.append(file_path)
        
        return source_files
    
    def _get_language_from_extension(self, extension: str) -> str:
        """Map file extension to language."""
        extension_map = {
            '.py': 'python',
            '.ts': 'typescript',
            '.tsx': 'react',
            '.js': 'javascript',
            '.jsx': 'react',
            '.vue': 'vue'
        }
        return extension_map.get(extension, 'unknown')
    
    def _analyze_python_patterns(self, content: str, file_path: Path) -> List[CodePattern]:
        """Analyze Python code for common patterns."""
        patterns = []
        
        try:
            tree = ast.parse(content)
            
            # Analyze function definitions
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    pattern = self._extract_function_pattern(node, content)
                    if pattern:
                        patterns.append(pattern)
                
                elif isinstance(node, ast.ClassDef):
                    pattern = self._extract_class_pattern(node, content)
                    if pattern:
                        patterns.append(pattern)
                
                elif isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
                    pattern = self._extract_import_pattern(node, content)
                    if pattern:
                        patterns.append(pattern)
        
        except SyntaxError:
            logger.warning(f"Syntax error in {file_path}")
        
        return patterns
    
    def _analyze_typescript_patterns(self, content: str, file_path: Path) -> List[CodePattern]:
        """Analyze TypeScript code for common patterns."""
        patterns = []
        
        # Extract interface definitions
        interface_pattern = r'interface\s+(\w+)\s*\{([^}]+)\}'
        for match in re.finditer(interface_pattern, content, re.MULTILINE):
            interface_name = match.group(1)
            interface_body = match.group(2)
            
            # Extract property names as variables
            properties = re.findall(r'(\w+)\s*:\s*\w+', interface_body)
            variables = set(properties)
            
            patterns.append(CodePattern(
                pattern_type='interface',
                code=match.group(0),
                variables=variables,
                frequency=1,
                complexity='low',
                category='typescript'
            ))
        
        # Extract function definitions
        function_pattern = r'(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)\s*:\s*(\w+)\s*\{([^}]+)\}'
        for match in re.finditer(function_pattern, content, re.MULTILINE):
            func_name = match.group(1)
            params = match.group(2)
            return_type = match.group(3)
            func_body = match.group(4)
            
            # Extract parameter names as variables
            param_vars = set(re.findall(r'(\w+)\s*:\s*\w+', params))
            body_vars = set(re.findall(r'\{(\w+)\}', func_body))
            variables = param_vars.union(body_vars)
            
            patterns.append(CodePattern(
                pattern_type='function',
                code=match.group(0),
                variables=variables,
                frequency=1,
                complexity='medium',
                category='typescript'
            ))
        
        return patterns
    
    def _analyze_javascript_patterns(self, content: str, file_path: Path) -> List[CodePattern]:
        """Analyze JavaScript code for common patterns."""
        patterns = []
        
        # Extract arrow functions
        arrow_function_pattern = r'const\s+(\w+)\s*=\s*\(([^)]*)\)\s*=>\s*\{([^}]+)\}'
        for match in re.finditer(arrow_function_pattern, content, re.MULTILINE):
            func_name = match.group(1)
            params = match.group(2)
            func_body = match.group(3)
            
            param_vars = set(re.findall(r'(\w+)', params))
            body_vars = set(re.findall(r'\{(\w+)\}', func_body))
            variables = param_vars.union(body_vars)
            
            patterns.append(CodePattern(
                pattern_type='arrow_function',
                code=match.group(0),
                variables=variables,
                frequency=1,
                complexity='low',
                category='javascript'
            ))
        
        return patterns
    
    def _analyze_react_patterns(self, content: str, file_path: Path) -> List[CodePattern]:
        """Analyze React code for common patterns."""
        patterns = []
        
        # Extract React components
        component_pattern = r'(?:export\s+)?(?:const|function)\s+(\w+)\s*[:=]\s*(?:React\.)?FC<[^>]*>\s*=\s*\([^)]*\)\s*=>\s*\{([^}]+)\}'
        for match in re.finditer(component_pattern, content, re.MULTILINE):
            component_name = match.group(1)
            component_body = match.group(2)
            
            # Extract JSX props and variables
            prop_vars = set(re.findall(r'\{(\w+)\}', component_body))
            tag_vars = set(re.findall(r'<(\w+)', component_body))
            variables = prop_vars.union(tag_vars)
            
            patterns.append(CodePattern(
                pattern_type='react_component',
                code=match.group(0),
                variables=variables,
                frequency=1,
                complexity='medium',
                category='react'
            ))
        
        return patterns
    
    def _extract_function_pattern(self, node: ast.FunctionDef, content: str) -> Optional[CodePattern]:
        """Extract pattern from a Python function definition."""
        # Get function source code
        start_line = node.lineno - 1
        end_line = node.end_lineno if hasattr(node, 'end_lineno') else node.lineno
        
        lines = content.split('\n')
        function_code = '\n'.join(lines[start_line:end_line])
        
        # Extract variable names
        variables = set()
        for arg in node.args.args:
            variables.add(arg.arg)
        
        for stmt in ast.walk(node):
            if isinstance(stmt, ast.Name):
                variables.add(stmt.id)
        
        return CodePattern(
            pattern_type='function',
            code=function_code,
            variables=variables,
            frequency=1,
            complexity='medium',
            category='python'
        )
    
    def _extract_class_pattern(self, node: ast.ClassDef, content: str) -> Optional[CodePattern]:
        """Extract pattern from a Python class definition."""
        start_line = node.lineno - 1
        end_line = node.end_lineno if hasattr(node, 'end_lineno') else node.lineno
        
        lines = content.split('\n')
        class_code = '\n'.join(lines[start_line:end_line])
        
        # Extract method names and attributes
        variables = set()
        for stmt in node.body:
            if isinstance(stmt, ast.FunctionDef):
                variables.add(stmt.name)
            elif isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    if isinstance(target, ast.Name):
                        variables.add(target.id)
        
        return CodePattern(
            pattern_type='class',
            code=class_code,
            variables=variables,
            frequency=1,
            complexity='high',
            category='python'
        )
    
    def _extract_import_pattern(self, node: ast.Import, content: str) -> Optional[CodePattern]:
        """Extract pattern from Python import statements."""
        # This is a simplified implementation
        return None
    
    def _group_similar_patterns(self, patterns: List[CodePattern]) -> List[CodePattern]:
        """Group similar patterns and count their frequency."""
        pattern_groups = {}
        
        for pattern in patterns:
            # Create a key based on pattern type and structure
            key = f"{pattern.pattern_type}_{pattern.category}"
            
            if key not in pattern_groups:
                pattern_groups[key] = []
            pattern_groups[key].append(pattern)
        
        # Merge similar patterns
        merged_patterns = []
        for key, group in pattern_groups.items():
            if len(group) > 1:
                # Use the first pattern as base and update frequency
                base_pattern = group[0]
                base_pattern.frequency = len(group)
                merged_patterns.append(base_pattern)
            else:
                merged_patterns.append(group[0])
        
        return merged_patterns
    
    async def _generate_template_from_pattern(self, pattern: CodePattern, template_name: str, category: str) -> bool:
        """Generate a template from a code pattern."""
        try:
            # Convert pattern to template content
            template_content = self._convert_pattern_to_template(pattern)
            
            # Create metadata
            metadata = TemplateMetadata(
                name=template_name,
                description=f"Auto-generated template from {pattern.pattern_type} pattern",
                category=category,
                tags=[pattern.pattern_type, pattern.category, 'auto-generated'],
                complexity=pattern.complexity,
                dependencies=self._get_dependencies_for_pattern(pattern),
                context_dependencies=self._get_context_dependencies_for_pattern(pattern),
                validation_rules={
                    'required_variables': list(pattern.variables),
                    'variable_types': self._infer_variable_types(pattern)
                }
            )
            
            # Create the template
            success = self.template_engine.create_template(template_name, template_content, metadata)
            
            if success:
                logger.info(f"Generated template: {template_name}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to generate template from pattern: {e}")
            return False
    
    def _convert_pattern_to_template(self, pattern: CodePattern) -> str:
        """Convert a code pattern to a Jinja2 template."""
        template_content = pattern.code
        
        # Replace variable names with Jinja2 template variables
        for var in pattern.variables:
            # Use a more sophisticated replacement strategy
            template_content = re.sub(
                rf'\b{re.escape(var)}\b',
                f'{{{{ {var} }}}}',
                template_content
            )
        
        return template_content
    
    def _get_dependencies_for_pattern(self, pattern: CodePattern) -> List[str]:
        """Get dependencies for a pattern based on its category."""
        dependency_map = {
            'python': ['python'],
            'typescript': ['typescript'],
            'javascript': ['javascript'],
            'react': ['react', 'typescript'],
            'fastapi': ['fastapi', 'pydantic'],
            'sqlalchemy': ['sqlalchemy', 'python']
        }
        
        return dependency_map.get(pattern.category, [])
    
    def _get_context_dependencies_for_pattern(self, pattern: CodePattern) -> Dict[str, str]:
        """Get context dependencies for a pattern."""
        context_map = {
            'python': {'python_version': '>=3.8'},
            'typescript': {'typescript_version': '>=4.0.0'},
            'react': {'react_version': '>=16.8.0'},
            'fastapi': {'fastapi_version': '>=0.100.0'}
        }
        
        return context_map.get(pattern.category, {})
    
    def _infer_variable_types(self, pattern: CodePattern) -> Dict[str, str]:
        """Infer variable types from the pattern."""
        # This is a simplified implementation
        # In a full implementation, you'd analyze the code more deeply
        types = {}
        for var in pattern.variables:
            # Default to string for most variables
            types[var] = 'string'
            
            # Some common patterns
            if var.endswith('_id'):
                types[var] = 'number'
            elif var.endswith('_list') or var.endswith('_array'):
                types[var] = 'array'
            elif var.endswith('_bool') or var.startswith('is_'):
                types[var] = 'boolean'
        
        return types 