#!/usr/bin/env python3
"""Publish the OpenPlayer-custom plugin bundles as a GitHub Release.

The app's plugin center checks a plugin's `repository` field against
https://api.github.com/repos/<owner>/<name>/releases and installs the release
whose tag (with or without a leading `v`) equals the manifest version. Every
asset is matched by name, so this script uploads, for each package <name>:

  <name>.opplugin.json   the plugin manifest
  <name>.wasm            Wasm module  (TV channels)
  <name>.optheme         theme bundle (30 palettes)

Usage:
  python publish.py --token <github_pat>            # create the release
  python publish.py --token <github_pat> --replace  # delete and re-upload

The token needs `Contents: read and write` on the fork repository only.
Run `python build.py` first (this script does it for you).
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa: E402

API = "https://api.github.com"


def request(method, url, token, body=None, raw=None, content_type="application/json"):
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "openplayer-custom-publish",
    }
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = content_type
    elif raw is not None:
        data = raw
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            payload = response.read()
            return response.status, payload
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def api_json(method, path, token, body=None):
    status, payload = request(method, API + path, token, body=body)
    if status not in (200, 201, 204):
        raise SystemExit(f"GitHub API {method} {path} -> {status}: {payload[:500]!r}")
    if not payload:
        return {}
    return json.loads(payload)


def content_type(name):
    if name.endswith(".json"):
        return "application/json"
    if name.endswith(".wasm"):
        return "application/wasm"
    return "application/octet-stream"


def upload_asset(upload_url, token, path, name):
    with open(path, "rb") as handle:
        raw = handle.read()
    url = f"{upload_url}?name={urllib.parse.quote(name)}"
    for attempt in range(3):
        status, payload = request("POST", url, token, raw=raw, content_type=content_type(name))
        if status == 201:
            return json.loads(payload)
        if status in (502, 503) and attempt < 2:
            time.sleep(2 + attempt * 3)
            continue
        raise SystemExit(f"Upload {name} -> {status}: {payload[:500]!r}")
    raise SystemExit(f"Upload {name} failed after retries")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""), help="GitHub fine-grained PAT")
    parser.add_argument("--owner", default=build.REPO_OWNER)
    parser.add_argument("--repo", default=build.REPO_NAME)
    parser.add_argument("--target", default="upgrade-4.3.0", help="branch or commit the tag points to")
    parser.add_argument("--replace", action="store_true", help="delete an existing release with the same tag")
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args()
    if not args.token:
        raise SystemExit("A GitHub token is required: --token or GITHUB_TOKEN")

    if not args.skip_build:
        import subprocess

        subprocess.run([sys.executable, os.path.join(HERE, "build.py")], check=True)

    version = build.VERSION
    tag = "v" + version
    release_dir = build.RELEASE
    assets = sorted(
        name for name in os.listdir(release_dir)
        if name.endswith(".opplugin.json") or name.endswith(".wasm") or name.endswith(".optheme")
    )
    if not assets:
        raise SystemExit("No release assets found in " + release_dir)
    print(f"Publishing {len(assets)} assets as {args.owner}/{args.repo} release {tag}")

    status, payload = request("GET", f"{API}/repos/{args.owner}/{args.repo}/releases/tags/{tag}", args.token)
    if status == 200:
        existing = json.loads(payload)
        if not args.replace:
            raise SystemExit(f"Release {tag} already exists (id {existing['id']}); pass --replace to rebuild it")
        print(f"Deleting existing release {tag} (id {existing['id']})")
        api_json("DELETE", f"/repos/{args.owner}/{args.repo}/releases/{existing['id']}", args.token)
        # The git tag may remain; recreating the release reuses it at the new target.
    elif status != 404:
        raise SystemExit(f"Lookup release {tag} -> {status}: {payload[:500]!r}")

    release = api_json(
        "POST",
        f"/repos/{args.owner}/{args.repo}/releases",
        args.token,
        {
            "tag_name": tag,
            "target_commitish": args.target,
            "name": f"自定义插件包 {tag}",
            "body": (
                "OpenPlayer-custom 插件包（播放栏按钮 / 电视频道 / 30 套主题）。\n\n"
                "在「插件中心」中点击插件详情里的检查更新即可从本发布升级；"
                "也可以把 offline-plugins/custom 下的 .opplugin 手动安装。\n\n"
                f"插件版本：{version}\n"
            ),
            "draft": False,
            "prerelease": False,
        },
    )
    upload_url = release["upload_url"].split("{", 1)[0]
    for name in assets:
        uploaded = upload_asset(upload_url, args.token, os.path.join(release_dir, name), name)
        digest = (uploaded.get("digest") or "")[:19]
        print(f"  uploaded {name:42s} {uploaded.get('size', 0):8d}  {digest}")
        if not uploaded.get("digest"):
            print(f"  WARNING: {name} has no digest from GitHub; a .sha256 asset may be rejected by older hosts")

    final = api_json("GET", f"/repos/{args.owner}/{args.repo}/releases/tags/{tag}", args.token)
    by_name = {a["name"]: a for a in final.get("assets", [])}
    missing = [n for n in assets if n not in by_name or by_name[n].get("state") != "uploaded"]
    if missing:
        raise SystemExit("Release verification failed, missing assets: " + ", ".join(missing))
    print(f"Release {tag} is live: {final['html_url']} ({len(by_name)} assets verified)")


if __name__ == "__main__":
    main()
