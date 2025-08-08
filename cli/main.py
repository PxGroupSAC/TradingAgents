from typing import Optional
import datetime
import typer
from rich.console import Console
from rich.panel import Panel
from rich.spinner import Spinner
from rich.live import Live
from rich.columns import Columns
from rich.markdown import Markdown
from rich.layout import Layout
from rich.text import Text
from rich.live import Live
from rich.table import Table
from collections import deque
import time
from rich.tree import Tree
from rich import box
from rich.align import Align
from rich.rule import Rule

from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents.default_config import DEFAULT_CONFIG
from cli.models import AnalystType
from cli.utils import *
from cli.locales import get_text

console = Console()

app = typer.Typer(
    name="TradingAgents",
    help=get_text("welcome_framework_title"),
    add_completion=True,  # Enable shell completion
)


# Create a deque to store recent messages with a maximum length
class MessageBuffer:
    def __init__(self, max_length=100):
        self.messages = deque(maxlen=max_length)
        self.tool_calls = deque(maxlen=max_length)
        self.current_report = None
        self.final_report = None  # Store the complete final report
        self.agent_status = {
            # Agent keys should match the locale keys for easy lookup
            "market_analyst": "pending",
            "social_analyst": "pending",
            "news_analyst": "pending",
            "fundamentals_analyst": "pending",
            "bull_researcher": "pending",
            "bear_researcher": "pending",
            "research_manager": "pending",
            "trader": "pending",
            "risky_analyst": "pending",
            "neutral_analyst": "pending",
            "safe_analyst": "pending",
            "portfolio_manager": "pending",
        }
        self.current_agent = None
        self.report_sections = {
            "market_report": None,
            "sentiment_report": None,
            "news_report": None,
            "fundamentals_report": None,
            "investment_plan": None,
            "trader_investment_plan": None,
            "final_trade_decision": None,
        }

    def add_message(self, message_type, content):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.messages.append((timestamp, message_type, content))

    def add_tool_call(self, tool_name, args):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.tool_calls.append((timestamp, tool_name, args))

    def update_agent_status(self, agent, status):
        if agent in self.agent_status:
            self.agent_status[agent] = status
            self.current_agent = agent

    def update_report_section(self, section_name, content):
        if section_name in self.report_sections:
            self.report_sections[section_name] = content
            self._update_current_report()

    def _update_current_report(self):
        latest_section = None
        latest_content = None

        for section, content in self.report_sections.items():
            if content is not None:
                latest_section = section
                latest_content = content

        if latest_section and latest_content:
            section_titles = {
                "market_report": get_text("market_analyst_report_title"),
                "sentiment_report": get_text("social_analyst_report_title"),
                "news_report": get_text("news_analyst_report_title"),
                "fundamentals_report": get_text("fundamentals_analyst_report_title"),
                "investment_plan": get_text("research_team_decision_title"),
                "trader_investment_plan": get_text("trading_team_plan_title"),
                "final_trade_decision": get_text("portfolio_manager_decision_title"),
            }
            self.current_report = (
                f"### {section_titles.get(latest_section, latest_section)}\n{latest_content}"
            )

        self._update_final_report()

    def _update_final_report(self):
        report_parts = []

        if any(self.report_sections[s] for s in ["market_report", "sentiment_report", "news_report", "fundamentals_report"]):
            report_parts.append(f"## {get_text('analyst_team_reports_title')}")
            if self.report_sections["market_report"]:
                report_parts.append(f"### {get_text('market_analyst_report_title')}\n{self.report_sections['market_report']}")
            if self.report_sections["sentiment_report"]:
                report_parts.append(f"### {get_text('social_analyst_report_title')}\n{self.report_sections['sentiment_report']}")
            if self.report_sections["news_report"]:
                report_parts.append(f"### {get_text('news_analyst_report_title')}\n{self.report_sections['news_report']}")
            if self.report_sections["fundamentals_report"]:
                report_parts.append(f"### {get_text('fundamentals_analyst_report_title')}\n{self.report_sections['fundamentals_report']}")

        if self.report_sections["investment_plan"]:
            report_parts.append(f"## {get_text('research_team_decision_title')}")
            report_parts.append(f"{self.report_sections['investment_plan']}")

        if self.report_sections["trader_investment_plan"]:
            report_parts.append(f"## {get_text('trading_team_plan_title')}")
            report_parts.append(f"{self.report_sections['trader_investment_plan']}")

        if self.report_sections["final_trade_decision"]:
            report_parts.append(f"## {get_text('portfolio_manager_decision_title')}")
            report_parts.append(f"{self.report_sections['final_trade_decision']}")

        self.final_report = "\n\n".join(report_parts) if report_parts else None


