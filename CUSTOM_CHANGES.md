# OpenPlayer 自定义改动记录（基于 v3.2.2 源码）

来源：`C:\Users\ralf\OneDrive\24_openplayer\OpenPlayer-3.2.2-modified-source.zip`
对比基线：`OpenPlayer-v3.2.2-source.zip`（官方 v3.2.2 源码）
改动规模：25 个文件，+2237 / -79 行（含新增文件 `palettes.rs`、`tv_channels.rs`）

## 一、改动总览（按功能）

### 1. 当前文件夹智能连播 / 随机播放 / 递归子目录
- **核心逻辑** `crates/openplayer-core/src/lib.rs`
  - `Repeat` 派生 `Eq, PartialEq`。
  - `PlaybackSession` 新增 `observe_end_with(eof, mode, next, autoplay_next)`：循环模式为 `Off` 且开启自动连播时，EOF 前进到下一项（到列表末尾则 `Hold`）；原 `observe_end` 保持不变并委托给它。
  - 新增对应单元测试 `autoplay_next_advances_while_loop_is_off_and_holds_at_the_end`。
- **存储** `crates/openplayer-storage/src/playback_store.rs`、`helpers/settings.rs`、`tests.rs`
  - `PlaybackSettings` 新增三个字段（均带 `#[serde(default)]`）：`shuffle: bool = false`、`autoplay_next: bool = false`、`recursive_folders: bool = true`（通过 `default_recursive_folders()` 默认 true）。
  - `PlaybackSettingsUpdate` 新增对应可选字段；`apply_playback_settings_update` 写入它们；测试补充。
- **网络流协议** `crates/openplayer-storage/src/playback_store/helpers/network.rs`
  - `is_supported_network_stream_scheme` 增加 `rtp`、`udp`（为内置 TV 列表的 RTP 组播流）。
- **控制器** `apps/desktop/native/src/player/controller.rs`
  - 新增字段：`play_history: Vec<Media>`（最多 200 条，去重相邻项）、`native_playback_control_order: Vec<NativePlaybackControl>`。
  - `PlaybackCommand::Next/Previous`：
    - 开启 `shuffle` 时 Next 走 `shuffle_target()` 随机跳转；
    - 开启 `shuffle` 时 Previous 先走 `previous_from_history()`（从实际播放历史往回走，必要时用 `directory_listing_for` 重建目录队列）。
  - 无播放列表邻居时（`queue.next/previous` 为 None）：调用 `expand_queue_to_directory()` 把当前文件所在目录（可选递归）的媒体文件按自然排序展开为队列，再取上一首/下一首。
  - EOF 处理改为 `eof_target(repeat)` + `session.observe_end_with(..., autoplay_next)`：`autoplay_next || shuffle` 且循环 Off 时自动连播；列表末尾则展开目录继续；`shuffle` 时随机选下一首。
  - 新增函数：`remember_played`、`locate_history_target`、`previous_from_history`、`expand_queue_to_directory`、`eof_target`、`shuffle_target`、`selected_albumart_present`、`plain_local_path`、`collect_directory_media`（深度优先、自然排序、跳过符号链接、深度上限 32）、`directory_listing_for`、`random_other_index`（xorshift64* 伪随机，避免选到当前项）。
  - `open_catalog_item` / `open_index` 记录播放历史；`navigate_to_index(index, resume, record_history)` 拆分。
  - `refresh_queue` 计算上一首/下一首可用状态时计入目录邻居、shuffle 与播放历史。
  - `open_tv_list()`：用内置 TV 频道构建队列并打开播放列表面板（不打断当前播放）。
  - `selected_albumart_present(mpv)`：检测 mpv 选中的内嵌专辑封面视频轨；`update_playback_ui` 中据此设置 `ui.music_cover`。
  - `sync_settings_from_playback` 同步 `shuffle` / `autoplay_next` / `recursive_folders` 到 UI；设置更新判断加入这三个字段。
- **UI 状态** `ui_state.rs`：`music_cover`、`shuffle`、`autoplay_next`、`recursive_folders`、`allow_multiple_instances`；`Theme.tokens: &'static [(&'static str,&'static str)]`。
- **偏好项** `controller/preferences.rs`
  - 新增常量 `THEME = "themeId"`、`NATIVE_PLAYBACK_CONTROLS_ORDER = "nativePlaybackControlsOrder"`、`ALLOW_MULTIPLE_INSTANCES = "allowMultipleInstances"` 并加入存储键列表。
  - `allow_multiple_instances_enabled()` 读取 redb 设置；`pending_open_path()` = 存储目录下 `pending-open.txt`。
- **命令/动作** `controller/ui.rs`
  - 新增命令：`toggleShuffle`、`toggleAutoplayNext`、`toggleRecursiveFolders`、`recursiveFolders`（带 bool 值）、`openTvList`、`cycleTheme`、`moveNativePlaybackControl`、`theme` 支持字符串 id、`allowMultipleInstances` 布尔值；`resetPlaybackBar` 同时重置按钮顺序。
  - `refresh_appearance` 改用内置主题 token 集合 + 可选 accent 覆盖；新增 `set_theme` / `cycle_theme`。
  - 播放速度列表新增 `3.0x`（`[0.5,0.75,1.,1.25,1.5,2.,3.]`）。
  - 上下文菜单/快捷键命令表新增 `toggleShuffle`、`toggleAutoplayNext`、`cycleTheme`、`toggleRecursiveFolders`、`openTvList` 行。
  - `native_playback_control_order()`、`move_native_playback_control(control, delta)`（同组内前移/后移并持久化顺序）。
  - `playback_toolbar_layout` 改用 `PlaybackToolbarLayout::new_ordered`。
- **播放栏布局** `toolbar.rs`（+4 个原生按钮）
  - `NativePlaybackControl` 新增 `Shuffle`、`AutoplayNext`、`Theme`、`Tv`；`ALL` 11→15 项；新增对应 action（`toggleShuffle`/`toggleAutoplayNext`/`cycleTheme`/`openTvList`）、label key、glyph（`shuffle`/`autoplayNext`/`palette`/`tv`）、开关态提示。
  - 新增 `reorder_group()`（0=播放键左侧 Open/Stop，1=播放键右侧，2=时间轴内的上一首/下一首）与 `reorderable()`。
  - `PlaybackToolbarLayout::new_ordered(width, hidden, plugin_count, order)`：按自定义顺序排布；窗口放不下时按 `priority()`（Volume 1、Fullscreen 2、Playlist 3、Loop 4、Shuffle 5、AutoplayNext 6、Theme 7、Tv 8、Speed 9、Tracks 10、Stop 11、Decode 12）保留，其余进「更多控件」；上一首/下一首永远留在时间轴行内；`Tail` 位置不再单独渲染，统一并入播放键右侧。
  - 多个布局单元测试重写/新增（`compact_widths_pack_as_many_buttons_inline_as_fit`、`custom_order_reorders_inline_buttons_and_keeps_transport_arrows`、`transport_arrows_are_inline_at_every_width` 等）。
- **设置界面** `settings.rs`
  - 搜索关键词新增 `recursiveFolders`、`allowMultipleInstances`、`toolbar.order`。
  - 「播放」页新增开关：`recursiveFolders`、`allowMultipleInstances`。
  - 新增 `toolbar_order_settings` 卡片：在「自定义播放栏」处用 ↑/↓ 调整按钮顺序（命令 `moveNativePlaybackControl`）。
- **诊断 JSON** `player_view/control/tools.rs`：播放状态 JSON 增加 `shuffle`、`autoplayNext`。
- **语言包** `locale/zh-CN.json`、`en-US.json`：新增约 30 个键（controls/settings/playback/contextMenu 等，见原始 diff）。

