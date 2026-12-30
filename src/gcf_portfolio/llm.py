"""Part C: a small client for a chat model behind an OpenAI-compatible address, such as a model deployed in
Microsoft Foundry. It uses only the standard library.

The key is read from the environment by the caller, kept in memory and sent only in the request header. It is
never printed, logged, written to a file or put in an error message, and neither is the address of the endpoint.
"""
from __future__ import annotations

import json
import random
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

KEY_VARIABLE = "GCF_MODEL_KEY"
AZURE_SUFFIXES = (".openai.azure.com", ".services.ai.azure.com", ".cognitiveservices.azure.com")
AZURE_LEGACY_API_VERSION = "2024-10-21"
RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}


class ModelError(Exception):
    """The model endpoint could not be used. ``status`` is the HTTP status, if there was one."""

    def __init__(self, message: str, status: int = None):
        super().__init__(message)
        self.status = status


class _HttpError(Exception):
    def __init__(self, status: int, body: str, retry_after: float = None):
        super().__init__(f"HTTP {status}")
        self.status, self.body, self.retry_after = status, body or "", retry_after


def _context() -> ssl.SSLContext:
    try:
        import certifi                      # present in most installations; needed on some macOS Pythons
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:                       # noqa: BLE001 - any problem here means "use the system store"
        return ssl.create_default_context()


def post_json(url: str, headers: dict, body: dict, timeout: float) -> dict:
    """Send one JSON request and return the JSON answer. Headers never appear in an error."""
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST")
    request.add_header("Content-Type", "application/json")
    request.add_header("Accept", "application/json")
    for name, value in headers.items():
        request.add_header(name, value)
    options = {"timeout": timeout}
    if url.lower().startswith("https://"):
        options["context"] = _context()
    try:
        with urllib.request.urlopen(request, **options) as response:
            text = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        try:
            text = error.read().decode("utf-8", errors="replace")
        except Exception:                   # noqa: BLE001
            text = ""
        try:
            wait = float(error.headers.get("Retry-After")) if error.headers and error.headers.get("Retry-After") else None
        except (TypeError, ValueError):
            wait = None
        raise _HttpError(error.code, text, wait) from None
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
        raise ConnectionError(type(error).__name__) from None
    try:
        answer = json.loads(text)
    except ValueError:
        raise ConnectionError("the answer was not JSON") from None
    if not isinstance(answer, dict):
        raise ConnectionError("the answer was not a JSON object")
    return answer


def base_url(address: str) -> str:
    """The address as people paste it from a portal, turned into the base of the chat-completions route."""
    address = address.strip().strip('"').strip("'")
    if not address.lower().startswith("http"):
        address = "https://" + address
    parsed = urlparse(address)
    host = parsed.netloc.lower()
    if host.endswith(AZURE_SUFFIXES):
        return f"https://{host}/openai/v1"
    path = parsed.path.rstrip("/")
    if path.endswith("/chat/completions"):
        path = path[: -len("/chat/completions")]
    return f"{parsed.scheme}://{parsed.netloc}{path}"


class ChatClient:
    """Sends chat requests, retries when the service is busy, and adapts to what the service accepts."""

    def __init__(self, address: str, model: str, key: str, timeout: float = 180.0, max_retries: int = 7,
                 max_wait: float = 90.0, send=post_json, sleep=time.sleep):
        if not key:
            raise ModelError(f"no key: the run script asks for it at a hidden prompt and sets {KEY_VARIABLE}")
        self.base = base_url(address)
        self.host = urlparse(self.base).netloc.lower()
        self.model = model
        self.timeout, self.max_retries, self.max_wait = timeout, max_retries, max_wait
        self._key, self._send, self._sleep = key, send, sleep
        azure = self.host.endswith(AZURE_SUFFIXES)
        self._auth = ["bearer", "api-key"] if azure else ["bearer"]
        self._routes = ["v1", "azure-legacy"] if azure else ["v1"]
        self.calls = self.retries = 0
        self.dropped = []                   # optional settings the service refused

    def __repr__(self):                     # never show the key or the address
        return f"ChatClient(model={self.model!r})"

    def _headers(self) -> dict:
        return {"api-key": self._key} if self._auth[0] == "api-key" else {"Authorization": f"Bearer {self._key}"}

    def _url(self) -> str:
        if self._routes[0] == "azure-legacy":
            return (f"https://{self.host}/openai/deployments/{self.model}/chat/completions"
                    f"?api-version={AZURE_LEGACY_API_VERSION}")
        return f"{self.base}/chat/completions"

    def chat(self, messages: list, **settings) -> dict:
        """One chat completion. ``settings`` are optional parameters such as temperature or seed; one that the
        service refuses is dropped, noted in ``dropped`` and not sent again."""
        body = {"model": self.model, "messages": messages}
        body.update({name: value for name, value in settings.items() if name not in self.dropped})
        attempt = 0
        while True:
            try:
                self.calls += 1
                return self._send(self._url(), self._headers(), body, self.timeout)
            except _HttpError as error:
                message = _message(error.body)
                if error.status in (401, 403) and len(self._auth) > 1:
                    self._auth.pop(0)
                    continue
                if error.status == 404 and len(self._routes) > 1:
                    self._routes.pop(0)
                    continue
                if error.status == 400:
                    refused = [name for name in settings if name in body and name in message]
                    if refused:
                        for name in refused:
                            body.pop(name)
                            self.dropped.append(name)
                        continue
                if error.status in RETRY_STATUS and attempt < self.max_retries:
                    attempt += 1
                    self.retries += 1
                    wait = error.retry_after if error.retry_after is not None else 2.0 ** attempt
                    self._sleep(min(self.max_wait, wait) + random.uniform(0, 0.25))
                    continue
                raise ModelError(f"the model endpoint answered HTTP {error.status}: {message[:300]}",
                                 error.status) from None
            except ConnectionError as error:
                if attempt < self.max_retries:
                    attempt += 1
                    self.retries += 1
                    self._sleep(min(self.max_wait, 2.0 ** attempt))
                    continue
                raise ModelError(f"the model endpoint could not be reached ({error})") from None


def _message(body: str) -> str:
    try:
        payload = json.loads(body)
        inner = payload.get("error") if isinstance(payload.get("error"), dict) else payload
        return str(inner.get("message") or body)
    except (ValueError, AttributeError):
        return body


def answer_text(response: dict) -> str:
    """The text of the first choice of a chat completion, or an empty string."""
    try:
        return response["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        return ""
