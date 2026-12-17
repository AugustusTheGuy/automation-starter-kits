# LiveKit command bridge

A phrase table for a TV remote. LiveKit carries the text. This folder does not embed a voice model and it does not ship an iOS app.

`command_from_speech("volume up")` returns `{"kind": "key", "key": "KEY_VOLUP"}`. Unknown phrases return `None`.

The iOS remote that consumes these commands is not in this repository. Wire a LiveKit room like this:

1. Create a room on a LiveKit server you control.
2. Give the remote a room URL and a short-lived token. Do not commit the token.
3. Publish a UTF-8 text data message from the speaker side.
4. The remote calls `command_from_speech` and sends the result to the TV.

```bash
python3 -m unittest livekit-command-bridge/test_commands.py
```
