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
# 单独提供试配套件，已装圆柱的用户可只取连接片。
post_files = ['models/board.stl', 'models/join.stl', 'samples/round-post/post_pair.stl',
              'models/color/board_6488dc.3mf', 'models/color/join_8996aa.3mf',
              'preview/post-fit.png', 'preview/join.png', 'preview/board.png']
post_kit = ROOT/'圆背柱与防滑连接片.zip'
with ZipFile(post_kit, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
    for name in post_files:
        archive.write(ROOT/name, name)
    instructions = '''圆背柱与防滑连接片   /   单位 mm
已有 Ø8 圆背柱的板，可先只印 models/join.stl。每道板缝 1 件，两个柱心相距 20。
整板和双柱试片的柱心均为 Ø3 圆通孔，分别贯通 11.5 和 8.9。
新板试配可先印 samples/round-post/post_pair.stl 和 models/join.stl 各 1 件。
试片和连片平放，免支撑。用同批 PETG、0.4 喷嘴、0.2 层高、4 圈壁、20% 填充，比例 100%。
连片大孔口朝向板背。两孔一起对正，平行按入。每孔 8 条筋顶名义单边压量 0.04，太紧时请勿硬压。
实物松紧取决于打印偏差，暂未试装或测载。先托住两板，装好下侧连片后再一起上轨，板重由背钩承受。
models/board.stl 为 240 × 240 整板，正面贴床，四根圆柱和背钩朝上，三处钩唇下加局部支撑。
models/color 里的 3MF 与对应 STL 二选一，3MF 仅含模型和显示色，切片时请设置打印参数。
'''
    archive.writestr('打印与安装.txt', instructions.replace('\n','\r\n').encode('utf-8-sig'))
with ZipFile(post_kit) as archive:
    assert not archive.testzip() and all(archive.read(n) == (ROOT/n).read_bytes() for n in post_files)

badge=models/'color'/'novosns_268e94.3mf'
with ZipFile(ROOT/'Novosns-铭牌.zip','w',compression=ZIP_DEFLATED,compresslevel=7) as archive:
    archive.write(models/'novosns.stl','novosns.stl')
    archive.write(badge,badge.name)
    for picture in ('novosns-mounted.png','novosns.png','novosns-back.png','novosns-slice.png'):
        archive.write(ROOT/'preview'/picture,picture)
    instructions="""Novosns 洞洞板装饰铭牌
只打印一件。双色请用 3MF，单色请用 STL。效果图中的洞洞板不随件打印。
牌面 118 × 36 mm，厚 3.6 mm，含背扣共 11.8 mm。请保留原尺寸。

双色打印
在 Bambu Studio 中选择「打开项目」，加载 novosns_268e94.3mf。仅导入几何可能丢失耗材设置。
1 号青绿色打印牌面，2 号象牙白打印凹字和图标底面、背板及背扣。字面朝下，查看底面可见双色。
按 H2D、0.4 mm 标准喷嘴、PETG Basic、0.2 mm 首层和层高、4 圈壁、20% 填充配置。
切片后确认前 4 层为青绿，第 5 层开始为象牙白。无需再加换色指令。核对设备、喷嘴和实际料槽。
novosns-slice.png 为 Bambu Studio 切片后前五层刀路的底面投影，已转到阅读方向。
只在两个背扣下加支撑，避免在凹字内生成支撑。打印后清理扣口和背面浅窝。
PrusaSlicer 2.7.2 会把双色项目分件落床。请改用 STL，按上述层高在第 5 层开始前手动换色。

安装
适用本项目厚 5 mm 的洞洞板，同一排选相距 80 mm 的两个完整孔，中间隔一个孔。
硬扣夹口 5.2 mm，板后最深伸出 3.2 mm，另留活动余量。两扣同时插入，再下放 7.2 mm。仅作装饰。
已完成数字装配与切片检查，未实物试装。
"""
    archive.writestr('打印与安装.txt',instructions.replace('\n','\r\n').encode('utf-8-sig'))
with ZipFile(ROOT/'Novosns-铭牌.zip') as archive:
    assert not archive.testzip() and archive.read(badge.name)==badge.read_bytes()
# 理线夹的独立试装包不含原板，避免重复打印已有的洞洞板。
with ZipFile(ROOT/'洞洞板理线夹.zip','w',compression=ZIP_DEFLATED,compresslevel=7) as archive:
    for key in ('cliph','clipv'):
        archive.write(models/(key+'.stl'),key+'.stl')
        color=next((models/'color').glob(key+'_*.3mf'))
        archive.write(color,'color/'+color.name)
    for image in ('clips.png','clips-mounted.png'):
        archive.write(ROOT/'preview'/image,image)
    for source in ('clips.py','rail.py','peg.py','requirements.txt'):
        archive.write(ROOT/'cad'/source,'cad/'+source)
    guide='''洞洞板理线夹  /  先各试一件
cliph 横走线，宽侧面朝下。clipv 竖走线，扣顶和线槽端面一起贴床。
STL 和 color 文件夹内的单色 3MF 二选一，保留方向和 100% 比例。
建议 PETG、0.4 mm 喷嘴、0.2 mm 层高、4 圈壁、100% 直线填充，免支撑。
按原板 5 mm 板厚、5.32 × 15.32 mm 竖长整孔设计。夹口 5.1 mm。板后至少 3 mm，居中伸出 2.05 mm，贴板最深 2.10 mm。
每夹一根外径不超过 4.5 mm 的线。横夹从下端送入线身再推向圆槽，竖夹从背面放线。
两款都把背扣对准竖长整孔，从正面直推，再下放 7.2 mm。拆卸时先提起再向前取下。
线身留松量，勿当作承重挂钩。已经数字装配与切片检查，尚未实物试装。
'''
    archive.writestr('打印与安装.txt',guide.replace('\n','\r\n').encode('utf-8-sig'))
with ZipFile(ROOT/'洞洞板理线夹.zip') as archive:
    assert len(archive.namelist())==11 and not archive.testzip()

new_parts=['paper','phone','glasses','bits','mail','bridge','duct','comb','reel','dock','novosns','shorthook','cliph','clipv']
with ZipFile(ROOT/'新增配件.zip','w',compression=ZIP_DEFLATED,compresslevel=7) as archive:
    for key in new_parts:
        archive.write(models/(key+'.stl'),key+'.stl')
        color=next((models/'color').glob(key+'_*.3mf'))
        archive.write(color,'color/'+color.name)
        archive.write(ROOT/'preview'/(key+'.png'),'preview/'+key+'.png')
    notes=json.loads((models/'manifest.json').read_text(encoding='utf-8'))
    archive.write(ROOT/'preview'/'shorthook-mounted.png','preview/shorthook-mounted.png')
    archive.write(ROOT/'preview'/'clips-mounted.png','preview/clips-mounted.png')
    lines=['新增配件 · 每款任选 STL 或 3MF 打印一次。铭牌 3MF 为双色工程。安装姿态见 preview 目录。','打印尺寸为 X × Y × Z，单位 mm。挂件推荐 PETG、0.4 mm 喷嘴、0.2 mm 层高、4 圈壁。双孔短挂钩和横竖理线夹用 100% 直线填充，其他配件从 20% 起步。请先试装。','抽纸包建议不超过宽 180 × 高 112 × 厚 74 mm。']
    for key in new_parts:
        info=notes[key]
        lines+=['',info['name']+'  '+key+'  '+' × '.join(map(str,info['size'])),info['notes']]
    archive.writestr('打印说明.txt','\r\n'.join(lines).encode('utf-8-sig'))
with ZipFile(ROOT/'新增配件.zip') as archive:
    assert len(archive.namelist())==3*len(new_parts)+3 and not archive.testzip()

# 将两种夹口的正式件与新试板单独交付，不带原板、旧试件和其他接口。
pegs = {k: v for k, v in notes.items() if v['pegs']}
assert len(pegs) == 15 and {k for k, v in pegs.items() if v['throat'] == 5.1} == {'cliph', 'clipv'}
assert all(v['throat'] in (5.1, 5.2) for v in pegs.values())
straight = SAMPLES/'straight-two'
kit = ROOT/'洞洞板-5.2硬扣与5.1理线夹及直孔试板.zip'
guide = [
    '双面直孔试板、13 款 5.2 mm 纯硬扣和 2 款 5.1 mm 单孔理线夹  /  单位 mm',
    '试板在 straight-two。先用 hook 单孔挂钩试插，或用 bin 双扣收纳盒核对孔距和浅窝。',
    '试板只有横向两孔。双孔短挂钩需同列两孔，大跨度配件需对应整孔阵列。',
    '试板正面贴床，PETG、0.4 喷嘴、0.2 层高、4 墙、15% Gyroid，免支撑。',
    '小板沿用 0.15 象脚补偿，首层刀路孔宽估计 5.62，后续 5.32。核对实际床温和机型后再切片。',
    '配件保持文件方向。PETG、0.4 喷嘴、0.2 层高、4 墙、20% 填充起步，特别要求见各款说明。',
    '每件 STL 和 3MF 二选一。铭牌用打开项目，1 号青绿印牌面，2 号象牙白印凹字、图标底面与背扣。',
    '清掉夹口和浅窝内的支撑。先抬高 7.2 直推，再下放。板厚 5 时两款理线夹前后合计余 0.10，其他款合计余 0.20。',
    '普通背舌贴板时伸出 3.2，另留活动余量。净空仅 3 时只用两款薄舌理线夹。',
    '双面直孔试板配 5.2 试装合适。5.1 理线夹已做数字装配和切片检查，未实物试装。均未测载。打印尺寸依次为 X × Y × Z。'
]
with ZipFile(kit, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
    for file in ('board_straight.stl','board_straight.step','board_straight.3mf','preview.png','bambu_paths.png','SHA256SUMS'):
        archive.write(straight/file, 'straight-two/'+file)
    archive.write(ROOT/'preview/peg-fit.png', 'peg-fit.png')
    for key, info in pegs.items():
        for path in (models/(key+'.stl'), next((models/'color').glob(key+'_*.3mf')), ROOT/'preview'/(key+'.png')):
            archive.write(path, path.relative_to(ROOT))
        guide.extend(['', f"{key}  {info['name']}  " + ' × '.join(map(str, info['size'])), info['notes']])
    archive.writestr('打印与试装.txt', '\r\n'.join(guide).encode('utf-8-sig'))
with ZipFile(kit) as archive:
    assert len(archive.namelist()) == 3*len(pegs)+8 and not archive.testzip()
with (models/'catalog.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer=csv.writer(f)
    writer.writerow(['名称','打印尺寸 X × Y × Z (mm)','无色 STL','预览色 3MF','打印与安装'])
    for key,meta in json.loads((models/'manifest.json').read_text(encoding='utf-8')).items():
        color=next((models/'color').glob(key+'_*.3mf'))
        writer.writerow([meta['name'],' × '.join(f'{n:g}' for n in meta['size']),key+'.stl','color/'+color.name,meta['notes']])
files=['index.html','焕新工位.html','抽纸盒定制.html','README.md','CONTRIBUTING.md','docs/deployment.md','Dockerfile','compose.yaml','nginx.conf','.dockerignore','.gitattributes','build.mjs','thumbs.mjs','package.json','package-lock.json','.gitignore',
       'compose.auto.yaml','deploy/site_sync.py','.github/workflows/site.yml',
       'preview/clips-mounted.png','preview/clips.png','preview/peg-fit.png','preview/board-section.png',
       'preview/post-fit.png','samples/round-post/post_pair.stl',
       'preview/novosns-mounted.png','preview/novosns-back.png','preview/novosns-slice.png','preview/shorthook-mounted.png',
       'preview/paper-editor.png','preview/paper-back.png','preview/paper-mobile.png',
       'preview/paper-sizes.png','preview/paper_150x90x65.png','preview/studio.png','preview/cables.png','preview/wall.png',
       'old_stl/3000.stl','preview/workspace.png','preview/example.png','preview/all.png','preview/mobile.png',
       'tests/slicing.json','tests/custom-slicing.json','cad/requirements.txt']
if (ROOT/'plan.md').exists(): files.append('plan.md')
globs=['cad/*.py','src/*','tests/*.mjs','tests/*.py','models/*','models/color/*.3mf','samples/*','samples/straight-two/*']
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
