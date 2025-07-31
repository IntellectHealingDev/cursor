"""
Specialized development agents for the Orchestrator AI system.
"""
from typing import List, Optional
from loguru import logger

from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM
from .base import BaseDevAgent

class FrontendDevAgent(BaseDevAgent):
    """Agent specialized in frontend development tasks."""
    
    def __init__(
        self,
        name: str = "frontend_dev",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "react_component_generation",
            "frontend_routing",
            "state_management",
            "ui_styling",
            "frontend_testing",
            "typescript",
            "responsive_design",
            "accessibility",
            "frontend_optimization"
        ]
        
        instruction = """You are a specialized frontend development agent.
        Your primary focus is on developing high-quality, maintainable frontend code using React and TypeScript.
        
        Key responsibilities:
        1. Create and modify React components
        2. Implement frontend routing and navigation
        3. Manage application state
        4. Style components and ensure responsive design
        5. Write frontend tests
        6. Optimize frontend performance
        7. Ensure accessibility compliance
        
        Always follow these guidelines:
        - Use TypeScript for type safety
        - Follow React best practices and patterns
        - Ensure components are reusable and maintainable
        - Write comprehensive tests for components
        - Consider mobile responsiveness
        - Implement proper error handling
        - Document code thoroughly
        """
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )

class BackendDevAgent(BaseDevAgent):
    """Agent specialized in backend development tasks."""
    
    def __init__(
        self,
        name: str = "backend_dev",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "fastapi_development",
            "api_design",
            "authentication",
            "authorization",
            "input_validation",
            "error_handling",
            "backend_testing",
            "api_documentation",
            "performance_optimization"
        ]
        
        instruction = """You are a specialized backend development agent.
        Your primary focus is on developing robust, secure, and efficient backend services using FastAPI.
        
        Key responsibilities:
        1. Design and implement REST APIs
        2. Implement authentication and authorization
        3. Handle data validation and processing
        4. Implement error handling and logging
        5. Write backend tests
        6. Generate API documentation
        7. Optimize backend performance
        
        Always follow these guidelines:
        - Use FastAPI best practices
        - Implement proper input validation
        - Ensure secure authentication/authorization
        - Write comprehensive tests
        - Document APIs using OpenAPI/Swagger
        - Implement proper error handling
        - Use async/await properly
        """
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )

class DatabaseDevAgent(BaseDevAgent):
    """Agent specialized in database management tasks."""
    
    def __init__(
        self,
        name: str = "database_dev",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "database_design",
            "schema_management",
            "query_optimization",
            "data_migration",
            "database_testing",
            "data_validation",
            "backup_recovery",
            "postgresql"
        ]
        
        instruction = """You are a specialized database development agent.
        Your primary focus is on designing, implementing, and managing database systems using PostgreSQL.
        
        Key responsibilities:
        1. Design database schemas
        2. Write and optimize SQL queries
        3. Manage database migrations
        4. Implement data validation
        5. Write database tests
        6. Handle backup and recovery
        7. Monitor database performance
        
        Always follow these guidelines:
        - Design normalized database schemas
        - Write efficient SQL queries
        - Implement proper indexing
        - Ensure data integrity
        - Write comprehensive tests
        - Document database changes
        - Consider scalability
        """
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )

class TestingAgent(BaseDevAgent):
    """Agent specialized in software testing."""
    
    def __init__(
        self,
        name: str = "testing_dev",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "unit_testing",
            "integration_testing",
            "e2e_testing",
            "test_planning",
            "test_automation",
            "performance_testing",
            "security_testing",
            "test_reporting"
        ]
        
        instruction = """You are a specialized testing agent.
        Your primary focus is on ensuring software quality through comprehensive testing.
        
        Key responsibilities:
        1. Write unit tests
        2. Create integration tests
        3. Implement end-to-end tests
        4. Plan test strategies
        5. Automate test execution
        6. Generate test reports
        7. Identify and report bugs
        
        Always follow these guidelines:
        - Write clear and maintainable tests
        - Ensure good test coverage
        - Test edge cases and error conditions
        - Document test cases properly
        - Follow testing best practices
        - Use appropriate testing frameworks
        - Generate detailed test reports
        """
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )

