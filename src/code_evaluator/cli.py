"""Command-line interface for code evaluation."""

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
)
from rich.status import Status
from rich.table import Table

from code_evaluator.config import load_config
from code_evaluator.evaluator import CodeEvaluator
from code_evaluator.types import EvaluationConfig, EvaluationResult

console = Console()


class ProgressHandler:
    """Handler for displaying progress updates."""

    def __init__(self, show_spinner: bool = True) -> None:
        """Initialize the progress handler.

        Args:
            show_spinner: Whether to show a spinner for status updates
        """
        self.show_spinner = show_spinner
        self._status: Status | None = None
        self._current_message = ""

    def update(self, message: str) -> None:
        """Update the progress message.

        Args:
            message: New progress message to display
        """
        self._current_message = message
        if self.show_spinner:
            if self._status is None:
                self._status = Status(message, console=console)
                self._status.start()
            else:
                self._status.update(message)
        else:
            console.print(f"[dim]{message}[/dim]")

    def stop(self) -> None:
        """Stop the progress display."""
        if self._status:
            self._status.stop()
            self._status = None


# Directories to skip when scanning
EXCLUDE_DIRS = {
    ".venv",
    "venv",
    "virtualenv",
    "__pycache__",
    ".git",
    ".tox",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "build",
    "dist",
    ".eggs",
    "*.egg-info",
}


def find_code_files(directory: Path) -> list[Path]:
    """Find all Python files in a directory recursively, excluding cache/build dirs."""
    files = []
    for path in directory.rglob("*.py"):
        if any(part in EXCLUDE_DIRS for part in path.parts):
            continue
        files.append(path)
    return sorted(files)


def print_result(result: EvaluationResult, show_full: bool = True) -> None:
    """Print evaluation results in a formatted way."""
    # Overall score
    score_color = "green" if result.passed else "yellow" if result.score >= 5 else "red"
    console.print(
        Panel(
            f"[bold {score_color}]Score: {result.score:.1f}/10[/bold {score_color}]",
            title="Overall Evaluation",
            title_align="left",
        )
    )

    if not show_full:
        return

    # Dimension breakdown
    if result.dimensions:
        table = Table(title="Dimension Breakdown", show_header=True, header_style="bold")
        table.add_column("Dimension", style="cyan")
        table.add_column("Score", justify="right")
        table.add_column("Feedback")

        dimension_feedback = {d.name: d.feedback for d in result.dimension_details}

        for dim_name, score in result.dimensions.items():
            score_color = "green" if score >= 8 else "yellow" if score >= 6 else "red"
            table.add_row(
                dim_name.title(),
                f"[{score_color}]{score:.1f}[/{score_color}]",
                dimension_feedback.get(dim_name, ""),
            )

        console.print(table)

    # Feedback
    if result.feedback:
        console.print(Panel(result.feedback, title="Feedback", title_align="left"))

    # Suggestions
    if result.suggestions:
        console.print("\n[bold]Suggestions:[/bold]")
        for i, suggestion in enumerate(result.suggestions, 1):
            console.print(f"  {i}. {suggestion}")


