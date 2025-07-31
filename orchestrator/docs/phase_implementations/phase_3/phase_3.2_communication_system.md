# Phase 3.2: Communication System Implementation

## Overview

Phase 3.2 implements core communication infrastructure for Orchestrator AI, providing robust inter-agent communication, workflow orchestration, state management, and recovery mechanisms.

## Architecture

The communication system consists of four main components:

1. **Communication System** (`communication_system.py`): Core Temporal workflows and signal/query infrastructure
2. **Agent Workflows** (`agent_workflows.py`): Specialized workflows for different agent types
3. **State Management** (`state_manager.py`): Persistent state storage and coordination
4. **Communication Protocols** (`communication_protocols.py`): Inter-agent messaging and routing

## Component Details

### Communication System

**Core Classes:**
- **CommunicationManager**: Manages signal and query handling between workflows
- **AgentWorkflow**: Base workflow for agent execution with communication capabilities
- **OrchestratorWorkflow**: Workflow for orchestrating multiple agent workflows
- **WorkflowManager**: Manages workflow lifecycle and communication

**Signal Types:**
```python
class SignalType(str, Enum):
    TASK_UPDATE = "task_update"
    PROGRESS_REPORT = "progress_report"
    ERROR_REPORT = "error_report"
    TASK_COMPLETION = "task_completion"
    TASK_FAILURE = "task_failure"
```

**Query Types:**
```python
class QueryType(str, Enum):
    STATUS = "status"
    PROGRESS = "progress"
    TASK_DETAILS = "task_details"
    AGENT_STATUS = "agent_status"
```

### Agent Workflows

**Specialized Workflows:**
- **DevelopmentAgentWorkflow**: For frontend, backend, database, and testing agents
- **PlanningAgentWorkflow**: For requirements, planner, and critic agents
- **QAAgentWorkflow**: For test quality critic and code reviewer agents
- **CodeIntegrationWorkflow**: For code integration and conflict resolution

**Workflow Factory:**
```python
class AgentWorkflowFactory:
    @staticmethod
    def create_workflow(task_type: str):
        workflow_map = {
            "frontend_development": DevelopmentAgentWorkflow,
            "backend_development": DevelopmentAgentWorkflow,
            "planning": PlanningAgentWorkflow,
            "qa": QAAgentWorkflow,
            "code_integration": CodeIntegrationWorkflow
        }
        return workflow_map.get(task_type, DevelopmentAgentWorkflow)
```

### State Management

**Core Components:**
- **WorkflowStateStore**: Persistent storage for workflow states
- **StateCoordinator**: Coordinates state updates across workflows
- **StateRecoveryManager**: Manages state recovery and consistency

**State Persistence:**
```python
# State storage
state_store = WorkflowStateStore("workflow_states.json")
state_store.set_state(workflow_id, state)

# State recovery
recovered_state = state_store.get_state(workflow_id)
```

### Communication Protocols

**Message Types:**
```python
class MessageType(str, Enum):
    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    TASK_UPDATE = "task_update"
    HELP_REQUEST = "help_request"
    STATUS_QUERY = "status_query"
    ERROR_REPORT = "error_report"
```

**Message Routing:**
```python
# Register agent with capabilities
communication_protocol.register_agent(
    "frontend_agent",
    ["frontend_development", "react", "typescript"],
    [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE]
)

# Send task request
message = TaskRequestMessage(
    sender_id="orchestrator",
    receiver_id="",
    agent_capabilities=["frontend_development"],
    task=task
)
recipients = await communication_protocol.send_message(message)
```

## Usage Examples

### Starting a Development Workflow

```python
from src.workflows.communication_system import WorkflowManager
from src.models.task import Task

# Create task
task = Task(
    id="dev-task-1",
    description="Create React login component",
    expected_outputs=["LoginForm.tsx", "LoginForm.test.tsx"],
    success_criteria=["Component renders correctly", "Tests pass"]
)

# Start workflow
manager = WorkflowManager(client)
workflow_id = await manager.start_agent_workflow(
    task,
    {"agent_type": "frontend_dev"}
)
```