### 2. 内置 IPTV 电视列表
- 新增 `apps/desktop/native/src/player/tv_channels.rs`：约 80 个 RTP 组播频道（`rtp://225.1.x.x:5002`，含央视、卫视、天津本地频道等）。
- `player/mod.rs` 注册 `mod tv_channels;`；`toolbar.rs` 新增 `Tv` 按钮；`controller.rs::open_tv_list` 打开频道列表；`ui.rs` 处理 `openTvList`。

### 3. 内置主题配色（30 套）
- 新增 `theme/palettes.rs`：`BuiltInTheme { id, name, accent, tokens }` 与 `BUILT_IN_THEMES`（Studio Dark、GitHub Light、Light、VS Light、Soft Era、Paper、Tomorrow Day、Eye Protection、Everforest、Material Palenight、Kuroir、Atom Dark、One Dark Pro、Forest Night、Monokai Pro、VS Dark、One Dark、Dracula、Catppuccin Macchiato、Sublime Monokai、Synthwave 84、Xcode、Solarized Dark、Tomorrow Night、Dark、GitHub Dark、Tokyo Night、Ayu Mirage、Ros Pine、Night Owl、Cyberpunk 等；除 studio-dark 外每套给出 `--surface/--panel/--panel-strong/--text/--muted/--faint/--accent/--danger/--line/--control`）。
- `theme.rs`：`mod palettes; pub(super) use palettes::BUILT_IN_THEMES;`
- `ui.rs`：启动时用 `BUILT_IN_THEMES` 填充 `ui.themes`，所选主题由偏好 `themeId` 恢复（校验存在性，否则回退默认）；`refresh_appearance` 输出所选主题 tokens 并叠加 accentOverride。
- 工具栏新增 `Theme` 按钮，点击循环切换主题（`cycleTheme` → `set_theme` → 持久化 `themeId`）。

### 4. 单实例运行 + 多开开关
- `player/mod.rs`：
  - `acquire_single_instance(media)`（Windows）：`CreateMutexW("Local\\OpenPlayerSingleInstance{smoke profile}")`；已存在则等待并查找 `WINDOW_TITLE` 窗口，把新启动传入的文件路径追加到 `pending-open.txt`，还原并前置已有窗口，然后退出；否则清理残留 pending 文件并继续启动。
  - `take_pending_open_paths()`：读取并删除 `pending-open.txt`，返回路径列表。
  - `run_player()` 在 `update_smoke` 为空且未允许 `MultipleInstances` 时执行单实例检查。
- `player_view/opening.rs`：新增 `start_pending_open_poll`，每 350ms 轮询 `take_pending_open_paths()`，有文件则 `open_files(FileRequest::start(paths), false)`。
- `player_view.rs`：新增 `_pending_open_poll: Option<Task<()>>` 字段，构造时置 None，初始化时调用 `start_pending_open_poll(cx)`。
- 设置：偏好 `ALLOW_MULTIPLE_INSTANCES`（「允许多开」，下次启动生效）；`preferences.rs` 直接读 redb 判断；`settings.rs` 新增开关与说明。

### 5. 歌词/专辑封面与音乐图标界面
- `player_view.rs`：
  - 新增常量 `AUDIO_BAR_MAX_HEIGHT = 79.`，音频柱状图区域固定高度并新增 `music` 图标，避免标题/信息上下跳动。
  - 新增 `music_cover_caption(&self)`：当 `ui.music_cover`（正在播放音频且 mpv 选中内嵌专辑封面轨）且非迷你模式时，在封面上居中叠加圆角半透明卡片：`music` 图标 + 曲名 + `CODEC · 当前时间 / 总时长`。
- `theme/icon-paths.json` 新增 `music` 图标路径；`native-icon-paths.json` 新增 `palette`、`shuffle`、`autoplayNext`、`tv`。
- `controller.rs::selected_albumart_present` 判定封面存在。

### 6. 标题栏置顶（Pin）按钮
- `player_view.rs` 标题栏操作区（最小化按钮左侧）新增图钉按钮，点击 `toggle_topmost`，置顶时用 `accent_muted` 高亮，tooltip 为 `controls.pinWindow` / `controls.unpinWindow`；标题栏动作区可用宽度由 `宽度 - 184` 调整为 `宽度 - 222`。
- 语言包新增 `pinWindow`/`unpinWindow`。

### 7. 跨平台构建脚本
- `apps/desktop/native/build.rs`：由 `#[cfg(windows)]` 改为按目标 OS (`CARGO_CFG_TARGET_OS == "windows"`) 决定是否嵌入 Windows 资源；非 Windows 宿主交叉编译时新增 `compile_with_windres()`，依次尝试 `RC`、`RC_<target>`、`<target>-windres`、`x86_64-w64-mingw32-windres`、`windres`，用 `-O coff -i <rc> -o <obj>` 编译并通过 `cargo:rustc-link-arg` 链接。
- `vendor/native`（空目录）——本地 libmpv 还原占位。

### 8. 测试
- `controller/tests.rs`：新增随机/历史回退/目录展开/自动连播等约 220 行测试。
- `crates/openplayer-core`、`openplayer-storage` 测试同步更新。

## 二、改动文件清单（25 个）
| 文件 | 增/改行数 | 类型 |
|---|---|---|
| apps/desktop/native/build.rs | 63 | 构建 |
| apps/desktop/native/src/player/controller.rs | +364 | 逻辑 |
| apps/desktop/native/src/player/controller/preferences.rs | +21 | 偏好 |
| apps/desktop/native/src/player/controller/tests.rs | +219 | 测试 |
| apps/desktop/native/src/player/controller/ui.rs | +245 | 逻辑 |
| apps/desktop/native/src/player/locale/en-US.json | 36 | 语言 |
| apps/desktop/native/src/player/locale/zh-CN.json | 36 | 语言 |
| apps/desktop/native/src/player/mod.rs | +90 | 单实例 |
| apps/desktop/native/src/player/player_view.rs | +67 | 界面 |
| apps/desktop/native/src/player/player_view/control/tools.rs | 2 | 诊断 |
| apps/desktop/native/src/player/player_view/opening.rs | +18 | 单实例 |
| apps/desktop/native/src/player/player_view/plugins/playback_controls.rs | +5 | 布局桥接 |
| apps/desktop/native/src/player/settings.rs | +115 | 设置界面 |
| apps/desktop/native/src/player/theme.rs | +2 | 主题 |
| apps/desktop/native/src/player/theme/icon-paths.json | 5 | 图标 |
| apps/desktop/native/src/player/theme/native-icon-paths.json | 14 | 图标 |
| apps/desktop/native/src/player/theme/palettes.rs | +529（新） | 主题 |
| apps/desktop/native/src/player/toolbar.rs | +256 | 播放栏 |
| apps/desktop/native/src/player/tv_channels.rs | +88（新） | TV 列表 |
| apps/desktop/native/src/player/ui_state.rs | +7 | 状态 |
| crates/openplayer-core/src/lib.rs | +38 | 核心 |
| crates/openplayer-storage/src/playback_store.rs | +17 | 存储 |
| crates/openplayer-storage/src/playback_store/helpers/network.rs | 2 | 存储 |
| crates/openplayer-storage/src/playback_store/helpers/settings.rs | +9 | 存储 |
| crates/openplayer-storage/src/playback_store/tests.rs | +6 | 测试 |


## 五、升级至 v3.10.5（2026-12-29）

### 1. 分支与提交
- `a869515` OpenPlayer 3.10.5 官方源码（tag `up3105`，分支 `up3105`）
- `5c8d467` Custom modifications on 3.2.2（cherry-pick 自 `c61534b`，手工解决冲突）
- `f0a84ee` Retry transient plugin market requests and document the fix（cherry-pick 自 `6b0fcfd`）
- `7c0da07` Adapt custom port to 3.10.5 unified toolbar order and settings
- 当前分支 `upgrade-3.10.5` 即 **3.10.5 + 全部自定义改动**

