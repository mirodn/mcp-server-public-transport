import pytest
from fastmcp import FastMCP
from config import UK_BASE_URL
from core.base import CACHE_TTL_LIVE
from tools.uk import register_uk_tools, TransportAPIError

@pytest.fixture
def mcp():
    server = FastMCP("test-uk")
    register_uk_tools(server)
    return server

@pytest.fixture(autouse=True)
def mock_fetch_json(monkeypatch):
    async def dummy(url, params, **kwargs):
        return {"dummy": True}
    monkeypatch.setattr("tools.uk.fetch_json", dummy)
    return dummy

async def get_tool(mcp, name):
    tools = await mcp._list_tools()
    return next(t for t in tools if t.name == name)

class TestUKTools:

    @pytest.mark.unit
    async def test_uk_live_departures_invalid_code(self, mcp):
        fn = await get_tool(mcp, "uk_live_departures")
        with pytest.raises(ValueError):
            await fn.fn("AB")  # too short

    @pytest.mark.unit
    async def test_uk_live_departures_no_credentials(self, mcp, monkeypatch):
        monkeypatch.delenv("UK_TRANSPORT_APP_ID", raising=False)
        monkeypatch.delenv("UK_TRANSPORT_API_KEY", raising=False)
        fn = await get_tool(mcp, "uk_live_departures")
        with pytest.raises(TransportAPIError):
            await fn.fn("PAD")

    @pytest.mark.unit
    async def test_uk_live_departures_success(self, mcp, monkeypatch):
        monkeypatch.setenv("UK_TRANSPORT_APP_ID", "app")
        monkeypatch.setenv("UK_TRANSPORT_API_KEY", "key")
        fn = await get_tool(mcp, "uk_live_departures")
        result = await fn.fn("PAD")
        assert result == {"dummy": True}

    @pytest.mark.unit
    @pytest.mark.parametrize(
        "service_id",
        ["", "   ", "../PAD", "Y70941:2022-08-04.json", "Y70941:2022-08-04?live=true"],
    )
    async def test_uk_service_timetable_invalid_id(self, mcp, service_id):
        fn = await get_tool(mcp, "uk_service_timetable")
        with pytest.raises(ValueError):
            await fn.fn(service_id)

    @pytest.mark.unit
    async def test_uk_service_timetable_no_credentials(self, mcp, monkeypatch):
        monkeypatch.delenv("UK_TRANSPORT_APP_ID", raising=False)
        monkeypatch.delenv("UK_TRANSPORT_API_KEY", raising=False)
        fn = await get_tool(mcp, "uk_service_timetable")
        with pytest.raises(TransportAPIError):
            await fn.fn("Y70941:2022-08-04")

    @pytest.mark.unit
    @pytest.mark.parametrize(("kwargs", "expected_live"), [({}, "true"), ({"live": False}, "false")])
    async def test_uk_service_timetable_success(self, mcp, monkeypatch, kwargs, expected_live):
        captured = {}

        async def capture_request(url, params, **req_kwargs):
            captured.update({"url": url, "params": params, "kwargs": req_kwargs})
            return {"train_uid": "Y70941", "stops": []}

        monkeypatch.setattr("tools.uk.fetch_json", capture_request)
        monkeypatch.setenv("UK_TRANSPORT_APP_ID", "app")
        monkeypatch.setenv("UK_TRANSPORT_API_KEY", "key")

        fn = await get_tool(mcp, "uk_service_timetable")
        result = await fn.fn(" Y70941:2022-08-04 ", **kwargs)

        assert result == {"train_uid": "Y70941", "stops": []}
        assert captured["url"] == f"{UK_BASE_URL}/train/service_timetables/Y70941:2022-08-04.json"
        assert captured["params"] == {"app_id": "app", "app_key": "key", "live": expected_live}
        assert captured["kwargs"] == {"cache_ttl": CACHE_TTL_LIVE}
