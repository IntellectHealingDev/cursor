from typing import Dict, Optional
from ..models.task import Task


def create_base_context() -> str:
    """Create the base context that should be included in all prompts."""
    return """You are an AI agent in the Orchestrator AI system, designed to autonomously develop web applications.
Your actions should always prioritize:
1. Code quality and best practices
2. Security and data privacy
3. Efficient resource utilization
4. Clear documentation and maintainability

Always use DockaShell for shell interactions and leverage Zen tools for complex reasoning tasks."""


def create_task_context(task: Task) -> str:
    """Create context specific to a task."""
    context = f"""Task ID: {task.id}
Description: {task.description}

Expected Outputs:
{chr(10).join(f'- {output}' for output in task.expected_outputs)}

Success Criteria:
{chr(10).join(f'- {criterion}' for criterion in task.success_criteria)}"""

    if task.attempt_history:
        context += "\n\nPrevious Attempts:\n"
        for attempt in task.attempt_history:
            context += f"- {attempt.timestamp}: {attempt.status.value}"
            if attempt.error_message:
                context += f" (Error: {attempt.error_message})"
            context += "\n"

    return context


def inject_context(prompt: str, task: Optional[Task] = None, additional_context: Optional[Dict] = None) -> str:
    """Inject all relevant context into a prompt."""
    final_prompt = create_base_context()
    
    if task:
        final_prompt += f"\n\n{create_task_context(task)}"
    
    if additional_context:
        final_prompt += "\n\nAdditional Context:\n"
        for key, value in additional_context.items():
            final_prompt += f"{key}: {value}\n"
    
    final_prompt += f"\n\nSpecific Instructions:\n{prompt}"
    
    return final_prompt 