### 2. 与 3.8.1 移植的主要差异
- **播放栏顺序统一**：3.9.0 起上游把播放栏/右键菜单改为统一的 `Order`（`settings/layout_editor.rs`），按 `ControlPosition` 分组编辑，原生按钮与插件按钮共用同一套排序偏好 `TOOLBAR_ORDER`。自定义版放弃独立的 `NATIVE_PLAYBACK_CONTROLS_ORDER` 编辑器，改为：
  - 首次启动时把旧 `nativePlaybackControlsOrder` 迁移到 `TOOLBAR_ORDER`；
  - `controller.native_playback_control_order()` 从 `ui.toolbar_order` 派生；
  - `moveNativePlaybackControl` 动作改为调用 `Order::moved` 更新 `TOOLBAR_ORDER`，保持兼容；
  - 4 个自定义按钮（`Shuffle/AutoplayNext/Theme/Tv`）随 `NativePlaybackControl::ALL` 自动出现在 3.10.5 新版布局编辑器与预览中。
- **设置页**：3.10.5 设置页已模块化为 `settings/entries.rs` 等，采用上游完整实现；仅在 `settings/entries.rs` 补入 `recursiveFolders`、`allowMultipleInstances` 两个播放开关，并在 9 个语言包补齐对应标题与说明键。
- **工具栏布局**：采用上游 `PlaybackToolbarLayout::new` 与 `Order` 驱动的溢出逻辑（含 `inline_on_compact`），保留 4 个自定义按钮、自定义 `priority` 不再需要；`toolbar.rs` 测试沿用上游断言并扩展自定义按钮用例，共 10 项全部通过。
- **语言包 / 图标**：以 3.10.5 官方语言包为基础补齐 16 个自定义控件/菜单键与 4 个设置键；`native-icon-paths.json` 补齐自定义 `palette`、`shuffle`、`autoplayNext`、`tv` 四个图标路径（提交 `7ce2ede`，此前仅补了 `palette`，导致随机/自动连播/电视按钮无图标）。
- **冲突自动合并核对**：`controller.rs`（历史回退、目录展开、随机/连播、tv 列表、单实例与多开开关）、`mod.rs`（命名互斥量与 `pending-open.txt`）、`player_view.rs`（封面叠加层、置顶按钮、音频波形固定高度）、`menu.rs`（`ITEMS` 表加入 5 个自定义菜单项）、`theme/catalog.rs` 与 `theme/palettes.rs`（30 套配色）、`crates/openplayer-storage`（`rtp/udp` 与偏好）、`build.rs`（跨平台 windres）均完整保留。
- 修复 cherry-pick 在 `mod.rs` 中重新引入的 `take_pending_open_paths()` 缺少右花括号问题。

### 3. 环境、构建与产物
- Rust 1.101.0 `x86_64-pc-windows-gnu`（USTC 镜像，含 clippy/rustfmt）；其余工具链同第三节（w64devkit 2.12.1、fxc.exe、libmpv v0.42.0，Windows 版播放库与 3.10.5 要求一致未变）
- 构建命令同第三节，`rust-toolchain.toml` 已由上游升为 1.101.0
- 产物：`target/release/openplayer-desktop.exe`，101,711,529 字节，SHA-256 `62f9bf747681b8557e2553455af047f0f9280e0d2bce76c6cc30443f3d4b2851`，版本 3.10.5，0 warnings
- 已部署到 `app\openPlayer\openplayer-desktop.exe` 与 `dist\openplayer-desktop.exe`；`libmpv-2.dll` 与 `offline-plugins` 保持不变；3.8.1 自定义版备份于 `app\_backup\2026-12-29\openplayer-desktop-3.8.1-custom.exe`（SHA-256 `d8a4fd40…b077fe`）

### 4. 验证
- 单元测试：`toolbar::tests`、`theme::catalog::tests`、`settings::layout_editor::tests` 共 10 项通过；`openplayer-plugin-runtime` 的 `market` 测试通过。
- 实机验证（截图核对）：
  - 3.10.5 新版设置窗口与「播放栏布局」预览/自定义编辑器正常显示 4 个自定义按钮；
  - 「播放」页显示「包含子目录」（已启用）和「允许多开」开关；
  - 「插件中心」显示 17 个插件全部已安装/已启用、可更新 0；
  - 音乐封面叠加层（`music` 图标 + 曲名 + `PCM_S16LE · 当前/总时长`）、标题栏 Pin 按钮、自定义播放栏按钮均正常；
  - 单实例：第二次启动 301ms 内退出并转发文件，主实例继续运行。

### 5. 2026-12-29 图标修复
- 发现播放栏「随机播放」「自动连播」「电视列表」按钮图标空白：合并 3.10.5 时 `theme/native-icon-paths.json` 只补回了 `palette`，遗漏 `shuffle`、`autoplayNext`、`tv` 三个自定义字形。
- 从 3.8.1 自定义版恢复三个字形路径并重新编译、部署；产物 101,711,529 字节，SHA-256 `66a69dc0780728309ebed378df775cca56c25ab6e6c3f1077ddd3908462597dd`；截图验证播放栏图标正常显示。


## 六、升级至 v4.0.0（2026-12-30）

### 1. 分支与提交
- `f3c0d60` OpenPlayer 4.0.0 官方源码（tag 与分支 `up400`，其 tree 与 GitHub 上游 `AreChen/OpenPlayer` 的 `v4.0.0` 标签 `7070b32d` 完全一致）
- `97fcfba` Custom modifications on 4.0.0（来源 `OpenPlayer-custom-4.0.0-src.zip`，相对官方 4.0.0 共 34 个文件差异）
- `5a33f98` Re-apply market retry fix on 4.0.0 and restore custom change log（cherry-pick 自 `f0a84ee`，并取回 zip 中缺失的 `CUSTOM_CHANGES.md`）
- `1387351` Default Windows local media access to full access (OpenPlayer-custom)（见第 4 节）
- 当前分支 `upgrade-4.0.0` 即 **4.0.0 + 全部自定义改动**（相对 `up400` 共 37 个文件，约 +2200 / -105 行，含本文件）

### 2. 4.0.0 上游主要变化
- 新增 `crates/openplayer-isolation` 本地媒体隔离：Windows 默认用 AppContainer 启动四类工作进程（Preview 预览 / Playback 本地播放 / Export 截图、录制、导出、取音 / Effects 原生画质增强），每个进程放在单进程作业对象中、只继承指定管道句柄，启动双方互验令牌。
- 新增「设置 → 播放 → 媒体安全 → 本地媒体权限」：「沙盒（推荐）」/「完全访问」，偏好键 `windowsMediaAccess`（完全访问值 `full-access-v1`）、首次提示键 `windowsSandboxNotice`；切换后自动重启生效。
- 新增 `docs/architecture/windows-isolation.md`（及中文版）等隔离设计文档与回归测试；其余为上游常规改进。

