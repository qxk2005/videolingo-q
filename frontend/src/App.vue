<template>
  <div class="min-h-screen flex flex-col">
    <!-- ==================== 1. 极简顶部导航栏 (Simplified Top Header) ==================== -->
    <header class="studio-card sticky top-0 z-30 px-5 py-2.5 flex items-center justify-between shadow-sm">
      <div class="flex items-center gap-3">
        <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-600 to-indigo-600 flex items-center justify-center text-white font-bold text-sm shadow-sm shrink-0">
          VL
        </div>
        <span class="font-bold text-base tracking-tight whitespace-nowrap">VideoLingo Q</span>
        <span v-if="wsState.task?.running" class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-500/15 text-amber-500 border border-amber-500/30 animate-pulse">
          ⏳ {{ wsState.task.step_name || '后台任务执行中...' }}
        </span>
      </div>

      <!-- Center: Mode Switcher -->
      <div class="studio-subtle p-1 rounded-xl flex items-center gap-1">
        <button @click="workspaceMode = 'single'" :class="workspaceMode === 'single' ? 'bg-blue-600 text-white shadow-sm font-semibold' : 'text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 font-medium'" class="px-3.5 py-1.5 rounded-lg text-xs transition whitespace-nowrap">
          🎬 单视频工作台
        </button>
        <button @click="switchBatchMode()" :class="workspaceMode === 'batch' ? 'bg-blue-600 text-white shadow-sm font-semibold' : 'text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 font-medium'" class="px-3.5 py-1.5 rounded-lg text-xs transition flex items-center gap-1.5 whitespace-nowrap">
          📦 批量队列
          <span v-if="batchTasks.length" class="px-1.5 py-0.2 rounded-full bg-amber-500/20 text-amber-500 text-xs font-bold">{{ batchTasks.length }}</span>
        </button>
      </div>

      <!-- Right: Concise Action Controls -->
      <div class="flex items-center gap-2.5">
        <button
          @click="openSettings('cookies')"
          class="px-3 py-1.5 rounded-lg text-xs font-semibold transition flex items-center gap-1.5 whitespace-nowrap border"
          :class="cookiesStatus.effective_mode === 'file'
            ? (cookiesStatus.has_auth_cookie ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/30 hover:border-emerald-500' : 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/30 hover:border-amber-500')
            : (cookiesStatus.effective_mode === 'browser' ? 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/30 hover:border-blue-500' : 'studio-subtle text-slate-500 hover:border-blue-500')"
          title="点击管理 YouTube 会员 Cookies（配置后 WebUI 与 MCP 调用自动共用）"
        >
          <span>🍪</span>
          <span v-if="cookiesStatus.effective_mode === 'file'">
            {{ cookiesStatus.has_auth_cookie ? '会员 Cookie 已就绪' : 'Cookie 文件(无登录态)' }}
          </span>
          <span v-else-if="cookiesStatus.effective_mode === 'browser'">
            浏览器 Cookie: {{ cookiesStatus.cookies_from_browser }}
          </span>
          <span v-else>配置 Cookies</span>
        </button>

        <button @click="openSettings('remote')" class="px-3 py-1.5 rounded-lg text-xs font-semibold transition flex items-center gap-1.5 whitespace-nowrap border" :class="remoteStatus.connected ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/30 hover:border-emerald-500' : (remoteStatus.enabled ? 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/30 hover:border-amber-500' : 'studio-subtle text-slate-500 hover:border-blue-500')" title="点击配置 iPhone 远程控制与配对二维码">
          <span>📱</span>
          <span>{{ remoteStatus.connected ? '远程在线' : (remoteStatus.enabled ? '远程重连中' : '手机远程') }}</span>
        </button>

        <button @click="openMcpAuditModal" class="studio-subtle px-3 py-1.5 rounded-lg text-xs font-semibold hover:border-blue-500 transition flex items-center gap-1.5 whitespace-nowrap" title="查看所有 MCP 外部客户端调用历史与配音参数溯源">
          <span>🔌</span>
          <span>MCP 记录</span>
        </button>

        <button @click="openSettings('llm')" class="studio-subtle px-3.5 py-1.5 rounded-lg text-xs font-semibold hover:border-blue-500 transition flex items-center gap-1.5 whitespace-nowrap">
          <span>⚙️</span>
          <span>参数设置</span>
          <span class="text-slate-400 font-normal hidden sm:inline">(LLM / 字幕 / 配音 / Cookies)</span>
        </button>

        <button @click="toggleTheme" class="studio-subtle px-3 py-1.5 rounded-lg text-xs font-medium hover:border-blue-500 transition flex items-center gap-1.5 whitespace-nowrap">
          <span>{{ isDark ? '☀️' : '🌙' }}</span>
          <span>{{ isDark ? '浅色模式' : '深色模式' }}</span>
        </button>

        <button v-if="wsState.task?.running" @click="stopTask" class="px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-500 text-white hover:bg-rose-600 transition whitespace-nowrap">
          ⏹ 停止任务
        </button>
      </div>
    </header>

    <!-- ==================== 2. 主体双栏工作区 (2-Column Studio: 9 + 3) ==================== -->
    <div v-if="workspaceMode === 'single'" class="flex-1 grid grid-cols-12 gap-4 p-4 max-w-[1800px] w-full mx-auto">

      <!-- ==================== 左主栏 (9 Cols / 75% Width) ==================== -->
      <main class="col-span-12 lg:col-span-9 flex flex-col gap-4">

        <!-- 批量队列联动横幅 (当单视频工作台正载入某个批量任务时显示) -->
        <div v-if="wsState.studio_batch_task" class="studio-card rounded-xl p-3.5 border-l-4 border-indigo-500 bg-indigo-500/5 flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-2.5 text-xs">
            <span class="px-2 py-0.5 rounded bg-indigo-600 text-white font-bold">📦 批量任务联动中</span>
            <span class="font-bold">{{ wsState.studio_batch_task.title }}</span>
            <span class="text-slate-400">（当前工作区修改将自动同步至该批量任务目录）</span>
            <span
              v-if="wsState.studio_batch_task.tts_method && wsState.studio_batch_task.tts_method !== cfg.tts_method"
              class="px-2 py-0.5 rounded bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30 font-semibold flex items-center gap-1.5"
            >
              <span>⚠️ 该任务独立指定了 TTS: {{ wsState.studio_batch_task.tts_method }}</span>
              <button
                type="button"
                @click="clearStudioBatchTaskTtsOverride"
                class="underline font-bold hover:text-amber-500"
              >改回跟随全局 ({{ cfg.tts_method }})</button>
            </span>
          </div>
          <div class="flex items-center gap-2 text-xs">
            <button @click="syncStudioToBatch(false)" class="studio-subtle px-3 py-1.5 rounded-lg font-semibold hover:border-indigo-500">
              💾 同步并返回批量队列
            </button>
            <button v-if="wsState.studio_batch_task.status === 'waiting_review' || speakerReview.available" @click="syncStudioToBatch(true)" class="px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-semibold hover:bg-emerald-700">
              ✅ 确认说话人并返回继续队列
            </button>
          </div>
        </div>

        <!-- 原单视频工作区暂存恢复提示 -->
        <div v-if="wsState.has_single_stash && !wsState.studio_batch_task" class="studio-card rounded-xl p-3 border-l-4 border-amber-500 bg-amber-500/5 flex items-center justify-between text-xs">
          <span>🛡️ 系统检测到您在启动批量队列前的单视频工作台进度已安全暂存备份。</span>
          <button @click="restoreSingleStash" class="px-3 py-1 rounded-lg bg-amber-500 text-white font-semibold hover:bg-amber-600">
            📥 一键恢复原单视频工作区
          </button>
        </div>

        <!-- 全局错误横幅 (如有) -->
        <div v-if="wsState.task?.error" class="studio-card rounded-xl p-4 border-l-4 border-rose-500 bg-rose-500/5 flex flex-col gap-2">
          <div class="flex items-center justify-between">
            <span class="font-bold text-rose-500 text-sm">❌ 任务执行遇到异常</span>
            <button @click="clearError" class="px-3 py-1 rounded-lg bg-rose-500 text-white text-xs font-semibold">清除错误并重试</button>
          </div>
          <pre class="text-xs font-mono p-2.5 rounded bg-slate-950 text-rose-300 overflow-x-auto whitespace-pre-wrap max-h-40">{{ wsState.task.error }}</pre>
        </div>

        <!-- 2A. 上方统一多源视频监视器 -->
        <section class="studio-card rounded-xl overflow-hidden shadow-sm">
          <div class="px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
            <div class="flex items-center gap-1.5">
              <span class="text-xs font-bold text-slate-400 mr-1">🎬 信号源:</span>
              <button @click="selectVideoSource('orig')" :class="activeVideoSource === 'orig' ? 'bg-blue-600 text-white font-semibold shadow-sm' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-1 rounded-md text-xs transition">
                原始视频
              </button>
              <button v-if="wsState.video?.vtt_url" @click="selectVideoSource('vtt')" :class="activeVideoSource === 'vtt' ? 'bg-blue-600 text-white font-semibold shadow-sm' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-1 rounded-md text-xs transition">
                外挂官方字幕 (VTT)
              </button>
              <button v-if="wsState.video?.sub_url" @click="selectVideoSource('sub')" :class="activeVideoSource === 'sub' ? 'bg-blue-600 text-white font-semibold shadow-sm' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-1 rounded-md text-xs transition">
                烧录双语成片 (Sub)
              </button>
              <button v-if="wsState.video?.dub_url" @click="selectVideoSource('dub')" :class="activeVideoSource === 'dub' ? 'bg-blue-600 text-white font-semibold shadow-sm' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-1 rounded-md text-xs transition">
                🎙️ 多角色配音成片 (Dub)
              </button>
            </div>
            <div class="flex items-center gap-2 text-xs">
              <span v-if="activeLineInfo" class="px-2.5 py-0.5 rounded-full bg-blue-500/15 text-blue-500 font-semibold">
                {{ activeLineInfo }}
              </span>
              <span class="font-mono text-slate-400">{{ wsState.video?.file_name || '未加载视频' }}</span>
            </div>
          </div>

          <div class="relative bg-slate-950 flex items-center justify-center min-h-[260px] max-h-[420px]">
            <video
              v-if="currentVideoUrl"
              ref="videoPlayerRef"
              :key="currentVideoUrl + '_' + activeVideoSource"
              :src="currentVideoUrl"
              controls
              crossorigin="anonymous"
              class="w-full max-h-[420px] object-contain"
            >
              <track
                v-if="activeVideoSource === 'vtt' && wsState.video?.vtt_url"
                kind="subtitles"
                label="Official Subtitle"
                srclang="en"
                :src="wsState.video.vtt_url"
                default
              />
            </video>
            <div v-else class="py-16 text-center text-slate-400 flex flex-col items-center gap-2">
              <span class="text-3xl">🎬</span>
              <span class="text-sm font-semibold">当前暂无视频文件</span>
              <span class="text-xs text-slate-500">请在下方「阶段 A · 片源获取」下载 YouTube 视频或拖拽上传本地音视频</span>
            </div>
          </div>
        </section>

        <!-- 2B. 下方三阶段步进工作台 -->
        <section class="studio-card rounded-xl p-4 flex flex-col gap-4 shadow-sm flex-1">
          <div class="grid grid-cols-3 gap-3">
            <button @click="activeStage = 'a'" :class="activeStage === 'a' ? 'border-2 border-blue-600 bg-blue-500/10' : 'studio-subtle hover:border-blue-500'" class="p-3 rounded-xl text-left transition flex items-center justify-between">
              <div>
                <div class="text-xs text-slate-400 font-medium">阶段 A · 片源获取</div>
                <div class="text-sm font-bold mt-0.5">下载视频 / 提取字幕</div>
              </div>
              <span v-if="wsState.task?.running && wsState.task?.stage === 'download'" class="px-2 py-0.5 rounded bg-blue-600 text-white text-xs font-bold animate-pulse">⏳ {{ (wsState.task.percent || 0).toFixed(0) }}%</span>
              <span v-else class="text-sm font-bold">{{ wsState.video?.exists ? '✅' : '1' }}</span>
            </button>

            <button @click="activeStage = 'b'" :class="activeStage === 'b' ? 'border-2 border-blue-600 bg-blue-500/10' : 'studio-subtle hover:border-blue-500'" class="p-3 rounded-xl text-left transition flex items-center justify-between">
              <div>
                <div class="text-xs text-slate-400 font-medium">阶段 B · 字幕与翻译</div>
                <div class="text-sm font-bold mt-0.5">三步翻译与术语纠错</div>
              </div>
              <span v-if="wsState.task?.running && wsState.task?.stage === 'subtitle'" class="px-2 py-0.5 rounded bg-blue-600 text-white text-xs font-bold animate-pulse">⏳ {{ (wsState.task.percent || 0).toFixed(0) }}%</span>
              <span v-else class="text-sm font-bold">{{ wsState.stage_b?.src_srt_exists ? '✅' : '2' }}</span>
            </button>

            <button @click="activeStage = 'c'" :class="activeStage === 'c' ? 'border-2 border-blue-600 bg-blue-500/10' : 'studio-subtle hover:border-blue-500'" class="p-3 rounded-xl text-left transition flex items-center justify-between">
              <div>
                <div class="text-xs text-slate-400 font-medium">阶段 C · 多角色配音</div>
                <div class="text-sm font-bold mt-0.5">说话人微调与合成</div>
              </div>
              <span v-if="wsState.task?.running && wsState.task?.stage === 'dubbing'" class="px-2 py-0.5 rounded bg-blue-600 text-white text-xs font-bold animate-pulse">⏳ {{ (wsState.task.percent || 0).toFixed(0) }}%</span>
              <span v-else-if="wsState.stage_c?.waiting_confirm" class="px-2 py-0.5 rounded bg-amber-500 text-white text-xs font-bold whitespace-nowrap">⏸️ 待确认</span>
              <span v-else class="text-sm font-bold">{{ wsState.stage_c?.dub_video_exists ? '✅' : '3' }}</span>
            </button>
          </div>

          <!-- ==================== 实时任务进度监控卡片 (所有阶段共用内嵌反馈) ==================== -->
          <div v-if="wsState.task?.running" class="rounded-xl p-4 border-2 border-blue-500/40 bg-blue-500/5 flex flex-col gap-3 shadow-sm">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-2.5">
                <span class="w-3 h-3 rounded-full bg-blue-600 animate-ping"></span>
                <div>
                  <div class="text-sm font-bold text-blue-600 dark:text-blue-400 flex items-center gap-2">
                    <span>{{ wsState.task.step_name || '正在执行任务...' }}</span>
                    <span v-if="wsState.task.elapsed_sec" class="px-2 py-0.5 rounded bg-slate-500/10 text-slate-500 dark:text-slate-400 font-mono text-xs font-normal">
                      ⏱️ 已用时 {{ formatElapsed(wsState.task.elapsed_sec) }}
                    </span>
                  </div>
                  <div class="text-xs text-slate-500 dark:text-slate-400 mt-0.5 font-mono">
                    {{ wsState.task.sub_step || '正在处理中，请稍候...' }}
                  </div>
                </div>
              </div>

              <div class="flex flex-wrap items-center gap-2 text-xs font-mono">
                <span v-if="wsState.task.total_size" class="px-2.5 py-1 rounded-lg studio-card font-semibold">
                  📦 大小: {{ wsState.task.total_size }}
                </span>
                <span v-if="wsState.task.speed" class="px-2.5 py-1 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 font-bold">
                  🚀 速度: {{ wsState.task.speed }}
                </span>
                <span v-if="wsState.task.eta" class="px-2.5 py-1 rounded-lg bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20 font-bold">
                  ⏳ 剩余: {{ wsState.task.eta }}
                </span>
                <span class="px-3 py-1 rounded-lg bg-blue-600 text-white font-bold text-sm">
                  {{ Number(wsState.task.percent || 0).toFixed(1) }}%
                </span>
              </div>
            </div>

            <div class="w-full h-3 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden p-0.5">
              <div
                class="h-full rounded-full bg-gradient-to-r from-blue-600 via-indigo-500 to-emerald-500 transition-all duration-300"
                :style="{ width: Math.max(4, Number(wsState.task.percent || 4)) + '%' }"
              ></div>
            </div>

            <div v-if="wsState.task.dubbing_cost_estimate" class="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-800 dark:text-amber-200" role="status">
              {{ wsState.task.dubbing_cost_estimate }}
            </div>

            <div v-if="wsState.task.stage === 'download'" class="grid grid-cols-2 md:grid-cols-4 gap-2 text-xs">
              <div
                v-for="(label, idx) in ['1. 解析链接与 Cookie', '2. 拉取封面与音视频流', '3. FFmpeg 音画合并', '4. 探测与清洗官方字幕']"
                :key="idx"
                class="px-2.5 py-1.5 rounded-lg flex items-center justify-between border"
                :class="wsState.task.step_index > idx + 1 ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-600 dark:text-emerald-400 font-semibold' : (wsState.task.step_index === idx + 1 ? 'bg-blue-600 text-white border-blue-600 font-bold' : 'studio-card text-slate-400 border-transparent')"
              >
                <span class="truncate">{{ label }}</span>
                <span>{{ wsState.task.step_index > idx + 1 ? '✅' : (wsState.task.step_index === idx + 1 ? '⏳' : '⚪') }}</span>
              </div>
            </div>

            <div class="rounded-lg bg-slate-950 text-slate-300 p-2.5 font-mono text-xs flex flex-col gap-1 border border-slate-800">
              <div class="flex items-center justify-between text-slate-400 pb-1 border-b border-slate-800/80">
                <span class="flex items-center gap-1.5 text-emerald-400 font-semibold">
                  <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                  实时执行日志流 (最近 5 条)
                </span>
                <button @click="showConsole = !showConsole" class="text-blue-400 hover:underline">
                  {{ showConsole ? '收起底部完整终端' : '展开底部完整终端 ▲' }}
                </button>
              </div>
              <div v-if="!wsState.logs?.length" class="text-slate-500 py-1">正在等待后端输出日志...</div>
              <div v-for="(line, i) in (wsState.logs || []).slice(-5)" :key="i" class="truncate leading-relaxed text-slate-200">
                {{ line }}
              </div>
            </div>
          </div>

          <!-- STAGE A -->
          <div v-if="activeStage === 'a'" class="flex flex-col gap-3.5 text-xs">
            <div class="studio-subtle p-4 rounded-xl flex flex-col gap-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="font-bold text-sm">🔗 YouTube 视频链接与极速字幕通道</span>
                  <span
                    @click="openSettings('cookies')"
                    class="px-2 py-0.5 rounded-full text-[11px] font-semibold cursor-pointer border transition"
                    :class="cookiesStatus.effective_mode === 'file'
                      ? (cookiesStatus.has_auth_cookie ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30' : 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30')
                      : (cookiesStatus.effective_mode === 'browser' ? 'bg-blue-500/15 text-blue-600 dark:text-blue-400 border-blue-500/30' : 'bg-slate-500/10 text-slate-500 border-slate-500/20')"
                  >
                    <template v-if="cookiesStatus.effective_mode === 'file'">
                      {{ cookiesStatus.has_auth_cookie ? `🍪 会员 Cookie 已生效 (本地文件 · ${cookiesStatus.yt_cookie_count} 条)` : '⚠️ 本地 Cookie 未检出登录态' }}
                    </template>
                    <template v-else-if="cookiesStatus.effective_mode === 'browser'">
                      🌐 自动读取浏览器: {{ cookiesStatus.cookies_from_browser }}
                    </template>
                    <template v-else>
                      ⚪ 未配置会员 Cookie
                    </template>
                  </span>
                </div>
                <button @click="openSettings('cookies')" class="px-2.5 py-1 rounded-lg bg-blue-600/15 text-blue-600 dark:text-blue-400 hover:bg-blue-600 hover:text-white font-semibold transition">
                  🍪 配置会员 Cookies 与防风控
                </button>
              </div>
              <div class="flex gap-2">
                <input v-model="ytbUrl" type="text" placeholder="粘贴 YouTube 链接 (如 https://www.youtube.com/watch?v=...)" class="studio-input flex-1 px-3 py-2 rounded-lg font-mono text-xs" />
                <select v-model="ytbRes" class="studio-input px-3 py-2 rounded-lg font-semibold">
                  <option value="360">360p 极速</option>
                  <option value="720">720p 标清</option>
                  <option value="1080">1080p 高清 (含会员高码率)</option>
                  <option value="best">Best 最佳画质 (4K / 原画)</option>
                </select>
              </div>
              <div class="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                <button @click="downloadYoutube(false)" :disabled="wsState.task?.running" class="py-2.5 rounded-lg bg-blue-600 text-white font-semibold hover:bg-blue-700 disabled:opacity-50 transition">
                  {{ wsState.task?.running && wsState.task?.stage === 'download' ? `⏳ 正在下载 (${(wsState.task.percent || 0).toFixed(0)}%)...` : '📥 下载视频 (自动探测官方字幕)' }}
                </button>
                <button @click="downloadYoutube(true)" :disabled="wsState.task?.running" class="py-2.5 rounded-lg bg-indigo-600/15 text-indigo-600 dark:text-indigo-400 border border-indigo-500/30 font-semibold hover:bg-indigo-600 hover:text-white disabled:opacity-50 transition">
                  ⚡ 仅下载官方字幕 (秒级跳过转录)
                </button>
                <button v-if="wsState.video?.exists || wsState.files?.length" @click="deleteVideo" :disabled="wsState.task?.running" class="py-2.5 rounded-lg bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20 font-semibold hover:bg-rose-500 hover:text-white disabled:opacity-50 transition">
                  🗑️ 删除当前视频并清空工作区
                </button>
              </div>
            </div>

            <label class="studio-subtle border-2 border-dashed border-slate-300 dark:border-slate-700 rounded-xl p-6 text-center cursor-pointer hover:border-blue-500 transition block">
              <input type="file" class="hidden" accept=".mp4,.mov,.mkv,.avi,.flv,.wmv,.webm,.mp3,.wav,.m4a,.flac" @change="uploadVideoFile" />
              <div class="text-base font-semibold mb-1">📤 点击或拖拽本地视频 / 音频文件上传</div>
              <div class="text-slate-400">支持 MP4, MOV, MKV, AVI, WEBM, MP3, WAV, M4A（音频将自动合成黑屏视频流）</div>
            </label>
          </div>

          <!-- STAGE B -->
          <div v-if="activeStage === 'b'" class="flex flex-col gap-3.5 text-xs">
            <div class="studio-subtle p-3.5 rounded-xl flex flex-col gap-2.5">
              <div class="flex items-center justify-between">
                <span class="font-bold text-sm">🚀 字幕与三步翻译流水线 (6 步)</span>
                <button @click="openSettings('sub')" class="text-blue-500 hover:underline font-medium">⚙️ 打开字幕与领域词表设置</button>
              </div>
              <div class="grid grid-cols-2 md:grid-cols-3 gap-2">
                <div v-for="s in wsState.stage_b?.steps" :key="s.id" class="studio-card p-2.5 rounded-lg flex items-center justify-between" :class="s.done ? 'border-l-4 border-emerald-500' : ''">
                  <span class="font-medium">{{ s.name }}</span>
                  <span>{{ s.done ? '✅' : (wsState.task?.stage === 'subtitle' && wsState.task?.step_index === s.id ? '⏳' : '⚪') }}</span>
                </div>
              </div>
            </div>

            <div class="studio-subtle p-3 rounded-xl flex items-center justify-between">
              <div>
                <span class="font-bold">📄 上传本地字幕文件跳过 WhisperX (.srt / .vtt)</span>
                <span class="text-slate-400 ml-2">直接复用已有时间轴字幕并自动执行去重叠清洗</span>
              </div>
              <label class="px-3 py-1.5 rounded-lg bg-blue-600/15 text-blue-600 dark:text-blue-400 font-semibold cursor-pointer hover:bg-blue-600 hover:text-white transition">
                <input type="file" class="hidden" accept=".srt,.vtt" @change="uploadSubtitleBypass" />
                📂 选择 .srt / .vtt 上传
              </label>
            </div>

            <div v-if="wsState.stage_b?.suspicious_terms?.length" class="studio-subtle p-3.5 rounded-xl flex flex-col gap-2">
              <div class="font-bold">🔍 识别到的可疑或高频专业词汇</div>
              <div class="overflow-x-auto max-h-48">
                <table class="w-full text-left border-collapse">
                  <thead>
                    <tr class="border-b border-slate-200 dark:border-slate-700 text-slate-400">
                      <th class="py-1.5 px-2">词汇</th>
                      <th class="py-1.5 px-2">分类</th>
                      <th class="py-1.5 px-2">频次</th>
                      <th class="py-1.5 px-2">上下文示例</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-slate-200 dark:divide-slate-800">
                    <tr v-for="item in wsState.stage_b.suspicious_terms" :key="item.term">
                      <td class="py-1.5 px-2 font-mono font-semibold text-amber-500">{{ item.term }}</td>
                      <td class="py-1.5 px-2">{{ item.category }}</td>
                      <td class="py-1.5 px-2">{{ item.count }}</td>
                      <td class="py-1.5 px-2 text-slate-400 truncate max-w-md">{{ item.example }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div class="grid grid-cols-2 md:grid-cols-5 gap-2.5">
              <button @click="startSubtitlePipeline(false)" :disabled="wsState.task?.running" class="py-2.5 rounded-lg bg-blue-600 text-white font-bold hover:bg-blue-700 disabled:opacity-50 transition">
                ▶️ 开始处理字幕
              </button>
              <button v-if="wsState.stage_b?.src_srt_exists && !wsState.stage_b?.sub_video_exists" @click="startSubtitlePipeline(true)" :disabled="wsState.task?.running" class="py-2.5 rounded-lg bg-emerald-600 text-white font-semibold hover:bg-emerald-700 transition">
                🔥 烧录字幕到视频
              </button>
              <button @click="reapplyTerms" class="studio-subtle py-2.5 rounded-lg font-semibold hover:border-blue-500 transition">
                🔄 重新应用词表并清理
              </button>
              <a v-if="wsState.stage_b?.src_srt_exists" href="/api/subtitle/download-zip" class="studio-subtle py-2.5 rounded-lg font-semibold hover:border-blue-500 transition text-center">
                📥 下载所有 SRT 字幕
              </a>
              <button @click="resetSubtitles" class="studio-subtle py-2.5 rounded-lg font-semibold text-amber-600 hover:border-amber-500 transition">
                ♻️ 重新生成字幕
              </button>
              <button @click="archiveWorkspace" class="studio-subtle py-2.5 rounded-lg font-semibold text-emerald-600 hover:border-emerald-500 transition">
                🗂️ 归档到 History
              </button>
            </div>
          </div>

          <!-- STAGE C -->
          <div v-if="activeStage === 'c'" class="flex flex-col gap-3.5 text-xs">
            <div class="studio-subtle p-2.5 rounded-xl grid grid-cols-2 md:grid-cols-4 gap-2">
              <div v-for="s in wsState.stage_c?.steps" :key="s.id" class="studio-card p-2.5 rounded-lg flex items-center justify-between" :class="s.waiting ? 'border-l-4 border-amber-500' : (s.done ? 'border-l-4 border-emerald-500' : '')">
                <span :class="s.waiting ? 'font-bold text-amber-500' : 'font-medium'">{{ s.name }}</span>
                <span>{{ s.waiting ? '⏸️' : (s.done ? '✅' : '⏳') }}</span>
              </div>
            </div>

            <div v-if="speakerReview.available" class="studio-subtle p-3.5 rounded-xl flex flex-col gap-3.5 border border-blue-500/30">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex items-center gap-2.5">
                  <span class="text-sm font-bold">🎙️ 说话人识别结果与配音角色微调</span>
                  <span class="px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 font-semibold">
                    已启用跨角色边界隔离
                  </span>
                  <button @click="openSettings('dub')" class="text-blue-500 hover:underline font-medium">
                    ⚙️ 默认音色设置
                  </button>
                </div>

                <div class="studio-card p-0.5 rounded-lg flex items-center gap-1">
                  <button @click="speakerSubTab = 'cards'" :class="speakerSubTab === 'cards' ? 'bg-blue-600 text-white font-semibold' : 'text-slate-500'" class="px-3 py-1 rounded-md text-xs transition">
                    🎭 按说话人角色卡片 ({{ speakerReview.speakers.length }}人)
                  </button>
                  <button @click="speakerSubTab = 'table'" :class="speakerSubTab === 'table' ? 'bg-blue-600 text-white font-semibold' : 'text-slate-500'" class="px-3 py-1 rounded-md text-xs transition">
                    📝 逐句台词微调表 ({{ speakerReview.lines.length }}句)
                  </button>
                </div>
              </div>

              <div v-if="speakerSubTab === 'cards'" class="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                <div v-for="spk in speakerReview.speakers" :key="spk.speaker_id" class="studio-card p-3.5 rounded-xl flex flex-col gap-2.5 border-t-4 shadow-sm" :class="spk.gender === 'male' ? 'border-blue-500' : 'border-pink-500'">
                  <div class="flex items-center justify-between">
                    <span class="font-bold text-sm flex items-center gap-1.5">
                      <span>{{ spk.gender === 'male' ? '👨' : '👩' }}</span>
                      <code class="font-mono">{{ spk.speaker_id }}</code>
                    </span>
                    <span class="px-2 py-0.5 rounded bg-blue-500/10 text-blue-500 font-bold">共 {{ spk.count }} 句</span>
                  </div>

                  <div @click="seekToTime(spk.sample_start, spk.speaker_id, spk.sample_text)" class="text-slate-400 italic truncate cursor-pointer hover:text-blue-500" :title="spk.sample_text">
                    💬 "{{ spk.sample_text }}" ({{ spk.sample_timecode }})
                  </div>

                  <div v-if="spk.clip_url" class="studio-subtle p-2 rounded-lg flex flex-col gap-1">
                    <span class="text-slate-400 text-xs">🎧 原片人声切片试听:</span>
                    <audio :src="spk.clip_url" controls class="w-full h-8"></audio>
                  </div>

                  <div class="grid grid-cols-2 gap-2 pt-1">
                    <div class="flex flex-col gap-1">
                      <span class="text-slate-400">角色性别</span>
                      <select v-model="spk.gender" @change="syncSpeakerCardToLines(spk)" class="studio-input px-2 py-1.5 rounded-md font-semibold">
                        <option value="male">👨 男声 (Male)</option>
                        <option value="female">👩 女声 (Female)</option>
                      </select>
                    </div>
                    <div class="flex flex-col gap-1">
                      <span class="text-slate-400">专属绑定音色</span>
                      <select v-model="spk.voice" @change="syncSpeakerCardToLines(spk)" class="studio-input px-2 py-1.5 rounded-md font-medium">
                        <option value="">(跟随默认男/女音色)</option>
                        <option v-for="(vid, vlabel) in speakerReview.voices" :key="vid" :value="vid">{{ vlabel }}</option>
                      </select>
                    </div>
                  </div>
                </div>
              </div>

              <div v-if="speakerSubTab === 'table'" class="overflow-x-auto max-h-96 studio-card rounded-lg">
                <table class="w-full text-left border-collapse">
                  <thead class="sticky top-0 studio-subtle">
                    <tr class="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                      <th class="py-2 px-2.5">#</th>
                      <th class="py-2 px-2.5">时间轴 (点击跳转视频)</th>
                      <th class="py-2 px-2.5">说话人 ID</th>
                      <th class="py-2 px-2.5">性别</th>
                      <th class="py-2 px-2.5">专属音色</th>
                      <th class="py-2 px-2.5">配音台词</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-slate-200 dark:divide-slate-800">
                    <tr v-for="line in speakerReview.lines" :key="line.number" class="hover:bg-blue-500/5">
                      <td class="py-1.5 px-2.5 font-mono">{{ line.number }}</td>
                      <td @click="seekToTime(line.start_sec, line.speaker_id, line.text)" class="py-1.5 px-2.5 font-mono text-blue-500 font-medium cursor-pointer hover:underline whitespace-nowrap">
                        🎯 {{ line.time_range }}
                      </td>
                      <td class="py-1.5 px-2.5">
                        <input v-model="line.speaker_id" class="studio-input px-2 py-1 rounded font-mono w-28" />
                      </td>
                      <td class="py-1.5 px-2.5">
                        <select v-model="line.gender" class="studio-input px-2 py-1 rounded">
                          <option value="male">👨 male</option>
                          <option value="female">👩 female</option>
                        </select>
                      </td>
                      <td class="py-1.5 px-2.5">
                        <select v-model="line.voice" class="studio-input px-2 py-1 rounded w-44">
                          <option value="">(跟随默认)</option>
                          <option v-for="(vid, vlabel) in speakerReview.voices" :key="vid" :value="vid">{{ vlabel }}</option>
                        </select>
                      </td>
                      <td class="py-1.5 px-2.5">
                        <input v-model="line.text" class="studio-input w-full min-w-[260px] px-2 py-1 rounded" />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5 pt-1">
                <button @click="saveSpeakerOverrides(false)" class="py-2 rounded-lg studio-card font-semibold hover:border-blue-500 transition">
                  💾 仅保存说话人与音色修改 (清理变更句缓存)
                </button>
                <button @click="saveSpeakerOverrides(true)" :disabled="wsState.task?.running" class="py-2 rounded-lg bg-indigo-600 text-white font-semibold hover:bg-indigo-700 disabled:opacity-50 transition">
                  🔄 保存并增量重新合成配音
                </button>
              </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-3 gap-2.5">
              <button v-if="wsState.stage_c?.waiting_confirm" @click="startDubbing(true)" :disabled="wsState.task?.running" class="py-2.5 rounded-lg bg-blue-600 text-white font-bold shadow hover:bg-blue-700 transition">
                ▶️ 确认说话人并继续生成配音
              </button>
              <button v-else @click="startDubbing(false)" :disabled="wsState.task?.running" class="py-2.5 rounded-lg bg-blue-600 text-white font-bold shadow hover:bg-blue-700 disabled:opacity-50 transition">
                🎙️ 开始生成配音任务
              </button>
              <button @click="deleteDubbing" class="studio-subtle py-2.5 rounded-lg font-semibold text-rose-500 hover:border-rose-500 transition">
                🗑️ 删除配音文件重试
              </button>
              <button @click="archiveWorkspace" class="studio-subtle py-2.5 rounded-lg font-semibold text-emerald-600 hover:border-emerald-500 transition">
                🗂️ 归档到 History
              </button>
            </div>
          </div>
        </section>
      </main>

      <!-- ==================== 右侧信息栏 (3 Cols / 25% Width) ==================== -->
      <aside class="col-span-12 lg:col-span-3 flex flex-col gap-4">
        <div class="studio-card rounded-xl p-3.5 flex flex-col gap-2.5 shadow-sm">
          <div class="text-xs font-bold flex items-center justify-between">
            <span>🖼️ 视频封面与标题</span>
          </div>
          <div v-if="wsState.video?.cover_url" class="rounded-lg overflow-hidden border border-slate-200 dark:border-slate-800">
            <img :src="wsState.video.cover_url" class="w-full h-36 object-cover" />
          </div>
          <div v-else class="rounded-lg h-32 studio-subtle border-2 border-dashed flex flex-col items-center justify-center text-slate-400 text-xs">
            <span class="text-xl mb-1">🖼️</span>
            <span>暂未下载封面</span>
          </div>
          <div class="font-bold text-xs text-center pt-0.5 leading-snug">{{ wsState.video?.title || '暂未获取到视频标题' }}</div>
        </div>

        <div class="studio-card rounded-xl p-3.5 flex flex-col gap-2.5 shadow-sm flex-1">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold">📂 文件浏览 (output/)</span>
            <div class="flex gap-1">
              <button @click="fetchWorkspaceState(true)" class="studio-subtle px-2 py-0.5 rounded text-xs hover:border-blue-500">🔄 刷新</button>
              <button @click="expandedDirs = {}" class="studio-subtle px-2 py-0.5 rounded text-xs hover:border-blue-500">📁 全部收起</button>
              <button v-if="wsState.files?.length" @click="deleteVideo" class="studio-subtle px-2 py-0.5 rounded text-xs text-rose-500 hover:border-rose-500">🗑️ 清空</button>
            </div>
          </div>

          <div class="studio-subtle rounded-lg p-2.5 text-xs font-mono flex flex-col gap-1 max-h-80 overflow-y-auto">
            <div v-if="!wsState.files?.length" class="text-slate-400 text-center py-6 font-sans">暂无产出文件</div>
            <template v-for="node in wsState.files" :key="node.path">
              <div v-if="node.type === 'dir'">
                <button @click="toggleDir(node.path)" class="w-full text-left py-1 px-1.5 rounded hover:bg-blue-500/10 flex items-center justify-between font-semibold">
                  <span>{{ expandedDirs[node.path] ? '▼ 📂' : '▶ 📁' }} {{ node.name }}/</span>
                  <span class="text-slate-400">{{ node.count }}</span>
                </button>
                <div v-if="expandedDirs[node.path]" class="pl-4 flex flex-col gap-0.5 mt-0.5 border-l border-slate-200 dark:border-slate-700 ml-2">
                  <template v-for="sub in node.children" :key="sub.path">
                    <div v-if="sub.type === 'dir'">
                      <button @click="toggleDir(sub.path)" class="w-full text-left py-0.5 px-1 rounded hover:bg-blue-500/10 font-semibold">
                        {{ expandedDirs[sub.path] ? '▼ 📂' : '▶ 📁' }} {{ sub.name }}/ ({{ sub.count }})
                      </button>
                      <div v-if="expandedDirs[sub.path]" class="pl-4 flex flex-col gap-0.5">
                        <a v-for="f2 in sub.children" :key="f2.path" :href="f2.url" :download="f2.name" class="py-0.5 px-1 rounded hover:bg-blue-500/10 hover:text-blue-500 truncate block">
                          📄 {{ f2.name }} <span class="text-slate-400">({{ f2.size }})</span>
                        </a>
                      </div>
                    </div>
                    <a v-else :href="sub.url" :download="sub.name" class="py-0.5 px-1 rounded hover:bg-blue-500/10 hover:text-blue-500 truncate flex justify-between">
                      <span class="truncate">📄 {{ sub.name }}</span>
                      <span class="text-slate-400 ml-1 shrink-0">{{ sub.size }}</span>
                    </a>
                  </template>
                </div>
              </div>
              <a v-else :href="node.url" :download="node.name" class="py-1 px-1.5 rounded hover:bg-blue-500/10 hover:text-blue-500 flex items-center justify-between">
                <span class="truncate">📄 {{ node.name }}</span>
                <span class="text-slate-400 ml-1 shrink-0">{{ node.size }}</span>
              </a>
            </template>
          </div>
        </div>

        <div class="studio-card rounded-xl p-3.5 flex flex-col gap-2 shadow-sm">
          <div class="text-xs font-bold">🔍 视频编码对比 (FFprobe)</div>
          <div v-if="wsState.encoding?.length" class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs font-mono">
              <thead>
                <tr class="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                  <th class="py-1 px-1.5">阶段</th>
                  <th class="py-1 px-1.5">编码</th>
                  <th class="py-1 px-1.5">分辨率</th>
                  <th class="py-1 px-1.5">体积</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-200 dark:divide-slate-800">
                <tr v-for="row in wsState.encoding" :key="row.Stage">
                  <td class="py-1.5 px-1.5 font-sans font-semibold">{{ row.Stage }}</td>
                  <td class="py-1.5 px-1.5">{{ row.VideoCodec }}/{{ row.AudioCodec }}</td>
                  <td class="py-1.5 px-1.5">{{ row.Resolution }}</td>
                  <td class="py-1.5 px-1.5">{{ row.Size }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="text-xs text-slate-400 py-2 text-center">暂无视频编码信息</div>
        </div>
      </aside>
    </div>

    <!-- ==================== 2-ALT. Web 原生批量队列工作台 (三段式监控中心) ==================== -->
    <div v-if="workspaceMode === 'batch'" class="flex-1 p-4 max-w-[1720px] w-full mx-auto flex flex-col gap-4">

      <!-- ==================== 第一段：批量 URL 添入与单任务参数模板面板 ==================== -->
      <section class="studio-card rounded-xl p-4 flex flex-col gap-3.5 shadow-sm">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2.5">
            <span class="text-lg">🚀</span>
            <div>
              <h2 class="text-sm font-bold">批量链接入队与独立参数模板</h2>
              <p class="text-xs text-slate-400">支持一次粘贴多个在线视频链接（每行一条），入队后自动异步嗅探标题、封面与时长</p>
            </div>
          </div>
          <div class="flex flex-wrap items-center gap-2 text-xs">
            <span
              v-if="!showBatchAdvForm && batchForm.tts_method"
              class="px-2.5 py-1 rounded-lg bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30 font-semibold flex items-center gap-1.5"
            >
              <span>⚠️ 新任务独立 TTS: {{ batchForm.tts_method }}</span>
              <button
                type="button"
                @click="batchForm.tts_method = ''; batchForm.male_voice = ''; batchForm.female_voice = ''"
                class="underline font-bold hover:text-amber-500"
              >重置跟随全局</button>
            </span>
            <button @click="showBatchAdvForm = !showBatchAdvForm" class="studio-subtle px-3 py-1.5 rounded-lg font-semibold hover:border-blue-500 transition">
              {{ showBatchAdvForm ? '▲ 收起高级音色/字幕策略' : '⚙️ 展开高级独立参数 (TTS/音色/官方字幕/人工卡点)' }}
            </button>
          </div>
        </div>

        <div class="grid grid-cols-12 gap-3.5 items-stretch text-xs">
          <!-- Left: Multi-line URL Input -->
          <div class="col-span-12 lg:col-span-6 flex flex-col gap-1.5">
            <label class="font-semibold text-slate-500 flex items-center justify-between">
              <span>🔗 视频链接列表 (每行一个 YouTube / 在线视频 URL)</span>
              <button v-if="batchForm.urlsText.trim()" @click="batchForm.urlsText = ''" class="text-slate-400 hover:text-rose-500">清空输入</button>
            </label>
            <textarea
              v-model="batchForm.urlsText"
              rows="4"
              placeholder="https://www.youtube.com/watch?v=U4aFbyzrTdc&#10;https://www.youtube.com/watch?v=..."
              class="studio-input w-full p-2.5 rounded-xl font-mono text-xs flex-1 leading-relaxed"
            ></textarea>
          </div>

          <!-- Right: Core Per-Task Parameters & Submit -->
          <div class="col-span-12 lg:col-span-6 flex flex-col justify-between gap-2.5">
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              <div class="flex flex-col gap-1 sm:col-span-2">
                <label class="font-semibold text-slate-500">🎯 流水线处理模式</label>
                <select v-model="batchForm.mode" class="studio-input px-2.5 py-2 rounded-lg font-semibold">
                  <option value="dub_video">🎙️ 字幕 + 多角色配音成片 (MP4)</option>
                  <option value="sub_video">🎬 字幕 + 压制双语字幕视频 (MP4)</option>
                  <option value="sub_only">📝 仅生成双语字幕文件 (SRT)</option>
                </select>
              </div>

              <div class="flex flex-col gap-1">
                <label class="font-semibold text-slate-500">📺 下载清晰度</label>
                <select v-model="batchForm.resolution" class="studio-input px-2.5 py-2 rounded-lg font-semibold">
                  <option value="1080">1080p 高清</option>
                  <option value="720">720p 标清</option>
                  <option value="360">360p 极速</option>
                  <option value="best">Best 原画</option>
                </select>
              </div>

              <div class="flex flex-col gap-1">
                <label class="font-semibold text-slate-500">🗣️ 原视频语言</label>
                <input
                  v-model="batchForm.source_lang"
                  list="src-lang-list"
                  :placeholder="`默认 (${cfg.whisper?.language || 'en'})`"
                  class="studio-input px-2.5 py-2 rounded-lg"
                />
                <datalist id="src-lang-list">
                  <option value="en">English (en)</option>
                  <option value="zh">中文 (zh)</option>
                  <option value="ja">日本語 (ja)</option>
                  <option value="ko">한국어 (ko)</option>
                  <option value="fr">Français (fr)</option>
                  <option value="de">Deutsch (de)</option>
                  <option value="es">Español (es)</option>
                  <option value="auto">自动检测 (auto)</option>
                </datalist>
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5 items-end">
              <div class="flex flex-col gap-1">
                <label class="font-semibold text-slate-500">🌍 翻译目标语言</label>
                <input
                  v-model="batchForm.target_lang"
                  list="target-lang-list"
                  :placeholder="`默认 (${cfg.target_language || '简体中文'})`"
                  class="studio-input px-2.5 py-2 rounded-lg"
                />
                <datalist id="target-lang-list">
                  <option value="简体中文"></option>
                  <option value="繁體中文"></option>
                  <option value="English"></option>
                  <option value="日本語"></option>
                  <option value="French"></option>
                  <option value="German"></option>
                  <option value="Spanish"></option>
                </datalist>
              </div>

              <div class="sm:col-span-2 flex gap-2">
                <button
                  @click="addBatchTasks(false)"
                  class="flex-1 py-2.5 px-4 rounded-xl bg-blue-600 text-white font-bold hover:bg-blue-700 transition shadow-sm flex items-center justify-center gap-1.5"
                >
                  <span>➕ 加入批量队列</span>
                </button>
                <button
                  @click="addBatchTasks(true)"
                  :disabled="batchQueue.running || wsState.task?.running"
                  class="py-2.5 px-4 rounded-xl bg-emerald-600 text-white font-bold hover:bg-emerald-700 disabled:opacity-50 transition shadow-sm whitespace-nowrap"
                >
                  🚀 入队并立即开跑
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- Expandable Advanced Per-Task Overrides -->
        <div v-if="showBatchAdvForm" class="studio-subtle rounded-xl p-3.5 grid grid-cols-1 md:grid-cols-5 gap-3 text-xs border border-blue-500/20">
          <div class="flex flex-col gap-1">
            <label class="font-semibold text-slate-500">🔊 独立指定 TTS 引擎</label>
            <select v-model="batchForm.tts_method" @change="batchForm.male_voice = ''; batchForm.female_voice = ''" class="studio-input px-2.5 py-1.5 rounded-lg">
              <option value="">跟随全局 ({{ cfg.tts_method || 'doubao_tts' }})</option>
              <option value="doubao_tts">🌋 火山豆包 TTS 2.0</option>
              <option value="elevenlabs_tts">🌐 ElevenLabs 中文配音</option>
              <option value="edge_tts">🎙️ 微软 Edge TTS</option>
              <option value="sf_cosyvoice2">🧬 SiliconFlow CosyVoice2</option>
              <option value="gpt_sovits">🎭 GPT-SoVITS</option>
            </select>
          </div>

          <div class="flex flex-col gap-1">
            <label class="font-semibold text-slate-500">👨 独立默认男声</label>
            <select v-model="batchForm.male_voice" class="studio-input px-2.5 py-1.5 rounded-lg">
              <option value="">跟随全局默认男声</option>
              <option
                v-for="(vid, vlabel) in getVoiceCatalogForMethod(batchForm.tts_method, 'male')"
                :key="vid"
                :value="vid"
              >{{ vlabel }}</option>
            </select>
          </div>

          <div class="flex flex-col gap-1">
            <label class="font-semibold text-slate-500">👩 独立默认女声</label>
            <select v-model="batchForm.female_voice" class="studio-input px-2.5 py-1.5 rounded-lg">
              <option value="">跟随全局默认女声</option>
              <option
                v-for="(vid, vlabel) in getVoiceCatalogForMethod(batchForm.tts_method, 'female')"
                :key="vid"
                :value="vid"
              >{{ vlabel }}</option>
            </select>
          </div>

          <label class="studio-card p-2.5 rounded-lg flex items-center justify-between cursor-pointer">
            <div>
              <div class="font-bold">⚡ 优先官方字幕</div>
              <div class="text-slate-400">有 CC 字幕时秒级跳过转录</div>
            </div>
            <input type="checkbox" v-model="batchForm.prefer_official_sub" class="w-4 h-4 accent-blue-600" />
          </label>

          <label class="studio-card p-2.5 rounded-lg flex items-center justify-between cursor-pointer border-amber-500/30">
            <div>
              <div class="font-bold text-amber-600 dark:text-amber-400">⏸️ 配音前挂起确认</div>
              <div class="text-slate-400">识别完说话人后挂起不阻塞队列</div>
            </div>
            <input type="checkbox" v-model="batchForm.pause_before_dub" class="w-4 h-4 accent-amber-500" />
          </label>
        </div>
      </section>

      <!-- ==================== 第二段：实时进度大盘与队列调度控制中心 ==================== -->
      <section class="studio-card rounded-xl p-4 flex flex-col gap-3 shadow-sm">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-2 text-xs">
            <span class="font-bold text-sm mr-1">📊 队列调度中心</span>
            <span class="studio-subtle px-2.5 py-1 rounded-lg font-semibold">
              总计 <b class="text-blue-600">{{ batchQueue.stats?.total || 0 }}</b>
            </span>
            <span class="px-2.5 py-1 rounded-lg bg-slate-500/10 text-slate-600 dark:text-slate-300 font-medium">
              ⏳ 待处理 <b>{{ batchQueue.stats?.pending || 0 }}</b>
            </span>
            <span v-if="batchQueue.stats?.running" class="px-2.5 py-1 rounded-lg bg-blue-500/15 text-blue-600 dark:text-blue-400 font-bold animate-pulse">
              🚀 执行中 <b>{{ batchQueue.stats.running }}</b>
            </span>
            <span v-if="batchQueue.stats?.waiting_review" class="px-2.5 py-1 rounded-lg bg-amber-500/15 text-amber-600 dark:text-amber-400 font-bold">
              ⏸️ 待确认说话人 <b>{{ batchQueue.stats.waiting_review }}</b>
            </span>
            <span v-if="batchQueue.stats?.paused" class="px-2.5 py-1 rounded-lg bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 font-semibold">
              ⏯️ 已暂停(含断点) <b>{{ batchQueue.stats.paused }}</b>
            </span>
            <span class="px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 font-semibold">
              ✅ 已完成 <b>{{ batchQueue.stats?.completed || 0 }}</b>
            </span>
            <span v-if="batchQueue.stats?.error" class="px-2.5 py-1 rounded-lg bg-rose-500/15 text-rose-600 dark:text-rose-400 font-bold">
              ❌ 失败 <b>{{ batchQueue.stats.error }}</b>
            </span>
          </div>

          <div class="flex flex-wrap items-center gap-2 text-xs">
            <button
              v-if="!batchQueue.running"
              @click="startBatchQueue"
              :disabled="wsState.task?.running || !batchTasks.length"
              class="px-4 py-2 rounded-xl bg-blue-600 text-white font-bold hover:bg-blue-700 disabled:opacity-50 transition shadow-sm flex items-center gap-1.5"
            >
              <span>▶️ 启动 / 续跑批量队列</span>
            </button>

            <button
              v-if="batchQueue.running"
              @click="toggleBatchPauseAfterCurrent"
              :class="batchQueue.pause_after_current ? 'bg-amber-500 text-white' : 'studio-subtle hover:border-amber-500 text-amber-600 dark:text-amber-400'"
              class="px-3.5 py-2 rounded-xl font-bold transition"
            >
              {{ batchQueue.pause_after_current ? '⏳ 将在当前视频完成后暂停 (点击取消)' : '⏸️ 当前视频完成后暂停队列' }}
            </button>

            <button
              v-if="batchQueue.running"
              @click="stopBatchQueue"
              class="px-3.5 py-2 rounded-xl bg-rose-500 text-white font-bold hover:bg-rose-600 transition"
            >
              ⏹️ 立即中断并保存断点
            </button>

            <button
              v-if="batchQueue.has_single_stash && !batchQueue.running"
              @click="restoreSingleStash"
              class="px-3 py-1.5 rounded-lg bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30 font-semibold hover:bg-amber-500 hover:text-white transition"
            >
              📥 恢复原单视频工作区
            </button>

            <button
              v-if="batchQueue.stats?.completed"
              @click="clearBatchTasks('completed')"
              class="studio-subtle px-3 py-1.5 rounded-lg font-medium hover:border-blue-500"
            >
              🧹 清理已完成
            </button>

            <button
              v-if="batchTasks.length && !batchQueue.running"
              @click="clearBatchTasks('all')"
              class="studio-subtle px-3 py-1.5 rounded-lg font-medium text-rose-500 hover:border-rose-500"
            >
              🗑️ 清空全部
            </button>

            <button @click="fetchBatchState" class="studio-subtle px-3 py-1.5 rounded-lg font-semibold hover:border-blue-500">
              🔄 刷新
            </button>
          </div>
        </div>

        <div v-if="batchQueue.running || (wsState.task?.running && wsState.task?.stage === 'batch')" class="rounded-xl p-3.5 border-2 border-blue-500/40 bg-blue-500/5 flex flex-col gap-2.5">
          <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div class="flex items-center gap-2.5">
              <span class="w-3 h-3 rounded-full bg-blue-600 animate-ping"></span>
              <div>
                <div class="font-bold text-sm text-blue-600 dark:text-blue-400 flex items-center gap-2">
                  <span>{{ wsState.task?.step_name || '正在执行批处理任务...' }}</span>
                  <span v-if="wsState.task?.elapsed_sec" class="px-2 py-0.5 rounded bg-slate-500/10 text-slate-500 font-mono text-xs font-normal">
                    ⏱️ {{ formatElapsed(wsState.task.elapsed_sec) }}
                  </span>
                </div>
                <div class="text-slate-500 font-mono mt-0.5">{{ wsState.task?.sub_step || '正在处理中...' }}</div>
              </div>
            </div>
            <div class="flex items-center gap-2 font-mono">
              <span v-if="wsState.task?.speed" class="px-2 py-1 rounded bg-emerald-500/10 text-emerald-500 font-bold">🚀 {{ wsState.task.speed }}</span>
              <span v-if="wsState.task?.eta" class="px-2 py-1 rounded bg-amber-500/10 text-amber-500 font-semibold">⏳ 剩余 {{ wsState.task.eta }}</span>
              <span class="text-base font-extrabold text-blue-600">{{ (wsState.task?.percent || 0).toFixed(1) }}%</span>
            </div>
          </div>
          <div class="w-full h-2.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden p-0.5">
            <div class="h-full rounded-full bg-gradient-to-r from-blue-600 via-indigo-500 to-emerald-500 transition-all duration-300" :style="{ width: `${Math.min(100, Math.max(2, wsState.task?.percent || 2))}%` }"></div>
          </div>
        </div>
      </section>

      <!-- ==================== 第三段：富媒体任务队列列表 ==================== -->
      <section class="studio-card rounded-xl p-4 flex flex-col gap-3 shadow-sm flex-1">
        <div v-if="!batchTasks.length" class="py-16 text-center flex flex-col items-center justify-center gap-2 text-slate-400">
          <span class="text-3xl">📭</span>
          <div class="text-sm font-bold">当前批量队列为空</div>
          <div class="text-xs">请在上方粘贴一个或多个视频链接并点击「➕ 加入批量队列」</div>
        </div>

        <div v-else class="flex flex-col gap-3">
          <div
            v-for="(t, idx) in batchTasks"
            :key="t.id"
            class="studio-subtle rounded-xl p-3.5 transition border flex flex-col gap-3"
            :class="{
              'border-2 border-blue-500 bg-blue-500/5 shadow-md': t.status === 'running' || batchQueue.active_task_id === t.id,
              'border-amber-500/60 bg-amber-500/5': t.status === 'waiting_review',
              'border-emerald-500/40': t.status === 'completed',
              'border-rose-500/50 bg-rose-500/5': t.status === 'error'
            }"
          >
            <div class="grid grid-cols-12 gap-3 items-center text-xs">

              <!-- 1. Order & Cover Thumbnail + Title (4 Cols) -->
              <div class="col-span-12 lg:col-span-4 flex items-center gap-3 min-w-0">
                <div class="flex flex-col items-center gap-1 shrink-0">
                  <span class="px-2 py-0.5 rounded bg-slate-500/15 font-mono font-bold text-slate-500">#{{ idx + 1 }}</span>
                  <div class="flex flex-col gap-0.5" v-if="t.status !== 'running'">
                    <button @click="moveBatchTask(t.id, 'up')" :disabled="idx === 0" class="hover:text-blue-500 disabled:opacity-25 leading-none" title="上移">▲</button>
                    <button @click="moveBatchTask(t.id, 'down')" :disabled="idx === batchTasks.length - 1" class="hover:text-blue-500 disabled:opacity-25 leading-none" title="下移">▼</button>
                  </div>
                </div>

                <div class="w-28 h-16 rounded-lg overflow-hidden studio-card shrink-0 relative flex items-center justify-center bg-slate-900">
                  <img v-if="t.thumbnail" :src="t.thumbnail" class="w-full h-full object-cover" />
                  <span v-else class="text-lg">🎬</span>
                  <span v-if="t.duration_str" class="absolute bottom-1 right-1 px-1.5 py-0.2 rounded bg-black/75 text-white font-mono text-[10px]">
                    {{ t.duration_str }}
                  </span>
                </div>

                <div class="flex flex-col gap-1 min-w-0 flex-1">
                  <div class="font-bold text-sm truncate" :title="t.title">{{ t.title || t.url }}</div>
                  <div class="flex flex-wrap items-center gap-1.5 text-slate-400">
                    <span v-if="t.uploader" class="px-1.5 py-0.2 rounded bg-slate-500/10 text-slate-500 font-medium truncate max-w-[140px]">👤 {{ t.uploader }}</span>
                    <a :href="t.url" target="_blank" class="font-mono hover:text-blue-500 truncate max-w-[220px]" :title="t.url">{{ t.url }}</a>
                  </div>
                  <div class="flex flex-wrap items-center gap-1.5 mt-0.5">
                    <span v-if="batchQueue.studio_loaded_task_id === t.id" class="px-1.5 py-0.2 rounded bg-indigo-600 text-white font-semibold text-[11px]">
                      🔧 当前已载入单视频工作台
                    </span>
                    <span v-if="t.outputs?.has_checkpoint && t.status !== 'completed'" class="px-1.5 py-0.2 rounded bg-blue-500/15 text-blue-500 font-semibold text-[11px]">
                      💾 含断点缓存
                    </span>
                  </div>
                </div>
              </div>

              <!-- 2. Inline Editable Parameters (3 Cols) -->
              <div class="col-span-12 lg:col-span-3 flex flex-col gap-1.5">
                <div class="grid grid-cols-2 gap-1.5">
                  <select
                    v-model="t.mode"
                    @change="saveTaskInline(t)"
                    :disabled="t.status === 'running'"
                    class="studio-card px-2 py-1 rounded-lg font-semibold"
                  >
                    <option value="dub_video">🎙️ 字幕+配音成片</option>
                    <option value="sub_video">🎬 字幕压制视频</option>
                    <option value="sub_only">📝 仅双语字幕SRT</option>
                  </select>

                  <select
                    v-model="t.resolution"
                    @change="saveTaskInline(t)"
                    :disabled="t.status === 'running'"
                    class="studio-card px-2 py-1 rounded-lg font-mono"
                  >
                    <option value="1080">1080p</option>
                    <option value="720">720p</option>
                    <option value="360">360p</option>
                    <option value="best">Best</option>
                  </select>
                </div>

                <div class="flex items-center gap-1">
                  <input
                    v-model="t.source_lang"
                    @change="saveTaskInline(t)"
                    :disabled="t.status === 'running'"
                    :placeholder="`源:${cfg.whisper?.language || 'en'}`"
                    class="studio-card px-2 py-1 rounded-lg w-20 text-center font-mono"
                  />
                  <span class="text-slate-400">→</span>
                  <input
                    v-model="t.target_lang"
                    @change="saveTaskInline(t)"
                    :disabled="t.status === 'running'"
                    :placeholder="`译:${cfg.target_language || '简体中文'}`"
                    class="studio-card px-2 py-1 rounded-lg flex-1 min-w-0"
                  />
                  <button
                    @click="expandedTaskConfigId = (expandedTaskConfigId === t.id ? null : t.id)"
                    class="studio-card px-2 py-1 rounded-lg hover:border-blue-500 shrink-0"
                    title="展开此任务的独立音色与策略配置"
                  >
                    ⚙️
                  </button>
                </div>

                <div class="flex flex-wrap gap-1 text-[11px] text-slate-400">
                  <span class="px-1.5 py-0.2 rounded studio-card">
                    {{ t.prefer_official_sub ? '⚡ 优先CC字幕' : '🎙️ 强制WhisperX' }}
                  </span>
                  <span v-if="t.mode === 'dub_video'" class="px-1.5 py-0.2 rounded studio-card">
                    {{ t.pause_before_dub ? '⏸️ 配音前人工确认' : '🤖 全自动配音' }}
                  </span>
                  <span v-if="t.tts_method" class="px-1.5 py-0.2 rounded studio-card text-blue-500 font-semibold">
                    {{ t.tts_method }}
                  </span>
                </div>
              </div>

              <!-- 3. Status & Progress Bar (2 Cols) -->
              <div class="col-span-12 lg:col-span-2 flex flex-col gap-1.5">
                <div class="flex items-center justify-between">
                  <span
                    class="px-2 py-0.5 rounded-full font-bold text-xs"
                    :class="{
                      'bg-slate-500/15 text-slate-500': t.status === 'pending' || t.status === 'probing',
                      'bg-blue-600 text-white animate-pulse': t.status === 'running',
                      'bg-amber-500 text-white': t.status === 'waiting_review',
                      'bg-indigo-500/15 text-indigo-500': t.status === 'paused',
                      'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400': t.status === 'completed',
                      'bg-rose-500/15 text-rose-500': t.status === 'error'
                    }"
                  >
                    {{ formatTaskStatus(t.status) }}
                  </span>
                  <span class="font-mono font-bold text-slate-500">
                    {{ (t.status === 'running' && wsState.task?.percent ? wsState.task.percent : (t.progress || 0)).toFixed(0) }}%
                  </span>
                </div>

                <div class="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                  <div
                    class="h-full transition-all duration-300"
                    :class="{
                      'bg-blue-600': t.status === 'running' || t.status === 'pending',
                      'bg-amber-500': t.status === 'waiting_review',
                      'bg-indigo-500': t.status === 'paused',
                      'bg-emerald-500': t.status === 'completed',
                      'bg-rose-500': t.status === 'error'
                    }"
                    :style="{ width: `${Math.min(100, Math.max(0, t.status === 'running' && wsState.task?.percent ? wsState.task.percent : (t.progress || 0)))}%` }"
                  ></div>
                </div>

                <div class="text-slate-500 truncate text-[11px]" :title="t.current_step">
                  {{ t.current_step || '等待执行' }}
                </div>
                <div v-if="t.error_msg" class="text-rose-500 font-mono text-[11px] truncate" :title="t.error_msg">
                  ⚠️ {{ t.error_msg }}
                </div>
              </div>

              <!-- 4. Output Preview, Downloads & Task Control Buttons (3 Cols) -->
              <div class="col-span-12 lg:col-span-3 flex flex-wrap items-center justify-end gap-1.5">
                <button
                  v-if="t.status === 'waiting_review'"
                  @click="loadBatchTaskToStudio(t, 'c')"
                  class="px-2.5 py-1.5 rounded-lg bg-amber-500 text-white font-bold hover:bg-amber-600 transition shadow-xs"
                >
                  🎙️ 确认说话人音色
                </button>
                <button
                  v-if="t.status === 'waiting_review' && !batchQueue.running"
                  @click="runSingleBatchTask(t.id, false)"
                  class="studio-card px-2.5 py-1.5 rounded-lg font-semibold hover:border-emerald-500 text-emerald-600 dark:text-emerald-400"
                  title="跳过人工调整，按默认音色直接继续合成配音"
                >
                  ⚡ 直接合成配音
                </button>

                <button
                  v-if="t.outputs?.dub_video_url || t.outputs?.sub_video_url || t.outputs?.orig_video_url"
                  @click="openBatchPreviewModal(t)"
                  class="px-2.5 py-1.5 rounded-lg bg-indigo-600/15 text-indigo-600 dark:text-indigo-400 border border-indigo-500/30 font-bold hover:bg-indigo-600 hover:text-white transition"
                >
                  ▶️ 预览成片
                </button>

                <a
                  v-if="t.outputs?.dub_video_url"
                  :href="t.outputs.dub_video_url"
                  download
                  class="studio-card px-2 py-1.5 rounded-lg font-semibold text-emerald-600 dark:text-emerald-400 hover:border-emerald-500"
                >
                  📥 配音MP4
                </a>
                <a
                  v-else-if="t.outputs?.sub_video_url"
                  :href="t.outputs.sub_video_url"
                  download
                  class="studio-card px-2 py-1.5 rounded-lg font-semibold text-blue-600 dark:text-blue-400 hover:border-blue-500"
                >
                  📥 字幕MP4
                </a>

                <a
                  v-if="t.outputs?.zip_srt_url"
                  :href="t.outputs.zip_srt_url"
                  download
                  class="studio-card px-2 py-1.5 rounded-lg font-semibold hover:border-blue-500"
                >
                  📄 字幕包
                </a>

                <button
                  v-if="t.status !== 'running' && !batchQueue.running"
                  @click="runSingleBatchTask(t.id, false)"
                  class="studio-card px-2.5 py-1.5 rounded-lg font-bold text-blue-600 dark:text-blue-400 hover:border-blue-500"
                  :title="t.outputs?.has_checkpoint ? '从上次保存的断点继续执行' : '单独启动此任务'"
                >
                  {{ t.status === 'error' || t.status === 'paused' ? '🔄 断点续跑' : '▶️ 单跑' }}
                </button>

                <button
                  v-if="t.outputs?.has_checkpoint && t.status !== 'running' && !batchQueue.running"
                  @click="resetBatchTask(t.id)"
                  class="studio-card px-2 py-1.5 rounded-lg text-slate-500 hover:text-amber-500 hover:border-amber-500"
                  title="清空该任务的中间缓存，以便从头重跑"
                >
                  ♻️ 重置
                </button>

                <button
                  v-if="t.status !== 'running' && !batchQueue.running"
                  @click="loadBatchTaskToStudio(t, t.status === 'waiting_review' ? 'c' : 'b')"
                  class="studio-card px-2.5 py-1.5 rounded-lg font-semibold hover:border-indigo-500"
                  title="将该任务载入单视频工作台，进行字幕精修、词汇纠错或角色试听"
                >
                  🔧 载入工作台
                </button>

                <button
                  v-if="t.status !== 'running'"
                  @click="deleteBatchTask(t.id)"
                  class="studio-card px-2 py-1.5 rounded-lg text-rose-500 hover:border-rose-500"
                  title="删除任务与缓存文件"
                >
                  🗑️
                </button>
              </div>
            </div>

            <!-- Per-row Expandable Advanced Settings Drawer -->
            <div v-if="expandedTaskConfigId === t.id" class="studio-card rounded-xl p-3 grid grid-cols-1 md:grid-cols-5 gap-2.5 text-xs border border-blue-500/30">
              <div class="flex flex-col gap-1">
                <label class="text-slate-400 font-medium">🔊 独立 TTS 引擎</label>
                <select v-model="t.tts_method" @change="t.male_voice = ''; t.female_voice = ''; saveTaskInline(t)" class="studio-input px-2 py-1 rounded">
                  <option value="">跟随全局 ({{ cfg.tts_method || 'doubao_tts' }})</option>
                  <option value="doubao_tts">🌋 火山豆包 TTS 2.0</option>
                  <option value="elevenlabs_tts">🌐 ElevenLabs 中文配音</option>
                  <option value="edge_tts">🎙️ 微软 Edge TTS</option>
                  <option value="sf_cosyvoice2">🧬 CosyVoice2</option>
                  <option value="gpt_sovits">🎭 GPT-SoVITS</option>
                </select>
              </div>

              <div class="flex flex-col gap-1">
                <label class="text-slate-400 font-medium">👨 独立默认男声</label>
                <select v-model="t.male_voice" @change="saveTaskInline(t)" class="studio-input px-2 py-1 rounded">
                  <option value="">跟随全局男声</option>
                  <option
                    v-for="(vid, vlabel) in getVoiceCatalogForMethod(t.tts_method, 'male')"
                    :key="vid"
                    :value="vid"
                  >{{ vlabel }}</option>
                </select>
              </div>

              <div class="flex flex-col gap-1">
                <label class="text-slate-400 font-medium">👩 独立默认女声</label>
                <select v-model="t.female_voice" @change="saveTaskInline(t)" class="studio-input px-2 py-1 rounded">
                  <option value="">跟随全局女声</option>
                  <option
                    v-for="(vid, vlabel) in getVoiceCatalogForMethod(t.tts_method, 'female')"
                    :key="vid"
                    :value="vid"
                  >{{ vlabel }}</option>
                </select>
              </div>

              <label class="studio-subtle p-2 rounded flex items-center justify-between cursor-pointer">
                <span>⚡ 优先使用官方/CC字幕</span>
                <input type="checkbox" v-model="t.prefer_official_sub" @change="saveTaskInline(t)" class="w-4 h-4 accent-blue-600" />
              </label>

              <label class="studio-subtle p-2 rounded flex items-center justify-between cursor-pointer">
                <span>⏸️ 配音前挂起待确认说话人</span>
                <input type="checkbox" v-model="t.pause_before_dub" @change="saveTaskInline(t)" class="w-4 h-4 accent-amber-500" />
              </label>
            </div>
          </div>
        </div>
      </section>

      <!-- ==================== 内联视频成片预览弹窗 ==================== -->
      <div v-if="batchPreviewTask" class="fixed inset-0 z-50 bg-slate-950/70 backdrop-blur-xs flex items-center justify-center p-4" @click.self="batchPreviewTask = null">
        <div class="studio-card rounded-2xl w-full max-w-4xl overflow-hidden shadow-2xl border border-slate-200 dark:border-slate-700 flex flex-col">
          <div class="px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <div class="flex items-center gap-2.5 truncate">
              <span>🎬</span>
              <span class="font-bold text-sm truncate">{{ batchPreviewTask.title }}</span>
            </div>
            <div class="flex items-center gap-2 text-xs">
              <button
                v-if="batchPreviewTask.outputs?.dub_video_url"
                @click="batchPreviewSource = 'dub'"
                :class="batchPreviewSource === 'dub' ? 'bg-emerald-600 text-white font-bold' : 'studio-subtle'"
                class="px-3 py-1 rounded-lg"
              >🎙️ 配音成片</button>
              <button
                v-if="batchPreviewTask.outputs?.sub_video_url"
                @click="batchPreviewSource = 'sub'"
                :class="batchPreviewSource === 'sub' ? 'bg-blue-600 text-white font-bold' : 'studio-subtle'"
                class="px-3 py-1 rounded-lg"
              >📝 字幕视频</button>
              <button
                v-if="batchPreviewTask.outputs?.orig_video_url"
                @click="batchPreviewSource = 'orig'"
                :class="batchPreviewSource === 'orig' ? 'bg-blue-600 text-white font-bold' : 'studio-subtle'"
                class="px-3 py-1 rounded-lg"
              >🎞️ 原始视频</button>
              <button @click="batchPreviewTask = null" class="studio-subtle w-7 h-7 rounded-lg flex items-center justify-center">✕</button>
            </div>
          </div>

          <div class="bg-black aspect-video max-h-[65vh] w-full flex items-center justify-center">
            <video
              :key="batchPreviewVideoUrl"
              :src="batchPreviewVideoUrl"
              controls
              autoplay
              class="w-full h-full max-h-[65vh] object-contain"
            ></video>
          </div>

          <div class="px-5 py-3 flex flex-wrap items-center justify-between gap-2 text-xs studio-subtle">
            <div class="flex flex-wrap items-center gap-2">
              <a v-if="batchPreviewTask.outputs?.dub_video_url" :href="batchPreviewTask.outputs.dub_video_url" download class="px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-semibold">📥 下载配音成片 (MP4)</a>
              <a v-if="batchPreviewTask.outputs?.sub_video_url" :href="batchPreviewTask.outputs.sub_video_url" download class="px-3 py-1.5 rounded-lg bg-blue-600 text-white font-semibold">📥 下载双语字幕视频 (MP4)</a>
              <a v-if="batchPreviewTask.outputs?.bilingual_srt_url" :href="batchPreviewTask.outputs.bilingual_srt_url" download class="studio-card px-3 py-1.5 rounded-lg font-semibold">📄 下载双语字幕 (SRT)</a>
              <a v-if="batchPreviewTask.outputs?.trans_srt_url" :href="batchPreviewTask.outputs.trans_srt_url" download class="studio-card px-3 py-1.5 rounded-lg font-semibold">📄 下载译文字幕 (SRT)</a>
              <a v-if="batchPreviewTask.outputs?.zip_srt_url" :href="batchPreviewTask.outputs.zip_srt_url" download class="studio-card px-3 py-1.5 rounded-lg font-semibold">📦 打包下载全部字幕 (.zip)</a>
            </div>
            <button @click="loadBatchTaskToStudio(batchPreviewTask, 'b'); batchPreviewTask = null" class="studio-card px-3 py-1.5 rounded-lg font-semibold text-indigo-600 dark:text-indigo-400 hover:border-indigo-500">
              🔧 载入单视频工作台精修
            </button>
          </div>
        </div>
      </div>

    </div>

    <!-- ==================== 3. 独立参数设置弹窗 ==================== -->
    <div v-if="showSettingsModal" class="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-4" @click.self="showSettingsModal = false">
      <div class="studio-card rounded-2xl w-full max-w-4xl max-h-[88vh] flex flex-col shadow-2xl overflow-hidden border border-slate-200 dark:border-slate-700">
        <div class="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div class="flex items-center gap-2.5">
            <span class="text-base">⚙️</span>
            <span class="font-bold text-sm">系统参数设置 (`config.yaml`)</span>
          </div>
          <div class="flex items-center gap-2">
            <button @click="saveAllConfig" class="px-4 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 text-white hover:bg-blue-700 transition">
              💾 保存全部设置
            </button>
            <button @click="showSettingsModal = false" class="studio-subtle w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-700 dark:hover:text-white">
              ✕
            </button>
          </div>
        </div>

        <div class="flex-1 grid grid-cols-12 overflow-hidden" v-if="cfg.api">
          <div class="col-span-3 border-r border-slate-200 dark:border-slate-800 p-3 flex flex-col gap-1.5 studio-subtle">
            <button @click="settingsTab = 'llm'" :class="settingsTab === 'llm' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-2.5 rounded-lg text-xs font-semibold text-left transition flex items-center gap-2">
              <span>🤖</span><span>LLM 与全局网络</span>
            </button>
            <button @click="settingsTab = 'sub'" :class="settingsTab === 'sub' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-2.5 rounded-lg text-xs font-semibold text-left transition flex items-center gap-2">
              <span>📝</span><span>字幕与转录设置</span>
            </button>
            <button @click="settingsTab = 'dub'" :class="settingsTab === 'dub' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-2.5 rounded-lg text-xs font-semibold text-left transition flex items-center gap-2">
              <span>🔊</span><span>配音与声纹设置</span>
            </button>
            <button @click="settingsTab = 'cookies'" :class="settingsTab === 'cookies' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-2.5 rounded-lg text-xs font-semibold text-left transition flex items-center justify-between gap-2">
              <span class="flex items-center gap-2"><span>🍪</span><span>YouTube 会员 Cookies</span></span>
              <span v-if="cookiesStatus.effective_mode !== 'none'" class="w-2 h-2 rounded-full bg-emerald-400 shrink-0"></span>
            </button>
            <button @click="settingsTab = 'notify'" :class="settingsTab === 'notify' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-2.5 rounded-lg text-xs font-semibold text-left transition flex items-center justify-between gap-2">
              <span class="flex items-center gap-2"><span>🔔</span><span>消息推送 (Bark)</span></span>
              <span v-if="cfg.notifications?.bark?.enabled && cfg.notifications?.bark?.server_url" class="w-2 h-2 rounded-full bg-emerald-400 shrink-0"></span>
            </button>
            <button @click="openSettings('remote')" :class="settingsTab === 'remote' ? 'bg-blue-600 text-white shadow-xs' : 'text-slate-500 hover:bg-slate-500/10'" class="px-3 py-2.5 rounded-lg text-xs font-semibold text-left transition flex items-center justify-between gap-2">
              <span class="flex items-center gap-2"><span>📱</span><span>手机远程控制</span></span>
              <span v-if="remoteStatus.connected" class="w-2 h-2 rounded-full bg-emerald-400 shrink-0"></span>
              <span v-else-if="remoteStatus.enabled" class="w-2 h-2 rounded-full bg-amber-400 shrink-0"></span>
            </button>
          </div>

          <div class="col-span-9 p-5 overflow-y-auto max-h-[74vh] text-xs">
            <!-- LLM -->
            <div v-if="settingsTab === 'llm'" class="flex flex-col gap-4">
              <label class="studio-subtle p-3 rounded-xl flex items-center justify-between cursor-pointer">
                <div>
                  <div class="font-bold text-sm">使用 Antigravity CLI (agy)</div>
                  <div class="text-slate-400 mt-0.5">启用本地命令行大模型直连通道</div>
                </div>
                <input type="checkbox" v-model="cfg.api.use_antigravity_cli" class="w-4 h-4 accent-blue-600" />
              </label>

              <div v-if="cfg.api.use_antigravity_cli" class="studio-subtle p-3 rounded-xl flex flex-col gap-1.5 border-l-4 border-amber-500">
                <label class="font-semibold">🔑 Antigravity 登录授权码 (Token Code)</label>
                <input type="text" v-model="cfg.api.antigravity_token_code" class="studio-input px-3 py-1.5 rounded-lg font-mono" />
              </div>

              <div v-else class="flex flex-col gap-3.5">
                <div class="studio-subtle p-3.5 rounded-xl flex flex-col gap-2.5">
                  <div class="font-bold">📂 LLM 配置预设 (Saved Profiles)</div>
                  <div class="flex gap-2">
                    <select v-model="selectedProfile" class="studio-input flex-1 px-2.5 py-1.5 rounded-lg">
                      <option value="">-- 选择已保存预设 --</option>
                      <option v-for="(_, name) in llmProfiles" :key="name" :value="name">{{ name }}</option>
                    </select>
                    <button @click="handleProfile('load')" class="studio-card px-3 py-1.5 rounded-lg font-medium hover:border-blue-500">📥 加载</button>
                    <button @click="handleProfile('delete')" class="studio-card px-3 py-1.5 rounded-lg font-medium text-rose-500 hover:border-rose-500">🗑️ 删除</button>
                  </div>
                  <div class="flex gap-2 pt-2 border-t border-slate-200 dark:border-slate-700">
                    <input v-model="newProfileName" type="text" placeholder="输入新预设名称..." class="studio-input flex-1 px-2.5 py-1.5 rounded-lg" />
                    <button @click="handleProfile('save')" class="px-3.5 py-1.5 rounded-lg bg-blue-600 text-white font-semibold">💾 保存新预设</button>
                  </div>
                </div>

                <div class="grid grid-cols-2 gap-3">
                  <div class="flex flex-col gap-1">
                    <label class="font-medium text-slate-500">API_KEY</label>
                    <input type="password" v-model="cfg.api.key" class="studio-input px-3 py-1.5 rounded-lg font-mono" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="font-medium text-slate-500">BASE_URL</label>
                    <input type="text" v-model="cfg.api.base_url" class="studio-input px-3 py-1.5 rounded-lg font-mono" />
                  </div>
                </div>

                <div class="grid grid-cols-2 gap-3 items-end">
                  <div class="flex flex-col gap-1">
                    <label class="font-medium text-slate-500">MODEL</label>
                    <div class="flex gap-1.5">
                      <input type="text" v-model="cfg.api.model" class="studio-input flex-1 px-3 py-1.5 rounded-lg font-mono" />
                      <button @click="testLlmApi" class="studio-subtle px-3 py-1.5 rounded-lg hover:border-blue-500 font-semibold">📡 测试</button>
                    </div>
                  </div>
                  <label class="studio-subtle px-3 py-2 rounded-lg flex items-center justify-between cursor-pointer">
                    <span>LLM JSON 格式强制输出支持</span>
                    <input type="checkbox" v-model="cfg.api.llm_support_json" class="w-4 h-4 accent-blue-600" />
                  </label>
                </div>
              </div>

              <div class="studio-subtle p-3.5 rounded-xl grid grid-cols-2 gap-3">
                <div class="flex flex-col gap-1">
                  <label class="font-medium text-slate-500">🌐 全局网络代理 (Proxy)</label>
                  <input type="text" v-model="cfg.proxy" placeholder="http://127.0.0.1:7897" class="studio-input px-3 py-1.5 rounded-lg font-mono" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="font-medium text-slate-500">🗣️ 界面语言</label>
                  <select v-model="cfg.display_language" class="studio-input px-3 py-1.5 rounded-lg">
                    <option value="zh-CN">简体中文</option>
                    <option value="en">English</option>
                    <option value="zh-HK">繁體中文</option>
                    <option value="ja">日本語</option>
                  </select>
                </div>
              </div>
            </div>

            <!-- SUBTITLE -->
            <div v-if="settingsTab === 'sub'" class="flex flex-col gap-3.5">
              <div class="grid grid-cols-3 gap-3">
                <div class="flex flex-col gap-1">
                  <label class="font-medium text-slate-500">识别原语言</label>
                  <input type="text" v-model="cfg.whisper.language" class="studio-input px-2.5 py-1.5 rounded-lg" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="font-medium text-slate-500">翻译目标语言</label>
                  <input type="text" v-model="cfg.target_language" class="studio-input px-2.5 py-1.5 rounded-lg" />
                </div>
                <div class="flex flex-col gap-1">
                  <label class="font-medium text-slate-500">WhisperX 运行模式</label>
                  <select v-model="cfg.whisper.runtime" class="studio-input px-2.5 py-1.5 rounded-lg">
                    <option value="mlx">🍎 mlx (Apple Metal 加速)</option>
                    <option value="local">💻 local (本地 GPU/CPU)</option>
                    <option value="cloud">☁️ cloud (302.ai)</option>
                    <option value="elevenlabs">🎙️ elevenlabs</option>
                  </select>
                </div>
              </div>

              <div class="grid grid-cols-4 gap-2">
                <label class="studio-subtle p-2.5 rounded-lg flex items-center justify-between cursor-pointer">
                  <span>人声分离 (Demucs)</span>
                  <input type="checkbox" v-model="cfg.demucs" class="w-4 h-4 accent-blue-600" />
                </label>
                <label class="studio-subtle p-2.5 rounded-lg flex items-center justify-between cursor-pointer">
                  <span>FFmpeg GPU 加速</span>
                  <input type="checkbox" v-model="cfg.ffmpeg_gpu" class="w-4 h-4 accent-blue-600" />
                </label>
                <label class="studio-subtle p-2.5 rounded-lg flex items-center justify-between cursor-pointer">
                  <span>烧录字幕到视频</span>
                  <input type="checkbox" v-model="cfg.burn_subtitles" class="w-4 h-4 accent-blue-600" />
                </label>
                <label class="studio-subtle p-2.5 rounded-lg flex items-center justify-between cursor-pointer">
                  <span>完成后自动烧录</span>
                  <input type="checkbox" v-model="cfg.auto_burn_subtitles" class="w-4 h-4 accent-blue-600" />
                </label>
              </div>

              <div class="flex flex-col gap-1">
                <label class="font-semibold">📚 领域词汇表 (`domain_vocab` · 支持 `错误词 -> 正确词`)</label>
                <textarea v-model="customTermsText" rows="4" class="studio-input p-2.5 rounded-lg font-mono text-xs"></textarea>
              </div>

              <div class="grid grid-cols-2 gap-3">
                <div class="studio-subtle p-3 rounded-xl flex flex-col gap-2">
                  <label class="flex items-center justify-between cursor-pointer">
                    <span class="font-semibold">⚡ 效率模式 (大批量并发提交 LLM)</span>
                    <input type="checkbox" v-model="cfg.efficiency_mode" class="w-4 h-4 accent-blue-600" />
                  </label>
                  <div class="grid grid-cols-2 gap-2">
                    <div>
                      <span class="text-slate-400 block mb-0.5">批量分割句子数</span>
                      <input type="number" v-model.number="cfg.batch_split_size" class="studio-input w-full px-2 py-1 rounded" />
                    </div>
                    <div>
                      <span class="text-slate-400 block mb-0.5">批量翻译字幕数</span>
                      <input type="number" v-model.number="cfg.batch_translate_size" class="studio-input w-full px-2 py-1 rounded" />
                    </div>
                  </div>
                </div>

                <div class="studio-subtle p-3 rounded-xl flex flex-col justify-between gap-2" v-if="cfg.youtube">
                  <div class="flex items-center justify-between">
                    <span class="font-semibold">🍪 YouTube 会员 Cookies</span>
                    <span class="text-[11px] font-semibold" :class="cookiesStatus.effective_mode !== 'none' ? 'text-emerald-500' : 'text-slate-400'">
                      {{ cookiesStatus.effective_mode === 'file' ? '✅ 本地文件生效中' : (cookiesStatus.effective_mode === 'browser' ? `🌐 ${cookiesStatus.cookies_from_browser}` : '未配置') }}
                    </span>
                  </div>
                  <button @click="settingsTab = 'cookies'" class="w-full py-1.5 px-3 rounded-lg bg-blue-600/15 text-blue-600 dark:text-blue-400 hover:bg-blue-600 hover:text-white font-semibold transition text-center">
                    👉 打开完整 Cookies 管理（上传 / 粘贴 / 浏览器提取）
                  </button>
                </div>
              </div>
            </div>

            <!-- COOKIES -->
            <div v-if="settingsTab === 'cookies'" class="flex flex-col gap-4">
              <div
                class="p-3.5 rounded-xl border flex flex-col gap-1.5"
                :class="cookiesStatus.effective_mode === 'file'
                  ? (cookiesStatus.has_auth_cookie ? 'border-emerald-500/40 bg-emerald-500/10' : 'border-amber-500/40 bg-amber-500/10')
                  : (cookiesStatus.effective_mode === 'browser' ? 'border-blue-500/40 bg-blue-500/10' : 'studio-subtle')"
              >
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div class="font-bold text-sm flex items-center gap-2">
                    <template v-if="cookiesStatus.effective_mode === 'file'">
                      <span class="text-emerald-600 dark:text-emerald-400">
                        {{ cookiesStatus.has_auth_cookie ? '✅ 当前生效：本地持久化 Cookie 文件（已检出登录态）' : '⚠️ 当前生效：本地 Cookie 文件（未检出 YouTube 登录态字段）' }}
                      </span>
                    </template>
                    <template v-else-if="cookiesStatus.effective_mode === 'browser'">
                      <span class="text-blue-600 dark:text-blue-400">🌐 当前生效：自动从 {{ cookiesStatus.cookies_from_browser }} 浏览器读取</span>
                    </template>
                    <template v-else>
                      <span class="text-slate-500">⚪ 当前未配置会员 Cookie（仅限普通公开流下载）</span>
                    </template>
                  </div>
                  <span v-if="cookiesStatus.updated_at" class="text-[11px] font-mono text-slate-400">
                    更新于 {{ cookiesStatus.updated_at }}
                  </span>
                </div>
                <div class="text-xs text-slate-500 dark:text-slate-300 leading-relaxed">
                  <template v-if="cookiesStatus.effective_mode === 'file'">
                    共载入 <b>{{ cookiesStatus.cookie_count }}</b> 条记录（其中 YouTube/Google 域名 <b>{{ cookiesStatus.yt_cookie_count }}</b> 条）。该文件保存在 <code>output/youtube_cookies.txt</code>，清空或归档工作区均不会删除，<b>后续通过 MCP 工具或批量队列调用时将自动携带此会员凭证解锁 1080p Premium 高码率、4K 与会员专属视频</b>。
                  </template>
                  <template v-else-if="cookiesStatus.effective_mode === 'browser'">
                    下载时将实时读取本机 <b>{{ cookiesStatus.cookies_from_browser }}</b> 浏览器的 Cookie。提示：macOS 后台执行 MCP 调用时读取 Chrome/Edge/Safari 可能触发「钥匙串访问」弹窗阻塞；若需全自动无人值守调用，强烈建议使用下方「方式一」导入或粘贴一次 Cookie 文件。
                  </template>
                  <template v-else>
                    配置 YouTube 登录态 Cookie 后，可解锁 YouTube Premium 高码率（1080p Enhanced Bitrate / 4K）、频道会员视频与年龄受限视频，并有效规避人机验证风控。一次保存后 WebUI 与 MCP 自动共用。
                  </template>
                </div>
              </div>

              <div class="studio-subtle p-4 rounded-xl flex flex-col gap-3 border border-blue-500/20">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div class="font-bold text-sm flex items-center gap-2">
                      <span>📤 方式一：导入或粘贴持久化 Cookie 文件</span>
                      <span class="px-2 py-0.5 rounded bg-blue-600 text-white text-[10px] font-bold">MCP 无人值守推荐</span>
                    </div>
                    <div class="text-slate-400 mt-0.5">
                      自动兼容 3 种格式：① <b>Get cookies.txt LOCALLY</b> 导出的 <code>.txt</code>；② <b>Cookie-Editor</b> 导出的 <code>JSON</code>；③ 无需插件，按 F12 在 Network 复制 <code>youtube.com</code> 请求头中的 <code>Cookie: ...</code> 字符串
                    </div>
                  </div>
                  <div class="flex items-center gap-2 shrink-0">
                    <label class="px-3.5 py-2 rounded-lg bg-blue-600 text-white font-semibold cursor-pointer hover:bg-blue-700 transition">
                      <input type="file" class="hidden" accept=".txt,.json" @change="uploadCookiesFile" />
                      📂 选择 cookies.txt / JSON 上传
                    </label>
                    <button
                      v-if="cookiesStatus.file_exists"
                      @click="clearCookiesFile"
                      class="px-3 py-2 rounded-lg bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/25 font-semibold hover:bg-rose-500 hover:text-white transition"
                    >
                      🗑️ 清除本地文件
                    </button>
                  </div>
                </div>

                <div class="flex flex-col gap-2 pt-2 border-t border-slate-200 dark:border-slate-700/80">
                  <textarea
                    v-model="cookiesPasteText"
                    rows="5"
                    placeholder="在此直接粘贴 Netscape 格式 cookies.txt 内容、Cookie-Editor JSON 数组，或浏览器 F12 复制的 Cookie: SID=...; SAPISID=... 字符串..."
                    class="studio-input w-full p-2.5 rounded-lg font-mono text-xs leading-relaxed"
                  ></textarea>
                  <div class="flex items-center justify-between gap-2">
                    <span class="text-slate-400 text-[11px]">🔒 凭证仅保存在您本机 <code>output/youtube_cookies.txt</code> (权限 600)，绝不外传且已在文件树中隐藏。</span>
                    <button
                      @click="savePastedCookies"
                      :disabled="cookiesSaving || !cookiesPasteText.trim()"
                      class="px-4 py-1.5 rounded-lg bg-emerald-600 text-white font-semibold hover:bg-emerald-700 disabled:opacity-50 transition shrink-0"
                    >
                      {{ cookiesSaving ? '⏳ 正在校验保存...' : '💾 解析并保存 Cookie' }}
                    </button>
                  </div>
                </div>
              </div>

              <div class="studio-subtle p-4 rounded-xl flex flex-col gap-2.5" v-if="cfg.youtube">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div class="font-bold text-sm">🌐 方式二：从本地浏览器实时提取 (`cookies_from_browser`)</div>
                    <div class="text-slate-400 mt-0.5">
                      当上方本地 <code>youtube_cookies.txt</code> 文件存在时将优先使用本地文件（避免覆盖或弹窗）；清除本地文件后自动启用此处所选浏览器。
                    </div>
                  </div>
                  <div class="flex items-center gap-2">
                    <select v-model="cfg.youtube.cookies_from_browser" class="studio-input px-3 py-1.5 rounded-lg font-semibold">
                      <option value="">不自动提取</option>
                      <option value="chrome">Chrome</option>
                      <option value="edge">Edge</option>
                      <option value="safari">Safari</option>
                      <option value="firefox">Firefox</option>
                      <option value="brave">Brave</option>
                      <option value="arc">Arc</option>
                    </select>
                    <button
                      @click="saveBrowserCookieChoice"
                      class="px-3.5 py-1.5 rounded-lg studio-card font-semibold hover:border-blue-500 transition"
                    >
                      💾 保存浏览器选项
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <!-- NOTIFICATIONS (BARK) -->
            <div v-if="settingsTab === 'notify' && cfg.notifications?.bark" class="flex flex-col gap-4">
              <label class="studio-subtle p-3.5 rounded-xl flex items-center justify-between cursor-pointer border border-blue-500/20">
                <div>
                  <div class="font-bold text-sm flex items-center gap-2">
                    <span>🔔 启用 iPhone Bark 消息推送</span>
                    <span
                      class="px-2 py-0.5 rounded text-[10px] font-bold"
                      :class="cfg.notifications.bark.enabled && cfg.notifications.bark.server_url ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400' : 'bg-slate-500/15 text-slate-500'"
                    >
                      {{ cfg.notifications.bark.enabled && cfg.notifications.bark.server_url ? '已就绪' : '未启用' }}
                    </span>
                  </div>
                  <div class="text-slate-400 mt-0.5">下载、字幕、配音、一键处理与批量队列在完成、异常或待确认时异步推送（手动停止不推送）</div>
                </div>
                <input type="checkbox" v-model="cfg.notifications.bark.enabled" class="w-4 h-4 accent-blue-600" />
              </label>

              <div class="studio-subtle p-4 rounded-xl flex flex-col gap-2.5">
                <div class="flex items-center justify-between gap-2">
                  <label class="font-bold text-xs">Bark 服务器地址 (`server_url`) 与设备 Key (`device_key`)</label>
                  <button
                    @click="barkShowUrl = !barkShowUrl"
                    type="button"
                    class="text-[11px] text-blue-500 hover:underline font-medium"
                  >
                    {{ barkShowUrl ? '🙈 隐藏敏感字段' : '👁️ 显示敏感字段' }}
                  </button>
                </div>
                <div class="flex flex-col gap-2">
                  <input
                    v-model="cfg.notifications.bark.server_url"
                    :type="barkShowUrl ? 'text' : 'password'"
                    placeholder="自建服务器根地址（如 https://xxx.workers.dev/前缀），或直接填写完整推送链接"
                    class="studio-input w-full px-3 py-2 rounded-lg font-mono text-xs"
                  />
                  <div class="flex gap-2">
                    <input
                      v-model="cfg.notifications.bark.device_key"
                      :type="barkShowUrl ? 'text' : 'password'"
                      placeholder="iPhone 设备 Key（自建服务器必填，自动走 POST /push；留空则直接 POST 上方地址）"
                      class="studio-input flex-1 px-3 py-2 rounded-lg font-mono text-xs"
                    />
                    <button
                      @click="sendBarkTest"
                      :disabled="barkTesting || !cfg.notifications.bark.server_url?.trim()"
                      class="px-3.5 py-2 rounded-lg bg-emerald-600 text-white font-semibold hover:bg-emerald-700 disabled:opacity-50 transition shrink-0"
                    >
                      {{ barkTesting ? '⏳ 发送中...' : '📲 发送测试推送' }}
                    </button>
                  </div>
                </div>
                <div class="text-[11px] text-slate-400">
                  自建/反代 Bark 服务器请填根地址 + 设备 Key（走 <code>POST /push</code>）；优先走全局代理并在代理失败时自动回退直连；MCP 审计日志会自动脱敏地址与设备 Key。参考参数文档：
                  <a href="https://bark.day.app/#/params" target="_blank" rel="noreferrer" class="text-blue-500 hover:underline">bark.day.app/#/params</a>
                </div>
              </div>

              <div class="studio-subtle p-4 rounded-xl flex flex-col gap-2.5">
                <div class="font-bold text-xs">🎯 触发事件与通知分级</div>
                <div class="flex flex-col gap-2.5">
                  <div class="grid grid-cols-12 items-center gap-2">
                    <label class="col-span-4 flex items-center gap-2 cursor-pointer font-medium">
                      <input type="checkbox" v-model="cfg.notifications.bark.notify_on_complete" class="w-4 h-4 accent-blue-600" />
                      <span>✅ 任务完成 / 队列汇总</span>
                    </label>
                    <select v-model="cfg.notifications.bark.complete_level" class="col-span-4 studio-input px-2.5 py-1.5 rounded-lg">
                      <option v-for="lv in barkLevelOptions" :key="lv.value" :value="lv.value">{{ lv.label }}</option>
                    </select>
                    <select v-model="cfg.notifications.bark.complete_sound" class="col-span-4 studio-input px-2.5 py-1.5 rounded-lg">
                      <option v-for="snd in barkSoundOptions" :key="snd.value" :value="snd.value">{{ snd.label }}</option>
                    </select>
                  </div>
                  <div class="grid grid-cols-12 items-center gap-2">
                    <label class="col-span-4 flex items-center gap-2 cursor-pointer font-medium">
                      <input type="checkbox" v-model="cfg.notifications.bark.notify_on_waiting_confirm" class="w-4 h-4 accent-blue-600" />
                      <span>⏸️ 等待确认说话人</span>
                    </label>
                    <select v-model="cfg.notifications.bark.waiting_level" class="col-span-4 studio-input px-2.5 py-1.5 rounded-lg">
                      <option v-for="lv in barkLevelOptions" :key="lv.value" :value="lv.value">{{ lv.label }}</option>
                    </select>
                    <select v-model="cfg.notifications.bark.waiting_sound" class="col-span-4 studio-input px-2.5 py-1.5 rounded-lg">
                      <option v-for="snd in barkSoundOptions" :key="snd.value" :value="snd.value">{{ snd.label }}</option>
                    </select>
                  </div>
                  <div class="grid grid-cols-12 items-center gap-2">
                    <label class="col-span-4 flex items-center gap-2 cursor-pointer font-medium">
                      <input type="checkbox" v-model="cfg.notifications.bark.notify_on_error" class="w-4 h-4 accent-blue-600" />
                      <span>❌ 任务异常中断</span>
                    </label>
                    <select v-model="cfg.notifications.bark.error_level" class="col-span-4 studio-input px-2.5 py-1.5 rounded-lg">
                      <option v-for="lv in barkLevelOptions" :key="lv.value" :value="lv.value">{{ lv.label }}</option>
                    </select>
                    <select v-model="cfg.notifications.bark.error_sound" class="col-span-4 studio-input px-2.5 py-1.5 rounded-lg">
                      <option v-for="snd in barkSoundOptions" :key="snd.value" :value="snd.value">{{ snd.label }}</option>
                    </select>
                  </div>
                </div>
              </div>

              <div class="studio-subtle p-4 rounded-xl flex flex-col gap-3">
                <div class="font-bold text-xs">🧩 高级参数</div>
                <div class="grid grid-cols-2 gap-3">
                  <div class="flex flex-col gap-1">
                    <label class="font-medium text-slate-500">消息分组 (`group`)</label>
                    <input v-model="cfg.notifications.bark.group" type="text" placeholder="VideoLingo" class="studio-input px-3 py-1.5 rounded-lg" />
                  </div>
                  <label class="studio-card px-3 py-2 rounded-lg flex items-center justify-between cursor-pointer self-end">
                    <span class="font-medium">保存到 Bark 历史 (`isArchive=1`)</span>
                    <input type="checkbox" v-model="cfg.notifications.bark.is_archive" class="w-4 h-4 accent-blue-600" />
                  </label>
                  <div class="flex flex-col gap-1">
                    <label class="font-medium text-slate-500">自定义图标 URL (`icon`，可选)</label>
                    <input v-model="cfg.notifications.bark.icon" type="text" placeholder="留空使用默认 Bark 图标" class="studio-input px-3 py-1.5 rounded-lg font-mono text-xs" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="font-medium text-slate-500">点击跳转 URL (`url`，可选)</label>
                    <input v-model="cfg.notifications.bark.url" type="text" placeholder="留空则在 Bark 内查看正文" class="studio-input px-3 py-1.5 rounded-lg font-mono text-xs" />
                  </div>
                </div>
              </div>
            </div>

            <!-- REMOTE RELAY (IPHONE) -->
            <div v-if="settingsTab === 'remote' && cfg.remote_relay" class="flex flex-col gap-4">
              <div class="studio-subtle p-3.5 rounded-xl flex items-center justify-between gap-3 border border-blue-500/20">
                <div class="flex-1 min-w-0">
                  <div class="font-bold text-sm flex items-center gap-2 flex-wrap">
                    <span>📱 启用 iPhone 远程控制 (Cloudflare Relay)</span>
                    <span
                      class="px-2 py-0.5 rounded text-[10px] font-bold"
                      :class="remoteStatus.connected ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400' : (cfg.remote_relay.enabled ? 'bg-amber-500/15 text-amber-600 dark:text-amber-400' : 'bg-slate-500/15 text-slate-500')"
                    >
                      {{ remoteStatus.connected ? '已连接 Worker' : (cfg.remote_relay.enabled ? '未连接 / 重连中' : '未启用') }}
                    </span>
                    <a href="/remote-pair" target="_blank" class="text-[11px] text-blue-500 hover:underline font-medium">独立配对页 ↗</a>
                  </div>
                  <div class="text-slate-400 mt-0.5">通过 Cloudflare Worker 中继穿透 NAT，在 iPhone 客户端远程操控下载、字幕与配音流程</div>
                  <div v-if="remoteStatus.last_error" class="text-rose-500 mt-1 font-medium break-all">{{ remoteStatus.last_error }}</div>
                </div>
                <input type="checkbox" v-model="cfg.remote_relay.enabled" class="w-4 h-4 accent-blue-600 shrink-0" />
              </div>

              <div class="studio-subtle p-4 rounded-xl flex flex-col gap-3">
                <div class="flex flex-col gap-1">
                  <label class="font-bold text-xs">Cloudflare Worker URL</label>
                  <input
                    v-model="cfg.remote_relay.worker_url"
                    type="text"
                    placeholder="https://videolingo-remote-relay.xxx.workers.dev"
                    class="studio-input px-3 py-1.5 rounded-lg font-mono text-xs"
                  />
                </div>
                <div class="flex flex-col gap-1">
                  <div class="flex items-center justify-between gap-2">
                    <label class="font-bold text-xs">访问令牌 Access Token</label>
                    <button @click="remoteShowToken = !remoteShowToken" type="button" class="text-[11px] text-blue-500 hover:underline font-medium">
                      {{ remoteShowToken ? '🙈 隐藏' : '👁️ 显示' }}
                    </button>
                  </div>
                  <input
                    v-model="remoteTokenInput"
                    :type="remoteShowToken ? 'text' : 'password'"
                    :placeholder="remoteStatus.has_token ? '已配置令牌（留空保存将保留现有令牌）' : '输入访问令牌'"
                    class="studio-input px-3 py-1.5 rounded-lg font-mono text-xs"
                  />
                </div>
                <div class="grid grid-cols-2 gap-3 items-end">
                  <div class="flex flex-col gap-1">
                    <label class="font-medium text-slate-500">房间 ID (`room_id`)</label>
                    <input v-model="cfg.remote_relay.room_id" type="text" placeholder="default" class="studio-input px-3 py-1.5 rounded-lg font-mono text-xs" />
                  </div>
                  <label class="studio-card px-3 py-2 rounded-lg flex items-center justify-between gap-2 cursor-pointer">
                    <span class="font-medium">Bark 通知自动附带 App 直达链接</span>
                    <input type="checkbox" v-model="cfg.remote_relay.auto_deep_link_bark" class="w-4 h-4 accent-blue-600 shrink-0" />
                  </label>
                </div>
              </div>

              <div class="flex flex-wrap items-center gap-2">
                <button
                  @click="loadRemotePairing"
                  :disabled="remoteSaving || remoteRotating"
                  type="button"
                  class="px-3.5 py-2 rounded-lg text-xs font-semibold bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 transition"
                >
                  📷 生成配对二维码
                </button>
                <button
                  @click="copyRemotePairingUri"
                  :disabled="remoteSaving || remoteRotating"
                  type="button"
                  class="studio-subtle px-3.5 py-2 rounded-lg text-xs font-semibold hover:border-blue-500 disabled:opacity-50 transition"
                >
                  📋 复制配对链接
                </button>
                <button
                  @click="saveRemoteRelayConfig(false)"
                  :disabled="remoteSaving || remoteRotating"
                  type="button"
                  class="studio-subtle px-3.5 py-2 rounded-lg text-xs font-semibold hover:border-blue-500 disabled:opacity-50 transition"
                >
                  {{ remoteSaving ? '⏳ 保存中...' : '💾 保存并重连' }}
                </button>
                <button
                  @click="saveRemoteRelayConfig(true)"
                  :disabled="remoteSaving || remoteRotating"
                  type="button"
                  class="px-3.5 py-2 rounded-lg text-xs font-semibold bg-amber-600 text-white hover:bg-amber-700 disabled:opacity-50 transition"
                >
                  {{ remoteRotating ? '⏳ 同步中...' : '🔄 轮换令牌并同步 Cloudflare' }}
                </button>
              </div>

              <div v-if="remotePairing.visible" class="studio-subtle p-4 rounded-xl flex flex-col gap-3">
                <div class="flex items-start gap-4 flex-wrap">
                  <div
                    v-if="remotePairing.qr_svg"
                    v-html="remotePairing.qr_svg"
                    class="w-60 h-60 p-3 bg-white rounded-xl border border-slate-200 shrink-0 [&_svg]:w-full [&_svg]:h-full [&_svg]:block"
                  ></div>
                  <div class="flex-1 min-w-[220px] flex flex-col gap-2">
                    <div class="font-bold text-xs">iPhone 扫码或粘贴配对</div>
                    <div class="text-slate-400">使用 `VideoLingo Remote` App 的「连接设置 → 扫描配对二维码」，或点击上方「复制配对链接」后在手机端粘贴导入。</div>
                    <div class="flex items-center gap-2 pt-1">
                      <button @click="remotePairing.showUri = !remotePairing.showUri" type="button" class="text-[11px] text-blue-500 hover:underline font-medium">
                        {{ remotePairing.showUri ? '🙈 隐藏配对链接' : '👁️ 显示配对链接' }}
                      </button>
                      <button @click="copyRemotePairingUri" type="button" class="text-[11px] text-blue-500 hover:underline font-medium">
                        📋 复制链接
                      </button>
                    </div>
                    <pre v-if="remotePairing.showUri" class="studio-input p-2.5 rounded-lg font-mono text-[11px] break-all whitespace-pre-wrap select-all">{{ remotePairing.uri }}</pre>
                  </div>
                </div>
              </div>
            </div>

            <!-- DUBBING -->
            <div v-if="settingsTab === 'dub'" class="flex flex-col gap-3.5">
              <div class="grid grid-cols-2 gap-3">
                <div class="flex flex-col gap-1">
                  <label class="font-medium text-slate-500">TTS 语音合成引擎</label>
                  <select v-model="cfg.tts_method" class="studio-input px-3 py-1.5 rounded-lg font-semibold">
                    <option value="doubao_tts">🌋 火山引擎豆包 TTS 2.0</option>
                    <option value="elevenlabs_tts">🌐 ElevenLabs 中文配音</option>
                    <option value="edge_tts">🎙️ 微软 Edge TTS</option>
                    <option value="sf_cosyvoice2">🧬 SiliconFlow CosyVoice2</option>
                    <option value="gpt_sovits">🎭 GPT-SoVITS</option>
                  </select>
                </div>
                <div class="studio-subtle px-3 py-2 rounded-lg flex flex-col justify-center gap-1">
                  <div class="flex justify-between">
                    <span class="font-medium">TTS 批量并发线程数</span>
                    <span class="font-bold text-blue-600">{{ cfg.tts_max_workers }} 线程</span>
                  </div>
                  <input type="range" min="1" max="10" v-model.number="cfg.tts_max_workers" class="w-full accent-blue-600" />
                </div>
              </div>

              <div class="grid grid-cols-2 gap-3">
                <label class="studio-subtle p-2.5 rounded-xl flex items-center justify-between cursor-pointer">
                  <span>跳过提取原视频参考音频</span>
                  <input type="checkbox" v-model="cfg.skip_refer" class="w-4 h-4 accent-blue-600" />
                </label>
                <label class="p-2.5 rounded-xl flex items-center justify-between cursor-pointer bg-blue-500/10 border border-blue-500/30">
                  <div>
                    <span class="font-bold text-blue-600 dark:text-blue-400">⏸️ 配音前暂停确认说话人</span>
                    <span class="block text-slate-400 text-xs">第 1 步识别完自动暂停供试听与改音色</span>
                  </div>
                  <input type="checkbox" v-model="cfg.pause_before_dub" class="w-4 h-4 accent-blue-600" />
                </label>
              </div>

              <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div class="studio-subtle p-3 rounded-xl flex flex-col gap-2" v-if="cfg.pyannote">
                  <div class="flex items-center justify-between">
                    <span class="font-bold">🎙️ Pyannote 说话人声纹分离</span>
                    <span class="text-emerald-500 font-semibold">{{ cfg.pyannote.hf_token ? '✅ 已配置' : '未配置' }}</span>
                  </div>
                  <input type="password" v-model="cfg.pyannote.hf_token" placeholder="HuggingFace Token" class="studio-input px-2.5 py-1.5 rounded font-mono" />
                  <input type="text" v-model="cfg.pyannote.hf_endpoint" placeholder="HF 镜像站 (如 https://hf-mirror.com)" class="studio-input px-2.5 py-1.5 rounded font-mono" />
                  <div class="grid grid-cols-2 gap-2">
                    <div>
                      <span class="text-slate-400 block mb-0.5">最少说话人数</span>
                      <input type="number" v-model.number="cfg.pyannote.min_speakers" class="studio-input w-full px-2 py-1 rounded" />
                    </div>
                    <div>
                      <span class="text-slate-400 block mb-0.5">最多说话人数</span>
                      <input type="number" v-model.number="cfg.pyannote.max_speakers" class="studio-input w-full px-2 py-1 rounded" />
                    </div>
                  </div>
                </div>

                <!-- 1. 火山豆包 TTS 配置 -->
                <div class="studio-subtle p-3 rounded-xl flex flex-col gap-2" v-if="cfg.tts_method === 'doubao_tts' && cfg.doubao_tts">
                  <div class="font-bold">🌋 豆包 TTS 默认男女主音色配置</div>
                  <div class="grid grid-cols-2 gap-2">
                    <input type="text" v-model="cfg.doubao_tts.appid" placeholder="AppID" class="studio-input px-2.5 py-1 rounded font-mono" />
                    <input type="password" v-model="cfg.doubao_tts.access_token" placeholder="Access Token" class="studio-input px-2.5 py-1 rounded font-mono" />
                  </div>
                  <div class="flex flex-col gap-1">
                    <div class="flex items-center justify-between">
                      <label class="text-slate-500 font-medium">👨 默认男声音色</label>
                      <button type="button" @click="previewTtsVoice('doubao_tts', cfg.doubao_tts.male_voice)" class="text-blue-500 hover:underline text-xs font-semibold">
                        {{ previewingVoiceId === cfg.doubao_tts.male_voice ? '⏳ 合成中...' : '🔊 试听' }}
                      </button>
                    </div>
                    <select v-model="cfg.doubao_tts.male_voice" class="studio-input px-2 py-1.5 rounded-md">
                      <option v-for="(vid, vlabel) in voiceCatalogs.doubao_male" :key="vid" :value="vid">{{ vlabel }}</option>
                    </select>
                  </div>
                  <div class="flex flex-col gap-1">
                    <div class="flex items-center justify-between">
                      <label class="text-slate-500 font-medium">👩 默认女声音色</label>
                      <button type="button" @click="previewTtsVoice('doubao_tts', cfg.doubao_tts.female_voice)" class="text-blue-500 hover:underline text-xs font-semibold">
                        {{ previewingVoiceId === cfg.doubao_tts.female_voice ? '⏳ 合成中...' : '🔊 试听' }}
                      </button>
                    </div>
                    <select v-model="cfg.doubao_tts.female_voice" class="studio-input px-2 py-1.5 rounded-md">
                      <option v-for="(vid, vlabel) in voiceCatalogs.doubao_female" :key="vid" :value="vid">{{ vlabel }}</option>
                    </select>
                  </div>
                  <div class="flex flex-col gap-1">
                    <label class="text-slate-500 font-medium">🎙️ 全局语气稳态指令 (context_texts)</label>
                    <input type="text" v-model="cfg.doubao_tts.style_prompt" placeholder="请用自然平稳、吐字清晰、语速均匀连贯的科普解说语气播讲，保持声线与情绪稳定克制。" class="studio-input px-2.5 py-1.5 rounded-md text-xs" />
                  </div>
                </div>

                <!-- 2. ElevenLabs 中文配音配置 -->
                <div class="studio-subtle p-3 rounded-xl flex flex-col gap-2 border border-indigo-500/30" v-else-if="cfg.tts_method === 'elevenlabs_tts' && cfg.elevenlabs_tts">
                  <div class="flex items-center justify-between gap-2">
                    <span class="font-bold">🌐 ElevenLabs 中文配音配置</span>
                    <div class="flex items-center gap-1.5">
                      <button
                        type="button"
                        @click="syncElevenLabsMyVoices"
                        :disabled="elSyncingVoices"
                        class="px-2 py-0.5 rounded bg-blue-600/15 text-blue-600 dark:text-blue-400 hover:bg-blue-600/25 font-semibold text-xs transition"
                      >
                        {{ elSyncingVoices ? '⏳ 同步中...' : '🔄 拉取我的音色' }}
                      </button>
                      <button
                        type="button"
                        @click="toggleSharedVoiceBrowser"
                        class="px-2 py-0.5 rounded bg-emerald-600/15 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-600/25 font-semibold text-xs transition"
                      >
                        🇨🇳 {{ showElSharedBrowser ? '收起共享库' : '中文共享音色库' }}
                      </button>
                    </div>
                  </div>

                  <input
                    type="password"
                    v-model="cfg.elevenlabs_tts.api_key"
                    placeholder="ElevenLabs 配音独立 API Key (xi-api-key)"
                    class="studio-input px-2.5 py-1.5 rounded font-mono"
                  />

                  <div class="flex flex-col gap-1">
                    <label class="text-slate-500 font-medium">🤖 合成模型</label>
                    <select v-model="cfg.elevenlabs_tts.model_id" class="studio-input px-2 py-1.5 rounded-md">
                      <option v-for="(mlabel, mid) in voiceCatalogs.elevenlabs_models" :key="mid" :value="mid">{{ mlabel }}</option>
                    </select>
                    <div v-if="['eleven_multilingual_v2', 'eleven_turbo_v2_5', 'eleven_flash_v2_5'].includes(cfg.elevenlabs_tts.model_id)" class="text-[11px] text-amber-500">
                      ⚠️ 旧版 v2/v2.5 中文音素易产生英语口音与多音字误读，建议切换为 Eleven v4 或 v4 Turbo。
                    </div>
                  </div>

                  <div class="flex flex-col gap-1">
                    <div class="flex items-center justify-between">
                      <label class="text-slate-500 font-medium">👨 默认男声 (下拉或直接粘贴 Voice ID)</label>
                      <button type="button" @click="previewTtsVoice('elevenlabs_tts', cfg.elevenlabs_tts.male_voice)" class="text-blue-500 hover:underline text-xs font-semibold">
                        {{ previewingVoiceId === cfg.elevenlabs_tts.male_voice ? '⏳ 合成中...' : '🔊 试听男声' }}
                      </button>
                    </div>
                    <div class="grid grid-cols-5 gap-1.5">
                      <select v-model="cfg.elevenlabs_tts.male_voice" class="col-span-3 studio-input px-2 py-1.5 rounded-md">
                        <option v-for="(vid, vlabel) in voiceCatalogs.elevenlabs_male" :key="vid" :value="vid">{{ vlabel }}</option>
                      </select>
                      <input type="text" v-model="cfg.elevenlabs_tts.male_voice" placeholder="自定义男声 Voice ID" class="col-span-2 studio-input px-2 py-1.5 rounded-md font-mono text-[11px]" />
                    </div>
                  </div>

                  <div class="flex flex-col gap-1">
                    <div class="flex items-center justify-between">
                      <label class="text-slate-500 font-medium">👩 默认女声 (下拉或直接粘贴 Voice ID)</label>
                      <button type="button" @click="previewTtsVoice('elevenlabs_tts', cfg.elevenlabs_tts.female_voice)" class="text-blue-500 hover:underline text-xs font-semibold">
                        {{ previewingVoiceId === cfg.elevenlabs_tts.female_voice ? '⏳ 合成中...' : '🔊 试听女声' }}
                      </button>
                    </div>
                    <div class="grid grid-cols-5 gap-1.5">
                      <select v-model="cfg.elevenlabs_tts.female_voice" class="col-span-3 studio-input px-2 py-1.5 rounded-md">
                        <option v-for="(vid, vlabel) in voiceCatalogs.elevenlabs_female" :key="vid" :value="vid">{{ vlabel }}</option>
                      </select>
                      <input type="text" v-model="cfg.elevenlabs_tts.female_voice" placeholder="自定义女声 Voice ID" class="col-span-2 studio-input px-2 py-1.5 rounded-md font-mono text-[11px]" />
                    </div>
                  </div>

                  <!-- 紧凑可折叠高级参数 -->
                  <div class="border-t border-slate-200 dark:border-slate-700/60 pt-1.5 mt-0.5">
                    <button
                      type="button"
                      @click="showElAdvParams = !showElAdvParams"
                      class="w-full flex items-center justify-between text-slate-500 hover:text-slate-700 dark:hover:text-slate-300 font-medium text-xs"
                    >
                      <span>⚙️ 高级语音参数 (Stability / Similarity / Style)</span>
                      <span>{{ showElAdvParams ? '▲ 收起' : '▼ 展开' }}</span>
                    </button>
                    <div v-if="showElAdvParams" class="mt-2 flex flex-col gap-2 text-xs">
                      <div v-if="cfg.elevenlabs_tts.model_id === 'eleven_v3'" class="text-[11px] text-amber-500">
                        ℹ️ Eleven v3 模型自动将稳定性吸附为 0.0 / 0.5 / 1.0 三档；原速固定 1.0 交由后置双向弹性对齐。
                      </div>
                      <div class="grid grid-cols-3 gap-2">
                        <div>
                          <div class="flex justify-between mb-0.5">
                            <span class="text-slate-400">稳定性</span>
                            <span class="font-mono font-bold">{{ Number(cfg.elevenlabs_tts.stability ?? 0.55).toFixed(2) }}</span>
                          </div>
                          <input type="range" min="0" max="1" step="0.05" v-model.number="cfg.elevenlabs_tts.stability" class="w-full accent-blue-600" />
                        </div>
                        <div>
                          <div class="flex justify-between mb-0.5">
                            <span class="text-slate-400">相似度</span>
                            <span class="font-mono font-bold">{{ Number(cfg.elevenlabs_tts.similarity_boost ?? 0.80).toFixed(2) }}</span>
                          </div>
                          <input type="range" min="0" max="1" step="0.05" v-model.number="cfg.elevenlabs_tts.similarity_boost" class="w-full accent-blue-600" />
                        </div>
                        <div>
                          <div class="flex justify-between mb-0.5">
                            <span class="text-slate-400">表现力</span>
                            <span class="font-mono font-bold">{{ Number(cfg.elevenlabs_tts.style ?? 0.0).toFixed(2) }}</span>
                          </div>
                          <input type="range" min="0" max="1" step="0.05" v-model.number="cfg.elevenlabs_tts.style" class="w-full accent-blue-600" />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <!-- 3. 微软 Edge TTS 配置 -->
                <div class="studio-subtle p-3 rounded-xl flex flex-col gap-2" v-else-if="cfg.edge_tts">
                  <div class="font-bold">🎙️ Edge TTS 默认男女主音色配置</div>
                  <div class="flex flex-col gap-1">
                    <div class="flex items-center justify-between">
                      <label class="text-slate-500 font-medium">👨 默认男声音色</label>
                      <button type="button" @click="previewTtsVoice('edge_tts', cfg.edge_tts.male_voice)" class="text-blue-500 hover:underline text-xs font-semibold">
                        {{ previewingVoiceId === cfg.edge_tts.male_voice ? '⏳ 合成中...' : '🔊 试听' }}
                      </button>
                    </div>
                    <select v-model="cfg.edge_tts.male_voice" class="studio-input px-2 py-1.5 rounded-md">
                      <option v-for="(vid, vlabel) in voiceCatalogs.edge_male" :key="vid" :value="vid">{{ vlabel }}</option>
                    </select>
                  </div>
                  <div class="flex flex-col gap-1">
                    <div class="flex items-center justify-between">
                      <label class="text-slate-500 font-medium">👩 默认女声音色</label>
                      <button type="button" @click="previewTtsVoice('edge_tts', cfg.edge_tts.female_voice)" class="text-blue-500 hover:underline text-xs font-semibold">
                        {{ previewingVoiceId === cfg.edge_tts.female_voice ? '⏳ 合成中...' : '🔊 试听' }}
                      </button>
                    </div>
                    <select v-model="cfg.edge_tts.female_voice" class="studio-input px-2 py-1.5 rounded-md">
                      <option v-for="(vid, vlabel) in voiceCatalogs.edge_female" :key="vid" :value="vid">{{ vlabel }}</option>
                    </select>
                  </div>
                </div>
              </div>

              <!-- 🇨🇳 ElevenLabs 官方中文共享音色库在线浏览与一键选用面板 -->
              <div
                v-if="cfg.tts_method === 'elevenlabs_tts' && showElSharedBrowser"
                class="studio-card p-3.5 rounded-xl border border-emerald-500/40 flex flex-col gap-3"
              >
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div class="font-bold text-sm flex items-center gap-1.5">
                      <span>🇨🇳 ElevenLabs 官方中文共享音色库 (Shared Voices)</span>
                      <span class="text-xs font-normal text-slate-400">后端代理免翻墙试听 · 点击选用自动同步至您的 ElevenLabs 账号</span>
                    </div>
                  </div>
                  <button type="button" @click="showElSharedBrowser = false" class="text-slate-400 hover:text-slate-600 text-xs">✕ 关闭面板</button>
                </div>

                <div class="grid grid-cols-1 md:grid-cols-12 gap-2 text-xs">
                  <input
                    type="text"
                    v-model="elSharedFilter.search"
                    @keyup.enter="searchElevenLabsSharedVoices"
                    placeholder="搜索关键词（如：播音、解说、纪录片、温柔、磁性...）"
                    class="md:col-span-5 studio-input px-2.5 py-1.5 rounded-lg"
                  />
                  <select v-model="elSharedFilter.accent" @change="searchElevenLabsSharedVoices" class="md:col-span-3 studio-input px-2 py-1.5 rounded-lg">
                    <option value="">🌏 全部中文口音</option>
                    <option value="mainland">🇨🇳 大陆普通话</option>
                    <option value="taiwan">🌿 台湾国语</option>
                    <option value="cantonese">🇭🇰 粤语 (广东/香港)</option>
                  </select>
                  <select v-model="elSharedFilter.gender" @change="searchElevenLabsSharedVoices" class="md:col-span-2 studio-input px-2 py-1.5 rounded-lg">
                    <option value="">👥 全部性别</option>
                    <option value="male">👨 男声</option>
                    <option value="female">👩 女声</option>
                  </select>
                  <button
                    type="button"
                    @click="searchElevenLabsSharedVoices"
                    :disabled="elSharedLoading"
                    class="md:col-span-2 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold transition"
                  >
                    {{ elSharedLoading ? '⏳ 检索中...' : '🔍 搜索音色' }}
                  </button>
                </div>

                <div
                  v-if="elSharedError"
                  class="p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-600 dark:text-rose-400 text-xs leading-relaxed"
                >
                  ⚠️ {{ elSharedError }}
                </div>

                <div v-if="elSharedVoices.length === 0 && !elSharedLoading && !elSharedError" class="text-center py-4 text-slate-400 text-xs">
                  点击「🔍 搜索音色」即可浏览社区高人气中文母语声线（需先填写上方 ElevenLabs API Key）
                </div>

                <div v-else-if="elSharedVoices.length > 0" class="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-72 overflow-y-auto pr-1">
                  <div
                    v-for="sv in elSharedVoices"
                    :key="sv.voice_id"
                    class="studio-subtle p-2.5 rounded-lg flex flex-col justify-between gap-2 text-xs border border-slate-200/60 dark:border-slate-700/60"
                  >
                    <div class="flex items-start justify-between gap-2">
                      <div class="min-w-0">
                        <div class="font-bold truncate flex items-center gap-1">
                          <span>{{ sv.gender === 'male' ? '👨' : (sv.gender === 'female' ? '👩' : '🎙️') }}</span>
                          <span class="truncate">{{ sv.name }}</span>
                        </div>
                        <div class="flex flex-wrap items-center gap-1 mt-1 text-[10px]">
                          <span class="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 font-semibold">{{ sv.region_label }}</span>
                          <span v-if="sv.use_case" class="px-1.5 py-0.5 rounded bg-slate-500/15 text-slate-500">{{ sv.use_case }}</span>
                          <span v-if="sv.in_my_voices" class="px-1.5 py-0.5 rounded bg-blue-500/15 text-blue-500">已在音色库</span>
                        </div>
                      </div>
                      <button
                        v-if="sv.preview_url"
                        type="button"
                        @click="playSharedVoicePreview(sv)"
                        class="shrink-0 px-2 py-1 rounded bg-blue-600/15 text-blue-600 dark:text-blue-400 hover:bg-blue-600/25 font-semibold"
                      >
                        {{ playingSharedPreviewId === sv.voice_id ? '⏹️ 停止' : '🎧 试听' }}
                      </button>
                    </div>

                    <div v-if="sv.description" class="text-[11px] text-slate-400 line-clamp-2">
                      {{ sv.description }}
                    </div>

                    <div class="flex items-center justify-end gap-1.5 pt-1 border-t border-slate-200/50 dark:border-slate-700/50">
                      <button
                        type="button"
                        :disabled="elAddingVoiceId === sv.voice_id"
                        @click="applySharedVoice(sv, 'male')"
                        class="px-2 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white font-semibold text-[11px] transition"
                      >
                        👨 设为男声
                      </button>
                      <button
                        type="button"
                        :disabled="elAddingVoiceId === sv.voice_id"
                        @click="applySharedVoice(sv, 'female')"
                        class="px-2 py-1 rounded bg-pink-600 hover:bg-pink-500 text-white font-semibold text-[11px] transition"
                      >
                        👩 设为女声
                      </button>
                      <button
                        type="button"
                        :disabled="elAddingVoiceId === sv.voice_id"
                        @click="applySharedVoice(sv, '')"
                        class="px-2 py-1 rounded studio-card hover:border-blue-500 font-medium text-[11px] transition"
                      >
                        {{ elAddingVoiceId === sv.voice_id ? '⏳ 同步中' : '➕ 仅入库' }}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== 3B. MCP 调用历史与溯源审计弹窗 ==================== -->
    <div
      v-if="showMcpAuditModal"
      class="fixed inset-0 z-50 bg-slate-950/70 backdrop-blur-xs flex items-center justify-center p-4"
      @click.self="showMcpAuditModal = false"
    >
      <div class="studio-card rounded-2xl shadow-2xl w-full max-w-5xl max-h-[88vh] flex flex-col overflow-hidden">
        <div class="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div class="font-bold text-base flex items-center gap-2">
              <span>🔌 MCP 调用历史与溯源审计</span>
              <span class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-blue-500/15 text-blue-600 dark:text-blue-400">
                敏感密钥/Cookie 已自动脱敏
              </span>
            </div>
            <div class="text-[11px] text-slate-400 font-mono mt-0.5 truncate max-w-2xl" :title="mcpAuditData.log_path">
              日志文件: {{ mcpAuditData.log_path || 'logs/mcp_audit.jsonl' }}
            </div>
          </div>
          <div class="flex items-center gap-2 text-xs">
            <button
              type="button"
              @click="fetchMcpAuditHistory"
              :disabled="mcpAuditLoading"
              class="studio-subtle px-3 py-1.5 rounded-lg font-semibold hover:border-blue-500 transition"
            >
              {{ mcpAuditLoading ? '⏳ 加载中...' : '🔄 刷新记录' }}
            </button>
            <button
              type="button"
              @click="showMcpAuditModal = false"
              class="studio-subtle px-3 py-1.5 rounded-lg font-semibold hover:border-rose-500 transition"
            >
              ✕ 关闭
            </button>
          </div>
        </div>

        <!-- 统计快捷筛选栏 -->
        <div class="px-5 py-2.5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div class="flex flex-wrap items-center gap-2">
            <button
              type="button"
              @click="mcpAuditFilter.category = 'all'; mcpAuditFilter.status = 'all'; fetchMcpAuditHistory()"
              :class="mcpAuditFilter.category === 'all' && mcpAuditFilter.status === 'all' ? 'bg-blue-600 text-white font-bold' : 'studio-subtle text-slate-500 hover:border-blue-500'"
              class="px-2.5 py-1 rounded-lg transition"
            >
              全部 ({{ mcpAuditData.stats?.total || 0 }})
            </button>
            <button
              type="button"
              @click="mcpAuditFilter.category = 'write'; mcpAuditFilter.status = 'all'; fetchMcpAuditHistory()"
              :class="mcpAuditFilter.category === 'write' ? 'bg-indigo-600 text-white font-bold' : 'studio-subtle text-indigo-600 dark:text-indigo-400 hover:border-indigo-500'"
              class="px-2.5 py-1 rounded-lg transition"
            >
              ✍️ 仅看变更与任务提交 ({{ mcpAuditData.stats?.write_count || 0 }})
            </button>
            <button
              type="button"
              @click="mcpAuditFilter.category = 'read'; mcpAuditFilter.status = 'all'; fetchMcpAuditHistory()"
              :class="mcpAuditFilter.category === 'read' ? 'bg-slate-700 text-white font-bold' : 'studio-subtle text-slate-500 hover:border-slate-500'"
              class="px-2.5 py-1 rounded-lg transition"
            >
              🔍 只读查询 ({{ mcpAuditData.stats?.read_count || 0 }})
            </button>
            <button
              type="button"
              @click="mcpAuditFilter.status = 'error'; fetchMcpAuditHistory()"
              :class="mcpAuditFilter.status === 'error' ? 'bg-rose-600 text-white font-bold' : 'studio-subtle text-rose-500 hover:border-rose-500'"
              class="px-2.5 py-1 rounded-lg transition"
            >
              ❌ 异常报错 ({{ mcpAuditData.stats?.error_count || 0 }})
            </button>
          </div>
          <span class="text-slate-400">当前匹配 {{ mcpAuditData.total_matched || 0 }} 条（展示最近 {{ mcpAuditData.items?.length || 0 }} 条）</span>
        </div>

        <!-- 多维搜索过滤栏 -->
        <div class="px-5 py-2.5 border-b border-slate-200 dark:border-slate-800 grid grid-cols-1 md:grid-cols-12 gap-2 text-xs">
          <select v-model="mcpAuditFilter.tool_name" @change="fetchMcpAuditHistory" class="md:col-span-4 studio-input px-2.5 py-1.5 rounded-lg font-mono">
            <option value="">🧰 全部 MCP 工具 / 资源</option>
            <option v-for="tname in mcpAuditData.available_tools" :key="tname" :value="tname">{{ tname }}</option>
          </select>
          <select v-model="mcpAuditFilter.transport" @change="fetchMcpAuditHistory" class="md:col-span-2 studio-input px-2.5 py-1.5 rounded-lg font-mono">
            <option value="">🌐 全部通道</option>
            <option value="stdio">stdio</option>
            <option value="http">http (/mcp)</option>
            <option value="sse">sse (/mcp/sse)</option>
          </select>
          <input
            type="text"
            v-model="mcpAuditFilter.query"
            @keyup.enter="fetchMcpAuditHistory"
            placeholder="搜索参数关键词（如 doubao_tts、elevenlabs_tts、视频链接、音色ID、客户端...）"
            class="md:col-span-4 studio-input px-2.5 py-1.5 rounded-lg"
          />
          <button
            type="button"
            @click="fetchMcpAuditHistory"
            class="md:col-span-2 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold transition"
          >
            🔍 检索记录
          </button>
        </div>

        <!-- 记录列表 -->
        <div class="p-4 overflow-y-auto flex-1 flex flex-col gap-2 text-xs">
          <div v-if="!mcpAuditData.items?.length && !mcpAuditLoading" class="py-12 text-center text-slate-400">
            暂无匹配的 MCP 调用历史记录（后续通过 stdio / HTTP / SSE 发起的所有 MCP 调用均会自动落盘记录在此）。
          </div>

          <div
            v-for="item in mcpAuditData.items"
            :key="item.audit_id"
            class="studio-subtle rounded-xl border border-slate-200/70 dark:border-slate-800 overflow-hidden"
          >
            <div
              class="px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 cursor-pointer hover:bg-slate-500/5 transition"
              @click="toggleMcpAuditDetail(item.audit_id)"
            >
              <div class="flex flex-wrap items-center gap-2 min-w-0">
                <span :class="item.status === 'error' ? 'text-rose-500' : 'text-emerald-500'" class="font-bold">
                  {{ item.status === 'error' ? '❌' : '✅' }}
                </span>
                <span
                  class="px-1.5 py-0.5 rounded font-bold text-[11px]"
                  :class="item.category === 'write' ? 'bg-indigo-500/15 text-indigo-600 dark:text-indigo-400' : 'bg-slate-500/15 text-slate-500'"
                >
                  {{ item.category === 'write' ? '✍️ 变更/执行' : '🔍 只读' }}
                </span>
                <span class="font-mono font-bold text-sm truncate">{{ item.name }}</span>
                <span class="px-1.5 py-0.5 rounded bg-slate-500/10 text-slate-400 font-mono text-[11px]">
                  {{ item.transport }}
                </span>
                <span v-if="item.client?.name" class="px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-600 dark:text-blue-400 font-mono text-[11px]">
                  {{ item.client.name }}{{ item.client.version ? '/' + item.client.version : '' }}
                </span>

                <!-- 配音引擎溯源徽标 -->
                <span
                  v-if="item.tts_trace?.task_override"
                  class="px-2 py-0.5 rounded bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30 font-semibold text-[11px]"
                >
                  ⚠️ 单任务指定 TTS: {{ item.tts_trace.task_override }} (全局: {{ item.tts_trace.global_before || '-' }})
                </span>
                <span
                  v-else-if="item.tts_trace?.global_before && item.tts_trace?.global_after && item.tts_trace.global_before !== item.tts_trace.global_after"
                  class="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30 font-semibold text-[11px]"
                >
                  🔄 全局 TTS 变更: {{ item.tts_trace.global_before }} → {{ item.tts_trace.global_after }}
                </span>
                <span
                  v-else-if="item.category === 'write' && item.tts_trace?.effective"
                  class="px-2 py-0.5 rounded studio-card text-slate-500 font-mono text-[11px]"
                >
                  🎙️ 全局 TTS: {{ item.tts_trace.effective }}
                </span>
              </div>

              <div class="flex items-center gap-3 text-[11px] text-slate-400 shrink-0 font-mono">
                <span>{{ item.duration_ms }}ms</span>
                <span>{{ item.timestamp }}</span>
                <span class="text-blue-500 font-sans font-semibold">{{ expandedMcpAuditId === item.audit_id ? '收起 ▲' : '详情 ▼' }}</span>
              </div>
            </div>

            <!-- 展开详情面板 -->
            <div v-if="expandedMcpAuditId === item.audit_id" class="px-4 py-3 border-t border-slate-200 dark:border-slate-800 bg-slate-950 text-slate-200 font-mono text-[11px] flex flex-col gap-2.5">
              <div class="flex flex-wrap gap-x-5 gap-y-1 text-slate-400">
                <span>Audit ID: <strong class="text-slate-200">{{ item.audit_id }}</strong></span>
                <span>Event: <strong class="text-slate-200">{{ item.event_type }}</strong></span>
                <span v-if="item.session_id">Session: <strong class="text-slate-200">{{ item.session_id }}</strong></span>
                <span v-if="item.client?.ip">IP: <strong class="text-slate-200">{{ item.client.ip }}</strong></span>
                <span v-if="item.client?.user_agent">UA: <strong class="text-slate-200">{{ item.client.user_agent }}</strong></span>
              </div>
              <div v-if="item.error" class="p-2 rounded bg-rose-950/60 border border-rose-500/40 text-rose-300 whitespace-pre-wrap">
                ❌ 错误信息: {{ item.error }}
              </div>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                <div>
                  <div class="text-slate-400 mb-1 font-sans font-semibold">📥 调用入参 (Arguments · 已脱敏):</div>
                  <pre class="p-2.5 rounded bg-slate-900 border border-slate-800 overflow-x-auto whitespace-pre-wrap max-h-56">{{ formatMcpJson(item.arguments) }}</pre>
                </div>
                <div>
                  <div class="text-slate-400 mb-1 font-sans font-semibold">📤 执行结果摘要 & 配音引擎快照:</div>
                  <pre class="p-2.5 rounded bg-slate-900 border border-slate-800 overflow-x-auto whitespace-pre-wrap max-h-56">{{ formatMcpJson({ result_summary: item.result_summary, tts_trace: item.tts_trace }) }}</pre>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ==================== 4. 底部可折叠实时终端日志抽屉 ==================== -->
    <footer class="sticky bottom-0 z-30 border-t border-slate-200 dark:border-slate-800" style="background-color: var(--console-bg); color: #e2e8f0;">
      <div class="px-4 py-1.5 flex items-center justify-between text-xs cursor-pointer" @click="showConsole = !showConsole">
        <div class="flex items-center gap-3 overflow-hidden">
          <span class="font-mono font-bold text-emerald-400 flex items-center gap-1.5 shrink-0">
            <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
            🖥️ 实时终端日志
          </span>
          <span class="text-slate-400 font-mono truncate">{{ wsState.logs?.length ? wsState.logs[wsState.logs.length - 1] : '等待任务输出...' }}</span>
        </div>
        <span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono text-xs shrink-0">
          {{ showConsole ? '▼ 收起日志' : '▲ 展开日志' }}
        </span>
      </div>

      <div v-if="showConsole" class="px-4 py-3 border-t border-slate-800 font-mono text-xs max-h-48 overflow-y-auto flex flex-col gap-1 bg-slate-950">
        <div v-for="(line, idx) in wsState.logs" :key="idx" class="text-slate-300 leading-relaxed">{{ line }}</div>
      </div>
    </footer>

    <!-- Toast Notification -->
    <div v-if="toastMessage" class="fixed top-14 right-5 z-50 px-4 py-2.5 rounded-xl bg-slate-900/95 text-white text-xs font-semibold shadow-xl border border-white/10 backdrop-blur">
      {{ toastMessage }}
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'

