"""Agent functions for story generation pipeline."""

from models import JudgeResponse, CriticRubric
from llm_client import call_openai, call_openai_structured
from prompts import (
    DRAFTER_PROMPT,
    CRITIC_PROMPT,
    JUDGE_PROMPT,
    EXECUTOR_PROMPT
)
from utils import count_paragraphs


def drafter_agent(
    prompt: str,
    age_range: str,
    paragraph_count: int = 5,
    previous_draft: str | None = None,
    critique: str | None = None,
) -> str:
    """
    Generate or revise a story draft.
    
    Args:
        prompt: User's story request
        age_range: Target age range (e.g., "5-10")
        paragraph_count: Number of paragraphs (1-20)
        previous_draft: Previous draft if revising (None for initial draft)
        critique: Critic's feedback if revising (None for initial draft)
        
    Returns:
        Generated or revised story draft
    """
    # Adjust max tokens based on paragraph count
    # (roughly 100-150 tokens per paragraph)
    max_tokens = min(4000, max(500, paragraph_count * 200))
    
    # Build structure variety instruction
    structure_hint = ""
    if paragraph_count <= 3:
        structure_hint = (
            "For this SHORT story, consider starting with action or "
            "dialogue instead of a typical introduction."
        )
    elif paragraph_count >= 10:
        structure_hint = (
            "For this LONGER story, you can develop characters more "
            "deeply and include subplots."
        )
    
    if previous_draft and critique:
        # Re-drafting based on feedback
        user_prompt = f"""Original request: {prompt}

Previous draft:
{previous_draft}

Critic's feedback:
{critique}

⚠️ STRICT REQUIREMENT: Write EXACTLY {paragraph_count} paragraphs. Count them carefully!
Each paragraph must be separated by a blank line. No more, no less than {paragraph_count} paragraphs.

Please revise the story addressing all feedback while maintaining exactly {paragraph_count} paragraphs."""
    else:
        # Initial draft - pick a random structure approach
        user_prompt = f"""Write a bedtime story for children ages {age_range}.

Story request: {prompt}

⚠️ STRICT REQUIREMENTS:
1. Write EXACTLY {paragraph_count} paragraph{'s' if paragraph_count > 1 else ''} - COUNT THEM!
2. Each paragraph = 3-5 sentences, separated by blank lines
3. DO NOT use the typical "Once upon a time" or "Introduction → Conflict → Resolution" format
4. Instead, try one of these creative openings:
   - Start IN THE MIDDLE of an interesting moment
   - Open with dialogue between characters
   - Begin with a question or mystery
   - Start with the problem/challenge first
   
{structure_hint}

Remember: EXACTLY {paragraph_count} paragraphs total. Verify your count before finishing!"""
    
    return call_openai(
        prompt=user_prompt,
        system_prompt=DRAFTER_PROMPT,
        temperature=0.9,  # Higher creativity for varied structures
        max_tokens=max_tokens,
    )


def critic_agent(draft: str, age_range: str) -> CriticRubric:
    """
    Analyze a story draft and provide standardized rubric feedback.
    
    Args:
        draft: Story draft to analyze
        age_range: Target age range for appropriateness check
        
    Returns:
        CriticRubric with standardized scores and feedback
    """
    user_prompt = f"""Analyze this story draft for children ages {age_range}:

{draft}

Evaluate each category with a score (1-5) and feedback:
- Vocabulary: Age-appropriate words and sentence complexity
- Safety: No violence, scary themes, or inappropriate content  
- Tone: Calming and suitable for bedtime reading
- Story Quality: Clear narrative arc, engaging, well-structured

Scoring: 1=Poor, 2=Below Average, 3=Average, 4=Good, 5=Excellent
Set needs_revision to true if ANY score is 3 or below."""
    
    return call_openai_structured(
        prompt=user_prompt,
        system_prompt=CRITIC_PROMPT,
        response_model=CriticRubric,
        temperature=0.5,
    )


def judge_agent(
    draft: str,
    critique: str,
    expected_paragraphs: int = 5
) -> JudgeResponse:
    """
    Make final approval decision based on draft and critique.
    
    Args:
        draft: Story draft
        critique: Critic's feedback
        expected_paragraphs: Number of paragraphs requested by user
        
    Returns:
        JudgeResponse with approval decision and reasoning
    """
    # Count paragraphs ourselves - don't rely on LLM
    actual_paragraphs = count_paragraphs(draft)
    paragraphs_match = actual_paragraphs == expected_paragraphs
    
    # If paragraph count doesn't match, story MUST be rejected
    must_reject = not paragraphs_match
    
    user_prompt = f"""Story draft:
{draft}

Critic's feedback:
{critique}

PARAGRAPH COUNT INFO (pre-calculated, use these exact values):
- paragraph_count_actual: {actual_paragraphs}
- paragraph_count_match: {str(paragraphs_match).lower()}
- Requested: {expected_paragraphs}, Actual: {actual_paragraphs}
{"- CRITICAL: Paragraph count DOES NOT MATCH. Story MUST be rejected (approved=false)." if must_reject else ""}

Make your final decision on whether this story is ready for children ages 5-10.

EVALUATION CRITERIA:

1. Paragraph Count (pre-calculated):
   - paragraph_count_actual: USE {actual_paragraphs}
   - paragraph_count_match: USE {str(paragraphs_match).lower()}
   {"- Story MUST BE REJECTED because paragraph count doesn't match!" if must_reject else ""}

2. Sentence Variety (1-5):
   - Does the story use varied sentence lengths? (mix of short and long)
   - Are there different sentence structures? (not all starting the same way)
   - sentence_variety_score: 1=Monotonous, 5=Excellent variety

3. Paragraph Balance (1-5):
   - Are paragraphs roughly similar in length?
   - No single paragraph too long or too short?
   - paragraph_balance_score: 1=Very unbalanced, 5=Well balanced

4. Overall Assessment:
   - approved: {"false (paragraph count mismatch)" if must_reject else "true if score 4-5 AND paragraphs match, false otherwise"}
   - overall_score: 1=Poor, 2=Below Average, 3=Borderline, 4=Good, 5=Excellent
   - key_strengths: List 2-5 positive aspects
   - areas_for_improvement: List issues to fix"""
    
    response = call_openai_structured(
        prompt=user_prompt,
        system_prompt=JUDGE_PROMPT,
        response_model=JudgeResponse,
        temperature=0.3,
    )
    
    # Override the LLM's paragraph count with our accurate count
    response.paragraph_count_actual = actual_paragraphs
    response.paragraph_count_match = paragraphs_match
    
    # Force rejection if paragraph count doesn't match
    if not paragraphs_match:
        response.approved = False
        if "paragraph" not in response.decision_reasoning.lower():
            response.decision_reasoning = (
                f"Story has {actual_paragraphs} paragraphs but "
                f"{expected_paragraphs} were requested. "
                + response.decision_reasoning
            )
    
    return response


def executor_agent(draft: str) -> str:
    """
    Format the final approved story for display.
    
    Args:
        draft: Approved story draft
        
    Returns:
        Formatted story ready for display
    """
    user_prompt = f"""Format this approved story for beautiful display:

{draft}

Return the formatted story."""
    
    return call_openai(
        prompt=user_prompt,
        system_prompt=EXECUTOR_PROMPT,
        temperature=0.3,  # Low temperature for consistent formatting
        max_tokens=2500,
    )

