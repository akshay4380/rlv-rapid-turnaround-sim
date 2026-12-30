from pathlib import Path

from src.cli import build_parser, main


def test_cli_parser_accepts_commands():
    parser = build_parser()
    assert parser.parse_args(["simulate", "--seed", "42"]).command == "simulate"
    assert parser.parse_args(["monte-carlo", "--runs", "10"]).runs == 10
    assert parser.parse_args(["export-demo"]).command == "export-demo"
    assert parser.parse_args(["report"]).command == "report"


def test_cli_accepts_optional_ar1_gust_model():
    parser = build_parser()
    args = parser.parse_args([
        "export-demo",
        "--gust-model",
        "ar1",
        "--gust-tau",
        "8",
    ])
    assert args.gust_model == "ar1"
    assert args.gust_tau == 8


def test_cli_simulate_generates_assets(tmp_path: Path, capsys):
    rc = main([
        "simulate",
        "--seed",
        "42",
        "--runs",
        "12",
        "--flights",
        "4",
        "--out",
        str(tmp_path),
    ])
    assert rc == 0
    assert "Mass balance" in capsys.readouterr().out
    assert (tmp_path / "flight-envelope.png").exists()
