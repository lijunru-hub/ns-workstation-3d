"""静态站点更新器，Python 3.11+。只写独立发布卷，不运行下载的文件。"""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import time
import urllib.request
import zipfile


REPO = "lijunru-hub/ns-workstation-3d"
FILES = {"/": "index.html", "/studio/": "焕新工位.html", "/paper/": "抽纸盒定制.html"}
SHA = re.compile(r"[0-9a-f]{40}")
LIMIT = 24 * 1024 * 1024
INTERVAL = 120


def read_url(url, limit):
    request = urllib.request.Request(url, headers={"User-Agent": "ns-workstation-site-sync"})
    with urllib.request.urlopen(request, timeout=35) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError("response too large")
        return data


def latest():
    url = f"https://api.github.com/repos/{REPO}/git/ref/heads/site"
    return json.loads(read_url(url, 16384))["object"]["sha"]


def fetch_zip(tip):
    return read_url(f"https://codeload.github.com/{REPO}/zip/{tip}", 2*LIMIT)


def verify_web(pages):
    for route, expected in pages.items():
        if read_url("http://web:8080" + route, LIMIT) != expected:
            raise ValueError("response mismatch " + route)


def unpack(data, tip):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        def read(filename, limit=4096):
            item = archive.getinfo(f"{REPO.split('/')[1]}-{tip}/{filename}")
            if item.file_size > limit:
                raise ValueError("oversized " + filename)
            return archive.read(item)

        revision = read("REVISION").decode("ascii").strip()
        if not SHA.fullmatch(revision):
            raise ValueError("invalid source revision")
        sums = read("SHA256SUMS").decode().splitlines()
        pages = {}
        for route, filename in FILES.items():
            html = read(filename, LIMIT)
            if hashlib.sha256(html).hexdigest() + "  " + filename not in sums:
                raise ValueError("checksum mismatch " + filename)
            if not html.lower().startswith(b"<!doctype html>") or b"</html>" not in html:
                raise ValueError("incomplete HTML " + filename)
            pages[route] = html
        return revision, pages


def select(root, tag):
    # 同文件系统内替换符号链接，三个入口和 gzip 副本同时切换。
    link = root / "current"
    if not tag:
        link.unlink(missing_ok=True)
    else:
        temp = root / ".next"
        temp.unlink(missing_ok=True)
        temp.symlink_to(tag)
        temp.replace(link)


def recover(root):
    # 切换时意外中断，下一次联网之前就恢复到上次已确认的版本。
    pending = root / ".pending"
    if pending.exists():
        select(root, pending.read_text().strip())
        pending.unlink()


def sync(root, tip, fetch=fetch_zip, verify=verify_web):
    recover(root)
    if not SHA.fullmatch(tip):
        raise ValueError("invalid site revision")
    link = root / "current"
    old = os.readlink(link) if link.is_symlink() else ""
    if old == tip:
        return
    revision, pages = unpack(fetch(tip), tip)
    dest = root / tip
    if dest.exists():  # 重试上次未确认的发布
        shutil.rmtree(dest)
    with TemporaryDirectory(dir=root, prefix=".stage-") as work:
        for route, html in pages.items():
            path = Path(work) / route.strip("/") / "index.html"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(html)
            path.with_suffix(".html.gz").write_bytes(gzip.compress(html, compresslevel=6))
        (Path(work) / "REVISION").write_text(revision + "\n")
        Path(work).chmod(0o755)
        Path(work).rename(dest)
    pending = root / ".pending"
    pending.write_text(old)
    select(root, tip)
    try:
        verify(pages)
    except Exception:
        recover(root)
        raise
    pending.unlink()
    print(f"verified main={revision} site={tip}", flush=True)
    # 只清理本更新器管理的历史版本，保留当前和上一版。
    for path in root.iterdir():
        if SHA.fullmatch(path.name) and path.name not in (old, tip) and path.is_dir():
            shutil.rmtree(path)


def run():
    root = Path("/data")
    os.umask(0o022)
    print("Watching " + REPO + " / site", flush=True)
    while True:
        try:
            recover(root)
            if not Path("/config/paused").exists():
                sync(root, latest())
        except Exception as exc:
            print(f"sync failed, will retry: {exc}", flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    run()
