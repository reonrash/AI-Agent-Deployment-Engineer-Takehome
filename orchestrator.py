"""Orchestrator for managing the story generation state machine."""

from models import StoryState, AppConfig
from agents import drafter_agent, critic_agent, judge_agent, executor_agent

config = AppConfig()


class StoryOrchestrator:
    """Manages the story generation workflow and agent coordination."""
    
    def __init__(self, state: StoryState):
        """
        Initialize the orchestrator with a story state.
        
        Args:
            state: Initial story state
        """
        self.state = state
        self.max_iterations = config.max_iterations
    
    def should_continue(self) -> bool:
        """
        Check if the orchestrator should continue processing.
        
        Returns:
            True if should continue, False if max iterations reached or approved
        """
        if self.state.status == "approved":
            return False
        if self.state.status == "rejected":
            return False
        if self.state.iteration_count >= self.max_iterations:
            return False
        return True
    
    def route_to_agent(self) -> str:
        """
        Determine which agent should run next based on current state.
        
        Returns:
            Agent name: "drafter", "critic", "judge", or "executor"
        """
        # No draft yet -> drafter
        if self.state.draft == "":
            return "drafter"
        # Has draft but no critique yet -> critic  
        elif self.state.critique is None:
            return "critic"
        # Has critique but hasn't been judged yet -> judge
        elif self.state.judge_response is None:
            return "judge"
        # Judge said needs revision -> drafter (critique will be reset)
        elif self.state.status == "drafting":
            return "drafter"
        # Approved -> executor
        elif self.state.status == "approved":
            return "executor"
        else:
            return "drafter"
    
    def run_drafter(self) -> None:
        """Run the drafter agent to generate or revise the story."""
        previous_draft = self.state.draft if self.state.iteration_count > 0 else None
        
        # Use full feedback (Critic + Judge) if available, otherwise just Critic
        if self.state.iteration_count > 0 and (self.state.critique or self.state.judge_response):
            critique = self.state.get_full_feedback()
        else:
            critique = None
        
        draft = drafter_agent(
            prompt=self.state.user_prompt,
            age_range=self.state.age_range,
            paragraph_count=self.state.paragraph_count,
            previous_draft=previous_draft,
            critique=critique,
        )
        
        self.state.draft = draft
        # Reset critique and judge_response for new draft
        self.state.critique = None
        self.state.judge_response = None
        self.state.increment_iteration()
    
    def run_critic(self) -> None:
        """Run the critic agent to analyze the draft."""
        critique = critic_agent(
            draft=self.state.draft,
            age_range=self.state.age_range,
        )
        
        self.state.critique = critique
    
    def run_judge(self) -> None:
        """Run the judge agent to make approval decision."""
        critique_text = self.state.get_critique_text() if self.state.critique else ""
        judgment = judge_agent(
            draft=self.state.draft,
            critique=critique_text,
            expected_paragraphs=self.state.paragraph_count,
        )
        
        self.state.judge_response = judgment
        
        if judgment.approved:
            self.state.status = "approved"
        else:
            # Need to revise - set status to drafting so it loops back
            self.state.status = "drafting"
    
    def run_executor(self) -> str:
        """
        Run the executor agent to format the final story.
        
        Returns:
            Formatted story ready for display
        """
        return executor_agent(draft=self.state.draft)
    
    def run(self) -> str:
        """
        Execute the main orchestration loop.
        
        Returns:
            Final formatted story
            
        Raises:
            RuntimeError: If max iterations reached without approval
        """
        while self.should_continue():
            agent = self.route_to_agent()
            
            if agent == "drafter":
                self.run_drafter()
            elif agent == "critic":
                self.run_critic()
            elif agent == "judge":
                self.run_judge()
            elif agent == "executor":
                # This shouldn't happen in the loop, but handle it
                break
        
        # Check final status
        if self.state.status == "approved":
            return self.run_executor()
        elif self.state.iteration_count >= self.max_iterations:
            # Return the best draft we have, even if not approved
            return self.state.draft
        else:
            raise RuntimeError(
                f"Story generation failed. Status: {self.state.status}, "
                f"Iterations: {self.state.iteration_count}"
            )

