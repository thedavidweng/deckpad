"""Converts the Deck controller's input report into an Xbox Wireless Controller report.

The output is the Xbox Wireless Controller 1914's BLE input report 0x01 without its report ID:
four u16 stick axes centred at 0x8000 with Y pointing down, two 10-bit triggers, a hat (0 neutral,
1 = up, clockwise to 8 = up-left), and the button bytes. Rear buttons, trackpads and the triggers'
digital clicks have no place in it and are dropped.
"""

import struct

from .identity import NEUTRAL_GAMEPAD_REPORT

DECK_STATE_REPORT_SIZE = 64
_DECK_STATE_REPORT_TYPE = 0x09

_TRIGGER_MAX = 1023

_DECK_AXES = struct.Struct("<hhhhhh")
_XBOX_REPORT = struct.Struct("<HHHHHHBBBB")
_DECK_AXES_UNPACK_FROM = _DECK_AXES.unpack_from
_XBOX_REPORT_PACK = _XBOX_REPORT.pack
_XBOX_REPORT_UNPACK = _XBOX_REPORT.unpack

# Deck report byte/bit, Xbox report button byte index/mask, and preview name.
_BUTTONS = (
    ((8, 7), (0, 0x01), "a"),  # A
    ((8, 5), (0, 0x02), "b"),  # B
    ((8, 6), (0, 0x08), "x"),  # X
    ((8, 4), (0, 0x10), "y"),  # Y
    ((8, 3), (0, 0x40), "lb"),  # LB
    ((8, 2), (0, 0x80), "rb"),  # RB
    ((9, 4), (1, 0x04), "view"),  # View
    ((9, 6), (1, 0x08), "menu"),  # Menu
    ((9, 5), (1, 0x10), "guide"),  # Steam -> Guide
    ((10, 6), (1, 0x20), "l3"),  # L3
    ((11, 2), (1, 0x40), "r3"),  # R3
    ((14, 2), (2, 0x01), "share"),  # Quick Access -> Share
)

def _byte_table(mapping):
    """A 256-entry tuple giving a byte's contribution to an Xbox button byte."""
    table = [0] * 256
    for value in range(256):
        bits = 0
        for bit, mask in mapping:
            if value & (1 << bit):
                bits |= mask
        table[value] = bits
    return tuple(table)


# Byte-indexed contributions of Deck bytes 8 and 9 to the Xbox button bytes: a single lookup
# per Deck byte replaces testing each of those button bits in turn.
_B0_FROM_DECK = _byte_table(((7, 0x01), (5, 0x02), (6, 0x08), (4, 0x10), (3, 0x40), (2, 0x80)))
_B1_FROM_DECK = _byte_table(((4, 0x04), (6, 0x08), (5, 0x10)))


# Hat values indexed by the D-pad nibble (deck_state[9] & 0x0F): bit 0 up, bit 1 right,
# bit 2 left, bit 3 down. Opposing pairs cancel; entries unreachable on the Deck are 0.
_DPAD_TO_HAT = (
    0,  # 0x0: nothing
    1,  # 0x1: up
    3,  # 0x2: right
    2,  # 0x3: up+right
    7,  # 0x4: left
    8,  # 0x5: up+left
    0,  # 0x6: left+right cancel
    1,  # 0x7: up (left+right cancel)
    5,  # 0x8: down
    0,  # 0x9: up+down cancel
    4,  # 0xA: down+right
    3,  # 0xB: right (up+down cancel)
    6,  # 0xC: down+left
    7,  # 0xD: left (up+down cancel)
    5,  # 0xE: down (left+right cancel)
    0,  # 0xF: everything cancels
)


AT_REST = NEUTRAL_GAMEPAD_REPORT

# Moonlight's quit combo: Menu + View + LB + RB, and no other button or D-pad direction. Sticks and
# triggers do not count, as in Moonlight.
_QUIT_COMBO = bytes((0, 0x40 | 0x80, 0x04 | 0x08, 0))
_HAT_AND_BUTTONS = slice(12, 16)


