"""Command-line interface for code evaluation."""

import argparse
import json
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
from rich.table import Table

from code_evaluator.config import load_config
from code_evaluator.evaluator import CodeEvaluator
from code_evaluator.types import EvaluationConfig, EvaluationResult

console = Console()


def result_to_dict(file_path: Path, result: EvaluationResult | None) -> dict[str, object]:
    """Convert an evaluation result to a dictionary for JSON output.

    Args:
        file_path: Path to the evaluated file
        result: Evaluation result (None if error occurred)

    Returns:
        Dictionary representation of the result
    """
    if result is None:
        return {
            "file": str(file_path),
            "error": "Evaluation failed",
        }

    return {
        "file": str(file_path),
        "score": result.score,
        "passed": result.passed,
        "dimensions": {
            name: {"score": details.score, "feedback": details.feedback}
            for name, details in zip(result.dimensions.keys(), result.dimension_details)
        },
        "feedback": result.feedback,
        "suggestions": result.suggestions,
    }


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


def _print_json_summary(
    code_files: list[Path],
    results: list[tuple[Path, EvaluationResult | None]],
) -> None:
    """Print JSON-formatted evaluation summary.

    Args:
        code_files: List of all evaluated files
        results: List of (file_path, result) tuples
    """
    valid_results = [r for _, r in results if r is not None]
    avg_score = sum(r.score for r in valid_results) / len(valid_results) if valid_results else 0
    passed = sum(1 for r in valid_results if r.passed)
    failed = len(valid_results) - passed

    output = {
        "summary": {
            "total_files": len(code_files),
            "passed": passed,
            "failed": failed,
            "average_score": round(avg_score, 2),
        },
        "results": [result_to_dict(fp, r) for fp, r in results],
    }
    print(json.dumps(output, indent=2))


def _print_human_summary(
    path: Path,
    code_files: list[Path],
    results: list[tuple[Path, EvaluationResult | None]],
    threshold: float,
    verbose: bool = False,
) -> None:
    """Print human-readable evaluation summary.

    Args:
        path: Root path for evaluation
        code_files: List of all evaluated files
        results: List of (file_path, result) tuples
        threshold: The threshold used for evaluation
        verbose: If True, show detailed feedback for all files
    """
    console.print("\n")
    console.print(Panel.fit("[bold]Evaluation Summary[/bold]"))

    valid_results = [r for _, r in results if r is not None]
    if valid_results:
        avg_score = sum(r.score for r in valid_results) / len(valid_results)
        passed = sum(1 for r in valid_results if r.passed)
        failed = len(valid_results) - passed

        table = Table(title="Statistics", show_header=True)
        table.add_column("Item", style="cyan")
        table.add_column("Value", justify="right")

        table.add_row("Total Files", str(len(code_files)))
        table.add_row("Threshold", f"{threshold:.1f}/10")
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
            score_color = "green" if result.score >= 8 else "yellow" if result.score >= 6 else "red"
            console.print(
                f"  {status} {rel_path} - [{score_color}]{result.score:.1f}/10[/{score_color}]"
            )

    # Show full feedback for failed files, or all files if verbose
    if verbose:
        detailed_results = [(f, r) for f, r in results if r]
        console.print("\n[bold]Detailed Results:[/bold]\n")
    else:
        detailed_results = [(f, r) for f, r in results if r and not r.passed]
        if detailed_results:
            console.print("\n[bold]Failed Files Details:[/bold]\n")

    for file_path, result in detailed_results:
        rel_path = file_path.relative_to(path)
        status_color = "green" if result.passed else "yellow"
        console.print(f"[{status_color}]File: {rel_path}[/{status_color}]")
        console.print(f"  Score: {result.score:.1f}/10")

        # Show dimension scores
        if result.dimensions:
            console.print("  Dimensions:")
            for dim, score in result.dimensions.items():
                color = "green" if score >= 8 else "yellow" if score >= 6 else "red"
                console.print(f"    [{color}]{dim}:[/] {score:.1f}/10")

        if result.feedback:
            console.print(f"  Feedback: {result.feedback}")

        if result.suggestions:
            console.print("  Suggestions:")
            for suggestion in result.suggestions:
                console.print(f"    • {suggestion}")

        console.print()


def evaluate_path(
    path: Path,
    context: str,
    config: EvaluationConfig,
    json_output: bool = False,
    verbose: bool = False,
) -> int:
    """Evaluate a file or directory."""
    if not path.exists():
        if json_output:
            print(json.dumps({"error": f"Path not found: {path}"}))
        else:
            console.print(f"[red]Error: Path not found: {path}[/red]")
        return 1

    evaluator = CodeEvaluator(config=config)

    # Single file
    if path.is_file():
        file_label = path.name
        code = path.read_text(encoding="utf-8")
        result = evaluator.evaluate(code=code, context=context, file_label=file_label)
        if json_output:
            output = result_to_dict(path, result)
            print(json.dumps(output, indent=2))
        else:
            print_result(result, show_full=verbose)
            if verbose:
                console.print(f"\n[dim]Threshold: {config.threshold:.1f}/10[/dim]")
        return 0 if result.passed else 1

    # Directory
    code_files = find_code_files(path)
    if not code_files:
        if json_output:
            print(
                json.dumps(
                    {
                        "summary": {"total_files": 0, "passed": 0, "failed": 0, "average_score": 0},
                        "results": [],
                    }
                )
            )
        else:
            console.print(f"[yellow]No code files found in {path}[/yellow]")
        return 0

    if not json_output:
        console.print(f"[cyan]Evaluating {len(code_files)} files[/cyan]")

    results = []

    if json_output:
        # Simple loop for JSON output (no progress bar)
        for file_path in code_files:
            rel_path = str(file_path.relative_to(path))

            try:
                code = file_path.read_text(encoding="utf-8")
                result = evaluator.evaluate(
                    code=code,
                    context=context,
                    file_label=rel_path,
                )
                results.append((file_path, result))
            except Exception:
                results.append((file_path, None))
    else:
        # With progress bar for human output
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
                    code = file_path.read_text(encoding="utf-8")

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

    # Output results
    if json_output:
        _print_json_summary(code_files, results)
    else:
        _print_human_summary(path, code_files, results, threshold=config.threshold, verbose=verbose)

    return 0 if all(r.passed for _, r in results if r) else 1


def main() -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Code Evaluator - Evaluate code quality using AI",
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
        "--threshold",
        type=float,
        default=None,
        help="Passing score threshold (default: from config or 8.0)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results in JSON format (useful for CI/CD and agents)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Show detailed feedback for all files, including dimension scores",
    )

    args = parser.parse_args()

    path = Path(args.path)

    # Load config
    config = load_config(threshold=args.threshold)

    return evaluate_path(
        path=path,
        context=args.context,
        config=config,
        json_output=args.json,
        verbose=args.verbose,
    )


if __name__ == "__main__":
    sys.exit(main())
