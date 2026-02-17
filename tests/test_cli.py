"""Tests for CLI functionality."""

import json
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock, patch

import pytest

from code_evaluator.cli import (
    find_code_files,
    main,
    print_result,
    result_to_dict,
)


class TestFindCodeFiles:
    """Tests for find_code_files function."""

    def test_finds_python_files(self, tmp_path: Path) -> None:
        """Test finding Python files in directory."""
        (tmp_path / "test1.py").write_text("print('test')")
        (tmp_path / "test2.py").write_text("x = 1")
        (tmp_path / "subdir").mkdir()
        (tmp_path / "subdir" / "test3.py").write_text("y = 2")

        files = find_code_files(tmp_path)
        assert len(files) == 3
        assert all(f.suffix == ".py" for f in files)

    def test_excludes_cache_directories(self, tmp_path: Path) -> None:
        """Test that cache directories are excluded."""
        (tmp_path / "test.py").write_text("x = 1")
        (tmp_path / ".venv").mkdir()
        (tmp_path / ".venv" / "test2.py").write_text("y = 2")
        (tmp_path / "__pycache__").mkdir()
        (tmp_path / "__pycache__" / "test3.py").write_text("z = 3")

        files = find_code_files(tmp_path)
        assert len(files) == 1
        assert files[0].name == "test.py"

    def test_returns_sorted_files(self, tmp_path: Path) -> None:
        """Test that files are returned in sorted order."""
        (tmp_path / "z.py").write_text("")
        (tmp_path / "a.py").write_text("")
        (tmp_path / "m.py").write_text("")

        files = find_code_files(tmp_path)
        names = [f.name for f in files]
        assert names == ["a.py", "m.py", "z.py"]

    def test_returns_empty_list_for_empty_directory(self, tmp_path: Path) -> None:
        """Test that empty directory returns empty list."""
        files = find_code_files(tmp_path)
        assert files == []

    def test_excludes_all_specified_directories(self, tmp_path: Path) -> None:
        """Test that all directories in EXCLUDE_DIRS are excluded."""
        # Create some of the excluded directories
        for dirname in ["venv", ".pytest_cache", ".ruff_cache", "build"]:
            dir_path = tmp_path / dirname
            dir_path.mkdir()
            (dir_path / "test.py").write_text("x = 1")

        # Create a file that should be found
        (tmp_path / "main.py").write_text("print('main')")

        files = find_code_files(tmp_path)
        assert len(files) == 1
        assert files[0].name == "main.py"


class TestResultToDict:
    """Tests for result_to_dict function."""

    def test_convert_successful_result(self, tmp_path: Path) -> None:
        """Test converting a successful evaluation result."""
        from code_evaluator.types import DimensionScore, EvaluationResult

        result = EvaluationResult(
            score=8.5,
            feedback="Good code",
            suggestions=["Add type hints"],
            passed=True,
            dimensions={"correctness": 9.0, "style": 8.0},
            dimension_details=[
                DimensionScore(name="correctness", score=9.0, feedback="Great"),
                DimensionScore(name="style", score=8.0, feedback="Good"),
            ],
        )

        output = result_to_dict(tmp_path / "test.py", result)

        assert output["file"] == str(tmp_path / "test.py")
        assert output["score"] == 8.5
        assert output["passed"] is True
        assert output["feedback"] == "Good code"
        assert output["suggestions"] == ["Add type hints"]
        assert "dimensions" in output
        dimensions = cast(dict[str, Any], output["dimensions"])
        assert dimensions["correctness"]["score"] == 9.0

    def test_convert_failed_result(self, tmp_path: Path) -> None:
        """Test converting a failed evaluation (None result)."""
        output = result_to_dict(tmp_path / "test.py", None)

        assert output["file"] == str(tmp_path / "test.py")
        assert output["error"] == "Evaluation failed"


