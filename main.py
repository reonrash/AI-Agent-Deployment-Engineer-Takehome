"""CLI entry point for the Hippocratic Story Architect."""

import sys
import os
from pathlib import Path

from rich.console import Console
from rich.prompt import Prompt, Confirm
from rich.panel import Panel
from rich.markdown import Markdown
from rich.table import Table

from models import StoryState, CriticRubric, JudgeResponse
from orchestrator import StoryOrchestrator

console = Console()

# ASCII Art Banner
BANNER = """
[bold green]
  ██████╗████████╗ ██████╗ ██████╗ ██╗   ██╗
 ██╔════╝╚══██╔══╝██╔═══██╗██╔══██╗╚██╗ ██╔╝
 ╚█████╗    ██║   ██║   ██║██████╔╝ ╚████╔╝ 
  ╚═══██╗   ██║   ██║   ██║██╔══██╗  ╚██╔╝  
 ██████╔╝   ██║   ╚██████╔╝██║  ██║   ██║   
 ╚═════╝    ╚═╝    ╚═════╝ ╚═╝  ╚═╝   ╚═╝   
[/bold green][bold blue]
    █████╗ ██████╗  ██████╗██╗  ██╗██╗████████╗███████╗ ██████╗████████╗
   ██╔══██╗██╔══██╗██╔════╝██║  ██║██║╚══██╔══╝██╔════╝██╔════╝╚══██╔══╝
   ███████║██████╔╝██║     ███████║██║   ██║   █████╗  ██║        ██║   
   ██╔══██║██╔══██╗██║     ██╔══██║██║   ██║   ██╔══╝  ██║        ██║   
   ██║  ██║██║  ██║╚██████╗██║  ██║██║   ██║   ███████╗╚██████╗   ██║   
   ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝╚═╝   ╚═╝   ╚══════╝ ╚═════╝   ╚═╝   
[/bold blue]
"""


def _save_story_to_file(story: str) -> str:
    """
    Save the story to a text file in the generated_stories folder.

    Args:
        story: The story content to save

    Returns:
        The absolute path to the saved file
    """
    # Create generated_stories folder if it doesn't exist
    output_dir = Path("generated_stories")
    output_dir.mkdir(exist_ok=True)

    # Save to story.txt (overwrite if exists)
    output_file = output_dir / "story.txt"
    output_file.write_text(story, encoding="utf-8")

    return str(output_file.absolute())


def _score_bar(score: int, max_score: int = 5, width: int = 10) -> str:
    """Create a visual progress bar for scores."""
    filled = int((score / max_score) * width)
    empty = width - filled
    
    # Color based on score
    if score >= 4:
        color = "green"
    elif score >= 3:
        color = "yellow"
    else:
        color = "red"
    
    bar = f"[{color}]{'█' * filled}[/{color}][dim]{'░' * empty}[/dim]"
    return f"{bar} {score}/{max_score}"


def _display_welcome():
    """Display the welcome banner."""
    console.print(BANNER)
    console.print("[dim]✨ AI-powered bedtime story generator for children ages 5-10[/dim]")
    console.print("[dim]━" * 60 + "[/dim]\n")


def _display_critic_rubric(rubric: CriticRubric) -> None:
    """Display the Critic's standardized rubric evaluation."""
    from rich.box import ROUNDED
    
    table = Table(
        title="CRITIC EVALUATION RUBRIC",
        show_header=True,
        header_style="magenta bold",
        padding=(1, 1),
        box=ROUNDED,
        title_style="bold magenta",
    )
    table.add_column("Category", style="cyan bold", width=16)
    table.add_column("Score", width=18)
    table.add_column("Feedback", style="dim")
    
    table.add_row(
        "Vocabulary",
        _score_bar(rubric.vocabulary_score),
        rubric.vocabulary_feedback,
        end_section=True
    )
    table.add_row(
        "Safety",
        _score_bar(rubric.safety_score),
        rubric.safety_feedback,
        end_section=True
    )
    table.add_row(
        "Tone",
        _score_bar(rubric.tone_score),
        rubric.tone_feedback,
        end_section=True
    )
    table.add_row(
        "Story Quality",
        _score_bar(rubric.story_quality_score),
        rubric.story_quality_feedback
    )
    
    console.print(table)
    console.print(
        f"\n[bold cyan]Overall:[/bold cyan] {rubric.overall_feedback}"
    )

    # Decision explanation
    avg_score = (
        rubric.vocabulary_score
        + rubric.safety_score
        + rubric.tone_score
        + rubric.story_quality_score
    ) / 4
    if rubric.needs_revision:
        console.print("[yellow bold]>> NEEDS REVISION[/yellow bold]")
        console.print(
            f"[dim]Decision: Any score of 3 or below requires revision. "
            f"Average score: {avg_score:.1f}/5[/dim]\n"
        )
    else:
        console.print("[green bold]>> READY FOR REVIEW[/green bold]")
        console.print(
            f"[dim]Decision: All scores are 4 or above. "
            f"Average score: {avg_score:.1f}/5[/dim]\n"
        )


