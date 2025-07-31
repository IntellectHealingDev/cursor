"""
Classifier Agent System for dynamic model selection and cost optimization.

This agent analyzes task requirements and routes them to the most appropriate resource:
1. Template Engine for trivial, standardized tasks
2. gemini-1.5-flash for simple, high-volume tasks
3. gemini-1.5-pro for complex, high-stakes tasks
4. HITL escalation for ambiguous or high-risk tasks
"""

import asyncio
import time
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
from pydantic import BaseModel, Field
from loguru import logger

from mcp_agent.agents.agent import Agent
from mcp_agent.workflows.llm.augmented_llm import AugmentedLLM, RequestParams
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM

from ..models.task import Task, TaskComplexity, TaskType, CostMetrics
from ..utils.template_engine import TemplateEngine


class ModelType(str, Enum):
    TEMPLATE_ENGINE = "template_engine"
    GEMINI_FLASH = "gemini-1.5-flash"
    GEMINI_PRO = "gemini-1.5-pro"
    CLAUDE_SONNET = "claude-3-sonnet-20240229"
    CLAUDE_OPUS = "claude-3-opus-20240229"
    HITL_ESCALATION = "hitl_escalation"


class ClassificationResult(BaseModel):
    """Result of task classification"""
    recommended_model: ModelType
    confidence_score: float = Field(ge=0.0, le=1.0)
    reasoning: str
    estimated_cost_usd: float
    estimated_tokens: int
    requires_orchestration: bool
    complexity: TaskComplexity
    risk_level: str = Field(description="low, medium, high, critical")
    should_escalate_to_hitl: bool = False


class ModelConfig(BaseModel):
    """Configuration for different models"""
    model_name: str
    cost_per_1k_tokens: float
    max_tokens: int
    speed_rating: str = Field(description="fast, medium, slow")
    capability_rating: str = Field(description="basic, intermediate, advanced, expert")
    best_for: List[str] = Field(description="List of task types this model excels at")