const isDark = ref(false)
const workspaceMode = ref('single')
const activeStage = ref('a')
const activeVideoSource = ref('orig')
const activeLineInfo = ref('')
const speakerSubTab = ref('cards')
const showSettingsModal = ref(false)
const settingsTab = ref('llm')
const showMcpAuditModal = ref(false)
const mcpAuditLoading = ref(false)
const expandedMcpAuditId = ref('')
const mcpAuditFilter = reactive({
  category: 'all',
  status: 'all',
  tool_name: '',
  transport: '',
  query: '',
})
const mcpAuditData = reactive({
  log_path: '',
  stats: { total: 0, write_count: 0, read_count: 0, error_count: 0 },
  available_tools: [],
  total_matched: 0,
  items: [],
})
const showConsole = ref(false)
const toastMessage = ref('')
const videoPlayerRef = ref(null)

const ytbUrl = ref('')
const ytbRes = ref('1080')
const expandedDirs = reactive({ audio: true })

const cfg = reactive({})
const llmProfiles = ref({})
const selectedProfile = ref('')
const newProfileName = ref('')
const customTermsText = ref('')
const voiceCatalogs = reactive({
  doubao_male: {},
  doubao_female: {},
  edge_male: {},
  edge_female: {},
  elevenlabs_male: {},
  elevenlabs_female: {},
  elevenlabs_models: {},
})

