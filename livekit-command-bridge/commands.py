"""Map a short spoken or typed phrase to a TV command.

The LiveKit room is only the transport. This module does not open a socket.
A remote app subscribes to text data messages and calls command_from_speech.
"""
import re

# Order matters: more specific phrases before single words.
_RULES = (
    (re.compile(r"\bvolume up\b|\blouder\b"), {"kind": "key", "key": "KEY_VOLUP"}),
    (re.compile(r"\bvolume down\b|\bquieter\b"), {"kind": "key", "key": "KEY_VOLDOWN"}),
    (re.compile(r"\bmute\b"), {"kind": "key", "key": "KEY_MUTE"}),
    (re.compile(r"\bpower (on|off)\b"), None),  # filled below
    (re.compile(r"\bhdmi\s*([1-3])\b"), None),
    (re.compile(r"\bhome\b"), {"kind": "key", "key": "KEY_HOME"}),
    (re.compile(r"\bback\b"), {"kind": "key", "key": "KEY_RETURN"}),
    (re.compile(r"\bplay\b"), {"kind": "key", "key": "KEY_PLAY"}),
    (re.compile(r"\bpause\b"), {"kind": "key", "key": "KEY_PAUSE"}),
    (re.compile(r"\bchannel up\b"), {"kind": "key", "key": "KEY_CHUP"}),
    (re.compile(r"\bchannel down\b"), {"kind": "key", "key": "KEY_CHDOWN"}),
    (re.compile(r"\bup\b"), {"kind": "key", "key": "KEY_UP"}),
    (re.compile(r"\bdown\b"), {"kind": "key", "key": "KEY_DOWN"}),
    (re.compile(r"\bleft\b"), {"kind": "key", "key": "KEY_LEFT"}),
    (re.compile(r"\bright\b"), {"kind": "key", "key": "KEY_RIGHT"}),
    (re.compile(r"\bok\b|\benter\b|\bselect\b"), {"kind": "key", "key": "KEY_ENTER"}),
)


def command_from_speech(text: str):
    """Return a command dict, or None when the phrase is not a known control."""
    said = (text or "").strip().lower()
    if not said:
        return None
    power = re.search(r"\bpower (on|off)\b", said)
    if power:
        return {"kind": "power", "on": power.group(1) == "on"}
    hdmi = re.search(r"\bhdmi\s*([1-3])\b", said)
    if hdmi:
        return {"kind": "input", "source": f"HDMI{hdmi.group(1)}"}
    for rx, cmd in _RULES:
        if cmd is None:
            continue
        if rx.search(said):
            return dict(cmd)
    return None