def is_deck_state_report(deck_state):
    return len(deck_state) >= DECK_STATE_REPORT_SIZE and deck_state[0] == 0x01 and deck_state[2] == _DECK_STATE_REPORT_TYPE


def is_quit_combo(report):
    return report[_HAT_AND_BUTTONS] == _QUIT_COMBO


def _convert_deck_state(deck_state):
    """The 16-byte Xbox report for a report already known to be Deck state."""
    lt, rt, lx, ly, rx, ry = _DECK_AXES_UNPACK_FROM(deck_state, 44)
    b9 = deck_state[9]

    # The Deck's s16 goes one step further down (-32768) than up (32767). Shifting the upward half
    # by one keeps rest at exactly 0x8000 while full up still reaches 0; full down saturates at 0xFFFF.
    return _XBOX_REPORT_PACK(
        lx + 0x8000,
        (0x7FFF - ly) if ly > 0 else (0xFFFF if ly == -0x8000 else 0x8000 - ly),
        rx + 0x8000,
        (0x7FFF - ry) if ry > 0 else (0xFFFF if ry == -0x8000 else 0x8000 - ry),
        (lt * _TRIGGER_MAX // 0x7FFF) if lt > 0 else 0,
        (rt * _TRIGGER_MAX // 0x7FFF) if rt > 0 else 0,
        _DPAD_TO_HAT[b9 & 0x0F],
        _B0_FROM_DECK[deck_state[8]],
        _B1_FROM_DECK[b9] | (0x20 if deck_state[10] & 0x40 else 0) | (0x40 if deck_state[11] & 0x04 else 0),
        (deck_state[14] >> 2) & 1,
    )


def gamepad_report(deck_state):
    """The 16-byte Xbox report, or None if `deck_state` is another kind of report."""
    if not is_deck_state_report(deck_state):
        return None
    return _convert_deck_state(deck_state)


# Hat position -> D-pad directions held, indexed by hat 0-8.
_HAT_DPAD_NAMES = (
    (),
    ("dpad_up",),
    ("dpad_up", "dpad_right"),
    ("dpad_right",),
    ("dpad_down", "dpad_right"),
    ("dpad_down",),
    ("dpad_down", "dpad_left"),
    ("dpad_left",),
    ("dpad_up", "dpad_left"),
)

def _button_name_table(byte_index):
    """256 tuples naming the known buttons each Xbox button byte represents."""
    return tuple(
        tuple(
            name
            for _deck, (index, mask), name in _BUTTONS
            if index == byte_index and value & mask
        )
        for value in range(256)
    )


_B0_NAMES = _button_name_table(0)
_B1_NAMES = _button_name_table(1)
_TRIGGER_UNIT = tuple(round(value / _TRIGGER_MAX, 3) for value in range(_TRIGGER_MAX + 1))


def describe(report):
    """A report as the controller screen draws it: names of the buttons and D-pad directions held,
    sticks from -1 to 1 with Y pointing down, and triggers from 0 to 1."""
    lx, ly, rx, ry, lt, rt, hat, b0, b1, b2 = _XBOX_REPORT_UNPACK(report)
    held = []
    if b0:
        held.extend(_B0_NAMES[b0])
    if b1:
        held.extend(_B1_NAMES[b1])
    if b2 & 0x01:
        held.append("share")
    if hat <= 8:
        held.extend(_HAT_DPAD_NAMES[hat])
    return {
        "buttons": held,
        "left_stick": [
            0.0 if lx == 0x8000 else round((lx - 0x8000) / 0x7FFF, 3),
            0.0 if ly == 0x8000 else round((ly - 0x8000) / 0x7FFF, 3),
        ],
        "right_stick": [
            0.0 if rx == 0x8000 else round((rx - 0x8000) / 0x7FFF, 3),
            0.0 if ry == 0x8000 else round((ry - 0x8000) / 0x7FFF, 3),
        ],
        "left_trigger": _TRIGGER_UNIT[lt] if lt <= _TRIGGER_MAX else round(lt / _TRIGGER_MAX, 3),
        "right_trigger": _TRIGGER_UNIT[rt] if rt <= _TRIGGER_MAX else round(rt / _TRIGGER_MAX, 3),
    }
