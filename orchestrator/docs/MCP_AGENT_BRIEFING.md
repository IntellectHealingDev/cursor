# MCP Agent Framework Briefing

## Overview

The `mcp-agent` framework is a powerful system for building AI agents that can use tools, maintain context, and work together in complex workflows. This document provides essential information for implementing Phase 2 of the Orchestrator AI project.

## Core Concepts

### 1. Agents

An Agent in `mcp-agent` is a combination of:
- A Large Language Model (LLM)
- Access to tools via MCP servers
- Memory/context management
- Task execution capabilities

```python
from mcp_agent.agents.agent import Agent

class MyAgent(Agent):
    def __init__(self, name: str, instruction: str):
        super().__init__(
            name=name,
            instruction=instruction,
            server_names=["zen", "dockashell"],  # MCP servers to use
            llm_factory=AnthropicAugmentedLLM  # LLM provider
        )
```

### 2. LLM Integration

The framework provides `AugmentedLLM` classes that enhance LLMs with tool usage:

```python
from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM, RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

# Using an LLM
result = await agent.llm.generate_str(
    message="Your task here",
    request_params=RequestParams(
        model="claude-3-sonnet-20240229",
        temperature=0.7
    )
)
```

### 3. MCP Servers

MCP servers provide tools to agents. Key servers for our project:

- **Zen**: Advanced reasoning, planning, code review
  ```python
  # Server provides tools like:
  - planner: Task decomposition
  - codereview: Code analysis
  - analyze: Deep code understanding
  - debug: Systematic debugging
  ```

- **DockaShell**: Isolated development environment
  ```python
  # Provides:
  - Shell command execution
  - File operations
  - Container management
  ```

- **GitHub**: Repository management
  ```python
  # Capabilities:
  - Code access and search
  - PR/Issue management
  - Repository operations
  ```

### 4. Workflow Patterns

The framework provides several workflow patterns:

1. **Orchestrator**:
```python
from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator

class MyOrchestrator(Orchestrator):
    def __init__(self, available_agents: List[Agent]):
        super().__init__(
            llm_factory=AnthropicAugmentedLLM,
            available_agents=available_agents,
            plan_type="full"  # Dynamic planning
        )
```

2. **Parallel Execution**:
```python
from mcp_agent.workflows.parallel.parallel_llm import ParallelLLM

parallel_workflow = ParallelLLM(
    agents=[agent1, agent2],
    aggregation_strategy="consensus"
)
```

3. **Swarm Intelligence**:
```python
from mcp_agent.workflows.swarm.swarm import Swarm

swarm = Swarm(
    agents=[agent1, agent2, agent3],
    coordination_strategy="collaborative"
)
```

### 5. Application Structure

```
orchestrator/
├── src/
│   ├── agents/
│   │   ├── base.py          # Base agent classes
│   │   ├── requirements.py  # Requirements agent
│   │   ├── planner.py      # Planning agent
│   │   ├── critic.py       # Critic agent
│   │   └── development.py  # Development agents
│   ├── workflows/
│   │   ├── planning.py     # Planning workflows
│   │   ├── development.py  # Development workflows
│   │   └── qa.py          # QA workflows
│   └── utils/
│       ├── prompt_utils.py  # Prompt management
│       └── error_handling.py # Error handling
```

## Key Implementation Patterns

### 1. Agent Creation

```python
class SpecializedAgent(BaseDevAgent):
    def __init__(self):
        super().__init__(
            name="my_agent",
            capabilities=["capability1", "capability2"],
            instruction="""Detailed instructions for the agent's role
            and responsibilities.""",
            server_names=["zen", "dockashell"]
        )
```

### 2. Task Execution

```python
# Direct execution
result = await agent.execute(
    task_input="Task description",
    task_id="unique_id"
)

# Orchestrated execution
result = await orchestrator.delegate(
    task_input="Task description",
    agent_name="specialized_agent"
)
```

### 3. Error Handling

```python
from src.utils.error_handling import create_error, ErrorCode, ErrorSeverity

try:
    result = await agent.execute(task)
except Exception as e:
    error = create_error(
        error_code=ErrorCode.TOOL_EXECUTION_FAILED,
        message=str(e),
        severity=ErrorSeverity.HIGH,
        source_agent_id=agent.name,
        task_id=task.id
    )
```

### 4. Context Management

```python
from src.utils.prompt_utils import PromptContext, ContextMetadata

context = PromptContext(
    metadata=ContextMetadata(
        project_name="Orchestrator AI",
        github_repo="org/repo",
        agent_role="planner",
        agent_capabilities=["planning", "analysis"]
    ),
    task_context={
        "phase": "requirements",
        "scope": "user authentication"
    }
)

prompt = create_enhanced_prompt(
    task_description="Plan the user authentication module",
    context=context
)
```

## Essential Resources

1. **Framework Documentation**:
   - `orchestrator/mcp-agent/docs/`: Core documentation
   - `orchestrator/mcp-agent/examples/`: Example implementations

2. **MCP Server Documentation**:
   - Zen: `/root/code/IntellectualHealing/zen-mcp-server/docs/`
   - DockaShell: `github.com/anzax/dockashell/docs`
   - GitHub: `github.com/github/github-mcp-server/docs`

3. **Project Resources**:
   - Blueprint: `blueprint.txt`
   - Development Plans: `DEV_PLANS.md`
   - Base Implementations: `src/agents/base.py`

## Implementation Guidelines

1. **Agent Design**:
   - Keep agents focused and specialized
   - Use clear, detailed instructions
   - Leverage appropriate MCP servers
   - Implement proper error handling

2. **Workflow Design**:
   - Use appropriate workflow patterns
   - Implement proper task delegation
   - Handle errors and recovery
   - Maintain context and state

3. **Testing**:
   - Test agent capabilities individually
   - Test workflow interactions
   - Verify error handling
   - Check context management

4. **Security**:
   - Follow security guidelines in blueprint
   - Use proper access controls
   - Implement secure communication
   - Handle sensitive data properly

## Common Pitfalls

1. **Tool Access**:
   - Always verify MCP server availability
   - Handle tool failures gracefully
   - Use appropriate error handling

2. **Context Management**:
   - Maintain proper task context
   - Handle context updates properly
   - Verify context propagation

3. **Error Handling**:
   - Implement proper error reporting
   - Handle retries appropriately
   - Maintain error history

4. **Resource Management**:
   - Monitor resource usage
   - Implement proper cleanup
   - Handle container lifecycle

Remember: The framework is designed to be extensible and composable. Start with basic implementations and gradually add complexity as needed.