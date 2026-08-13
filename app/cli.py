from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from app.graph.build import run_graph
from app.models import TaskPlan, TaskStatus
from app.tools.detector.detect import detect

app = typer.Typer(add_completion=False)
console = Console()


def _print_plan_preview(plan: TaskPlan) -> None:
    table = Table(title="Planned tasks")
    table.add_column("ID")
    table.add_column("File")
    table.add_column("Language")
    table.add_column("Agent")
    for t in plan.tasks:
        table.add_row(str(t.id), t.file, t.language, t.agent)
    console.print(table)

def _user_permission_to_continue() -> bool:
    """Ask the user if they want to continue with the plan."""
    console.print(
        "\n[bold]Do you want to continue with the above plan?[/bold] "
        "[dim](y/n, default: y)[/dim]"
    )
    response = input().strip().lower()
    return response in ("", "y", "yes")

@app.command()
def run(
    repo_path: str = typer.Argument(..., help="Path to the repo to scan"),
    output_dir: str = typer.Option(
        "testgen",
        "--output-dir",
        "-o",
        help="Folder (relative to repo_path) generated tests are written into, "
        "mirroring the source tree.",
    ),
):
    """Detect stack + coverage, then plan, generate, run, and critique tests."""
    result = detect(repo_path)

    if not result.languages:
        console.print("[yellow]No supported languages detected in this repo.[/yellow]")
        raise typer.Exit(code=1)

    for lang, info in result.languages.items():
        table = Table(title=f"{lang} ({info.framework})")
        table.add_column("File")
        table.add_column("Coverage")
        for f in info.files:
            table.add_row(f.path, f.coverage.value)
        console.print(table)

    console.print(
        f"\n[bold]{result.total_files_needing_tests()}[/bold] file(s) need tests written "
        f"(output: [cyan]{output_dir}/[/cyan]).\n"
    )


    final_state = run_graph(
        repo_path,
        output_dir,
        on_plan_ready=_print_plan_preview,
        on_user_permission_to_continue=_user_permission_to_continue,
    )

    if final_state["status"] == "cancelled":
        console.print("\n[yellow]Cancelled — no tests were generated.[/yellow]")
        raise typer.Exit(code=0)

    tasks = final_state["plan"]["tasks"]

    summary_table = Table(title="Final task status")
    summary_table.add_column("File")
    summary_table.add_column("Status")
    summary_table.add_column("Notes")
    for t in tasks:
        summary_table.add_row(t["file"], t["status"], t.get("notes") or "")
    console.print(summary_table)

    done = sum(1 for t in tasks if t["status"] == TaskStatus.DONE.value)
    needs_review = sum(1 for t in tasks if t["status"] == TaskStatus.NEEDS_REVIEW.value)
    blocked = sum(1 for t in tasks if t["status"] == TaskStatus.BLOCKED.value)
    skipped = sum(1 for t in tasks if t["status"] == TaskStatus.SKIPPED_ENV_ERROR.value)

    console.print(
        f"\n[green]{done} passing[/green]  "
        f"[yellow]{needs_review} needs review (possible bugs found)[/yellow]  "
        f"[red]{blocked} blocked[/red]  "
        f"[dim]{skipped} skipped (environment errors)[/dim]"
    )


if __name__ == "__main__":
    app()
