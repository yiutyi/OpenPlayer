# OpenPlayer-custom plugins

OpenPlayer 4.3.0 魔改版把原先直接改宿主的界面功能搬进了插件：

| 包 | 作用 | 宿主动作 |
| --- | --- | --- |
| `custom-shuffle.opplugin` | 播放栏「随机播放」按钮（状态与原生一致） | `playerCommand: toggleShuffle` |
| `custom-autoplay.opplugin` | 播放栏「自动连播」按钮：在「播放完整列表」(through) 与「仅播放当前项」(off) 之间切换；单个文件播完会按当前文件夹（含子目录）顺序继续 | `playerCommand: toggleAutoplayNext` |
| `custom-theme.opplugin` | 播放栏「切换主题」按钮（循环所有已安装主题） | `playerCommand: cycleTheme` |
| `custom-tv.opplugin` | 播放栏「电视频道」按钮：Wasm 侧栏列出 83 个 RTP 组播频道，点击即播放 | `openView` + `ViewCommand::PlayStream`（rtp://） |
| `theme-*.opplugin`（30 个） | 30 套内置配色主题（GitHub Light、Dracula、Tokyo Night…） | 静态主题包（`runtime: "theme"`） |

这些包只依赖本 fork 自 OpenPlayer 4.0.0 起新增、4.3.0 继续保留的插件能力：

- `HostAction::PlayerCommand { action }`，权限 `playerCommand`；宿主只允许
  `toggleShuffle`、`toggleAutoplayNext`、`toggleRecursiveFolders`、`cycleTheme`。
- `HostAction::OpenStream { url }`，权限 `openStream`；允许 `rtp://`、`udp://`、
  `http://`、`https://`（供纯清单插件直接打开流）。
- `ViewCommand::PlayStream` 同样接受 `rtp://` / `udp://`（原先只允许 HTTP(s)）。

## 构建

```sh
# 1. 构建电视频道 Wasm 插件（需要 wasm32-unknown-unknown 目标）
cd tv
cargo build --release --target wasm32-unknown-unknown
cd ..

# 2. 生成全部 34 个 .opplugin 到 dist/，同时把 release 资产写到 dist/release/
python build.py
```

`palettes.json` 保存 30 套配色（从旧宿主的 `theme/palettes.rs` 导出，CSS 变量名已
映射到静态主题的 `colors` 键，`rgba(...)` 已转成 `#RRGGBBAA`）。`build.py`
同时包含 4 个按钮插件的清单与图标路径（24×24 描边路径，满足宿主的
`valid_icon_path` 限制）。

## 安装（首次）

把 `dist/*.opplugin` 拖入 OpenPlayer 窗口（设置 → 插件 → 插件中心），
或把包内文件解到用户配置的 `storage/plugins/package-<id>/`（`plugin.opplugin.json`
加 `plugin.wasm` / `plugin.optheme`），并在 `nativePluginEnablement` 偏好里把对应的
**approval key** 设为 `true`。approval key 不是纯插件 id，而是
`<id>@<sha256(manifest.to_json() 字节 + 0x00 + 模块字节 [+ sha256(skill)])>`
（见 `crates/openplayer-plugin-runtime/src/lib.rs` 的 `Package::identity`），
包内容一变键就变，旧键随之失效。主题包安装后在「设置 → 外观」出现；旧的内置主题
id（如 `dracula`）启动时会被自动映射到 `org.openplayer.custom.theme.dracula`。

## 插件中心自动更新

每个包的清单都带 `repository` 字段：

```json
"repository": { "owner": "yiutyi", "name": "OpenPlayer", "manifest": "custom-shuffle.opplugin.json" }
```

宿主在插件详情里据此读取 `https://api.github.com/repos/yiutyi/OpenPlayer/releases`，
挑选 tag（`v` 前缀可省略）等于版本号且比已装版本更新的 GitHub Release，并按资产名
下载：

- `<包名>.opplugin.json`：清单（`repository.manifest`）
- `<包名>.wasm`（Wasm 插件）或 `<包名>.optheme`（主题）

发布一次更新：

```sh
# 1. 修改 build.py 里的 VERSION（如 4.0.1 → 4.0.2），必要时改 TV 频道/图标
# 2. 生成并发布：
python publish.py --token <github_pat>            # 新建 v4.0.2 Release 并上传 65 个资产
python publish.py --token <github_pat> --replace  # 覆盖已有同名 Release
```

全部 34 个包共用一个版本号和同一个 Release（tag = `v<VERSION>`）。`publish.py`
只连 `api.github.com` 与 `uploads.github.com`，需要仓库 `Contents: read and write`
权限；发布后可在 GitHub Releases 页面看到资产与 GitHub 计算的 sha256 摘要。

使用侧：插件中心 → 选中插件 → 「检查更新」→ 「更新到 x.y.z」→ 因为本仓库不是官方
插件源，宿主会先显示风险确认（权限列表），点接受后下载安装。更新成功后新内容会得到
新的 approval key，宿主会把旧 key 的启用状态继承给新 key（`plugins/updates.rs`
的 `install_plugin_update`），按钮/主题不会掉线。

## 版本号约定

- 插件版本从 `4.0.0`（首个 4.0.0 宿主版）起步，`4.0.1` 起每个发布批次把 `VERSION`
  往上加一位（4.0.2、4.0.3…），tag 为 `v4.0.x`，不会和上游 `v4.x.0` 的标签撞名。
- `minimumHostVersion` 固定为 `4.0.0`（这些插件用到的宿主能力自 4.0.0 起存在）；
  主题包仍是 `3.7.0`。插件版本号与宿主版本号无关。
