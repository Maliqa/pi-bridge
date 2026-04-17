"""
protocols/rest_client.py
REST API / HTTP client menggunakan httpx.
Cocok untuk modern DCS, cloud sensor, edge gateway.
"""

import asyncio
import httpx
from typing import Any

from .base import BaseProtocol, TagValue
from core.logger import get_logger

logger = get_logger("rest")


def get_nested(data: dict, path: str) -> Any:
    """
    Ambil nilai dari nested dict menggunakan dot-notation.
    Contoh: "data.temperature" dari {"data": {"temperature": 42.5}}
    """
    keys = path.split(".")
    result = data
    for key in keys:
        if isinstance(result, dict):
            result = result.get(key)
        else:
            return None
    return result


class RestClient(BaseProtocol):
    """
    HTTP REST Client.
    Polling ke endpoint HTTP/HTTPS setiap interval.
    """

    def __init__(self, config: dict):
        super().__init__(config)
        self.http: httpx.AsyncClient = None

    async def connect(self) -> bool:
        try:
            self.http = httpx.AsyncClient(
                timeout=10.0,
                verify=False,  # skip SSL verify untuk self-signed
            )
            self.connected = True
            logger.info("[REST] HTTP client ready")
            return True
        except Exception as e:
            self.connected = False
            logger.error(f"[REST] Init error: {e}")
            return False

    async def read_tag(self, tag_config: dict) -> TagValue:
        pi_tag = tag_config["pi_tag"]
        url = tag_config["url"]
        method = tag_config.get("method", "GET").upper()
        json_path = tag_config.get("json_path", "value")
        headers = tag_config.get("headers", {})
        scale = tag_config.get("scale", 1.0)

        if not self.connected:
            await self.connect()

        try:
            if method == "GET":
                resp = await self.http.get(url, headers=headers)
            elif method == "POST":
                body = tag_config.get("body", {})
                resp = await self.http.post(url, json=body, headers=headers)
            else:
                return self.make_error_value(pi_tag, f"Unsupported method: {method}")

            resp.raise_for_status()
            data = resp.json()

            raw = get_nested(data, json_path)
            if raw is None:
                return self.make_error_value(pi_tag, f"Path '{json_path}' not found in response")

            value = float(raw) * scale
            self.read_count += 1
            return self.make_good_value(pi_tag, value, float(raw))

        except httpx.TimeoutException:
            return self.make_error_value(pi_tag, "Request timeout")
        except httpx.HTTPStatusError as e:
            return self.make_error_value(pi_tag, f"HTTP {e.response.status_code}")
        except Exception as e:
            self.error_count += 1
            return self.make_error_value(pi_tag, str(e))

    async def disconnect(self):
        if self.http:
            await self.http.aclose()
        self.connected = False
