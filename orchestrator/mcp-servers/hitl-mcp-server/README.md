# HITL MCP Server

Human-in-the-Loop (HITL) MCP Server for Phase 9.1 of Orchestrator AI.

## Overview

The HITL MCP Server provides tools for human-in-the-loop interactions, including notification delivery, request management, and operator coordination. This server enables autonomous agents to request human input and coordinate with human operators through a standardized MCP interface.

## Features

### Core Functionality
- **Operator Notification**: Send notifications to human operators via multiple channels
- **HITL Request Management**: Create and manage human-in-the-loop requests
- **Response Handling**: Process human responses to HITL requests
- **Escalation Procedures**: Handle request escalation to emergency operators
- **Operator Management**: Register and manage human operators
- **Workload Tracking**: Monitor operator workload and availability

### Notification Channels
- **Console**: Direct console output for immediate visibility
- **File**: File-based notifications for persistent records
- **Webhook**: HTTP webhook notifications (placeholder for external integrations)
- **Email**: Email notifications (placeholder for email service integration)

### Request Types
- **Approval**: Requests requiring human approval
- **Decision**: Requests requiring human decision-making
- **Clarification**: Requests requiring clarification from humans
- **Review**: Requests requiring human review
- **Emergency**: Urgent requests requiring immediate human attention

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Configure the server in your MCP configuration:
```json
{
  "mcpServers": {
    "hitl": {
      "command": "python",
      "args": ["mcp-servers/hitl-mcp-server/hitl_mcp_server.py"],
      "env": {
        "PYTHONPATH": "${PYTHONPATH}"
      }
    }
  }
}
```

## Usage

### Starting the Server

The server can be started directly:
```bash
python hitl_mcp_server.py
```

Or through the MCP framework:
```bash
mcp hitl
```

### Available Tools

#### send_operator_notification
Send a notification to a specific human operator.

**Parameters:**
- `operator_id` (string): ID of the operator to notify
- `notification_type` (string): Type of notification (new_request, escalation, reminder, timeout_warning, urgent)
- `title` (string): Notification title
- `message` (string): Notification message
- `request_id` (string, optional): Associated HITL request ID
- `priority` (string, optional): Notification priority (low, normal, high, urgent)
- `channels` (array, optional): Notification channels to use
- `timeout_seconds` (integer, optional): Notification timeout in seconds

#### create_hitl_request
Create a new HITL request for human review.

**Parameters:**
- `request_type` (string): Type of request (approval, decision, clarification, review, emergency)
- `title` (string): Request title
- `description` (string): Detailed request description
- `source_agent_id` (string): ID of the agent making the request
- `severity` (string, optional): Request severity (low, medium, high, critical)
- `urgency` (string, optional): Request urgency (low, normal, high, urgent)
- `timeout_minutes` (integer, optional): Request timeout in minutes
- `default_action` (string, optional): Default action if timeout occurs
- `context` (object, optional): Additional request context

#### submit_hitl_response
Submit a human response to a HITL request.

**Parameters:**
- `request_id` (string): ID of the HITL request
- `response_type` (string): Type of response (approved, rejected, modified, deferred)
- `decision` (string): Human decision or response
- `responder_id` (string): ID of the human responder
- `reasoning` (string, optional): Reasoning behind the decision
- `modifications` (object, optional): Any modifications to the original request

#### escalate_request
Escalate a HITL request to emergency operators.

**Parameters:**
- `request_id` (string): ID of the HITL request to escalate
- `escalation_reason` (string): Reason for escalation
- `urgency_level` (string): Escalation urgency level (high, urgent, emergency)
- `target_operators` (array, optional): Specific operators to escalate to

#### get_request_status
Get the current status of a HITL request.

**Parameters:**
- `request_id` (string): ID of the HITL request

#### get_operator_workload
Get current workload for a specific operator.

**Parameters:**
- `operator_id` (string): ID of the operator

#### register_operator
Register a new human operator.

**Parameters:**
- `operator_id` (string): Unique operator ID
- `name` (string): Operator name
- `specializations` (array, optional): Areas of specialization
- `max_concurrent_requests` (integer, optional): Maximum concurrent requests
- `notification_channels` (array, optional): Preferred notification channels

#### update_operator_status
Update operator availability status.

**Parameters:**
- `operator_id` (string): ID of the operator
- `is_available` (boolean): Whether operator is available
- `status_message` (string, optional): Status message

## Default Operators

The server comes with three default operators:

1. **Primary Operator** (`operator_1`)
   - Specializations: approval, decision, review
   - Max concurrent requests: 5
   - Channels: console, file

2. **Secondary Operator** (`operator_2`)
   - Specializations: clarification, configuration
   - Max concurrent requests: 3
   - Channels: console, file

3. **Emergency Operator** (`emergency_operator`)
   - Specializations: emergency, critical
   - Max concurrent requests: 10
   - Channels: console, file, webhook

## Configuration

### Environment Variables
- `PYTHONPATH`: Python path for module resolution
- `HITL_LOG_LEVEL`: Logging level (default: INFO)
- `HITL_NOTIFICATION_DIR`: Directory for file notifications (default: hitl_notifications)

### Customization
You can customize the server by modifying:
- Default operators in `_setup_default_operators()`
- Notification channels in `notification_channels`
- Request templates in the HITL manager
- Timeout and escalation settings

## Integration with Orchestrator AI

This MCP server integrates with the Orchestrator AI system through:

1. **HITL Manager Agent**: Coordinates HITL requests and responses
2. **Notification Tools**: Enhanced notification capabilities
3. **Error Integration Workflow**: Handles error-related HITL requests
4. **Dashboard**: Provides web interface for human operators

## Testing

Run the demo to test the HITL system:
```bash
python examples/phase_9_1_hitl_completion_demo.py
```

## Development

### Adding New Notification Channels
1. Add the channel function to `notification_channels`
2. Implement the channel function (e.g., `_send_sms_notification`)
3. Update operator configurations to include the new channel

### Adding New Request Types
1. Add the request type to `HITLRequestType` enum
2. Update request templates in the HITL manager
3. Add handling logic for the new request type

### Adding New Tools
1. Add the tool definition to the `tools` list
2. Implement the tool handler method
3. Add the tool to the `call_tool` method

## Troubleshooting

### Common Issues
1. **MCP Server Not Found**: Ensure the server is properly configured in your MCP configuration
2. **Notification Failures**: Check that notification channels are properly configured
3. **Operator Not Found**: Verify that the operator ID exists and is available

### Logging
The server uses Python's logging module. Set `HITL_LOG_LEVEL` to control log verbosity.

## License

This project is part of the Orchestrator AI system and follows the same licensing terms. 