message_buffer = MessageBuffer()


def create_layout():
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="main"),
        Layout(name="footer", size=3),
    )
    layout["main"].split_column(
        Layout(name="upper", ratio=3), Layout(name="analysis", ratio=5)
    )
    layout["upper"].split_row(
        Layout(name="progress", ratio=2), Layout(name="messages", ratio=3)
    )
    return layout


def update_display(layout, spinner_text=None):
    layout["header"].update(
        Panel(
            get_text("welcome_message"),
            title=get_text("welcome_title"),
            border_style="green",
            padding=(1, 2),
            expand=True,
        )
    )

    progress_table = Table(
        show_header=True, header_style="bold magenta", show_footer=False,
        box=box.SIMPLE_HEAD, title=None, padding=(0, 2), expand=True,
    )
    progress_table.add_column(get_text("team"), style="cyan", justify="center", width=20)
    progress_table.add_column(get_text("agent"), style="green", justify="center", width=20)
    progress_table.add_column(get_text("status"), style="yellow", justify="center", width=20)

    teams = {
        get_text("analyst_team"): ["market_analyst", "social_analyst", "news_analyst", "fundamentals_analyst"],
        get_text("research_team"): ["bull_researcher", "bear_researcher", "research_manager"],
        get_text("trading_team"): ["trader"],
        get_text("risk_management_team"): ["risky_analyst", "neutral_analyst", "safe_analyst"],
        get_text("portfolio_management_team"): ["portfolio_manager"],
    }

    for team_name, agent_keys in teams.items():
        first_agent_key = agent_keys[0]
        status = message_buffer.agent_status[first_agent_key]
        status_text = get_text(status)

        if status == "in_progress":
            spinner = Spinner("dots", text=f"[blue]{status_text}[/blue]", style="bold cyan")
            status_cell = spinner
        else:
            status_color = {"pending": "yellow", "completed": "green", "error": "red"}.get(status, "white")
            status_cell = f"[{status_color}]{status_text}[/{status_color}]"
        progress_table.add_row(team_name, get_text(first_agent_key), status_cell)

        for agent_key in agent_keys[1:]:
            status = message_buffer.agent_status[agent_key]
            status_text = get_text(status)
            if status == "in_progress":
                spinner = Spinner("dots", text=f"[blue]{status_text}[/blue]", style="bold cyan")
                status_cell = spinner
            else:
                status_color = {"pending": "yellow", "completed": "green", "error": "red"}.get(status, "white")
                status_cell = f"[{status_color}]{status_text}[/{status_color}]"
            progress_table.add_row("", get_text(agent_key), status_cell)
        progress_table.add_row("─" * 20, "─" * 20, "─" * 20, style="dim")

    layout["progress"].update(
        Panel(progress_table, title=get_text("progress_title"), border_style="cyan", padding=(1, 2))
    )

    messages_table = Table(
        show_header=True, header_style="bold magenta", show_footer=False, expand=True,
        box=box.MINIMAL, show_lines=True, padding=(0, 1),
    )
    messages_table.add_column(get_text("time"), style="cyan", width=8, justify="center")
    messages_table.add_column(get_text("type"), style="green", width=10, justify="center")
    messages_table.add_column(get_text("content"), style="white", no_wrap=False, ratio=1)

    all_messages = []
    for timestamp, tool_name, args in message_buffer.tool_calls:
        if isinstance(args, str) and len(args) > 100:
            args = args[:97] + "..."
        all_messages.append((timestamp, get_text("tool_call"), f"{tool_name}: {args}"))

    for timestamp, msg_type, content in message_buffer.messages:
        if isinstance(content, str) and len(content) > 200:
            content = content[:197] + "..."
        all_messages.append((timestamp, get_text(msg_type.lower()), content))

    all_messages.sort(key=lambda x: x[0])
    max_messages = 12
    recent_messages = all_messages[-max_messages:]

    for timestamp, msg_type, content in recent_messages:
        wrapped_content = Text(content, overflow="fold")
        messages_table.add_row(timestamp, msg_type, wrapped_content)

    if spinner_text:
        messages_table.add_row("", "Spinner", spinner_text)

    if len(all_messages) > max_messages:
        messages_table.footer = get_text("showing_last_messages").format(
            max_messages=max_messages, total_messages=len(all_messages)
        )

    layout["messages"].update(
        Panel(messages_table, title=get_text("messages_tools_title"), border_style="blue", padding=(1, 2))
    )

    if message_buffer.current_report:
        layout["analysis"].update(
            Panel(Markdown(message_buffer.current_report), title=get_text("current_report_title"), border_style="green", padding=(1, 2))
        )
    else:
        layout["analysis"].update(
            Panel(get_text("waiting_for_analysis"), title=get_text("current_report_title"), border_style="green", padding=(1, 2))
        )

    tool_calls_count = len(message_buffer.tool_calls)
    llm_calls_count = sum(1 for _, msg_type, _ in message_buffer.messages if msg_type == "Reasoning")
    reports_count = sum(1 for content in message_buffer.report_sections.values() if content is not None)

    stats_table = Table(show_header=False, box=None, padding=(0, 2), expand=True)
    stats_table.add_column("Stats", justify="center")
    stats_table.add_row(
        f"{get_text('tool_calls_stat')}: {tool_calls_count} | {get_text('llm_calls_stat')}: {llm_calls_count} | {get_text('generated_reports_stat')}: {reports_count}"
    )
    layout["footer"].update(Panel(stats_table, border_style="grey50"))


