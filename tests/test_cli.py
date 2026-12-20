import subprocess
import sys

import pytest

from nix_py_template.cli import build_parser, main


def test_main_default_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    captured = capsys.readouterr()
    assert captured.out == "Hello, world!\n"


def test_main_custom_name(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--name", "Ada"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "Hello, Ada!\n"


def test_main_verbose(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--name", "Ada", "--verbose"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "Hello, Ada!\nnix-py-template is running\n"


def test_main_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert "usage: nix-py-template" in captured.out
    assert "--name" in captured.out
    assert "--verbose" in captured.out
    assert "--version" in captured.out


def test_main_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("nix-py-template ")


def test_main_invalid_args() -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--unknown"])
    assert exc_info.value.code == 2


def test_build_parser_defaults() -> None:
    args = build_parser().parse_args([])
    assert args.name == "world"
    assert args.verbose is False


def test_python_m_nix_py_template() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "nix_py_template", "--name", "Ada"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert result.stdout == "Hello, Ada!\n"