def evaluate_path(
    path: Path,
    context: str,
    config: EvaluationConfig,
    refine: bool = False,
    max_iterations: int | None = None,
) -> int:
    """Evaluate or refine a file or directory."""
    if not path.exists():
        console.print(f"[red]Error: Path not found: {path}[/red]")
        return 1

    # Progress handler for single file operations
    progress = ProgressHandler()

    def progress_callback(message: str) -> None:
        """Callback for progress updates from evaluator."""
        progress.update(message)

    evaluator = CodeEvaluator(config=config, progress_callback=progress_callback)

    # Single file
    if path.is_file():
        file_label = path.name
        code = path.read_text()
        if refine:
            result = evaluator.refine(
                initial_code=code,
                context=context,
                max_iterations=max_iterations,
                file_label=file_label,
            )

            progress.stop()

            # Write improved code back to file
            path.write_text(result.final_code)

            console.print(
                Panel(
                    f"[bold]Improved from {result.initial_score:.1f} to "
                    f"{result.final_score:.1f}[/bold]\n"
                    f"Iterations: {result.iterations}\n"
                    f"Converged: {result.converged}\n"
                    f"[green]✓ Changes written to {path}[/green]",
                    title="Refinement Result",
                    title_align="left",
                )
            )
            return 0 if result.converged else 1
        else:
            result = evaluator.evaluate(code=code, context=context, file_label=file_label)
            progress.stop()
            print_result(result)
            return 0 if result.passed else 1

    # Directory
    if refine:
        # Refine each file in directory
        code_files = find_code_files(path)
        if not code_files:
            console.print(f"[yellow]No code files found in {path}[/yellow]")
            return 0

        console.print(f"[cyan]Refining {len(code_files)} files[/cyan]")

        results = []
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress_bar:
            task = progress_bar.add_task("Refining files...", total=len(code_files))

            for file_path in code_files:
                rel_path = str(file_path.relative_to(path))
                progress_bar.update(task, description=f"Refining [cyan]{rel_path}[/cyan]...")

                try:
                    code = file_path.read_text()

                    def file_progress_callback(message: str) -> None:
                        """Callback showing file-specific progress."""
                        progress_bar.update(task, description=f"[cyan]{rel_path}[/cyan]: {message}")

                    evaluator.set_progress_callback(file_progress_callback)

                    result = evaluator.refine(
                        initial_code=code,
                        context=context,
                        max_iterations=max_iterations,
                        file_label=rel_path,
                    )
                    # Write improved code back to file
                    file_path.write_text(result.final_code)
                    results.append((file_path, result))
                except Exception as e:
                    console.print(f"\n[red]Error refining {file_path}: {e}[/red]")
                    results.append((file_path, None))

                progress_bar.update(task, advance=1)

        # Summary
        console.print("\n")
        console.print(Panel.fit("[bold]Refinement Summary[/bold]"))

        for file_path, result in results:
            rel_path = file_path.relative_to(path)
            if result is None:
                console.print(f"  [red]✗[/red] {rel_path} - [red]Error[/red]")
            else:
                status = "[green]✓[/green]" if result.converged else "[yellow]~[/yellow]"
                console.print(
                    f"  {status} {rel_path} - {result.initial_score:.1f} → {result.final_score:.1f}"
                )

        return 0 if all(r.converged for _, r in results if r) else 1

    else:
        # Evaluate directory
        code_files = find_code_files(path)
        if not code_files:
            console.print(f"[yellow]No code files found in {path}[/yellow]")
            return 0

        console.print(f"[cyan]Evaluating {len(code_files)} files[/cyan]")

        results = []
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress_bar:
            task = progress_bar.add_task("Evaluating files...", total=len(code_files))

            for file_path in code_files:
                rel_path = str(file_path.relative_to(path))
                progress_bar.update(task, description=f"Evaluating [cyan]{rel_path}[/cyan]...")

                try:
                    code = file_path.read_text()

                    def file_progress_callback(message: str) -> None:
                        """Callback showing file-specific progress."""
                        progress_bar.update(task, description=f"[cyan]{rel_path}[/cyan]: {message}")

                    evaluator.set_progress_callback(file_progress_callback)

                    result = evaluator.evaluate(
                        code=code,
                        context=context,
                        file_label=rel_path,
                    )
                    results.append((file_path, result))
                except Exception as e:
                    console.print(f"\n[red]Error evaluating {file_path}: {e}[/red]")
                    results.append((file_path, None))

                progress_bar.update(task, advance=1)

        # Summary
        console.print("\n")
        console.print(Panel.fit("[bold]Evaluation Summary[/bold]"))

        valid_results = [r for _, r in results if r is not None]
        if valid_results:
            avg_score = sum(r.score for r in valid_results) / len(valid_results)
            passed = sum(1 for r in valid_results if r.passed)
            failed = len(valid_results) - passed

            table = Table(title="Statistics", show_header=True)
            table.add_column("Metric", style="cyan")
            table.add_column("Value", justify="right")

            table.add_row("Total Files", str(len(code_files)))
            table.add_row("Passed", f"[green]{passed}[/green]")
            table.add_row("Failed", f"[red]{failed}[/red]")
            table.add_row("Average Score", f"{avg_score:.1f}/10")

            console.print(table)

        console.print("\n[bold]Results:[/bold]\n")

        for file_path, result in results:
            rel_path = file_path.relative_to(path)
            if result is None:
                console.print(f"  [red]✗[/red] {rel_path} - [red]Error[/red]")
            else:
                status = "[green]✓[/green]" if result.passed else "[red]✗[/red]"
                score_color = (
                    "green" if result.score >= 8 else "yellow" if result.score >= 6 else "red"
                )
                console.print(
                    f"  {status} {rel_path} - [{score_color}]{result.score:.1f}/10[/{score_color}]"
                )

        # Show full feedback for failed files
        failed_results = [(f, r) for f, r in results if r and not r.passed]
        if failed_results:
            console.print("\n[bold]Failed Files Details:[/bold]\n")
            for file_path, result in failed_results:
                rel_path = file_path.relative_to(path)
                console.print(f"[yellow]File: {rel_path}[/yellow]")
                console.print(f"  Score: {result.score:.1f}/10")
                if result.feedback:
                    console.print(f"  Feedback: {result.feedback}")
                console.print()

        return 0 if all(r.passed for _, r in results if r) else 1


def main() -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Code Evaluator - Evaluate and improve code quality using AI",
    )

    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="File or directory to evaluate (default: current directory)",
    )
    parser.add_argument(
        "--context",
        "-c",
        default="",
        help="Additional context about the code",
    )
    parser.add_argument(
        "--refine",
        action="store_true",
        help="Iteratively refine code instead of just evaluating",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=None,
        help="Maximum refinement iterations (default: 5)",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Passing score threshold (default: from config or 8.0)",
    )

    args = parser.parse_args()

    path = Path(args.path)

    # Load config
    config = load_config(threshold=args.threshold)

    return evaluate_path(
        path=path,
        context=args.context,
        config=config,
        refine=args.refine,
        max_iterations=args.max_iterations,
    )


if __name__ == "__main__":
    sys.exit(main())
