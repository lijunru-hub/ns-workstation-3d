"""用本机 Bambu Studio 验证 118 × 36 × 11.8 mm 双色铭牌。仅在临时目录切片。

0.4 mm 喷嘴，0.2 mm 层高，正面朝下，0.8 mm 凹字。两种颜色直接来自项目。
用法见 README。可从 WSL 调用 Windows 版，临时文件须放在 Windows 可见的目录。
"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BADGE = ROOT / 'models/color/novosns_268e94.3mf'
MACHINE = 'Bambu Lab H2D 0.4 nozzle'
COLORS = ['#268E94', '#FFF2D8']
# 贴床牌面厚 3.6，扣根的 9.5 × 7.9 浅窝深 0.6，窝底在第 15 层。
BED_X, BED_Y, PITCH = 175, 160, 80
RELIEF_BOTTOM, FACE_TOP = 15, 18


def machine_profile(folder, name):
    # 从安装包展开标准机型，包含启停和换料指令。项目不携带机器 G-code。
    data = json.loads((folder / (name + '.json')).read_text(encoding='utf-8'))
    base = data.pop('inherits', None)
    merged = machine_profile(folder, base) if base else {}
    for template in data.pop('include', []):
        merged.update(machine_profile(folder, template))
    return merged | data


def check_slice(file):
    with ZipFile(file) as archive:
        project = json.loads(archive.read('Metadata/project_settings.config'))
        code = archive.read('Metadata/plate_1.gcode').decode('utf-8')
    assert project['filament_colour'] == COLORS
    assert project['printer_settings_id'] == MACHINE
    assert re.search(r'^; filament_colour = #268E94;#FFF2D8$', code, re.M)
    weights = re.search(r'^; total filament weight \[g\] : (.+)$', code, re.M)
    grams = [float(g) for g in weights[1].split(',')]
    assert len(grams) == 2 and min(grams) > 0
    header, *layers = code.split('; CHANGE_LAYER')
    tool = re.findall(r'^T([01])\s*$', header, re.M)[-1]
    support, sides = [], set()
    x = y = 0
    for number, layer in enumerate(layers, 1):
        # 排除冲刷塔和换料期间的移动，逐段确认物件挤出时的逻辑耗材号。
        feature, tools = '', set()
        for line in layer.splitlines():
            start = x, y
            if re.match(r'G[0123] ', line):
                point = dict(re.findall(r'([XY])(-?[\d.]+)', line.split(';')[0]))
                x, y = float(point.get('X', x)), float(point.get('Y', y))
            if line in ('T0', 'T1'):
                tool = line[1]
            elif line.startswith('; FEATURE: '):
                feature = line[11:]
            elif feature and feature not in ('Prime tower', 'Custom') and re.match(
                    r'^G[123] +[XY].* E[.\d]', line):
                if feature.startswith('Support'):
                    support.append(number)
                    # 背面浅窝内可以有支撑。逐段查两端，限制在同一背扣下方，
                    # 对低于平背的界面线再检查窝口范围，不能只看起始层。
                    side = 1 if x > BED_X else -1
                    sides.add(side)
                    for px, py in (start, (x, y)):
                        dx, dy = px-BED_X-side*PITCH/2, py-BED_Y
                        assert abs(dx) < 4.75 and -16 < dy < 1, (number, dx, dy)
                        if number <= FACE_TOP:
                            assert number > RELIEF_BOTTOM and abs(dy+3.6) < 3.95
                else:
                    tools.add(tool)
        assert tools == ({'0'} if number <= 4 else {'1'}), (number, tools)
    assert len(layers) == 59 and '; FEATURE: Bridge' in layers[4]
    assert sides == {-1, 1}, '两只背扣均应有支撑'
    print(f'{BADGE.name} 通过，共 {len(layers)} 层，第 5 层开始换色，'
          f'耗材用量 {grams} g，支撑位于第 {min(support)} 至 {max(support)} 层。')


if __name__ == '__main__':
    exe = Path(sys.argv[1]).resolve(strict=True)
    profile = machine_profile(exe.parent / 'resources/profiles/BBL/machine', MACHINE)
    assert profile['machine_start_gcode'] and profile['machine_end_gcode'] and profile['change_filament_gcode']
    out = ROOT / 'tests/out'
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        shutil.copyfile(BADGE, Path(tmp) / 'badge.3mf')
        (Path(tmp) / 'machine.json').write_text(json.dumps(profile), encoding='utf-8')
        subprocess.run([exe, '--load-settings', 'machine.json', '--nozzle-volume-type', 'Standard,Standard',
                        '--slice', '0', '--export-3mf', 'plate.gcode.3mf', 'badge.3mf'],
                       cwd=tmp, check=True, timeout=180)
        check_slice(Path(tmp) / 'plate.gcode.3mf')
