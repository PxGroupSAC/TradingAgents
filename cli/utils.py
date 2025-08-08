import questionary
from typing import List
from cli.models import AnalystType
from cli.locales import get_text
from rich.console import Console

console = Console()

ANALYST_ORDER = [
    (get_text("market_analyst"), AnalystType.MARKET),
    (get_text("social_analyst"), AnalystType.SOCIAL),
    (get_text("news_analyst"), AnalystType.NEWS),
    (get_text("fundamentals_analyst"), AnalystType.FUNDAMENTALS),
]


def select_analysts() -> List[AnalystType]:
    """Select analysts using an interactive checkbox."""
    choices = questionary.checkbox(
        get_text("select_analysts_prompt"),
        choices=[
            questionary.Choice(display, value=value) for display, value in ANALYST_ORDER
        ],
        instruction=get_text("select_analysts_instruction"),
        validate=lambda x: len(x) > 0 or get_text("validate_at_least_one_analyst"),
        style=questionary.Style(
            [
                ("checkbox-selected", "fg:green"),
                ("selected", "fg:green noinherit"),
                ("highlighted", "noinherit"),
                ("pointer", "noinherit"),
            ]
        ),
    ).ask()

    if not choices:
        console.print(get_text("no_analyst_selected_exit"))
        exit(1)

    return choices


def select_research_depth() -> int:
    """Select research depth using an interactive selection."""
    DEPTH_OPTIONS = [
        (get_text("depth_shallow"), 1),
        (get_text("depth_medium"), 3),
        (get_text("depth_deep"), 5),
    ]

    choice = questionary.select(
        get_text("select_research_depth_prompt"),
        choices=[
            questionary.Choice(display, value=value) for display, value in DEPTH_OPTIONS
        ],
        instruction=get_text("select_instruction"),
        style=questionary.Style(
            [
                ("selected", "fg:yellow noinherit"),
                ("highlighted", "fg:yellow noinherit"),
                ("pointer", "fg:yellow noinherit"),
            ]
        ),
    ).ask()

    if choice is None:
        console.print(get_text("no_depth_selected_exit"))
        exit(1)

    return choice


def select_shallow_thinking_agent() -> str:
    """Select shallow thinking llm engine using an interactive selection."""
    SHALLOW_AGENT_OPTIONS = [
        (get_text("gpt4o_mini_desc"), "gpt-4o-mini"),
        (get_text("gpt4_1_nano_desc"), "gpt-4.1-nano"),
        (get_text("gpt4_1_mini_desc"), "gpt-4.1-mini"),
        (get_text("gpt4o_desc"), "gpt-4o"),
    ]

    choice = questionary.select(
        get_text("select_quick_thinker_prompt"),
        choices=[
            questionary.Choice(display, value=value)
            for display, value in SHALLOW_AGENT_OPTIONS
        ],
        instruction=get_text("select_instruction"),
        style=questionary.Style(
            [
                ("selected", "fg:magenta noinherit"),
                ("highlighted", "fg:magenta noinherit"),
                ("pointer", "fg:magenta noinherit"),
            ]
        ),
    ).ask()

    if choice is None:
        console.print(get_text("no_quick_thinker_selected_exit"))
        exit(1)

    return choice


def select_deep_thinking_agent() -> str:
    """Select deep thinking llm engine using an interactive selection."""
    DEEP_AGENT_OPTIONS = [
        (get_text("gpt4_1_nano_desc"), "gpt-4.1-nano"),
        (get_text("gpt4_1_mini_desc"), "gpt-4.1-mini"),
        (get_text("gpt4o_desc"), "gpt-4o"),
        (get_text("o4_mini_desc"), "o4-mini"),
        (get_text("o3_mini_desc"), "o3-mini"),
        (get_text("o3_desc"), "o3"),
        (get_text("o1_desc"), "o1"),
    ]

    choice = questionary.select(
        get_text("select_deep_thinker_prompt"),
        choices=[
            questionary.Choice(display, value=value)
            for display, value in DEEP_AGENT_OPTIONS
        ],
        instruction=get_text("select_instruction"),
        style=questionary.Style(
            [
                ("selected", "fg:magenta noinherit"),
                ("highlighted", "fg:magenta noinherit"),
                ("pointer", "fg:magenta noinherit"),
            ]
        ),
    ).ask()

    if choice is None:
        console.print(get_text("no_deep_thinker_selected_exit"))
        exit(1)

    return choice
