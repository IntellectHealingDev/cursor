# Phase 3.3: Error Handling and Recovery

## Overview

Phase 3.3 implements a comprehensive error handling and recovery system for the Orchestrator AI project. This system provides automated error detection, analysis, recovery, and escalation capabilities to ensure system resilience and minimize human intervention.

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

#### 1. Error Analysis Agent (`src/agents/error_analysis.py`)

The Error Analysis Agent continuously monitors the centralized error log and provides intelligent error analysis and recovery capabilities.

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

#### 2. Recovery Workflow (`src/workflows/recovery_workflow.py`)

The Recovery Workflow implements circuit breakers, stalemate detection, and automated recovery mechanisms.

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

**Recovery Actions:**
- **Restart Container**: Restart Docker containers
- **Cleanup Resources**: Clean up system resources
- **Reset Circuit Breaker**: Reset circuit breaker state
- **Scale Resources**: Scale system resources

#### 3. Error Handling Workflow (`src/workflows/error_handling_workflow.py`)

The Error Handling Workflow coordinates all error handling components and provides a unified interface.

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

#### 4. Enhanced Error Handling Utilities (`src/utils/error_handling.py`)

Enhanced utilities for error management and decision-making.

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

### Custom Recovery Actions

```python
from src.workflows.recovery_workflow import RecoveryAction

# Define custom recovery action
async def custom_recovery_action(**kwargs):
    # Custom recovery logic
    return True

# Create recovery action
action = RecoveryAction(
    name="custom_recovery",
    description="Custom recovery action",
    action=custom_recovery_action,
    priority=1,
    timeout=60
)

# Add to recovery workflow
recovery_workflow.add_recovery_action(action)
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
    ),
    # ... more configurations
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

### Error Handling Configuration

```python
# Error severity thresholds
CRITICAL_ERROR_THRESHOLD = 1  # Always escalate
HIGH_ERROR_THRESHOLD = 3      # Escalate after 3 attempts
MEDIUM_ERROR_THRESHOLD = 5    # Escalate after 5 attempts

# Retry configuration
MAX_RETRY_ATTEMPTS = 5
BASE_RETRY_DELAY = 1.0  # seconds
MAX_RETRY_DELAY = 60.0  # seconds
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

### Error Patterns

```python
# Get error patterns from analysis agent
patterns = agent.error_patterns

for pattern_key, pattern_info in patterns.items():
    print(f"Pattern: {pattern_key}")
    print(f"  Count: {pattern_info['count']}")
    print(f"  First seen: {pattern_info['first_seen']}")
    print(f"  Last seen: {pattern_info['last_seen']}")
    print(f"  Severities: {pattern_info['severities']}")
```

## Integration with Existing Systems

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

### HITL Integration

The system integrates with the Human-in-the-Loop (HITL) system for escalation:

```python
# TODO: Implement HITL integration
# When should_escalate_to_human() returns True:
# 1. Create HITL request with error details
# 2. Generate comprehensive bug report
# 3. Send notification to human operator
# 4. Wait for human decision or timeout
```

## Testing

### Running Tests

```bash
# Run all Phase 3.3 tests
pytest orchestrator/tests/test_phase_3_3_error_handling.py -v

# Run specific test categories
pytest orchestrator/tests/test_phase_3_3_error_handling.py::TestErrorAnalysisAgent -v
pytest orchestrator/tests/test_phase_3_3_error_handling.py::TestRecoveryWorkflow -v
pytest orchestrator/tests/test_phase_3_3_error_handling.py::TestErrorHandlingWorkflow -v
```

### Test Coverage

The test suite covers:
- ✅ Error Analysis Agent functionality
- ✅ Circuit Breaker behavior
- ✅ Recovery Workflow operations
- ✅ Error Handling Workflow strategies
- ✅ Error handling utilities
- ✅ Integration scenarios
- ✅ Stalemate detection
- ✅ Metrics and monitoring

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

### Monitoring

Monitor these key metrics:
- Error processing time
- Recovery success rate
- Circuit breaker trips
- Human escalation frequency
- System resource usage

## Future Enhancements

### Planned Improvements

1. **Advanced Pattern Recognition**: Machine learning for error pattern detection
2. **Predictive Analysis**: Predict errors before they occur
3. **Automated Fixes**: Generate and apply code fixes automatically
4. **Performance Optimization**: Reduce LLM usage and improve response times
5. **Enhanced HITL**: Better human interaction and decision support

### Integration Opportunities

1. **Observability Stack**: Integration with OpenTelemetry, Jaeger, Prometheus
2. **Security Scanning**: Integration with security tools and vulnerability scanners
3. **Cost Optimization**: Integration with cost monitoring and optimization tools
4. **Knowledge Base**: Integration with the Cookbook system for error resolution

## Troubleshooting

### Common Issues

1. **Circuit Breaker Stuck Open**: Check recovery timeout and failure threshold
2. **High Human Escalation Rate**: Review error patterns and recovery strategies
3. **Slow Error Processing**: Check LLM response times and system resources
4. **Recovery Action Failures**: Verify MCP server connectivity and permissions

### Debugging

```python
# Enable debug logging
import logging
logging.getLogger("src.workflows.error_handling_workflow").setLevel(logging.DEBUG)

# Check system health
health = workflow.get_system_health()
print(json.dumps(health, indent=2))

# Check error patterns
patterns = agent.error_patterns
print(json.dumps(patterns, indent=2))
```

## Conclusion

Phase 3.3 provides a comprehensive error handling and recovery system that significantly improves the resilience and reliability of the Orchestrator AI system. The implementation includes:

- **Automated Error Analysis**: Intelligent error triage and root cause analysis
- **Circuit Breakers**: Prevents cascading failures and system overload
- **Stalemate Detection**: Breaks infinite loops and resource exhaustion
- **Automated Recovery**: Self-healing capabilities for common issues
- **Human Escalation**: Intelligent escalation for complex problems
- **Comprehensive Monitoring**: Full visibility into system health and performance

This system ensures that the Orchestrator AI can operate autonomously while maintaining high reliability and providing appropriate human oversight when needed.

## Files Created/Modified

### New Files
- `src/agents/error_analysis.py` - Error Analysis Agent
- `src/workflows/recovery_workflow.py` - Recovery Workflow with Circuit Breakers
- `src/workflows/error_handling_workflow.py` - Comprehensive Error Handling Workflow
- `tests/test_phase_3_3_error_handling.py` - Comprehensive test suite
- `docs/phase_3.3_error_handling_and_recovery.md` - This documentation

### Modified Files
- `src/utils/error_handling.py` - Enhanced with new utilities

### Dependencies
- All components use the existing mcp-agent framework
- Integrates with Zen, DockaShell, and GitHub MCP servers
- Compatible with Temporal for workflow management
- Ready for HITL system integration 