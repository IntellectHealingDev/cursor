# Phase 1.2 & 1.3: Base Agent Framework and Docker Infrastructure

## Overview

This document details the implementation of the base agent framework (Phase 1.2) and Docker infrastructure (Phase 1.3) for the Orchestrator AI system. These phases establish the foundational components necessary for autonomous web application development.

## Phase 1.2: Base Agent Framework

### Core Dependencies

The following core dependencies have been added to `requirements.txt`:

```python
pydantic>=2.5.0        # For data validation and settings management
mcp-agent>=0.1.0       # Core agent framework
opentelemetry-api>=1.21.0      # For distributed tracing
opentelemetry-sdk>=1.21.0      # OpenTelemetry implementation
opentelemetry-instrumentation>=0.42b0  # Auto-instrumentation
docker>=7.0.0          # Docker SDK for Python
jinja2>=3.1.0          # For template rendering
python-dotenv>=1.0.0   # Environment variable management
loguru>=0.7.0          # Enhanced logging
```

### Task Model (`src/models/task.py`)

The Task model serves as the fundamental data structure for work units in the system. It uses Pydantic for robust data validation and serialization.

#### Key Components:

1. **TaskStatus Enum**:
   - `PENDING`: Initial state
   - `IN_PROGRESS`: Currently being worked on
   - `COMPLETED`: Successfully finished
   - `FAILED`: Unsuccessful completion
   - `RETRYING`: Being attempted again
   - `CANCELLED`: Terminated before completion

2. **AttemptRecord Model**:
   - Tracks individual task attempts
   - Records timestamps, status, errors, and agent information
   - Enables learning from failures and tracking progress

3. **Task Model**:
   - Core fields:
     - `id`: Unique identifier
     - `description`: Task details
     - `expected_outputs`: Required deliverables
     - `success_criteria`: Completion conditions
     - `context`: Environmental information
   - Status tracking:
     - Current status
     - Attempt history
     - Creation and update timestamps
   - Helper methods:
     - `add_attempt()`: Record new attempts
     - `mark_complete()`: Signal completion
     - `mark_failed()`: Record failures

### Base Agent Classes (`src/agents/base.py`)

Two foundational agent classes that define the core agent behavior:

1. **BaseAgent**:
   - Abstract base class for all agents
   - Key methods:
     - `execute_task()`: Abstract method for task execution
     - `validate_task()`: Task validation logic
     - `handle_task()`: Main task processing pipeline
   - Error handling and logging integration
   - Task status management

2. **OrchestrationAgent**:
   - Extends BaseAgent for hierarchical task management
   - Features:
     - Child agent registration and management
     - Task delegation capabilities
     - Error propagation and handling

### Prompt Utilities (`src/utils/prompt_utils.py`)

Utilities for consistent and context-aware prompt generation:

1. **Core Functions**:
   - `create_base_context()`: Generates standard agent context
   - `create_task_context()`: Task-specific context generation
   - `inject_context()`: Combines contexts with specific instructions

2. **Context Components**:
   - System identity and role
   - Priority guidelines
   - Task-specific information
   - Historical context from previous attempts

## Phase 1.3: Docker Infrastructure

### Base Docker Images

Three specialized base images extending DockaShell's default development image:

1. **Frontend Image** (`src/docker/web-app-base-frontend/Dockerfile`):
   ```dockerfile
   FROM dockashell/default-dev:latest
   # Key tools (in addition to DockaShell base):
   - create-react-app
   - TypeScript
   - ESLint and Prettier
   - Jest and Testing Library
   ```

2. **Backend Image** (`src/docker/web-app-base-backend/Dockerfile`):
   ```dockerfile
   FROM dockashell/default-dev:latest
   # Key tools (in addition to DockaShell base):
   - FastAPI and Uvicorn
   - SQLAlchemy and Alembic
   - PostgreSQL client
   - pytest and testing utilities
   ```

3. **Full-Stack Image** (`src/docker/web-app-base-full-stack/Dockerfile`):
   ```dockerfile
   FROM dockashell/default-dev:latest
   # Combines:
   - Frontend toolkit
   - Backend environment
   - All development and testing tools
   ```

All images inherit DockaShell's security model and base environment:
- Non-root user (vscode, UID 1000)
- Python 3.12 and Node.js 20 LTS from base image
- Essential development tools from base image
- /workspace as working directory

### Docker Container Management (`src/utils/docker_manager.py`)

Comprehensive container management system:

1. **Core Functionality**:
   - Base image building
   - Container lifecycle management
   - Command execution
   - Log retrieval

2. **Key Features**:
   - Automatic cleanup
   - Error handling and logging
   - Container status tracking
   - Resource management

### Volume Management (`src/utils/volume_manager.py`)

Secure volume mounting and access control:

1. **Core Features**:
   - Path validation
   - Secure mount configuration
   - Permission management
   - Workspace isolation

2. **Key Methods**:
   - `create_volume_config()`: Basic volume configuration
   - `create_development_mounts()`: Development environment setup
   - `validate_paths()`: Path security validation
   - `create_secure_mounts()`: Secure mounting with validation

## Security Considerations

1. **Container Security**:
   - Using DockaShell's non-root user (vscode)
   - Minimal base images extending DockaShell
   - Controlled environment variables
   - Secure volume mounting

2. **Access Control**:
   - Read-only mounts by default
   - Path validation
   - Workspace isolation
   - Permission segregation

3. **Error Handling**:
   - Comprehensive logging
   - Graceful failure handling
   - Resource cleanup
   - State management

## Usage Examples

### Creating and Managing a Development Container

```python
from utils.docker_manager import DockerManager
from utils.volume_manager import VolumeManager

# Initialize managers
docker_mgr = DockerManager()
volume_mgr = VolumeManager()

# Create volume configuration
volumes = volume_mgr.create_development_mounts(
    project_root="/path/to/project",
    read_write_paths=["src/frontend"],
    read_only_paths=["config", "docs"]
)

# Create container
container = docker_mgr.create_container(
    container_id="frontend-dev-1",
    image_type="frontend",
    volumes=volumes,
    environment={"NODE_ENV": "development"}
)

# Execute commands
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

# Create a task
task = Task(
    id="task-123",
    description="Implement login form component",
    expected_outputs=["src/components/LoginForm.tsx"],
    success_criteria=["Component renders without errors", "Form validation works"]
)

# Create agent with context
agent = MyCustomAgent(agent_id="frontend-dev", capabilities=["react", "typescript"])
context = inject_context(
    prompt="Create a React login form component",
    task=task,
    additional_context={"component_library": "Material-UI"}
)

# Execute task
result = await agent.handle_task(task, context)
```

## Next Steps

1. **Testing**:
   - Unit tests for Task model
   - Integration tests for Docker management
   - Agent behavior testing

2. **Monitoring**:
   - Container resource monitoring
   - Task execution tracking
   - Error rate monitoring

3. **Documentation**:
   - API documentation
   - Usage examples
   - Best practices guide 