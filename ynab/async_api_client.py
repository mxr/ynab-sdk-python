from ynab import async_rest
from ynab.api_client import ApiClient, RequestSerialized
from ynab.configuration import Configuration
from ynab.exceptions import ApiException


class AsyncApiClient(ApiClient):
    _default = None

    def __init__(self, configuration=None, header_name=None, header_value=None, cookie=None) -> None:
        if configuration is None:
            configuration = Configuration.get_default()
        self.configuration = configuration

        self.rest_client = async_rest.AsyncRESTClientObject(configuration)
        self.default_headers = {}
        if header_name is not None:
            self.default_headers[header_name] = header_value
        self.cookie = cookie
        self.user_agent = "OpenAPI-Generator/4.0.0/python"
        self.client_side_validation = configuration.client_side_validation

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        await self.close()

    async def close(self):
        await self.rest_client.close()

    @classmethod
    def get_default(cls):
        if cls._default is None:
            cls._default = AsyncApiClient()
        return cls._default

    @classmethod
    def set_default(cls, default):
        cls._default = default

    async def call_api(self, method, url, header_params=None, body=None, post_params=None, _request_timeout=None) -> async_rest.AsyncRESTResponse:
        """Makes the HTTP request asynchronously."""
        try:
            response_data = await self.rest_client.request(
                method, url, headers=header_params, body=body, post_params=post_params, _request_timeout=_request_timeout
            )
        except ApiException as e:
            raise e

        return response_data
