<p align="center">
  <a href="https://store.steampowered.com/app/4459590/Slotbound/">
    <img src="https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/4459590/9abceb76e4f410fd6cbe4732b0004bdd37f2dcdc/library_hero.jpg" width="100%" alt="Slotbound 官方 Steam 横幅 · 点击前往 Optima Arch 的游戏商店页">
  </a>
</p>

<h1 align="center">Slotbound Lab</h1>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
  &nbsp; | &nbsp;
  <a href="#快速开始">快速开始</a> ·
  <a href="#第一个实验">配装实验</a> ·
  <a href="#战斗回放">回放</a> ·
  <a href="#ai-批量实验">AI 接入</a> ·
  <a href="#无尽模式研究">无尽模式研究</a>
</p>

在本机模拟 [Slotbound](https://store.steampowered.com/app/4459590/Slotbound/) 战斗、回放战报。让两套阵容分别迎战同一批敌人，追踪每个角色的伤害来源，或让 AI 批量测试配装。

**Python 3.9+** · 仅用标准库 · 支持离线运行 · [下载 ZIP](https://github.com/Xyntax/slotbound-lab/archive/refs/heads/main.zip) · [玩家指南](sandbox.md) · [AI 接入指南](AGENTS.md)

## 目前支持

| 功&#8288;能&#8288;分&#8288;类 | 下载公开仓库即可使用 | 另行接入本地战斗适配器后 |
|---|---|---|
| **角色配装** | [155 种角色形态](data/catalog.json)，可设 1–50,000 级，含 125 个简化的职业技能模型和 33 种 I–V 级刻印 | 按角色形态解析职业技能，可为符合条件的角色依次配置三项觉醒 |
| **地图站位** | 每队 1–8 人，拖动角色调整站位，也可以逐席输入 X、Y 坐标 | 可选 **6 张地图、第 1–1500 波**，对照指定站位和实际出生位置 |
| **自动战斗** | [Squad lab](squad.md) 提供普通兵群、密集涌入、远程、审判和单体 Boss 五种模拟场景 | 跳过前置波次，直接在指定地图自动模拟普通波、审判波或 Boss 波 |
| **战斗回放** | 播放[内置战报](data/battle.json)或导入本地战报，沿时间轴查看全程移动轨迹、生命变化、弹体和分魂 | 记录新的战斗，自定义采样间隔，最细可设为每次更新采样一次 |
| **角色统计** | 逐角色查看伤害来源、承伤、治疗、击杀、施法和模拟触发事件，导出 JSON 或 CSV | 记录结算面板、技能与物品伤害、生命与护盾承伤、治疗、击杀及状态变化 |
| **批量实验** | 通过 [JSON Lines 接口](examples/requests.jsonl) 批量进行配对实验，或查询已有战斗记录 | 只读载入当前备战存档，沿用存档阵容和波次。可在内存中临时调整站位 |

> [!NOTE]
> 公开版采用近似模型，无需安装游戏即可模拟和看回放。指定地图与波次发起新战斗、配置觉醒、读取存档都需要单独的本地适配器。仓库提供[适配器接口说明](battle.md#optional-adapter-interface)，未附带适配器实现。仅安装游戏无法开启这些功能。

## 快速开始

```sh
git clone https://github.com/Xyntax/slotbound-lab.git
cd slotbound-lab
python3 sandbox.py
```

如果下载了 ZIP，解压后在项目目录运行 `python3 sandbox.py` 即可。终端会打印三个本地网址，端口在启动时自动分配。按 **Ctrl+C** 可停止服务。

| 打开页面 | 可以先试什么 |
|---|---|
| **[Squad lab](squad.md)** · `/squad` | 选择预设，点击 **Copy A → B**，在 B 队只改一个站位或一枚刻印，再点 **Compare squads**。 |
| **[Battle lab](battle.md)** · `/engine` | 播放内置的第 93 波模拟回放。展开 **Observed events**，点击时间戳跳到对应的采样画面。 |
| **[Boss waves](env.md)** · `/` | 固定八名 1000 级炽天使，测试第 6 图第 1000、1100、1200、1300 波的 Boss 刻印分配。模型默认队伍全程存活。 |

## 第一个实验

**炽天使已经带了灵魂分离 V，再加一枚扩散 V 能快多少？**

A、B 两队各有一名 250 级炽天使（Seraph），站位相同，都带灵魂分离 V（Soul Split）。只有 B 队多带一枚扩散 V（Transfer）。模拟 Boss 有 24,000 点生命，攻击力设为 0，便于单独比较输出。每场限时 90 秒。

| 三组配对结果 · 种子 53–55 | 单局敌方血量曲线 · 种子 53 |
|:---:|:---:|
| ![两队均为三战全胜，A 队平均 50.13 秒，B 队平均 43.53 秒。](docs/images/one-slot-results.png) | ![橙色虚线代表的 B 队比青色实线代表的 A 队更早清空 Boss 生命。](docs/images/one-slot-curve.png) |

**两队均为 3 战 3 胜。** 在这个模拟场景中，加入扩散 V 后，平均通关时间从 **50.13 秒降至 43.53 秒**。种子 53 的明细显示，模型将 **3,252.31 点伤害**归入 `transfer_soul`，即通过分魂传回本体的伤害。

在 **Squad lab** 点击 **Import setup**，选择 [`examples/one-slot.json`](examples/one-slot.json)，再点击 **Compare squads**。也可以在终端运行同一份配置。

```sh
python3 experiments.py --input examples/one-slot.json
```

展开 **Unit diagnostics** 可查看每项伤害来源。接下来可以调高 Boss 攻击力，再换一组种子复测，看看输出更快的配装能否存活。

## 战斗回放

![第 6 图第 93 波的模拟战斗。轨迹线连接截至第 82 个采样点的移动位置。](docs/images/wave-93.svg)

上图取自[内置模拟战报](data/battle.json)的 **第 82 个采样点**，全场共 205 个采样点。在 **Battle lab** 拖到 **7.695 秒**，金色圆点标出 29 枚弹体的位置，紫色圆环标出两个分魂。部分弹体坐标重叠。

<details>
<summary><strong>展开查看回放界面</strong> · 第 6 图 · 第 93 波 · 种子 53</summary>

![Battle lab 第 486 次更新的界面，可见双方位置、回放控制和生命曲线。](docs/images/battle-replay.png)

在这场自定义战斗中，八名 1000 级炽天使用了 **19.38 秒**通关。战报记录了 1,224 次更新和 328 个事件。第 2、5、8 席指定的 Y 坐标都是 209，实际出生时均为 201。研究站位时，先查看 `initial` 里的实际位置。

</details>

运行 `python3 audit.py` 可核对事件计数与结算面板。示例中的 **64 个字段全部吻合**。这项检查验证了战报内部的一致性，仍需和独立的游戏客户端记录对照。[查看实机数据核对方法 →](battle.md#evidence-checks)

## AI 批量实验

[AI 接入指南](AGENTS.md)列出了参数范围、校验规则和示例。每个非空输入行是一条 JSON 请求，返回结果会保留相同的 `id`。可用 `python3 experiments.py` 启动常驻进程，也可以直接传入批量请求文件。

```sh
python3 experiments.py --catalog
python3 experiments.py --schema
python3 experiments.py --demo
python3 experiments.py --input examples/requests.jsonl
```

下面的 Python 示例会读取第一个实验，获取逐角色计数和事件，打印配对结果、触发次数与伤害来源。

```python
import json
from pathlib import Path
from experiments import evaluate

request = json.loads(Path("examples/one-slot.json").read_text())
request["detail"] = "trace"
result = evaluate(request)["result"]
seat = result["b"]["rows"][0]["seats"][0]
print(result["paired"])
print(seat["triggers"], seat["damage_by_source"])
```

| `model` | 返回内容 |
|---|---|
| [`squad`](squad.md) | 新运行的 A/B 模拟结果，每个请求最多支持 20 组配对实验 |
| [`ice`](env.md) | 用离线数据校准的近似结果，限第 6 图四个固定 Boss 场景 |
| [`measured`](comparison.md) | 第 1000 波已有的 19 场离线实验记录 |
| [`waves`](mob_tests.md) | 已记录的群怪战斗，同一配置和种子的不同观察时长默认合并去重 |
| [`engine`](battle.md) | 通过外部适配器新运行一场独立战斗。未配置适配器时会明确报错 |

用 `summary` 快速筛选，`rows` 查看每场结果，`trace` 排查具体事件。`squad` 只保留首个种子的轨迹，每队最多保留 600 个事件。触发技能后仍可能未命中。总伤害可能已包含技能伤害，统计时要避免重复相加。

**先比较胜负，再比较速度。** 分开统计胜利、失败和超时。配对用时差按 **B − A** 计算，只纳入两队都获胜的种子。负值表示 B 队更快，若两队没有共同获胜的种子，结果为 `null`。

<details>
<summary><strong>接入本地适配器或测试 IceEnv 策略</strong></summary>

只选用可信的适配器，它会以当前用户的权限运行。参见[接口协议](battle.md#optional-adapter-interface)和[单波请求示例](examples/battles.jsonl)。

```sh
python3 sandbox.py --engine /path/to/adapter.py
python3 experiments.py --engine /path/to/adapter.py --input examples/battles.jsonl
```

[IceEnv](env.md) 每场战斗只在开战前选择一次配装。先调用 `reset(seed)`，再调用 `step(build)`，之后每次 `step()` 推进半秒。

```python
from env import Build, rollout

def policy(obs):
    return Build(transfer=8, soul_split=2, timeless=8, earthquake=8, bash=5)

for seed in (53, 54, 55):
    row = rollout(policy, seed=seed, wave=1000, limit=450)
    print(seed, row["status"], row["seconds"], row["exposed_seconds"])
```

调低 `--proximity` 可以观察分魂远离本体时的表现。设置 `--exposure-budget 12` 会在敌人累计脱离控制 12 秒后停止实验。这个阈值是为压力测试设定的假设。

</details>

## 无尽模式研究

**样本里打 Boss 平均最快的阵容，在第 995 波群怪战中三战全败。** 从 Boss 波直接开打，跳过了正常冲层途中必须扛住的群怪。

| 第 6 图 · 独立单波离线实验 | 八炽天使基准队 | 同队换上两枚齐射 V |
|---|---:|---:|
| [第 995 波 · 群怪](mob_tests.md) | 0/3 胜 | 0/3 胜 |
| [第 1000 波 · Boss](comparison.md) | 3/3 胜 · 平均 357.89 秒 | 3/3 胜 · **平均 352.95 秒** |
| [第 1300 波 · Boss](data/extended.json) | 种子 53 · 790.99 秒 | 尚未测试 |

第 1000 波完成三组配对测试的六套阵容中，双齐射方案平均最快，比基准队快 **4.94 秒**。单看种子 54，双蓄势方案更快。第七套阵容在初筛时超时。[查看全部 19 场记录](data/challenger.json)。

<details>
<summary><strong>查看具体配装、刻印互动与观察时限</strong></summary>

- **基准队**使用八名三星 1000 级炽天使，默认站位，生命和攻击倍率均为 1，无物品、核心和随机特性。全员佩戴时停、地震、扩散、影分身。第五格由第 1 席带威仪，第 2–3 席带灵魂分离，第 4–8 席带猛击。全部刻印均为 V 级。
- **双齐射方案**只把第 4、5 席的猛击 V 换成齐射 V。这些配装有离线实验记录，IceEnv 的可选动作范围尚未覆盖齐射。
- **刻印互动**会受到分魂位置的影响。灵魂分离产生一个与本体共享生命的附近目标。[单次命中实验](public_model.md)显示，在测试条件下，扩散带来的额外伤害近似随超时倍率的平方增长。第 1000 波种子 53 中，一组移除全部扩散，另一组移除全部灵魂分离。到 450 秒时，两组的 Boss 剩余生命均超过 99.997%。
- **观察时限**会影响实验结论。第 1300 波基准队打到 450 秒时，Boss 还剩 87.98% 生命。延长观察后，记录到 790.99 秒通关。两次观察只能计为同一组样本。在本地打开 [`replay.html`](replay.html) 可查看第 1000 和 1300 波的 Boss 生命曲线。

</details>

## 如何复现

[离线数据](data/)来自 **v1.0.4 (2) · Steam Build 27012123** 的部分战斗模块，初始条件由实验指定。内置战报使用 `native` 随机数流，早期 Boss 和群怪实验采用兼容模式。即使种子编号相同，两种模式的结果也应分开分析。

记录提交版本、模型、完整请求、种子、时间限制和原始输出。筛选后，用未参与筛选的种子和关卡复测。若找不到某个事件，请先检查 `traceTruncated` 和 `telemetry.eventsOmitted`。超时只表示观察结束时胜负未定。

<details>
<summary><strong>运行分析脚本和测试套件</strong></summary>

```sh
python3 env.py --wave 1000 --seeds 53 54 55
python3 env.py --wave 1300 --limit 1200 --proximity 0.8
python3 env.py --validate data
python3 search.py --csv results.csv
python3 compare_builds.py
python3 public_model.py
python3 audit.py
python3 -m unittest -v env_test experiment_test test_squad test_experiments test_dashboard
```

[策略搜索](search.md) · [阵容对比](comparison.md) · [群怪测试](mob_tests.md) · [伤害模型](public_model.md) · [战报字段说明](battle.md#reading-the-output)

</details>

---

页首原画来自 Optima Arch 的 [Slotbound Steam 页面](https://store.steampowered.com/app/4459590/Slotbound/)。Slotbound Lab 是独立项目，与官方无隶属关系。仓库不包含游戏代码、美术素材、存档或本地存档读取器。战报内部一致仍不足以证明结果与实机完全相同，也无法据此认定完整无尽通关、全局最优阵容或排行榜成绩。
