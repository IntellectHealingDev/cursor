#!/bin/bash

# Start Observability Stack for OrchestratorAI
# This script starts Jaeger, Prometheus, Grafana, and OpenTelemetry Collector

set -e

echo "🚀 Starting OrchestratorAI Observability Stack..."

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

# Check if docker-compose is available
if ! command -v docker-compose &> /dev/null; then
    echo "❌ docker-compose is not installed. Please install it first."
    exit 1
fi

# Navigate to the orchestrator directory
cd "$(dirname "$0")/.."

# Create logs directory if it doesn't exist
mkdir -p logs

# Start the observability stack
echo "📊 Starting observability services..."
docker-compose -f docker-compose.observability.yml up -d

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 10

# Check if services are running
echo "🔍 Checking service status..."
docker-compose -f docker-compose.observability.yml ps

echo ""
echo "✅ Observability Stack is running!"
echo ""
echo "📊 Access URLs:"
echo "   Grafana Dashboard: http://localhost:3000 (admin/admin)"
echo "   Jaeger UI:        http://localhost:16686"
echo "   Prometheus:       http://localhost:9090"
echo ""
echo "🔧 Configuration:"
echo "   OTLP Endpoint:    http://localhost:4318"
echo "   Metrics Endpoint: http://localhost:4318/v1/metrics"
echo ""
echo "📝 To stop the stack, run: ./scripts/stop_observability.sh"
echo "" 