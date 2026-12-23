"""Optional non-blocking feedback; no audio service is needed to study."""

import logging
from pathlib import Path
import sys

ASSETS = Path(__file__).resolve().parent / "assets"


class FocusSounds:
    def __init__(self, page):
        self.page = page
        self.players = {}

    async def play(self, cue, enabled):
        if not enabled:
            return
        try:
            name = f"{cue}.wav"
            if sys.platform == "win32":
                import winsound
                winsound.PlaySound(str(ASSETS / name), winsound.SND_FILENAME |
                                   winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            else:
                import flet_audio as audio
                if cue not in self.players:
                    player = audio.Audio(src=name, release_mode=audio.ReleaseMode.STOP)
                    self.page.services.append(player)
                    self.page.update()
                    self.players[cue] = player
                await self.players[cue].play()
        except Exception:
            # A missing playback device/plugin must not invalidate a saved action.
            logging.getLogger(__name__).warning("Cannot play focus sound %s", cue, exc_info=True)