const showElAdvParams = ref(false)
const showElSharedBrowser = ref(false)
const elSyncingVoices = ref(false)
const elSharedLoading = ref(false)
const elAddingVoiceId = ref('')
const previewingVoiceId = ref('')
const playingSharedPreviewId = ref('')
const elSharedVoices = ref([])
const elSharedError = ref('')
const elSharedFilter = reactive({
  search: '',
  accent: '',
  gender: '',
})
let _activePreviewAudio = null

function _stopActivePreviewAudio() {
  if (_activePreviewAudio) {
    try {
      _activePreviewAudio.pause()
      _activePreviewAudio.src = ''
    } catch (_) {}
    _activePreviewAudio = null
  }
  playingSharedPreviewId.value = ''
}

function getVoiceCatalogForMethod(method, gender) {
  const m = method || cfg.tts_method || 'doubao_tts'
  if (m === 'edge_tts') {
    return gender === 'male' ? voiceCatalogs.edge_male : voiceCatalogs.edge_female
  }
  if (m === 'elevenlabs_tts') {
    return gender === 'male' ? voiceCatalogs.elevenlabs_male : voiceCatalogs.elevenlabs_female
  }
  return gender === 'male' ? voiceCatalogs.doubao_male : voiceCatalogs.doubao_female
}

