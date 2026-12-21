import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path.cwd()
TEMP = Path(os.environ['RUNNER_TEMP'])
sys.path.insert(0, str(ROOT / 'scripts'))
from validate_platform_build import validate

SIGN = ('STORE_PASSWORD', 'KEY_ALIAS', 'KEYSTORE', 'KEY_PASSWORD')


def recover(sources, destination, env, token):
    destination.mkdir()
    for source in sources:
        run = str(int(source['id']))
        with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
            subprocess.run(['gh', 'run', 'download', run, '-R', 'print520/build-rust',
                            '-n', 'result', '-D', tmp], env=dict(env, GH_TOKEN=token), check=True)
            archive = Path(tmp) / 'build.zip'
            subprocess.run(['node', 'scripts/runner/seal.cjs', 'open', Path(tmp) / 'result.bin', archive],
                           env=dict(env, RESULT_KEY=source['key']), check=True)
            with zipfile.ZipFile(archive) as files:
                if not files.namelist():
                    raise ValueError()
                for name in files.namelist():
                    if not name or Path(name).name != name or name in ('.', '..') or '\\' in name:
                        raise ValueError()
                    with files.open(name) as src, (destination / name).open('xb') as out:
                        shutil.copyfileobj(src, out)


def release(task):
    platform = task['platform']
    if task['job'] != 'release' or platform not in ('android', 'linux', 'macos', 'windows'):
        raise ValueError()
    if len(task['sources']) != (2 if platform == 'windows' else 1):
        raise ValueError()
    inputs = task['inputs']
    validate(dict({k.upper(): v for k, v in inputs.items()}, PLATFORM=platform, PLATFORM_TASK_ID=task['request']))
    secrets = {k: os.environ.pop(k, '') for k in SIGN}
    token = os.environ.pop('GH_TOKEN')
    env = os.environ.copy()
    env['GITHUB_EVENT_PATH'] = str(TEMP / 'build-event.json')
    dist = ROOT / 'dist'
    android = platform == 'android'
    recover(task['sources'], ROOT / 'remote-dist' if android else dist, env, token)
    if android:
        Path(env['GITHUB_EVENT_PATH']).write_text(json.dumps({'inputs': inputs}))
        local = dict(env, APP_ID=inputs['app_id'], VERSION=inputs['version'])
        local.update({k: secrets[k] for k in SIGN})
        subprocess.run(['bash', 'scripts/runner/sign_android.sh'], env=local, check=True)
        (ROOT / 'remote-dist').rename(dist)
    finish(task, ['dist/*'])


def finish(task, patterns):
    archive = TEMP / 'build.zip'
    with zipfile.ZipFile(archive, 'w', allowZip64=True) as out:
        for pattern in patterns:
            if not pattern.startswith('dist/') or '/' in pattern[5:]:
                raise ValueError('Unexpected release path')
            for f in ROOT.glob(pattern):
                if f.is_file() and not f.is_symlink() and f.resolve().parent == ROOT / 'dist':
                    out.write(f, f.name)
        if patterns and not out.namelist():
            raise ValueError('No release artifacts')
    subprocess.run(['node', 'scripts/runner/seal.cjs', 'seal', archive, TEMP / 'result.bin'],
                   env=dict(os.environ, RESULT_KEY=task['key']), check=True)


if __name__ == '__main__':
    try:
        task = json.loads((TEMP / 'task.json').read_bytes())
        if sys.argv[1:] == ['release']:
            release(task)
        elif sys.argv[1:] == ['package']:
            patterns = {
                'probe': ['dist/probe'],
                'android-tests': [],
                'build-android': ['dist/*.apk', 'dist/*.aab', 'dist/SHA256SUMS', 'dist/android-release.cer',
                                  'dist/android-release.pem', 'dist/android-fingerprints.txt'],
                'build-linux': ['dist/*.deb', 'dist/*.rpm', 'dist/*.AppImage'],
                'build-windows': ['dist/*.exe', 'dist/*.zip'],
                'build-macos': ['dist/*.pkg'],
                'build-ios': ['dist/*.ipa', 'dist/*.ipa.sha256', 'dist/*.xcframework.zip', 'dist/*.xcframework.zip.sha256'],
            }
            finish(task, patterns[task['job']])
        else:
            sys.exit('Unknown artifact operation')
    except Exception:
        sys.exit('Release processing failed')