### 3. 自定义改动沿用情况（与 3.10.5 自定义版一致的功能）
- 播放核心 `crates/openplayer-core/src/lib.rs`：`observe_end_with` 自动连播、循环与随机语义。
- 存储 `crates/openplayer-storage`：`PlaybackSettings` 的 `shuffle`、`autoplay_next`、`recursive_folders`（默认 true）字段；网络流协议新增 `rtp`/`udp`。
- 控制器 `controller.rs` / `controller/ui.rs` / `controller/tests.rs`：播放历史回退、当前目录（可递归）展开连播、随机下一首、内置 TV 频道列表、`toggleShuffle`/`toggleAutoplayNext`/`toggleRecursiveFolders`/`openTvList`/`cycleTheme`/`moveNativePlaybackControl` 等命令、播放速度 3.0x、主题切换。
- 偏好 `controller/preferences.rs`：`themeId`、`nativePlaybackControlsOrder`（向 `TOOLBAR_ORDER` 迁移）、`allowMultipleInstances`、`pending-open.txt`。
- 界面：`player_view.rs`（音乐封面叠加层、音频波形固定高度、标题栏置顶按钮）、`toolbar.rs`（随机 / 自动连播 / 主题 / 电视 4 个自定义按钮与布局）、`menu.rs`（5 个自定义菜单项）、`theme/catalog.rs` + `theme/palettes.rs`（30 套配色）、`theme/native-icon-paths.json`（45 项，含 `palette`/`shuffle`/`autoplayNext`/`tv`，来自 `7ce2ede`）、`tv_channels.rs`（83 个 RTP 频道）。
- 设置页 `settings/entries.rs` 补入「包含子目录」（`recursiveFolders`）与「允许多开」（`allowMultipleInstances`）两个播放开关；9 个语言包补齐自定义键；`build.rs` 保留跨平台 windres。
- 插件市场瞬时失败重试（`5a33f98` cherry-pick）。

### 4. Windows 默认本地媒体权限改为「完全访问」（2026-12-30）
- **现象**：4.0.0（官方解包 exe 与自定义版一致）在默认沙盒下打开本地文件报「无法启动沙盒播放，文件未打开。」，日志 `Could not initialize isolated playback: failed to fill whole buffer`。
- **根因**：沙盒 worker 是 AppContainer 进程，需按路径加载程序目录下的 `openplayer-desktop.exe` 与 `libmpv-2.dll`。`C:/` 与 `C:/Users` 授予了 `BUILTIN\Users` 遍历权限，但 `C:/Users/<用户>` 的 DACL 只有 SYSTEM、Administrators 与用户本人，没有 `ALL APPLICATION PACKAGES` 也没有角色 SID 的遍历权限；AppContainer 在用户目录这一级即被拒绝，进程在进入 `main` 之前就以 `0xC0000022`（STATUS_ACCESS_DENIED）退出。上游 `allow_image()` 只给 exe 与 `libmpv` 文件本身加 ACE，不覆盖祖先目录遍历。官方默认安装到 `%LOCALAPPDATA%\Programs\OpenPlayer`，同样位于用户目录下，因此本机必然失败（官方安装包脚本也未对目录做授权）。
- **验证实验**：把角色 SID 的遍历 ACE 加到测试目录及其祖先时，`SetSecurityInfo`/`SetNamedSecurityInfo` 对已有大量子项的目录（如 `Downloads`、`C:/Users/ralf`）会长时间卡住（`icacls` 亦同），不适合放进启动路径。
- **改动**（`apps/desktop/native/src/player/controller/access.rs`）：
  - Windows 下偏好键 `windowsMediaAccess` 缺失时默认 `AccessMode::FullAccess`；
  - 在设置中显式选择沙盒写入 `sandbox-v1`，选择完全访问写入 `full-access-v1`；无法识别的值仍回退沙盒；
  - Linux/macOS 及其他平台默认仍为沙盒；相应更新 3 项单元测试。
- **说明**：完全访问仍保留进程分离、作业限制、句柄筛选、超时与插件授权；如将程序装到 `C:/Program Files\OpenPlayer` 一类具备 `ALL APPLICATION PACKAGES` 遍历权限的目录（需管理员），可在设置中切回沙盒（本机未验证）。

### 5. 环境、构建与产物
- 工具链同第五节：Rust 1.101.0 `x86_64-pc-windows-gnu`、w64devkit 2.12.1、fxc.exe（Windows SDK 10.0.26100.1）、libmpv v0.42.0（Windows 版 `libmpv-2.dll` 未变）。
- 构建命令：`cargo build --release -p openplayer-desktop`，0 warnings（日志 `logs/build400_full_access.log`）。
- 产物：`target/release/openplayer-desktop.exe`，102,435,923 字节，SHA-256 `2a51dc3dc68cafde41015fe404829c86f4d982a414bb0a5f671e2b280b1c1a67`，版本 4.0.0。
- 已部署到 `app\openPlayer\openplayer-desktop.exe` 与 `dist\openplayer-desktop.exe`；`libmpv-2.dll`、`offline-plugins` 保持不变；3.10.5 自定义版备份于 `app\_backup\2026-12-30\openplayer-desktop-3.10.5-custom.exe`（SHA-256 `66a69dc0780728309ebed378df775cca56c25ab6e6c3f1077ddd3908462597dd`）。

### 6. 验证
- 单元测试（`access::tests`、`toolbar::tests`、`theme::catalog::tests`、`settings::layout_editor::tests`、`controller::tests` 过滤运行）：34 passed，4 failed；3 项 `access::tests` 全部通过。4 项既有本地播放测试（`first_local_file_preloads_paused_and_attaches_only_once`、`headless_session_switches_seeks_stops_and_reopens`、`late_subtitle_discovery_keeps_manual_selection_and_cancels_on_stop`、`local_video_loops_without_polling_and_only_reports_automatic_wraps`）仍以 `failed to fill whole buffer` 失败，原因是测试进程自身在用户目录下以默认沙盒启动 worker，与自定义改动无关。
- 实机验证（截图核对）：
  - 全新 smoke profile、不写任何偏好直接启动：默认以完全访问运行（主进程 + worker 两个进程），打开 20 秒测试音频 `test_tone.wav` 成功播放（00:11 / 00:20）并写入播放历史；
  - 播放栏图标完整：列表、停止、播放、循环、随机、自动连播、主题、电视、音量、1x、字幕 H、CC、播放列表、全屏；
  - 「设置 → 播放」显示「包含子目录」（默认开）、「允许多开」（切换后写回设置，已恢复为关）、播放栏布局「自定义」；
  - 「媒体安全 → 本地媒体权限」显示「完全访问」及警示文字，下拉可选「沙盒（推荐）/ 完全访问」；选择沙盒后显示「当前为完全访问，重启后恢复沙盒。」并写入 `sandbox-v1`；
  - 部署目录 `app\openPlayer` 以真实用户配置启动（原 3.10.5 配置与历史），成功播放 `test_tone.wav`（00:11 / 00:20），原有主题与窄窗口布局保留。
- 此前已确认默认沙盒下的失败在官方 4.0.0 exe 上同样复现（`0xC0000022`）。


## 七、插件化重构（2026-12-31）

- 分支与提交：`eeab300` Move custom themes, TV channels and toolbar buttons into plugins（`upgrade-4.0.0`，基于 `32025fb`）

按用户选定的「2+1 组合」：fork 增加通用插件宿主能力（2），并把 30 套主题、83 频道电视列表与 4 个自定义播放栏按钮改为插件包（1），宿主不再长期背着这些界面定制；**本节取代第一节第 2、3 小节以及工具栏/菜单/主题图标相关的内置实现**（随机、自动连播、目录递归连播、历史回退等播放核心逻辑仍在宿主）。

### 1. 插件 SDK 与宿主动作
- `crates/openplayer-plugin-sdk/src/manifest.rs`
  - `Permission` 新增 `playerCommand`；`HostAction` 新增：
    - `OpenStream { url }`（权限 `openStream`）：`stream_url()` 校验长度 ≤ 4096、无控制字符、前缀为 `rtp://` / `udp://` / `http://` / `https://`；
    - `PlayerCommand { action }`（权限 `playerCommand`）：动作名 1–64 个 ASCII 字母数字或 `-`。
  - 权限映射：`OpenStreamDialog | OpenStream` → `OpenStream`，`PlayerCommand` → `PlayerCommand`；新增 2 项清单校验单元测试。
