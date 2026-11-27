import os
import sys
import json
import argparse
from pathlib import Path
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from notifier import FirstContactDispatcher
from dm_mediator import InDMMediator
from phase1_radar import run_phase1_pipeline


SIMULATED_DM_REPLIES = {
    "priya.sharma.homes": [
        "Hi! Yes we are looking to start next month. Do you have an execution team in Whitefield and how fast can we see a quote?",
        "That sounds super helpful. You can call me on 98450 12345.",
    ],
    "vikram_oberoi_realty": [
        "Finally someone responsive! Yes please, my number is +91 98112 23344. Let's get the details noted today.",
    ],
    "sarah.jenkins.atx": [
        "Yes I'd love an estimate for our Austin living + kitchen remodel! My cell is +1 512-555-0192.",
    ],
    "dr_farhan_clinic": [
        "Do you guys also handle custom medical/dental clinic cabinetry along with residential interiors in Bandra?",
        "Perfect. Here is my direct number for the pre-call: 9820198201",
    ],
    "tariq_al_mansoor": [
        "Great, handover in Dubai Hills is in 3 weeks so we are moving fast. Call me on +971 50 492 8811.",
    ],
    "arjun_malhotra88": [
        "Actually I have no budget right now, I was just looking for ideas and browsing.",
    ],
}


