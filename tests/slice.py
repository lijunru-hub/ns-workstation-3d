"""单色切片回归。PrusaSlicer CLI 生成临时刀路。双色铭牌项目另用 badge_slice.py 验证。"""
import sys, re, subprocess, tempfile, json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXE=sys.argv[1] if len(sys.argv)>1 else 'prusa-slicer'
custom='--custom' in sys.argv[2:]
models=ROOT/'tests'/'out'/'custom' if custom else ROOT/'models'
colors=models if custom else models/'color'
solid_parts={'shorthook','cliph','clipv'}
reports=[]


def check_join(code):
    """两孔距 20，每孔 8 条轴向筋。按实际线宽估算中段筋顶与基孔半径，单位 mm。"""
    import numpy as np
    import shapely as sh
    from board_slice import layers, OFFSET

    centers = np.array([[118, 128], [138, 128]]) - OFFSET
    angles = np.arange(16) * np.pi/8
    # 交替探测筋顶及两筋之间的孔壁。探针位于孔内，避免量到对面或相邻的筋。
    probes = sh.points(centers[:, None, :] + 3.6*np.column_stack((np.cos(angles), np.sin(angles))))
    readings = []
    for z, paths, kinds in layers(code):
        assert not any(k.startswith('Support') for k in kinds)
        lines = sh.linestrings(paths[:, :4].reshape(-1, 2, 2))
        radii = 3.6 + (sh.distance(probes[:, :, None], lines) - paths[:, 4]/2).min(axis=2)
        assert radii.min() > 3.90, (z, '孔内有多余刀路')
        if .4 <= z <= 2.4:
            tips, walls = radii[:, ::2], radii[:, 1::2]
            assert np.allclose(tips, 3.96, atol=.04) and np.allclose(walls, 4.25, atol=.05), z
            readings.append(tips)
    assert len(readings) == 11
    print(f'两孔各 8 条筋，11 层筋顶半径估算 {np.min(readings):.3f}–{np.max(readings):.3f} mm')


with tempfile.TemporaryDirectory() as work:
    for stl in sorted(models.glob('*.stl')):
        key=stl.stem
        counts=[]
        # PrusaSlicer 2.7.2 将 3MF 的两个组件分别落床，不能用它验证拓竹项目的分色。
        sources=[stl] if key=='novosns' else [stl,next(colors.glob(key+'_*.3mf'))]
        for src in sources:
            path=Path(work)/'part.gcode'
            cmd=[EXE,'--export-gcode','--center','128,128','--bed-shape','0x0,256x0,256x256,0x256',
                 '--nozzle-diameter','0.4','--layer-height','0.2','--first-layer-height','0.2',
                 '--perimeters','4','--fill-density','100%' if key in solid_parts else '20%',
                 '--brim-width',{'cable':'6','duct':'8','mail':'5'}.get(key,'0'),
                 '--output',str(path)]
            if key in solid_parts:
                cmd += ['--fill-pattern', 'rectilinear']
            if key.startswith('paper_') or key in ('board','bin','shelf','paper','phone','glasses','bridge','bits','mail','comb','reel','novosns'):
                cmd+=['--support-material','--support-material-threshold','36']
            proc=subprocess.run(cmd+[str(src)],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            warn=[line for line in proc.stdout.splitlines() if re.search(r'warning|error',line,re.I)]
            if proc.returncode or warn:print(proc.stdout)
            assert not proc.returncode and path.is_file()
            code=path.read_text(errors='replace')
            layers=code.split(';LAYER_CHANGE')[1:]
            assert layers and all(re.search(r'^G1 (?=.*[XY]-?\d)(?=.* E[0-9])',l,re.M) for l in layers),src
            if key=='join':
                assert not warn and len(layers)==16
                check_join(code)
            if key in ('cliph','clipv'):
                assert not warn and len(layers)=={'cliph':24,'clipv':52}[key]
                assert all(';TYPE:Support' not in l and ';TYPE:Bridge' not in l for l in layers)
            counts.append(len(layers))
            reports.append({'model':src.name,'layers':len(layers),'warnings':warn})
            print(src.name,len(layers),warn,flush=True)
            path.unlink()
        if len(sources)==2:
            assert counts[0]==counts[1]
assert reports
(ROOT/'tests'/('custom-slicing.json' if custom else 'slicing.json')).write_text(json.dumps(reports,indent=2))
