"""
Tests for the specialized development agents.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from orchestrator.src.agents.development import (
    FrontendDevAgent,
    BackendDevAgent,
    DatabaseDevAgent,
    TestingAgent,
    CodeIntegrationAgent,
    AgentRegistry
)

@pytest.fixture
def mock_llm_factory():
    """Create a mock LLM factory."""
    mock_llm = AsyncMock()
    mock_llm.generate_str = AsyncMock(return_value="Task completed successfully")
    
    factory = MagicMock()
    factory.return_value = mock_llm
    return factory

@pytest.mark.asyncio
async def test_frontend_dev_agent(mock_llm_factory):
    """Test frontend development agent initialization and execution."""
    agent = FrontendDevAgent(llm_factory=mock_llm_factory)
    
    # Verify capabilities
    assert "react_component_generation" in agent.capabilities
    assert "typescript" in agent.capabilities
    
    # Test execution
    result = await agent.execute("Create a React component", task_id="test_task")
    assert result == "Task completed successfully"
    
    # Verify LLM was called with correct parameters
    mock_llm = mock_llm_factory.return_value
    mock_llm.generate_str.assert_called_once()

@pytest.mark.asyncio
async def test_backend_dev_agent(mock_llm_factory):
    """Test backend development agent initialization and execution."""
    agent = BackendDevAgent(llm_factory=mock_llm_factory)
    
    # Verify capabilities
    assert "fastapi_development" in agent.capabilities
    assert "api_design" in agent.capabilities
    
    # Test execution
    result = await agent.execute("Create a FastAPI endpoint", task_id="test_task")
    assert result == "Task completed successfully"

@pytest.mark.asyncio
async def test_database_dev_agent(mock_llm_factory):
    """Test database development agent initialization and execution."""
    agent = DatabaseDevAgent(llm_factory=mock_llm_factory)
    
    # Verify capabilities
    assert "database_design" in agent.capabilities
    assert "postgresql" in agent.capabilities
    
    # Test execution
    result = await agent.execute("Design a database schema", task_id="test_task")
    assert result == "Task completed successfully"

@pytest.mark.asyncio
async def test_testing_agent(mock_llm_factory):
    """Test testing agent initialization and execution."""
    agent = TestingAgent(llm_factory=mock_llm_factory)
    
    # Verify capabilities
    assert "unit_testing" in agent.capabilities
    assert "integration_testing" in agent.capabilities
    
    # Test execution
    result = await agent.execute("Write unit tests", task_id="test_task")
    assert result == "Task completed successfully"

@pytest.mark.asyncio
async def test_code_integration_agent(mock_llm_factory):
    """Test code integration agent initialization and execution."""
    agent = CodeIntegrationAgent(llm_factory=mock_llm_factory)
    
    # Verify capabilities
    assert "code_review" in agent.capabilities
    assert "conflict_resolution" in agent.capabilities
    
    # Verify GitHub server is included
    assert "github" in agent.server_names
    
    # Test execution
    result = await agent.execute("Review and merge PR", task_id="test_task")
    assert result == "Task completed successfully"

def test_agent_registry():
    """Test the agent registry and discovery system."""
    registry = AgentRegistry()
    
    # Create test agents
    frontend_agent = FrontendDevAgent()
    backend_agent = BackendDevAgent()
    
    # Register agents
    registry.register_agent(frontend_agent)
    registry.register_agent(backend_agent)
    
    # Test capability-based discovery
    react_agents = registry.find_agents_by_capability("react_component_generation")
    assert len(react_agents) == 1
    assert react_agents[0] == frontend_agent
    
    api_agents = registry.find_agents_by_capability("api_design")
    assert len(api_agents) == 1
    assert api_agents[0] == backend_agent
    
    # Test best agent finding
    best_agent = registry.find_best_agent_for_task(
        "Create a React component",
        ["react_component_generation", "typescript"]
    )
    assert best_agent == frontend_agent
    
    # Test no matching agent
    no_agent = registry.find_best_agent_for_task(
        "Invalid task",
        ["invalid_capability"]
    )
    assert no_agent is None