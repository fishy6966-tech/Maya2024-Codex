"""Adapt API requests to the existing panel's tool and turn messages."""
import json
import uuid
from urllib.parse import urlencode, urlsplit, unquote
from urllib.request import getproxies, proxy_bypass

from PySide2 import QtCore as C, QtNetwork as N

from . import providers, api_effort


class ApiTransport(C.QObject):
    received = C.Signal(object)
    failed = C.Signal(str)

    def __init__(self, provider, key, parent=None, gateway=None):
        super().__init__(parent)
        self.gateway = gateway
        self.provider = gateway.protocol if gateway else provider
        self.root = gateway.root if gateway else providers.PROVIDERS[provider].root
        self.key = key
        self.network = N.QNetworkAccessManager(self)
        host = urlsplit(self.root).hostname
        proxy = getproxies().get("https")
        if gateway and gateway.network == "direct":
            self.network.setProxy(N.QNetworkProxy(N.QNetworkProxy.NoProxy))
        elif proxy and not proxy_bypass(host):
            try:
                address = urlsplit(proxy if "://" in proxy else "http://" + proxy)
                kind = {"http": N.QNetworkProxy.HttpProxy,
                        "socks5": N.QNetworkProxy.Socks5Proxy}.get(address.scheme)
                if kind is not None and address.hostname:
                    self.network.setProxy(N.QNetworkProxy(
                        kind, address.hostname, address.port or (1080 if address.scheme == "socks5" else 80),
                        unquote(address.username or ""), unquote(address.password or "")))
            except ValueError:
                pass
        self.pending = set()
        self.thread = None
        self.turn = None
        self.batch = []
        self.waiting = None
        self.tool_count = 0
        self.model_specs = {}
        self.closed = False

    def start(self):
        pass

    def close(self):
        self.closed = True
        self.key = ""
        self.turn = self.waiting = None
        self.batch.clear()
        self._abort()

    def _abort(self):
        for reply in list(self.pending):
            self.pending.discard(reply)
            reply.abort()

    def _http(self, path, body, done, error):
        url = self.root + path
        request = N.QNetworkRequest(C.QUrl(url))
        request.setAttribute(N.QNetworkRequest.RedirectPolicyAttribute, N.QNetworkRequest.ManualRedirectPolicy)
        request.setHeader(N.QNetworkRequest.ContentTypeHeader, "application/json")
        for name, value in providers.headers(self.provider, self.key).items():
            request.setRawHeader(name.encode("ascii"), value.encode("ascii"))
        reply = (self.network.get(request) if body is None else
                 self.network.post(request, json.dumps(body, ensure_ascii=False).encode("utf8")))
        self.pending.add(reply)

        def finished():
            active = reply in self.pending and not self.closed
            self.pending.discard(reply)
            try:
                if not active:
                    return
                status = reply.attribute(N.QNetworkRequest.HttpStatusCodeAttribute)
                if status is None:
                    network_error = reply.error()
                    hint = {
                        N.QNetworkReply.HostNotFoundError: "无法解析 API 域名",
                        N.QNetworkReply.RemoteHostClosedError: "服务器或代理提前关闭连接",
                        N.QNetworkReply.ConnectionRefusedError: "服务器拒绝连接",
                        N.QNetworkReply.TimeoutError: "连接超时",
                        N.QNetworkReply.SslHandshakeFailedError: "HTTPS 证书或握手校验失败",
                        N.QNetworkReply.ProxyConnectionRefusedError: "代理拒绝连接",
                        N.QNetworkReply.ProxyConnectionClosedError: "代理提前关闭连接",
                    }.get(network_error, "网络连接失败")
                    error(f"{hint}（网络错误 {int(network_error)}）。")
                elif 300 <= status < 400:
                    error(f"HTTP {status} 跳转。请填写中转站提供的最终 API 基础地址。")
                elif not 200 <= status < 300:
                    hint = {401: "请检查 API Key", 403: "请检查 API Key 和模型权限",
                            402: "请检查余额", 429: "请检查 API 限额和计费",
                            504: "网关等待上游响应超时",
                            524: "网关已连接上游，但等待响应超时"}.get(status, "请检查模型和服务状态")
                    error(f"HTTP {status}，{hint}。")
                else:
                    data = bytes(reply.readAll())
                    content_type = str(reply.header(N.QNetworkRequest.ContentTypeHeader) or "").lower()
                    if "text/html" in content_type or data.lstrip().startswith(b"<"):
                        error(f"{path.partition('?')[0]} 返回了网页。请核对站点提供的 API 基础地址，或检查是否有网页验证。")
                        return
                    try:
                        value = json.loads(data)
                    except (ValueError, UnicodeError):
                        error("API 返回了无法读取的 JSON。")
                        return
                    try:
                        done(value)
                    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
                        error("API 响应格式与当前协议不符。")
            finally:
                reply.deleteLater()

        reply.finished.connect(finished)

    def _result(self, request, result=None, error=None):
        if error:
            self.received.emit({"id": request["id"], "error": {"message": error}})
        else:
            self.received.emit({"id": request["id"], "result": result or {}})

    def _catalogue(self, request, accumulated=None, cursor=None, page=0):
        if accumulated is None:
            accumulated = []
        params = {}
        if self.provider == "gemini":
            params = {"pageSize": 100, **({"pageToken": cursor} if cursor else {})}
        elif self.provider == "claude":
            params = {"limit": 100, **({"after_id": cursor} if cursor else {})}
        suffix = "?" + urlencode(params) if params else ""

        def done(response):
            accumulated.extend(providers.models(self.provider, response, custom=self.gateway is not None))
            next_page = (response.get("nextPageToken") if self.provider == "gemini" else
                         response.get("last_id") if self.provider == "claude" and response.get("has_more") else None)
            if next_page and next_page != cursor and page < 9:
                self._catalogue(request, accumulated, next_page, page + 1)
            else:
                self._model_list(request, accumulated)

        self._http("/models" + suffix, None, done, lambda msg: self._result(request, error=msg))

    def _model_list(self, request, options):
        self.model_specs = {row["model"]: row for row in options}
        self._result(request, {"data": list(self.model_specs.values())})

    def send(self, request):
        if self.closed:
            return
        method = request.get("method")
        params = request.get("params") or {}
        if method is None and "id" in request:
            self._tool_result(request)
        elif method == "model/list":
            if self.gateway and self.gateway.model:
                spec = api_effort.model_spec(self.provider, self.gateway.model, custom=True)
                self._model_list(request, [spec])
            else:
                self._catalogue(request)
        elif method == "thread/start":
            self.thread = uuid.uuid4().hex
            self._result(request, {"thread": {"id": self.thread}})
        elif method == "thread/unsubscribe":
            self.thread = None
        elif method == "turn/start":
            if self.turn or not self.thread or self.thread != params.get("threadId"):
                return self._result(request, error="对话状态已变化，请重试。")
            try:
                model = params["model"]
                self.turn = providers.Turn(self.provider, model, params["input"], custom=self.gateway is not None,
                                           effort=params.get("effort"), spec=self.model_specs.get(model))
            except (ValueError, KeyError, TypeError) as exc:
                return self._result(request, error=str(exc))
            self.turn_id = uuid.uuid4().hex
            self.tool_count = 0
            self._result(request, {"turn": {"id": self.turn_id}})
            self._next()
        elif method == "turn/interrupt":
            self._result(request)
            self._abort()
            if self.turn:
                self._complete("interrupted")
        elif "id" in request:
            self._result(request, error="此连接不支持该操作。")

    def _event(self, method, **params):
        self.received.emit(dict(method=method, params=dict(threadId=self.thread, turnId=self.turn_id, **params)))

    def _next(self):
        path, body = self.turn.request()
        def failed(message):
            if message.startswith(("HTTP 504", "HTTP 524")) and self.tool_count:
                message += " 本轮已处理部分 Maya 工具请求，请先查看场景再重试。"
            if message.startswith(("HTTP 400", "HTTP 422")) and self.turn.effort not in (None, "default"):
                message += " 当前模型或协议可能不接受这一推理档位。可改回「默认」再试。"
                if self.provider == "chat":
                    message += " 需要推理和 Maya 工具调用时，可检查中转站是否提供 OpenAI Responses。"
            self._complete("failed", message)
        self._http(path, body, self._message, failed)

    def _message(self, response):
        text, calls, complete = self.turn.parse(response)
        if text:
            self._event("item/completed", item=dict(type="agentMessage", id=uuid.uuid4().hex, text=text))
        if not complete:
            self._complete("failed", "模型提前结束，未执行这次返回的工具调用。")
        elif not calls:
            self._complete("completed")
        elif self.tool_count + len(calls) > 24:
            self._complete("failed", "本轮工具调用达到上限。")
        else:
            self.tool_count += len(calls)
            self.batch = list(reversed(calls))
            self._dispatch()

    def _dispatch(self):
        if not self.batch:
            self.turn.commit_results()
            self._next()
            return
        call_id, name, args = self.batch.pop()
        request_id = uuid.uuid4().hex
        self.waiting = request_id, call_id, name
        self.received.emit(dict(
            id=request_id, method="item/tool/call",
            params=dict(tool=name, arguments=args, threadId=self.thread, turnId=self.turn_id),
        ))

    def _tool_result(self, request):
        if not self.waiting or self.waiting[0] != request["id"]:
            return
        _, call_id, name = self.waiting
        self.waiting = None
        result = request.get("result") or {}
        text = "\n".join(item["text"] for item in result.get("contentItems", []))
        if text.startswith(("User denied.", "Scene changed since review.")):
            self._complete("failed", "脚本未获允许，本轮已停止。")
            return
        self.turn.add_result(call_id, name, text or "Tool returned no result.", result.get("success", False))
        self._dispatch()

    def _complete(self, status, error=None):
        self.turn = self.waiting = None
        self.batch.clear()
        data = dict(id=self.turn_id, status=status)
        if error:
            data["error"] = {"message": error}
        self._event("turn/completed", turn=data)
