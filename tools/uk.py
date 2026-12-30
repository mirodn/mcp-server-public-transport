# tools/uk.py
"""
UK public transport tools for MCP server
Uses transportapi.com API
"""

import os
import re
import logging
from typing import Any, Dict
from typing_extensions import Annotated
from pydantic import Field

from core.base import fetch_json, TransportAPIError, READ_ONLY_TOOL, CACHE_TTL_LIVE
from config import UK_BASE_URL

logger = logging.getLogger(__name__)

_SERVICE_ID_RE = re.compile(r"[A-Za-z0-9:_-]+")


def register_uk_tools(mcp):
    """Register UK transport tools with the MCP server"""

    @mcp.tool(
        name="uk_live_departures",
        annotations=READ_ONLY_TOOL,
        description=(
            "Get live departure information for a UK train station using its CRS code "
            "(e.g., 'PAD' for London Paddington, 'MAN' for Manchester Piccadilly). "
            "Uses the TransportAPI station timetables endpoint with live data."
        ),
    )
    async def uk_live_departures(
        station_code: Annotated[
            str,
            Field(
                description="3-letter CRS station code (e.g., 'PAD', 'MAN', 'EDI').",
                min_length=3,
                max_length=3,
            ),
        ]
    ) -> Dict[str, Any]:
        code = station_code.strip().upper() if station_code else ""
        if len(code) != 3:
            raise ValueError("Station code must be exactly 3 characters (CRS code).")

        app_id = os.getenv("UK_TRANSPORT_APP_ID")
        api_key = os.getenv("UK_TRANSPORT_API_KEY")
        if not app_id or not api_key:
            raise TransportAPIError(
                "UK Transport API credentials are not configured. "
                "Set both UK_TRANSPORT_APP_ID and UK_TRANSPORT_API_KEY."
            )

        url = f"{UK_BASE_URL}/train/station_timetables/{code}.json"
        params = {
            "app_id": app_id,
            "app_key": api_key,
            "live": "true",
        }

        try:
            logger.info("🇬🇧 Fetching live departures for UK station: %s", code)
            return await fetch_json(url, params, cache_ttl=CACHE_TTL_LIVE)
        except TransportAPIError as e:
            logger.error("UK live departures fetch failed: %s", e, exc_info=True)
            raise

    @mcp.tool(
        name="uk_service_timetable",
        annotations=READ_ONLY_TOOL,
        description=(
            "Get the full route and stop-by-stop timetable for a UK train service by its ID "
            "(e.g., 'Y70941:2022-08-04', using the '<train_uid>:<YYYY-MM-DD>' segment from "
            "each departure's 'service_timetable.id' URL in uk_live_departures). "
            "Uses the TransportAPI service timetables endpoint."
        ),
    )
    async def uk_service_timetable(
        service_id: Annotated[
            str,
            Field(
                description=(
                    "Train service identifier in '<train_uid>:<YYYY-MM-DD>' format "
                    "(e.g., 'Y70941:2022-08-04'), taken from the '<train_uid>:<YYYY-MM-DD>' part of "
                    "each departure's 'service_timetable.id' URL in uk_live_departures."
                ),
                min_length=1,
            ),
        ],
        live: Annotated[
            bool,
            Field(description="Include real-time train information where available (default true)."),
        ] = True,
    ) -> Dict[str, Any]:
        sid = service_id.strip() if service_id else ""
        if not sid or not _SERVICE_ID_RE.fullmatch(sid):
            raise ValueError("Invalid service ID. Expected format like 'Y70941:2022-08-04'.")

        app_id = os.getenv("UK_TRANSPORT_APP_ID")
        api_key = os.getenv("UK_TRANSPORT_API_KEY")
        if not app_id or not api_key:
            raise TransportAPIError(
                "UK Transport API credentials are not configured. "
                "Set both UK_TRANSPORT_APP_ID and UK_TRANSPORT_API_KEY."
            )

        url = f"{UK_BASE_URL}/train/service_timetables/{sid}.json"
        params = {
            "app_id": app_id,
            "app_key": api_key,
            "live": "true" if live else "false",
        }

        try:
            logger.info("🇬🇧 Fetching service timetable for UK service: %s", sid)
            return await fetch_json(url, params, cache_ttl=CACHE_TTL_LIVE)
        except TransportAPIError as e:
            logger.error("UK service timetable fetch failed: %s", e, exc_info=True)
            raise

    return [uk_live_departures, uk_service_timetable]
