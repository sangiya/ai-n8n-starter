from ai_n8n_starter.cli import main


def test_info_command(capsys) -> None:
    assert main(["info"]) == 0
    output = capsys.readouterr().out
    assert "AI n8n Starter" in output
    assert "L1_N8N_Curriculum.pdf" in output


def test_flow_command(capsys) -> None:
    assert main(["flow", "--name", "sheet-to-summary"]) == 0
    output = capsys.readouterr().out
    assert "Google Sheets" in output
    assert "Slack" in output


def test_export_command(capsys) -> None:
    assert main(["export", "--name", "outreach-webhook"]) == 0
    output = capsys.readouterr().out
    assert '"trigger": "Webhook"' in output


def test_setup_command(capsys) -> None:
    assert main(["setup"]) == 0
    output = capsys.readouterr().out
    assert "Docker Desktop" in output
