<div align="center">

# VideoLingo Q：连接世界，每一帧都动听

**全自动视频翻译、本地化与配音工具，打造 Netflix 级字幕体验**

</div>

## 🌟 项目概述

VideoLingo Q 是一款一体化的视频搬运神器，旨在生成高质量的 Netflix 级字幕。它不仅能消除生硬的机器翻译，还能通过大模型优化和高精度配音，跨越语言障碍，让全球优质内容触手可及。

**本项目相比于原版的深度优化：**
- **🚀 全程进度可视化**：在 ASR、翻译、分句、分割所有阶段引入实时进度条，精准显示 `(当前/总数)` 数量，掌控每一秒。
- **⚡ 官方字幕极速通道与时序净化**：智能识别并优先通过官方 API（`youtube-transcript-api`）直接获取 YouTube 官方或自动生成的纯净英文字幕（**完全原生，无流式滚屏重复，且绕过 WhisperX 语音识别**），若失败则降级使用第三方解密平台或原生 `yt-dlp` 补充下载。同时加入**智能时间轴去重合算法 (De-overlapping)** 自动修正重叠的时间线，消除字幕遮挡，实现字幕播放时文字首尾相接、互不重叠，极大提升字幕播放体验。
- **🤖 大模型术语纠错**：利用大模型智能识别 ASR 过程中的音近字错误，结合领域词汇表实现精准替换，完美同步时间戳。
- **📊 批处理全局监控**：新增批处理模式顶层进度条，直观查看“整体进度”与“当前视频细节”。
- **🎭 Edge TTS 语音试听**：内置最新的官方音色列表，支持在配置时实时试听预览。
- **💄 极致 UI/UX**：优化侧边栏布局，引入局部刷新机制，操作更顺滑，并新增**视频封面与标题展示**，操作手感与视觉呈现极佳。

## 🎥 核心功能

- **🎙️ 高精度识别**：基于 WhisperX 的单词级时间轴识别，低幻觉，精准对齐；或**通过 YouTube 官方字幕一键直达，免去 GPU 运算消耗**。
- **📝 智能分割**：结合 NLP 和 AI 语义理解，自动将字幕分割为最适合阅读的单行格式。
- **📚 术语一致性**：支持自定义 + AI 提取术语，确保全篇专业名词翻译统一。
- **🔄 三步翻译法**：直译-反思-意译，三轮迭代，打磨出影视级的地道翻译。
- **🗣️ 一键配音**：支持 GPT-SoVITS, Azure, OpenAI, Edge-TTS 等多种顶级 TTS 方案。
- **🎨 现代三栏布局**：参考 OpenDesign 的专业设计，左侧配置、中间流程、右侧文件浏览，视野开阔，操作高效。
- **📦 批处理模式**：一键处理整个文件夹的视频，高效自动化。

## 🖥️ 界面设计结构

VideoLingo Q 采用了专为生产力设计的 **“汉堡工作站”** 布局，分为三个核心区域：

<table width="100%">
  <tr>
    <td width="25%" bgcolor="#f8fafd" valign="top">
      <b>左侧：配置面板</b><br>
      <hr/>
      <ul>
        <li>🤖 LLM 配置</li>
        <li>📝 字幕设置</li>
        <li>🔊 配音设置</li>
      </ul>
      <small><i>Tab页快速切换，局部刷新保持状态</i></small>
    </td>
    <td width="50%" valign="top">
      <div align="center">
        <b>中间：主工作流区</b><br>
        <b>VideoLingo Q</b><br>
        <b>工作台</b>
      </div>
      <hr/>
      <ol>
        <li>下载视频 / 仅下载字幕 ✅</li>
        <li>翻译并生成字幕 ⏳</li>
        <li>配音环节</li>
      </ol>
      <div align="center">
        <small>实时进度条：[██████░░] 60%</small>
      </div>
    </td>
    <td width="25%" bgcolor="#f8fafd" valign="top">
      <b>右侧：文件管理与元数据</b><br>
      <hr/>
      <b>🖼️ 视频封面与标题</b>
      <p><i>显示网络视频的高清缩略图和标题，或本地视频占位图</i></p>
      <b>📂 目录树</b>
      <ul>
        <li>📁 output/
          <ul>
            <li>📄 src.srt</li>
            <li>📄 output_sub.mp4</li>
          </ul>
        </li>
      </ul>
      <b>🔍 编码对比</b>
      <table font-size="0.8em">
        <tr><td>Orig: h264</td></tr>
        <tr><td>Sub: yuv420p</td></tr>
      </table>
    </td>
  </tr>
</table>