async function previewTtsVoice(method, voiceId) {
  if (!voiceId) {
    showToast('⚠️ 请先选择或输入有效的音色 ID')
    return
  }
  _stopActivePreviewAudio()
  previewingVoiceId.value = voiceId
  try {
    const bodyPayload = { tts_method: method, voice_id: voiceId }
    if (method === 'elevenlabs_tts') {
      bodyPayload.api_key = cfg.elevenlabs_tts?.api_key || ''
      bodyPayload.model_id = cfg.elevenlabs_tts?.model_id || 'eleven_v4_turbo'
    }
    const res = await fetch('/api/tts/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(bodyPayload),
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({}))
      showToast(`❌ 试听失败: ${err.detail || res.statusText}`)
      return
    }
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const audio = new Audio(url)
    _activePreviewAudio = audio
    audio.onended = () => { URL.revokeObjectURL(url) }
    await audio.play()
  } catch (e) {
    showToast(`❌ 试听请求异常: ${e.message || e}`)
  } finally {
    previewingVoiceId.value = ''
  }
}

async function syncElevenLabsMyVoices() {
  elSyncingVoices.value = true
  try {
    const res = await fetch('/api/elevenlabs/voices/sync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: cfg.elevenlabs_tts?.api_key || '' }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      showToast(`❌ 同步失败: ${data.detail || '请检查 API Key 或网络代理'}`)
      return
    }
    if (data.voice_catalogs) {
      Object.assign(voiceCatalogs, data.voice_catalogs)
    }
    showToast(`✅ 已同步 ${data.total} 个账号音色（含 ${data.chinese_count} 个中文声线）`)
  } catch (e) {
    showToast(`❌ 同步请求异常: ${e.message || e}`)
  } finally {
    elSyncingVoices.value = false
  }
}

