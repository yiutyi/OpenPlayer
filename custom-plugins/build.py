#!/usr/bin/env python3
"""Build the OpenPlayer-custom plugin packages.

Outputs .opplugin files into ./dist:
  - four playback bar control plugins (shuffle, autoplay next, theme cycle, TV)
  - thirty static theme packages generated from palettes.json

Run from this directory:  python build.py
The TV plugin needs the wasm32-unknown-unknown Rust target and a release build of ./tv.
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist")
RELEASE = os.path.join(DIST, "release")
# Plugin packages live on the fork's GitHub Releases so the in-app plugin
# center can check for and install updates. Bump VERSION (and publish a
# matching vVERSION release with publish.py) to ship an update: the app
# only accepts a release whose tag equals the manifest version and is
# newer than the installed one.
VERSION = "4.0.1"
MIN_HOST_VERSION = "4.0.0"
REPO_OWNER = "yiutyi"
REPO_NAME = "OpenPlayer"
AUTHOR = "OpenPlayer-custom"

# Monochrome 24x24 stroke paths (the subset accepted by the host's
# valid_icon_path parser: absolute M/L/Q/Z commands with spaced coordinates).
def spaced(path):
    """Put spaces between SVG command letters and numbers (host path parser)."""
    return re.sub(r"([MLHVQCZ])(?=[0-9.])", r"\1 ", path)


ICON_SHUFFLE = spaced(
    "M3 6 L9 6 L15 18 L21 18 M18 15 L21 18 L18 21 "
    "M3 18 L9 18 L15 6 L21 6 M18 3 L21 6 L18 9"
)
ICON_AUTOPLAY = spaced(
    "M5 7 L17 7 M14 4 L17 7 L14 10 M17 7 L17 13 "
    "M17 17 L7 17 M10 14 L7 17 L10 20 M7 17 L7 11 "
    "M10 9.5 L15 12 L10 14.5 Z"
)
ICON_THEME = spaced(
    "M12 4 Q20 4 20 12 Q20 20 12 20 Q4 20 4 12 Q4 4 12 4 Z "
    "M9 8 Q11 8 11 10 Q11 12 9 12 Q7 12 7 10 Q7 8 9 8 Z "
    "M15 11 Q17 11 17 13 Q17 15 15 15 Q13 15 13 13 Q13 11 15 11 Z "
    "M11 15.5 Q12.5 15.5 12.5 17 Q12.5 18.5 11 18.5 Q9.5 18.5 9.5 17 Q9.5 15.5 11 15.5 Z"
)
ICON_TV = spaced("M4 6 L20 6 L20 16 L4 16 Z M8 20 L16 20 M12 16 L12 20")


def loc(en, zh_cn, zh_hant=None):
    value = {"en": en, "zhCn": zh_cn}
    if zh_hant:
        value["zhHant"] = zh_hant
    return value


def manifest_base(plugin_id, name, description, **extra):
    manifest = {
        "apiVersion": 3,
        "id": plugin_id,
        "version": VERSION,
        "name": name,
        "description": description,
        "author": AUTHOR,
        "minimumHostVersion": MIN_HOST_VERSION,
        "ai": {"supported": False},
    }
    manifest.update(extra)
    return manifest


def control_manifest(plugin_id, name, description, action_id, action_label, command, icon, icon_path):
    return manifest_base(
        plugin_id,
        name,
        description,
        iconPath=icon_path,
        permissions=[command["permission"]],
        actions=[{
            "id": action_id,
            "label": action_label,
            "command": command["command"],
        }],
        playbackControl={"icon": icon, "actions": [action_id], "defaultVisible": True},
    )


def write_package(name, manifest, extra=None):
    """Write <name>.opplugin plus the loose GitHub Release assets.

    The release manifest is <name>.opplugin.json and the runtime module is
    <name>.<runtime extension>; the host resolves both by file name inside a
    release whose tag equals the manifest version.
    """
    os.makedirs(DIST, exist_ok=True)
    os.makedirs(RELEASE, exist_ok=True)
    manifest = dict(manifest)
    manifest["repository"] = {
        "owner": REPO_OWNER,
        "name": REPO_NAME,
        "manifest": name + ".opplugin.json",
    }
    path = os.path.join(DIST, name + ".opplugin")
    data = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("plugin.opplugin.json", data)
        for entry, payload in (extra or {}).items():
            zf.writestr(entry, payload)
    with open(os.path.join(RELEASE, name + ".opplugin.json"), "wb") as out:
        out.write(data)
    for entry, payload in (extra or {}).items():
        extension = entry.rsplit(".", 1)[-1]
        with open(os.path.join(RELEASE, name + "." + extension), "wb") as out:
            out.write(payload)
    return path


def build_controls():
    outputs = []
    controls = [
        (
            "org.openplayer.custom.shuffle",
            loc("Shuffle playback", "随机播放", "隨機播放"),
            loc("Toggle shuffled playback from the playback bar.", "在播放栏切换随机播放。"),
            "toggle", loc("Shuffle", "随机播放", "隨機播放"),
            {"type": "playerCommand", "action": "toggleShuffle"}, "playerCommand", ICON_SHUFFLE,
        ),
        (
            "org.openplayer.custom.autoplay",
            loc("Autoplay next", "自动连播", "自動連播"),
            loc(
                "Toggle autoplay: keep playing the next item (or the next file in the current folder) until the end of the list.",
                "在播放栏切换自动连播：当前文件结束后继续播放下一个（单个文件时按当前文件夹含子目录的顺序），到列表末尾停止。",
            ),
            "toggle", loc("Autoplay next", "自动连播", "自動連播"),
            {"type": "playerCommand", "action": "toggleAutoplayNext"}, "playerCommand", ICON_AUTOPLAY,
        ),
        (
            "org.openplayer.custom.theme",
            loc("Theme cycle", "切换主题配色", "切換主題配色"),
            loc(
                "Cycle through installed themes from the playback bar (also switches the bundled palette themes).",
                "在播放栏循环切换已安装的主题（包括随附的 30 套配色主题）。",
            ),
            "cycle", loc("Next theme", "下一个主题", "下一個主題"),
            {"type": "playerCommand", "action": "cycleTheme"}, "playerCommand", ICON_THEME,
        ),
    ]
    for plugin_id, name, description, action_id, action_label, command, permission, icon_path in controls:
        manifest = control_manifest(
            plugin_id, name, description, action_id, action_label,
            {"command": command, "permission": permission}, "plugin", icon_path,
        )
        filename = plugin_id.rsplit(".", 1)[-1]
        outputs.append(write_package("custom-" + filename, manifest))

    # TV: a Wasm view listing 83 RTP multicast channels. Clicking a channel
    # sends ViewCommand::PlayStream with its rtp:// URL.
    wasm = os.path.join(
        HERE, "tv", "target", "wasm32-unknown-unknown", "release", "openplayer_custom_tv.wasm"
    )
    if not os.path.exists(wasm):
        raise SystemExit("TV guest wasm missing; build it first: " + wasm)
    tv_manifest = manifest_base(
        "org.openplayer.custom.tv",
        loc("TV channels", "电视频道", "電視頻道"),
        loc(
            "Browse 83 IPTV multicast (RTP) channels and play one with a click.",
            "浏览内置 83 个 IPTV 组播（RTP）电视频道，点击即可播放。",
        ),
        runtime="wasm",
        iconPath=ICON_TV,
        permissions=["nativeView", "openStream"],
        actions=[{
            "id": "open",
            "label": loc("Open TV channels", "打开电视频道", "開啟電視頻道"),
            "command": {
                "type": "openView",
                "view": {"minimumHostVersion": MIN_HOST_VERSION, "placement": "sidebar", "events": []},
            },
        }],
        playbackControl={"icon": "stream", "actions": ["open"], "defaultVisible": True},
    )
    with open(wasm, "rb") as handle:
        module = handle.read()
    outputs.append(write_package("custom-tv", tv_manifest, {"plugin.wasm": module}))
    return outputs


def build_themes():
    palettes = json.load(open(os.path.join(HERE, "palettes.json"), encoding="utf-8"))
    key_map = {
        "--surface": "surface",
        "--panel": "panel",
        "--panel-strong": "panelStrong",
        "--text": "text",
        "--muted": "muted",
        "--faint": "faint",
        "--accent": "accent",
        "--danger": "danger",
        "--line": "line",
        "--control": "control",
    }
    outputs = []
    for palette in palettes:
        old_id = palette["id"]
        plugin_id = "org.openplayer.custom.theme." + old_id
        name = palette["name"]
        manifest = manifest_base(
            plugin_id,
            loc(name, name),
            loc(
                f"Color palette theme 「{name}」 ported from the OpenPlayer-custom built-ins.",
                f"配色主题「{name}」，由 OpenPlayer-custom 内置配色移植。",
            ),
            runtime="theme",
            permissions=[],
            actions=[],
        )
        manifest["minimumHostVersion"] = "3.7.0"
        theme = {
            "schemaVersion": 1,
            "kind": "complete",
            "appearance": palette["appearance"],
            "colors": {key_map[k]: v for k, v in palette["tokens"].items()},
            "license": "GPL-3.0-only",
        }
        inner = io.BytesIO()
        with zipfile.ZipFile(inner, "w", zipfile.ZIP_STORED) as op:
            op.writestr("theme.json", json.dumps(theme, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        outputs.append(write_package("theme-" + old_id, manifest, {"plugin.optheme": inner.getvalue()}))
    return outputs


def main():
    os.makedirs(DIST, exist_ok=True)
    shutil.rmtree(RELEASE, ignore_errors=True)
    outputs = build_themes()
    outputs += build_controls()
    for path in sorted(outputs):
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]
        print(f"{os.path.basename(path):58s} {os.path.getsize(path):8d}  {digest}")
    print(f"{len(outputs)} packages in {DIST}")


if __name__ == "__main__":
    sys.exit(main())
