"""离线验证静态站点更新、验收和回退。运行 python3 tests/site_sync.py。"""
import gzip
import hashlib
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from deploy.site_sync import sync


FILES = {"/": "index.html", "/studio/": "焕新工位.html", "/paper/": "抽纸盒定制.html"}
TIP_A, TIP_B = "a" * 40, "b" * 40
REV_A, REV_B = "1" * 40, "2" * 40


def archive(tip, revision, pages, corrupt=False):
    """模拟 GitHub codeload。清单按原始内容生成，随后可单独篡改某个文件。"""
    prefix = f"ns-workstation-3d-{tip}/"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        sums = []
        for url, name in FILES.items():
            data = pages[url]
            sums.append(f"{hashlib.sha256(data).hexdigest()}  {name}\n")
            if corrupt and url == "/studio/":
                data = data.replace(b"</html>", b"<!-- changed --></html>")
            z.writestr(prefix + name, data)
        z.writestr(prefix + "REVISION", revision + "\n")
        z.writestr(prefix + "SHA256SUMS", "".join(sums))
        z.writestr(prefix + "private.txt", "unpublished")
        z.writestr(prefix + "deploy/site_sync.py", "unpublished")
    return buf.getvalue()


class SiteSyncTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.current = self.root / "current"
        self.old = {url: f"<!doctype html><html>old {url}</html>".encode() for url in FILES}
        self.new = {url: data.replace(b"old", b"new") for url, data in self.old.items()}

    def check_version(self, path, revision, pages):
        self.assertTrue(path.resolve(strict=True).is_relative_to(self.root))
        self.assertEqual((path / "REVISION").read_text().strip(), revision)
        for url, expected in pages.items():
            file = path / url.strip("/") / "index.html"
            self.assertEqual(file.read_bytes(), expected)
            self.assertEqual(gzip.decompress(file.with_suffix(".html.gz").read_bytes()), expected)

    def install(self, pages):
        fetch = Mock(return_value=archive(TIP_A, REV_A, pages))
        verify = Mock(return_value=None)
        sync(self.root, TIP_A, fetch, verify)
        fetch.assert_called_once_with(TIP_A)
        verify.assert_called_once_with(pages)
        self.assertTrue(self.current.is_symlink())
        # 两个容器挂载目录可以不同，current 必须用相对路径。
        self.assertFalse(self.current.readlink().is_absolute())
        self.check_version(self.current, REV_A, pages)
        return self.current.resolve()

    def test_install_real_pages_and_skip_same_tip(self):
        pages = {url: (PROJECT / name).read_bytes() for url, name in FILES.items()}
        first = self.install(pages)
        self.assertFalse(list(self.root.rglob("private.txt")))
        self.assertFalse(list(self.root.rglob("site_sync.py")))
        fetch = Mock(side_effect=AssertionError("重复轮询不应再次下载"))
        sync(self.root, TIP_A, fetch, Mock(return_value=None))
        fetch.assert_not_called()
        self.assertEqual(self.current.resolve(), first)

    def test_bad_response_rolls_back_then_same_tip_can_retry(self):
        first = self.install(self.old)
        fetch = Mock(return_value=archive(TIP_B, REV_B, self.new))

        def bad_response(pages):
            self.assertEqual(pages, self.new)
            self.check_version(self.current, REV_B, pages)
            raise RuntimeError("/paper/ 响应内容和预期不同")

        with self.assertRaisesRegex(RuntimeError, "/paper/"):
            sync(self.root, TIP_B, fetch, bad_response)
        self.assertEqual(self.current.resolve(), first)
        self.check_version(self.current, REV_A, self.old)

        verify = Mock(return_value=None)
        sync(self.root, TIP_B, fetch, verify)
        verify.assert_called_once_with(self.new)
        self.assertNotEqual(self.current.resolve(), first)
        self.check_version(self.current, REV_B, self.new)
        self.check_version(first, REV_A, self.old)

    def test_bad_digest_rejected_before_switch(self):
        first = self.install(self.old)
        verify = Mock(return_value=None)
        fetch = Mock(return_value=archive(TIP_B, REV_B, self.new, corrupt=True))
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            sync(self.root, TIP_B, fetch, verify)
        verify.assert_not_called()
        self.assertEqual(self.current.resolve(), first)
        self.check_version(self.current, REV_A, self.old)

    def test_failed_first_install_leaves_no_live_link(self):
        fetch = Mock(return_value=archive(TIP_A, REV_A, self.old))
        with self.assertRaises(ConnectionError):
            sync(self.root, TIP_A, fetch, Mock(side_effect=ConnectionError))
        self.assertFalse(self.current.is_symlink())
        self.install(self.old)

    def test_interrupted_switch_recovers_before_next_fetch(self):
        first = self.install(self.old)
        fetch = Mock(return_value=archive(TIP_B, REV_B, self.new))
        # 模拟进程在切换后、验收完成前退出。
        with self.assertRaises(KeyboardInterrupt):
            sync(self.root, TIP_B, fetch, Mock(side_effect=KeyboardInterrupt))

        def offline(tip):
            self.assertEqual(self.current.resolve(), first)
            raise ConnectionError("offline")

        with self.assertRaises(ConnectionError):
            sync(self.root, TIP_B, offline, Mock(return_value=None))
        self.check_version(self.current, REV_A, self.old)


if __name__ == "__main__":
    unittest.main()
