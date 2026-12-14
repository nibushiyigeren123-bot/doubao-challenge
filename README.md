# 击杀豆包挑战赛

**赢了 104 场的选手只排第 18，冠军只赢了 18 场。** 这场娱乐赛只有一个排名标准，裁判把多少个豆包的出局记在你的名下？

这是基于 [《克隆大作战》原视频](https://www.bilibili.com/video/BV1k31RzpEKx/) 和 [Meow AI Arena 上游程序](https://github.com/kijinseija114/meow-ai-arena/tree/262ec02493d111448c0db48a228c989d81ac7138/boomerang-team) 做的非官方加赛。13 个模型当时写下的 23 份 C++ 程序共用一张榜单。个人版、团队版一律单人出场，豆包自己也上场。整个比赛在本地运行，无需模型账号或在线推理。

[查看 23 份程序的排名](delivery/击杀榜.csv) · [赛后报告](delivery/赛后报告.md) · [正赛逐局](delivery/正式逐局.csv) · [修复前后](delivery/修复前后.csv) · [未修对照逐局](delivery/未修对照逐局.csv)

## 先看一局

[下载完整程序 ZIP](https://github.com/nibushiyigeren123-bot/doubao-challenge/archive/refs/heads/main.zip)，解压到一个路径较短的目录，保留子目录结构。用 Chrome 或 Edge 打开以下本地页面，无需服务器或编译器。

- `delivery/index.html` 是交互榜单。切换地图，点开选手名查看战绩与回放。「38」和「62」分别打开这个版本在两张图上的最高击杀局。
- `delivery/精选回放.html` 收录两图纪录、豆包内战、零杀胜局与同开局修前修后对照。按空格播放或暂停，左右键逐步看，End 直接到结算。
- `delivery/零杀获胜.html` 展示团队版 Fable 在火山口的例子。种子 1，单人在左，38 个敌方角色全部无归属跌落，挑战者获胜却得了 0 分。

仓库含赛事实验程序、离线战术回放和成绩。影片中的体素角色、配音与成片不在源码包内。表格里的回放 ZIP 路径按完整复赛的输出目录填写，仓库提供逐局统计、裁判指纹与选出的代表局。

## 自己跑四局

复赛使用 **Windows 64 位、Python 3.11 或更新版本和带 C++17 的 MinGW-w64 g++**。本次使用 Windows 11、Python 3.14、WinLibs g++ 16.2。将编译器的 bin 目录加入 PATH，也可以用环境变量 `CXX` 指向 g++.exe。上游裁判依赖 Windows API。它按原比赛方式直接启动本地可执行程序，只运行自己信任的源码。

在包含 `demo.py` 的目录打开 PowerShell，执行以下命令。离线运行只用 Python 标准库。

```powershell
python --version
g++ --version
python -B -X utf8 demo.py
```

首次会编译裁判和双方选手。默认赛程是修复版豆包对原版豆包，两张地图各左右换边一次。终端的 `K` 是归属击杀，`TO` 和 `exit` 的两个数依次为单人席、敌队。出现“四局已核对”后，打开末行提示的 `results/demo-…/index.html` 即可看刚刚打出的四局。

换成团队版 Sol，或让单人豆包也保持原版，可以这样跑。

```powershell
python -B -X utf8 demo.py 12_sol --seed 2
python -B -X utf8 demo.py 11_doubao --raw
```

默认每次建新目录，旧结果会保留。程序编号可在 [总榜](delivery/击杀榜.csv) 第二列找到。

## 赛制和计分

| 地图 | 敌方人数 | 每份程序的正赛 |
| --- | ---: | ---: |
| [火山口](upstream/boomerang-team/workspace/maps/caldera.txt) · 原图 | 38 | 32 个种子 × 左右两侧 |
| [环火台](maps/rim.txt) · 新增扩容图 | 62 | 32 个种子 × 左右两侧 |

每份程序 128 局，合计 2,944 局。局号从 00 到 63，偶数局单人在左，奇数局单人在右。种子依次从 1 到 32。环火台采用双桥和中心岛，出生区留有缓冲。[部署检查](maps/rim-check.json) 覆盖了 512 个种子和两侧，开场静止 8 步没有角色跌落。

- **正赛**只对单人席加限时保护。对面所有角色都由上游[原版豆包策略](upstream/boomerang/bots/doubao-seed-evolving/player.cpp)与[原配克隆适配代码](upstream/boomerang-team/clone-bots/doubao-seed-evolving/player.cpp)编译。豆包对战豆包时，用队号、席号与程序路径区分双方。
- **对照组**把单人席也还原，使用相同的地图、种子与左右侧再打 2,944 局，单列成绩。两组的敌方程序、地图和裁判在每张图上分别一致。
- **排名**取两个赛场的归属击杀之和，同分并列。飞镖、挥砍、踢落三项之和必须与裁判给单人席的击杀数一致。敌方误伤、无归属跌落和幸存者单列。失败局也能得分。

| 本次存档 | 单人归属击杀 | 单人超时次数 | 单人异常停机次数 |
| --- | ---: | ---: | ---: |
| 未修对照 | 11,351 | 15,587 | 654 |
| 限时修复正赛 | 18,156 | 316 | 0 |

裁判普通步限时 10 毫秒，首步 1,000 毫秒。一次超时会让该步动作失效，累计 20 次超时会停止该局程序。内部保护通过单调时钟提前结束部分搜索，尽量交回已完成的动作。保护触发、裁判超时、进程停机是三种不同记录。提前停止搜索可能改变决策，系统负载、敌方超时和后续动作也会影响复赛，表中差值不能全归因于补丁。

## 从程序找到每一处改动

`11_` 开头的是第 11 集 13 份个人赛程序，`12_` 是第 12 集 10 份团队赛程序。千问、MiMo 和豆包只有个人版。下面的生成器会先核验上游 Git blob，沿用作者的适配步骤，再生成可编译的单人席源码。

- [23 份展开后的 C++](entrants) · [逐份改动](changes) · [公用计时保护](league/limit.hpp) · [编译入口](league/make.py)
- [Astra、Sol](fixes/openai.py) · [Fable、Opus、Kimi](fixes/claude.py) · [Carbon、Hydrogen](fixes/gemini.py) · [DeepSeek、GLM、Grok](fixes/others.py) · [千问、MiMo、豆包](fixes/personal.py)

`entrants/` 与 `changes/` 是本次比赛的对阅副本。要修改限时逻辑，请编辑 `fixes/` 或 `league/limit.hpp`，编译会重新生成 `build/fixed/source/`。原始程序固定在上游提交 [262ec02](https://github.com/kijinseija114/meow-ai-arena/commit/262ec02493d111448c0db48a228c989d81ac7138)。保留原始字节才能核验，请勿批量转换上游文件的换行符。

## 核对已发布的赛果

```powershell
python -B -X utf8 verify.py
python -B -X utf8 tests/test_ledger.py -v
```

第一条不启动裁判。它核查 56 个上游文件、23 份补丁、两组赛程的 5,888 行计分、静态榜单与 25 个离线回放页面中 145 个嵌入片段的散列及终局。多个页面会选中同一局。第二条用两组去掉机器路径的预赛样例，测试阵营互换、错误归属、重复局、回放改动和超时终止等边界。

## 完整复赛

用新目录依次跑正赛、对照并生成新榜单。两轮都是单工作进程，每轮 2,944 局，会自动编译所需程序。若只想预编译，执行 `python -B -X utf8 league/make.py --jobs 4`，加 `--raw` 可预编译对照组。

```powershell
python -B -u -X utf8 league/match.py --workers 1 --out results/my-fixed --resume
python -B -u -X utf8 league/match.py --workers 1 --raw --out results/my-control --resume
python -B -X utf8 league/audit.py --root results/my-fixed --local-build
python -B -X utf8 league/audit.py --root results/my-control --raw --local-build
python -B -X utf8 league/report.py --base results/my-fixed --control results/my-control --out results/my-board --local-build
```

新榜单入口是 `results/my-board/index.html`。`--local-build` 允许本机重编产生不同的二进制散列，仍校验每组的赛程、源码、地图、席位、回放与裁判记录。要在复赛后提取同开局的一对回放，可执行以下命令。

```powershell
python -B -X utf8 league/replay.py 11_doubao rim 11 右 --pair --base results/my-fixed --control results/my-control --out results/doubao-pair.html
```

日志位于输出目录下的 `地图编号/程序编号/`。优先查看 `arena.log`、`summary.json` 与 `games.jsonl`。精确的赛程和原始回放见 `schedule.txt`、`replays.zip`。修复组另有 `timing.json`。这些运行文件可能带有你电脑的路径。`--resume` 会复用已完成且条件一致的分组，未写完的分组请另行保留后换目录重跑。若上游文件校验不通过，先重新解压原始 ZIP。仅在需要联网补回缺失文件时才需安装 `requests` 并执行 `python provenance/retrieve.py`。

## 致谢

感谢「喵了个猫了个咪了个猫」的 [Meow AI Arena](https://github.com/chen-006/meow-ai-arena)、Hakurei_Seija 的[克隆挑战](https://github.com/kijinseija114/meow-ai-arena/tree/262ec02493d111448c0db48a228c989d81ac7138) 和原参赛作者。原始裁判、SDK、选手源码、克隆适配与火山口地图来自上述项目，原始版权声明与 [MIT 许可](upstream/LICENSE) 随附。这里的环火台、限时改动、统计与离线观赛工具用于这次非官方加赛。
