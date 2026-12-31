# OpenPlayer-custom plugins

OpenPlayer 4.0.0 / 4.1.0 魔改版把原先直接改宿主的界面功能搬进了插件：

| 包 | 作用 | 宿主动作 |
| --- | --- | --- |
| `custom-shuffle.opplugin` | 播放栏「随机播放」按钮（状态与原生一致） | `playerCommand: toggleShuffle` |
| `custom-autoplay.opplugin` | 播放栏「自动连播当前文件夹」按钮 | `playerCommand: toggleAutoplayNext` |
| `custom-theme.opplugin` | 播放栏「切换主题」按钮（循环所有已安装主题） | `playerCommand: cycleTheme` |
| `custom-tv.opplugin` | 播放栏「电视频道」按钮：Wasm 侧栏列出 83 个 RTP 组播频道，点击即播放 | `openView` + `ViewCommand::PlayStream`（rtp://） |
| `theme-*.opplugin`（30 个） | 30 套内置配色主题（GitHub Light、Dracula、Tokyo Night…） | 静态主题包（`runtime: "theme"`） |

这些包只依赖本 fork 自 OpenPlayer 4.0.0 起新增、4.1.0 继续保留的插件能力：

- `HostAction::PlayerCommand { action }`，权限 `playerCommand`；宿主只允许
  `toggleShuffle`、`toggleAutoplayNext`、`toggleRecursiveFolders`、`cycleTheme`。
- `HostAction::OpenStream { url }`，权限 `openStream`；允许 `rtp://`、`udp://`、
  `http://`、`https://`（供纯清单插件直接打开流）。
- `ViewCommand::PlayStream` 同样接受 `rtp://` / `udp://`（原先只允许 HTTP(S)）。

## 构建

```sh
# 1. 构建电视频道 Wasm 插件（需要 wasm32-unknown-unknown 目标）
cd tv
cargo build --release --target wasm32-unknown-unknown
cd ..

# 2. 生成全部 34 个 .opplugin 到 dist/
python build.py
```

`palettes.json` 保存 30 套配色（从旧宿主的 `theme/palettes.rs` 导出，CSS 变量名已
映射到静态主题的 `colors` 键，`rgba(...)` 已转成 `#RRGGBBAA`）。`build.py`
同时包含 4 个按钮插件的清单与图标路径（24×24 描边路径，满足宿主的
`valid_icon_path` 限制）。

## 安装

把 `dist/*.opplugin` 拖入 OpenPlayer 窗口（设置 → 插件 → 插件中心），
或把包内文件解到用户配置的 `storage/plugins/package-<id>/`（`plugin.opplugin.json`
加 `plugin.wasm` / `plugin.optheme`），并在 `nativePluginEnablement` 偏好里把对应的
**approval key** 设为 `true`。approval key 不是纯插件 id，而是
`<id>@<sha256(manifest.to_json() 字节 + 0x00 + 模块字节 [+ sha256(skill)])>`
（见 `crates/openplayer-plugin-runtime/src/lib.rs` 的 `Package::identity`），
包内容一变键就变，旧键随之失效。主题包安装后在「设置 → 外观」出现；旧的内置主题
id（如 `dracula`）启动时会被自动映射到 `org.openplayer.custom.theme.dracula`。

4.1.0 基线说明：上游 4.1.0 未改动 `crates/openplayer-plugin-sdk` 与
`crates/openplayer-plugin-runtime`（插件目录里只有 `plugins/capture.rs` 与
`plugins/studio.rs` 两处小改），因此现有 34 个包与已写入的 approval key 在
4.1.0 版宿主上原样可用，无需重新生成或重新安装。
