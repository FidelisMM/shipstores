"""EAS artifact downloads use synthetic byte streams, not a live build."""

import os
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

import httpx

from shipstores import eas


class ArtifactDownloadTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.destination = Path(directory.name) / "build.ipa"

    def download(self, chunks):
        response = Mock(status_code=200)
        response.iter_bytes.return_value = chunks
        with patch.object(eas.httpx, "stream", return_value=nullcontext(response)):
            return eas.download_artifact("https://example.test/build", self.destination)

    def test_interrupted_stream_does_not_leave_a_partial_artifact(self):
        def interrupted():
            yield b"first chunk"
            raise httpx.ReadError("connection closed")

        for existing in (False, True):
            with self.subTest(existing=existing):
                if existing:
                    self.destination.write_bytes(b"previous build")
                with self.assertRaises(httpx.ReadError):
                    self.download(interrupted())
                if existing:
                    self.assertEqual(self.destination.read_bytes(), b"previous build")
                self.assertEqual(
                    list(self.destination.parent.iterdir()), [self.destination] if existing else []
                )

    def test_complete_download_replaces_previous_artifact(self):
        self.destination.write_bytes(b"previous build")

        def chunks():
            yield b"new "
            self.assertEqual(self.destination.read_bytes(), b"previous build")
            yield b"build"

        self.assertEqual(self.download(chunks()), self.destination)
        self.assertEqual(self.destination.read_bytes(), b"new build")
        self.assertEqual(list(self.destination.parent.iterdir()), [self.destination])

    def test_replace_failure_cleans_up_the_staged_download(self):
        self.destination.mkdir()
        with self.assertRaises(OSError):
            self.download([b"complete build"])
        self.assertTrue(self.destination.is_dir())
        self.assertEqual(list(self.destination.parent.iterdir()), [self.destination])

    @unittest.skipUnless(os.name == "posix", "POSIX permission bits")
    def test_replacement_preserves_existing_access_mode(self):
        self.destination.write_bytes(b"previous build")
        self.destination.chmod(0o640)
        self.download([b"new build"])
        self.assertEqual(self.destination.stat().st_mode & 0o777, 0o640)

    @unittest.skipUnless(os.name == "posix", "symlink creation without additional privileges")
    def test_download_through_symlink_keeps_the_link(self):
        target = self.destination.parent / "release" / "latest.ipa"
        target.parent.mkdir()
        target.write_bytes(b"previous build")
        self.destination.symlink_to(target.relative_to(self.destination.parent))
        self.assertEqual(self.download([b"new build"]), self.destination)
        self.assertTrue(self.destination.is_symlink())
        self.assertEqual(target.read_bytes(), b"new build")

    @unittest.skipUnless(os.name == "posix", "POSIX permission bits")
    def test_read_only_destination_is_not_replaced(self):
        self.destination.write_bytes(b"previous build")
        self.destination.chmod(0o444)
        if os.access(self.destination, os.W_OK):
            self.skipTest("this user can still write the read-only file")
        with self.assertRaises(PermissionError):
            self.download([b"new build"])
        self.assertEqual(self.destination.read_bytes(), b"previous build")
        self.assertEqual(list(self.destination.parent.iterdir()), [self.destination])
