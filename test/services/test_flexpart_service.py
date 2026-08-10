from unittest.mock import patch

from flex_container_orchestrator.services.flexpart_service import run_component


@patch("flex_container_orchestrator.services.flexpart_service.subprocess.run")
def test_run_component(mock_run):
    class Runtime:
        compose_file = "/etc/flexpart-ifs/docker-compose.yml"

    class Main:
        runtime = Runtime()

    class Settings:
        main = Main()

    run_component(
        service="flexprep",
        settings=Settings(),
        variables={"DATE": "20260810", "STREAM": "oper"},
    )

    command = [
        "docker",
        "compose",
        "-f",
        "/etc/flexpart-ifs/docker-compose.yml",
        "run",
        "--rm",
        "flexprep",
    ]
    assert mock_run.call_args.args[0] == command
    assert mock_run.call_args.kwargs["check"] is True
    assert mock_run.call_args.kwargs["env"]["DATE"] == "20260810"
    assert mock_run.call_args.kwargs["env"]["STREAM"] == "oper"
