import os
import sys
import time
import json
from pathlib import Path
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from scraper import CompetitorCommentScraper
from classifier import LeadIntentClassifier


def run_phase1_pipeline():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    console = Console()

    base_dir = Path(__file__).parent
    targets_path = base_dir / "targets.json"
    output_dir = base_dir / "output"
    output_dir.mkdir(exist_ok=True)

    with open(targets_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    client = config["client_profile"]
    competitors = config["competitors"]
    min_score = config.get("filter_settings", {}).get("min_intent_score", 7)

    console.print(
        Panel.fit(
            f"[bold cyan]LEADSNIPER AI — PHASE 1: COMPETITOR COMMENT RADAR[/bold cyan]\n"
            f"[white]Client:[/white] [bold green]{client['company_name']}[/bold green] ({client['niche']})\n"
            f"[white]Monitoring Competitors:[/white] [yellow]{', '.join('@' + c['handle'].strip() for c in competitors)}[/yellow]",
            border_style="cyan",
        )
    )

    # 1. Scrape Competitor Comments
    scraper = CompetitorCommentScraper()
    raw_comments = scraper.fetch_comments(competitors)
    console.print(f"\n[bold]1. Scraped [cyan]{len(raw_comments)}[/cyan] recent comments from competitor posts.[/bold]")

    # 2. Classify Intent & Generate DM Hooks
    classifier = LeadIntentClassifier(client_profile=client)
    analyzed = []
    for item in raw_comments:
        analyzed.append(classifier.analyze_comment(item))
        time.sleep(0.8)  # Gentle pacing to respect API rate limits

    hot_leads = [item for item in analyzed if item["intent_score"] >= min_score]
    discarded = [item for item in analyzed if item["intent_score"] < min_score]

    # 3. Show Discarded Noise Summary
    noise_table = Table(title=f"Discarded Noise & Junk ({len(discarded)} filtered out)", show_lines=False)
    noise_table.add_column("User", style="dim")
    noise_table.add_column("Competitor", style="dim")
    noise_table.add_column("Raw Comment", style="dim")
    noise_table.add_column("Score", justify="center", style="red")
    noise_table.add_column("Reason Discarded", style="dim")

    for d in discarded:
        noise_table.add_row(
            f"@{d['commenter_username']}",
            f"@{d['competitor_handle']}",
            d["comment_text"][:55] + ("..." if len(d["comment_text"]) > 55 else ""),
            f"{d['intent_score']}/10",
            d["reasoning"],
        )
    console.print(noise_table)

    # 4. Show Captured High-Intent Leads
    lead_table = Table(
        title=f"SNATCHED HIGH-INTENT BUYERS ({len(hot_leads)} Ready for Phase 2 DM)",
        show_lines=True,
        border_style="green",
    )
    lead_table.add_column("Buyer Handle", style="bold green")
    lead_table.add_column("Snatched From", style="yellow")
    lead_table.add_column("Score / Urgency", justify="center", style="bold cyan")
    lead_table.add_column("Location & Requirement", style="white")
    lead_table.add_column("Original Buying Comment", style="italic")

    for lead in hot_leads:
        lead_table.add_row(
            f"@{lead['commenter_username']}\n({lead.get('commenter_full_name') or 'Prospect'})",
            f"@{lead['competitor_handle']}",
            f"{lead['intent_score']}/10\n[{lead['urgency_level']}]",
            f"[bold]{lead['detected_location']}[/bold]\n{lead['detected_requirement']}",
            lead["comment_text"],
        )
    console.print("\n")
    console.print(lead_table)

    # 5. Print Ready-to-Send Classy DM Hooks
    console.print("\n[bold green]GENERATED CLASSY FIRST-CONTACT DMs (Ready for Phase 2 Mediator):[/bold green]")
    for idx, lead in enumerate(hot_leads, 1):
        console.print(
            Panel(
                f"[bold yellow]To:[/bold yellow] @{lead['commenter_username']} (Snatched from @{lead['competitor_handle']})\n"
                f"[bold cyan]Intent Category:[/bold cyan] {lead['intent_category']} | [bold cyan]Score:[/bold cyan] {lead['intent_score']}/10\n\n"
                f"[bold white]DM Message:[/bold white]\n\"{lead['dm_hook']}\"",
                title=f"Hot Lead #{idx}",
                border_style="green",
            )
        )

    # 6. Save output JSON for Phase 2 and Web UI
    out_file = output_dir / "phase1_hot_leads.json"
    all_out_file = output_dir / "phase1_all_comments.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(hot_leads, f, indent=2, ensure_ascii=False)
    with open(all_out_file, "w", encoding="utf-8") as f:
        json.dump(analyzed, f, indent=2, ensure_ascii=False)

    console.print(
        f"\n[bold cyan]Saved {len(hot_leads)} qualified buyer leads to:[/bold cyan] [underline]{out_file}[/underline]\n"
    )


if __name__ == "__main__":
    run_phase1_pipeline()
