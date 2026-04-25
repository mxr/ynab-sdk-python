import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ynab.async_api.user_api import AsyncUserApi
from ynab.async_api_client import AsyncApiClient
from ynab.async_rest import AsyncRESTClientObject, AsyncRESTResponse


@pytest.fixture
def user_response_body():
    return {"data": {"user": {"id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"}}}


@pytest.fixture
def async_rest_response(user_response_body):
    resp = MagicMock()
    resp.status = 200
    resp.reason = "OK"
    resp.headers = {"content-type": "application/json; charset=utf-8"}
    resp.read = AsyncMock(return_value=json.dumps(user_response_body).encode("utf-8"))
    return AsyncRESTResponse(resp)


@pytest.mark.asyncio
async def test_async_response_deserialize(async_rest_response):
    client = AsyncApiClient()

    await async_rest_response.read()
    result = client.response_deserialize(response_data=async_rest_response, response_types_map={"200": "UserResponse"})

    assert result.status_code == 200
    assert str(result.data.data.user.id) == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    await client.close()


@pytest.mark.asyncio
@patch.object(AsyncApiClient, "call_api", autospec=True)
async def test_async_api_method_awaits_request(mock_call_api, async_rest_response):
    mock_call_api.return_value = async_rest_response
    client = AsyncApiClient()
    user_api = AsyncUserApi(client)

    result = await user_api.get_user()

    assert str(result.data.user.id) == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    mock_call_api.assert_awaited_once()
    async_rest_response.response.read.assert_awaited_once()

    await client.close()


@pytest.mark.asyncio
@patch.object(AsyncRESTClientObject, "close", autospec=True)
async def test_async_api_client_context_manager_closes_rest_client(mock_close):
    async with AsyncApiClient():
        pass

    mock_close.assert_awaited_once()
