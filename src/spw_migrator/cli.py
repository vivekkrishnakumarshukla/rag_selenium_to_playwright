from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.table import Table

from .config import load_settings
from .logging_setup import console, setup_logging
from .migrator import MigrationAgent
from .scanner import scan_project, test_folders
from .mapping import write_mapping_csv
from .writer import write_summary

app = typer.Typer(help="Selenium Java to Playwright TypeScript RAG migrator")


def _agent(selenium_root: Path, target_root: Path | None, workspace: Path, env_file: Optional[Path]) -> MigrationAgent:
    settings = load_settings(env_file)
    setup_logging(workspace, settings.log_level)
    return MigrationAgent(
        selenium_root=selenium_root.resolve(),
        target_root=(target_root or Path("playwright-ts-output")).resolve(),
        workspace=workspace.resolve(),
        settings=settings,
    )


@app.command()
def analyze(
    selenium_root: Path = typer.Option(..., exists=True, file_okay=False, help="Root of Selenium Java project"),
    workspace: Path = typer.Option(Path("migration-workspace"), help="Migration workspace for reports/index/logs"),
    env_file: Optional[Path] = typer.Option(None, help="Optional .env path"),
):
    """Analyze Selenium structure and create reports."""
    agent = _agent(selenium_root, None, workspace, env_file)
    files = agent.analyze()
    folders = test_folders(files)
    console.print(f"[green]Analysis complete.[/green] Files: {len(files)}")
    console.print(f"Test folders: {', '.join(folders) if folders else 'none found'}")


@app.command("create-target")
def create_target(
    selenium_root: Path = typer.Option(..., exists=True, file_okay=False),
    target_root: Path = typer.Option(..., help="Output Playwright TypeScript project root"),
    workspace: Path = typer.Option(Path("migration-workspace")),
    env_file: Optional[Path] = typer.Option(None),
):
    """Create Playwright TypeScript framework shell."""
    agent = _agent(selenium_root, target_root, workspace, env_file)
    agent.create_target()
    console.print(f"[green]Created target framework:[/green] {target_root}")


@app.command("migrate-main")
def migrate_main(
    selenium_root: Path = typer.Option(..., exists=True, file_okay=False),
    target_root: Path = typer.Option(...),
    workspace: Path = typer.Option(Path("migration-workspace")),
    env_file: Optional[Path] = typer.Option(None),
):
    """Migrate src/main/java and src/main/resources first."""
    agent = _agent(selenium_root, target_root, workspace, env_file)
    if not target_root.exists():
        agent.create_target()
    files = agent.analyze()
    index = agent.build_index(files)
    agent.migrate_main(files, index)
    agent.copy_test_resources(files)
    console.print("[green]src/main migration complete.[/green]")


@app.command("list-test-folders")
def list_test_folders(
    selenium_root: Path = typer.Option(..., exists=True, file_okay=False),
):
    """List available Selenium test domain folders."""
    files = scan_project(selenium_root)
    folders = test_folders(files)
    table = Table(title="Selenium test folders")
    table.add_column("Folder")
    table.add_column("Java files")
    for folder in folders:
        count = len([f for f in files if f.kind == "test" and f.folder == folder])
        table.add_row(folder, str(count))
    console.print(table)


@app.command("migrate-tests")
def migrate_tests(
    selenium_root: Path = typer.Option(..., exists=True, file_okay=False),
    target_root: Path = typer.Option(...),
    workspace: Path = typer.Option(Path("migration-workspace")),
    folder: str = typer.Option(..., help="Folder under src/test/java/.../tests, e.g. payment, customer, or ALL"),
    env_file: Optional[Path] = typer.Option(None),
):
    """Migrate all Java tests inside a selected Selenium test folder."""
    agent = _agent(selenium_root, target_root, workspace, env_file)
    if not target_root.exists():
        agent.create_target()
    files = agent.analyze()
    index = agent.build_index(files)
    agent.migrate_tests(folder, files, index)
    console.print(f"[green]Test migration complete for folder:[/green] {folder}")


@app.command()
def migrate(
    selenium_root: Path = typer.Option(..., exists=True, file_okay=False),
    target_root: Path = typer.Option(...),
    workspace: Path = typer.Option(Path("migration-workspace")),
    folder: str = typer.Option(..., help="Test folder to migrate after src/main, e.g. payment or ALL"),
    env_file: Optional[Path] = typer.Option(None),
):
    """Create target, analyze, index, migrate src/main, copy resources, then migrate a selected test folder."""
    agent = _agent(selenium_root, target_root, workspace, env_file)
    agent.create_target()
    files = agent.analyze()
    index = agent.build_index(files)
    main_rows = agent.migrate_main(files, index)
    resource_rows = agent.copy_test_resources(files)
    test_rows = agent.migrate_tests(folder, files, index)
    all_rows = main_rows + resource_rows + test_rows
    write_mapping_csv(all_rows, workspace)
    write_summary(workspace, all_rows)
    console.print("[bold green]End-to-end migration complete.[/bold green]")


@app.command()
def verify(
    target_root: Path = typer.Option(..., exists=True, file_okay=False),
    workspace: Path = typer.Option(Path("migration-workspace")),
):
    """Verify mapped target files exist after migration."""
    import csv
    mapping = workspace / "reports" / "file_mapping.csv"
    if not mapping.exists():
        raise typer.BadParameter(f"Mapping file not found: {mapping}")
    missing = []
    total = 0
    with mapping.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            total += 1
            target = target_root / row["target_path"]
            if row.get("status") == "migrated" and not target.exists():
                missing.append(row["target_path"])
    if missing:
        console.print("[red]Missing mapped target files:[/red]")
        for item in missing:
            console.print(f" - {item}")
        raise typer.Exit(code=1)
    console.print(f"[green]Verification passed.[/green] {total} mapped files checked.")


if __name__ == "__main__":
    app()
