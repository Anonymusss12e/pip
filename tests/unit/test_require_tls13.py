from __future__ import annotations

import ssl
from pathlib import Path
from typing import cast
from unittest.mock import patch

import pytest

from pip._internal.build_env.base import Prefix
from pip._internal.build_env.installer import SubprocessBuildEnvironmentInstaller
from pip._internal.cli.index_command import (
    SessionCommandMixin,
    _create_truststore_ssl_context,
)
from pip._internal.commands import create_command
from pip._internal.exceptions import CommandError
from pip._internal.network.session import HTTPAdapter, PipSession

from tests.lib import make_test_finder


@pytest.mark.parametrize("legacy", [False, True])
def test_tls13_session(legacy: bool) -> None:
    if not ssl.HAS_TLSv1_3:
        pytest.skip("TLS 1.3 is unavailable")
    command = create_command("install")
    command.parser.set_defaults(deprecated_features_enabled=[])
    args = ["--require-tls13", "--no-cache-dir"]
    if legacy:
        args += ["--use-deprecated", "legacy-certs"]
    options, _ = command.parse_args(args)
    default = _create_truststore_ssl_context()
    minimum = default.minimum_version if default is not None else None
    with cast(SessionCommandMixin, command)._build_session(options) as session:
        adapter = cast(HTTPAdapter, session.get_adapter("https://example.invalid/"))
        assert adapter.poolmanager.connection_pool_kw["ssl_minimum_version"] == (
            ssl.TLSVersion.TLSv1_3
        )
        if default is not None and not legacy:
            assert adapter._ssl_context is not default
            assert adapter._ssl_context.minimum_version >= ssl.TLSVersion.TLSv1_3
        else:
            assert adapter._ssl_context is None
        if default is not None:
            assert default.minimum_version == minimum
        with pytest.raises(CommandError, match="does not permit HTTP"):
            session.get_adapter("http://example.invalid/")
        with pytest.raises(CommandError, match="cannot be combined"):
            session.add_trusted_host("example.invalid")


def test_tls13_proxy_minimum() -> None:
    with PipSession(require_tls13=True) as session:
        adapter = cast(HTTPAdapter, session.get_adapter("https://example.invalid/"))
        manager = adapter.proxy_manager_for("https://proxy.invalid/")
        assert manager.connection_pool_kw["ssl_minimum_version"] == (
            ssl.TLSVersion.TLSv1_3
        )


@pytest.mark.parametrize("strict", [False, True])
def test_tls13_build_passthrough(strict: bool, tmp_path: Path) -> None:
    with PipSession(require_tls13=strict) as session:
        finder = make_test_finder(session=session)
        with patch("pip._internal.build_env.installer.call_subprocess") as call:
            SubprocessBuildEnvironmentInstaller(finder).install(
                ["example"],
                Prefix(str(tmp_path)),
                kind="build dependencies",
                for_req=None,
            )
        assert ("--require-tls13" in call.call_args.args[0]) is strict


def test_tls13_default() -> None:
    command = create_command("install")
    options, _ = command.parse_args([])
    assert not options.require_tls13
    with cast(SessionCommandMixin, command)._build_session(options) as session:
        assert not session.pip_require_tls13
        assert session.get_adapter("http://example.invalid/") is not None


def test_tls13_rejects_weaker_context() -> None:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    with pytest.raises(CommandError, match="requires a secure TLS context"):
        PipSession(require_tls13=True, ssl_context=context)


def test_tls13_rejects_no_verification() -> None:
    with PipSession(require_tls13=True) as session:
        with pytest.raises(CommandError, match="requires certificate verification"):
            session.get("https://example.invalid/", verify=False)


def test_tls13_unsupported_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssl, "HAS_TLSv1_3", False)
    command = create_command("install")
    options, _ = command.parse_args(["--require-tls13"])
    with pytest.raises(CommandError, match="requires TLS 1.3 support"):
        cast(SessionCommandMixin, command)._build_session(options)
