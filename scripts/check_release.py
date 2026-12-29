"""Check release documentation and a deployment archive without third-party packages."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
from urllib.parse import unquote, urlsplit
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'deployment-manifest.json'
PAYLOAD = {
    'WebTableViewer.py': 'jobs/WebTableViewer.py',
    'static/app.js': 'jobs/static/app.js',
    'static/deadline.js': 'jobs/static/deadline.js',
    'static/priority.js': 'jobs/static/priority.js',
    'static/style.css': 'jobs/static/style.css',
    'templates/index.html': 'jobs/templates/index.html',
    'templates/priority.html': 'jobs/templates/priority.html',
    'templates/workflow_columns.html': 'jobs/templates/workflow_columns.html',
    'requirements.txt': 'requirements.txt',
    'README.md': 'README.md',
    'VERSION': 'VERSION',
    'iis-example/web.config': 'jobs/web.config',
}
LINK = re.compile(r'!?\[[^\]\n]*\]\(([^\s)]+)(?:\s+[^)]*)?\)')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def release_version(root):
    version = (root / 'VERSION').read_text(encoding='utf-8').strip()
    require(re.fullmatch(r'\d+\.\d+(?:\.\d+)?', version), 'Invalid VERSION')
    app_version = root / 'jobs' / 'VERSION'
    require(not app_version.is_file() or app_version.read_text(encoding='utf-8').strip() == version,
            'jobs/VERSION does not match VERSION')
    readme = (root / 'README.md').read_text(encoding='utf-8')
    require(re.search(r'^Version \*\*' + re.escape(version) + r'\*\*\s*$', readme, re.M),
            'README version does not match VERSION')
    changelog = (root / 'docs' / 'CHANGELOG.md').read_text(encoding='utf-8')
    require(re.search(r'^## Version ' + re.escape(version) + r'(?:\s|$)', changelog, re.M),
            'Changelog has no entry for VERSION')
    return version


def check_png(data, name):
    require(data.startswith(b'\x89PNG\r\n\x1a\n'), f'Invalid PNG signature: {name}')
    offset = 8
    chunks = []
    image_data = bytearray()
    while offset < len(data):
        require(offset + 12 <= len(data), f'Truncated PNG chunk: {name}')
        length = struct.unpack_from('>I', data, offset)[0]
        end = offset + 12 + length
        require(end <= len(data), f'Truncated PNG data: {name}')
        kind = data[offset + 4:offset + 8]
        content = data[offset + 8:offset + 8 + length]
        crc = struct.unpack_from('>I', data, offset + 8 + length)[0]
        require(zlib.crc32(kind + content) == crc, f'Invalid PNG checksum: {name}')
        chunks.append(kind)
        if kind == b'IDAT':
            image_data.extend(content)
        offset = end
        if kind == b'IEND':
            break
    require(chunks and chunks[0] == b'IHDR' and chunks[-1] == b'IEND' and offset == len(data),
            f'Invalid PNG structure: {name}')
    require(len(data) >= 33 and struct.unpack_from('>II', data, 16)[0] > 0
            and struct.unpack_from('>II', data, 16)[1] > 0 and image_data,
            f'Empty PNG image: {name}')
    try:
        require(bool(zlib.decompress(image_data)), f'Empty PNG data: {name}')
    except zlib.error as exc:
        raise ValueError(f'Invalid compressed PNG data: {name}') from exc


def documentation_files(root):
    return [root / 'README.md', *sorted((root / 'docs').rglob('*.md'))]


def check_documentation(root):
    version = release_version(root)
    files = documentation_files(root)
    require(len(files) > 1, 'No documentation found')
    for path in files:
        text = path.read_text(encoding='utf-8')
        text = re.sub(r'(?ms)^\s*```[^\n]*\n.*?^\s*```[^\n]*$', '', text)
        text = re.sub(r'`[^`\n]*`', '', text)
        for match in LINK.finditer(text):
            target = match.group(1)
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            resolved = (path.parent / unquote(parsed.path)).resolve()
            require(resolved.is_relative_to(root.resolve()), f'Link outside repository: {path}: {target}')
            require(resolved.is_file(), f'Broken local link: {path}: {target}')
            if match.group(0).startswith('!') and resolved.suffix.lower() == '.png':
                check_png(resolved.read_bytes(), str(resolved))
    return version


def expected_payload(root):
    files = dict(PAYLOAD)
    for path in documentation_files(root)[1:]:
        name = path.relative_to(root).as_posix()
        files[name] = name
    for path in sorted((root / 'docs' / 'images').rglob('*')):
        if path.is_file():
            name = path.relative_to(root).as_posix()
            files[name] = name
    return files


def check_archive(root, archive_path, require_clean=False):
    version = check_documentation(root)
    payload = expected_payload(root)
    commit = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    with zipfile.ZipFile(archive_path) as archive:
        entries = archive.namelist()
        require(len(entries) == len(set(entries)), 'Archive has duplicate entries')
        require(set(entries) == set(payload) | {MANIFEST}, 'Archive contents do not match expected payload')
        require(all(not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts
                    and '\\' not in name for name in entries), 'Unsafe archive path')
        require(archive.testzip() is None, 'Archive contains a corrupt entry')
        manifest = json.loads(archive.read(MANIFEST))
        require(manifest['version'] == version, 'Manifest version does not match VERSION')
        require(manifest['commit'] == commit, 'Manifest commit does not match HEAD')
        dirty = manifest['workingTreeDirty']
        require(type(dirty) is bool, 'Invalid manifest working-tree status')
        require(not require_clean or not dirty, 'Release archive is marked dirty')
        suffix = '-dirty' if dirty else ''
        require(archive_path.name == f'ActiveJobsTracker-{version}{suffix}.zip', 'Incorrect archive name')
        hashes = manifest['files']
        require(isinstance(hashes, dict) and set(hashes) == set(payload), 'Manifest file list does not match payload')
        for name, source in payload.items():
            content = archive.read(name)
            require(content == (root / source).read_bytes(), f'Archive differs from source: {name}')
            require(hashlib.sha256(content).hexdigest().upper() == hashes[name].upper(),
                    f'Manifest hash mismatch: {name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, help='deployment ZIP to validate against the current checkout')
    parser.add_argument('--require-clean', action='store_true', help='reject archives marked dirty')
    args = parser.parse_args()
    if args.require_clean and args.archive is None:
        parser.error('--require-clean requires --archive')
    try:
        version = check_documentation(ROOT)
        if args.archive:
            check_archive(ROOT, args.archive, args.require_clean)
            print(f'Verified {args.archive} against version {version} and the checkout.')
        else:
            print(f'Verified documentation and version {version}.')
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'Release check failed: {exc}\n')


if __name__ == '__main__':
    main()