function toggleSharedVoiceBrowser() {
  showElSharedBrowser.value = !showElSharedBrowser.value
  if (showElSharedBrowser.value && elSharedVoices.value.length === 0 && cfg.elevenlabs_tts?.api_key) {
    searchElevenLabsSharedVoices()
  }
}

async function searchElevenLabsSharedVoices() {
  elSharedLoading.value = true
  elSharedError.value = ''
  try {
    const res = await fetch('/api/elevenlabs/shared-voices', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        search: elSharedFilter.search || '',
        gender: elSharedFilter.gender || '',
        accent: elSharedFilter.accent || '',
        page_size: 24,
        api_key: cfg.elevenlabs_tts?.api_key || '',
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      const msg = data.detail || '请检查 API Key 权限与订阅设置'
      elSharedError.value = msg
      showToast(`❌ 检索失败: ${msg}`)
      return
    }
    elSharedVoices.value = data.voices || []
    if (elSharedVoices.value.length === 0) {
      showToast('ℹ️ 未找到匹配的中文共享音色，请尝试调整筛选条件')
    }
  } catch (e) {
    const msg = e.message || String(e)
    elSharedError.value = msg
    showToast(`❌ 检索请求异常: ${msg}`)
  } finally {
    elSharedLoading.value = false
  }
}