- `crates/openplayer-plugin-sdk/src/view.rs`：`ViewCommand::PlayStream` 改用 `stream_url()`，因此 Wasm 插件视图可直接播放 `rtp://` / `udp://` 流（原仅 HTTP(S)）。
- 宿主派发：
  - `apps/desktop/native/src/player/player_view/plugins.rs`：`apply_plugin_action` 新增 `OpenStream{url}` → `submitStream`；`PlayerCommand{action}` 经固定白名单转为播放器命令：`toggleShuffle`、`toggleAutoplayNext`、`toggleRecursiveFolders`、`cycleTheme`，其余报错；
  - `.../plugins/playback_controls.rs`：单动作的 `PlayerCommand` 插件（以及 `OpenView`）可作 `direct_action` 直接点击，不进二级菜单；
  - `.../plugins/views.rs`：Wasm `ViewCommand::PlayStream` 使用同一 `stream_url` 校验；
  - `.../plugins/settings.rs` + 9 个 locale：新增 `plugins.playerCommand` 权限说明文案；删除旧宿主按钮专用键（`controls.shuffle*`/`autoplayNext*`/`theme`/`tvList`、`contextMenu` 的 5 个自定义项、`iconNames` 的 `shuffle`/`autoplayNext` 等）。

### 2. 宿主精简（迁出到插件）
- 删除 `apps/desktop/native/src/player/theme/palettes.rs`（30 套配色，已导出到 `custom-plugins/palettes.json`）与 `apps/desktop/native/src/player/tv_channels.rs`（83 个 RTP 频道，已移入 `custom-plugins/tv`），移除 `theme.rs` / `mod.rs` 中的模块引用。
- `controller.rs` 删除 `open_tv_list`；`controller/ui.rs` 删除 `openTvList` 命令与 `BUILT_IN_THEMES` 分支（`refresh_appearance` 回到上游 `catalog::tokens(&active.bundle)`）；`replace_themes` 增加旧短主题 id 迁移：保存的 `dracula` 等无点 id 会自动匹配 `*.dracula`。
- `toolbar.rs`：`NativePlaybackControl` 15 → 上游 11 项（`Shuffle`/`AutoplayNext`/`Theme`/`Tv` 移除，改由插件按钮提供）；`inline_on_compact` 保留 `Previous|Next` 调整；`toolbar.rs` 测试补充 `Next` 时间轴断言。
- `menu.rs`、`theme/catalog.rs`、`theme/native-icon-paths.json` 恢复上游（移除 `palette`/`shuffle`/`autoplayNext`/`tv` 4 个自定义字形）；`settings/layout_editor.rs` 只保留窄窗预览 `previous/next` 调整；`controller/tests.rs` 移除 5 个自定义菜单项断言，保留随机/自动连播/历史回退测试。
- 仍保留在宿主的自定义：播放核心（随机、自动连播、目录递归展开、历史回退、3.0x 倍速）、单实例与多开开关、标题栏置顶、音乐封面叠加与波形固定高度、Windows 默认完全访问、`recursiveFolders`/`allowMultipleInstances` 设置开关、市场瞬时失败重试、`build.rs` 跨平台 windres。

### 3. 自定义插件包（`custom-plugins/`）
- `build.py` 一键生成 34 个包到 `custom-plugins/dist/`（`python build.py`，无需编译；`tv` 需先 `cargo build --release --target wasm32-unknown-unknown`）：
  - `org.openplayer.custom.shuffle` / `.autoplay` / `.theme`：纯清单插件，`permissions: ["playerCommand"]`，单动作 `playerCommand`，`playbackControl { icon: "plugin", defaultVisible: true }`；
  - `org.openplayer.custom.tv`：Wasm 插件（`runtime: "wasm"`，权限 `nativeView`, `openStream`），点击按钮打开侧栏视图列出 83 个频道，点击频道经 `ViewCommand::PlayStream` 播放；
  - `org.openplayer.custom.theme.<旧id>` ×30：静态主题包（`runtime: "theme"`，`minimumHostVersion: 3.7.0`），`theme.json` 的 `colors` 由 `palettes.json` 生成（`rgba()` 已转 `#RRGGBBAA`）。
- 图标为 24×24 描边路径，按宿主 `valid_icon_path` 规则在命令字母与数字之间加空格。
- 插件启用键：`nativePluginEnablement` 的键不是纯插件 id，而是 `Package::identity` 生成的 approval key `<id>@<sha256(manifest.to_json() + "\0" + module [+ sha256(skill)])>`；写入纯 id 不会生效。`custom-plugins/README.md` 与部署目录 `offline-plugins/custom/说明.txt` 均已说明。

### 4. 构建、测试与验证
- 构建：`cargo build --release -p openplayer-desktop`，0 warnings（日志 `logs/build400_plugins2.log`）；本轮 `rust-setup` 工具链目录已被清理，gpui D3D11 着色器通过 `GPUI_SHADERS_DIR=target/release/build/gpui-fast-d3d11/<hash>/out` 复用上次成功构建生成的 32 个 `.cso`，无需 `fxc.exe` 重新编译。
- 产物：`target/release/openplayer-desktop.exe`，102,733,144 字节，SHA-256 `282cac8ebdd9087758e2a9e590ad0027591937d5ab4d50265ad2f5c9f3ae239b`。
- 单元测试：SDK `cargo test --release -p openplayer-plugin-sdk --lib` 24 passed（含新增 2 项）；宿主 `cargo test --release -p openplayer-desktop --lib` 按模块过滤运行：`toolbar::` 6 passed、`theme::catalog::` 2 passed、`settings::layout_editor::` 2 passed、`access::` 3 passed、`playback_controls::` 3 passed、`controller::tests::` 21 passed / 4 failed（4 项为既有沙盒本地播放测试 `failed to fill whole buffer`，与第六节记录一致，与本次改动无关）。
- 插件装载：测试 profile `dev.openplayer.gpui-smoke-op400p` 与真实 profile `dev.openplayer.app` 均安装 34 个包；`PluginRegistry::load` 无任何诊断，51 个 approval key（真实 profile：原 17 个官方插件 + 34 个自定义）全部启用；4 个按钮包清单核对 `playbackControl` 与动作命令正确。
- 实机界面：本轮测试期间 Windows 会话被锁屏（`LockApp.exe` 运行中、桌面输入不可达，18:17 起），**播放栏 4 个新按钮的肉眼/点击验证未在锁屏期间完成**；已部署到 `app\openPlayer` 与真实 profile，解锁启动即可确认（如异常再排查）。

## 八、迁移到 v4.1.0 基线（2026-12-31）

用户指出插件化应基于当时最新的上游 v4.1.0；于是从上游 `v4.1.0` 另开分支 `upgrade-4.1.0`（保留 `upgrade-4.0.0` 作回退），把 4.0.0 以来的 6 个自定义提交整体重放到 4.1.0。

### 1. 分支与提交
- 上游：`a7751f5` OpenPlayer v4.1.0（本地标签 `refs/tags/up410`；与 v4.0.0 的 tree 差异 100 个文件）。
- `upgrade-4.1.0` 重放后的提交（相对 `a7751f5` 共 79 个文件，+2521 / -95）：
  - `41d5456` Custom modifications on 4.0.0（34 个文件；唯一冲突 `apps/desktop/native/build.rs`：保留 4.1.0 的 macOS arm64 `apple.m` 构建段，同时保留本 fork 按目标 OS 判断以支持跨平台 windres）
  - `d77c4be` Re-apply market retry fix on 4.0.0 and restore custom change log
  - `492a533` Default Windows local media access to full access
  - `2f653a1` Document OpenPlayer-custom 4.0.0 upgrade and full-access default
  - `bf5d5bb` Move custom themes, TV channels and toolbar buttons into plugins（插件化重构，零冲突）
  - `6d711ed` Document the 4.0.0 pluginization refactor