def run_phase2_pipeline(interactive: bool = False):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    console = Console()

    base_dir = Path(__file__).parent
    targets_path = base_dir / "targets.json"
    output_dir = base_dir / "output"
    phase1_file = output_dir / "phase1_hot_leads.json"

    if not phase1_file.exists():
        console.print("[yellow]Phase 1 output not found. Running Phase 1 first...[/yellow]")
        run_phase1_pipeline()

    with open(targets_path, "r", encoding="utf-8") as f:
        config = json.load(f)
    with open(phase1_file, "r", encoding="utf-8") as f:
        hot_leads = json.load(f)

    client = config["client_profile"]
    dispatcher = FirstContactDispatcher()
    mediator = InDMMediator(client_profile=client)

    console.print(
        Panel.fit(
            f"[bold magenta]LEADSNIPER AI — PHASE 2: FIRST-CONTACT DISPATCHER & IN-DM AI MEDIATOR[/bold magenta]\n"
            f"[white]Client:[/white] [bold green]{client['company_name']}[/bold green]\n"
            f"[white]Ingested Hot Buyers from Phase 1:[/white] [bold cyan]{len(hot_leads)} leads[/bold cyan]",
            border_style="magenta",
        )
    )

    # Step A: Dispatch First-Contact DMs & Generate 1-Click Deep Links
    outreach_states = [dispatcher.prepare_outreach_payload(lead) for lead in hot_leads]

    dispatch_table = Table(
        title="STEP A: First-Contact Instagram DM Dispatch Queue (1-Click Zero-Ban Links)",
        show_lines=True,
        border_style="cyan",
    )
    dispatch_table.add_column("#", justify="center", style="bold")
    dispatch_table.add_column("Buyer Handle", style="bold green")
    dispatch_table.add_column("Snatched From", style="yellow")
    dispatch_table.add_column("Location / Need", style="white")
    dispatch_table.add_column("1-Click Instagram DM Link", style="bold cyan")

    for idx, state in enumerate(outreach_states, 1):
        dispatch_table.add_row(
            str(idx),
            f"@{state['username']}\n({state['full_name']})",
            state["snatched_from"],
            f"{state['detected_location']}\n{state['detected_requirement']}",
            state["ig_dm_deep_link"],
        )
    console.print("\n")
    console.print(dispatch_table)

    # Interactive Live Testing Mode
    if interactive:
        console.print(
            "\n[bold yellow]INTERACTIVE MODE:[/bold yellow] Pick a lead number (1-"
            f"{len(outreach_states)}) to roleplay as the buyer in Instagram DMs!"
        )
        choice = input(f"Select lead [1-{len(outreach_states)}] (default 1): ").strip()
        idx = int(choice) - 1 if choice.isdigit() and 1 <= int(choice) <= len(outreach_states) else 0
        active_lead = outreach_states[idx]

        console.print(
            Panel(
                f"[bold green]AI MEDIATOR (Opening DM sent to @{active_lead['username']}):[/bold green]\n"
                f"{active_lead['opening_dm']}",
                border_style="green",
            )
        )

        while True:
            user_msg = input(f"\n[@{active_lead['username']} (You)] > ").strip()
            if not user_msg or user_msg.lower() in ("exit", "quit", "q"):
                break
            active_lead = mediator.process_buyer_reply(active_lead, user_msg)
            console.print(
                Panel(
                    f"[bold cyan]AI MEDIATOR:[/bold cyan] {active_lead['ai_reply']}\n\n"
                    f"[dim]Status: {active_lead['mediation_status']} | "
                    f"Extracted Phone: {active_lead.get('phone_number') or 'None yet'}[/dim]",
                    border_style="cyan",
                )
            )
            if active_lead["mediation_status"] in ("QUALIFIED_FOR_VOICE_PRECALL", "DISQUALIFIED_IN_DM"):
                console.print(
                    f"\n[bold green]Mediation Complete! Final Status: {active_lead['mediation_status']}[/bold green]"
                )
                break
        return

    # Step B: Automated Multi-Turn DM Mediation Simulation
    console.print("\n[bold magenta]STEP B: Running In-DM AI Mediator Conversations (Extracting Phone Numbers)...[/bold magenta]\n")

    for idx, state in enumerate(outreach_states, 1):
        username = state["username"]
        replies = SIMULATED_DM_REPLIES.get(
            username,
            ["Yes I'm interested! Please call me on +91 98765 43210 to discuss."],
        )

        for turn_msg in replies:
            state = mediator.process_buyer_reply(state, turn_msg)

        # Render full chat transcript card
        lines = []
        for msg in state.get("chat_history", []):
            if msg["sender"] == "AI_MEDIATOR":
                lines.append(f"[bold cyan]🤖 AI Mediator:[/bold cyan] {msg['text']}")
            else:
                lines.append(f"[bold yellow]👤 @{username}:[/bold yellow] {msg['text']}")

        status = state.get("mediation_status", "AWAITING_PHONE_NUMBER")
        border = "green" if status == "QUALIFIED_FOR_VOICE_PRECALL" else "red"
        badge = (
            f"[bold green]✔ PHONE CAPTURED: {state.get('phone_number')} → QUEUED FOR PHASE 3 VOICE PRE-CALL[/bold green]"
            if status == "QUALIFIED_FOR_VOICE_PRECALL"
            else f"[bold red]✖ FILTERED OUT IN DM ({state.get('disqualification_reason')})[/bold red]"
        )

        console.print(
            Panel(
                "\n\n".join(lines) + f"\n\n{badge}",
                title=f"DM Thread #{idx} — @{username} (Snatched from {state['snatched_from']})",
                border_style=border,
            )
        )

    qualified_voice_queue = [
        s for s in outreach_states if s.get("mediation_status") == "QUALIFIED_FOR_VOICE_PRECALL"
    ]
    disqualified_dm = [
        s for s in outreach_states if s.get("mediation_status") == "DISQUALIFIED_IN_DM"
    ]

    # Summary Table
    summary = Table(
        title=f"PHASE 2 RESULT: {len(qualified_voice_queue)} Phone Numbers Captured for Phase 3 AI Voice Pre-Call ({len(disqualified_dm)} Window-Shopper Filtered Out)",
        show_lines=True,
        border_style="green",
    )
    summary.add_column("Buyer", style="bold green")
    summary.add_column("Verified Phone", style="bold cyan")
    summary.add_column("Location & Project", style="white")
    summary.add_column("Next Action (Phase 3)", style="yellow")

    for q in qualified_voice_queue:
        summary.add_row(
            f"@{q['username']}\n({q['full_name']})",
            q.get("phone_number", ""),
            f"{q['detected_location']} — {q['detected_requirement']}",
            "Trigger 60s AI Voice Pre-Call Intake",
        )
    console.print("\n")
    console.print(summary)

    out_file = output_dir / "phase2_voice_queue.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(qualified_voice_queue, f, indent=2, ensure_ascii=False)

    console.print(
        f"\n[bold cyan]Saved {len(qualified_voice_queue)} phone-verified buyers to:[/bold cyan] [underline]{out_file}[/underline]"
        f"\n[dim]Tip: Run 'python phase2_mediator.py --interactive' anytime to roleplay live in DMs with the AI Mediator![/dim]\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LeadSniper AI - Phase 2 In-DM Mediator")
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Chat interactively in the terminal pretending to be an Instagram lead",
    )
    args = parser.parse_args()
    run_phase2_pipeline(interactive=args.interactive)
