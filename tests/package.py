"""将离线成品、参数化源码、示例和验证记录放在同一个可移植的 ZIP 中。"""
import csv
import json
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
SAMPLES=ROOT/'samples'
SAMPLES.mkdir(exist_ok=True)
for ext in ('json','zip'):
    copyfile(ROOT/'tests'/'out'/('example.'+ext), SAMPLES/('dual-screen.'+ext))
for name in ('studio','cables','dual-screen'):
    with ZipFile(SAMPLES/(name+'.zip')) as archive:
        (SAMPLES/(name+'.svg')).write_bytes(archive.read('assembly.svg'))
models=ROOT/'models'
new_parts=['paper','phone','glasses','bits','mail','bridge','duct','comb','reel','dock','novosns','shorthook']
with ZipFile(ROOT/'新增配件.zip','w',compression=ZIP_DEFLATED,compresslevel=7) as archive:
    for key in new_parts:
        archive.write(models/(key+'.stl'),key+'.stl')
        color=next((models/'color').glob(key+'_*.3mf'))
        archive.write(color,'color/'+color.name)
        archive.write(ROOT/'preview'/(key+'.png'),'preview/'+key+'.png')
    notes=json.loads((models/'manifest.json').read_text(encoding='utf-8'))
    archive.write(ROOT/'preview'/'shorthook-mounted.png','preview/shorthook-mounted.png')
    lines=['新增配件 · 每款任选 STL 或同形的单色 3MF 打印一次。安装姿态见 preview 目录。','打印尺寸为 X × Y × Z，单位 mm。挂件推荐 PETG、0.4 mm 喷嘴、0.2 mm 层高、4 圈壁。双孔短挂钩用 100% 直线填充，其他配件从 20% 起步。请先试装。','抽纸包建议不超过宽 180 × 高 112 × 厚 74 mm。']
    for key in new_parts:
        info=notes[key]
        lines+=['',info['name']+'  '+key+'  '+' × '.join(map(str,info['size'])),info['notes']]
    archive.writestr('打印说明.txt','\r\n'.join(lines).encode('utf-8-sig'))
with ZipFile(ROOT/'新增配件.zip') as archive:
    assert len(archive.namelist())==3*len(new_parts)+2 and not archive.testzip()
with (models/'catalog.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer=csv.writer(f)
    writer.writerow(['名称','打印尺寸 X × Y × Z (mm)','无色 STL','预览色 3MF','打印与安装'])
    for key,meta in json.loads((models/'manifest.json').read_text(encoding='utf-8')).items():
        color=next((models/'color').glob(key+'_*.3mf'))
        writer.writerow([meta['name'],' × '.join(f'{n:g}' for n in meta['size']),key+'.stl','color/'+color.name,meta['notes']])
files=['index.html','焕新工位.html','抽纸盒定制.html','README.md','CONTRIBUTING.md','docs/deployment.md','Dockerfile','compose.yaml','nginx.conf','.dockerignore','.gitattributes','build.mjs','thumbs.mjs','package.json','package-lock.json','.gitignore',
       'compose.auto.yaml','deploy/site_sync.py','.github/workflows/site.yml',
       'preview/novosns-mounted.png','preview/novosns-back.png','preview/shorthook-mounted.png',
       'preview/paper-editor.png','preview/paper-back.png','preview/paper-mobile.png',
       'preview/paper-sizes.png','preview/paper_150x90x65.png','preview/studio.png','preview/cables.png','preview/wall.png',
       'old_stl/3000.stl','preview/workspace.png','preview/example.png','preview/all.png','preview/mobile.png',
       'tests/slicing.json','tests/custom-slicing.json','cad/requirements.txt']
if (ROOT/'plan.md').exists(): files.append('plan.md')
globs=['cad/*.py','src/*','tests/*.mjs','tests/*.py','models/*','models/color/*.3mf','samples/*']
for pattern in globs:
    files.extend(p.relative_to(ROOT).as_posix() for p in sorted(ROOT.glob(pattern)) if p.is_file())
files.extend('preview/'+p.stem+'.png' for p in sorted(models.glob('*.stl')))
assert len(files)==len(set(files))
with ZipFile(ROOT/'桌面工坊.zip','w',compression=ZIP_DEFLATED,compresslevel=7) as archive:
    for file in files: archive.write(ROOT/file,file)
with ZipFile(ROOT/'桌面工坊.zip') as archive:
    assert not archive.testzip()
    assert archive.read('index.html')==(ROOT/'index.html').read_bytes()
    assert archive.read('焕新工位.html')==(ROOT/'焕新工位.html').read_bytes()
    stls=[Path(p).stem for p in archive.namelist() if p.startswith('models/') and p.endswith('.stl')]
    colors=[Path(p).stem.rsplit('_',1)[0] for p in archive.namelist() if p.startswith('models/color/') and p.endswith('.3mf')]
    assert sorted(stls)==sorted(colors)==sorted(notes)
    assert archive.read('抽纸盒定制.html')==(ROOT/'抽纸盒定制.html').read_bytes()
    print(len(files),'files, ZIP verified')