def get_user_selections():
    with open("./cli/static/welcome.txt", "r") as f:
        welcome_ascii = f.read()

    welcome_content = f"{welcome_ascii}\n"
    welcome_content += f"[bold green]{get_text('welcome_framework_title')} - CLI[/bold green]\n\n"
    welcome_content += get_text('workflow_steps')
    welcome_content += get_text('built_by')

    welcome_box = Panel(
        welcome_content, border_style="green", padding=(1, 2),
        title=get_text('welcome_title'),
        subtitle=get_text('welcome_framework_title'),
    )
    console.print(Align.center(welcome_box))
    console.print()

    def create_question_box(title, prompt, default=None):
        box_content = f"[bold]{title}[/bold]\n[dim]{prompt}[/dim]"
        if default:
            box_content += f"\n[dim]Default: {default}[/dim]"
        return Panel(box_content, border_style="blue", padding=(1, 2))

    console.print(create_question_box(get_text("step_1_ticker"), get_text("step_1_prompt"), "SPY"))
    selected_ticker = get_ticker()

    default_date = datetime.datetime.now().strftime("%Y-%m-%d")
    console.print(create_question_box(get_text("step_2_date"), get_text("step_2_prompt"), default_date))
    analysis_date = get_analysis_date()

    console.print(create_question_box(get_text("step_3_analysts"), get_text("step_3_prompt")))
    selected_analysts = select_analysts()
    console.print(get_text("selected_analysts").format(analysts=', '.join(analyst.value for analyst in selected_analysts)))

    console.print(create_question_box(get_text("step_4_depth"), get_text("step_4_prompt")))
    selected_research_depth = select_research_depth()

    console.print(create_question_box(get_text("step_5_agents"), get_text("step_5_prompt")))
    selected_shallow_thinker = select_shallow_thinking_agent()
    selected_deep_thinker = select_deep_thinking_agent()

    return {
        "ticker": selected_ticker, "analysis_date": analysis_date, "analysts": selected_analysts,
        "research_depth": selected_research_depth, "shallow_thinker": selected_shallow_thinker,
        "deep_thinker": selected_deep_thinker,
    }


def get_ticker():
    return typer.prompt("", default="SPY")


def get_analysis_date():
    while True:
        date_str = typer.prompt("", default=datetime.datetime.now().strftime("%Y-%m-%d"))
        try:
            analysis_date = datetime.datetime.strptime(date_str, "%Y-%m-%d")
            if analysis_date.date() > datetime.datetime.now().date():
                console.print(get_text("date_in_future_error"))
                continue
            return date_str
        except ValueError:
            console.print(get_text("invalid_date_format_error"))


