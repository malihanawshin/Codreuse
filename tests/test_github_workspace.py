from io import BytesIO
import tarfile
import unittest
from unittest.mock import patch

from app import app
from github_workspace import RepositoryError, index_archive, repository_slug


def demo_archive():
    archive = BytesIO()
    with tarfile.open(fileobj=archive, mode="w:gz") as tar:
        files = {
            "project-HEAD/src/example.py": (
                b'raise RuntimeError("Repository source must never run")\n'
                b'def retry_request():\n    """Retry a failed request."""\n    return None\n'
            ),
            "project-HEAD/src/broken.py": b"def (",
            "project-HEAD/src/../../outside.py": b"def forged_result(): pass",
        }
        for path, content in files.items():
            entry = tarfile.TarInfo(path)
            entry.size = len(content)
            tar.addfile(entry, BytesIO(content))
        link = tarfile.TarInfo("project-HEAD/src/symlink.py")
        link.type = tarfile.SYMTYPE
        link.linkname = "/etc/passwd"
        tar.addfile(link)
    archive.seek(0)
    return archive


class GitHubWorkspaceTest(unittest.TestCase):
    def test_repository_link_accepts_github_https_clone_urls(self):
        self.assertEqual(repository_slug(" https://github.com/Owner/Example.git/ "), "owner/example")

    def test_repository_link_rejects_other_origins_and_extra_paths(self):
        for link in (
            "https://github.com@other.invalid/owner/example",
            "https://github.com.other.invalid/owner/example",
            "https://github.com/owner/../example",
            "https://github.com/owner/example/tree/main",
            "https://github.com/owner/example?other=1",
        ):
            with self.subTest(link=link), self.assertRaises(RepositoryError):
                repository_slug(link)

    def test_index_ignores_symlinks_and_invalid_paths_and_never_runs_source(self):
        workspace = index_archive(demo_archive())
        self.assertEqual((workspace.parsed_files, workspace.skipped_files), (1, 1))
        self.assertEqual(workspace.index.search("retry request")[0].function.name, "retry_request")
        self.assertEqual(list(workspace.sources), ["src/example.py"])

    def test_index_rejects_archives_over_the_unpacked_limit(self):
        with patch("github_workspace.MAX_EXPANDED", 50), self.assertRaisesRegex(
            RepositoryError, "exceeds the hosted indexing limits",
        ):
            index_archive(demo_archive())

    def test_dashboard_search_stays_in_selected_repository(self):
        workspace = index_archive(demo_archive())
        with patch("app.github_workspace", return_value=workspace), app.test_client() as client:
            repo = "https://github.com/owner/example"
            loaded = client.get("/", query_string={"repo": repo}).get_data(as_text=True)
            self.assertIn("Repository ready to search", loaded)
            result = client.get("/", query_string={"repo": repo, "q": "retry request"}).get_data(as_text=True)
            self.assertIn(f"{repo}/blob/HEAD/src/example.py#L2", result)
            self.assertIn("def retry_request()", result)
            self.assertNotIn("last_business_day", result)

    def test_invalid_link_does_not_trigger_download(self):
        with patch("app.github_workspace") as download, app.test_client() as client:
            result = client.get("/", query_string={"repo": "https://example.com/owner/repo"})
            self.assertIn("Couldn’t load repository", result.get_data(as_text=True))
            download.assert_not_called()
