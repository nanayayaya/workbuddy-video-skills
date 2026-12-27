# Nana 的 WorkBuddy 视频剪辑课

用一份字幕做无人物短片，或把一段业务脚本拆成数字人口播分镜。两套 Skill 独立使用。练习不含账号、密钥、授权形象、真人素材或第三方工程。

| 想做什么 | 选择 | 第一次检查 |
| --- | --- | --- |
| 字幕 → 画面、图表和动效 | [纯画面导演 2.0](skills/nana-visual-cut/SKILL.md) | 三条字幕，时间轴到第 12 秒 |
| 脚本 → 实拍清单、数字人口播 | [获客视频生成 2.1](skills/nana-lead-video/SKILL.md) | 门口、厨房、行动引导三句分镜 |

## 交给 WorkBuddy 安装

在电脑版创建本地项目，关联一个专用文件夹。优先使用支持 [项目级配置](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Project) 的代码开发环境。把下面整段发给它。只装一套时删去另一套的英文名和路径。若系统要求确认访问范围，核对后再允许。

```text
请在当前 WorkBuddy 本地项目安装 Nana 的两套剪辑技能。仓库：https://github.com/nanayayaya/workbuddy-video-skills
先只读查看 README 和两个 SKILL.md，检查来源、实际项目根目录和同名技能。只取 skills/nana-visual-cut 和 skills/nana-lead-video 两个完整目录，分别放在本项目 .codebuddy/skills/ 下。不要把仓库整体当成一个技能。已有同名目录就先停下，列出差异，不直接覆盖。
只做项目级安装。不要改全局设置、读取凭据、调用付费服务或上传文件。安装后列出实际路径、技能名、版本和关键脚本。不能访问 GitHub 或没有写入权限时，说明卡在哪一步，不要凭空重写技能。
```

仍在这个项目里新建对话，发送：

```text
请检查当前项目是否识别到 nana-visual-cut 和 nana-lead-video。分别读取 SKILL.md，列出真实目录、版本和关键脚本。区分“当前会话已加载技能”和“只能手动读取文件”。只检查 Python、FFmpeg、ffprobe 是否可用，不安装依赖、不读取凭据、不上传、不下单。
```

如果列表里找不到，检查项目根目录和层级：应为 `.codebuddy/skills/nana-visual-cut/SKILL.md` 或 `.codebuddy/skills/nana-lead-video/SKILL.md`。检查当前模式是否支持项目技能、是否完成信任确认，再重新打开同一个项目。仅能读文件时，可明确让助手按该文件的规则执行，但不要把它当成自动触发成功。无需向教程作者申请飞书附件权限。

## 两个本地练习

安装技能不等于导入素材。另发：“从本仓库的 examples 下将 A-图表 和 B-家装 复制到当前项目根目录，保留目录结构。若同名已存在则停止，不动原文件。”保持项目根目录不变。

### A：12 秒图表

```text
调用 nana-visual-cut。读取 A-图表/sample.srt 和 counts.csv，先核对 3 条字幕、6 个数、合计 91。做 12 秒、9:16、无声图表。第 4–8 秒突出第三段 17 条，最后一段 11 条、时长 22.3 秒。输出可播放 MP4、可编辑工程和时间点检查图。不上传、不付费，缺工具先列清单。
```

[练习输入](examples/A-图表)中的 SRT 是手工定时的三句话，表格统计的是另一个 172.3 秒视频的 91 条字幕。不要给练习字幕强套新配音。仅生成分镜骨架不需要外部库，成片由助手使用本机可用渲染工具完成。审片另需 FFmpeg、ffprobe、NumPy、OpenCV。

### B：家装口播

```text
调用 nana-lead-video，只处理 B-家装/script.txt，先做本地分镜和补拍清单。每句说明客户想看什么、该拍哪段动作。没有实拍就写缺口，不补假案例。不读取凭据、不上传、不生成数字人、不花费。
```

[练习输入](examples/B-家装)只有文字。验收时应看到柜门打开后能否通行、水槽到备菜区如何放菜篮。“户型”是评论口令，不是要求拍户型图。脚本不会自动得到一段真实装修视频。

## 技术核验（可选）

在仓库根目录用 Python 3.11+ 运行。示例要求输出不存在；再次测试请换一份练习副本。普通用户无需手打命令。

```sh
python -B skills/nana-visual-cut/scripts/plan.py seed examples/A-图表/sample.srt --out board.json
python -B skills/nana-lead-video/scripts/lead.py plan examples/B-家装
```

预期：A 生成 board.json；B 在 B-家装 下新增 direction.json。它们是分镜，不是成片。两项均不需要蝉镜和模型密钥。

### 正式后期和付费范围

- 已有同稿、授权人物底片和字幕时，优先复用。完整后期按 Windows 环境准备，见 [素材规则](skills/nana-lead-video/references/director.md)、[后期手册](skills/nana-lead-video/references/packing.md)。
- 只有生成新人物视频才需要蝉镜账号和相应授权。先查看[接入说明](skills/nana-lead-video/references/chanjing.md)和[固定依赖版本](skills/nana-lead-video/scripts/upstream.py)。后期需要独立获取 src3，蝉镜命令还需要 src0 和 src1；本仓库不再分发这些外部项目。配置 RENDER_TEMP_DIR 为专用临时目录，成品另存同盘其他目录。精细包装另需兼容的 AI Packing 工作台。
- API 凭据只在个人设备上配置，切勿提交到仓库。未明确同意不得上传或下单。只批准一次试样不含整片；任务状态不清时按原单核查。使用 WorkBuddy 或第三方服务可能消耗各自额度。

发布说明：来自 Nana 的两套课程技能，公开副本取消固定盘符，分镜练习不需要预装三个依赖仓库。仅使用本人或已授权的脚本、声音、肖像和素材。
