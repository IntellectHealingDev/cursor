"""
Utilities for managing and augmenting prompts with context.
"""
from typing import Any, Dict, Optional
from pydantic import BaseModel

class ContextMetadata(BaseModel):
    """Metadata about the current execution context"""
    project_name: str
    github_repo: str
    agent_role: str
    agent_capabilities: list[str]

class PromptContext(BaseModel):
    """Full context for prompt generation"""
    metadata: ContextMetadata
    task_context: Dict[str, Any]
    success_criteria: Optional[list[str]] = None
    attempt_history: Optional[list[Dict[str, Any]]] = None

def create_base_prompt(context: PromptContext) -> str:
    """Create a base prompt with global context"""
    prompt = f"""You are an AI agent working on the {context.metadata.project_name} project.
GitHub Repository: {context.metadata.github_repo}
Your Role: {context.metadata.agent_role}
Your Capabilities: {', '.join(context.metadata.agent_capabilities)}

General Guidelines:
- Always strive for efficiency and maintainability
- Use DockaShell for shell interactions
- Leverage Zen tools for complex reasoning
- Follow project coding standards
- Ensure security best practices
"""
    return prompt

def add_task_context(base_prompt: str, context: PromptContext) -> str:
    """Add task-specific context to the base prompt"""
    prompt = base_prompt + "\n\nTask Context:\n"
    
    # Add task-specific context
    for key, value in context.task_context.items():
        prompt += f"- {key}: {value}\n"
        
    # Add success criteria if present
    if context.success_criteria:
        prompt += "\nSuccess Criteria:\n"
        for criterion in context.success_criteria:
            prompt += f"- {criterion}\n"
            
    # Add attempt history if present
    if context.attempt_history:
        prompt += "\nPrevious Attempts:\n"
        for attempt in context.attempt_history:
            prompt += f"- Attempt {attempt.get('attempt_number', '?')}: {attempt.get('result', 'Unknown')}\n"
            if attempt.get('error'):
                prompt += f"  Error: {attempt['error']}\n"
                
    return prompt

def create_enhanced_prompt(
    task_description: str,
    context: PromptContext
) -> str:
    """Create a complete prompt with all context"""
    base = create_base_prompt(context)
    with_context = add_task_context(base, context)
    
    # Add the actual task description
    final_prompt = f"{with_context}\n\nTask Description:\n{task_description}\n\n"
    final_prompt += "Please complete this task according to the provided context and guidelines."
    
    return final_prompt