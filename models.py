"""Pydantic models for story state management and configuration."""

from typing import Literal
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


class CriticRubric(BaseModel):
    """Standardized rubric for Critic agent evaluation."""
    
    vocabulary_score: int = Field(ge=1, le=5, description="Vocabulary appropriateness (1-5)")
    vocabulary_feedback: str = Field(description="Feedback on vocabulary")
    
    safety_score: int = Field(ge=1, le=5, description="Safety appropriateness (1-5)")
    safety_feedback: str = Field(description="Feedback on safety concerns")
    
    tone_score: int = Field(ge=1, le=5, description="Tone appropriateness for bedtime (1-5)")
    tone_feedback: str = Field(description="Feedback on tone")
    
    story_quality_score: int = Field(ge=1, le=5, description="Overall story quality (1-5)")
    story_quality_feedback: str = Field(description="Feedback on story structure and quality")
    
    overall_feedback: str = Field(description="Overall summary and recommendations")
    needs_revision: bool = Field(description="Whether the story needs revision")


class JudgeResponse(BaseModel):
    """Structured response model for the Judge agent."""
    
    approved: bool = Field(description="Whether the story is approved")
    overall_score: int = Field(ge=1, le=5, description="Overall quality score (1-5)")
    paragraph_count_actual: int = Field(ge=1, description="Actual number of paragraphs in the story")
    paragraph_count_match: bool = Field(description="Whether actual paragraphs match requested amount")
    sentence_variety_score: int = Field(ge=1, le=5, description="Score for sentence structure variation (1-5)")
    sentence_variety_feedback: str = Field(description="Feedback on sentence length and structure variety")
    paragraph_balance_score: int = Field(ge=1, le=5, description="Score for paragraph length balance (1-5)")
    paragraph_balance_feedback: str = Field(description="Feedback on paragraph length consistency")
    decision_reasoning: str = Field(description="Detailed reasoning for the approval decision")
    key_strengths: list[str] = Field(description="List of key strengths")
    areas_for_improvement: list[str] = Field(description="List of areas that need improvement (if any)")


class StoryState(BaseModel):
    """State model representing the current story generation process."""
    
    draft: str = Field(default="", description="Current story draft")
    critique: CriticRubric | None = Field(default=None, description="Critic's rubric evaluation")
    judge_response: JudgeResponse | None = Field(default=None, description="Judge's final decision")
    status: Literal["drafting", "critiquing", "judging", "approved", "rejected"] = Field(
        default="drafting",
        description="Current status of the story generation process"
    )
    iteration_count: int = Field(
        default=0,
        ge=0,
        description="Number of revision attempts made"
    )
    user_prompt: str = Field(description="Original user story request")
    age_range: str = Field(default="5-10", description="Target age range for the story")
    paragraph_count: int = Field(default=5, ge=1, le=20, description="Number of paragraphs (1-20)")
    
    def increment_iteration(self) -> None:
        """Increment the iteration count."""
        self.iteration_count += 1
    
    def update_draft(self, new_draft: str) -> None:
        """Update the draft and set status to drafting."""
        self.draft = new_draft
        self.status = "drafting"
    
    def update_critique(self, critique: CriticRubric) -> None:
        """Update the critique and set status to critiquing."""
        self.critique = critique
        self.status = "critiquing"
    
    def update_judge_response(self, response: JudgeResponse) -> None:
        """Update the judge response."""
        self.judge_response = response
    
    def set_status(self, status: Literal["drafting", "critiquing", "judging", "approved", "rejected"]) -> None:
        """Set the status of the story state."""
        self.status = status
    
    def get_critique_text(self) -> str:
        """Get critique as text for passing to drafter on revision."""
        if self.critique is None:
            return ""
        return self.critique.overall_feedback
    
    def get_full_feedback(self) -> str:
        """Get combined feedback from both Critic and Judge for revision."""
        feedback_parts = []
        
        # Critic feedback
        if self.critique:
            feedback_parts.append("=== CRITIC FEEDBACK ===")
            feedback_parts.append(f"Vocabulary ({self.critique.vocabulary_score}/5): {self.critique.vocabulary_feedback}")
            feedback_parts.append(f"Safety ({self.critique.safety_score}/5): {self.critique.safety_feedback}")
            feedback_parts.append(f"Tone ({self.critique.tone_score}/5): {self.critique.tone_feedback}")
            feedback_parts.append(f"Story Quality ({self.critique.story_quality_score}/5): {self.critique.story_quality_feedback}")
            feedback_parts.append(f"Overall: {self.critique.overall_feedback}")
        
        # Judge feedback
        if self.judge_response:
            feedback_parts.append("\n=== JUDGE FEEDBACK ===")
            feedback_parts.append(f"Decision: {'APPROVED' if self.judge_response.approved else 'REJECTED'}")
            feedback_parts.append(f"Overall Score: {self.judge_response.overall_score}/5")
            feedback_parts.append(f"Paragraph Count: {self.judge_response.paragraph_count_actual} (expected: {self.paragraph_count})")
            if not self.judge_response.paragraph_count_match:
                feedback_parts.append(f"*** CRITICAL: Paragraph count MUST be exactly {self.paragraph_count} ***")
            feedback_parts.append(f"Sentence Variety ({self.judge_response.sentence_variety_score}/5): {self.judge_response.sentence_variety_feedback}")
            feedback_parts.append(f"Paragraph Balance ({self.judge_response.paragraph_balance_score}/5): {self.judge_response.paragraph_balance_feedback}")
            feedback_parts.append(f"Reasoning: {self.judge_response.decision_reasoning}")
            if self.judge_response.areas_for_improvement:
                feedback_parts.append("Areas to fix:")
                for area in self.judge_response.areas_for_improvement:
                    feedback_parts.append(f"  - {area}")
        
        return "\n".join(feedback_parts)


class AppConfig(BaseSettings):
    """Application configuration loaded from environment variables."""
    
    openai_api_key: str = Field(description="OpenAI API key")
    max_iterations: int = Field(default=6, ge=1, description="Maximum number of revision attempts")
    model: str = Field(default="gpt-3.5-turbo", description="OpenAI model name")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