- 冲突检查：逐个核对 `refs/tags/up400..refs/tags/up410` 与本地改动的 15 个重叠文件（`build.rs`、`controller.rs`、`controller/tests.rs`、`controller/ui.rs`、`mod.rs`、`player_view.rs`、9 个 locale），并确认没有把 4.1.0 上游改动误回退为 4.0.0 版本（无此类文件）。9 个 locale 均为有效 JSON，相对 4.1.0 只新增 12 个自定义键、未改动或删除上游键。
- 4.1.0 上游对插件系统本身几乎零改动：`openplayer-plugin-sdk` 与 `openplayer-plugin-runtime` 无变化，`plugins/` 下只有 `capture.rs`、`studio.rs` 小改；因此 `PlayerCommand` / `OpenStream` 扩展、34 个自定义包与真实配置中 51 个 approval key 均原样沿用（`list_keys` 复核 51 键、34 个自定义插件目录、0 诊断）。

### 2. 4.1.0 带来的上游改进
Windows 4K 内存约 -40%（`0fcdb42`）、Linux PipeWire/隔离渲染、Apple Silicon 隔离播放加速、媒体浏览器搜索/封面、AI 字幕跟随、录制修复、Ctrl+Shift+P 性能面板等（详见上游 v4.1.0 release notes）。本 fork 的宿主自定义、SDK 扩展、插件包、35 个离线插件文件全部保留。

### 3. 构建环境修复与编译
- 4.1.0 改动触发 `windows-sys` 等依赖重编，而之前缺失的 `rust-setup` 工具链使构建暴露两个问题：`embed-resource` 找不到 `windres`（`NotAttempted("windres")`），以及 `windows_x86_64_gnu` 导入库生成需要 `dlltool`（`program not found`）。
- 处理：重新下载 `w64devkit-x64-2.12.1.7z.exe`（GitHub 直连较慢，改用 gh-proxy 分段并行下载）解压到 `C://Users//ralf//Downloads//toolchain//devkit//w64devkit`，把其 `bin` 加入 `PATH`；该版本只带 `libgcc.a` 而无 `libgcc_eh.a`，用其 `ar.exe` 建了一个空的 `lib/gcc/x86_64-w64-mingw32/16.2.0/libgcc_eh.a` 以满足 rustc 的 `-lgcc_eh`。着色器仍复用 `GPUI_SHADERS_DIR=target/release/build/gpui-fast-d3d11/5fc783242eb469b0/out` 的 32 个 `.cso`。
- 编译：`cargo build --release -p openplayer-desktop`，EXIT=0，0 warnings（`logs/build410.log`）；产物 `target/release/openplayer-desktop.exe`，102,736,436 字节，SHA-256 `6286fbdd644b93f01961237abbb05d4c752c8b47a6f53201d4c0db388594a157`，版本 4.1.0。

### 4. 测试与验证
- SDK：`cargo test --release -p openplayer-plugin-sdk --lib` 24 passed。
- 宿主：`toolbar::` 6 passed、`theme::catalog::` 2 passed、`settings::layout_editor::` 2 passed、`access::` 3 passed、`playback_controls::` 3 passed、`controller::tests::` 22 passed / 4 failed（4 项既有沙盒本地播放测试，`failed to fill whole buffer`，与 4.0.0 时一致，与本次改动无关）。注意运行宿主机测试需把 `vendor/native/mpv/windows-x64` 加入 `PATH`，否则测试 exe 以 `0xc0000135 STATUS_DLL_NOT_FOUND` 退出。
- 实机：测试 profile `op400p` 启动 4.1.0 exe，主进程 + worker 正常驻留，日志显示 D3D11 适配器与 swap chain 已附着、默认完全访问生效；Windows 桌面仍处于锁屏（`LockApp.exe`），PrintWindow 只能取到旧缓存帧，无法做界面点击/目视验证，解锁后启动部署版确认。
- 部署：原 4.0.0 插件化版 exe（SHA-256 `282cac8e…239b`）备份于 `app\_backup\2026-12-31\openplayer-desktop-4.0.0-pluginized.exe`；新 exe 部署到 `app\openPlayer\openplayer-desktop.exe` 与仓库 `dist\openplayer-desktop.exe`；`offline-plugins\custom\`（34 包 + 说明）原样保留。真实配置 `openplayer-settings.redb` 无需改动（approval key 不变）。
- 注：`app\_backup` 目录在本次会话期间再次被外部清空（早前恢复的 4.0.0 自定义版与旧日志一并消失，原因未明），已重建并放入上述备份；`OpenPlayer-custom-backup` 中的全分支 bundle 也再次消失，已随本次文档提交重建。

### 5. 推送与备份
- GitHub：fork `yiutyi/OpenPlayer` 默认分支切换为 `upgrade-4.1.0`，远端已同步完整重放历史（`a7751f5` 上游 4.1.0 → 6 个重放提交 → 文档提交）；`upgrade-4.0.0` 保留在 `0f6c76b`。`git push` 首次因 schannel 握手/空响应失败，改用 GitHub REST 创建分支后重试成功。
- 备份：`OpenPlayer-custom-upgrade-4.1.0-full-2026-12-31.zip`（171.2 MB，内含 exe 校验一致）、`-src-2026-12-31.zip`（33.6 MB）、`OpenPlayer-custom-all-branches-2026-12-31.bundle`（16.7 MB，含 `upgrade-4.1.0` 与 `upgrade-4.0.0`），`README.txt` 已更新。

## 九、迁移到 v4.3.0 并启用插件中心自动更新（2027-01-01）

用户要求把魔改版升级到当时主线 v4.3.0，并补上「插件中心自动更新」这一环。

### 1. 分支与上游整合
- 上游：`b2ffd66f` OpenPlayer v4.3.0（本地标签 `refs/tags/up430`，经 `gh-proxy.com` 拉取，直连 git 通道超时）；中间还拉取了 `refs/tags/up420`（v4.2.0）。
- 新建 `upgrade-4.3.0`（保留 `upgrade-4.1.0` 作回退），把 `upgrade-4.1.0` 相对 `up410` 的净改动以 `git apply -3` 三方合并到 `up430`，共 31 个重叠文件；逐个解决 `controller.rs`、`controller/tests.rs`、`controller/ui.rs`、`player_view.rs`、`ui_state.rs`、`crates/openplayer-core/src/lib.rs` 中的冲突块。
- 上游 4.2+ 已把**队列随机顺序、上一首历史、`through`/`off` 播放模式**纳入核心队列（`crates/openplayer-core/src/queue.rs`），因此废弃本 fork 4.0/4.1 的旧实现（`play_history`、`shuffle_target`、`random_other_index`、`eof_target` 旧签名、重复的 `toggleShuffle` 匹配臂、`autoplay_next` 存储字段与 `Repeat` 扩展），保留并适配自定义部分：
  - 「包含子目录」的目录递归展开（`recursive_folders`）；
  - 单个文件在 `Repeat::Through` 下播完时按当前文件夹顺序继续（`eof_target`）；
  - 插件按钮 `toggleAutoplayNext` 改为切换上游 loop 模式 `through` ↔ `off`（默认 `through` 沿用上游），语义与 4.3 设置页「播放完整列表」一致。
- 宿主侧自定义大幅收敛：相对 `up430` 仅剩 `build.rs`（跨平台 windres）、`toolbar.rs` compact 内联下一首、`settings/layout_editor.rs` narrow 预览、插件宿主动作派发（`PlayerCommand`/`OpenStream`）、`controller` 的递归目录/EOF 文件夹续播、`access.rs` 默认完全访问、离线插件目录/文档等少量文件；`crates/openplayer-core/src/lib.rs` 与 `playback_store` 的重复字段已回退上游。

### 2. 插件中心自动更新
- 34 个自定义包清单统一升到 `4.0.1`，新增 `repository: {owner: "yiutyi", name: "OpenPlayer", manifest: "<name>.opplugin.json"}`，`minimumHostVersion` 固定为 `4.0.0`；`custom-plugins/build.py` 同时输出 `custom-plugins/dist/` 的 `.opplugin` 与 `dist/release/` 的 65 个松散发布资产（34 个 `.opplugin.json` + 30 个 `.optheme` + 1 个 `custom-tv.wasm`）。
- `custom-plugins/publish.py` 用 GitHub Releases API 创建/更新 tag `v4.0.1`，上传并校验 65 个资产；发布地址 `https://github.com/yiutyi/OpenPlayer/releases/tag/v4.0.1`。宿主按「release tag == manifest version 且版本更新」筛选候选，因此后续升级只需改 `VERSION`、运行 `build.py` 与 `publish.py`，**无需重编 exe**。
- 宿主配套两处修复：`apps/desktop/native/src/player/player_view/plugins/updates.rs` 在应用内更新安装后把旧 approval key 的启用状态迁移到新内容 key（否则更新后插件会被禁用）；`crates/openplayer-plugin-runtime/src/updates.rs` 下载增加 4 次重试、总超时 20s→45s，`crates/openplayer-updater/src/lib.rs` 连接超时 8s→20s，以适应较慢的跨境 GitHub 路由。
- 端到端验证：构造模拟 4.0.0 旧包（`custom-shuffle` / `custom-tv` / `theme-dracula`），调用宿主 `check_for_updates` + `install_update` 实测从 `v4.0.1` 拉下清单与模块并成功安装为 4.0.1；65 个本地发布资产与 GitHub Release 的名称/字节数逐一一致，`dist/*.opplugin` 内清单与发布资产逐字节一致。

