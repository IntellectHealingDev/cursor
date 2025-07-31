# Orchestrator AI

An advanced AI agent system designed to autonomously develop web applications. This system uses a hierarchical orchestration pattern with specialized agents to handle different aspects of web development.

## System Overview

Orchestrator AI is built on several key components:

- **Agent Framework**: Built on `mcp-agent` for managing AI agents and their workflows
- **Temporal**: Provides durable execution and workflow management
- **Docker**: Manages isolated development environments
- **MCP Servers**: Provides specialized tools and capabilities to agents
- **Hierarchical Orchestration**: Multi-level task management with specialized sub-orchestrators
- **Communication System**: Robust inter-agent communication and workflow orchestration
- **Progress Tracking**: Comprehensive monitoring and alerting system with real-time health checks and intelligent alerting
- **Error Handling and Recovery**: Comprehensive error handling with cost-aware retry mechanisms, task cancellation, resource scaling, and human operator notification system
- **Library Evaluation System**: Intelligent "Buy vs. Build" decision making with package analysis and security scanning
- **Template Engine**: Jinja2-based templating system for cost optimization and code pattern reuse
- **Security System**: Comprehensive security validation, monitoring, and audit capabilities with IP-based access control, rate limiting, automated credential rotation, permission revocation, and security alert systems
- **Observability Stack**: Complete monitoring system with Jaeger, Prometheus, and Grafana
- **Human-in-the-Loop System**: Intelligent human oversight with load balancing, timeout handling, escalation mechanisms, and enhanced notification capabilities for error analysis, stalemate resolution, and critical error review
- **Project Dashboard**: Comprehensive web-based monitoring interface with real-time metrics, intervention capabilities, and project oversight
- **Classifier Agent System**: Dynamic model selection and cost optimization for efficient task execution
- **Cost Monitoring**: Real-time LLM token usage tracking and budget management with HITL escalation
- **Task Complexity Classification**: Orchestration overhead optimization through intelligent task routing
- **Post-Mortem Analysis**: Strategic adaptation loop for learning from failures and system improvement
- **Mutation Testing**: Advanced test effectiveness evaluation with automated quality assessment
- **Enhanced Task Management**: Complexity tracking, cost metrics, confidence scoring, and budget limits
- **Intelligent Workflow Orchestration**: Temporal-based workflows with fault tolerance and cost optimization

## Prerequisites

- Python 3.11+
- Docker
- Node.js 20+
- UV package manager
- Temporal CLI (v1.4.1+)

## Installation

1. **Clone the repository**:
   ```bash
   git clone [your-repo-url]
   cd orchestrator
   ```

2. **Set up Python environment**:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   uv pip install -r requirements.txt
   ```

3. **Start Temporal server**:
   ```bash
   temporal server start-dev --db-filename temporal.db
   ```

4. **Build Docker base images**:
   ```bash
   cd src
   docker build -t orchestrator-ai/web-app-base-frontend:latest .
   docker build -t orchestrator-ai/web-app-base-backend:latest .
   docker build -t orchestrator-ai/web-app-base-full-stack:latest .
   ```

5. **Start Observability Stack** (Optional):
   ```bash
   ./scripts/start_observability.sh
   ```

## Configuration

### Environment Variables

Create a `.env` file in the project root with the following variables:
```env
# Core Settings
NODE_ENV=development
PYTHONPATH=/app
PYTHONUNBUFFERED=1

# Temporal Configuration
TEMPORAL_NAMESPACE=orchestrator_namespace
TEMPORAL_SERVER_URL=localhost:7233

# Docker Settings
DOCKER_REGISTRY=orchestrator-ai