def _display_judge_rubric(
    response: JudgeResponse,
    expected_paragraphs: int = 5
) -> None:
    """Display the Judge's standardized evaluation."""
    from rich.box import ROUNDED
    
    table = Table(
        title="JUDGE FINAL EVALUATION",
        show_header=True,
        header_style="green bold",
        padding=(1, 1),
        box=ROUNDED,
        title_style="bold green",
    )
    table.add_column("Metric", style="cyan bold", width=22)
    table.add_column("Details")
    
    # Decision row
    if response.approved:
        decision = (
            "[green bold][APPROVED][/green bold] "
            "Story is ready for children"
        )
    else:
        decision = (
            "[yellow bold][NEEDS REVISION][/yellow bold] "
            "Story requires changes"
        )
    table.add_row("Decision", decision, end_section=True)
    
    # Score row
    table.add_row(
        "Overall Score",
        _score_bar(response.overall_score, width=15),
        end_section=True
    )
    
    # Paragraph count row
    if response.paragraph_count_match:
        actual = response.paragraph_count_actual
        bars = '█' * min(actual, 15)
        para_bar = (
            f"[green]{bars}[/green] {actual}/{expected_paragraphs} "
            "[green][OK][/green]"
        )
    else:
        actual = response.paragraph_count_actual
        bars = '█' * min(actual, 15)
        para_bar = (
            f"[red]{bars}[/red] {actual}/{expected_paragraphs} "
            "[red][FAIL - MUST FIX][/red]"
        )
    table.add_row("Paragraph Count", para_bar, end_section=True)
    
    # Sentence variety row
    variety_text = (
        f"{_score_bar(response.sentence_variety_score, width=10)} "
        f"{response.sentence_variety_feedback}"
    )
    table.add_row("Sentence Variety", variety_text, end_section=True)

    # Paragraph balance row
    balance_text = (
        f"{_score_bar(response.paragraph_balance_score, width=10)} "
        f"{response.paragraph_balance_feedback}"
    )
    table.add_row("Paragraph Balance", balance_text, end_section=True)
    
    # Strengths row
    if response.key_strengths:
        strengths = "\n".join(f"  + {s}" for s in response.key_strengths)
        table.add_row("Key Strengths", strengths, end_section=True)
    
    # Areas for improvement row
    if response.areas_for_improvement:
        improvements = "\n".join(
            f"  - {a}" for a in response.areas_for_improvement
        )
        table.add_row("Areas to Improve", improvements, end_section=True)
    
    # Reasoning row
    table.add_row("Reasoning", f"[dim]{response.decision_reasoning}[/dim]")
    
    console.print(table)
    
    # Decision explanation
    if response.approved:
        console.print(
            "[dim]Decision: Paragraph count matches AND overall score is "
            "4+. Story approved.[/dim]\n"
        )
    else:
        if not response.paragraph_count_match:
            console.print(
                f"[dim]Decision: Paragraph count mismatch "
                f"({response.paragraph_count_actual} vs "
                f"{expected_paragraphs} requested). Story must be revised "
                "to match.[/dim]\n"
            )
        else:
            console.print(
                "[dim]Decision: Overall score below 4, or other quality "
                "issues. Story needs revision.[/dim]\n"
            )


def _show_agent_start(agent: str, path: list) -> None:
    """Show agent starting status."""
    path_str = " → ".join(path)
    console.print(f"\n[cyan bold]{path_str}[/cyan bold]")
    console.print(f"[yellow]→[/yellow] [bold]{agent}[/bold] ", end="")


