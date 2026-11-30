"""Build a bounded search index for a public GitHub repository."""

from dataclasses import dataclass
from functools import lru_cache
from gzip import GzipFile
from http.client import HTTPException, HTTPSConnection
from io import BytesIO
from pathlib import PurePosixPath
import re
import tarfile
from time import monotonic
from tokenize import detect_encoding
import zlib

from reuse_search import IGNORED_DIRECTORIES, SearchIndex, functions_in_source


ARCHIVE_HOST = "codeload.github.com"
REPOSITORY_LINK = re.compile(
    r"https://github\.com/([a-z0-9][a-z0-9-]{0,38})/([a-z0-9_.-]{1,100})/?",
    re.IGNORECASE | re.ASCII,
)
MIB = 1024 * 1024
MAX_ARCHIVE = 12 * MIB
MAX_EXPANDED = 64 * MIB
MAX_PYTHON_BYTES = 8 * MIB
MAX_FILE = MIB // 4
MAX_FILES = 700
MAX_FUNCTIONS = 8000
DOWNLOAD_SECONDS = 12
CACHE_SECONDS = 300
TOO_LARGE = "This repository exceeds the hosted indexing limits. Try a smaller repo or use the CLI on a local checkout."


class RepositoryError(ValueError):
    """The requested repository could not be indexed."""


@dataclass(frozen=True)
class GitHubWorkspace:
    index: SearchIndex
    sources: dict[str, str]
    function_count: int
    parsed_files: int
    skipped_files: int


def repository_slug(link):
    match = REPOSITORY_LINK.fullmatch(link.strip())
    if not match:
        raise RepositoryError("Paste a public repository link in the form https://github.com/owner/repository.")
    owner, repository = (part.lower() for part in match.groups())
    repository = repository.removesuffix(".git")
    if repository in {"", ".", ".."}:
        raise RepositoryError("Enter a valid GitHub repository name.")
    return f"{owner}/{repository}"


def download_archive(slug):
    deadline = monotonic() + DOWNLOAD_SECONDS
    connection = HTTPSConnection(ARCHIVE_HOST, timeout=5)
    try:
        connection.request("GET", f"/{slug}/tar.gz/HEAD", headers={"User-Agent": "Codreuse"})
        with connection.getresponse() as response:
            if response.status in {401, 403, 404}:
                raise RepositoryError("GitHub could not open this repository. Check that the link is correct and the repository is public.")
            if response.status != 200:
                raise RepositoryError("GitHub could not provide the repository archive. Try again shortly.")
            archive = BytesIO()
            while chunk := response.read1(65536):
                if monotonic() >= deadline:
                    raise RepositoryError("The repository download took too long. Try a smaller repository.")
                if archive.tell() + len(chunk) > MAX_ARCHIVE:
                    raise RepositoryError(TOO_LARGE)
                archive.write(chunk)
            archive.seek(0)
            return archive
    except (HTTPException, OSError) as error:
        raise RepositoryError("GitHub did not finish sending the repository. Try again shortly.") from error
    finally:
        connection.close()


class BoundedArchiveReader:
    def __init__(self, stream):
        self.stream = stream
        self.remaining = MAX_EXPANDED

    def read(self, size):
        chunk = self.stream.read(min(size, self.remaining + 1))
        self.remaining -= len(chunk)
        if self.remaining < 0:
            raise RepositoryError(TOO_LARGE)
        return chunk


def python_path(member):
    parts = member.name.split("/")
    if not member.isfile() or len(parts) < 2 or any(part in {"", ".", ".."} for part in parts):
        return None
    relative = PurePosixPath(*parts[1:])
    if relative.suffix == ".py" and not IGNORED_DIRECTORIES.intersection(relative.parts[:-1]):
        return relative.as_posix()
    return None


def index_archive(archive):
    functions = []
    sources = {}
    parsed = skipped = python_bytes = 0
    try:
        with GzipFile(fileobj=archive) as expanded, tarfile.open(
            fileobj=BoundedArchiveReader(expanded), mode="r|",
        ) as tar:
            for member in tar:
                path = python_path(member)
                if path is None:
                    continue
                if parsed + skipped >= MAX_FILES:
                    raise RepositoryError(TOO_LARGE)
                if member.size > MAX_FILE:
                    skipped += 1
                    continue
                python_bytes += member.size
                if python_bytes > MAX_PYTHON_BYTES:
                    raise RepositoryError(TOO_LARGE)
                with tar.extractfile(member) as file:
                    data = file.read()
                try:
                    encoding, _ = detect_encoding(BytesIO(data).readline)
                    source = data.decode(encoding)
                    definitions = functions_in_source(source, path)
                except (SyntaxError, UnicodeError, LookupError, ValueError, RecursionError):
                    skipped += 1
                    continue
                parsed += 1
                functions.extend(definitions)
                if len(functions) > MAX_FUNCTIONS:
                    raise RepositoryError(TOO_LARGE)
                if definitions:
                    sources[path] = source
    except (tarfile.TarError, OSError, EOFError, zlib.error) as error:
        raise RepositoryError("GitHub returned an archive that could not be read.") from error
    if not functions:
        raise RepositoryError("No searchable public Python functions were found in this repository’s default branch.")
    return GitHubWorkspace(SearchIndex(functions), sources, len(functions), parsed, skipped)


@lru_cache(maxsize=4)
def load_workspace(slug, _cache_window):
    return index_archive(download_archive(slug))


def github_workspace(slug):
    return load_workspace(slug, int(monotonic()) // CACHE_SECONDS)