# Observability Configuration
JAEGER_ENDPOINT=http://localhost:4318/v1/traces
PROMETHEUS_ENDPOINT=http://localhost:4318/v1/metrics
SERVICE_INSTANCE_ID=orchestrator-001
```

### MCP Servers

The system uses several MCP servers for enhanced capabilities:

1. **DockaShell** (Installed)
   - Provides isolated shell access within Docker containers
   - Located in `orchestrator/mcp-servers/dockashell`

2. **Zen** (Configured)
   ```json
   {
     "mcpServers": {
       "zen": {
         "command": "/root/code/IntellectualHealing/zen-mcp-server/zen-mcp-server"
       }
     }
   }
   ```

3. **GitHub MCP Server** (Configured)
   ```json
   {
     "mcpServers": {
       "github": {
         "command": "docker-compose",
         "args": ["up", "-d"],
         "cwd": "mcp-servers/github-mcp-server"
       }
     }
   }
   ```

4. **Package Docs MCP Server** (Configured)
   ```json
   {
     "mcpServers": {
       "package-docs": {
         "command": "npx",
         "args": ["-y", "mcp-package-docs"]
       }
     }
   }
   ```

5. **DuckDuckGo MCP Server** (Configured)
   ```json
   {
     "mcpServers": {
       "duckduckgo": {
         "command": "npx",
         "args": ["-y", "duckduckgo-mcp-server"]
       }
     }
   }
   ```

6. **Human-in-the-Loop MCP Server** (Configured)
   ```json
   {
     "mcpServers": {
       "hitl": {
         "command": "python",
         "args": ["-m", "src.tools.hitl_tools"],
         "description": "Human-in-the-Loop MCP server for agent-human interaction"
       }
     }
   }
   ```

7. **Enhanced HITL Notification MCP Server** (Configured)
   ```json
   {
     "mcpServers": {
       "hitl_notifications": {
         "command": "python",
         "args": ["-m", "src.tools.hitl_notification_tools"],
         "description": "Enhanced HITL notification server for Phase 7.3 integration"
       }
     }
   }
   ```

### Observability Stack

The system includes a complete observability stack for monitoring and debugging:

- **Jaeger**: Distributed tracing visualization (http://localhost:16686)
- **Prometheus**: Metrics collection and storage (http://localhost:9090)
- **Grafana**: Metrics visualization and dashboards (http://localhost:3000)
- **OpenTelemetry Collector**: Data processing and routing

Start the observability stack with:
```bash
./scripts/start_observability.sh
```

## Project Structure

```
orchestrator/
├── src/               # Source code
│   ├── agents/        # Agent implementations
│   ├── workflows/     # Workflow implementations
│   ├── utils/         # Utility functions
│   └── docker/        # Docker-related code
├── docs/             # Documentation
├── tests/            # Test suites
├── examples/         # Example applications
├── mcp-servers/      # MCP server configurations
├── mcp-agent/        # MCP agent implementation
├── observability/    # Observability stack configuration
├── venv/             # Python virtual environment
├── temporal.db       # Temporal development database
├── mcp_config.json   # MCP server configuration
└── env.example       # Example environment variables
```

## Quick Start

### Running the System

1. Start Temporal server:
   ```bash
   temporal server start-dev --db-filename temporal.db
   ```

2. Activate virtual environment:
   ```bash
   source venv/bin/activate
   ```

3. Run demos:
   ```bash
   python examples/phase_3_1_demo.py
   python examples/phase_3_2_demo.py
   python examples/phase_5_2_observability_demo.py
   python examples/phase_5_3_monitoring_demo.py
   python examples/phase_6_1_hitl_demo.py
   python examples/phase_6_2_dashboard_demo.py
   python examples/phase_7_1_demo.py
   python examples/phase_7_2_security_demo.py
   python examples/phase_7_3_hitl_integration_demo.py
   python examples/phase_7_4_dashboard_completion_demo.py
   python examples/phase_7_5_error_handling_completion_demo.py
   ```

4. Run tests:
   ```bash
   pytest tests/ -v
   pytest tests/test_phase_7_1.py -v  # Phase 7.1 specific tests
   ```

### Basic Usage

```python
from orchestrator.src.agents.hierarchical_orchestrator import HierarchicalOrchestrator

# Initialize orchestrator
orchestrator = HierarchicalOrchestrator()
project_state = await orchestrator.initialize_project(
    requirements="Build a simple todo app",
    project_id="todo_app"
)
```

## Documentation

For detailed information about system components, see the `docs/` directory

## Contributing

(TODO: Add contribution guidelines)

## License

(TODO: Add license information)