import pytest
from fastmcp import FastMCP

from tools import (
    register_be_tools,
    register_ch_tools,
    register_it_tools,
    register_no_tools,
    register_pt_tools,
    register_uk_tools,
    register_vbb_tools,
)

ALL_PROVIDERS = [
    register_be_tools,
    register_ch_tools,
    register_it_tools,
    register_no_tools,
    register_pt_tools,
    register_uk_tools,
    register_vbb_tools,
]


@pytest.mark.unit
async def test_all_tools_are_read_only():
    server = FastMCP("test-all")
    for register in ALL_PROVIDERS:
        register(server)

    tools = await server._list_tools()
    assert tools
    for tool in tools:
        assert tool.annotations is not None, tool.name
        assert tool.annotations.readOnlyHint is True, tool.name
        assert tool.annotations.openWorldHint is True, tool.name


@pytest.fixture
def startup(monkeypatch):
    """Run the real CLI setup against a fresh server, without starting transport."""
    import sys

    import server

    for name in ("MCP_REGIONS", "UK_TRANSPORT_APP_ID", "UK_TRANSPORT_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    instance = FastMCP("test-startup")
    monkeypatch.setattr(server, "mcp", instance)
    monkeypatch.setattr(instance, "run", lambda **kwargs: None)
    # Keep CLI logging configuration from replacing pytest's handlers.
    monkeypatch.setattr(server.logging, "basicConfig", lambda **kwargs: None)

    def start(*args):
        monkeypatch.setattr(sys, "argv", ["server.py", *args])
        server.main()
        return instance

    return start


async def tool_regions(instance):
    return {tool.name.split("_", 1)[0] for tool in await instance._list_tools()}


@pytest.mark.unit
async def test_region_selection_defaults(startup):
    assert await tool_regions(startup()) == {"ch", "be", "no", "vbb", "pt", "it"}


@pytest.mark.unit
async def test_region_selection_cli(startup):
    assert await tool_regions(startup("--regions", " ch, IT,ch ")) == {"ch", "it"}


@pytest.mark.unit
async def test_region_selection_environment(startup, monkeypatch):
    monkeypatch.setenv("MCP_REGIONS", "BE,NO")
    assert await tool_regions(startup()) == {"be", "no"}


@pytest.mark.unit
async def test_region_selection_cli_overrides_environment(startup, monkeypatch):
    monkeypatch.setenv("MCP_REGIONS", "invalid")
    assert await tool_regions(startup("--regions", "VBB")) == {"vbb"}


@pytest.mark.unit
@pytest.mark.parametrize("regions", ["", "CH,", "CH,FR", "all"])
def test_region_selection_invalid_cli(startup, regions, capsys):
    with pytest.raises(SystemExit) as exc:
        startup("--regions", regions)
    assert exc.value.code == 2
    assert "supported regions" in capsys.readouterr().err


@pytest.mark.unit
def test_region_selection_invalid_environment(startup, monkeypatch, capsys):
    monkeypatch.setenv("MCP_REGIONS", "FR")
    with pytest.raises(SystemExit) as exc:
        startup()
    assert exc.value.code == 2
    assert "supported regions" in capsys.readouterr().err


@pytest.mark.unit
async def test_region_selection_uk_credentialed_defaults(startup, monkeypatch):
    monkeypatch.setenv("UK_TRANSPORT_APP_ID", "test-id")
    monkeypatch.setenv("UK_TRANSPORT_API_KEY", "test-key")
    assert await tool_regions(startup()) == {"ch", "be", "no", "vbb", "pt", "it", "uk"}


@pytest.mark.unit
async def test_region_selection_uk_with_credentials(startup, monkeypatch):
    monkeypatch.setenv("UK_TRANSPORT_APP_ID", "test-id")
    monkeypatch.setenv("UK_TRANSPORT_API_KEY", "test-key")
    assert await tool_regions(startup("--regions", "UK")) == {"uk"}


@pytest.mark.unit
async def test_region_selection_uk_unselected(startup, monkeypatch):
    monkeypatch.setenv("UK_TRANSPORT_APP_ID", "test-id")
    monkeypatch.setenv("UK_TRANSPORT_API_KEY", "test-key")
    assert await tool_regions(startup("--regions", "CH")) == {"ch"}


@pytest.mark.unit
async def test_region_selection_uk_disabled(startup, monkeypatch):
    monkeypatch.setenv("UK_TRANSPORT_APP_ID", "test-id")
    monkeypatch.setenv("UK_TRANSPORT_API_KEY", "test-key")
    assert await tool_regions(startup("--regions", "UK,CH", "--disable-uk")) == {"ch"}


@pytest.mark.unit
async def test_region_selection_uk_missing_credentials(startup):
    assert await tool_regions(startup("--regions", "UK,CH")) == {"ch"}


@pytest.mark.unit
@pytest.mark.parametrize("extra_args", [[], ["--disable-uk"]])
def test_region_selection_no_available_tools(startup, extra_args, capsys):
    with pytest.raises(SystemExit) as exc:
        startup("--regions", "UK", *extra_args)
    assert exc.value.code == 2
    assert "No tools available" in capsys.readouterr().err
