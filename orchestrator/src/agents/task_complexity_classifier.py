"""
Task-Complexity-Classifier for orchestration overhead optimization.

This agent analyzes task complexity and determines whether to bypass full recursive
orchestration for simpler tasks, optimizing for efficiency.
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

from ..models.task import Task, TaskComplexity, TaskType
from ..agents.classifier_agent import ClassificationResult, ModelType


class OrchestrationLevel(str, Enum):
    DIRECT_EXECUTION = "direct_execution"
    SIMPLE_DELEGATION = "simple_delegation"
    FULL_ORCHESTRATION = "full_orchestration"


class ComplexityAnalysis(BaseModel):
    """Result of task complexity analysis"""
    complexity_score: float = Field(ge=0.0, le=1.0, description="0.0 = trivial, 1.0 = very complex")
    orchestration_level: OrchestrationLevel
    recommended_approach: str
    estimated_overhead_seconds: float
    confidence_score: float = Field(ge=0.0, le=1.0)
    bypass_reasoning: str
    risk_assessment: str = Field(description="low, medium, high")


class ComplexityFactors(BaseModel):
    """Factors that contribute to task complexity"""
    description_length: float = Field(ge=0.0, le=1.0)
    success_criteria_count: float = Field(ge=0.0, le=1.0)
    expected_outputs_count: float = Field(ge=0.0, le=1.0)
    context_complexity: float = Field(ge=0.0, le=1.0)
    task_type_complexity: float = Field(ge=0.0, le=1.0)
    dependency_complexity: float = Field(ge=0.0, le=1.0)
    technical_complexity: float = Field(ge=0.0, le=1.0)


class TaskComplexityClassifier(Agent):
    """
    Task-Complexity-Classifier for orchestration overhead optimization.
    
    This agent analyzes task complexity and determines the most efficient
    orchestration approach, bypassing full recursive orchestration for simpler tasks.
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="task_complexity_classifier",
            instruction=self._get_instruction(),
            server_names=["zen"],
            **kwargs
        )
        
        # Complexity thresholds
        self.complexity_thresholds = {
            OrchestrationLevel.DIRECT_EXECUTION: 0.2,  # Very simple tasks
            OrchestrationLevel.SIMPLE_DELEGATION: 0.5,  # Simple tasks
            OrchestrationLevel.FULL_ORCHESTRATION: 1.0   # Complex tasks
        }
        
        # Task type complexity weights
        self.task_type_weights = {
            TaskType.TEMPLATE_GENERATION: 0.1,
            TaskType.CODE_GENERATION: 0.3,
            TaskType.TESTING: 0.4,
            TaskType.REVIEW: 0.6,
            TaskType.INTEGRATION: 0.7,
            TaskType.PLANNING: 0.8,
            TaskType.ANALYSIS: 0.8,
            TaskType.DEPLOYMENT: 0.9,
            TaskType.RESEARCH: 1.0
        }
        
        # Complexity keywords and patterns
        self.complexity_patterns = {
            "simple": ["create", "add", "generate", "implement", "write", "make"],
            "moderate": ["modify", "update", "change", "edit", "refactor", "improve"],
            "complex": ["design", "architect", "optimize", "debug", "analyze", "investigate"],
            "very_complex": ["research", "plan", "strategize", "decide", "evaluate", "assess"]
        }
        
        # Technical complexity indicators
        self.technical_indicators = {
            "low": ["basic", "simple", "standard", "template", "boilerplate"],
            "medium": ["integration", "connection", "api", "database", "frontend"],
            "high": ["architecture", "optimization", "performance", "scalability", "security"],
            "very_high": ["research", "investigation", "analysis", "planning", "strategy"]
        }

    def _get_instruction(self) -> str:
        """Get the instruction for the task complexity classifier."""
        return """
        You are a Task-Complexity-Classifier responsible for analyzing task complexity and determining the most efficient orchestration approach.
        
        Your role is to:
        1. Analyze task descriptions, requirements, and context
        2. Calculate complexity scores based on multiple factors
        3. Determine the appropriate orchestration level
        4. Optimize for efficiency by bypassing unnecessary overhead
        5. Assess risks of bypassing full orchestration
        
        Orchestration levels:
        - Direct Execution: For trivial tasks that can be executed immediately
        - Simple Delegation: For simple tasks that need minimal orchestration
        - Full Orchestration: For complex tasks requiring full recursive orchestration
        
        Always prioritize efficiency while maintaining quality and reliability.
        """

    async def analyze_complexity(self, task: Task) -> ComplexityAnalysis:
        """
        Analyze task complexity and determine orchestration approach.
        
        Args:
            task: The task to analyze
            
        Returns:
            ComplexityAnalysis with recommendations
        """
        start_time = time.time()
        
        try:
            # Calculate complexity factors
            factors = self._calculate_complexity_factors(task)
            
            # Calculate overall complexity score
            complexity_score = self._calculate_complexity_score(factors)
            
            # Determine orchestration level
            orchestration_level = self._determine_orchestration_level(complexity_score, task)
            
            # Generate recommendations
            recommended_approach = self._generate_recommendation(orchestration_level, task)
            
            # Estimate overhead
            estimated_overhead = self._estimate_overhead(orchestration_level)
            
            # Calculate confidence
            confidence_score = self._calculate_confidence(factors, task)
            
            # Generate bypass reasoning
            bypass_reasoning = self._generate_bypass_reasoning(orchestration_level, complexity_score, task)
            
            # Assess risks
            risk_assessment = self._assess_risks(orchestration_level, task)
            
            analysis_time = time.time() - start_time
            
            logger.info(f"Task {task.id} complexity analyzed in {analysis_time:.2f}s: {orchestration_level.value}")
            
            return ComplexityAnalysis(
                complexity_score=complexity_score,
                orchestration_level=orchestration_level,
                recommended_approach=recommended_approach,
                estimated_overhead_seconds=estimated_overhead,
                confidence_score=confidence_score,
                bypass_reasoning=bypass_reasoning,
                risk_assessment=risk_assessment
            )
            
        except Exception as e:
            logger.exception(f"Error analyzing task complexity for {task.id}")
            # Default to safe choice
            return ComplexityAnalysis(
                complexity_score=0.5,
                orchestration_level=OrchestrationLevel.FULL_ORCHESTRATION,
                recommended_approach="Default to full orchestration due to analysis error",
                estimated_overhead_seconds=30.0,
                confidence_score=0.5,
                bypass_reasoning="Analysis failed, using safe default",
                risk_assessment="medium"
            )

    def _calculate_complexity_factors(self, task: Task) -> ComplexityFactors:
        """Calculate complexity factors for the task."""
        description_lower = task.description.lower()
        
        # Description length factor (normalized)
        description_length = min(len(task.description) / 500.0, 1.0)
        
        # Success criteria count factor
        success_criteria_count = min(len(task.success_criteria) / 10.0, 1.0)
        
        # Expected outputs count factor
        expected_outputs_count = min(len(task.expected_outputs) / 5.0, 1.0)
        
        # Context complexity factor
        context_complexity = self._analyze_context_complexity(task.context)
        
        # Task type complexity factor
        task_type_complexity = self.task_type_weights.get(task.task_type, 0.5)
        
        # Dependency complexity factor
        dependency_complexity = self._analyze_dependency_complexity(task)
        
        # Technical complexity factor
        technical_complexity = self._analyze_technical_complexity(description_lower)
        
        return ComplexityFactors(
            description_length=description_length,
            success_criteria_count=success_criteria_count,
            expected_outputs_count=expected_outputs_count,
            context_complexity=context_complexity,
            task_type_complexity=task_type_complexity,
            dependency_complexity=dependency_complexity,
            technical_complexity=technical_complexity
        )

    def _analyze_context_complexity(self, context: Dict) -> float:
        """Analyze the complexity of task context."""
        if not context:
            return 0.0
        
        # Count context keys as a proxy for complexity
        key_count = len(context)
        
        # Check for complex context values
        complexity_score = 0.0
        
        for key, value in context.items():
            if isinstance(value, dict):
                complexity_score += 0.2
            elif isinstance(value, list):
                complexity_score += 0.1 * len(value)
            elif isinstance(value, str) and len(value) > 100:
                complexity_score += 0.1
        
        # Normalize
        return min((key_count * 0.1 + complexity_score) / 2.0, 1.0)

    def _analyze_dependency_complexity(self, task: Task) -> float:
        """Analyze dependency complexity."""
        # Check for parent task dependencies
        if task.parent_task_id:
            return 0.3
        
        # Check context for dependency indicators
        context_lower = str(task.context).lower()
        dependency_indicators = ["depends", "requires", "needs", "after", "before", "prerequisite"]
        
        dependency_count = sum(1 for indicator in dependency_indicators if indicator in context_lower)
        return min(dependency_count * 0.2, 1.0)

    def _analyze_technical_complexity(self, description: str) -> float:
        """Analyze technical complexity based on keywords."""
        complexity_score = 0.0
        
        for level, indicators in self.technical_indicators.items():
            count = sum(1 for indicator in indicators if indicator in description)
            if level == "low":
                complexity_score += count * 0.1
            elif level == "medium":
                complexity_score += count * 0.3
            elif level == "high":
                complexity_score += count * 0.6
            elif level == "very_high":
                complexity_score += count * 1.0
        
        return min(complexity_score, 1.0)

    def _calculate_complexity_score(self, factors: ComplexityFactors) -> float:
        """Calculate overall complexity score from factors."""
        # Weighted average of factors
        weights = {
            "description_length": 0.1,
            "success_criteria_count": 0.15,
            "expected_outputs_count": 0.1,
            "context_complexity": 0.15,
            "task_type_complexity": 0.2,
            "dependency_complexity": 0.15,
            "technical_complexity": 0.15
        }
        
        score = (
            factors.description_length * weights["description_length"] +
            factors.success_criteria_count * weights["success_criteria_count"] +
            factors.expected_outputs_count * weights["expected_outputs_count"] +
            factors.context_complexity * weights["context_complexity"] +
            factors.task_type_complexity * weights["task_type_complexity"] +
            factors.dependency_complexity * weights["dependency_complexity"] +
            factors.technical_complexity * weights["technical_complexity"]
        )
        
        return min(score, 1.0)

    def _determine_orchestration_level(self, complexity_score: float, task: Task) -> OrchestrationLevel:
        """Determine the appropriate orchestration level."""
        
        # Check for special cases that require full orchestration
        if self._requires_full_orchestration(task):
            return OrchestrationLevel.FULL_ORCHESTRATION
        
        # Check for direct execution candidates
        if complexity_score <= self.complexity_thresholds[OrchestrationLevel.DIRECT_EXECUTION]:
            return OrchestrationLevel.DIRECT_EXECUTION
        
        # Check for simple delegation candidates
        if complexity_score <= self.complexity_thresholds[OrchestrationLevel.SIMPLE_DELEGATION]:
            return OrchestrationLevel.SIMPLE_DELEGATION
        
        # Default to full orchestration
        return OrchestrationLevel.FULL_ORCHESTRATION

    def _requires_full_orchestration(self, task: Task) -> bool:
        """Check if task requires full orchestration regardless of complexity."""
        
        # High-risk task types
        if task.task_type in [TaskType.DEPLOYMENT, TaskType.INTEGRATION]:
            return True
        
        # Production-related tasks
        if "production" in task.description.lower():
            return True
        
        # Security-related tasks
        if "security" in task.description.lower():
            return True
        
        # Critical tasks
        if "critical" in task.description.lower():
            return True
        
        # Tasks with many dependencies
        if len(task.success_criteria) > 8:
            return True
        
        # Tasks with complex context
        if len(str(task.context)) > 1000:
            return True
        
        return False

    def _generate_recommendation(self, orchestration_level: OrchestrationLevel, task: Task) -> str:
        """Generate recommendation based on orchestration level."""
        
        if orchestration_level == OrchestrationLevel.DIRECT_EXECUTION:
            return f"Execute task '{task.id}' directly using template engine or simple agent"
        
        elif orchestration_level == OrchestrationLevel.SIMPLE_DELEGATION:
            return f"Delegate task '{task.id}' to appropriate agent with minimal orchestration"
        
        else:  # FULL_ORCHESTRATION
            return f"Use full recursive orchestration for task '{task.id}' due to complexity"

    def _estimate_overhead(self, orchestration_level: OrchestrationLevel) -> float:
        """Estimate orchestration overhead in seconds."""
        
        overhead_estimates = {
            OrchestrationLevel.DIRECT_EXECUTION: 1.0,    # Minimal overhead
            OrchestrationLevel.SIMPLE_DELEGATION: 5.0,   # Low overhead
            OrchestrationLevel.FULL_ORCHESTRATION: 30.0  # Full overhead
        }
        
        return overhead_estimates.get(orchestration_level, 30.0)

    def _calculate_confidence(self, factors: ComplexityFactors, task: Task) -> float:
        """Calculate confidence in the complexity analysis."""
        confidence = 0.7  # Base confidence
        
        # Increase confidence for clear task descriptions
        if len(task.description) > 50:
            confidence += 0.1
        
        # Increase confidence for detailed success criteria
        if len(task.success_criteria) > 2:
            confidence += 0.1
        
        # Decrease confidence for ambiguous descriptions
        ambiguous_terms = ["maybe", "possibly", "perhaps", "might", "could"]
        if any(term in task.description.lower() for term in ambiguous_terms):
            confidence -= 0.2
        
        # Decrease confidence for very short descriptions
        if len(task.description) < 20:
            confidence -= 0.1
        
        return max(0.0, min(1.0, confidence))

    def _generate_bypass_reasoning(self, orchestration_level: OrchestrationLevel, 
                                 complexity_score: float, task: Task) -> str:
        """Generate reasoning for bypassing full orchestration."""
        
        if orchestration_level == OrchestrationLevel.DIRECT_EXECUTION:
            return f"Task complexity score {complexity_score:.2f} is very low (≤0.2), suitable for direct execution"
        
        elif orchestration_level == OrchestrationLevel.SIMPLE_DELEGATION:
            return f"Task complexity score {complexity_score:.2f} is moderate (≤0.5), suitable for simple delegation"
        
        else:
            return f"Task complexity score {complexity_score:.2f} is high (>0.5), requires full orchestration"

    def _assess_risks(self, orchestration_level: OrchestrationLevel, task: Task) -> str:
        """Assess risks of bypassing full orchestration."""
        
        if orchestration_level == OrchestrationLevel.FULL_ORCHESTRATION:
            return "low"  # No bypass, so no risk
        
        # Assess risks based on task characteristics
        risk_score = 0
        
        # Task type risks
        if task.task_type in [TaskType.DEPLOYMENT, TaskType.INTEGRATION]:
            risk_score += 3
        elif task.task_type in [TaskType.PLANNING, TaskType.ANALYSIS]:
            risk_score += 2
        elif task.task_type in [TaskType.REVIEW, TaskType.TESTING]:
            risk_score += 1
        
        # Context risks
        if "production" in task.description.lower():
            risk_score += 2
        if "security" in task.description.lower():
            risk_score += 2
        if "critical" in task.description.lower():
            risk_score += 2
        
        # Complexity risks
        if len(task.success_criteria) > 5:
            risk_score += 1
        if len(task.expected_outputs) > 3:
            risk_score += 1
        
        # Determine risk level
        if risk_score >= 4:
            return "high"
        elif risk_score >= 2:
            return "medium"
        else:
            return "low"

    async def should_bypass_orchestration(self, task: Task) -> Tuple[bool, ComplexityAnalysis]:
        """
        Determine if task should bypass full orchestration.
        
        Args:
            task: The task to analyze
            
        Returns:
            Tuple of (should_bypass, analysis)
        """
        analysis = await self.analyze_complexity(task)
        
        should_bypass = analysis.orchestration_level != OrchestrationLevel.FULL_ORCHESTRATION
        
        return should_bypass, analysis

    async def get_optimization_recommendations(self, task: Task) -> List[str]:
        """Get optimization recommendations for the task."""
        analysis = await self.analyze_complexity(task)
        recommendations = []
        
        if analysis.orchestration_level == OrchestrationLevel.DIRECT_EXECUTION:
            recommendations.append("Consider using template engine for this simple task")
            recommendations.append("Execute directly without agent delegation")
        
        elif analysis.orchestration_level == OrchestrationLevel.SIMPLE_DELEGATION:
            recommendations.append("Use simple agent delegation instead of full orchestration")
            recommendations.append("Minimize overhead by skipping complex planning")
        
        else:
            recommendations.append("Full orchestration is appropriate for this complex task")
            recommendations.append("Consider breaking down into smaller subtasks if possible")
        
        # Add efficiency recommendations
        if analysis.complexity_score > 0.8:
            recommendations.append("Consider task decomposition to reduce complexity")
        
        if analysis.estimated_overhead_seconds > 60:
            recommendations.append("High orchestration overhead detected, consider optimization")
        
        return recommendations

    async def execute(self, task_input: str, **kwargs) -> str:
        """Execute the task complexity classifier."""
        # This method is not typically used directly
        # The analyze_complexity method is the main interface
        raise NotImplementedError("Use analyze_complexity() method instead of execute()") 