def _run_drafter_step(
    orchestrator: StoryOrchestrator,
    state: StoryState,
    agent_path: list
) -> None:
    """Execute drafter agent and display results."""
    _show_agent_start("Drafter", agent_path)
    with console.status(
        "[dim]Creating a marvelous story...[/dim]",
        spinner="dots"
    ):
        orchestrator.run_drafter()

    preview_text = state.draft[:80].replace("\n", " ")
    preview = f"{preview_text}..." if len(state.draft) > 80 else state.draft
    console.print("[green]✓ Complete![/green]")
    console.print(f"[dim]   Preview: {preview}[/dim]\n")


def _run_critic_step(
    orchestrator: StoryOrchestrator,
    state: StoryState,
    agent_path: list
) -> None:
    """Execute critic agent and display results."""
    _show_agent_start("Critic", agent_path)
    with console.status(
        "[dim]Reviewing story for safety and quality...[/dim]",
        spinner="dots"
    ):
        orchestrator.run_critic()

    console.print("[green]✓ Complete![/green]\n")
    if state.critique:
        _display_critic_rubric(state.critique)


def _run_judge_step(
    orchestrator: StoryOrchestrator,
    state: StoryState,
    agent_path: list,
    paragraph_count: int
) -> None:
    """Execute judge agent and display results."""
    _show_agent_start("Judge", agent_path)
    with console.status(
        "[dim]Making final approval decision...[/dim]",
        spinner="dots"
    ):
        orchestrator.run_judge()

    if state.status == "approved":
        console.print("[green bold]✓ PASS[/green bold] - Story approved!\n")
    else:
        console.print(
            "[yellow bold]✗ FAIL[/yellow bold] - Story needs revision\n"
        )

    if state.judge_response:
        _display_judge_rubric(state.judge_response, paragraph_count)


def _run_generation_loop(
    orchestrator: StoryOrchestrator,
    state: StoryState,
    paragraph_count: int
) -> list:
    """
    Run the main agent orchestration loop.

    Returns:
        agent_path: List of agents executed in the final iteration
    """
    agent_path = []
    previous_iteration = 0

    while orchestrator.should_continue():
        agent = orchestrator.route_to_agent()
        agent_name = agent.title()

        # Reset path on new iteration
        if state.iteration_count != previous_iteration:
            agent_path = []
            console.print(
                f"\n[bold blue]═══ Iteration {state.iteration_count + 1}/"
                f"{orchestrator.max_iterations} ═══[/bold blue]\n"
            )

        # Add to path
        if agent_name not in agent_path:
            agent_path.append(agent_name)

        # Execute agent based on type
        if agent == "drafter":
            _run_drafter_step(orchestrator, state, agent_path)
        elif agent == "critic":
            _run_critic_step(orchestrator, state, agent_path)
        elif agent == "judge":
            _run_judge_step(orchestrator, state, agent_path, paragraph_count)

        previous_iteration = state.iteration_count

    return agent_path


def _get_final_story(
    orchestrator: StoryOrchestrator,
    state: StoryState,
    agent_path: list
) -> str:
    """Get the final formatted story."""
    console.print("─" * 60)

    if state.status == "approved":
        # Add Executor to path
        agent_path.append("Executor")
        _show_agent_start("Executor", agent_path)
        with console.status(
            "[dim]Formatting the final story...[/dim]",
            spinner="dots"
        ):
            final_story = orchestrator.run_executor()
        console.print("[green]✓ Complete![/green]\n")
        return final_story
    elif state.iteration_count >= orchestrator.max_iterations:
        console.print(
            "\n[yellow]⚠ Max iterations reached. "
            "Showing best draft.[/yellow]\n"
        )
        return state.draft
    else:
        raise RuntimeError(f"Unexpected state: {state.status}")


def _display_final_story(
    final_story: str,
    age_range: str,
    paragraph_count: int,
    iteration_count: int
) -> None:
    """Display the final story in a formatted panel."""
    console.print("─" * 60)
    story_panel = Panel(
        Markdown(final_story),
        title="[bold green]📖 Your Bedtime Story[/bold green]",
        border_style="green",
        padding=(1, 2),
    )
    console.print(story_panel)

    # Show metadata
    console.print(
        f"\n[dim]Iterations: {iteration_count} | "
        f"Age Range: {age_range} | "
        f"Paragraphs: {paragraph_count}[/dim]"
    )


