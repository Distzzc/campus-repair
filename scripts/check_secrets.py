"""Reject recognized credentials and runtime files without printing their contents."""
from collections import Counter
from pathlib import Path
import re
import subprocess

PATTERNS = {
    'course_or_openai_key': re.compile(rb'(?<![\w-])sk-(?:cc-[0-9a-f]{32,}|proj-[\w-]{40,}|[A-Za-z0-9]{40,})(?![\w-])'),
    'github_token': re.compile(rb'(?<![\w])(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{60,})'),
    'cloud_access_key': re.compile(rb'(?<![A-Z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])'),
    'private_key': re.compile(rb'-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----'),
    'inline_mcp_token': re.compile(rb'(?m)^[ \t]*(?:export[ \t]+)?MCP_AUTH_TOKEN=["\x27]?[A-Za-z0-9_-]{32,128}'),
}
RUNTIME_EXTENSIONS = {'.sqlite', '.sqlite3', '.db', '.log'}
RUNTIME_DIRS = {'instance', 'uploads', 'logs', 'pku-fonts'}


def git(*arguments):
    return subprocess.check_output(['git', *arguments])


def runtime_path(relative):
    path = Path(relative)
    name = path.name
    env = name == '.env' or (name.startswith('.env.') and name != '.env.example')
    return (env or bool(RUNTIME_DIRS.intersection(path.parts))
            or path.suffix in RUNTIME_EXTENSIONS or bool(re.search(r'\.(?:db|sqlite3?)-(?:wal|shm|journal)$', name)))


def findings(blob):
    if b'\0' in blob:
        return []
    return [name for name, pattern in PATTERNS.items() if pattern.search(blob)]


def workspace_scan():
    names = git('ls-files', '--cached', '--others', '--exclude-standard', '-z').split(b'\0')
    counts = Counter()
    inspected = 0
    for name in dict.fromkeys(item for item in names if item):
        path = Path(name.decode(errors='surrogateescape'))
        if runtime_path(path):
            counts['runtime_file'] += 1
            continue
        if path.is_file() and not path.is_symlink():
            inspected += 1
            counts.update(findings(path.read_bytes()))
    return inspected, counts


def history_scan():
    records = git('rev-list', '--objects', '--all').splitlines()
    object_ids = []
    hits = Counter()
    for record in records:
        identifier, _, path = record.partition(b' ')
        if path and runtime_path(path.decode(errors='surrogateescape')):
            hits['history_runtime_file'] += 1
        object_ids.append(identifier)
    # Ask for type metadata first. Only read blob content in the second pass.
    metadata = subprocess.check_output(['git', 'cat-file', '--batch-check'], input=b'\n'.join(object_ids) + b'\n')
    blobs = [entry.split()[0] for entry in metadata.splitlines() if entry.split()[1:2] == [b'blob']]
    with subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        for identifier in blobs:
            process.stdin.write(identifier + b'\n')
            process.stdin.flush()
            parts = process.stdout.readline().split()
            if len(parts) != 3 or parts[1] != b'blob':
                raise RuntimeError('Unable to inspect history object')
            hits.update(findings(process.stdout.read(int(parts[2]))))
            if process.stdout.read(1) != b'\n':
                raise RuntimeError('Incomplete history object')
        process.stdin.close()
        if process.wait():
            raise RuntimeError('Unable to inspect history')
    return len(blobs), hits


def main():
    files, workspace = workspace_scan()
    blobs, history = history_scan()
    print(f'Secret scan: {files} worktree files, {blobs} historical blobs; '
          f'workspace findings={dict(workspace)}, history findings={dict(history)}')
    return int(bool(workspace or history))


if __name__ == '__main__':
    raise SystemExit(main())