### 3. 编译、测试与部署
- 编译：`cargo build --release -p openplayer-desktop`，EXIT=0，0 warnings（`logs/build430d.log`）；产物 `target/release/openplayer-desktop.exe`，103,920,595 字节，SHA-256 `b97983103bfca24c87289b0127a3219aabca0f6e4ff87d85117c2e6f5cc52550`，版本 4.3.0。工具链与着色器复用 4.1.0 时的 w64devkit 2.12.1 + `GPUI_SHADERS_DIR`。
- 测试：`openplayer-plugin-sdk` / `openplayer-core` / `openplayer-storage` 共 22 passed；`openplayer-plugin-runtime` 23 passed、`openplayer-updater` 16 passed；桌面端库 320 passed / 21 failed / 46 ignored（21 项为沙盒/隔离/视频解码相关环境测试，与自定义改动无关；自定义相关 `toolbar::` 7、`theme::catalog::` 2、`settings::layout_editor::` 2、`controller::access::` 3、`controller::tests::` 26 passed 均通过）。
- 部署：用户此前已把官方 4.3.0 装到 `app\openPlayer\openplayer-desktop.exe`，本次备份为 `app\_backup\2027-01-01\openplayer-desktop-4.3.0-official.exe`（SHA-256 `a949842b…617c`）与配置库 `openplayer-settings.real-backup-20270101.redb`；随后部署 4.3.0 魔改版（SHA-256 `b9798310…2550`）到 `app\openPlayer\` 与仓库 `dist\`，34 个新版 `.opplugin` + 说明同步到两处 `offline-plugins\custom\`。
- 真实配置：重新解包安装 34 个新版插件包，按 `list_keys.exe` 得到的 approval key 重写 `nativePluginEnablement`（清理不带 `@` 的旧键，逐键保留原有启用状态），删除旧版残留键。
- 实机界面验证（桌面解锁后完成）：启动部署版 `app\openPlayer\openplayer-desktop.exe`，打开 `test_tone.wav` 后播放栏出现 4 个自定义插件按钮（自动连播、随机、切换主题、电视频道）；点击「切换主题」背景色立即由 `(27,22,38)` 变为 `(9,19,35)`；点击「随机」左侧上游 shuffle 图标状态随之改变；点击「自动连播」宿主派发通过且按钮响应正常；点击「电视频道」打开侧栏列出 83 个 `rtp://` 频道，点击「4K超清影视」(`rtp://225.1.1.156:5002`) 成功播放组播视频画面。插件中心在线更新已另用模拟 4.0.0 旧包端到端验证。

### 4. 推送与备份
- GitHub：fork `yiutyi/OpenPlayer` 默认分支切换为 `upgrade-4.3.0`，代码提交 `ae6a1bb`（4.3.0 移植 + 插件自动更新）与 `6fd4c85`（下载重试）树一致同步到远端（远端 commit `2e4bc1b`，tree `e98a8dc08a7338d0f791cc5de0d5d0d64a5bd902`，与本地 `HEAD^{tree}` 一致）；`upgrade-4.1.0` 与 `upgrade-4.0.0` 分支保留。
- 备份：新增 2027-01-01 的 full/src zip 与 all-branches bundle，`README.txt` 同步更新。

## 十、迁移到 v4.5.0（2027-01-02）

上游在 2027-01-01 至 01-02 连续发布 v4.4.0 与 v4.5.0（`v4.3.0..v4.5.0` 共 6 个提交、283 个文件、+20,046/−5,214）。按用户确认把魔改版迁到最新的 **v4.5.0**。

### 1. 分支与上游整合
- 上游：`b2a222b`（tag `v4.5.0`，本地标签 `refs/tags/up450`，经 `gh-proxy.com` 拉取）；中间版本 `v4.4.0`（`30b6cf5`）。
- 新建 `upgrade-4.5.0`（从 `upgrade-4.3.0` 的 `3b16873` 分出），直接 `git merge up450`；相对 4.3.0 的 82 个自定义文件中有 27 个与上游改动重叠，实际产生冲突的仅 5 个文件：
  - `apps/desktop/native/src/player/controller/ui.rs`：合并 `preferences` 导入（保留 `ALLOW_MULTIPLE_INSTANCES`、`THEME`，引入上游 `MONITOR_OPACITY`）；主题 `themeId` 迁移与 4.5 性能监视器不透明度初始化并存；保留 4.5 新增的 `restoreQueue` 开关并继续支持自定义 `allowMultipleInstances`。
  - `apps/desktop/native/src/player/controller/tests.rs`：保留自定义「单个文件按当前文件夹续播 + shuffle 历史」测试，同时接纳上游新增的 3 个多选/批量队列测试（`playlist_drop_keeps_an_idle_queue_stopped`、`bulk_queue_edits_refresh_once_without_restarting_playback`、`replacing_the_highlighted_row_respects_pause_and_stop`）。
  - `apps/desktop/native/src/player/mod.rs`：保留自定义单实例互斥守卫（`acquire_single_instance` / `allow_multiple_instances_enabled`），并采用 4.5 更新后的包转发注释（包与资源管理器传参才转向另一窗口）。
  - `apps/desktop/native/src/player/player_view/opening.rs`：保留自定义第二实例文件轮询 `start_pending_open_poll`，并加入上游 4.5 的 `playlist_drop_target` / `playlist_drop_overlay`（播放列表拖放提示）。
  - `docs/releases/v4.3.0.md`：直接采用上游整合后的版本（已包含我们在 4.1/4.3 时期补充的「更快找回上次播放的位置」续播测试章节，不再作为自定义文件）。
