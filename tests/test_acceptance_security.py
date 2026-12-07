"""G02/G03 and R06: verify the acceptance secret scanner on fake credentials."""
from scripts import check_secrets


def test_R06_scanner_rejects_synthetic_credential_and_runtime_file(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(check_secrets, 'git', lambda *_: b'notes.txt\0.env\0.env.example\0')
    fake_value = b'sk-' + b'cc-' + b'a' * 40
    (tmp_path / 'notes.txt').write_bytes(b'exercise ' + fake_value)
    (tmp_path / '.env').write_text('DEMO_MODE=false')
    (tmp_path / '.env.example').write_text('AI_API_KEY=\n')
    count, issues = check_secrets.workspace_scan()
    assert count == 2
    assert dict(issues) == {'course_or_openai_key': 1, 'runtime_file': 1}
    assert fake_value.decode() not in capsys.readouterr().out
    assert not check_secrets.findings(b'AI_API_KEY=\n')