1. **左侧：功能配置区 (Sidebar Tabs)**
   - 采用标签页 (Tabs) 切换：**LLM**、**字幕**、**配音**。
   - 每一个选项卡都包裹在精致的圆角卡片中，并强化了输入框的边框识别度。
   - 修改配置实时保存，局部刷新侧边栏，不干扰中间任务。

2. **中间：核心工作流区 (Main Workflow)**
   - 清晰的 a、b、c 三阶段任务列表。
   - 支持**单独下载视频**或**仅下载字幕**，下载字幕可在秒级内获取，省时快捷。
   - **动态状态反馈**：当前执行步骤**黄色高亮 (⏳)**，已完成步骤**绿色打勾 (✅)**，使用 Toast 弹窗反馈字幕应用成果。
   - **实时进度条**：集成在任务区域顶部的 Streamlit 原生进度条，精准显示 `(当前/总数)`。

3. **右侧：文件管理与分析区 (Right Panel)**
   - **视频封面与标题展示**：智能读取网络视频缩略图和完整标题并直观呈献；本地视频优雅显示渐变虚线边框占位图，全面提升专业审美。
    - **Windows 风格目录树**：交互式树形菜单，点击 `▶/▼` 箭头展开子目录，且**支持所有产出文件一键点击直接下载**（底层采用惰性 Lazy-loading 读取，对大视频文件极度友好且样式完美伪装为纯文本），随用随下，高效便捷。
   - **视频编码对比**：实时利用 `ffprobe` 对比原始视频与产出视频的 Codec、像素格式、体积等关键指标，移至面板底端使信息层级更分明。

## 🏗️ 技术架构与核心原理

VideoLingo Q 不仅仅是一个简单的翻译工具，它通过一套复杂的流水线（Pipeline）确保了字幕的影视级品质。

### 1. 核心链路架构图
```mermaid
graph TD
    subgraph 输入阶段
        A1[视频链接/文件] --> B(yt-dlp 下载/提取)
        A2[用户上传本地字幕 .srt/.vtt] -- 跳过转录 --> F
    end

    subgraph 语音处理
        B --> B1{有官方英文字幕?}
        B1 -->|是, 自动提取并跳过转录| F
        B1 -->|否| C{人声增强?}
        C -->|是| D[Demucs 语音分离]
        C -->|否| E[WhisperX 语音转录]
        D --> E
        E --> F[NLP + LLM 语义分句]
    end

    subgraph LLM 核心驱动
        direction TB
        F --> G[大模型术语提取与纠错]
        G --> H[三步法大模型翻译]
        H --> I[字幕对齐与二次分割]
        
        subgraph 执行引擎
            L1[OpenAI/Claude API]
            L2[Antigravity CLI]
        end
        G -. 调度 .-> L1
        G -. 调度 .-> L2
    end

    subgraph 输出阶段
        I --> J[TTS 配音/视频合并]
        J --> K[成品输出]
    end
```

### 2. 灵活的执行路径
- **YouTube 官方字幕通道 (Subtitle Bypass & De-overlapping)**：
  如果输入链接中已包含官方或自动生成的英文字幕，无论是在下载视频时还是单独下载字幕，系统都能**智能检测并一键应用**。
  - **原生极速直达**：首选使用官方 API（`youtube-transcript-api`）直接下载分段完好的原生字幕，完全规避了传统下载方式的流式滚动（Roll-up）重复行和时序段落错乱问题；此外它不需要经过存在 Cloudflare 认证风险的不稳定第三方网站，直接在本地对 YouTube API 发起请求，速度极快且支持 Cookie 机制。
  - **多重降级备用**：如果首选的原生 API 无法使用，系统会自动降级尝试使用第三方下载网站或 `yt-dlp` 进行下载，并自动通过 De-overlapping 算法去除时间轴重叠，保障字幕下载极高的成功率。
  - **智能去重合时间线**：针对 YouTube 原始字幕时间轴频繁发生的交叠（两句话同时在屏幕上叠在一起显示）问题，系统内置了**时序去重合算法**，自动缩短前句的结束时间使其与下一句首尾相接，保证绝对互不遮挡，且同时支持 fallback 到原版 `yt-dlp` 字幕的去重合修复。
  - **极速省时**：该模式可**直接跳过**音频分离和 WhisperX ASR 转写阶段，直接进入语义分拆与后续翻译流，将耗时从数分钟缩减至数秒。
- **字幕上传模式 (Local Subtitle Bypass)**：
  如果您已在本地准备好高质量的字幕文件（.srt/.vtt），可以在界面中直接上传。系统同样会**自动跳过**音频分离和 WhisperX 转写阶段，直接进入分句和翻译环节，实现高效转化。
