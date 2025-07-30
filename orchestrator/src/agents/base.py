"""
Base agent implementations for the Orchestrator AI system.
"""
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM, RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

class TaskMetadata(BaseModel):
    """Metadata for tracking task execution"""
    attempt_count: int = 0
    last_error: Optional[str] = None
    execution_time: float = 0.0
    agent_id: str
    confidence_score: float = Field(ge=0.0, le=1.0)

class BaseDevAgent(Agent):
    """Base class for all development-focused agents in the system.
    
    This implementation properly leverages mcp-agent's Agent framework with:
    - Tool access through MCP servers
    - Built-in LLM integration
    - Memory system for context
    - Human input handling
    """
    
    def __init__(
        self,
        name: str,
        capabilities: List[str],
        instruction: str,
        llm_factory: type[AugmentedLLM] = AnthropicAugmentedLLM,
        server_names: Optional[List[str]] = None,
        **kwargs
    ):
        # Default to core development servers if none specified
        if server_names is None:
            server_names = ["zen", "dockashell", "github"]
            
        # Enhance instruction with capabilities
        full_instruction = f"{instruction}\n\nYour capabilities are: {', '.join(capabilities)}"
        
        super().__init__(
            name=name,
            instruction=full_instruction,
            server_names=server_names,
            llm_factory=llm_factory,
            **kwargs
        )
        
        self.capabilities = capabilities
        self._metadata: Dict[str, TaskMetadata] = {}

    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute a task using the agent's configured LLM and tools.
        
        Args:
            task_input: The task description or query
            **kwargs: Additional execution parameters
            
        Returns:
            The task result as a string
        """
        try:
            # Create task metadata
            task_id = kwargs.get("task_id", "unknown")
            self._metadata[task_id] = TaskMetadata(
                agent_id=self.name,
                confidence_score=1.0  # Will be updated by LLM
            )
            
            # Execute via augmented LLM
            result = await self.llm.generate_str(
                message=task_input,
                request_params=RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.7
                )
            )
            
            # Update metadata
            if task_id in self._metadata:
                self._metadata[task_id].confidence_score = getattr(
                    self.llm, "last_confidence_score", 1.0
                )
            
            return result
            
        except Exception as e:
            logger.exception(f"Error in agent {self.name} executing task")
            if task_id in self._metadata:
                self._metadata[task_id].last_error = str(e)
                self._metadata[task_id].attempt_count += 1
            raise

    def get_task_metadata(self, task_id: str) -> Optional[TaskMetadata]:
        """Get metadata for a specific task execution"""
        return self._metadata.get(task_id)

class DevOrchestrator(Agent):
    """Base class for development orchestrator agents.
    
    Provides core orchestration capabilities while properly leveraging
    mcp-agent's Agent framework.
    """
    
    def __init__(
        self,
        name: str,
        child_agents: List[BaseDevAgent],
        instruction: str,
        llm_factory: type[AugmentedLLM] = AnthropicAugmentedLLM,
        **kwargs
    ):
        # Register all child agents' servers
        server_names = set()
        for agent in child_agents:
            server_names.update(agent.server_names)
            
        super().__init__(
            name=name,
            instruction=instruction,
            server_names=list(server_names),
            llm_factory=llm_factory,
            **kwargs
        )
        
        self.child_agents = {agent.name: agent for agent in child_agents}
        
    async def delegate(
        self,
        task_input: str,
        agent_name: str,
        **kwargs
    ) -> str:
        """Delegate a task to a specific child agent"""
        agent = self.child_agents.get(agent_name)
        if not agent:
            raise ValueError(
                f"Agent {agent_name} not found. Available agents: {list(self.child_agents.keys())}"
            )
            
        return await agent.execute(task_input, **kwargs)
        
    def get_agent_by_capability(
        self,
        capability: str
    ) -> Optional[BaseDevAgent]:
        """Find an agent with a specific capability"""
        for agent in self.child_agents.values():
            if capability in agent.capabilities:
                return agent
        return None