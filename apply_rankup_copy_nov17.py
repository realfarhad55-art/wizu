# Rank-up copy rewrite (Nov 17 2026) — user-approved titles + paragraphs.
# Old titles were too long (big channel names broke the template and the
# orbit video title, which draws the same string) and the paragraphs had
# filler lines nobody liked. New copy: short titles, every rank different,
# paragraphs 2 lines, challenge tone, always the full "Champion KOL
# Rank #N". No em-dashes anywhere.
# Titles (approved by user):
#   #1 Takes Rank #1 / #2 Moves Up to Rank #2 / #3 Hits Rank #3
#   #4 Climbs to Rank #4 / #5 Breaks Into the Top 5
# VPS-only one-time script. Run from /opt/bot with the bot STOPPED.
import os
import shutil

MARK = "RANKUP_COPY_NOV17"
P = "champion_rankup.py"
src = open(P, encoding="utf-8").read()
if MARK in src:
    print("already patched")
    raise SystemExit(0)

NEW_DICT = '''RANKUP_COPY = {
    (None, 5): (
        "{channel} Breaks Into the Top 5",
        "@{channel} broke into the Top 5 with {points} points and became "
        "Champion KOL Rank #5. A new challenger has entered the elite five.",
    ),
    (5, 4): (
        "{channel} Climbs to Rank #4",
        "@{channel} climbed to Champion KOL Rank #4 with {points} points. "
        "The Top 3 is right above, and the climb is not over yet.",
    ),
    (4, 3): (
        "{channel} Hits Rank #3",
        "@{channel} hit Champion KOL Rank #3 with {points} points and entered "
        "the Top 3. The fight for #1 is getting serious now.",
    ),
    (3, 2): (
        "{channel} Moves Up to Rank #2",
        "@{channel} moved up to Champion KOL Rank #2 with {points} points. "
        "At this pace, #1 is not far. This KOL will not take long to reach the top.",
    ),
    (2, 1): (
        "{channel} Takes Rank #1",
        "@{channel} is now Champion KOL Rank #1 on WizardScan with {points} points. "
        "The top spot is theirs now, and every other KOL is chasing them.",
    ),
    # Generic direct entries (not in the spec - see note above).
    (None, 4): (
        "{channel} Joins the Top 5 at #4",
        "@{channel} joined the Top 5 at Champion KOL Rank #4 with {points} points. "
        "The Top 3 is right above, and the climb is not over yet.",
    ),
    (None, 3): (
        "{channel} Enters the Top 3",
        "@{channel} entered the Top 3 at Champion KOL Rank #3 with {points} points. "
        "The fight for #1 is getting serious now.",
    ),
    (None, 2): (
        "{channel} Debuts at Rank #2",
        "@{channel} debuted at Champion KOL Rank #2 with {points} points. "
        "At this pace, #1 is not far. This KOL will not take long to reach the top.",
    ),
    (None, 1): (
        "{channel} Takes Rank #1",
        "@{channel} is now Champion KOL Rank #1 on WizardScan with {points} points. "
        "The top spot is theirs now, and every other KOL is chasing them.",
    ),
    # Generic champion entries at ranks 6-10 (Nov 16): a channel that
    # newly qualifies as a champion (100+ points AND a real 2x+ call)
    # but lands below the top 5 still gets one post. Titles use
    # "{channel}" (no @) like every other title - the channel name
    # links to the Champions post; paragraphs keep "@{channel}".
    (None, 6): (
        "{channel} Becomes a Champion KOL",
        "@{channel} has earned {points} points and became "
        "Champion KOL Rank #6.",
    ),
    (None, 7): (
        "{channel} Becomes a Champion KOL",
        "@{channel} has earned {points} points and became "
        "Champion KOL Rank #7.",
    ),
    (None, 8): (
        "{channel} Becomes a Champion KOL",
        "@{channel} has earned {points} points and became "
        "Champion KOL Rank #8.",
    ),
    (None, 9): (
        "{channel} Becomes a Champion KOL",
        "@{channel} has earned {points} points and became "
        "Champion KOL Rank #9.",
    ),
    (None, 10): (
        "{channel} Becomes a Champion KOL",
        "@{channel} has earned {points} points and became "
        "Champion KOL Rank #10.",
    ),
}'''

# Replace the whole RANKUP_COPY dict by line scan (robust to live edits
# elsewhere in the file): find "RANKUP_COPY = {" then the first line
# after it that is exactly "}" at column 0.
lines = src.split("\n")
start = None
for i, ln in enumerate(lines):
    if ln.startswith("RANKUP_COPY = {"):
        start = i
        break
assert start is not None, "RANKUP_COPY start not found"
close = None
for j in range(start + 1, len(lines)):
    if lines[j] == "}":
        close = j
        break
assert close is not None, "RANKUP_COPY end not found"

bak = P + ".bak_rankcopy17"
if not os.path.exists(bak):
    shutil.copy2(P, bak)
    print(f"[ok] backup: {os.path.basename(bak)}")
lines[start:close + 1] = NEW_DICT.split("\n")
src = "\n".join(lines)
src = src.rstrip() + f"\n# {MARK}\n"
open(P, "w", encoding="utf-8").write(src)
print("[ok] RANKUP_COPY rewritten")
print("verify with: python3 -c \"import py_compile; py_compile.compile('champion_rankup.py', doraise=True); print('OK')\"")
