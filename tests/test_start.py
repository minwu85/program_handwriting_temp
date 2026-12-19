"""0.10.0: the one-step start (start.bat / start.ps1) and the handwriting-sim command."""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import handwriting_sim

ROOT = Path(__file__).resolve().parent.parent
PS1, BAT = ROOT / "start.ps1", ROOT / "start.bat"
POWERSHELL = shutil.which("powershell")
VENV_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
windows_only = pytest.mark.skipif(os.name != "nt" or POWERSHELL is None, reason="the start scripts are for Windows PowerShell")
needs_venv = pytest.mark.skipif(not VENV_PYTHON.is_file(), reason="no .venv in this folder to start with")


def run_powershell(*args, timeout=180):
    return subprocess.run([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


# ----- the scripts themselves -----


def test_the_scripts_exist_and_are_plain_ascii():
    for path in (PS1, BAT):
        assert path.is_file()
        path.read_bytes().decode("ascii")  # no characters that a console or an old PowerShell could misread


@windows_only
def test_the_powershell_script_has_no_syntax_errors():
    command = (
        f"$errors = $null; $tokens = $null; "
        f"[void][System.Management.Automation.Language.Parser]::ParseFile('{PS1}', [ref]$tokens, [ref]$errors); "
        "$errors | ForEach-Object { $_.Message }; exit $errors.Count"
    )
    done = run_powershell("-Command", command)
    assert done.returncode == 0, done.stdout


def test_the_batch_file_passes_the_arguments_on_and_pauses_only_on_failure():
    text = BAT.read_text(encoding="ascii")
    assert 'start.ps1" %*' in text and "-ExecutionPolicy Bypass" in text and "-NoProfile" in text
    assert text.count("pause") == 1 and text.index("if errorlevel 1") < text.index("pause")  # the pause is inside the failure branch


def test_the_script_never_changes_settings_or_deletes_or_runs_downloaded_code():
    text = PS1.read_text(encoding="ascii")
    for forbidden in ("Set-ExecutionPolicy", "Remove-Item", "rm ", "del ", "Invoke-Expression", "iex ", "Invoke-WebRequest", "curl", "wget"):
        assert forbidden not in text, forbidden


def test_the_script_installs_only_the_approved_extras_into_its_own_environment():
    text = PS1.read_text(encoding="ascii")
    assert 'pip install --disable-pip-version-check -e ".[gui]"' in text
    assert text.count("pip install") == 1 and ".venv" in text and "@args" in text and "exit $LASTEXITCODE" in text
    assert "3.11" in text  # the same minimum as pyproject


# ----- running them (the fast path: the environment already exists) -----


@windows_only
@needs_venv
def test_start_ps1_passes_arguments_to_the_program():
    done = run_powershell("-File", str(PS1), "--version")
    assert done.returncode == 0 and handwriting_sim.__version__ in done.stdout, done.stdout + done.stderr


@windows_only
@needs_venv
def test_start_bat_passes_arguments_to_the_program():
    done = subprocess.run(["cmd", "/c", str(BAT), "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, cwd=ROOT.parent)
    assert done.returncode == 0 and handwriting_sim.__version__ in done.stdout, done.stdout + done.stderr


@windows_only
@needs_venv
def test_start_ps1_runs_from_another_folder_and_passes_check():
    done = run_powershell("-File", str(PS1), "--check")  # started from the folder the tests run in
    assert done.returncode == 0 and "Handwriting Simulator" in done.stdout, done.stdout + done.stderr


@windows_only
@needs_venv
def test_an_error_from_the_program_becomes_the_exit_code():
    done = run_powershell("-File", str(PS1), "--not-an-option")
    assert done.returncode == 2 and "unrecognized arguments" in done.stderr + done.stdout


@windows_only
def test_a_missing_python_gives_a_clear_message_not_a_stack_trace(tmp_path):
    folder = tmp_path / "no python here"
    folder.mkdir()
    shutil.copy(PS1, folder / "start.ps1")
    env = {**os.environ, "PATH": str(Path(POWERSHELL).parent)}  # PowerShell itself, but no Python and no py launcher
    done = subprocess.run([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(folder / "start.ps1")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, env=env)
    assert done.returncode == 1 and "Python 3.11 or newer was not found" in done.stdout + done.stderr
    assert "python.org" in done.stdout + done.stderr and not (folder / ".venv").exists()


@windows_only
def test_a_broken_venv_is_reported_not_repaired_by_deleting(tmp_path):
    folder = tmp_path / "moved project"
    (folder / ".venv" / "Scripts").mkdir(parents=True)
    shutil.copy(PS1, folder / "start.ps1")
    (folder / ".venv" / "Scripts" / "python.exe").write_bytes(b"this is not a program")
    done = run_powershell("-File", str(folder / "start.ps1"))
    assert done.returncode == 1 and "does not work" in done.stdout + done.stderr and "Delete the .venv folder" in done.stdout + done.stderr
    assert (folder / ".venv" / "Scripts" / "python.exe").read_bytes() == b"this is not a program"  # nothing was deleted


# ----- the handwriting-sim command -----


def test_the_command_is_declared_and_points_at_a_real_function():
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    target = config["project"]["scripts"]["handwriting-sim"]
    module_name, function = target.split(":")
    module = __import__(module_name, fromlist=[function])
    assert callable(getattr(module, function))


def test_the_version_is_the_same_in_pyproject_and_the_package():
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert config["project"]["version"] == handwriting_sim.__version__


def test_the_installed_command_works_if_it_is_installed():
    exe = Path(sys.executable).parent / ("handwriting-sim.exe" if os.name == "nt" else "handwriting-sim")
    if not exe.is_file():
        pytest.skip("the command is created by pip install; this environment was installed before 0.10.0")
    done = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 and handwriting_sim.__version__ in done.stdout
