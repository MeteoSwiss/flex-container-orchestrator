from types import SimpleNamespace
from unittest.mock import patch

import pytest

from flex_container_orchestrator.services.flexpart_service import (
    _single_run_configuration,
    main,
    run_component,
)


@patch("flex_container_orchestrator.services.flexpart_service.subprocess.run")
def test_run_component(mock_run):
    settings = SimpleNamespace(
        main=SimpleNamespace(
            runtime=SimpleNamespace(compose_file="/etc/flexpart-ifs/docker-compose.yml")
        )
    )

    run_component(
        service="flexpart",
        settings=settings,
        variables={"DATE": "20260810", "STREAM": "oper"},
    )

    command = [
        "docker",
        "compose",
        "-f",
        "/etc/flexpart-ifs/docker-compose.yml",
        "run",
        "--rm",
        "flexpart",
    ]
    assert mock_run.call_args.args[0] == command
    assert mock_run.call_args.kwargs["check"] is True
    assert mock_run.call_args.kwargs["env"]["DATE"] == "20260810"
    assert mock_run.call_args.kwargs["env"]["STREAM"] == "oper"


def test_single_run_configuration():
    assert _single_run_configuration("20260810", "00", 24) == {
        "IBDATE": "20260810",
        "IBTIME": "01",
        "IEDATE": "20260811",
        "IETIME": "00",
        "FORECAST_DATETIME": "202608100000",
    }


@patch("flex_container_orchestrator.services.flexpart_service.run_component")
@patch("flex_container_orchestrator.services.flexpart_service.prepare_meteorology")
def test_flexpart_starts_only_after_meteorology_is_ready(mock_prepare, mock_run):
    mock_prepare.return_value = "/data/meteo/20260810T00"
    settings = SimpleNamespace(
        main=SimpleNamespace(
            runtime=SimpleNamespace(compose_file="docker-compose.yml"),
            db=SimpleNamespace(path="/data/db"),
            workflow=SimpleNamespace(plotting_preset="opr/ifs-hres-eu/all_pdf"),
        )
    )

    main("20260810", "BEZ", "00", "oper", "24", settings)

    assert [call.kwargs["service"] for call in mock_run.call_args_list] == [
        "flexpart",
        "pyflexplot",
    ]
    flexpart_variables = mock_run.call_args_list[0].kwargs["variables"]
    assert flexpart_variables["METEO_DIR"] == "/data/meteo/20260810T00"
    assert flexpart_variables["RELEASE_SITE_NAME"] == "BEZ"


@patch("flex_container_orchestrator.services.flexpart_service.run_component")
@patch("flex_container_orchestrator.services.flexpart_service.prepare_meteorology")
def test_flexpart_does_not_start_when_meteorology_fails(mock_prepare, mock_run):
    mock_prepare.side_effect = RuntimeError("incomplete")
    settings = SimpleNamespace(main=SimpleNamespace())

    with pytest.raises(RuntimeError, match="incomplete"):
        main("20260810", "BEZ", "00", "oper", "24", settings)

    mock_run.assert_not_called()
