from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from app.tools.detector.detect import detect

app = typer.Typer(add_completion=False)
console = Console()


@app.command()
def run(repo_path: str = typer.Argument(..., help="Path to the repo to scan")):
    """Detect stack + coverage, then (once wired in) plan, generate, run, and critique tests."""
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
        f"\n[bold]{result.total_files_needing_tests()}[/bold] file(s) need tests written."
    )
    console.print("[dim]Planner, specialist agents, execute, and critic aren't wired in yet.[/dim]")


if __name__ == "__main__":
    app()