def _handle_user_feedback(
    prompt: str,
    final_story: str,
    age_range: str,
    paragraph_count: int
) -> None:
    """Handle user feedback and revision requests."""
    console.print()
    if Confirm.ask("Does this story look good?", default=True):
        console.print("[green]✨ Great! Enjoy your story![/green]")
        return

    user_feedback = Prompt.ask("What would you like to change?")

    # Ask whether to revise existing story or start fresh
    console.print("\n[bold]How should I apply your feedback?[/bold]")
    console.print(
        "  [cyan]1[/cyan] - Revise the current story "
        "(keep characters/plot)"
    )
    console.print("  [cyan]2[/cyan] - Start fresh with new story")
    revision_choice = Prompt.ask("[cyan]>[/cyan] Choice", default="1")

    if revision_choice == "2":
        # Start completely fresh
        console.print(
            "\n[yellow]Starting fresh with your feedback...[/yellow]\n"
        )
        revised_prompt = f"{prompt}\n\nAdditional requirements: {user_feedback}"
        generate_story(
            prompt=revised_prompt,
            age_range=age_range,
            paragraph_count=paragraph_count
        )
    else:
        # Revise existing story
        console.print(
            "\n[yellow]Revising the story with your feedback...[/yellow]\n"
        )
        revised_prompt = f"""Original request: {prompt}

Here is the current story that needs revision:
---
{final_story}
---

Please revise THIS story (keep the same characters, setting, and basic plot) \
with the following changes:
{user_feedback}

Make the requested changes while preserving the story's core elements."""
        generate_story(
            prompt=revised_prompt,
            age_range=age_range,
            paragraph_count=paragraph_count
        )


def generate_story(
    prompt: str,
    age_range: str = "5-10",
    paragraph_count: int = 5
):
    """Generate a bedtime story based on your prompt."""
    console.print(
        f"\n[bold blue]🌙 Generating story for ages {age_range}..."
        "[/bold blue]"
    )
    console.print(f"[dim]Prompt: {prompt}[/dim]")
    pluralized = "paragraph" if paragraph_count == 1 else "paragraphs"
    console.print(f"[dim]Length: {paragraph_count} {pluralized}[/dim]\n")
    console.print("─" * 60)

    # Initialize story state
    state = StoryState(
        user_prompt=prompt,
        age_range=age_range,
        paragraph_count=paragraph_count,
    )

    orchestrator = StoryOrchestrator(state)

    try:
        # Run the main generation loop
        agent_path = _run_generation_loop(orchestrator, state, paragraph_count)

        # Get final formatted story
        final_story = _get_final_story(orchestrator, state, agent_path)

        # Display the story
        _display_final_story(
            final_story,
            age_range,
            paragraph_count,
            state.iteration_count
        )

        # Save story to file if approved
        if state.status == "approved":
            file_path = _save_story_to_file(final_story)
            console.print(
                f"\n[green]✓ Story saved to:[/green] [cyan]{file_path}[/cyan]"
            )

        # User feedback loop (only in interactive mode)
        if sys.stdin.isatty():
            _handle_user_feedback(
                prompt,
                final_story,
                age_range,
                paragraph_count
            )
        else:
            console.print("\n[green]✨ Enjoy your story![/green]")

    except KeyboardInterrupt:
        console.print("\n[yellow]Generation cancelled by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        import traceback
        console.print(f"\n[red]Error: {e}[/red]")
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
        sys.exit(1)


if __name__ == "__main__":
    # Display welcome banner
    _display_welcome()
    
    # Story prompt
    console.print("[bold]📖 What kind of story would you like to hear?[/bold]")
    prompt = Prompt.ask("[cyan]>[/cyan]")
    
    # Ask for story length with visual guide
    console.print("\n[bold]📏 How long should the story be?[/bold]")
    console.print("[dim]   Short (1-3) │ Medium (4-7) │ Long (8-12) │ Epic (13-20)[/dim]")
    length_input = Prompt.ask("[cyan]>[/cyan] Paragraphs", default="5")
    
    # Parse and validate paragraph count
    try:
        paragraph_count = int(length_input)
        if paragraph_count < 1:
            console.print("[yellow]⚠️  Minimum is 1 paragraph. Using 1.[/yellow]")
            paragraph_count = 1
        elif paragraph_count > 20:
            console.print("[yellow]⚠️  Maximum is 20 paragraphs. Using 20.[/yellow]")
            paragraph_count = 20
    except ValueError:
        console.print("[yellow]⚠️  Invalid number. Using default of 5 paragraphs.[/yellow]")
        paragraph_count = 5
    
    # Generate the story (age range fixed at 5-10)
    generate_story(prompt=prompt, age_range="5-10", paragraph_count=paragraph_count)