async function playSharedVoicePreview(sv) {
  if (!sv?.preview_url) return
  if (playingSharedPreviewId.value === sv.voice_id) {
    _stopActivePreviewAudio()
    return
  }
  _stopActivePreviewAudio()
  playingSharedPreviewId.value = sv.voice_id
  try {
    const proxyUrl = `/api/elevenlabs/shared-voices/preview?url=${encodeURIComponent(sv.preview_url)}`
    const audio = new Audio(proxyUrl)
    _activePreviewAudio = audio
    audio.onended = () => {
      if (playingSharedPreviewId.value === sv.voice_id) {
        playingSharedPreviewId.value = ''
      }
    }
    audio.onerror = () => {
      playingSharedPreviewId.value = ''
      showToast('⚠️ 试听音频加载失败，请检查全局代理设置')
    }
    await audio.play()
  } catch (e) {
    playingSharedPreviewId.value = ''
    showToast(`⚠️ 无法播放试听: ${e.message || e}`)
  }
}

async function applySharedVoice(sv, setAs) {
  elAddingVoiceId.value = sv.voice_id
  try {
    const res = await fetch('/api/elevenlabs/shared-voices/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        public_owner_id: sv.public_owner_id || '',
        voice_id: sv.voice_id,
        name: sv.name,
        gender: sv.gender || '',
        accent: sv.accent || '',
        preview_url: sv.preview_url || '',
        set_as: setAs || '',
        api_key: cfg.elevenlabs_tts?.api_key || '',
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      showToast(`❌ 添加失败: ${data.detail || '请检查账号音色槽位或权限'}`)
      return
    }
    if (data.voice_catalogs) {
      Object.assign(voiceCatalogs, data.voice_catalogs)
    }
    if (!cfg.elevenlabs_tts) cfg.elevenlabs_tts = {}
    if (setAs === 'male') {
      cfg.elevenlabs_tts.male_voice = data.voice_id
      showToast(`✅ 已同步至账号并设为默认男声: ${data.name}`)
      fetchWorkspaceState(true)
    } else if (setAs === 'female') {
      cfg.elevenlabs_tts.female_voice = data.voice_id
      cfg.elevenlabs_tts.voice = data.voice_id
      showToast(`✅ 已同步至账号并设为默认女声: ${data.name}`)
      fetchWorkspaceState(true)
    } else {
      showToast(`✅ 已同步至您的音色库: ${data.name}`)
    }
    sv.in_my_voices = true
  } catch (e) {
    showToast(`❌ 添加请求异常: ${e.message || e}`)
  } finally {
    elAddingVoiceId.value = ''
  }
}
const cookiesStatus = reactive({
  effective_mode: 'none',
  file_exists: false,
  file_path: 'output/youtube_cookies.txt',
  size_bytes: 0,
  updated_at: '',
  cookie_count: 0,
  yt_cookie_count: 0,
  has_auth_cookie: false,
  cookies_from_browser: '',
})
const cookiesPasteText = ref('')
const cookiesSaving = ref(false)
const barkShowUrl = ref(false)
const barkTesting = ref(false)
const DEFAULT_REMOTE_RELAY_SETTINGS = {
  enabled: false,
  worker_url: '',
  room_id: 'default',
  auto_deep_link_bark: true,
}
const remoteStatus = reactive({
  enabled: false,
  configured: false,
  connected: false,
  has_token: false,
  room_id: 'default',
  last_error: '',
  auto_deep_link_bark: true,
})
const remoteTokenInput = ref('')
const remoteShowToken = ref(false)
const remoteSaving = ref(false)
const remoteRotating = ref(false)
const remotePairing = reactive({
  visible: false,
  uri: '',
  qr_svg: '',
  showUri: false,
})
const barkLevelOptions = [
  { value: 'active', label: 'active（默认亮屏）' },
  { value: 'timeSensitive', label: 'timeSensitive（穿透专注）' },
  { value: 'passive', label: 'passive（静默仅列表）' },
  { value: 'critical', label: 'critical（重要警告）' },
]
const barkSoundOptions = [
  { value: '', label: '系统默认铃声' },
  { value: 'minuet', label: 'minuet（轻柔）' },
  { value: 'anticipate', label: 'anticipate（待确认）' },
  { value: 'alarm', label: 'alarm（警报）' },
  { value: 'bell', label: 'bell' },
  { value: 'birdsong', label: 'birdsong' },
  { value: 'chime', label: 'chime' },
  { value: 'glass', label: 'glass' },
  { value: 'newmail', label: 'newmail' },
  { value: 'paymentsuccess', label: 'paymentsuccess' },
  { value: 'silence', label: 'silence（静音）' },
]
const DEFAULT_BARK_SETTINGS = {
  enabled: false,
  server_url: '',
  device_key: '',
  notify_on_complete: true,
  notify_on_error: true,
  notify_on_waiting_confirm: true,
  group: 'VideoLingo',
  is_archive: true,
  icon: '',
  url: '',
  complete_level: 'active',
  complete_sound: 'minuet',
  waiting_level: 'timeSensitive',
  waiting_sound: 'anticipate',
  error_level: 'timeSensitive',
  error_sound: 'alarm',
}

