# Phase 1.2 & 1.3: Base Agent Framework and Docker Infrastructure

## Overview
Establishes foundational components for autonomous web application development.

## Phase 1.2: Base Agent Framework

### Core Dependencies
```python
pydantic>=2.5.0        # Data validation and settings management
mcp-agent>=0.1.0       # Core agent framework
opentelemetry-api>=1.21.0      # Distributed tracing
opentelemetry-sdk>=1.21.0      # OpenTelemetry implementation
docker>=7.0.0          # Docker SDK for Python
jinja2>=3.1.0          # Template rendering
python-dotenv>=1.0.0   # Environment variable management
loguru>=0.7.0          # Enhanced logging
```

### Task Model (`src/models/task.py`)
Fundamental data structure for work units using Pydantic validation.

**TaskStatus Enum**: PENDING, IN_PROGRESS, COMPLETED, FAILED, RETRYING, CANCELLED

**AttemptRecord Model**: Tracks individual task attempts with timestamps, status, errors, and agent info

**Task Model**: Core fields include id, description, expected_outputs, success_criteria, context, status tracking, and helper methods (add_attempt, mark_complete, mark_failed)

### Base Agent Classes (`src/agents/base.py`)
Two foundational agent classes:

1. **BaseAgent**: Abstract base class with execute_task(), validate_task(), handle_task() methods
2. **OrchestrationAgent**: Extends BaseAgent for hierarchical task management with child agent registration and task delegation

### Prompt Utilities (`src/utils/prompt_utils.py`)
Utilities for consistent prompt generation:
- `create_base_context()`: Standard agent context
- `create_task_context()`: Task-specific context
- `inject_context()`: Combines contexts with instructions

## Phase 1.3: Docker Infrastructure

### Base Docker Images
Three specialized images extending DockaShell's default development image:

1. **Frontend Image**: create-react-app, TypeScript, ESLint, Prettier, Jest
2. **Backend Image**: FastAPI, Uvicorn, SQLAlchemy, Alembic, PostgreSQL client, pytest
3. **Full-Stack Image**: Combines frontend and backend toolkits

All inherit DockaShell's security model: non-root user (vscode, UID 1000), Python 3.12, Node.js 20 LTS

### Docker Container Management (`src/utils/docker_manager.py`)
Comprehensive container management:
- Base image building
- Container lifecycle management
- Command execution
- Log retrieval
- Automatic cleanup and error handling

### Volume Management (`src/utils/volume_manager.py`)
Secure volume mounting and access control:
- Path validation
- Secure mount configuration
- Permission management
- Workspace isolation
- Key methods: create_volume_config(), create_development_mounts(), validate_paths(), create_secure_mounts()

## Security Considerations
- **Container Security**: Non-root user, minimal base images, controlled environment variables
- **Access Control**: Read-only mounts by default, path validation, workspace isolation
- **Error Handling**: Comprehensive logging, graceful failure handling, resource cleanup

## Usage Examples

### Creating and Managing a Development Container
```python
from utils.docker_manager import DockerManager
from utils.volume_manager import VolumeManager

docker_mgr = DockerManager()
volume_mgr = VolumeManager()

volumes = volume_mgr.create_development_mounts(
    project_root="/path/to/project",
    read_write_paths=["src/frontend"],
    read_only_paths=["config", "docs"]
)

container = docker_mgr.create_container(
    container_id="frontend-dev-1",
    image_type="frontend",
    volumes=volumes,
    environment={"NODE_ENV": "development"}
)

docker_mgr.execute_command(
    container_id="frontend-dev-1",
    command="npm install && npm run build"
)
```

### Task Creation and Agent Execution
```python
from models.task import Task
from agents.base import BaseAgent
from utils.prompt_utils import inject_context

task = Task(
    id="task-123",
    description="Implement login form component",
    expected_outputs=["src/components/LoginForm.tsx"],
    success_criteria=["Component renders without errors", "Form validation works"]
)

agent = MyCustomAgent(agent_id="frontend-dev", capabilities=["react", "typescript"])
context = inject_context(
    prompt="Create a React login form component",
    task=task,
    additional_context={"component_library": "Material-UI"}
)

result = await agent.handle_task(task, context)
```

## Next Steps
1. Unit tests for Task model
2. Integration tests for Docker management
3. Agent behavior testing
4. Container resource monitoring
5. Task execution tracking
6. API documentation and usage examples 