"""Fixed Sector 5 mirror input component; no live workflow or CLI calls it yet."""
from contextlib import contextmanager
from hashlib import sha256
from tempfile import TemporaryFile
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

OBJECT_KEY = (
    "tess/public/ffi/s0005/2018/334/1-4/"
    "tess2018334225938-s0005-1-4-0125-s_ffic.fits"
)
SOURCE = "https://stpubdata.s3.us-east-1.amazonaws.com/" + OBJECT_KEY
EXPECTED_BYTES = 35_547_840
ETAG = '"6f4eccbe9f874814a671dad1330c2cb0"'  # Object version hint, not a checksum.
IMAGE_CAP = 40 * 1024**2
CHUNK = 64 * 1024
SOCKET_TIMEOUT = 15


class MirrorRejected(ValueError):
    """The fixed mirror response did not satisfy the input contract."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        fp.close()
        raise MirrorRejected("Unexpected mirror redirect")


def _check_response(response):
    if response.status != 200 or response.geturl() != SOURCE:
        raise MirrorRejected("Unexpected mirror status or URL")
    headers = response.headers
    if headers.get_all("Content-Length") != [str(EXPECTED_BYTES)]:
        raise MirrorRejected("Unexpected or ambiguous image length")
    if headers.get_all("ETag") != [ETAG]:
        raise MirrorRejected("Unexpected or ambiguous listing ETag")
    if (headers.get_all("Content-Encoding") not in (None, ["identity"])
            or headers.get_all("Content-Range") is not None
            or headers.get_all("Transfer-Encoding") is not None):
        raise MirrorRejected("Expected one complete unencoded image")


@contextmanager
def temporary_mirror_input(scratch, *, _opener=None):
    """Yield a seekable scratch file and small provenance, then close the file.

    A future reviewed worker must provide a bounded Linux scratch mount, an
    enforced total deadline and a verified live approval. This input component
    performs no FITS validation and cannot admit, queue, archive or start jobs.
    The private opener override is for tests.
    """
    if not 0 < EXPECTED_BYTES <= IMAGE_CAP:
        raise MirrorRejected("Fixed image exceeds payload ceiling")
    request = Request(SOURCE, headers={"Accept-Encoding": "identity", "If-Match": ETAG},
                      method="GET")
    opener = build_opener(_NoRedirect()) if _opener is None else _opener
    with TemporaryFile(mode="w+b", dir=scratch) as image:
        try:
            response = opener.open(request, timeout=SOCKET_TIMEOUT)
        except HTTPError as error:
            error.close()
            raise MirrorRejected(f"Mirror returned HTTP {error.code}") from error
        digest = sha256()
        total = 0
        with response:
            _check_response(response)
            while True:
                limit = min(CHUNK, EXPECTED_BYTES - total + 1)
                chunk = response.read(limit)
                if not chunk:
                    break
                if len(chunk) > limit or total + len(chunk) > EXPECTED_BYTES:
                    raise MirrorRejected("Image exceeded declared size")
                image.write(chunk)
                digest.update(chunk)
                total += len(chunk)
        if total != EXPECTED_BYTES:
            raise MirrorRejected("Incomplete image body")
        image.seek(0)
        # Give FITS readers a read-only view without exposing a filesystem path.
        with open(image.fileno(), "rb", closefd=False) as reader:
            yield reader, {
                "url": SOURCE, "etag": ETAG, "bytes": total, "sha256": digest.hexdigest(),
            }
