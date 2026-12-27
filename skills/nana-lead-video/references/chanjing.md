# 蝉镜接入与本机依赖

官网 https://www.chanjing.cc/platform/api_keys ，合成 https://doc.chanjing.cc/api/video-synthesis/synthesize-digital-person-video.html ，音色 https://doc.chanjing.cc/api/speech/custom-voice.html 。开通权限、余额及定价以当前控制台为准。
 
## 本机
优先显式环境变量 CHANJING_APP_ID 和 CHANJING_SECRET_KEY。Windows 未指定 App ID 时优先用本机设置窗口保存的当前用户 DPAPI 加密凭据，需 pywin32。兼容 .chanjing/config.json、.chanjing/credentials.json。程序仅在内存解密使用。不将凭据存进工程。让用户自己在本机安全配置，不收明文聊天密钥，不写进项目。脚本不打开前台、不调用官方交互登录，不落盘 Token。check 只判本地，不能验证余额或认证。不要打印账号材料、请求头或签名 URL。
 
仅运行 lead.py plan 不需要第三方项目。需要后期时准备 src3；需要蝉镜调用时准备 src0、src1、src3。仓库及版本见 scripts/upstream.py 的 PINS。默认依赖目录为当前用户主目录下的 .nana-lead-deps，也可将 NANA_LEAD_DEPS 设为三个目录共同的绝对父路径。用户确认后分别从下列原仓克隆，检出指定提交，不复用来源不明的目录。不得把第三方源码、凭据、测试日志打入项目。临时目录须按工作区要求单独设置 RENDER_TEMP_DIR；目录不存在、权限不足或依赖不符时先停下说明。
- src0 https://github.com/chanjing-ai/chan-skills 官方视频任务 build_body、公共及定制形象 build_rows。直接依赖本机原仓，不复制发布。
- src1 https://github.com/chanjing-ai/chanjing-sdk 官方 MIT Python SDK 的 AuthManager、ApiClient。令牌仅在进程内；创建任务禁止自动重试。
- src3 https://github.com/maxazure/video-editing-skill 素材评分、插镜调度、字幕读写和分行。复用原有本地合成器和 FFmpeg，不依赖其他包装工程。
- 本机 Python 3.11+，requests、OpenCV、NumPy、Pillow、Git、FFmpeg/FFprobe、微软雅黑。python test_local.py 只用隔离目录、合成测试卡与模拟回执，无云调用。
 
## 操作
已获查询授权时 python chan.py balance 读取剩余蝉豆。https://doc.chanjing.cc/api/user-data/get-bean-balance.html 。提交前自动复核本单预估用量，余额不足不提交。
1. 在获得账号查询授权后用 python chan.py catalog --kind public-person 或 public-voice；custom-person / custom-voice 可加 --source 0（开放平台）或 --source 1（关联主站个人资产）；用 --page N 翻页。核实可用状态、分辨率、声线、用途与商业授权。主站和 API 各自的来源不要混淆。无资产则用蝉镜平台由用户先定制并授权，或明确选公共资产，不使用他人身份。
2. 项目 profile.json 取真实 ID，示例结构：{"person_kind":"custom","person_id":"替换为授权形象","source":1,"voice_id":"替换为可用音色","audio_source":1,"ratio":"9:16","model":0,"speed":1}。公共形象 person_kind=public、source=0 并指定查到的 figure_type；公共音色 audio_source=0。按真实素材比例选 9:16 或 16:9。中文文字驱动，少于 4000 字，长稿分开报价。保留 AI 标识；默认蝉镜保留时间轴不烧录，后期一层字幕。不要用没有授权的资产。
3. python chan.py draft JOB 本地构造任务，不联网。基础版 model=0 按 1 蝉豆/秒，高质版 1 按 2 蝉豆/秒。时长用每秒约 4.3 字粗估；不是账单，不含定制。先核实当期费率、余额、授权范围和用户上限。max-estimate 限制预估值，不是服务端扣费硬上限，严格预算无法确保时不提交。
4. 用户明确同意当前文案、身份、音色、上传和单次费用后才能 python chan.py submit JOB --review 本次审阅号 --max-estimate 批准的预估蝉豆上限 --authorized-once 。别将此示例当授权。只发一单，使用蝉镜 create_video 的 audio.type=tts。attempt.json 一旦存在，结果不明时先查控制台，禁止换项目、删锁或自动重试。
5. python chan.py status JOB 只查一次；10 处理中，间隔 20 秒，最多 10 次后交还任务号待续；30 成功；其他异常停止。已授权下载时 python chan.py fetch JOB 只从蝉镜 HTTPS 资源域取本单结果，保留 host.mp4、原始 timing.json、host.srt 和从成片提取的 voice.m4a。遇未支持 CDN 域名、缺时间轴、平台审核或余额问题，先查原因，不重新扣费。

