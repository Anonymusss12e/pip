from __future__ import annotations

from optparse import Values
from pathlib import Path

import pytest

from pip._internal.cli.cmdoptions import warn_legacy_trusted_host
from pip._internal.commands import create_command
from pip._internal.configuration import Kind
from pip._internal.models.link import Link
from pip._internal.network.session import PipSession
from pip._internal.req.req_file import get_line_parser

NEW = "--allow-insecure-connections"
OLD = "--trusted-host"


def parse(args: list[str]) -> Values:
    return create_command("install").parse_args(args)[0]


@pytest.mark.parametrize("flag", [OLD, NEW])
def test_host_scope_preserved(flag: str) -> None:
    opts = parse([flag, "fixture.invalid:8443"])
    assert opts.trusted_hosts == ["fixture.invalid:8443"]
    with PipSession(trusted_hosts=opts.trusted_hosts) as session:
        assert session.is_secure_origin(Link("http://fixture.invalid:8443/simple/"))
        assert not session.is_secure_origin(Link("http://fixture.invalid:8444/simple/"))
        assert not session.is_secure_origin(Link("http://other.invalid:8443/simple/"))


def test_repeated_and_mixed_spellings(caplog: pytest.LogCaptureFixture) -> None:
    opts = parse([NEW, "a.invalid", OLD, "b.invalid", NEW, "c.invalid"])
    assert opts.trusted_hosts == ["a.invalid", "b.invalid", "c.invalid"]
    warn_legacy_trusted_host(opts)
    assert caplog.text.count("--trusted-host is deprecated") == 1


@pytest.mark.parametrize("flag", [OLD, NEW])
def test_requirements_line_spelling(
    flag: str, caplog: pytest.LogCaptureFixture
) -> None:
    args, opts = get_line_parser(None)(f"{flag}=fixture.invalid")
    assert args == ""
    assert opts.trusted_hosts == ["fixture.invalid"]
    warn_legacy_trusted_host(opts)
    assert ("--trusted-host is deprecated" in caplog.text) == (flag == OLD)


@pytest.mark.parametrize("key", ["trusted-host", "allow-insecure-connections"])
def test_config_multivalue(
    key: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = tmp_path / "pip.conf"
    path.write_text(f"[global]\n{key} = a.invalid b.invalid\n")
    monkeypatch.setenv("PIP_CONFIG_FILE", str(path))
    opts = parse([NEW, "c.invalid"])
    assert opts.trusted_hosts == ["a.invalid", "b.invalid", "c.invalid"]
    warn_legacy_trusted_host(opts)
    assert ("--trusted-host is deprecated" in caplog.text) == (key == "trusted-host")


@pytest.mark.parametrize("key", ["PIP_TRUSTED_HOST", "PIP_ALLOW_INSECURE_CONNECTIONS"])
def test_env_multivalue(
    key: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv(key, "a.invalid b.invalid")
    opts = parse([])
    assert opts.trusted_hosts == ["a.invalid", "b.invalid"]
    warn_legacy_trusted_host(opts)
    assert ("--trusted-host is deprecated" in caplog.text) == (
        key == "PIP_TRUSTED_HOST"
    )


def test_no_implicit_trust_or_warning(caplog: pytest.LogCaptureFixture) -> None:
    opts = parse([])
    assert not opts.trusted_hosts
    warn_legacy_trusted_host(opts)
    assert "--trusted-host is deprecated" not in caplog.text


def test_configuration_precedence_not_union(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "pip.conf"
    path.write_text(
        "[global]\ntrusted-host = a.invalid\n[install]\nallow-insecure-connections = b.invalid\n"
    )
    monkeypatch.setenv("PIP_CONFIG_FILE", str(path))
    monkeypatch.setenv("PIP_ALLOW_INSECURE_CONNECTIONS", "c.invalid")
    assert parse([]).trusted_hosts == ["c.invalid"]


@pytest.mark.parametrize("first,second,third", [(OLD, NEW, OLD), (NEW, OLD, NEW)])
def test_aliases_keep_file_precedence(first: str, second: str, third: str) -> None:
    parser = create_command("install").parser
    parser.config._config[Kind.GLOBAL]["global-test"] = {
        "global." + first[2:]: "a.invalid",
    }
    parser.config._config[Kind.USER]["user-test"] = {
        "global." + second[2:]: "b.invalid",
    }
    parser.config._config[Kind.SITE]["site-test"] = {
        "global." + third[2:]: "c.invalid",
    }
    defaults = parser._update_defaults(parser.defaults.copy())
    assert defaults["trusted_hosts"] == ["c.invalid"]
    assert defaults.get("used_legacy_trusted_host", False) == (third == OLD)