const wsState = reactive({
  video: {},
  stage_b: { steps: [], suspicious_terms: [] },
  stage_c: { steps: [], speaker_review: { available: false, speakers: [], lines: [], voices: {} } },
  task: { running: false },
  files: [],
  encoding: [],
  logs: [],
  studio_batch_task: null,
  has_single_stash: false,
})

const speakerReview = reactive({
  available: false,
  speakers: [],
  lines: [],
  voices: {},
})

const batchTasks = ref([])
const batchQueue = reactive({
  running: false,
  pause_after_current: false,
  active_task_id: null,
  studio_loaded_task_id: null,
  has_single_stash: false,
  revision: 0,
  stats: { total: 0, pending: 0, running: 0, waiting_review: 0, paused: 0, completed: 0, error: 0 },
})
const showBatchAdvForm = ref(false)
const expandedTaskConfigId = ref(null)
const batchPreviewTask = ref(null)
const batchPreviewSource = ref('dub')
const batchForm = reactive({
  urlsText: '',
  source_lang: '',
  target_lang: '',
  mode: 'dub_video',
  resolution: '1080',
  prefer_official_sub: true,
  tts_method: '',
  male_voice: '',
  female_voice: '',
  pause_before_dub: false,
})

const batchPreviewVideoUrl = computed(() => {
  const t = batchPreviewTask.value
  if (!t || !t.outputs) return ''
  if (batchPreviewSource.value === 'dub' && t.outputs.dub_video_url) return t.outputs.dub_video_url
  if (batchPreviewSource.value === 'sub' && t.outputs.sub_video_url) return t.outputs.sub_video_url
  return t.outputs.orig_video_url || t.outputs.sub_video_url || t.outputs.dub_video_url || ''
})

function showToast(msg) {
  toastMessage.value = msg
  clearTimeout(window._tTimer)
  window._tTimer = setTimeout(() => { toastMessage.value = '' }, 3200)
}

function toggleTheme() {
  isDark.value = !isDark.value
  const html = document.documentElement
  html.classList.toggle('dark', isDark.value)
  html.classList.toggle('light', !isDark.value)
}

const currentVideoUrl = computed(() => {
  if (activeVideoSource.value === 'dub' && wsState.video?.dub_url) return wsState.video.dub_url
  if (activeVideoSource.value === 'sub' && wsState.video?.sub_url) return wsState.video.sub_url
  return wsState.video?.orig_url || null
})

function selectVideoSource(src) {
  activeVideoSource.value = src
}

function seekToTime(sec, speaker) {
  activeLineInfo.value = `${speaker} · ${sec}s`
  if (videoPlayerRef.value) {
    videoPlayerRef.value.currentTime = Number(sec) || 0
    videoPlayerRef.value.play().catch(() => {})
  }
  showToast(`🎯 已跳转至 ${sec}s · ${speaker}`)
}

function toggleDir(path) {
  expandedDirs[path] = !expandedDirs[path]
}

async function fetchConfig() {
  const res = await fetch('/api/config')
  const data = await res.json()
  Object.assign(cfg, data.config || {})
  cfg.elevenlabs_tts = Object.assign(
    {
      api_key: '',
      base_url: 'https://api.elevenlabs.io',
      model_id: 'eleven_v4_turbo',
      male_voice: 'nPczCjzI2devNBz1zQrb',
      female_voice: 'pFZP5JQG7iQjIQuC4Bku',
      voice: 'pFZP5JQG7iQjIQuC4Bku',
      stability: 0.55,
      similarity_boost: 0.80,
      style: 0.0,
      use_speaker_boost: true,
    },
    cfg.elevenlabs_tts || {}
  )
  cfg.notifications = Object.assign({}, cfg.notifications || {})
  cfg.notifications.bark = Object.assign({}, DEFAULT_BARK_SETTINGS, cfg.notifications.bark || {})
  cfg.remote_relay = Object.assign({}, DEFAULT_REMOTE_RELAY_SETTINGS, cfg.remote_relay || {})
  llmProfiles.value = data.profiles || {}
  customTermsText.value = data.custom_terms || ''
  Object.assign(voiceCatalogs, data.voice_catalogs || {})
  if (data.cookies_status) {
    Object.assign(cookiesStatus, data.cookies_status)
  }
  if (cfg.ytb_resolution) {
    ytbRes.value = String(cfg.ytb_resolution)
    batchForm.resolution = String(cfg.ytb_resolution)
  }
}

async function fetchWorkspaceState(syncSpeakerReview = false) {
  const res = await fetch('/api/workspace/state')
  const data = await res.json()
  wsState.video = data.video || {}
  wsState.stage_b = data.stage_b || {}
  wsState.stage_c = data.stage_c || {}
  wsState.task = data.task || {}
  wsState.files = data.files || []
  wsState.encoding = data.encoding || []
  wsState.studio_batch_task = data.studio_batch_task || null
  wsState.has_single_stash = Boolean(data.has_single_stash)
  if (data.logs?.length) wsState.logs = data.logs
  if (wsState.video.youtube_url && !ytbUrl.value) {
    ytbUrl.value = wsState.video.youtube_url
  }

  if (syncSpeakerReview || !speakerReview.available) {
    const sr = data.stage_c?.speaker_review
    if (sr && sr.available) {
      speakerReview.available = true
      speakerReview.speakers = sr.speakers
      speakerReview.lines = sr.lines
      speakerReview.voices = sr.voices
    } else {
      speakerReview.available = false
    }
  }
}

function openSettings(tab) {
  settingsTab.value = tab || 'llm'
  showSettingsModal.value = true
  if (settingsTab.value === 'remote') {
    fetchRemoteStatus()
  }
}

async function fetchRemoteStatus() {
  try {
    const res = await fetch('/api/remote/status')
    if (!res.ok) return
    const data = await res.json()
    Object.assign(remoteStatus, {
      enabled: Boolean(data.enabled),
      configured: Boolean(data.configured),
      connected: Boolean(data.connected),
      has_token: Boolean(data.has_token),
      room_id: data.room_id || 'default',
      last_error: data.last_error || '',
      auto_deep_link_bark: data.auto_deep_link_bark !== false,
    })
  } catch (_) {}
}

async function saveRemoteRelayConfig(regenerate = false) {
  if (regenerate) {
    const ok = window.confirm('轮换令牌将自动同步更新 Cloudflare Worker 的 RELAY_TOKEN，已配对的 iPhone 需要重新扫码。确定继续吗？')
    if (!ok) return
    remoteRotating.value = true
  } else {
    remoteSaving.value = true
  }
  try {
    const rcfg = cfg.remote_relay || {}
    const res = await fetch('/api/remote/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        enabled: Boolean(rcfg.enabled),
        worker_url: (rcfg.worker_url || '').trim(),
        access_token: remoteTokenInput.value.trim(),
        room_id: (rcfg.room_id || 'default').trim() || 'default',
        auto_deep_link_bark: Boolean(rcfg.auto_deep_link_bark ?? true),
        regenerate_token: Boolean(regenerate),
        sync_worker_secret: Boolean(regenerate),
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      showToast(`❌ ${data.detail || '保存远程配置失败'}`)
      return
    }
    remoteTokenInput.value = ''
    if (data.remote_status) {
      Object.assign(remoteStatus, data.remote_status)
    } else {
      await fetchRemoteStatus()
    }
    if (regenerate) {
      showToast('✅ 已轮换令牌并同步 Cloudflare，旧手机请重新扫码')
      await loadRemotePairing()
    } else {
      showToast('✅ 远程控制配置已保存并热重载')
    }
  } catch (e) {
    showToast(`❌ 请求异常: ${e.message || e}`)
  } finally {
    remoteSaving.value = false
    remoteRotating.value = false
  }
}

async function loadRemotePairing() {
  try {
    const res = await fetch('/api/remote/pairing')
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      showToast(`❌ ${data.detail || '获取配对二维码失败'}`)
      return
    }
    remotePairing.uri = data.pairing_uri || ''
    remotePairing.qr_svg = data.qr_svg || ''
    remotePairing.visible = true
    if (!remotePairing.qr_svg) {
      showToast('提示：当前环境未安装 segno，可展开并复制配对链接')
    }
  } catch (e) {
    showToast(`❌ 获取配对信息异常: ${e.message || e}`)
  }
}

async function copyRemotePairingUri() {
  if (!remotePairing.uri) {
    await loadRemotePairing()
  }
  if (!remotePairing.uri) return
  try {
    await navigator.clipboard.writeText(remotePairing.uri)
    showToast('✅ 配对链接已复制到剪贴板')
  } catch (_) {
    remotePairing.showUri = true
    showToast('⚠️ 请手动复制下方配对链接')
  }
}

async function saveAllConfig() {
  const updates = {
    'api.use_antigravity_cli': Boolean(cfg.api?.use_antigravity_cli),
    'api.antigravity_token_code': cfg.api?.antigravity_token_code || '',
    'api.key': cfg.api?.key || '',
    'api.base_url': cfg.api?.base_url || '',
    'api.model': cfg.api?.model || '',
    'api.llm_support_json': Boolean(cfg.api?.llm_support_json),
    proxy: cfg.proxy || '',
    display_language: cfg.display_language || 'zh-CN',
    'whisper.language': cfg.whisper?.language || 'en',
    'whisper.runtime': cfg.whisper?.runtime || 'local',
    target_language: cfg.target_language || '简体中文',
    demucs: Boolean(cfg.demucs),
    ffmpeg_gpu: Boolean(cfg.ffmpeg_gpu),
    burn_subtitles: Boolean(cfg.burn_subtitles),
    auto_burn_subtitles: Boolean(cfg.auto_burn_subtitles),
    efficiency_mode: Boolean(cfg.efficiency_mode),
    batch_split_size: Number(cfg.batch_split_size ?? 100),
    batch_translate_size: Number(cfg.batch_translate_size ?? 15),
    'youtube.cookies_from_browser': cfg.youtube?.cookies_from_browser || '',
    tts_method: cfg.tts_method || 'doubao_tts',
    tts_max_workers: Number(cfg.tts_max_workers || 5),
    skip_refer: Boolean(cfg.skip_refer),
    pause_before_dub: Boolean(cfg.pause_before_dub),
    'pyannote.hf_token': cfg.pyannote?.hf_token || '',
    'pyannote.hf_endpoint': cfg.pyannote?.hf_endpoint || '',
    'pyannote.min_speakers': Number(cfg.pyannote?.min_speakers || 1),
    'pyannote.max_speakers': Number(cfg.pyannote?.max_speakers || 10),
    'doubao_tts.appid': cfg.doubao_tts?.appid || '',
    'doubao_tts.access_token': cfg.doubao_tts?.access_token || '',
    'doubao_tts.male_voice': cfg.doubao_tts?.male_voice || '',
    'doubao_tts.female_voice': cfg.doubao_tts?.female_voice || '',
    'doubao_tts.style_prompt': cfg.doubao_tts?.style_prompt ?? '',
    'edge_tts.male_voice': cfg.edge_tts?.male_voice || 'zh-CN-YunxiNeural',
    'edge_tts.female_voice': cfg.edge_tts?.female_voice || 'zh-CN-XiaoxiaoNeural',
    'edge_tts.voice': cfg.edge_tts?.female_voice || 'zh-CN-XiaoxiaoNeural',
    'elevenlabs_tts.api_key': cfg.elevenlabs_tts?.api_key || '',
    'elevenlabs_tts.model_id': cfg.elevenlabs_tts?.model_id || 'eleven_v4_turbo',
    'elevenlabs_tts.male_voice': cfg.elevenlabs_tts?.male_voice || 'nPczCjzI2devNBz1zQrb',
    'elevenlabs_tts.female_voice': cfg.elevenlabs_tts?.female_voice || 'pFZP5JQG7iQjIQuC4Bku',
    'elevenlabs_tts.voice': cfg.elevenlabs_tts?.female_voice || 'pFZP5JQG7iQjIQuC4Bku',
    'elevenlabs_tts.stability': Number(cfg.elevenlabs_tts?.stability ?? 0.55),
    'elevenlabs_tts.similarity_boost': Number(cfg.elevenlabs_tts?.similarity_boost ?? 0.80),
    'elevenlabs_tts.style': Number(cfg.elevenlabs_tts?.style ?? 0.0),
    'notifications.bark.enabled': Boolean(cfg.notifications?.bark?.enabled),
    'notifications.bark.server_url': (cfg.notifications?.bark?.server_url || '').trim(),
    'notifications.bark.device_key': (cfg.notifications?.bark?.device_key || '').trim(),
    'notifications.bark.notify_on_complete': Boolean(cfg.notifications?.bark?.notify_on_complete ?? true),
    'notifications.bark.notify_on_error': Boolean(cfg.notifications?.bark?.notify_on_error ?? true),
    'notifications.bark.notify_on_waiting_confirm': Boolean(cfg.notifications?.bark?.notify_on_waiting_confirm ?? true),
    'notifications.bark.group': (cfg.notifications?.bark?.group ?? 'VideoLingo').trim(),
    'notifications.bark.is_archive': Boolean(cfg.notifications?.bark?.is_archive ?? true),
    'notifications.bark.icon': (cfg.notifications?.bark?.icon || '').trim(),
    'notifications.bark.url': (cfg.notifications?.bark?.url || '').trim(),
    'notifications.bark.complete_level': cfg.notifications?.bark?.complete_level || 'active',
    'notifications.bark.complete_sound': cfg.notifications?.bark?.complete_sound ?? 'minuet',
    'notifications.bark.waiting_level': cfg.notifications?.bark?.waiting_level || 'timeSensitive',
    'notifications.bark.waiting_sound': cfg.notifications?.bark?.waiting_sound ?? 'anticipate',
    'notifications.bark.error_level': cfg.notifications?.bark?.error_level || 'timeSensitive',
    'notifications.bark.error_sound': cfg.notifications?.bark?.error_sound ?? 'alarm',
    'remote_relay.enabled': Boolean(cfg.remote_relay?.enabled),
    'remote_relay.worker_url': (cfg.remote_relay?.worker_url || '').trim(),
    'remote_relay.room_id': (cfg.remote_relay?.room_id || 'default').trim() || 'default',
    'remote_relay.auto_deep_link_bark': Boolean(cfg.remote_relay?.auto_deep_link_bark ?? true),
  }
  if (remoteTokenInput.value.trim()) {
    updates['remote_relay.access_token'] = remoteTokenInput.value.trim()
  }
  const res = await fetch('/api/config', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ updates, custom_terms: customTermsText.value }),
  })
  remoteTokenInput.value = ''
  fetchRemoteStatus()
  const resData = await res.json().catch(() => ({}))
  if (resData.voice_catalogs) {
    Object.assign(voiceCatalogs, resData.voice_catalogs)
  }
  if (resData.cookies_status) {
    Object.assign(cookiesStatus, resData.cookies_status)
  }
  if (batchForm.tts_method && batchForm.tts_method !== updates.tts_method) {
    batchForm.tts_method = ''
    batchForm.male_voice = ''
    batchForm.female_voice = ''
  }
  showSettingsModal.value = false
  showToast('💾 配置已保存并同步到 config.yaml')
  fetchWorkspaceState(true)
  fetchBatchState()
}

