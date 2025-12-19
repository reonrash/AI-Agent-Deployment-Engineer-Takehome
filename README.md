# Hippocratic Story Architect

A CLI application that generates age-appropriate bedtime stories for children ages 5-10 using a multi-agent AI system with iterative refinement.

## Features

- **Multi-Agent Architecture**: Specialized AI agents (Drafter, Critic, Judge, Executor) collaborate to generate high-quality stories
- **Iterative Refinement**: Automatic revision based on safety and quality feedback (up to 3 iterations)
- **Safety-First Design**: Strict enforcement of bedtime story standards (no violence, scary themes, or inappropriate content)
- **Rich Terminal UI**: Real-time progress updates and formatted story display
- **User Feedback Loop**: Request revisions after story generation
- **Structured Outputs**: Pydantic models and OpenAI's structured outputs for reliable decision-making
- **Story Persistence**: Generated stories are automatically saved to `generated_stories/story.txt`

## Architecture

The system uses a three-tier architecture:

1. **CLI Layer** (Typer + Rich): User interface with real-time updates
2. **Orchestrator Layer** (State Machine): Manages agent workflow and iteration control
3. **Agent Layer** (OpenAI gpt-3.5-turbo): Specialized agents for story generation and quality control

### Information Flow

See `block_diagram.png` for a visual representation of the system flow:
- User provides input via CLI
- Story Generator Service routes to Orchestrator
- Orchestrator coordinates agents: Drafter → Critic → Judge → Formatter
- Judge can deny and loop back to Drafter for revision
- User receives formatted story and can provide feedback for further iteration

For detailed architecture documentation, see `system_diagram.md`.

## Installation

### Prerequisites

- Python 3.8 or higher
- OpenAI API key

### Setup

1. Clone or download this repository

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up your OpenAI API key:
   - Copy `.env.example` to `.env` (or create a new `.env` file)
   - Add your OpenAI API key:
   ```
   OPENAI_API_KEY=your_api_key_here
   ```

## Usage

Run the CLI application:

```bash
python main.py
```

The application will:
1. Prompt you for a story idea
2. Display real-time progress through the agent pipeline: Drafter → Critic → Judge → Executor
3. Show evaluation metrics and feedback
4. Display the final formatted story
5. Save the story to `generated_stories/story.txt`
6. Ask if you want to request revisions

### Agent Responsibilities

- **Drafter**: Creates the initial story draft based on user prompt
- **Critic**: Evaluates using a standardized rubric (Vocabulary, Safety, Tone, Story Quality)
- **Judge**: Makes PASS/FAIL decision with detailed evaluation
- **Executor**: Formats the approved story for display

## How It Works

1. User provides a story prompt via CLI
2. **Drafter Agent** creates an initial story draft
3. **Critic Agent** analyzes the draft against safety and quality criteria:
   - Age-appropriate vocabulary
   - Safety (no violence, scary themes, inappropriate content)
   - Bedtime-appropriate tone
   - Story quality and narrative structure
4. **Judge Agent** makes a PASS/FAIL decision:
   - **PASS**: Story proceeds to Executor for formatting
   - **FAIL**: Story returns to Drafter with detailed feedback for revision
5. **Executor Agent** formats the approved story for display
6. Story is saved to `generated_stories/story.txt`
7. User can provide feedback to request additional revisions

The system iterates up to 3 times to refine the story, ensuring quality and safety standards are met.

## Project Structure

```
.
├── main.py                # CLI entry point (Typer commands)
├── models.py              # Pydantic models (StoryState, JudgeResponse, AppConfig)
├── agents.py              # Agent functions (Drafter, Critic, Judge, Executor)
├── orchestrator.py        # State machine and routing logic
├── llm_client.py          # OpenAI API wrapper with retry logic
├── prompts.py             # System prompts for all agents
├── requirements.txt       # Python dependencies
├── .env                   # API key (gitignored)
├── .gitignore             # Git ignore rules
├── README.md              # Documentation
├── system_diagram.md      # Detailed architecture documentation
├── block_diagram.png      # Visual information flow diagram
└── generated_stories/     # Directory for saved story outputs
    └── story.txt          # Latest generated story
```

## Key Design Decisions

### Modern OpenAI SDK
- Uses `openai>=1.0.0` with modern `OpenAI()` client
- Structured outputs for reliable JSON parsing
- Retry logic with exponential backoff via `tenacity`

### Type Safety
- Pydantic models for all data structures
- Type hints throughout codebase
- Configuration management with `pydantic-settings`

### Safety Standards
- Strict bedtime story criteria enforced by Critic agent
- No violence, scary themes, or inappropriate content
- Age-appropriate vocabulary and concepts (ages 5-10)
- Positive, reassuring resolutions required

### User Experience
- Real-time progress updates with Rich Live display
- Formatted story output with evaluation metrics
- Verbose mode for debugging agent interactions
- User feedback loop for iterative revisions

## Output

Generated stories are saved to `generated_stories/story.txt` as plain text files. Each run overwrites the previous story. The CLI displays:

- Real-time agent progress indicators
- Critic evaluation rubric with scores for Vocabulary, Safety, Tone, and Story Quality
- Judge decision (PASS/FAIL) with reasoning
- Formatted final story in a bordered display
- Iteration count and age range metadata

## Error Handling

The system includes robust error handling:
- API errors with automatic retries using exponential backoff
- Max iterations reached (returns best draft available with warning)
- Invalid user input validation
- Network timeout recovery

## Development

### Testing
Run with verbose mode to observe agent interactions and verify:
- Story quality and age-appropriateness
- Safety standards enforcement
- Iteration and refinement logic

### Extending the System
The modular architecture supports:
- Adding new specialized agents
- Modifying system prompts and evaluation criteria
- Adjusting iteration limits and thresholds
- Adding new safety or quality metrics

## Technical Notes

- Uses `gpt-3.5-turbo` for all agent operations
- API key must be kept secure and never committed to version control
- The `.env` file is gitignored for security
- Stories are saved to `generated_stories/story.txt` (overwritten on each run)