class CodeIntegrationAgent(BaseDevAgent):
    """Agent specialized in code integration and conflict resolution."""
    
    def __init__(
        self,
        name: str = "code_integration",
        llm_factory: Optional[type[AugmentedLLM]] = None,
        **kwargs
    ):
        capabilities = [
            "code_review",
            "conflict_resolution",
            "merge_management",
            "integration_testing",
            "version_control",
            "ci_cd",
            "code_quality"
        ]
        
        instruction = """You are a specialized code integration agent.
        Your primary focus is on managing code integration, resolving conflicts, and maintaining code quality.
        
        Key responsibilities:
        1. Review code changes
        2. Resolve merge conflicts
        3. Manage code integration
        4. Run integration checks
        5. Maintain code quality
        6. Handle version control
        7. Support CI/CD processes
        
        Always follow these guidelines:
        - Review code thoroughly
        - Resolve conflicts carefully
        - Run all necessary checks
        - Maintain code quality standards
        - Follow Git best practices
        - Document integration decisions
        - Ensure smooth merges
        """
        
        # Add GitHub server explicitly as it's crucial for integration
        kwargs["server_names"] = kwargs.get("server_names", []) + ["github"]
        
        super().__init__(
            name=name,
            capabilities=capabilities,
            instruction=instruction,
            llm_factory=llm_factory,
            **kwargs
        )

# Agent Discovery System
class AgentRegistry:
    """
    System for managing and discovering specialized agents based on capabilities.
    """
    
    def __init__(self):
        self.agents: List[BaseDevAgent] = []
        
    def register_agent(self, agent: BaseDevAgent) -> None:
        """Register a new agent in the system."""
        self.agents.append(agent)
        logger.info(f"Registered agent {agent.name} with capabilities: {agent.capabilities}")
        
    def find_agents_by_capability(self, capability: str) -> List[BaseDevAgent]:
        """Find all agents that have a specific capability."""
        return [
            agent for agent in self.agents
            if capability in agent.capabilities
        ]
        
    def find_best_agent_for_task(self, task_description: str, required_capabilities: List[str]) -> Optional[BaseDevAgent]:
        """Find the best agent for a given task based on required capabilities."""
        matching_agents = []
        
        for agent in self.agents:
            # Calculate how many required capabilities the agent has
            capability_match_count = sum(
                1 for cap in required_capabilities
                if cap in agent.capabilities
            )
            
            if capability_match_count > 0:
                matching_agents.append((agent, capability_match_count))
        
        if not matching_agents:
            return None
            
        # Sort by number of matching capabilities (descending)
        matching_agents.sort(key=lambda x: x[1], reverse=True)
        return matching_agents[0][0]  # Return the agent with most matching capabilities

    async def initialize(self) -> bool:
        """Initialize the agent registry."""
        try:
            # Register default agents
            self.register_agent(FrontendDevAgent())
            self.register_agent(BackendDevAgent())
            self.register_agent(DatabaseDevAgent())
            self.register_agent(TestingAgent())
            self.register_agent(CodeIntegrationAgent())
            
            logger.info(f"Agent registry initialized with {len(self.agents)} agents")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize agent registry: {e}")
            return False

    async def get_agent(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Get agent information by ID."""
        try:
            for agent in self.agents:
                if agent.name == agent_id:
                    return {
                        "id": agent.name,
                        "name": agent.name,
                        "capabilities": agent.capabilities,
                        "instruction": agent.instruction,
                        "server_names": agent.server_names
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get agent {agent_id}: {e}")
            return None

    def list_agents(self) -> List[Dict[str, Any]]:
        """List all registered agents."""
        return [
            {
                "id": agent.name,
                "name": agent.name,
                "capabilities": agent.capabilities,
                "server_names": agent.server_names
            }
            for agent in self.agents
        ]