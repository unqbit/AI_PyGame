"""Practice area (experimental): the level data. Every level has the same shape.

    name      what the level is called on screen
    size      how many cells the memory has (16 per row)
    cells     {address: value} for cells that are not empty at the start
    writable  addresses that may be written
    links     {from address: to address} at the start; {} means the level has no links
    result    address of the result cell
    goal      the value the result cell should end with
    logic     the lines the level runs, top to bottom. Each line has
              "text" (what the player reads) and "do" (what it does, see memory_rules.run)

Addresses are plain ints here. The screen and the AI see them as 2-digit hex (0x1A is "1A").
"""

SUM = {
    "name": "1판 합 구하기",
    "size": 16,
    "cells": {0x00: 3, 0x01: 5, 0x03: 4, 0x04: 2},
    "writable": [0x02],
    "links": {},
    "result": 0x0F,
    "goal": 20,
    "logic": [
        {"text": "0F를 0으로 한다", "do": "clear_result"},
        {"text": "커서를 00에 둔다", "do": "cursor_to", "address": 0x00},
        {"text": "0F에 커서 칸의 값을 더한다", "do": "add_to_result"},
        {"text": "커서를 다음 칸으로 옮긴다", "do": "next_cell"},
        {"text": "커서가 05가 아니면 3줄로 간다", "do": "back_unless_at", "stop": 0x05, "line": 3},
    ],
}

FOLLOW = {
    "name": "2판 연결 따라 더하기",
    "size": 32,
    "cells": {
        0x00: 3,
        0x03: 5,
        0x07: 1,
        0x0A: 6,
        0x12: 7,
        0x15: 4,
        0x17: 2,
        0x1A: 9,
        0x1C: 9,
        0x1E: 8,
    },
    "writable": [],
    "links": {0x00: 0x12, 0x12: 0x15},
    "result": 0x0F,
    "goal": 23,
    "logic": [
        {"text": "0F를 0으로 한다", "do": "clear_result"},
        {"text": "커서를 00에 둔다", "do": "cursor_to", "address": 0x00},
        {"text": "0F에 커서 칸의 값을 더한다", "do": "add_to_result"},
        {"text": "커서를 연결된 칸으로 옮긴다", "do": "follow_link"},
        {"text": "연결이 있었으면 3줄로, 없었으면 끝낸다", "do": "back_if_moved", "line": 3},
    ],
}

LEVELS = [SUM, FOLLOW]