- 自动合并附带清理：上游 4.5 已在 `player_view/control/tools.rs` 的状态快照中输出 `shuffle`，移除我方旧的重复 `"shuffle":ui.shuffle` 字段；其余自定义改动（单一实例、`allowMultipleInstances`、递归目录展开、EOF 文件夹续播、`toggleAutoplayNext` 映射 `through ↔ off`、插件 `PlayerCommand`/`OpenStream`/`stream_url`、插件中心更新迁移/重试、音乐封面、紧凑工具栏、默认完全访问、主题目录等）均自动保留。

### 2. 兼容性
- 插件 API 仍为 2 与 3；SDK 3.11/3.12 新增媒体库索引、截图/片段、`MediaSelection`、`MediaMenu` 等能力，与本 fork 的 `PlayerCommand`、`OpenStream`、`stream_url` 并存。
- 34 个自定义插件包（`4.0.1`）**无需重做或重新发布**：全部通过 4.5.0 `openplayer-plugin verify` 校验（34/34 ok）；真实配置的 approval key 与 4.3 一致，启用状态继续有效。
- 4.5 新特性（播放列表多选/整组拖动、命名与启动恢复 `restoreQueue`、失效收藏重关联、资源管理器多选、性能监视器独立不透明度、媒体菜单权限）全部保留；默认 `restoreQueue` 关闭，不影响直接打开文件的优先行为。

### 3. 编译与测试
- 编译：`cargo check --workspace` 通过；`cargo build --release -p openplayer-desktop` EXIT=0、**0 warnings**（`logs/build450d.log`），产物 `target/release/openplayer-desktop.exe` 106,479,532 字节，SHA-256 `495d62e3913657ebaaaf0f5039b2e5b9fb2e93e9eb7b00ec353cb256ce613e90`，`--version` 输出 `OpenPlayer 4.5.0`。
- 核心测试（`openplayer-plugin-sdk` / `openplayer-core` / `openplayer-storage` / `openplayer-plugin-runtime` / `openplayer-updater`）：**173 passed, 0 failed, 6 ignored**（core 17、plugin-runtime 36、plugin-sdk 89、storage 18、updater 13）。
- 桌面端库全量测试：**364 passed / 21 failed / 47 ignored**；21 个失败与 4.3 基线的 21 个环境相关失败**逐项一致**（mpv/隔离/沙盒/视频解码类，非本次改动引入）。自定义相关模块：`toolbar::` 8、`theme::catalog::` 2、`settings::layout_editor::` 2、`controller::access::` 3、`playback_controls::` 3 全部通过；`controller::tests::` 31 passed（较 4.3 的 26 增加上游新测试，5 个环境失败同基线）。

### 4. 部署与备份
- 备份当前 4.3.0 魔改部署：`app\_backup\2027-01-02\openplayer-desktop-4.3.0-custom.exe`、`openplayer-settings-backup-20270102.redb`、`UPDATE-LOG-2027-01-02.md`。（`app\_backup` 目录在本日上午再次被外部清空，本次重新创建；原因仍不明。）
- 部署 4.5.0 魔改版到 `app\openPlayer\openplayer-desktop.exe` 与仓库 `dist\openplayer-desktop.exe`，与 `target/release` 三处 SHA-256 一致（`495d62e3…13e90`）。
- 插件：`offline-plugins\custom\` 内 34 个 `4.0.1` 包保持不变；真实配置 `nativePluginEnablement` 无需改动。

### 5. 实机验证（桌面解锁后完成）
- 部署版 `openplayer-desktop.exe --version` 输出 `OpenPlayer 4.5.0`；启动并加载 `test_tone.wav` 后，窗口中渲染出自定义音频舞台（波形、音乐图标、文件名、`PCM S16LE` 与 `0:11/0:20` 进度），播放栏 4 个自定义插件按钮均可见。
- 点击「随机播放」按钮：上游播放模式状态图标立即由随机交叉箭头变为顺序播放图标（图标区像素变化 368）；点击「自动连播」按钮：状态图标变为列表+播放三角（`toggleAutoplayNext` 切换 `through ↔ off`）；点击「切换主题」按钮：舞台背景色由 `(23,27,36)` 立即变为 `(36,39,58)`，整套配色随之切换；点击「电视频道」按钮：右侧打开「电视频道」侧栏，显示 `1-83 / 83` 个 `rtp://` 频道，点击首项「4K超清影视」(`rtp://225.1.1.156:5002`) 后成功切入组播视频画面。
- 注：验证过程中切换了主题、随机与自动连播状态，用户可按需切回。

### 6. 推送与备份
- GitHub：fork `yiutyi/OpenPlayer` 新建 `upgrade-4.5.0` 分支并切换为默认分支，远端提交 `5de432b09f09e01e45d361165bcb005a427df2ec`（父提交 `b2a222b`，tree `d5397845ae709e65ab017adc1eac4bb12b7268e7` 与本地 `HEAD^{tree}` 一致，82 个文件变更通过 Git Data API 推送）；本地分支已同步到同一提交；`upgrade-4.3.0` / `upgrade-4.1.0` / `upgrade-4.0.0` 保留。
- 备份：`OpenPlayer-custom-upgrade-4.5.0-full-2027-01-02.zip`、`-src-2027-01-02.zip`、`OpenPlayer-custom-all-branches-2027-01-02.bundle`，`README.txt` 同步更新。

### 7. 精简体积重编（2027-01-02，同日）
- 现象：此前一直使用裸 `cargo build --release`（默认 opt-level=3、无 LTO、16 codegen units、不 strip），4.5.0 exe 为 106,479,532 字节（101.55 MiB）。解析 PE：`.text` 53.2 MiB、`.rdata` 10.4 MiB、`.pdata+.xdata` 5.2 MiB、其余节约 0.7 MiB；**文件尾部另有 32.05 MiB 未剥离的 COFF 符号表**（运行时不需要）。
- 改按官方 Windows 打包配置 `apps/desktop/scripts/windows-release.toml`（`opt-level = "s"`、`lto = "thin"`、`codegen-units = 1`、`strip = "symbols"`，保留 unwind）执行：
  `cargo build --release -p openplayer-desktop --bin openplayer-desktop --config apps/desktop/scripts/windows-release.toml`
  编译 EXIT=0、**0 warnings**（日志 `.git/build450slim.log`，耗时约 29 分钟，依赖全量重编）。
- 产物：`target/release/openplayer-desktop.exe` **29,385,728 字节（28.02 MiB，较原版 -72.4%）**，SHA-256 `6c83fc9dfb35e0fa466844d845e73e9cc85c533fbbbd9a79462fed9f9d739b2c`，`--version` 输出 `OpenPlayer 4.5.0`。
- 部署：已替换 `app\openPlayer\openplayer-desktop.exe` 与仓库 `dist\openplayer-desktop.exe`，与 `target/release` 三处 SHA-256 一致；精简前的 4.5.0 exe 备份在 `app\_backup\2027-01-02\openplayer-desktop-4.5.0-unstripped.exe`（及 `-dist.exe`）。
- 实机验证：启动并加载 `test_tone.wav` 正常渲染自定义音频舞台与 4 个插件按钮；点击「切换主题」按钮配色由 `(36,39,58)` 切到下一套主题，证明精简构建下插件宿主正常。验证后已通过配置库把主题恢复为 Ayu Mirage（`(23,27,36)`），播放设置保持 `loopMode=through`、`shuffle=false`，窗口尺寸恢复原状并正常退出。
- 注：功能代码与 `upgrade-4.5.0` 分支提交未变（`885eb8e` + 本次文档说明提交），仅替换构建产物与压缩包。

