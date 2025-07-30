#!/bin/bash

# Stop Observability Stack for OrchestratorAI

set -e

echo "🛑 Stopping OrchestratorAI Observability Stack..."

# Navigate to the orchestrator directory
cd "$(dirname "$0")/.."

# Stop the observability stack
echo "📊 Stopping observability services..."
docker-compose -f docker-compose.observability.yml down

echo "✅ Observability Stack stopped!"
echo ""
echo "💡 To start it again, run: ./scripts/start_observability.sh"
echo "" 