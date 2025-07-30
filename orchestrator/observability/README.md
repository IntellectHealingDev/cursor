# OrchestratorAI Observability Stack

This directory contains the complete observability stack for OrchestratorAI, providing distributed tracing, metrics collection, and visualization capabilities.

## Overview

The observability stack consists of:

- **OpenTelemetry Collector**: Data processing and routing
- **Jaeger**: Distributed tracing visualization
- **Prometheus**: Metrics collection and storage
- **Grafana**: Metrics visualization and dashboards

## Quick Start

### 1. Start the Observability Stack

```bash
# From the orchestrator root directory
./scripts/start_observability.sh
```

### 2. Access the Dashboards

- **Grafana**: http://localhost:3000 (admin/admin)
- **Jaeger**: http://localhost:16686
- **Prometheus**: http://localhost:9090

### 3. Stop the Stack

```bash
./scripts/stop_observability.sh
```

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────┐
│   Orchestrator  │───▶│  OTLP Collector  │───▶│   Jaeger    │
│      AI App     │    │                  │    │             │
└─────────────────┘    └──────────────────┘    └─────────────┘
                                │
                                ▼
                       ┌──────────────────┐    ┌─────────────┐
                       │    Prometheus    │───▶│   Grafana   │
                       │                  │    │             │
                       └──────────────────┘    └─────────────┘
```

## Configuration Files

### OpenTelemetry Collector
- **File**: `otel-collector/config.yml`
- **Purpose**: Configures data processing and routing
- **Features**: Batch processing, memory limiting, resource attribution

### Prometheus
- **File**: `prometheus/prometheus.yml`
- **Purpose**: Configures metrics scraping and storage
- **Targets**: OTLP Collector, Jaeger, Grafana, Temporal

### Grafana
- **Datasources**: `grafana/provisioning/datasources/datasources.yml`
- **Dashboards**: `grafana/provisioning/dashboards/dashboards.yml`
- **Custom Dashboard**: `grafana/dashboards/orchestrator-ai-dashboard.json`

## Metrics

### Task Metrics
- `task_duration_seconds`: Task execution time histogram
- `task_success_total`: Successful task counter
- `task_failure_total`: Failed task counter

### Agent Metrics
- `agent_execution_time_seconds`: Agent execution time histogram
- `workflow_duration_seconds`: Workflow execution time histogram

### LLM Metrics
- `llm_tokens_total`: LLM token usage counter

### Error Metrics
- `error_total`: Error counter by type and source

## Traces

### Trace Attributes
- `agent.type`: Type of agent (requirements, planner, developer, etc.)
- `agent.id`: Unique agent identifier
- `task.name`: Name of the task being executed
- `workflow.type`: Type of workflow
- `workflow.id`: Unique workflow identifier
- `execution.duration`: Execution time in seconds
- `execution.success`: Whether execution was successful
- `tokens.used`: Number of LLM tokens used

## Integration

### Python Application

```python
from src.utils.observability_init import setup_observability_for_orchestrator

# Initialize at application startup
setup_observability_for_orchestrator()
```

### Agent Instrumentation

```python
from src.utils.observability_init import instrument_agent

@instrument_agent
class MyAgent:
    # Your agent implementation
    pass
```

### Workflow Instrumentation

```python
from src.utils.observability_init import instrument_workflow

@instrument_workflow
class MyWorkflow:
    # Your workflow implementation
    pass
```

## Environment Variables

```bash
# Observability endpoints
export JAEGER_ENDPOINT="http://localhost:4318/v1/traces"
export PROMETHEUS_ENDPOINT="http://localhost:4318/v1/metrics"

# Service identification
export SERVICE_INSTANCE_ID="orchestrator-001"

# Optional: Disable components
export ENABLE_TRACING="true"
export ENABLE_METRICS="true"
export ENABLE_LOGGING="true"
```

## Troubleshooting

### Services Not Starting

```bash
# Check Docker status
docker ps

# Check service logs
docker-compose -f ../docker-compose.observability.yml logs
```

### No Data in Dashboards

1. **Check OTLP endpoint**:
   ```bash
   curl http://localhost:4318/v1/metrics
   curl http://localhost:4318/v1/traces
   ```

2. **Check service health**:
   ```bash
   curl http://localhost:9090/-/healthy  # Prometheus
   curl http://localhost:16686/api/services  # Jaeger
   ```

3. **Verify application is sending data**:
   - Check application logs for observability initialization
   - Verify environment variables are set correctly

### Performance Issues

- **High Memory Usage**: Check OTLP Collector memory limits
- **Slow Dashboard Loading**: Check Prometheus query performance
- **Missing Traces**: Verify trace sampling configuration

## Development

### Adding New Metrics

1. **Define metric in PerformanceMonitor**:
   ```python
   self.new_metric = meter.create_counter(
       name="new_metric_total",
       description="Description of new metric"
   )
   ```

2. **Record metric in your code**:
   ```python
   self.performance_monitor.new_metric.add(1, attributes={"key": "value"})
   ```

### Adding New Dashboards

1. **Create dashboard JSON** in `grafana/dashboards/`
2. **Update provisioning** in `grafana/provisioning/dashboards/dashboards.yml`
3. **Restart Grafana** to load new dashboard

### Customizing Configuration

- **OTLP Collector**: Modify `otel-collector/config.yml`
- **Prometheus**: Modify `prometheus/prometheus.yml`
- **Grafana**: Modify datasource and dashboard configurations

## Security

### Default Credentials
- **Grafana**: admin/admin
- **Change these in production**

### Network Access
- All services bind to localhost by default
- Modify Docker Compose for external access if needed

### Data Retention
- **Prometheus**: 200 hours by default
- **Jaeger**: In-memory storage (data lost on restart)
- Configure persistent storage for production

## Production Considerations

### Persistent Storage
```yaml
# Add to docker-compose.observability.yml
volumes:
  jaeger_data:
    driver: local
  prometheus_data:
    driver: local
```

### High Availability
- Use external Prometheus and Jaeger instances
- Configure multiple OTLP Collector replicas
- Set up Grafana clustering

### Security
- Use HTTPS for all endpoints
- Implement authentication for Grafana
- Use secrets management for credentials

## Support

For issues and questions:
1. Check the troubleshooting section above
2. Review application logs
3. Check service health endpoints
4. Consult the main documentation in `../docs/phase_implementations/phase_5.2_observability_stack.md` 