from __future__ import annotations

from optparse import Values
from pathlib import Path

import pytest

from pip._internal.commands.install import InstallCommand
from pip._internal.exceptions import CommandError
from pip._internal.network.session import PipSession
from pip._internal.req.req_install import InstallRequirement

from tests.lib import make_test_finder

A = "a" * 64
B = "b" * 64


def command() -> InstallCommand:
    cmd = InstallCommand(name="install", summary="")
    cmd.parser.set_defaults(dependency_groups=[])
    return cmd


def collect(arguments: list[str]) -> tuple[Values, list[InstallRequirement]]:
    cmd = command()
    options, args = cmd.parse_args(arguments)
    with PipSession() as session:
        requirements = cmd.get_requirements(
            args, options, make_test_finder(session=session), session
        )
    return options, requirements


@pytest.mark.parametrize("before", [True, False])
def test_one_requirement(before: bool) -> None:
    hashes = ["--hash=sha256:" + A, "--hash", "sha256:" + B]
    args = hashes + ["a==1"] if before else ["a==1"] + hashes
    options, requirements = collect(args)
    assert options.require_hashes
    assert requirements[0].hash_options == {"sha256": [A, B]}


@pytest.mark.parametrize(
    "extra",
    [
        ["b==2"],
        ["a==1"],
        ["-r", "requirements.txt"],
        ["-e", "."],
        ["--group", "dev"],
        ["--requirements-from-script", "script.py"],
        ["--only-deps"],
        ["-c", "constraints.txt"],
        ["--build-constraint", "constraints.txt"],
        ["--no-require-hashes"],
    ],
)
def test_conflicting_inputs(extra: list[str]) -> None:
    with pytest.raises(CommandError):
        collect(["a==1", "--hash=sha256:" + A, *extra])


@pytest.mark.parametrize("args", [[], [""]])
def test_requires_single_nonempty_argument(args: list[str]) -> None:
    with pytest.raises(CommandError, match="single positional requirement"):
        collect([*args, "--hash=sha256:" + A])


@pytest.mark.parametrize("digest", ["sha256:abc", "sha256:" + "z" * 64])
def test_malformed_digest(digest: str) -> None:
    with pytest.raises(CommandError, match="complete hexadecimal"):
        collect(["a==1", "--hash=" + digest])


@pytest.mark.parametrize("digest", ["md5:" + "a" * 32, "sha256"])
def test_invalid_algorithm_or_format(digest: str) -> None:
    with pytest.raises(SystemExit) as exc:
        command().parse_args(["a==1", "--hash=" + digest])
    assert exc.value.code == 2


def test_repeated_parse_has_no_state_leak() -> None:
    cmd = command()
    opts, _ = cmd.parse_args(["a==1", "--hash=sha256:" + A])
    assert opts.hashes == {"sha256": [A]}
    opts, _ = cmd.parse_args(["b==1"])
    assert opts.hashes is None


def test_environment_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIP_HASH", "sha256:" + A)
    with pytest.raises(SystemExit) as exc:
        command().parse_args(["a==1"])
    assert exc.value.code == 2


def test_config_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "pip.conf"
    path.write_text("[install]\nhash = sha256:" + A + "\n")
    monkeypatch.setenv("PIP_CONFIG_FILE", str(path))
    with pytest.raises(SystemExit) as exc:
        command().parse_args(["a==1"])
    assert exc.value.code == 2


def test_url_hash_fragments_rejected() -> None:
    with pytest.raises(CommandError, match="URL hash fragments"):
        collect(
            [
                "a @ https://fixture.invalid/a-1-py3-none-any.whl#sha256=" + A,
                "--hash=sha256:" + B,
            ]
        )


def test_normal_mode_unchanged() -> None:
    opts, requirements = collect(["a==1", "b==2"])
    assert not opts.require_hashes
    assert not any(req.hash_options for req in requirements)