- **Antigravity CLI 极致加速**：
  除了传统的 API 调用，本项目深度集成了 **Antigravity CLI** (`agy`)。启用后，系统将通过命令行工具直接调用大模型，无需配置复杂的 API 代理或 Base URL，且在处理长文本分块时具有更强的稳定性和吞吐量。

### 3. 精妙的字幕处理技术
- **语义分句 (Split by Meaning)**：
  传统的工具按固定字数切分，容易打断语义。本项目利用 **SpaCy** 进行初步分词，再由 **LLM** 根据上下文含义进行“手术级”切分，确保每行字幕都是完整的意群。
- **三步翻译法 (Translate-Reflect-Adapt)**：
  1. **直译**：初步转换文字含义。
  2. **反思**：让模型指出直译中的僵硬、文化不贴切或术语不一致。
  3. **意译**：根据反思意见，打磨出符合电影质感的自然对白。
- **动态术语对齐 (LLM Vocab Correction)**：
  我们利用大模型的“听觉联想”能力。当识别出 `Claude Cowork` 为 `called cowork` 时，系统会将整段文本与领域词汇表发给模型，由其判断并修正识别错误，从而**在不破坏时间戳的前提下**大幅提升 ASR 准确率。

### 3. 字幕对齐与二次分割策略
为确保符合 Netflix 的单行字幕标准（单行不超 42 字符），系统采用了一种**递归对齐算法**：
- 如果翻译后的字幕过长，系统会重新调用分句提示词进行切分。
- 使用 **SequenceMatcher** 在字符级寻找最优切分点，确保中文翻译与原段落的时间轴完美契合。

## 🚀 快速开始

### 安装要求
- Python 3.10（主环境严格要求）
- Python 3.11+ 与 Deno / Node.js（推荐，用于 YouTube 高清下载的独立 `.ytdlp_venv` 与新版 `yt-dlp` EJS 挑战解密）
- FFmpeg (必须安装)
- NVIDIA GPU (推荐，需安装 CUDA 12.6 与 CUDNN 9.3)

### 安装步骤
1. 克隆仓库：
```bash
git clone https://github.com/qxk2005/videolingo-q.git
cd videolingo-q
```

2. 创建并激活虚拟环境：

**Windows:**
```bash
python -m venv venv
.\venv\Scripts\activate
python install.py
```

**macOS/Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
python3 install.py
```

3. 启动应用：
```bash
streamlit run st.py
```

## 🛠️ 进阶配置

### LLM 配置
VideoLingo Q 支持多种大模型方案：
- **Antigravity CLI**：启用后可获得最精简的配置界面，一键调用。
- **OpenAI 兼容接口**：支持 Claude 3.5, GPT-4, DeepSeek V3 等主流模型。
- **配置文件管理**：支持保存多个 LLM 配置模板，一键切换。

### 配音设置
- **ElevenLabs**：在配音设置里选择 ElevenLabs，再在「合成模型」选择 **Eleven v4 Turbo（成本优先）**并保存。新配置默认使用 **Eleven v4 Turbo**；在已有配置中明确选择过的模型会保留，也可手动选回 **Eleven v4**；分别对应 `eleven_v4_turbo` 与 `eleven_v4`。API 费用以 [ElevenLabs 官方定价](https://elevenlabs.io/pricing/api) 和账户套餐为准。 正式配音会在合成前按准备好的文稿提示完整合成一遍的参考费用，工作台、日志及 MCP 状态可见；不是实扣。
- **Edge TTS 预览**：在侧边栏选择音色后，点击 🔊 即可试听。
- **火山引擎豆包 TTS (Volcengine Doubao TTS)**：已深度集成火山引擎语音合成服务，支持自然流畅、表现力强大的豆包 TTS 专属音色。在配置面板中输入 **Volcengine AppID**、**Access Token** 并填写选定音色的 **Voice Type**（可参照火山引擎官方文档）即可轻松开启电影质感配音。
- **人声分离增强**：针对背景噪音大的视频，开启后可显著提升 ASR 准确率。

## 📦 批处理模式
将需要处理的视频放入 `batch/input` 文件夹，配置好 `batch/tasks_setting.xlsx`，运行 `batch/utils/batch_processor.py` 或双击 `OneKeyBatch.bat`。您将看到清晰的多层级进度监控：
- **顶层进度**：显示整体视频处理任务。
- **底层进度**：实时显示当前视频的转录、翻译、分割细节。

## 📄 开源协议
本项目基于 Apache 2.0 协议。特别感谢以下开源项目：
[whisperX](https://github.com/m-bain/whisperX), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [Streamlit](https://streamlit.io/)

---
如果您觉得 VideoLingo Q 提升了您的效率，请给一个 ⭐️ 吧！
