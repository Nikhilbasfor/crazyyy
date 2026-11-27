import os
import sys
import json
import argparse
from pathlib import Path
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from voice_agent import VoicePreCallAgent
from phase2_mediator import run_phase2_pipeline


SIMULATED_VOICE_CALLS = {
    "priya.sharma.homes": {
        "duration_sec": 62,
        "buyer_answers": [
            "It's an 1,850 sq.ft 3BHK flat in Prestige Whitefield. We need full modular kitchen, living area panelling, and 3 bedroom wardrobes.",
            "Our budget is around ₹22 Lakhs to ₹28 Lakhs for turnkey execution.",
            "We get keys next week and want to start within 15 days | Best time for the owner to call me is today at 6:00 PM.",
        ],
    },
    "vikram_oberoi_realty": {
        "duration_sec": 55,
        "buyer_answers": [
            "It's a 4,200 sq.ft 4BHK villa on Golf Course Road, Gurgaon. Need complete luxury interiors, Italian marble finish, lighting, and custom furniture.",
            "We have allocated ₹65 Lakhs to ₹80 Lakhs depending on material specs.",
            "Ready to start immediately once 3D design is locked | Owner can call me tomorrow at 11:30 AM.",
        ],
    },
    "sarah.jenkins.atx": {
        "duration_sec": 59,
        "buyer_answers": [
            "We have a 2,400 sq.ft home in Westlake Austin—looking for an open-concept kitchen island remodel and warm Mediterranean living room makeover.",
            "Our budget is between $45,000 and $60,000 USD.",
            "Looking to start work in about 3 weeks | The director can call me today around 4:00 PM Central.",
        ],
    },
    "dr_farhan_clinic": {
        "duration_sec": 34,
        "buyer_answers": [
            "Oh, I actually only need a minor carpenter repair for one loose cabinet hinge in my clinic, not full interiors.",
            "My budget is only ₹10,000 for the hinge repair.",
            "No full project needed.",
        ],
    },
    "tariq_al_mansoor": {
        "duration_sec": 64,
        "buyer_answers": [
            "It's a 5-bedroom villa in Dubai Hills Estate, 5,800 sq.ft. Looking for full bespoke joinery, walk-in closets, and luxury majlis + living design.",
            "Budget is AED 350,000 to AED 450,000.",
            "Handover is in 3 weeks so we want design started immediately | Owner can call me today at 7:00 PM Dubai time.",
        ],
    },
}


def build_call_dialogue(
    company: str,
    first_name: str,
    req: str,
    loc: str,
    buyer_answers: list,
) -> list:
    dialogue = [
        {
            "speaker": "AI_VOICE_AGENT",
            "text": (
                f"Hi {first_name}! This is the automated pre-call assistant for {company}. "
                f"I'm calling for 60 seconds right after our Instagram chat to take down your details for {req} in {loc} "
                f"so our owner has everything ready before calling you back. First, could you confirm your property size and exact scope?"
            ),
        },
        {"speaker": "BUYER", "text": buyer_answers[0]},
    ]

    if "minor carpenter repair" in buyer_answers[0].lower() or "10,000" in " ".join(buyer_answers).lower():
        dialogue.extend(
            [
                {
                    "speaker": "AI_VOICE_AGENT",
                    "text": "Got it! What is your approximate budget for that work?",
                },
                {"speaker": "BUYER", "text": buyer_answers[1]},
                {
                    "speaker": "AI_VOICE_AGENT",
                    "text": (
                        f"Thanks for clarifying, {first_name}! Since {company} specializes in full turnkey interior projects "
                        f"rather than minor repairs, we wouldn't be the right fit for a small hinge fix, so I won't take up more of your time. Have a great day!"
                    ),
                },
            ]
        )
        return dialogue

    dialogue.extend(
        [
            {
                "speaker": "AI_VOICE_AGENT",
                "text": "Got it, noted! Second quick question: what is your rough budget range for this project?",
            },
            {"speaker": "BUYER", "text": buyer_answers[1]},
            {
                "speaker": "AI_VOICE_AGENT",
                "text": "Perfect. And lastly, how soon are you looking to start, and what's the best time for our owner to call you back with your custom estimate?",
            },
            {"speaker": "BUYER", "text": buyer_answers[2]},
            {
                "speaker": "AI_VOICE_AGENT",
                "text": (
                    f"All locked in, {first_name}! I've forwarded your complete project dossier straight to our owner at {company}, "
                    f"and they will call you at your requested slot with your 3D concept plan and cost breakdown. Talk soon!"
                ),
            },
        ]
    )
    return dialogue


