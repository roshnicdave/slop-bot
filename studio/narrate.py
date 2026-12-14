"""Run on the configured AWS voice host with one JSON request on stdin."""

import base64
import json
from pathlib import Path
import re
import sys
import tempfile

from cyberquiz import fish_voice, store


def main():
    request = json.load(sys.stdin)
    job = request["episode"]
    segments = request["segments"]
    cfg = store.config()
    if not re.fullmatch(r"series-[a-z0-9-]{1,48}", job):
        raise ValueError("Use a stable episode identifier")
    if (
        not cfg.get("series_enabled")
        or not cfg["generation_enabled"]
        or cfg["voice_provider"] != "fish"
    ):
        raise ValueError("Series narration disabled")
    if not 1 <= len(segments) <= 16 or any(
        not re.fullmatch(r"take[0-9]+v[0-9]+", name) or not text.strip()
        for name, text in segments.items()
    ):
        raise ValueError("Expected one to sixteen named takes")
    db = store.connect()
    with tempfile.TemporaryDirectory() as folder:
        takes = [
            (name, text, Path(folder) / (name + ".wav"))
            for name, text in segments.items()
        ]
        fish_voice.narrate(db, job, cfg["fish_voice_reference_id"], takes, cfg)
        print(
            json.dumps(
                {
                    name: base64.b64encode(path.read_bytes()).decode()
                    for name, _, path in takes
                }
            )
        )


if __name__ == "__main__":
    main()