async function sendBarkTest() {
  const b = cfg.notifications?.bark || {}
  if (!b.server_url?.trim()) {
    showToast('⚠️ 请先填写 Bark 推送地址')
    return
  }
  barkTesting.value = true
  try {
    const res = await fetch('/api/notifications/bark/test', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        server_url: b.server_url.trim(),
        device_key: (b.device_key || '').trim(),
        group: (b.group || 'VideoLingo').trim(),
        level: b.complete_level || 'active',
        sound: b.complete_sound ?? 'minuet',
        is_archive: Boolean(b.is_archive ?? true),
        icon: (b.icon || '').trim(),
        url: (b.url || '').trim(),
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      showToast(`❌ ${data.detail || 'Bark 测试推送失败'}`)
      return
    }
    showToast(`✅ 测试推送已发送（${data.via === 'proxy' ? '代理' : '直连'} · ${data.endpoint_masked || ''}）`)
  } catch (e) {
    showToast(`❌ 测试推送请求异常: ${e.message || e}`)
  } finally {
    barkTesting.value = false
  }
}

async function uploadCookiesFile(e) {
  const file = e.target.files?.[0]
  if (!file) return
  cookiesSaving.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await fetch('/api/cookies/upload', { method: 'POST', body: fd })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      showToast(`❌ ${data.detail || 'Cookie 文件格式解析失败'}`)
      return
    }
    if (data.config) Object.assign(cfg, data.config)
    if (data.cookies_status) Object.assign(cookiesStatus, data.cookies_status)
    showToast(
      cookiesStatus.has_auth_cookie
        ? `✅ 会员 Cookie 导入成功！已识别 ${cookiesStatus.yt_cookie_count} 条凭证`
        : '⚠️ Cookie 已导入，但未检出登录态字段，请确认导出前已登录 YouTube'
    )
  } finally {
    cookiesSaving.value = false
    e.target.value = ''
  }
}

async function savePastedCookies() {
  if (!cookiesPasteText.value.trim()) return showToast('⚠️ 请先粘贴 Cookie 内容')
  cookiesSaving.value = true
  try {
    const res = await fetch('/api/cookies/paste', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content: cookiesPasteText.value }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      showToast(`❌ ${data.detail || 'Cookie 内容格式解析失败'}`)
      return
    }
    cookiesPasteText.value = ''
    if (data.config) Object.assign(cfg, data.config)
    if (data.cookies_status) Object.assign(cookiesStatus, data.cookies_status)
    showToast(
      cookiesStatus.has_auth_cookie
        ? `✅ 会员 Cookie 保存成功！已识别 ${cookiesStatus.yt_cookie_count} 条凭证`
        : '⚠️ Cookie 已保存，但未检出登录态字段，请确认已在浏览器登录 YouTube'
    )
  } finally {
    cookiesSaving.value = false
  }
}

async function clearCookiesFile() {
  const res = await fetch('/api/cookies', { method: 'DELETE' })
  const data = await res.json().catch(() => ({}))
  if (data.config) Object.assign(cfg, data.config)
  if (data.cookies_status) Object.assign(cookiesStatus, data.cookies_status)
  showToast('🗑️ 已清除本地 youtube_cookies.txt 文件')
}

async function saveBrowserCookieChoice() {
  const browserVal = cfg.youtube?.cookies_from_browser || ''
  const res = await fetch('/api/config', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ updates: { 'youtube.cookies_from_browser': browserVal } }),
  })
  const data = await res.json().catch(() => ({}))
  if (data.config) Object.assign(cfg, data.config)
  if (data.cookies_status) Object.assign(cookiesStatus, data.cookies_status)
  showToast(browserVal ? `💾 已保存浏览器提取源: ${browserVal}` : '💾 已关闭浏览器自动提取 Cookie')
}

async function handleProfile(action) {
  const name = action === 'save' ? newProfileName.value.trim() : selectedProfile.value
  if (!name) return showToast('⚠️ 请先输入或选择预设名称')
  if (action === 'save') await saveAllConfig()
  const res = await fetch('/api/llm/profiles', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, name }),
  })
  const data = await res.json()
  showToast(data.message || '操作成功')
  await fetchConfig()
}

async function testLlmApi() {
  await saveAllConfig()
  showToast('📡 正在检测 API 连通性...')
  const res = await fetch('/api/llm/check', { method: 'POST' })
  const data = await res.json()
  showToast(data.valid ? '✅ API 连接测试通过！' : '❌ API 连接失败，请检查密钥与地址')
}

function formatElapsed(sec) {
  const s = Math.max(0, Number(sec) || 0)
  const m = Math.floor(s / 60)
  const rem = s % 60
  return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`
}

async function downloadYoutube(subOnly) {
  if (!ytbUrl.value.trim()) return showToast('⚠️ 请输入 YouTube 视频链接')
  wsState.task = {
    running: true,
    stage: 'download',
    step_index: 1,
    total_steps: 4,
    step_name: subOnly ? '正在下载 YouTube 官方字幕...' : `正在下载 YouTube 视频 (${ytbRes.value}p)...`,
    sub_step: '正在启动 yt-dlp 解析链接与 Cookie 登录态...',
    percent: 3.0,
    speed: '',
    eta: '',
    total_size: '',
    elapsed_sec: 0,
  }
  await fetch('/api/video/download', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url: ytbUrl.value, resolution: ytbRes.value, subtitle_only: subOnly }),
  })
  showToast(subOnly ? '⚡ 开始下载官方字幕...' : '📥 开始下载视频与字幕...')
  fetchWorkspaceState()
}

async function uploadVideoFile(e) {
  const file = e.target.files?.[0]
  if (!file) return
  const fd = new FormData()
  fd.append('file', file)
  showToast('📤 正在上传音视频文件...')
  await fetch('/api/video/upload', { method: 'POST', body: fd })
  showToast('✅ 本地文件上传完成！已自动切换至阶段 B')
  await fetchWorkspaceState(true)
  if (wsState.video?.exists) {
    activeStage.value = 'b'
  }
}

async function deleteVideo() {
  await fetch('/api/video', { method: 'DELETE' })
  ytbUrl.value = ''
  speakerReview.available = false
  speakerReview.speakers = []
  speakerReview.lines = []
  activeStage.value = 'a'
  showToast('🗑️ 已清空当前任务视频与 output/ 工作区文件')
  fetchWorkspaceState(true)
}

async function uploadSubtitleBypass(e) {
  const file = e.target.files?.[0]
  if (!file) return
  const fd = new FormData()
  fd.append('file', file)
  const res = await fetch('/api/subtitle/upload', { method: 'POST', body: fd })
  if (res.ok) {
    showToast('✅ 字幕解析成功！已跳过 WhisperX 步骤')
    fetchWorkspaceState()
  } else {
    showToast('❌ 字幕文件解析失败')
  }
}

async function startSubtitlePipeline(burnOnly) {
  wsState.task = {
    running: true,
    stage: 'subtitle',
    step_index: burnOnly ? 6 : 1,
    total_steps: 6,
    step_name: burnOnly ? '6. 正在烧录字幕到视频...' : '1. 正在准备字幕与三步翻译流水线...',
    sub_step: '正在初始化字幕流水线任务...',
    percent: burnOnly ? 85.0 : 5.0,
    speed: '',
    eta: '',
    total_size: '',
    elapsed_sec: 0,
  }
  await fetch(`/api/pipeline/subtitle/start?burn_only=${burnOnly}`, { method: 'POST' })
  showToast('🚀 字幕处理流水线已启动')
  fetchWorkspaceState()
}

async function reapplyTerms() {
  await fetch('/api/pipeline/subtitle/reapply-terms', { method: 'POST' })
  showToast('🔄 已重新应用领域词表并清空下游字幕缓存')
  fetchWorkspaceState()
}

async function resetSubtitles() {
  await fetch('/api/pipeline/subtitle/reset', { method: 'POST' })
  showToast('♻️ 已清空字幕翻译缓存')
  fetchWorkspaceState()
}

async function archiveWorkspace() {
  await fetch('/api/pipeline/archive', { method: 'POST' })
  showToast('🗂️ 已归档至 history/ 目录')
  fetchWorkspaceState(true)
}

function syncSpeakerCardToLines(spk) {
  if (!spk || !Array.isArray(speakerReview.lines)) return
  for (const line of speakerReview.lines) {
    if (line.speaker_id === spk.speaker_id) {
      line.gender = spk.gender
      line.voice = spk.voice
    }
  }
}

async function startDubbing(forceContinue) {
  const shouldContinue = Boolean(forceContinue || speakerReview.available)
  if (speakerReview.available) {
    await fetch('/api/speakers/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        speakers: speakerReview.speakers,
        lines: speakerReview.lines,
        incremental_rebuild: false,
      }),
    })
  }
  wsState.task = {
    running: true,
    stage: 'dubbing',
    step_index: shouldContinue ? 3 : 1,
    total_steps: 4,
    step_name: shouldContinue ? '3. 正在并发生成多角色配音并对齐时间轴...' : '1. 正在执行说话人性别识别与配音分块...',
    sub_step: '正在初始化多角色配音流水线...',
    percent: shouldContinue ? 60.0 : 8.0,
    speed: '',
    eta: '',
    total_size: '',
    elapsed_sec: 0,
  }
  await fetch(`/api/pipeline/dubbing/start?force_continue=${shouldContinue}`, { method: 'POST' })
  showToast('🎙️ 配音流水线已启动')
  fetchWorkspaceState(false)
}

async function saveSpeakerOverrides(rebuild) {
  if (rebuild) {
    wsState.task = {
      running: true,
      stage: 'dubbing',
      step_index: 3,
      total_steps: 4,
      step_name: '3. 正在并发生成多角色配音并对齐时间轴...',
      sub_step: '正在保存角色音色配置并增量合成配音...',
      percent: 58.0,
      speed: '',
      eta: '',
      total_size: '',
      elapsed_sec: 0,
    }
  }
  const res = await fetch('/api/speakers/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      speakers: speakerReview.speakers,
      lines: speakerReview.lines,
      incremental_rebuild: rebuild,
    }),
  })
  const data = await res.json()
  showToast(`✅ 已保存角色修改（共清理 ${data.deleted_cache_files ?? 0} 个受影响句子缓存）`)
  fetchWorkspaceState(true)
}

async function deleteDubbing() {
  await fetch('/api/pipeline/dubbing', { method: 'DELETE' })
  speakerReview.available = false
  speakerReview.speakers = []
  speakerReview.lines = []
  showToast('🗑️ 已清理配音缓存文件')
  fetchWorkspaceState(true)
}

async function stopTask() {
  await fetch('/api/task/stop', { method: 'POST' })
  showToast('⏹️ 已发送停止指令')
}

async function clearError() {
  await fetch('/api/task/clear-error', { method: 'POST' })
  fetchWorkspaceState()
}

function applyBatchPayload(data) {
  if (!data) return
  batchTasks.value = data.tasks || []
  if (data.queue) {
    Object.assign(batchQueue, data.queue)
  }
}

async function fetchBatchState() {
  const res = await fetch('/api/batch/state')
  const data = await res.json()
  applyBatchPayload(data)
}

async function switchBatchMode() {
  workspaceMode.value = 'batch'
  await fetchBatchState()
}

function formatTaskStatus(st) {
  const map = {
    pending: '⏳ 排队中',
    probing: '🔍 嗅探中',
    running: '🚀 执行中',
    waiting_review: '⏸️ 待确认说话人',
    paused: '⏯️ 已暂停',
    completed: '✅ 已完成',
    error: '❌ 异常中断',
  }
  return map[st] || st
}

async function addBatchTasks(startNow = false) {
  const lines = batchForm.urlsText.split('\n').map(s => s.trim()).filter(Boolean)
  if (!lines.length) {
    return showToast('⚠️ 请先粘贴至少一条视频链接')
  }
  const res = await fetch('/api/batch/tasks', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      urls: lines,
      source_lang: batchForm.source_lang,
      target_lang: batchForm.target_lang,
      mode: batchForm.mode,
      resolution: batchForm.resolution,
      prefer_official_sub: batchForm.prefer_official_sub,
      tts_method: batchForm.tts_method,
      male_voice: batchForm.male_voice,
      female_voice: batchForm.female_voice,
      pause_before_dub: batchForm.pause_before_dub,
    }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    return showToast(`❌ 添加失败: ${err.detail || '未知错误'}`)
  }
  const data = await res.json()
  applyBatchPayload(data)
  batchForm.urlsText = ''
  showToast(`✅ 已成功加入 ${lines.length} 个视频任务，正在后台嗅探视频信息...`)
  if (startNow) {
    await startBatchQueue()
  }
}

async function saveTaskInline(t) {
  const res = await fetch(`/api/batch/tasks/${t.id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      source_lang: t.source_lang,
      target_lang: t.target_lang,
      mode: t.mode,
      resolution: t.resolution,
      prefer_official_sub: t.prefer_official_sub,
      tts_method: t.tts_method,
      male_voice: t.male_voice,
      female_voice: t.female_voice,
      pause_before_dub: t.pause_before_dub,
    }),
  })
  if (res.ok) {
    const data = await res.json()
    applyBatchPayload(data)
    showToast('💾 已更新任务参数')
  }
}

async function deleteBatchTask(tid) {
  const res = await fetch(`/api/batch/tasks/${tid}`, { method: 'DELETE' })
  if (res.ok) {
    applyBatchPayload(await res.json())
    showToast('🗑️ 已删除该任务')
  }
}

async function moveBatchTask(tid, direction) {
  const res = await fetch(`/api/batch/tasks/${tid}/move`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ direction }),
  })
  if (res.ok) {
    applyBatchPayload(await res.json())
  }
}

async function resetBatchTask(tid) {
  const res = await fetch(`/api/batch/tasks/${tid}/reset`, { method: 'POST' })
  if (res.ok) {
    applyBatchPayload(await res.json())
    showToast('♻️ 已清空该任务断点缓存，重置为排队状态')
  }
}

async function runSingleBatchTask(tid, fromScratch = false) {
  const res = await fetch(`/api/batch/tasks/${tid}/run`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ from_scratch: fromScratch }),
  })
  if (res.ok) {
    applyBatchPayload(await res.json())
    showToast('🚀 已启动单个队列任务')
  } else {
    const err = await res.json().catch(() => ({}))
    showToast(`⚠️ ${err.detail || '无法启动任务'}`)
  }
}

async function startBatchQueue() {
  const res = await fetch('/api/batch/start', { method: 'POST' })
  if (res.ok) {
    applyBatchPayload(await res.json())
    showToast('🚀 批量队列已启动！')
  } else {
    const err = await res.json().catch(() => ({}))
    showToast(`⚠️ ${err.detail || '队列启动失败'}`)
  }
}

async function toggleBatchPauseAfterCurrent() {
  const res = await fetch('/api/batch/pause', { method: 'POST' })
  if (res.ok) {
    const data = await res.json()
    applyBatchPayload(data)
    showToast(data.queue?.pause_after_current ? '⏸️ 已设置：当前视频处理完成后将自动暂停队列' : '▶️ 已取消暂停计划，队列将继续连续执行')
  }
}

async function stopBatchQueue() {
  const res = await fetch('/api/batch/stop', { method: 'POST' })
  if (res.ok) {
    applyBatchPayload(await res.json())
    showToast('⏹️ 正在中断当前任务并保存断点...')
  }
}

async function clearBatchTasks(target) {
  const res = await fetch('/api/batch/clear', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ target }),
  })
  if (res.ok) {
    applyBatchPayload(await res.json())
    showToast(target === 'completed' ? '🧹 已清理所有已完成任务' : '🗑️ 已清空批量队列')
  }
}

async function loadBatchTaskToStudio(t, stage = 'b') {
  const res = await fetch(`/api/batch/tasks/${t.id}/load-to-studio`, { method: 'POST' })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    return showToast(`⚠️ ${err.detail || '无法载入工作台'}`)
  }
  await fetchWorkspaceState(true)
  await fetchBatchState()
  workspaceMode.value = 'single'
  activeStage.value = stage
  showToast(`🔧 已将《${t.title || t.id}》载入单视频工作台`)
}

async function clearStudioBatchTaskTtsOverride() {
  const tid = wsState.studio_batch_task?.id
  if (!tid) return
  const res = await fetch(`/api/batch/tasks/${tid}/sync-from-studio?clear_tts_override=true`, { method: 'POST' })
  if (res.ok) {
    applyBatchPayload(await res.json())
    await fetchWorkspaceState(true)
    showToast(`✅ 已清除该任务的独立 TTS 覆盖，现已跟随全局 (${cfg.tts_method || 'elevenlabs_tts'})`)
  }
}

async function syncStudioToBatch(confirmSpeaker = false) {
  const tid = wsState.studio_batch_task?.id
  if (!tid) return
  if (confirmSpeaker && speakerReview.available) {
    await fetch('/api/speakers/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        speakers: speakerReview.speakers,
        lines: speakerReview.lines,
        incremental_rebuild: false,
      }),
    })
  }
  const res = await fetch(`/api/batch/tasks/${tid}/sync-from-studio?confirm_speaker=${confirmSpeaker}`, { method: 'POST' })
  if (res.ok) {
    applyBatchPayload(await res.json())
  }
  workspaceMode.value = 'batch'
  showToast(confirmSpeaker ? '✅ 已确认角色音色并同步回批量队列，可点击续跑完成配音！' : '💾 已将工作台修改同步回批量队列')
}

async function restoreSingleStash() {
  const res = await fetch('/api/batch/restore-single-stash', { method: 'POST' })
  if (res.ok) {
    await fetchWorkspaceState(true)
    await fetchBatchState()
    workspaceMode.value = 'single'
    showToast('📥 已成功恢复原单视频工作区进度！')
  } else {
    const err = await res.json().catch(() => ({}))
    showToast(`⚠️ ${err.detail || '恢复失败'}`)
  }
}

function openBatchPreviewModal(t) {
  batchPreviewTask.value = t
  if (t.outputs?.dub_video_url) {
    batchPreviewSource.value = 'dub'
  } else if (t.outputs?.sub_video_url) {
    batchPreviewSource.value = 'sub'
  } else {
    batchPreviewSource.value = 'orig'
  }
}

async function fetchMcpAuditHistory() {
  mcpAuditLoading.value = true
  try {
    const params = new URLSearchParams({
      limit: '120',
      category: mcpAuditFilter.category || 'all',
      status: mcpAuditFilter.status || 'all',
      tool_name: mcpAuditFilter.tool_name || '',
      transport: mcpAuditFilter.transport || '',
      query: mcpAuditFilter.query || '',
    })
    const res = await fetch(`/api/mcp/history?${params.toString()}`)
    if (res.ok) {
      const data = await res.json()
      mcpAuditData.log_path = data.log_path || ''
      mcpAuditData.stats = data.stats || { total: 0, write_count: 0, read_count: 0, error_count: 0 }
      mcpAuditData.available_tools = data.available_tools || []
      mcpAuditData.total_matched = data.total_matched || 0
      mcpAuditData.items = data.items || []
    }
  } catch (_) {
    showToast('⚠️ 读取 MCP 历史记录失败')
  } finally {
    mcpAuditLoading.value = false
  }
}

async function openMcpAuditModal() {
  showMcpAuditModal.value = true
  await fetchMcpAuditHistory()
}

function toggleMcpAuditDetail(auditId) {
  expandedMcpAuditId.value = expandedMcpAuditId.value === auditId ? '' : auditId
}

function formatMcpJson(obj) {
  try {
    return JSON.stringify(obj || {}, null, 2)
  } catch (_) {
    return String(obj || '')
  }
}

onMounted(async () => {
  await fetchConfig()
  await fetchWorkspaceState(true)
  await fetchBatchState()
  fetchRemoteStatus()
  if (wsState.stage_c?.waiting_confirm || speakerReview.available) {
    activeStage.value = 'c'
  } else if (wsState.video?.exists) {
    activeStage.value = 'b'
  }

  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:'
  const ws = new WebSocket(`${proto}//${location.host}/ws/logs`)
  let wasRunning = false
  let lastRunningStage = null
  let lastWorkspaceSyncTime = 0
  let lastBatchRev = batchQueue.revision || 0

  ws.onmessage = async (ev) => {
    try {
      const payload = JSON.parse(ev.data)
      if (payload.logs) wsState.logs = payload.logs
      if (payload.batch_rev && payload.batch_rev !== lastBatchRev) {
        lastBatchRev = payload.batch_rev
        fetchBatchState()
      }
      if (payload.task) {
        if (payload.task.toast) showToast(payload.task.toast)

        if (payload.task.running) {
          lastRunningStage = payload.task.stage || lastRunningStage
          const now = Date.now()
          if (now - lastWorkspaceSyncTime > 2500) {
            lastWorkspaceSyncTime = now
            fetchWorkspaceState(false)
            if (workspaceMode.value === 'batch' || payload.task.stage === 'batch') {
              fetchBatchState()
            }
          }
        }

        if (wasRunning && !payload.task.running) {
          const finishedStage = lastRunningStage
          lastRunningStage = null
          await fetchWorkspaceState(true)
          await fetchBatchState()
          if (finishedStage === 'download' && !payload.task.error && wsState.video?.exists) {
            activeStage.value = 'b'
            showToast('🎬 视频与字幕准备就绪，已为您自动切换至「阶段 B · 字幕与翻译」')
          } else if (finishedStage === 'subtitle' && !payload.task.error && wsState.stage_b?.src_srt_exists) {
            activeStage.value = 'c'
          }
        }

        wasRunning = payload.task.running
        wsState.task = payload.task
      }
    } catch (_) {}
  }
})
</script>

<style>
:root, html.light {
  --bg-app: #f4f6fb;
  --bg-panel: #ffffff;
  --bg-subtle: #f8fafc;
  --bg-elevated: #f1f5f9;
  --text-main: #0f172a;
  --text-muted: #64748b;
  --border-color: #e2e8f0;
  --accent: #2563eb;
  --accent-soft: rgba(37, 99, 235, 0.1);
  --console-bg: #0f172a;
}
html.dark {
  --bg-app: #090d16;
  --bg-panel: #111827;
  --bg-subtle: #1e293b;
  --bg-elevated: #1f2937;
  --text-main: #f8fafc;
  --text-muted: #94a3b8;
  --border-color: #1e293b;
  --accent: #3b82f6;
  --accent-soft: rgba(59, 130, 246, 0.15);
  --console-bg: #030712;
}
body {
  background-color: var(--bg-app);
  color: var(--text-main);
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Microsoft YaHei", sans-serif;
  transition: background-color 0.2s ease, color 0.2s ease;
}
.studio-card {
  background-color: var(--bg-panel);
  border: 1px solid var(--border-color);
}
.studio-subtle {
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
}
.studio-input {
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  color: var(--text-main);
}
.studio-input:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-soft);
}
</style>