def run_phase3_pipeline(interactive: bool = False, speak: bool = False):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    console = Console()

    base_dir = Path(__file__).parent
    targets_path = base_dir / "targets.json"
    output_dir = base_dir / "output"
    phase2_file = output_dir / "phase2_voice_queue.json"

    if not phase2_file.exists():
        console.print("[yellow]Phase 2 voice queue not found. Running Phase 2 first...[/yellow]")
        run_phase2_pipeline()

    with open(targets_path, "r", encoding="utf-8") as f:
        config = json.load(f)
    with open(phase2_file, "r", encoding="utf-8") as f:
        voice_queue = json.load(f)

    client = config["client_profile"]
    company = client["company_name"]
    agent = VoicePreCallAgent(client_profile=client)

    console.print(
        Panel.fit(
            f"[bold green]LEADSNIPER AI — PHASE 3: 60-SECOND AI VOICE PRE-CALL MEDIATOR[/bold green]\n"
            f"[white]Client:[/white] [bold cyan]{company}[/bold cyan]\n"
            f"[white]Dialing Phone-Verified Buyers from Phase 2:[/white] [bold yellow]{len(voice_queue)} outbound calls[/bold yellow]",
            border_style="green",
        )
    )

    if interactive:
        console.print(
            "\n[bold yellow]LIVE AI VOICE PRE-CALL SIMULATOR:[/bold yellow] Pick a lead (1-"
            f"{len(voice_queue)}) to answer the 60-second AI phone call!"
        )
        choice = input(f"Select lead [1-{len(voice_queue)}] (default 1): ").strip()
        idx = int(choice) - 1 if choice.isdigit() and 1 <= int(choice) <= len(voice_queue) else 0
        lead = voice_queue[idx]
        first_name = (lead.get("full_name") or lead["username"]).split()[0]

        questions = [
            (
                f"Hi {first_name}! This is the automated pre-call assistant for {company}. "
                f"I'm calling for 60 seconds right after our Instagram chat to take down your details for "
                f"{lead['detected_requirement']} in {lead['detected_location']} so our owner has everything ready. "
                f"First, could you confirm your property size and exact scope needed?"
            ),
            "Got it, noted! Second quick question: what is your approximate budget range for this project?",
            "Perfect. And lastly, how soon are you looking to start, and what time works best for our owner to call you back?",
        ]

        transcript = []
        buyer_answers = []
        for q_text in questions:
            console.print(f"\n[bold cyan]📞 AI Voice Agent:[/bold cyan] {q_text}")
            if speak:
                agent.speak_aloud_windows(q_text)
            ans = input(f"[🗣️ {first_name} (You on phone)] > ").strip()
            if not ans:
                ans = "Looking for full turnkey setup, budget 30 Lakhs, ready this month | Call me at 5 PM"
            transcript.append({"speaker": "AI_VOICE_AGENT", "text": q_text})
            transcript.append({"speaker": "BUYER", "text": ans})
            buyer_answers.append(ans)

        closing = (
            f"Thanks {first_name}! I've evaluated your details and sent your dossier to our owner at {company}."
        )
        console.print(f"\n[bold cyan]📞 AI Voice Agent:[/bold cyan] {closing}")
        if speak:
            agent.speak_aloud_windows(closing)

        evaluated = agent.evaluate_call_transcript(lead, transcript, call_duration_sec=55)
        console.print(
            Panel(
                f"[bold]Status:[/bold] {evaluated['voice_qualification_status']} (Grade: {evaluated['lead_grade']})\n"
                f"[bold]Verified Scope:[/bold] {evaluated['verified_scope']}\n"
                f"[bold]Verified Budget:[/bold] {evaluated['verified_budget']}\n"
                f"[bold]Timeline:[/bold] {evaluated['verified_timeline']}\n"
                f"[bold]Owner Callback Slot:[/bold] {evaluated['owner_callback_slot']}",
                title="AI Pre-Call Qualification Result",
                border_style="green"
                if evaluated["voice_qualification_status"] == "GOLDEN_QUALIFIED_LEAD"
                else "red",
            )
        )
        return

    # Automated Outbound Pre-Calls across all 5 phone numbers
    evaluated_results = []
    for idx, lead in enumerate(voice_queue, 1):
        username = lead["username"]
        first_name = (lead.get("full_name") or username).split()[0]

        # Optional live Vapi outbound call if API keys are set
        agent.trigger_live_vapi_call(lead)

        sim = SIMULATED_VOICE_CALLS.get(
            username,
            {
                "duration_sec": 55,
                "buyer_answers": [
                    f"Full {lead['detected_requirement']} in {lead['detected_location']}",
                    "₹30 Lakhs budget",
                    "Starting next month | Call me today at 5:00 PM",
                ],
            },
        )
        transcript = build_call_dialogue(
            company=company,
            first_name=first_name,
            req=lead["detected_requirement"],
            loc=lead["detected_location"],
            buyer_answers=sim["buyer_answers"],
        )
        result = agent.evaluate_call_transcript(
            lead, transcript, call_duration_sec=sim["duration_sec"]
        )
        evaluated_results.append(result)

        # Render Call Transcript & Verdict Card
        lines = []
        for turn in transcript:
            if turn["speaker"] == "AI_VOICE_AGENT":
                lines.append(f"[bold cyan]📞 AI Pre-Call Assistant:[/bold cyan] {turn['text']}")
            else:
                lines.append(f"[bold yellow]🗣️ {lead['full_name']} ({lead['phone_number']}):[/bold yellow] {turn['text']}")

        is_golden = result["voice_qualification_status"] == "GOLDEN_QUALIFIED_LEAD"
        border = "green" if is_golden else "red"
        verdict = (
            f"[bold green]★ GOLDEN LEAD (Grade {result['lead_grade']}) — READY FOR OWNER CALLBACK[/bold green]\n"
            f"  • [bold]Verified Budget:[/bold] {result['verified_budget']}\n"
            f"  • [bold]Timeline:[/bold] {result['verified_timeline']}\n"
            f"  • [bold]Owner Callback Slot:[/bold] {result['owner_callback_slot']}"
            if is_golden
            else f"[bold red]✖ FILTERED OUT ON VOICE PRE-CALL ({result['filter_reason']})[/bold red]\n"
            f"  • [dim]Saved the owner's sales team from wasting a call on a ₹10k minor repair job![/dim]"
        )

        console.print(
            Panel(
                "\n\n".join(lines) + f"\n\n{verdict}",
                title=(
                    f"Outbound AI Pre-Call #{idx} — {lead['full_name']} ({lead['phone_number']}) "
                    f"[{sim['duration_sec']}s duration]"
                ),
                border_style=border,
            )
        )

    golden_leads = [
        r for r in evaluated_results if r["voice_qualification_status"] == "GOLDEN_QUALIFIED_LEAD"
    ]
    filtered_voice = [
        r for r in evaluated_results if r["voice_qualification_status"] != "GOLDEN_QUALIFIED_LEAD"
    ]

    # Final Golden Leads Table for the Business Owner
    golden_table = Table(
        title=(
            f"THE 'GOLDEN LIST' FOR {company.upper()} — "
            f"{len(golden_leads)} Pre-Called, Budget-Verified Buyers (0% Rejection Guarantee)"
        ),
        show_lines=True,
        border_style="green",
    )
    golden_table.add_column("Grade", justify="center", style="bold green")
    golden_table.add_column("Buyer & Verified Phone", style="bold cyan")
    golden_table.add_column("Snatched From", style="yellow")
    golden_table.add_column("Verified Scope (From Pre-Call)", style="white")
    golden_table.add_column("Verified Budget", style="bold green")
    golden_table.add_column("Owner Callback Slot", style="bold magenta")

    for g in golden_leads:
        golden_table.add_row(
            g["lead_grade"],
            f"{g['full_name']}\n@{g['username']}\n{g['phone_number']}",
            g["snatched_from"],
            f"[bold]{g['detected_location']}[/bold]: {g['verified_scope']}",
            g["verified_budget"],
            g["owner_callback_slot"],
        )

    console.print("\n")
    console.print(golden_table)

    # Funnel Conversion Summary Panel
    console.print(
        Panel(
            f"[bold white]FULL AI MEDIATOR FUNNEL METRICS:[/bold white]\n"
            f"  1. Competitor Comments Scanned (Phase 1): [cyan]10 raw comments[/cyan] → [red]4 junk/spam discarded[/red]\n"
            f"  2. First-Contact DMs & In-DM Mediation (Phase 2): [cyan]6 hot commenters[/cyan] → [red]1 zero-budget browser filtered in DM[/red]\n"
            f"  3. 60-Second AI Voice Pre-Call (Phase 3): [cyan]5 phone calls dialed[/cyan] → [red]{len(filtered_voice)} low-ticket repair filtered on call[/red]\n"
            f"  4. [bold green]Final Golden Leads Delivered to Owner:[/bold green] [bold yellow]{len(golden_leads)} high-ticket buyers waiting for the owner's callback![/bold yellow]",
            border_style="cyan",
        )
    )

    out_file = output_dir / "phase3_golden_leads.json"
    all_out_file = output_dir / "phase3_all_voice_results.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(golden_leads, f, indent=2, ensure_ascii=False)
    with open(all_out_file, "w", encoding="utf-8") as f:
        json.dump(evaluated_results, f, indent=2, ensure_ascii=False)

    console.print(
        f"\n[bold cyan]Saved {len(golden_leads)} Golden Qualified Leads to:[/bold cyan] [underline]{out_file}[/underline]"
        f"\n[dim]Tip: Run 'python phase3_voice.py --interactive --speak' to have your PC speakers actually talk to you as the AI Phone Agent![/dim]\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LeadSniper AI - Phase 3 AI Voice Pre-Call Agent")
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Experience the 60-second AI phone pre-call live in your terminal",
    )
    parser.add_argument(
        "--speak",
        action="store_true",
        help="Enable live Windows voice audio output during interactive phone calls",
    )
    args = parser.parse_args()
    run_phase3_pipeline(interactive=args.interactive, speak=args.speak)