### Monitoring Workflow Progress

```python
# Query workflow status
status = await manager.query_workflow(
    workflow_id,
    QueryType.STATUS,
    {}
)

# Send progress update signal
await manager.signal_workflow(
    workflow_id,
    SignalType.PROGRESS_REPORT,
    {"progress": 75, "details": "Component styling complete"}
)
```

### Orchestrating Multiple Workflows

```python
# Create orchestrator task
orchestrator_task = Task(
    id="orchestrator-task-1",
    description="Build user authentication system",
    expected_outputs=["auth_system"],
    success_criteria=["All components work together"]
)

# Create child tasks
child_tasks = [
    Task(id="frontend-auth", description="Frontend auth components"),
    Task(id="backend-auth", description="Backend auth API"),
    Task(id="db-auth", description="Auth database schema")
]

# Start orchestrator workflow
workflow_id = await manager.start_orchestrator_workflow(
    orchestrator_task,
    child_tasks
)
```

### State Management and Recovery

```python
from src.workflows.state_manager import state_store, recovery_manager

# Check workflow state
state = state_store.get_state(workflow_id)
if state.status == TaskStatus.FAILED:
    # Attempt recovery
    success = await recovery_manager.recover_workflow_state(workflow_id)
```

## Integration

### MCP Server Integration

The communication system integrates with existing MCP server infrastructure:

```python
# Agents can use MCP servers through existing framework
agent = FrontendDevAgent(
    name="frontend_dev",
    capabilities=["react", "typescript"],
    instruction="Develop React components"
)

# Agent automatically has access to configured MCP servers
result = await agent.execute("Create a login form")
```

### Temporal Integration

All workflows are implemented as Temporal workflows, providing:
- **Durability**: Workflows survive system restarts
- **Retry Logic**: Automatic retry with exponential backoff
- **Timeout Handling**: Configurable timeouts for activities
- **Child Workflows**: Hierarchical workflow orchestration

## Testing

```bash
# Run all Phase 3.2 tests
pytest tests/test_communication_system.py -v
```

## Configuration

### Temporal Configuration

```python
# Connect to Temporal server
client = await Client.connect("localhost:7233")

# Create workflow manager
manager = WorkflowManager(client)
```

### State Storage Configuration

```python
# Custom storage path
state_store = WorkflowStateStore("custom_states.json")

# In-memory storage for testing
state_store = WorkflowStateStore(":memory:")
```

## Performance Considerations

### Scalability

- **Message Queues**: Asynchronous message processing prevents blocking
- **State Persistence**: Efficient JSON-based storage with lazy loading
- **Workflow Isolation**: Each workflow runs independently
- **Connection Pooling**: Reuse of Temporal client connections

### Monitoring

```python
# Get workflow metrics
workflow_metrics = state_monitor.get_workflow_metrics(workflow_id)

# Get system metrics
system_metrics = state_monitor.get_system_metrics()
```

## Conclusion

Phase 3.2 provides a robust, scalable communication infrastructure that enables Orchestrator AI to coordinate complex workflows across multiple agents. The implementation leverages Temporal's durability and reliability while providing flexible, extensible communication protocols. The system is designed to handle autonomous software development complexity while maintaining clear separation of concerns and providing comprehensive monitoring and recovery capabilities.

## Files Created/Modified

### New Files
- `src/workflows/communication_system.py`: Core communication infrastructure
- `src/workflows/agent_workflows.py`: Specialized agent workflows
- `src/workflows/state_manager.py`: State management system
- `src/workflows/communication_protocols.py`: Inter-agent communication protocols
- `tests/test_communication_system.py`: Comprehensive test suite

### Integration Points
- Integrates with existing agent framework from Phase 2
- Uses existing MCP server configuration
- Leverages existing Temporal setup
- Compatible with existing Task model 