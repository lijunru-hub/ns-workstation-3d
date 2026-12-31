# NS Workstation 3D 开发指南

先按修改目标找入口。打印和使用说明见 [README](README.md)，部署、故障定位和回退见 [发布手册](docs/deployment.md)。

| 本次要改什么 | 优先读哪些文件 | 先跑哪项验证 |
|---|---|---|
| 新增或修改打印件 | [CAD 入口](cad/build.py)、[目录与吸附](src/rules.js)、[模型库分组](src/main.js) | 先渲染三视图，再按下文导出并回读 |
| 移动、拼板、换轨和导入 | [规则](src/rules.js)、[拾取与拖动](src/stage.js)、[定位图](src/assembly.js) | `node tests/rules.mjs` 和 `node tests/spans.mjs` |
| 定制纸盒或其他变体 | [规格](src/paper.js)、[建网](src/paperMesh.js)、[编辑器](src/paperDialog.js) | `npm test`，再查下文的边界与实物装配检查 |
| 颜色、3MF 或数量 | [导出](src/export.js)、[独立校验](tests/verify.py) | `node tests/paper-export.mjs`，用 Python 回读实际 ZIP |
| 桌面摆件、装入效果或场景 | [模型](src/furniture.js)、[演示物](src/details.js)、[示例](src/layouts.js) | `npm run build` 后运行 `npm run browser` |
| 网页入口或镜像 | [构建](build.mjs)、[Dockerfile](Dockerfile)、[Nginx](nginx.conf) | `node tests/deployment.mjs`，再对真实服务运行同一脚本 |

## 让一个新配件出现在网页和打印包里

以新增双钩配件为例。全程使用同一个短英文型号 ID，显示名称单独维护。旧配置和导出文件名都依赖 ID。

1. **定义实体。** 在 [cad/peg.py](cad/peg.py) 或同类模块顶部声明毫米尺寸。`build()` 返回以型号为键的安装态网格。同步提供 `ROT`、`NOTES` 和挂钩横向偏移 `PEGS`。挂点不在同一行时增加等长的 `PEG_Y`，向下为负，省略时各点同高。见 [双孔短挂钩](cad/shorthook.py)。在 [cad/build.py](cad/build.py) 注册 `TITLES`。新模块还需要加入默认模块列表。
2. **核对接口。** 复用已有挂钩截面。把壁厚、夹口、圆角和打印朝向作为独立参数。承重外壳至少 1.6 mm，受力内角至少 R1，配合单边留 0.2–0.3 mm。5 mm 洞洞板的硬扣按试装选定夹口 5.2 mm，居中前后各余 0.10 mm。仅横、竖单孔理线夹在 `cad/clips.py` 使用 5.1 mm，前后各余 0.05 mm。改动接口后重跑 `python cad/peg_patch.py`，再构建网页。先看等轴测、正视和首层仰视，再导出。`--modules peg` 可用于局部预览，正式 `--export` 要覆盖全部登记型号。
3. **接入交互。** 在 [src/rules.js](src/rules.js) 的 `definitions` 选择 `peg`、`rail` 或 `desk`，配置默认色与说明。加入 [src/main.js](src/main.js) 的 `collections`。需要装入物时同步检查 [src/details.js](src/details.js) 与 [src/thumbs.js](src/thumbs.js)。仅预览的办公摆件放在 `props`，由 `furniture.js` 绘制，排除出打印清单。
4. **补齐验证。** 更新 [tests/verify.py](tests/verify.py) 的 `PARTS` 或 `PROPS`、[全型号样例](tests/sample.mjs) 和 [切片参数](tests/slice.py)。多钩件另查 [跨板规则](tests/spans.mjs) 的数量断言与 [装配脚本](tests/spans.py) 的模块、`REQUIRED`、钩数和行号。固定件测试当前覆盖双钩、四钩，纸盒六钩另由 [fit_custom.py](tests/fit_custom.py) 验证。
5. **重建发布物。** 同步检查 [tests/package.py](tests/package.py) 中的型号总数和增量配件包范围。换默认色时核对 `models/color/` 是否残留同型号旧色文件，打包和切片脚本会取首个匹配项。删除旧型号前先安排配置迁移。

### 哪份数据决定什么

| 输入与命令 | 产物及检查点 |
|---|---|
| `python cad/build.py` | `preview/all.png` 和各件三视图，最后一列深蓝为首层 |
| `python cad/build.py --export` | `models/*.stl` 与 `models/manifest.json`，用 `python tests/verify.py` 回读 |
| `python cad/peg_patch.py` | 从固定纸盒提取 `src/pegPatch.json`。改原版纸盒或背扣时核对固定提取锚点和根部边界 |
| `node thumbs.mjs` → `npm run build` | Chrome 渲染 `src/thumbs.json`，再把缩略图、STL 和前端打入三份独立 HTML |
| `node tests/sample.mjs` | 生成全色 ZIP 与 `models/color/*.3mf`，方便逐件核对 |
| `npm run browser` → `python tests/package.py` | 浏览器生成样例、截图和测试下载。打包脚本再写 `models/catalog.csv`、示例 SVG 和本地分发包 |

