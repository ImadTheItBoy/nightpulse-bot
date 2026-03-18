"""Lavalink connection helpers."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Any

import wavelink

from bot.core.config import Settings
from bot.music.exceptions import NodeUnavailableError


class LavalinkService:
    """Manage NightPulse's Lavalink node connection."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.logger = logging.getLogger("nightpulse.lavalink")
        self._connected = False

    async def connect(self, client: Any) -> None:
        """Connect the Discord client to the configured Lavalink node."""
        if self._connected:
            return

        node = wavelink.Node(
            identifier=self.settings.lavalink_node_identifier,
            uri=self.settings.lavalink_uri,
            password=self.settings.lavalink_password_value,
            retries=None,
            inactive_player_timeout=self.settings.inactivity_timeout,
        )
        await wavelink.Pool.connect(nodes=[node], client=client)
        self._connected = True
        self.logger.info("Connected to Lavalink node '%s'.", self.settings.lavalink_node_identifier)

    def get_node(self) -> wavelink.Node:
        """Return the primary Lavalink node."""
        try:
            return wavelink.Pool.get_node(self.settings.lavalink_node_identifier)
        except Exception:
            nodes: Iterable[wavelink.Node] | None = getattr(wavelink.Pool, "nodes", None)
            if isinstance(nodes, dict) and nodes:
                return next(iter(nodes.values()))
            if nodes:
                return next(iter(nodes))
            raise NodeUnavailableError("No Lavalink node is currently connected.")

    async def fetch_overview(self) -> tuple[wavelink.Node, Any, Any]:
        """Return node, node info, and node stats for diagnostics."""
        node = self.get_node()
        info = await node.fetch_info()
        stats = await node.fetch_stats()
        return node, info, stats
