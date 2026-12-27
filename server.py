"""
MCP Server for Public Transport Data (Multiple Countries)
Supports both STDIO (default) and HTTP-based transport (SSE or Streamable HTTP).
"""
import os
import argparse
import logging
from fastmcp import FastMCP
from tools.ch import register_ch_tools
from tools.uk import register_uk_tools
from tools.be import register_be_tools
from tools.no import register_no_tools
from tools.vbb import register_vbb_tools
from tools.pt import register_pt_tools
from tools.it import register_it_tools
from config import SERVER_NAME

logger = logging.getLogger(__name__)

mcp = FastMCP(SERVER_NAME)

REGION_REGISTRARS = {
    "CH": register_ch_tools,
    "BE": register_be_tools,
    "NO": register_no_tools,
    "VBB": register_vbb_tools,
    "PT": register_pt_tools,
    "IT": register_it_tools,
    "UK": register_uk_tools,
}


def parse_regions(value: str) -> set[str]:
    """Parse a comma-separated list of case-insensitive region codes."""
    regions = {region.strip().upper() for region in value.split(",")}
    if not regions.issubset(REGION_REGISTRARS):
        supported = ", ".join(REGION_REGISTRARS)
        raise argparse.ArgumentTypeError(
            f"expected a comma-separated list of supported regions: {supported}"
        )
    return regions


def main():
    parser = argparse.ArgumentParser(description="Run the Public Transport MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "http"],
        default=os.getenv("MCP_TRANSPORT", "stdio"),
        help="Transport method: stdio (default), sse, or http"
    )
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host to bind for HTTP/SSE transports")
    # Hosting platforms (Cloud Run, Render, ...) inject the port via $PORT
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8080")), help="Port for HTTP/SSE transport")
    # Optional: default to '/mcp/' to avoid 307 redirects
    parser.add_argument("--path", type=str, default="/mcp", help="Path for HTTP/SSE transport")
    # Stateless HTTP: no in-memory sessions and no long-lived streams, needed when
    # running behind a load balancer with multiple / scale-to-zero instances
    parser.add_argument(
        "--stateless",
        action="store_true",
        default=os.getenv("MCP_STATELESS", "").lower() in ("1", "true", "yes"),
        help="Use stateless Streamable HTTP (http transport only)"
    )
    parser.add_argument(
        "--log-level",
        default=os.getenv("LOG_LEVEL", "INFO"),
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Logging level"
    )
    # Optional switch to force-disable UK tools
    parser.add_argument("--disable-uk", action="store_true", help="Disable UK tools even if keys are present")

    parser.add_argument(
        "--regions",
        type=parse_regions,
        default=os.getenv("MCP_REGIONS"),
        metavar="CODE[,CODE...]",
        help="Only register tools for these regions (default: all available regions). "
             "Supported: " + ", ".join(REGION_REGISTRARS) + ". Overrides MCP_REGIONS."
    )

    args = parser.parse_args()

    level_name = (args.log_level or os.getenv("LOG_LEVEL", "INFO")).upper()
    logging.basicConfig(
        level=getattr(logging, level_name, logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        force=True,
    )

    selected = set(REGION_REGISTRARS) if args.regions is None else args.regions
    counts = dict.fromkeys(REGION_REGISTRARS, 0)
    for region, register in REGION_REGISTRARS.items():
        if region not in selected:
            continue
        # The existing UK credential checks and disable switch still apply.
        if region == "UK":
            if args.disable_uk:
                logger.info("UK tools disabled via --disable-uk")
                continue
            if not (os.getenv("UK_TRANSPORT_APP_ID") and os.getenv("UK_TRANSPORT_API_KEY")):
                logger.info("UK tools disabled: missing UK_TRANSPORT_APP_ID or UK_TRANSPORT_API_KEY")
                continue
        counts[region] = len(register(mcp))

    total = sum(counts.values())
    if not total:
        parser.error("No tools available for the selected regions. "
                     "UK requires both credentials and no --disable-uk flag.")
    logger.info(f"{SERVER_NAME} initialized with {total} tools "
                f"({', '.join(f'{region}: {count}' for region, count in counts.items())})")

    # Start transport
    if args.transport == "stdio":
        logger.info("Starting MCP server on STDIO transport")
        mcp.run(transport="stdio")
    elif args.transport == "sse":
        logger.info(f"Starting MCP server on SSE at http://{args.host}:{args.port}{args.path}")
        mcp.run(transport="sse", host=args.host, port=args.port, path=args.path)
    else:  # http (Streamable HTTP)
        mode = "stateless " if args.stateless else ""
        logger.info(f"Starting MCP server on {mode}HTTP-Stream at http://{args.host}:{args.port}{args.path}")
        mcp.run(transport="http", host=args.host, port=args.port, path=args.path, stateless_http=args.stateless)

if __name__ == "__main__":
    main()
