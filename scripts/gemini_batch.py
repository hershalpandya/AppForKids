"""Submit and retrieve file-backed Gemini Batch API jobs."""

import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from http.client import HTTPResponse
from typing import Any, cast
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from release import ReleaseError

HOST = "https://generativelanguage.googleapis.com"


class BatchRequestError(ReleaseError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"Gemini Batch HTTP {status}: {message}")
        self.status = status


@contextmanager
def request(
    url: str, key: str, data: bytes | None = None, headers: Mapping[str, str] | None = None
) -> Iterator[HTTPResponse]:
    origin = urlsplit(url)
    if f"{origin.scheme}://{origin.netloc}" != HOST:
        raise ReleaseError("Unexpected Gemini Batch URL origin")
    req = Request(url, data=data, headers={"x-goog-api-key": key, **(headers or {})})
    try:
        with urlopen(req, timeout=120) as response:
            yield cast(HTTPResponse, response)
    except HTTPError as error:
        with error:
            try:
                message = json.load(error).get("error", {}).get("message", error.reason)
            except (ValueError, AttributeError) as unreadable:
                del unreadable
                message = error.reason
        raise BatchRequestError(error.code, message) from error
    except (TimeoutError, URLError) as error:
        raise ReleaseError(
            "Gemini Batch connection failed. Check the saved job before retrying."
        ) from error


def json_body(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode()


def upload(key: str, display: str, rows: Iterator[dict[str, Any]]) -> str:
    data = b"".join(json_body(row) + b"\n" for row in rows)
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Upload-Protocol": "resumable",
        "X-Goog-Upload-Command": "start",
        "X-Goog-Upload-Header-Content-Type": "application/jsonl",
        "X-Goog-Upload-Header-Content-Length": str(len(data)),
    }
    address = f"{HOST}/upload/v1beta/files"
    with request(address, key, json_body({"file": {"display_name": display}}), headers) as response:
        upload_url = response.headers.get("x-goog-upload-url")
    if not upload_url:
        raise ReleaseError("Gemini omitted the Batch upload URL")
    with request(
        upload_url,
        key,
        data,
        {
            "Content-Type": "application/jsonl",
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
        },
    ) as response:
        result = json.load(response)
    filename = result.get("file", {}).get("name")
    if not isinstance(filename, str) or not filename.startswith("files/"):
        raise ReleaseError("Gemini omitted the uploaded Batch file name")
    return filename


def submit(key: str, model: str, display: str, source: str) -> str:
    body = {"batch": {"display_name": display, "input_config": {"file_name": source}}}
    address = f"{HOST}/v1beta/models/{model}:batchGenerateContent"
    with request(address, key, json_body(body), {"Content-Type": "application/json"}) as response:
        result = json.load(response)
    name = result.get("name")
    if not isinstance(name, str) or not name.startswith("batches/"):
        raise ReleaseError("Gemini omitted the Batch job name. Find the job by its display name.")
    return name


def status(key: str, name: str) -> dict[str, Any]:
    if not name.startswith("batches/"):
        raise ReleaseError("Expected a Gemini Batch job name beginning with batches/")
    with request(f"{HOST}/v1beta/{name}", key) as response:
        return cast(dict[str, Any], json.load(response))


def results(key: str, job: dict[str, Any]) -> Iterator[dict[str, Any]]:
    response = job.get("response", {})
    source = response.get("responsesFile") or job.get("metadata", {}).get("output", {}).get(
        "responsesFile"
    )
    if not isinstance(source, str) or not source.startswith("files/"):
        raise ReleaseError("Gemini omitted the Batch results file name")
    with request(f"{HOST}/download/v1beta/{source}:download?alt=media", key) as download:
        for line in download:
            if line.strip():
                yield json.loads(line)
