"""Load ROS environment from declarative .dsv files, without invoking a shell."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def environment(workspace=True):
    env = os.environ.copy()
    env['PYTHONNOUSERSITE'] = '1'
    distro = env.get('ROS_DISTRO', 'jazzy')
    ros = Path(env.get('R1_ROS_PREFIX', f'/opt/ros/{distro}'))
    if not ros.is_dir():
        raise RuntimeError(f'Không tìm thấy ROS: {ros}')
    visited = set()

    def read_dsv(path, prefix):
        path = path.resolve()
        if path in visited or not path.is_file():
            return
        visited.add(path)
        for line in path.read_text().splitlines():
            if not line or line.startswith('#'):
                continue
            parts = line.split(';')
            action = parts[0]
            if action == 'source':
                target = prefix / parts[1]
                # ROS hooks can list .sh; use the declarative sibling instead.
                target = target if target.suffix == '.dsv' else target.with_suffix('.dsv')
                read_dsv(target, prefix)
                continue
            if len(parts) < 3:
                raise RuntimeError(f'DSV không hợp lệ: {path}: {line}')
            name, value = parts[1], ';'.join(parts[2:])
            if action == 'set':
                env[name] = value
            elif action == 'set-if-unset':
                env.setdefault(name, value)
            elif action in ('prepend-non-duplicate', 'prepend-non-duplicate-if-exists'):
                value = str(prefix / value) if value else str(prefix)
                if action.endswith('if-exists') and not Path(value).exists():
                    continue
                previous = env.get(name, '').split(os.pathsep)
                env[name] = os.pathsep.join([value] + [x for x in previous if x and x != value])
            else:
                raise RuntimeError(f'DSV chưa hỗ trợ: {action} ({path})')

    prefixes = [ros]
    if workspace:
        install = ROOT / 'ros2_ws/install'
        if not (install / 'r1_marker_camera/share/r1_marker_camera/package.dsv').exists():
            raise RuntimeError('Chưa build v2. Chạy: python3 v2/build.py')
        prefixes += sorted(p.parent.parent for p in install.glob('*/share/colcon-core'))
        # Support isolated and merged installs.
        if (install / 'share').is_dir():
            prefixes.append(install)
    for prefix in prefixes:
        packages = sorted((prefix / 'share').glob('*/package.dsv'))
        for package in packages:
            read_dsv(package, prefix)
    return env


def execute(arguments, *, workspace=True):
    env = environment(workspace=workspace)
    os.chdir(ROOT)
    os.execve('/usr/bin/python3', ['/usr/bin/python3', *map(str, arguments)], env)


def cli(callback):
    try:
        callback()
    except (RuntimeError, OSError) as exc:
        print(f'Lỗi: {exc}', file=sys.stderr)
        raise SystemExit(2)
