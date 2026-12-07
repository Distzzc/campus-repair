"""Demonstrate a real red-to-green make check in a disposable source copy."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
RELATIVE_SOURCE = 'campus_repair/services/workorders.py'
GUARD = "if data.get('version') != ticket['version']:"
REGRESSION = "if False:  # controlled regression in disposable acceptance copy"
EXPECTED_FAILURE = 'test_W04_concurrent_old_version_cannot_append_twice'


def copy_source(destination):
    names = subprocess.check_output(
        ['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=ROOT,
    ).split(b'\0')
    for name in dict.fromkeys(filter(None, names)):
        relative = Path(name.decode())
        source = ROOT / relative
        if not source.is_file() or source.is_symlink():
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    subprocess.run(['git', 'init', '-q'], cwd=destination, check=True)


def execute_gate(destination, stage):
    print(f'\n[{stage}] $ make check', flush=True)
    result = subprocess.run(['make', 'check'], cwd=destination, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(result.stdout, end='')
    print(f'[{stage}] exit={result.returncode}', flush=True)
    return result


def main():
    with TemporaryDirectory(prefix='campus-gate-proof-') as folder:
        isolated = Path(folder)
        copy_source(isolated)
        target = isolated / RELATIVE_SOURCE
        original = target.read_text(encoding='utf-8')
        if original.count(GUARD) != 1:
            raise RuntimeError('Version check implementation changed; update the controlled mutation')
        print('Temporary checkout only: disable the stale-version guard, then restore it.')
        target.write_text(original.replace(GUARD, REGRESSION), encoding='utf-8')
        red = execute_gate(isolated, 'RED')
        if red.returncode == 0 or f'FAILED tests/test_acceptance_risks.py::{EXPECTED_FAILURE}' not in red.stdout:
            raise RuntimeError('The quality gate did not prove the expected concurrency regression')
        target.write_text(original, encoding='utf-8')
        green = execute_gate(isolated, 'GREEN')
        if green.returncode:
            raise RuntimeError('The restored quality gate did not pass')
        print('\nEvidence: expected concurrency regression blocked, restored source passed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
