# Phase 3.3: Error Handling and Recovery

## Overview

Phase 3.3 implements comprehensive error handling and recovery system for Orchestrator AI, providing automated error detection, analysis, recovery, and escalation capabilities to ensure system resilience.

## Implementation Status

**Completed on:** 7/30/2025

**Components Implemented:**
- ✅ Error Analysis Agent
- ✅ Recovery Workflow with Circuit Breakers
- ✅ Comprehensive Error Handling Workflow
- ✅ Enhanced Error Handling Utilities
- ✅ Stalemate Detection and Resolution
- ✅ Automated Recovery Mechanisms
- ✅ Human Escalation System

## Architecture

### Core Components

#### Error Analysis Agent (`src/agents/error_analysis.py`)

**Key Features:**
- **Continuous Monitoring**: Monitors error log every 30 seconds by default
- **Automated Triage**: Performs initial assessment of errors based on severity and frequency
- **Root Cause Analysis**: Uses Zen's debug tool for deep error analysis
- **Pattern Recognition**: Identifies recurring error patterns
- **Bug Report Generation**: Creates comprehensive bug reports for human review
- **Automated Recovery**: Attempts recovery using predefined strategies

**Capabilities:**
- `error_triage`: Initial error assessment and prioritization
- `root_cause_analysis`: Deep analysis using LLM and Zen tools
- `bug_report_generation`: Automated bug report creation
- `recovery_planning`: Strategy development for error recovery
- `pattern_recognition`: Identification of error patterns and trends

**Recovery Strategies:**
```python
# Predefined recovery strategies by error type
ErrorCode.API_ERROR: ["retry_with_backoff", "check_credentials", "verify_endpoint"]
ErrorCode.TIMEOUT_ERROR: ["increase_timeout", "reduce_payload", "check_network"]
ErrorCode.RESOURCE_ERROR: ["scale_resources", "cleanup_containers", "check_quotas"]
ErrorCode.VALIDATION_ERROR: ["validate_input", "check_schema", "fix_format"]
ErrorCode.TOOL_EXECUTION_FAILED: ["verify_tool", "check_permissions", "restart_service"]
```

#### Recovery Workflow (`src/workflows/recovery_workflow.py`)

**Circuit Breakers:**
- **LLM API**: Triggers after 3 failures, 120s recovery timeout
- **DockaShell**: Triggers after 5 failures, 60s recovery timeout
- **GitHub API**: Triggers after 3 failures, 180s recovery timeout
- **Zen Tools**: Triggers after 2 failures, 90s recovery timeout

**Circuit States:**
- **CLOSED**: Normal operation, requests pass through
- **OPEN**: Circuit is open, requests are blocked
- **HALF_OPEN**: Testing if service has recovered

**Stalemate Detection:**
- **Max Retries**: 3 attempts before stalemate detection
- **Max Duration**: 300 seconds before duration stalemate
- **Max Cost**: 100.0 LLM token cost before cost stalemate
- **Detection Interval**: 30 seconds between checks

#### Error Handling Workflow (`src/workflows/error_handling_workflow.py`)

**Handling Strategies:**
- **immediate_retry**: For transient errors
- **delayed_retry**: For transient errors with exponential backoff
- **automated_recovery**: For errors with known recovery actions
- **human_escalation**: For critical or complex errors
- **ignore**: For non-critical, non-recurring errors

**Processing Flow:**
1. **Initial Assessment**: Analyze error characteristics and impact
2. **Circuit Breaker Check**: Verify if circuit breakers would block handling
3. **Strategy Determination**: Use LLM to determine best handling approach
4. **Strategy Execution**: Execute the determined strategy
5. **Metrics Update**: Update task and system metrics

#### Enhanced Error Handling Utilities (`src/utils/error_handling.py`)

**New Functions:**
- `get_retry_delay()`: Calculate retry delay with exponential backoff and jitter
- `is_transient_error()`: Determine if an error is transient
- `should_escalate_to_human()`: Determine if human intervention is needed

**Error Types:**
- **Transient**: Network issues, timeouts, temporary failures
- **Non-Transient**: Logic errors, validation failures, security issues
- **Critical**: System failures, security violations
- **High**: Important failures requiring attention
- **Medium**: Moderate issues
- **Low**: Minor issues

## Usage Examples

### Basic Error Handling

```python
from src.workflows.error_handling_workflow import ErrorHandlingWorkflow
from src.utils.error_handling import create_error, ErrorCode, ErrorSeverity

# Create error handling workflow
workflow = ErrorHandlingWorkflow()

# Create an error
error = create_error(
    error_code=ErrorCode.API_ERROR,
    message="API request failed with timeout",
    severity=ErrorSeverity.HIGH,
    source_agent_id="test_agent",
    task_id="task_123"
)

# Handle the error
result = await workflow.handle_error(error)

print(f"Handling result: {result.final_status}")
print(f"Action taken: {result.action_taken}")
print(f"Recovery successful: {result.recovery_successful}")
```