class TestPrintResult:
    """Tests for print_result function."""

    def test_print_result_does_not_crash(self, capsys: pytest.CaptureFixture) -> None:
        """Test that print_result doesn't crash."""
        from code_evaluator.types import DimensionScore, EvaluationResult

        result = EvaluationResult(
            score=7.5,
            feedback="Test feedback",
            suggestions=["Improve X", "Fix Y"],
            passed=False,
            dimensions={"correctness": 8.0, "style": 7.0},
            dimension_details=[
                DimensionScore(name="correctness", score=8.0, feedback="Good"),
                DimensionScore(name="style", score=7.0, feedback="Okay"),
            ],
        )

        print_result(result)
        captured = capsys.readouterr()
        # Just verify it printed something
        assert len(captured.out) > 0

    def test_print_result_without_full_output(self, capsys: pytest.CaptureFixture) -> None:
        """Test print_result with show_full=False."""
        from code_evaluator.types import EvaluationResult

        result = EvaluationResult(
            score=8.0,
            feedback="Test",
            passed=True,
        )

        print_result(result, show_full=False)
        captured = capsys.readouterr()
        # Should still print the score panel
        assert "Score:" in captured.out


class TestMain:
    """Tests for main CLI entry point."""

    @patch("code_evaluator.cli.find_code_files")
    @patch("code_evaluator.cli.load_config")
    def test_main_evaluate_current_directory(
        self,
        mock_load_config: MagicMock,
        mock_find_files: MagicMock,
        tmp_path: Path,
    ) -> None:
        """Test evaluating current directory."""
        from code_evaluator.types import EvaluationConfig

        mock_find_files.return_value = []
        mock_load_config.return_value = EvaluationConfig()

        with (
            patch("code_evaluator.cli.Path.cwd", return_value=tmp_path),
            patch("code_evaluator.cli.sys.argv", ["code-eval"]),
        ):
            exit_code = main()

        # Should succeed even with no files
        assert exit_code == 0

    @patch("sys.argv", ["code-eval", "--help"])
    def test_main_help(self, capsys: pytest.CaptureFixture) -> None:
        """Test --help flag."""
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 0

    def test_json_output_format(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture,
    ) -> None:
        """Test --json output format via evaluate_path."""
        from code_evaluator.cli import evaluate_path
        from code_evaluator.types import EvaluationConfig

        # Create a test file
        test_file = tmp_path / "test.py"
        test_file.write_text("x = 1")

        config = EvaluationConfig()

        with patch("code_evaluator.cli.CodeEvaluator") as mock_evaluator_class:
            mock_result = MagicMock()
            mock_result.score = 8.5
            mock_result.passed = True
            mock_result.feedback = "Good"
            mock_result.suggestions = []
            mock_result.dimensions = {}
            mock_result.dimension_details = []

            mock_evaluator = MagicMock()
            mock_evaluator.evaluate.return_value = mock_result
            mock_evaluator_class.return_value = mock_evaluator

            evaluate_path(test_file, "", config, json_output=True)

        captured = capsys.readouterr()
        # Should be valid JSON
        data = json.loads(captured.out)
        assert "score" in data
        assert data["score"] == 8.5


class TestEvaluatePath:
    """Tests for evaluate_path function."""

    def test_nonexistent_path(self, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
        """Test evaluating a non-existent path."""
        from code_evaluator.cli import evaluate_path
        from code_evaluator.types import EvaluationConfig

        config = EvaluationConfig()
        exit_code = evaluate_path(tmp_path / "nonexistent.py", "", config)

        assert exit_code == 1

    def test_evaluate_single_file(self, tmp_path: Path) -> None:
        """Test evaluating a single file."""
        from code_evaluator.cli import evaluate_path
        from code_evaluator.types import EvaluationConfig

        # Create a test file
        test_file = tmp_path / "test.py"
        test_file.write_text("def hello(): print('world')")

        # Use a fresh config to avoid finding the project's config.yaml
        config = EvaluationConfig()

        with patch("code_evaluator.cli.CodeEvaluator") as mock_evaluator_class:
            # Create a mock result with proper attributes
            mock_result = MagicMock()
            mock_result.score = 8.0
            mock_result.passed = True
            mock_result.feedback = "Good"
            mock_result.suggestions = []
            mock_result.dimensions = {}

            mock_evaluator = MagicMock()
            mock_evaluator.evaluate.return_value = mock_result
            mock_evaluator_class.return_value = mock_evaluator

            exit_code = evaluate_path(test_file, "", config)

        assert exit_code == 0

    def test_evaluate_directory_with_no_files(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture,
    ) -> None:
        """Test evaluating directory with no Python files."""
        from code_evaluator.cli import evaluate_path
        from code_evaluator.types import EvaluationConfig

        # Empty directory
        config = EvaluationConfig()
        exit_code = evaluate_path(tmp_path, "", config)

        # Should succeed but do nothing
        assert exit_code == 0
