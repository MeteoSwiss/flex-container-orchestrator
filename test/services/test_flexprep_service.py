from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from flex_container_orchestrator.domain.forecast_cycle import ForecastCycle
from flex_container_orchestrator.services.flexprep_service import (
    expected_grib_files,
    prepare_meteorology,
    validate_flexprep_output,
)


def test_expected_grib_files_cross_midnight():
    cycle = ForecastCycle("20260810", "18", "oper")
    assert expected_grib_files(cycle, 8) == [
        "dispf2026081019.grib",
        "dispf2026081020.grib",
        "dispf2026081021.grib",
        "dispf2026081022.grib",
        "dispf2026081023.grib",
        "dispf2026081100.grib",
        "dispf2026081101.grib",
        "dispf2026081102.grib",
    ]


def test_validate_flexprep_output_rejects_missing_file(tmp_path):
    cycle = ForecastCycle("20260810", "00", "oper")
    (tmp_path / "dispf2026081001.grib").write_bytes(b"grib")

    with pytest.raises(RuntimeError, match="missing 1 of 2"):
        validate_flexprep_output(tmp_path, cycle, 2)


@patch(
    "flex_container_orchestrator.services.flexprep_service._run_flexprep_pipeline"
)
def test_prepare_meteorology_publishes_only_complete_directory(
    mock_pipeline,
    tmp_path,
):
    cycle = ForecastCycle("20260810", "00", "oper")
    settings = SimpleNamespace(
        main=SimpleNamespace(
            flexprep=SimpleNamespace(output_dir=str(tmp_path)),
        )
    )

    def write_outputs(cycle, max_step, output_dir, settings):
        del settings
        for name in expected_grib_files(cycle, max_step):
            (output_dir / name).write_bytes(b"grib")

    mock_pipeline.side_effect = write_outputs

    result = prepare_meteorology(cycle, 2, settings)

    assert result == tmp_path / "20260810T00"
    assert result.is_dir()
    assert not (tmp_path / ".20260810T00.incomplete").exists()