def display_complete_report(final_state):
    console.print(get_text("complete_analysis_report"))

    analyst_reports = []
    if final_state.get("market_report"):
        analyst_reports.append(Panel(Markdown(final_state["market_report"]), title=get_text("market_analyst"), border_style="blue", padding=(1, 2)))
    if final_state.get("sentiment_report"):
        analyst_reports.append(Panel(Markdown(final_state["sentiment_report"]), title=get_text("social_analyst"), border_style="blue", padding=(1, 2)))
    if final_state.get("news_report"):
        analyst_reports.append(Panel(Markdown(final_state["news_report"]), title=get_text("news_analyst"), border_style="blue", padding=(1, 2)))
    if final_state.get("fundamentals_report"):
        analyst_reports.append(Panel(Markdown(final_state["fundamentals_report"]), title=get_text("fundamentals_analyst"), border_style="blue", padding=(1, 2)))

    if analyst_reports:
        console.print(Panel(Columns(analyst_reports, equal=True, expand=True), title=get_text("analyst_team_reports_title"), border_style="cyan", padding=(1, 2)))

    if final_state.get("investment_debate_state"):
        research_reports = []
        debate_state = final_state["investment_debate_state"]
        if debate_state.get("bull_history"):
            research_reports.append(Panel(Markdown(debate_state["bull_history"]), title=get_text("bull_researcher"), border_style="blue", padding=(1, 2)))
        if debate_state.get("bear_history"):
            research_reports.append(Panel(Markdown(debate_state["bear_history"]), title=get_text("bear_researcher"), border_style="blue", padding=(1, 2)))
        if debate_state.get("judge_decision"):
            research_reports.append(Panel(Markdown(debate_state["judge_decision"]), title=get_text("research_manager"), border_style="blue", padding=(1, 2)))
        if research_reports:
            console.print(Panel(Columns(research_reports, equal=True, expand=True), title=get_text("research_team_decision_title"), border_style="magenta", padding=(1, 2)))

    if final_state.get("trader_investment_plan"):
        console.print(Panel(Panel(Markdown(final_state["trader_investment_plan"]), title=get_text("trader"), border_style="blue", padding=(1, 2)), title=get_text("trading_team_plan_title"), border_style="yellow", padding=(1, 2)))

    if final_state.get("risk_debate_state"):
        risk_reports = []
        risk_state = final_state["risk_debate_state"]
        if risk_state.get("risky_history"):
            risk_reports.append(Panel(Markdown(risk_state["risky_history"]), title=get_text("aggressive_analyst"), border_style="blue", padding=(1, 2)))
        if risk_state.get("safe_history"):
            risk_reports.append(Panel(Markdown(risk_state["safe_history"]), title=get_text("conservative_analyst"), border_style="blue", padding=(1, 2)))
        if risk_state.get("neutral_history"):
            risk_reports.append(Panel(Markdown(risk_state["neutral_history"]), title=get_text("neutral_analyst"), border_style="blue", padding=(1, 2)))
        if risk_reports:
            console.print(Panel(Columns(risk_reports, equal=True, expand=True), title=get_text("risk_management_decision_title"), border_style="red", padding=(1, 2)))
        if risk_state.get("judge_decision"):
            console.print(Panel(Panel(Markdown(risk_state["judge_decision"]), title=get_text("portfolio_manager"), border_style="blue", padding=(1, 2)), title=get_text("portfolio_manager_decision_title"), border_style="green", padding=(1, 2)))


def update_research_team_status(status):
    research_team = ["bull_researcher", "bear_researcher", "research_manager", "trader"]
    for agent in research_team:
        message_buffer.update_agent_status(agent, status)

