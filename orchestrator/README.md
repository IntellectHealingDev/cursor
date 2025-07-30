# Orchestrator AI

An advanced AI agent system designed to autonomously develop web applications. This system uses a hierarchical orchestration pattern with specialized agents to handle different aspects of web development.

## System Overview

Orchestrator AI is built on several key components:

- **Agent Framework**: Built on `mcp-agent` for managing AI agents and their workflows
- **Temporal**: Provides durable execution and workflow management
- **Docker**: Manages isolated development environments
- **MCP Servers**: Provides specialized tools and capabilities to agents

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
   - Provides access to package documentation across multiple languages
   - Supports Go, Python, and NPM package documentation
   - Features fuzzy search and semantic matching

## Project Structure

```
orchestrator/
├── src/               # Source code
├── docs/             # Documentation
├── mcp-servers/      # MCP server configurations
│   ├── dockashell/   # DockaShell MCP server
│   ├── github-mcp-server/  # GitHub MCP server
│   └── mcp-package-docs/   # Package docs server
├── mcp-agent/        # MCP agent implementation
├── venv/             # Python virtual environment
├── temporal.db       # Temporal development database
├── mcp_config.json   # MCP server configuration
└── env.example       # Example environment variables
```

## Development

### Running the System

1. Start Temporal server:
   ```bash
   temporal server start-dev --db-filename temporal.db
   ```

2. Activate virtual environment:
   ```bash
   source venv/bin/activate
   ```

3. Start the application (TODO: Add specific command)

### Docker Images

Three base images are provided for development:

1. **Frontend** (`web-app-base-frontend`)
   - Node.js 20
   - React, TypeScript
   - Testing utilities

2. **Backend** (`web-app-base-backend`)
   - Python 3.11
   - FastAPI, SQLAlchemy
   - PostgreSQL client

3. **Full-Stack** (`web-app-base-full-stack`)
   - Combines frontend and backend capabilities

## Contributing

(TODO: Add contribution guidelines)

## License

(TODO: Add license information)