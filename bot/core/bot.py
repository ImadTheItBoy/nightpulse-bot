"""Discord bot runtime for NightPulse."""

from __future__ import annotations

import logging
from typing import cast

import discord
from discord import app_commands
from discord.ext import commands

from bot.core.config import Settings
from bot.music.exceptions import MusicError
from bot.services.lavalink import LavalinkService
from bot.services.lyrics import LyricsService
from bot.services.settings_store import GuildSettingsStore
from bot.utils.embeds import error_embed, warning_embed
from bot.views.music_controls import MusicControlsView


class NightPulseTree(app_commands.CommandTree):
    """Custom command tree with centralized error handling."""

    async def on_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        bot = cast("NightPulseBot", self.client)
        await bot.handle_app_command_error(interaction, error)


class NightPulseBot(commands.Bot):
    """Main bot implementation."""

    def __init__(self, settings: Settings) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        intents.voice_states = True

        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=intents,
            tree_cls=NightPulseTree,
            allowed_mentions=discord.AllowedMentions.none(),
        )

        self.settings = settings
        self.logger = logging.getLogger("nightpulse.bot")
        self.guild_settings = GuildSettingsStore(settings.guild_settings_path)
        self.lavalink = LavalinkService(settings)
        self.lyrics = LyricsService(api_key=settings.lyrics_api_key_value)

    async def setup_hook(self) -> None:
        """Load extensions, persistent views, and Lavalink."""
        self.add_view(MusicControlsView(self))

        for extension in ("bot.cogs.music", "bot.cogs.admin"):
            await self.load_extension(extension)
            self.logger.info("Loaded extension %s", extension)

        await self.lavalink.connect(self)

    async def on_ready(self) -> None:
        """Log the successful login event."""
        if self.user is None:
            return
        self.logger.info("NightPulse connected as %s (%s)", self.user, self.user.id)

    async def handle_app_command_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ) -> None:
        """Render user-friendly app command errors."""
        original = getattr(error, "original", error)

        if isinstance(original, MusicError):
            embed = error_embed("Music Error", str(original))
            await self._respond(interaction, embed)
            return

        if isinstance(original, app_commands.CommandOnCooldown):
            embed = warning_embed(
                "Cooldown Active",
                f"Take a breath and try again in `{original.retry_after:.1f}` seconds.",
            )
            await self._respond(interaction, embed)
            return

        if isinstance(original, app_commands.MissingPermissions):
            embed = error_embed("Permissions Required", "You do not have permission to use that command.")
            await self._respond(interaction, embed)
            return

        if isinstance(original, app_commands.BotMissingPermissions):
            embed = error_embed(
                "Bot Permissions Missing",
                "NightPulse is missing one or more permissions required to complete that action.",
            )
            await self._respond(interaction, embed)
            return

        self.logger.exception("Unhandled app command error", exc_info=original)
        embed = error_embed(
            "Unexpected Error",
            "Something went wrong behind the velvet curtain. Check the logs and try again.",
        )
        await self._respond(interaction, embed)

    async def _respond(self, interaction: discord.Interaction, embed: discord.Embed) -> None:
        if interaction.response.is_done():
            await interaction.followup.send(embed=embed, ephemeral=True)
        else:
            await interaction.response.send_message(embed=embed, ephemeral=True)