class ClassifierAgent(Agent):
    """
    Classifier Agent for dynamic model selection and cost optimization.
    
    This agent analyzes task requirements and determines the most appropriate
    resource to handle the task, optimizing for cost, speed, and quality.
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="classifier_agent",
            instruction=self._get_instruction(),
            server_names=["zen", "package-docs"],
            **kwargs
        )
        
        # Model configurations with cost estimates
        self.model_configs = {
            ModelType.TEMPLATE_ENGINE: ModelConfig(
                model_name="template_engine",
                cost_per_1k_tokens=0.0,
                max_tokens=0,
                speed_rating="instant",
                capability_rating="basic",
                best_for=["template_generation", "boilerplate_code"]
            ),
            ModelType.GEMINI_FLASH: ModelConfig(
                model_name="gemini-1.5-flash",
                cost_per_1k_tokens=0.075,  # $0.075 per 1M tokens
                max_tokens=8192,
                speed_rating="fast",
                capability_rating="intermediate",
                best_for=["code_generation", "testing", "documentation"]
            ),
            ModelType.GEMINI_PRO: ModelConfig(
                model_name="gemini-1.5-pro",
                cost_per_1k_tokens=0.375,  # $0.375 per 1M tokens
                max_tokens=32768,
                speed_rating="medium",
                capability_rating="advanced",
                best_for=["planning", "analysis", "complex_code_generation", "review"]
            ),
            ModelType.CLAUDE_SONNET: ModelConfig(
                model_name="claude-3-sonnet-20240229",
                cost_per_1k_tokens=3.0,  # $3.00 per 1M tokens
                max_tokens=200000,
                speed_rating="medium",
                capability_rating="advanced",
                best_for=["planning", "analysis", "complex_reasoning"]
            ),
            ModelType.CLAUDE_OPUS: ModelConfig(
                model_name="claude-3-opus-20240229",
                cost_per_1k_tokens=15.0,  # $15.00 per 1M tokens
                max_tokens=200000,
                speed_rating="slow",
                capability_rating="expert",
                best_for=["complex_planning", "architectural_decisions", "research"]
            )
        }
        
        # Template engine for trivial tasks
        self.template_engine = TemplateEngine()
        
        # Classification patterns
        self.complexity_keywords = {
            TaskComplexity.TRIVIAL: ["boilerplate", "template", "standard", "basic", "simple"],
            TaskComplexity.SIMPLE: ["generate", "create", "add", "implement", "write"],
            TaskComplexity.MODERATE: ["integrate", "connect", "modify", "update", "refactor"],
            TaskComplexity.COMPLEX: ["design", "architect", "optimize", "debug", "analyze"],
            TaskComplexity.VERY_COMPLEX: ["research", "investigate", "plan", "strategize", "decide"]
        }
        
        self.task_type_patterns = {
            TaskType.TEMPLATE_GENERATION: ["template", "boilerplate", "standard", "form", "component"],
            TaskType.CODE_GENERATION: ["generate", "create", "implement", "write", "code"],
            TaskType.PLANNING: ["plan", "design", "architect", "strategy", "approach"],
            TaskType.TESTING: ["test", "verify", "validate", "check", "assert"],
            TaskType.REVIEW: ["review", "analyze", "examine", "audit", "inspect"],
            TaskType.INTEGRATION: ["integrate", "connect", "merge", "combine", "link"],
            TaskType.DEPLOYMENT: ["deploy", "release", "publish", "install", "configure"],
            TaskType.ANALYSIS: ["analyze", "investigate", "study", "examine", "research"],
            TaskType.RESEARCH: ["research", "find", "discover", "explore", "investigate"]
        }

    def _get_instruction(self) -> str:
        """Get the instruction for the classifier agent."""
        return """
        You are a Classifier Agent responsible for analyzing tasks and determining the most appropriate resource to handle them.
        
        Your role is to:
        1. Analyze task descriptions and requirements
        2. Determine task complexity and type
        3. Estimate resource requirements (tokens, cost, time)
        4. Recommend the most appropriate model or resource
        5. Assess risk levels and determine if human escalation is needed
        
        Available resources:
        - Template Engine: For trivial, standardized tasks (free, instant)
        - gemini-1.5-flash: For simple, high-volume tasks (fast, low cost)
        - gemini-1.5-pro: For complex, high-stakes tasks (medium speed, moderate cost)
        - claude-3-sonnet: For advanced reasoning tasks (medium speed, higher cost)
        - claude-3-opus: For expert-level tasks (slow, highest cost)
        - HITL Escalation: For ambiguous or high-risk tasks requiring human input
        
        Always consider:
        - Cost optimization
        - Speed requirements
        - Quality requirements
        - Risk assessment
        - Resource availability
        
        Provide detailed reasoning for your classification decisions.
        """

    async def classify_task(self, task: Task) -> ClassificationResult:
        """
        Classify a task and determine the most appropriate resource.
        
        Args:
            task: The task to classify
            
        Returns:
            ClassificationResult with recommendations
        """
        start_time = time.time()
        
        try:
            # Analyze task description and context
            complexity = self._analyze_complexity(task)
            task_type = self._analyze_task_type(task)
            estimated_tokens = self._estimate_token_usage(task, complexity, task_type)
            
            # Determine if task can use template engine
            if self._can_use_template_engine(task, task_type):
                return ClassificationResult(
                    recommended_model=ModelType.TEMPLATE_ENGINE,
                    confidence_score=0.95,
                    reasoning="Task matches template engine patterns for standardized code generation",
                    estimated_cost_usd=0.0,
                    estimated_tokens=0,
                    requires_orchestration=False,
                    complexity=TaskComplexity.TRIVIAL,
                    risk_level="low",
                    should_escalate_to_hitl=False
                )
            
            # Determine appropriate model based on complexity and type
            recommended_model = self._select_model(complexity, task_type, estimated_tokens)
            
            # Calculate cost estimates
            model_config = self.model_configs[recommended_model]
            estimated_cost = (estimated_tokens / 1000) * model_config.cost_per_1k_tokens
            
            # Assess risk level
            risk_level = self._assess_risk_level(task, complexity, estimated_cost)
            
            # Determine if HITL escalation is needed
            should_escalate = self._should_escalate_to_hitl(task, complexity, risk_level, estimated_cost)
            
            # Calculate confidence score
            confidence_score = self._calculate_confidence_score(task, complexity, task_type)
            
            # Determine if orchestration is required
            requires_orchestration = self._requires_orchestration(complexity, task_type)
            
            classification_time = time.time() - start_time
            
            logger.info(f"Task {task.id} classified in {classification_time:.2f}s: {recommended_model.value}")
            
            return ClassificationResult(
                recommended_model=recommended_model,
                confidence_score=confidence_score,
                reasoning=f"Task classified as {complexity.value} {task_type.value} requiring {recommended_model.value}",
                estimated_cost_usd=estimated_cost,
                estimated_tokens=estimated_tokens,
                requires_orchestration=requires_orchestration,
                complexity=complexity,
                risk_level=risk_level,
                should_escalate_to_hitl=should_escalate
            )
            
        except Exception as e:
            logger.exception(f"Error classifying task {task.id}")
            # Default to safe choice
            return ClassificationResult(
                recommended_model=ModelType.GEMINI_PRO,
                confidence_score=0.5,
                reasoning=f"Classification failed, defaulting to {ModelType.GEMINI_PRO.value}",
                estimated_cost_usd=1.0,
                estimated_tokens=2000,
                requires_orchestration=True,
                complexity=TaskComplexity.MODERATE,
                risk_level="medium",
                should_escalate_to_hitl=True
            )

    def _analyze_complexity(self, task: Task) -> TaskComplexity:
        """Analyze task complexity based on description and context."""
        description_lower = task.description.lower()
        
        # Count complexity indicators
        complexity_scores = {complexity: 0 for complexity in TaskComplexity}
        
        for complexity, keywords in self.complexity_keywords.items():
            for keyword in keywords:
                if keyword in description_lower:
                    complexity_scores[complexity] += 1
        
        # Additional complexity factors
        if len(task.success_criteria) > 5:
            complexity_scores[TaskComplexity.COMPLEX] += 1
        if len(task.expected_outputs) > 3:
            complexity_scores[TaskComplexity.MODERATE] += 1
        if "architect" in description_lower or "design" in description_lower:
            complexity_scores[TaskComplexity.COMPLEX] += 2
        if "research" in description_lower or "investigate" in description_lower:
            complexity_scores[TaskComplexity.VERY_COMPLEX] += 2
        
        # Return highest scoring complexity
        return max(complexity_scores.items(), key=lambda x: x[1])[0]

    def _analyze_task_type(self, task: Task) -> TaskType:
        """Analyze task type based on description and context."""
        description_lower = task.description.lower()
        
        # Count type indicators
        type_scores = {task_type: 0 for task_type in TaskType}
        
        for task_type, patterns in self.task_type_patterns.items():
            for pattern in patterns:
                if pattern in description_lower:
                    type_scores[task_type] += 1
        
        # Additional type indicators
        if any(word in description_lower for word in ["test", "spec", "verify"]):
            type_scores[TaskType.TESTING] += 1
        if any(word in description_lower for word in ["review", "audit", "check"]):
            type_scores[TaskType.REVIEW] += 1
        if any(word in description_lower for word in ["deploy", "release", "publish"]):
            type_scores[TaskType.DEPLOYMENT] += 1
        
        # Return highest scoring type
        return max(type_scores.items(), key=lambda x: x[1])[0]

    def _estimate_token_usage(self, task: Task, complexity: TaskComplexity, task_type: TaskType) -> int:
        """Estimate token usage for the task."""
        base_tokens = 500  # Base tokens for task description
        
        # Complexity multipliers
        complexity_multipliers = {
            TaskComplexity.TRIVIAL: 1.0,
            TaskComplexity.SIMPLE: 1.5,
            TaskComplexity.MODERATE: 2.5,
            TaskComplexity.COMPLEX: 4.0,
            TaskComplexity.VERY_COMPLEX: 6.0
        }
        
        # Task type multipliers
        type_multipliers = {
            TaskType.TEMPLATE_GENERATION: 0.5,
            TaskType.CODE_GENERATION: 2.0,
            TaskType.PLANNING: 3.0,
            TaskType.TESTING: 1.5,
            TaskType.REVIEW: 2.5,
            TaskType.INTEGRATION: 3.0,
            TaskType.DEPLOYMENT: 2.0,
            TaskType.ANALYSIS: 3.5,
            TaskType.RESEARCH: 4.0
        }
        
        # Calculate estimated tokens
        estimated_tokens = int(
            base_tokens * 
            complexity_multipliers[complexity] * 
            type_multipliers[task_type]
        )
        
        # Add tokens for context and success criteria
        context_tokens = len(str(task.context)) // 4  # Rough estimate
        criteria_tokens = sum(len(criteria) for criteria in task.success_criteria) // 4
        
        return estimated_tokens + context_tokens + criteria_tokens

    def _can_use_template_engine(self, task: Task, task_type: TaskType) -> bool:
        """Determine if task can use template engine."""
        if task_type != TaskType.TEMPLATE_GENERATION:
            return False
        
        # Check if task description matches template patterns
        template_patterns = [
            "create a", "generate a", "add a", "implement a",
            "react component", "api endpoint", "database model",
            "form", "table", "list", "detail", "edit", "create"
        ]
        
        description_lower = task.description.lower()
        return any(pattern in description_lower for pattern in template_patterns)

    def _select_model(self, complexity: TaskComplexity, task_type: TaskType, estimated_tokens: int) -> ModelType:
        """Select the most appropriate model based on complexity and requirements."""
        
        # Very complex tasks -> Claude Opus
        if complexity == TaskComplexity.VERY_COMPLEX:
            return ModelType.CLAUDE_OPUS
        
        # Complex tasks -> Claude Sonnet or Gemini Pro
        if complexity == TaskComplexity.COMPLEX:
            if task_type in [TaskType.PLANNING, TaskType.ANALYSIS, TaskType.RESEARCH]:
                return ModelType.CLAUDE_SONNET
            else:
                return ModelType.GEMINI_PRO
        
        # Moderate tasks -> Gemini Pro
        if complexity == TaskComplexity.MODERATE:
            return ModelType.GEMINI_PRO
        
        # Simple tasks -> Gemini Flash
        if complexity == TaskComplexity.SIMPLE:
            return ModelType.GEMINI_FLASH
        
        # Trivial tasks -> Template Engine (handled earlier)
        return ModelType.GEMINI_FLASH

    def _assess_risk_level(self, task: Task, complexity: TaskComplexity, estimated_cost: float) -> str:
        """Assess risk level of the task."""
        risk_score = 0
        
        # Complexity risk
        complexity_risk = {
            TaskComplexity.TRIVIAL: 0,
            TaskComplexity.SIMPLE: 1,
            TaskComplexity.MODERATE: 2,
            TaskComplexity.COMPLEX: 3,
            TaskComplexity.VERY_COMPLEX: 4
        }
        risk_score += complexity_risk[complexity]
        
        # Cost risk
        if estimated_cost > 10.0:
            risk_score += 3
        elif estimated_cost > 5.0:
            risk_score += 2
        elif estimated_cost > 1.0:
            risk_score += 1
        
        # Context risk
        if "production" in task.description.lower():
            risk_score += 2
        if "security" in task.description.lower():
            risk_score += 2
        if "critical" in task.description.lower():
            risk_score += 2
        
        # Determine risk level
        if risk_score >= 6:
            return "critical"
        elif risk_score >= 4:
            return "high"
        elif risk_score >= 2:
            return "medium"
        else:
            return "low"

    def _should_escalate_to_hitl(self, task: Task, complexity: TaskComplexity, risk_level: str, estimated_cost: float) -> bool:
        """Determine if task should be escalated to human-in-the-loop."""
        
        # High risk tasks
        if risk_level in ["high", "critical"]:
            return True
        
        # High cost tasks
        if estimated_cost > 5.0:
            return True
        
        # Very complex tasks
        if complexity == TaskComplexity.VERY_COMPLEX:
            return True
        
        # Ambiguous tasks
        if len(task.success_criteria) == 0 or len(task.expected_outputs) == 0:
            return True
        
        # Production-related tasks
        if "production" in task.description.lower():
            return True
        
        return False

    def _calculate_confidence_score(self, task: Task, complexity: TaskComplexity, task_type: TaskType) -> float:
        """Calculate confidence score for the classification."""
        confidence = 0.7  # Base confidence
        
        # Increase confidence for clear task descriptions
        if len(task.description) > 50:
            confidence += 0.1
        
        # Increase confidence for detailed success criteria
        if len(task.success_criteria) > 2:
            confidence += 0.1
        
        # Increase confidence for clear expected outputs
        if len(task.expected_outputs) > 1:
            confidence += 0.1
        
        # Decrease confidence for ambiguous terms
        ambiguous_terms = ["maybe", "possibly", "perhaps", "might", "could", "should"]
        if any(term in task.description.lower() for term in ambiguous_terms):
            confidence -= 0.2
        
        return min(confidence, 1.0)

    def _requires_orchestration(self, complexity: TaskComplexity, task_type: TaskType) -> bool:
        """Determine if task requires full orchestration."""
        
        # Trivial tasks don't need orchestration
        if complexity == TaskComplexity.TRIVIAL:
            return False
        
        # Simple tasks with clear patterns might not need orchestration
        if complexity == TaskComplexity.SIMPLE and task_type in [TaskType.CODE_GENERATION, TaskType.TESTING]:
            return False
        
        return True

    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute the classifier agent."""
        # This method is not typically used directly
        # The classify_task method is the main interface
        raise NotImplementedError("Use classify_task() method instead of execute()") 