def run_analysis():
    selections = get_user_selections()
    config = DEFAULT_CONFIG.copy()
    config["max_debate_rounds"] = selections["research_depth"]
    config["max_risk_discuss_rounds"] = selections["research_depth"]
    config["quick_think_llm"] = selections["shallow_thinker"]
    config["deep_think_llm"] = selections["deep_thinker"]

    # Mapping from AnalystType enum to agent key
    analyst_key_map = {
        AnalystType.market.value: "market_analyst",
        AnalystType.social.value: "social_analyst",
        AnalystType.news.value: "news_analyst",
        AnalystType.fundamentals.value: "fundamentals_analyst",
    }

    selected_analyst_keys = [analyst_key_map[analyst.value] for analyst in selections["analysts"]]

    graph = TradingAgentsGraph(
        [analyst.value for analyst in selections["analysts"]], config=config, debug=True
    )
    layout = create_layout()

    with Live(layout, refresh_per_second=4) as live:
        update_display(layout)
        message_buffer.add_message("System", get_text("selected_ticker_message").format(ticker=selections['ticker']))
        message_buffer.add_message("System", get_text("analysis_date_message").format(date=selections['analysis_date']))
        message_buffer.add_message("System", get_text("selected_analysts_message").format(analysts=', '.join(get_text(k) for k in selected_analyst_keys)))
        update_display(layout)

        for agent in message_buffer.agent_status:
            message_buffer.update_agent_status(agent, "pending")

        for section in message_buffer.report_sections:
            message_buffer.report_sections[section] = None
        message_buffer.current_report = None
        message_buffer.final_report = None

        first_analyst_key = selected_analyst_keys[0]
        message_buffer.update_agent_status(first_analyst_key, "in_progress")
        update_display(layout)

        spinner_text = get_text("analyzing_message").format(ticker=selections['ticker'], date=selections['analysis_date'])
        update_display(layout, spinner_text)

        init_agent_state = graph.propagator.create_initial_state(
            selections["ticker"], selections["analysis_date"]
        )
        args = graph.propagator.get_graph_args()
        trace = []
        for chunk in graph.graph.stream(init_agent_state, **args):
            if len(chunk["messages"]) > 0:
                last_message = chunk["messages"][-1]
                if hasattr(last_message, "content"):
                    content = last_message.content
                    msg_type = "Reasoning"
                else:
                    content = str(last_message)
                    msg_type = "System"
                message_buffer.add_message(msg_type, content)

                if hasattr(last_message, "tool_calls"):
                    for tool_call in last_message.tool_calls:
                        if isinstance(tool_call, dict):
                            message_buffer.add_tool_call(tool_call["name"], tool_call["args"])
                        else:
                            message_buffer.add_tool_call(tool_call.name, tool_call.args)

                # Update reports and agent status
                if "market_report" in chunk and chunk["market_report"]:
                    message_buffer.update_report_section("market_report", chunk["market_report"])
                    message_buffer.update_agent_status("market_analyst", "completed")
                    if "social" in [a.value for a in selections["analysts"]]:
                        message_buffer.update_agent_status("social_analyst", "in_progress")

                if "sentiment_report" in chunk and chunk["sentiment_report"]:
                    message_buffer.update_report_section("sentiment_report", chunk["sentiment_report"])
                    message_buffer.update_agent_status("social_analyst", "completed")
                    if "news" in [a.value for a in selections["analysts"]]:
                        message_buffer.update_agent_status("news_analyst", "in_progress")

                if "news_report" in chunk and chunk["news_report"]:
                    message_buffer.update_report_section("news_report", chunk["news_report"])
                    message_buffer.update_agent_status("news_analyst", "completed")
                    if "fundamentals" in [a.value for a in selections["analysts"]]:
                        message_buffer.update_agent_status("fundamentals_analyst", "in_progress")

                if "fundamentals_report" in chunk and chunk["fundamentals_report"]:
                    message_buffer.update_report_section("fundamentals_report", chunk["fundamentals_report"])
                    message_buffer.update_agent_status("fundamentals_analyst", "completed")
                    update_research_team_status("in_progress")

                if "investment_debate_state" in chunk and chunk["investment_debate_state"]:
                    debate_state = chunk["investment_debate_state"]
                    if "bull_history" in debate_state and debate_state["bull_history"]:
                        update_research_team_status("in_progress")
                        bull_responses = debate_state["bull_history"].split("\n")
                        latest_bull = bull_responses[-1] if bull_responses else ""
                        if latest_bull:
                            message_buffer.add_message("Reasoning", latest_bull)
                            message_buffer.update_report_section("investment_plan", f"### {get_text('bull_researcher_title')}\n{latest_bull}")
                    if "bear_history" in debate_state and debate_state["bear_history"]:
                        update_research_team_status("in_progress")
                        bear_responses = debate_state["bear_history"].split("\n")
                        latest_bear = bear_responses[-1] if bear_responses else ""
                        if latest_bear:
                            message_buffer.add_message("Reasoning", latest_bear)
                            message_buffer.update_report_section("investment_plan", f"{message_buffer.report_sections['investment_plan']}\n\n### {get_text('bear_researcher_title')}\n{latest_bear}")
                    if "judge_decision" in debate_state and debate_state["judge_decision"]:
                        update_research_team_status("in_progress")
                        message_buffer.add_message("Reasoning", f"{get_text('research_manager')}: {debate_state['judge_decision']}")
                        message_buffer.update_report_section("investment_plan", f"{message_buffer.report_sections['investment_plan']}\n\n### {get_text('research_manager_title')}\n{debate_state['judge_decision']}")
                        update_research_team_status("completed")
                        message_buffer.update_agent_status("risky_analyst", "in_progress")

                if "trader_investment_plan" in chunk and chunk["trader_investment_plan"]:
                    message_buffer.update_report_section("trader_investment_plan", chunk["trader_investment_plan"])
                    message_buffer.update_agent_status("risky_analyst", "in_progress")

                if "risk_debate_state" in chunk and chunk["risk_debate_state"]:
                    risk_state = chunk["risk_debate_state"]
                    if "current_risky_response" in risk_state and risk_state["current_risky_response"]:
                        message_buffer.update_agent_status("risky_analyst", "in_progress")
                        message_buffer.add_message("Reasoning", f"{get_text('risky_analyst')}: {risk_state['current_risky_response']}")
                        message_buffer.update_report_section("final_trade_decision", f"### {get_text('aggressive_analyst_title')}\n{risk_state['current_risky_response']}")
                    if "current_safe_response" in risk_state and risk_state["current_safe_response"]:
                        message_buffer.update_agent_status("safe_analyst", "in_progress")
                        message_buffer.add_message("Reasoning", f"{get_text('safe_analyst')}: {risk_state['current_safe_response']}")
                        message_buffer.update_report_section("final_trade_decision", f"### {get_text('conservative_analyst_title')}\n{risk_state['current_safe_response']}")
                    if "current_neutral_response" in risk_state and risk_state["current_neutral_response"]:
                        message_buffer.update_agent_status("neutral_analyst", "in_progress")
                        message_buffer.add_message("Reasoning", f"{get_text('neutral_analyst')}: {risk_state['current_neutral_response']}")
                        message_buffer.update_report_section("final_trade_decision", f"### {get_text('neutral_analyst_title')}\n{risk_state['current_neutral_response']}")
                    if "judge_decision" in risk_state and risk_state["judge_decision"]:
                        message_buffer.update_agent_status("portfolio_manager", "in_progress")
                        message_buffer.add_message("Reasoning", f"{get_text('portfolio_manager')}: {risk_state['judge_decision']}")
                        message_buffer.update_report_section("final_trade_decision", f"### {get_text('portfolio_manager_decision_title')}\n{risk_state['judge_decision']}")
                        message_buffer.update_agent_status("risky_analyst", "completed")
                        message_buffer.update_agent_status("safe_analyst", "completed")
                        message_buffer.update_agent_status("neutral_analyst", "completed")
                        message_buffer.update_agent_status("portfolio_manager", "completed")

                update_display(layout)
            trace.append(chunk)

        final_state = trace[-1]
        decision = graph.process_signal(final_state["final_trade_decision"])

        for agent in message_buffer.agent_status:
            message_buffer.update_agent_status(agent, "completed")

        message_buffer.add_message("Analysis", get_text("analysis_completed_message").format(date=selections['analysis_date']))

        for section in message_buffer.report_sections.keys():
            if section in final_state:
                message_buffer.update_report_section(section, final_state[section])

        display_complete_report(final_state)
        update_display(layout)


@app.command(help=get_text("analyze_command_help"))
def analyze():
    run_analysis()


if __name__ == "__main__":
    app()
