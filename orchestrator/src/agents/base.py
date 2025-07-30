from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from loguru import logger

from mcp_agent import Agent, AgentContext
from ..models.task import Task, TaskStatus


class BaseAgent(Agent, ABC):
    """Base class for all agents in the system."""
    
    def __init__(self, agent_id: str, capabilities: List[str], **kwargs):
        super().__init__(**kwargs)
        self.agent_id = agent_id
        self.capabilities = capabilities

    @abstractmethod
    async def execute_task(self, task: Task, context: AgentContext) -> Task:
        """Execute the given task and return the updated task."""
        pass

    def validate_task(self, task: Task) -> bool:
        """Validate that the task is appropriate for this agent."""
        return True

    async def handle_task(self, task: Task, context: AgentContext) -> Task:
        """Main entry point for task handling with error management."""
        if not self.validate_task(task):
            task.mark_failed(
                f"Task validation failed for agent {self.agent_id}",
                {"capabilities": self.capabilities},
                self.agent_id
            )
            return task

        task.assigned_agent_id = self.agent_id
        task.add_attempt(TaskStatus.IN_PROGRESS, agent_id=self.agent_id)

        try:
            return await self.execute_task(task, context)
        except Exception as e:
            logger.exception(f"Error executing task {task.id}")
            task.mark_failed(
                str(e),
                {"exception_type": type(e).__name__},
                self.agent_id
            )
            return task


class OrchestrationAgent(BaseAgent):
    """Base class for agents that orchestrate other agents."""
    
    def __init__(self, agent_id: str, capabilities: List[str], **kwargs):
        super().__init__(agent_id, capabilities, **kwargs)
        self.child_agents: Dict[str, BaseAgent] = {}

    def register_child_agent(self, agent: BaseAgent) -> None:
        """Register a child agent with this orchestrator."""
        self.child_agents[agent.agent_id] = agent

    def get_child_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """Get a child agent by ID."""
        return self.child_agents.get(agent_id)

    async def delegate_task(self, task: Task, agent_id: str, context: AgentContext) -> Task:
        """Delegate a task to a specific child agent."""
        agent = self.get_child_agent(agent_id)
        if not agent:
            task.mark_failed(
                f"Child agent {agent_id} not found",
                {"available_agents": list(self.child_agents.keys())},
                self.agent_id
            )
            return task
            
        return await agent.handle_task(task, context) 