命令在仓库根目录执行。初次安装和完整测试顺序见 [复现步骤](README.md#参数化源码与复现)。Windows 可以在原生 Node.js 和 Chrome 中运行网页测试，CAD 与切片用 WSL 的 Python 环境，二者应指向同一份工作区。构建和浏览器测试会写入跟踪文件，提交前检查 `git status --short`。

## 几何和安装约定

- **洞洞板**由 [rail.py](cad/rail.py) 重建 [原件](old_stl/3000.stl) 的挂孔，保留 240 × 240 × 5 mm 板体、背钩和支柱。60 整孔与 12 边缘半孔全厚直壁，整孔 5.32 × 15.32 mm。用 `python cad/board_view.py` 检查孔心剖面，导出后运行 `tests/skadis.py`、`tests/interfaces.py` 和 `tests/board_slice.py` 核对截面、接口和刀路。工位尺寸可以校准，打印件保持原比例。
- **安装态**为 X 向右、Y 向上、Z 朝人。打印态以 Z 为高度，最低点为 0。按列向量记，`p_print = rot × p_mount + delta`。网页用 `rot` 的转置还原。清单的 `size` 是打印态尺寸，碰撞框使用安装态 `bounds`。
- **板坐标**以板顶中点为原点，`hx` 向右，`hy` 向下为负。主桌沿轨位置为 `u + hx`，侧桌为 `u − hx`，`u` 从内转角起算。`slots()` 逐钩匹配交错孔阵，`supports()` 返回每支钩实际落在哪块板。禁止把两块板的半孔当作完整承重点。
- **跨板**要求同轨、板中心相距 240 mm。`canSpan()` 先看挂点是否在不同列，随后逐孔检查。`shorthook` 以上孔为锚，`pegs=[0,0]` 和 `pegY=[0,-40]` 占用同列两个孔，不能跨缝。`parent` 和 `peer` 指向两块板，整个跨板件仅有一条实例记录。`joinedGroup()` 让跨板件关联的板一起移动。背柱连接片由 `joins()` 按接缝推导，配置中无需手写。只靠齐而没有跨板件的两块板可分开移动。
- **安装验证**分两层。网页用包围盒做布局检查，实际装配用 `tests/peg_fit.py`、`tests/interfaces.py`、`tests/spans.py` 和 `tests/fit_custom.py` 验证插入、下落与防脱。还需留出装卸空间并实物试装，数值结果不代表承重等级。

**核对例子**　两板沿主轨左右相邻，左板上放 `hx = 120、hy = −40` 的四钩纸盒。钩偏移为 −60、−20、20、60 mm。安装图从每块板左边起量，应分别标出左板 180、220 和右板 20、60 mm。清单应有两块板、一件连片和一个纸盒，共四件。

## 配置与定制件兼容

`version: 1` 的布局只保存物件参数及关系。增加字段时同步修改 `validated()` 的白名单、复制、撤销重做、导入导出和选中面板。导入时先校验完整布局，失败要保留当前工位。

- `paper` 缺少 `pack` 时仍用原版 STL。存在 `pack` 时，值为整包平放的长、宽、高，存储单位为整数 mm。挂起后依次对应水平、竖直、前后。即使传入原版适用的包体尺寸，也走定制网格流程。
- 用 `spec(o)` 查询实际孔位和包围盒。新增变体后，要让尺寸参与吸附缓存、场景刷新、选中框和导出分组。只改模型显示比例会同时改变挂钩和公差。
- `resizePaper()` 仅在原板或原板对上找最近合法位置。检查长 99/100、135/136、211/212 mm 三组切换点，确认挂钩间距、数量和孔行随之改变。无空位时保持原布局。
- `printable()` 排除摆件并补齐连接片，`groups()` 按型号、尺寸和导出颜色合并。检查同色不同尺寸、同尺寸不同色、重复件数量和旧 JSON。打印包默认导出 STL，指定色或保留全部预览色时使用 3MF。
- 铭牌 3MF 使用 [原位分色](src/badge.js) 和 [H2D 项目预设](src/badgeH2D.json)。预设取自 Bambu Studio 02.05.00.66 的 0.20mm Standard 和双份 PETG Basic，去掉机器 G-code，耗材色由导出器填写。字深改动时同步检查分界轮廓、封口和换色层。用 `tests/badge_slice.py` 验证真实刀路，用 `tests/deployment.mjs` 校验网页单件与静态 3MF 的解包结果。
- 多色成品在 Bambu Studio 中保留一个父物体，按独立调色区域建立具名子零件，共用打印坐标，逐件写入项目耗材编号。每个成品副本单独占一个 `build` 条目，内部零件保持原位。见 `src/export.js` 中的双色铭牌项目。

`npm test` 会运行五组 Node 测试并写入 `tests/out/param/`。定制几何变化时还需运行 `node tests/paper-range.mjs` 和 `python cad/custom_views.py`，检查 [九组预览](preview/paper-sizes.png)，再运行 `node tests/custom-models.mjs` 与 `python tests/fit_custom.py --require-color`。浏览器、Python、实际切片与部署检查均需单独执行。

更改示例时，核对 [双屏](samples/studio.json)、[理线](samples/cables.json) 和 [旧双屏](samples/dual-screen.json) 的配置往返、清单和安装图。当前分别为 27、11、12 件。若数量调整，先查连接片、摆件和重复型号，再同步对应测试的预期值。