### Circuit Breaker Usage

```python
from src.workflows.recovery_workflow import RecoveryWorkflow, CircuitBreakerConfig

# Create recovery workflow
recovery_workflow = RecoveryWorkflow()

# Add custom circuit breaker
config = CircuitBreakerConfig(
    name="custom_service",
    failure_threshold=5,
    recovery_timeout=120
)
recovery_workflow.add_circuit_breaker(config)

# Get circuit breaker
circuit = recovery_workflow.get_circuit_breaker("custom_service")

# Use circuit breaker
async def risky_operation():
    return await circuit.call(some_external_api_call)
```

### Error Analysis

```python
from src.agents.error_analysis import ErrorAnalysisAgent

# Create error analysis agent
agent = ErrorAnalysisAgent()

# Start monitoring (runs continuously)
await agent.monitor_errors(interval_seconds=30)

# Get error summary
summary = agent.get_error_summary()
print(f"Total errors: {summary['total_errors']}")
print(f"Critical errors: {summary['critical_errors']}")
print(f"Error patterns: {summary['error_patterns']}")
```

## Configuration

### Circuit Breaker Configuration

```python
from src.workflows.recovery_workflow import CircuitBreakerConfig

# Default configurations
default_configs = [
    CircuitBreakerConfig(
        name="llm_api",
        failure_threshold=3,
        recovery_timeout=120
    ),
    CircuitBreakerConfig(
        name="dockashell",
        failure_threshold=5,
        recovery_timeout=60
    )
]
```

### Stalemate Configuration

```python
from src.workflows.recovery_workflow import StalemateConfig

config = StalemateConfig(
    max_retries=3,
    max_duration=300,  # seconds
    max_cost=100.0,    # LLM token cost
    detection_interval=30  # seconds
)
```

## Monitoring and Metrics

### System Health

```python
# Get overall system health
health = workflow.get_system_health()

# Circuit breaker status
circuit_health = health["error_handling"]["recovery_workflow"]["circuit_breakers"]
for name, status in circuit_health.items():
    print(f"{name}: {status['state']} (failures: {status['failure_count']})")

# Error handling metrics
metrics = health["error_handling"]["metrics"]
print(f"Total errors processed: {metrics['total_errors_processed']}")
print(f"Successful recoveries: {metrics['successful_recoveries']}")
print(f"Human escalations: {metrics['human_escalations']}")
```

## Integration

### MCP Server Integration

The error handling system integrates with all MCP servers:
- **Zen**: Used for root cause analysis and debugging
- **DockaShell**: Used for container management and recovery
- **GitHub**: Used for bug report creation and issue tracking

### Temporal Integration

All workflows are designed to work with Temporal for durability and state management:

```python
# Example Temporal workflow integration
@workflow.defn
class ErrorHandlingWorkflow:
    @workflow.run
    async def run(self, error_data: dict) -> dict:
        workflow = ErrorHandlingWorkflow()
        error = Error(**error_data)
        result = await workflow.handle_error(error)
        return result.__dict__
```

## Testing

```bash
# Run all Phase 3.3 tests
pytest tests/test_phase_3_3_error_handling.py -v

# Run specific test categories
pytest tests/test_phase_3_3_error_handling.py::TestErrorAnalysisAgent -v
pytest tests/test_phase_3_3_error_handling.py::TestRecoveryWorkflow -v
```

## Performance Considerations

### Resource Usage

- **Memory**: Error patterns and analysis history are kept in memory
- **CPU**: LLM calls for analysis and strategy determination
- **Network**: MCP server calls for recovery actions
- **Storage**: Error logs and metrics

### Optimization Strategies

1. **Caching**: Cache analysis results for similar errors
2. **Batching**: Batch error processing when possible
3. **Timeouts**: Use appropriate timeouts for all operations
4. **Circuit Breakers**: Prevent cascading failures
5. **Resource Limits**: Implement resource quotas

## Conclusion

Phase 3.3 provides a comprehensive error handling and recovery system that significantly improves the resilience and reliability of the Orchestrator AI system. The implementation includes automated error analysis, circuit breakers, stalemate detection, automated recovery, human escalation, and comprehensive monitoring. This system ensures that the Orchestrator AI can operate autonomously while maintaining high reliability and providing appropriate human oversight when needed.

## Files Created/Modified

### New Files
- `src/agents/error_analysis.py` - Error Analysis Agent
- `src/workflows/recovery_workflow.py` - Recovery Workflow with Circuit Breakers
- `src/workflows/error_handling_workflow.py` - Comprehensive Error Handling Workflow
- `tests/test_phase_3_3_error_handling.py` - Comprehensive test suite

### Modified Files
- `src/utils/error_handling.py` - Enhanced with new utilities

### Dependencies
- All components use the existing mcp-agent framework
- Integrates with Zen, DockaShell, and GitHub MCP servers
- Compatible with Temporal for workflow management
- Ready for HITL system integration 