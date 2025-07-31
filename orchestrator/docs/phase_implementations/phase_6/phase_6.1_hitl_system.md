# Phase 6.1: HITL System Implementation

## Overview

Phase 6.1 implements the Human-in-the-Loop (HITL) system for OrchestratorAI, enabling agents to request human approval, decisions, and clarifications while maintaining system autonomy through timeouts and default actions.

## Core Components

### Data Models (`src/models/hitl.py`)
- **HITLRequest**: Request types (approval, decision, clarification, review, configuration, emergency)
- **HITLResponse**: Human responses with decision tracking and reasoning
- **HITLWorkloadMetrics**: Operator performance and availability tracking
- **HITLSystemMetrics**: System-wide analytics and performance indicators

### HITL Manager Agent (`src/agents/hitl_manager.py`)
- **Request Management**: Creates, tracks, and manages HITL requests
- **Timeout Handling**: Automatic timeout detection and default action execution
- **Escalation**: Intelligent escalation to emergency operators
- **Template System**: Pre-configured templates for common request types

### HITL Load Balancer Agent (`src/agents/hitl_load_balancer.py`)
- **Load Balancing Strategies**: Round Robin, Least Loaded, Weighted, Specialization-based, Performance-based, Hybrid
- **Operator Management**: Registration, state tracking, overload detection
- **Optimization**: Recommendations based on metrics and performance

### HITL Workflows (`src/workflows/hitl_workflow.py`)
- **Temporal Integration**: Durable execution with state persistence
- **Fault Tolerance**: Automatic recovery from failures
- **Timeout Management**: Configurable timeouts with graceful handling

### MCP Tools (`src/tools/hitl_tools.py`)
- **Integration**: Seamless integration with agent framework
- **Available Tools**: create_hitl_request, get_hitl_request, submit_hitl_response, get_hitl_system_metrics, get_hitl_operator_metrics, set_operator_availability, get_load_balancer_metrics, set_load_balancing_strategy, wait_for_hitl_response, cancel_hitl_request

## Configuration

### MCP Server Configuration
```yaml
hitl:
  command: "python"
  args: ["-m", "src.tools.hitl_tools"]
  description: "Human-in-the-Loop MCP server for agent-human interaction"
```

### System Configuration
- **Timeout Settings**: Configurable timeouts for different request types
- **Escalation Settings**: Escalation delays and levels
- **Load Balancing**: Queue sizes and overload thresholds
- **Security**: Authentication and audit logging

## Usage Examples

### Creating a HITL Request
```python
request = await hitl_manager.create_request(
    request_type=HITLRequestType.APPROVAL,
    title="Deploy to Production",
    description="Request to deploy version 2.1.0 to production",
    source_agent_id="deployment-agent",
    severity=HITLRequestSeverity.HIGH,
    urgency=HITLRequestUrgency.HIGH,
    timeout=timedelta(minutes=30),
    default_action="Proceed with deployment"
)
```

### Using MCP Tools
```python
# Create request via MCP tool
result = await agent.call_tool("create_hitl_request", {
    "request_type": "approval",
    "title": "Database Migration",
    "description": "Migrate user table schema",
    "source_agent_id": "db-agent",
    "severity": "high",
    "urgency": "normal"
})
```

## Testing

### Test Coverage
- **Model Validation**: All data models and constraints
- **Agent Functionality**: HITL Manager and Load Balancer agents
- **Workflow Integration**: Temporal workflow execution
- **MCP Tools**: Tool functionality and error handling
- **Integration Scenarios**: End-to-end request flows
- **Load Balancing**: Strategy effectiveness and operator distribution

### Running Tests
```bash
pytest tests/test_phase_6_1_hitl_system.py -v
```

## Demo

### Running the Demo
```bash
python examples/phase_6_1_hitl_demo.py
```

### Demo Features
- **Basic Request Flow**: Complete request creation to response
- **Load Balancing Strategies**: Comparison of different strategies
- **Operator Management**: Operator metrics and availability
- **System Metrics**: Comprehensive analytics and monitoring
- **MCP Tools Integration**: Tool usage and functionality
- **Timeout and Escalation**: Emergency handling and defaults

## Integration

### Agent Integration
- **Requirements Agent**: Can request clarification on ambiguous requirements
- **Planner Agent**: Can request approval for major architectural decisions
- **Development Agents**: Can request review of critical code changes
- **Error Analysis Agent**: Can escalate critical errors for human review

### Monitoring Integration
- **Alert Manager**: HITL requests can trigger alerts for human operators
- **System Monitor**: HITL metrics are included in system health monitoring
- **Observability Stack**: All HITL operations are traced and monitored

## Performance & Security

### Performance Considerations
- **Scalability**: Dynamic operator pool and intelligent queuing
- **Optimization**: Caching, batch processing, async operations
- **Resource Management**: Automatic cleanup of old requests and responses

### Security Features
- **Authentication**: Optional authentication for human operators
- **Audit Logging**: Comprehensive logging of all HITL operations
- **Access Control**: Granular control over operator permissions
- **Data Protection**: Sensitive context data protected and encrypted

## Files Created/Modified

### New Files
- `src/models/hitl.py` - HITL data models
- `src/agents/hitl_manager.py` - HITL Manager Agent
- `src/agents/hitl_load_balancer.py` - HITL Load Balancer Agent
- `src/workflows/hitl_workflow.py` - HITL Temporal workflows
- `src/tools/hitl_tools.py` - HITL MCP tools
- `tests/test_phase_6_1_hitl_system.py` - Comprehensive tests
- `examples/phase_6_1_hitl_demo.py` - Demo script

### Modified Files
- `mcp_agent.config.yaml` - Added HITL MCP server configuration

## Next Steps

Phase 6.2 will implement the Project Dashboard, providing a comprehensive web interface for human oversight and project management. 