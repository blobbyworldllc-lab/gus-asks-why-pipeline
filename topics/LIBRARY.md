# Reusable stage pieces (already built and checked; reuse them instead of drawing new ones)

All in `codeart/topics/stage.py`. Each one passed the layout, sync and steady-camera checks in a reviewed Short.

| Piece | Use it for | Example beat |
|---|---|---|
| draw:archerfish, draw:hagfish, draw:shark, draw:eel, draw:kid, draw:starfish | drawn characters that act (shark bites, gags, drools) | `{"do":"enter","id":"shark","emoji":"draw:shark","x":875,"y":520,"size":330,"at":0}` |
| tag with "at": 0 and "dy" | the character's name on it from frame 0 | `{"do":"tag","id":"hag","text":"HAGFISH","at":0,"dy":-160}` |
| note with "at": 0 | the question on screen in frame 0 | `{"do":"note","text":"WHY DO SHARKS GIVE UP?","x":330,"y":460,"style":"question","at":0}` |
| dart | set-up motion: darts in and backs off, no contact (not a key action) | `{"do":"dart","id":"shark","to":"hag","say":"give"}` |
| bite with latch | jaws clamp and stay on until it exits | `{"do":"bite","id":"shark","to":"hag","say":"bites","latch":true}` |
| goo, gag, exit | slime bursts (r = size), the attacker gags and swims off | `{"do":"goo","id":"hag","r":1.0,"dur":0.45,"say":"slime"}` |
| squeeze | pressure building (puffs, trembles, arrows) | `{"do":"squeeze","id":"fish","say":"squeezes"}` |
| shoot with slow and fall | one slow-motion jet that knocks the target down | `{"do":"shoot","id":"fish","to":"bug","x":815,"y":660,"say":"fire","fall":1.1}` |
| swallow | the target falls into the mouth and is gone | `{"do":"swallow","id":"bug","by":"fish","say":"falls"}` |
| panel archer_mouth, jet_merge, hag_threads | round close-ups that show how it works, pointing at the part | `{"do":"panel","kind":"hag_threads","step":"unroll","x":300,"y":535,"r":180,"point":[470,945],"say":"unroll"}` |
