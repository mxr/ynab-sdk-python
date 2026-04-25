# coding: utf-8

import json
import re
import ssl
from typing import Optional

import aiohttp

from ynab.exceptions import ApiException, ApiValueError
from ynab.rest import SUPPORTED_SOCKS_PROXIES, is_socks_proxy_url

AsyncRESTResponseType = aiohttp.ClientResponse


class AsyncRESTResponse:
    def __init__(self, resp) -> None:
        self.response = resp
        self.status = resp.status
        self.reason = resp.reason
        self.data = None

    async def read(self):
        if self.data is None:
            self.data = await self.response.read()
        return self.data

    @property
    def headers(self):
        """Returns a dictionary of response headers."""
        return self.response.headers

    def getheaders(self):
        """Returns a dictionary of the response headers; use ``headers`` instead."""
        return self.response.headers

    def getheader(self, name, default=None):
        """Returns a given response header; use ``headers.get()`` instead."""
        return self.response.headers.get(name, default)


class AsyncRESTClientObject:
    def __init__(self, configuration) -> None:
        self.configuration = configuration
        self.proxy: Optional[str] = configuration.proxy
        self.proxy_headers = configuration.proxy_headers
        self.session: Optional[aiohttp.ClientSession] = None

    def _build_connector(self):
        ssl_context = None
        if not self.configuration.verify_ssl:
            ssl_context = False
        else:
            ssl_context = ssl.create_default_context(cafile=self.configuration.ssl_ca_cert)
            if self.configuration.cert_file:
                ssl_context.load_cert_chain(self.configuration.cert_file, self.configuration.key_file)
            if self.configuration.assert_hostname is not None:
                ssl_context.check_hostname = bool(self.configuration.assert_hostname)

        return aiohttp.TCPConnector(limit=self.configuration.connection_pool_maxsize, ssl=ssl_context)

    async def _get_session(self):
        if self.session is None or self.session.closed:
            if self.proxy and is_socks_proxy_url(self.proxy):
                supported = ", ".join(sorted(SUPPORTED_SOCKS_PROXIES))
                raise ApiValueError(f"SOCKS proxies ({supported}) are not supported by the async aiohttp transport.")
            self.session = aiohttp.ClientSession(connector=self._build_connector())
        return self.session

    async def close(self):
        if self.session is not None:
            await self.session.close()

    def _timeout(self, request_timeout):
        if request_timeout is None:
            return None
        if isinstance(request_timeout, (int, float)):
            return aiohttp.ClientTimeout(total=request_timeout)
        if isinstance(request_timeout, tuple) and len(request_timeout) == 2:
            return aiohttp.ClientTimeout(sock_connect=request_timeout[0], sock_read=request_timeout[1])
        return None

    async def request(self, method, url, headers=None, body=None, post_params=None, _request_timeout=None):
        """Perform async requests."""
        method = method.upper()
        assert method in ["GET", "HEAD", "DELETE", "POST", "PUT", "PATCH", "OPTIONS"]

        if post_params and body:
            raise ApiValueError("body parameter cannot be used with post_params parameter.")

        post_params = post_params or {}
        headers = headers or {}
        request_kwargs = {
            "headers": headers,
            "timeout": self._timeout(_request_timeout),
        }
        if self.proxy:
            request_kwargs["proxy"] = self.proxy
            request_kwargs["proxy_headers"] = self.proxy_headers

        try:
            if method in ["POST", "PUT", "PATCH", "OPTIONS", "DELETE"]:
                content_type = headers.get("Content-Type")
                if not content_type or re.search("json", content_type, re.IGNORECASE):
                    request_kwargs["data"] = None if body is None else json.dumps(body)
                elif content_type == "application/x-www-form-urlencoded":
                    request_kwargs["data"] = post_params
                elif content_type == "multipart/form-data":
                    del headers["Content-Type"]
                    request_kwargs["data"] = [(a, json.dumps(b)) if isinstance(b, dict) else (a, b) for a, b in post_params]
                elif isinstance(body, (str, bytes)):
                    request_kwargs["data"] = body
                elif headers["Content-Type"].startswith("text/") and isinstance(body, bool):
                    request_kwargs["data"] = "true" if body else "false"
                else:
                    msg = """Cannot prepare a request message for provided
                             arguments. Please check that your arguments match
                             declared content type."""
                    raise ApiException(status=0, reason=msg)

            session = await self._get_session()
            response = await session.request(method, url, **request_kwargs)
        except aiohttp.ClientSSLError as e:
            msg = "\n".join([type(e).__name__, str(e)])
            raise ApiException(status=0, reason=msg)

        return AsyncRESTResponse(response)
