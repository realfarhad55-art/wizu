import os, sys, json, gzip, asyncio, shutil
os.chdir('/opt/bot')
env = {}
for l in open('.env'):
    l = l.strip()
    if '=' in l and not l.startswith('#'):
        k, v = l.split('=', 1)
        env[k.replace('export ', '').strip()] = v.strip().strip('"\'')
D = env.get('DATA_DIR', '/opt/bot/data')
sess = ''
try:
    sess = open(D + '/userbot_session.txt').read().strip()
except Exception:
    pass
sess = sess or env.get('SESSION_STRING', '')
from telethon import TelegramClient
from telethon.sessions import StringSession
api = int(env.get('USERBOT_API_ID') or env.get('OWNER_API_ID'))
h = env.get('USERBOT_API_HASH') or env.get('OWNER_API_HASH')
peers = ['WIZARD_SCAN_BOT']
if env.get('OWNER_ID'):
    peers.append(int(env['OWNER_ID']))
FILES = [('tracked', 'tracked_calls.json'), ('milestones', 'sent_milestones.json'),
         ('milestone_posts', 'milestone_posts.json'), ('milestone_times', 'milestone_times.json')]

async def main():
    c = TelegramClient(StringSession(sess), api, h)
    await c.connect()
    found = []
    for p in peers:
        try:
            for m in await c.get_messages(p, limit=1000):
                if m.document and 'BOT_BACKUP_v1' in (m.text or ''):
                    found.append(m)
            if found:
                break
        except Exception as e:
            print('peer', p, e)
    for i, m in enumerate(found[:40]):
        print(i, m.date.strftime('%m-%d %H:%M UTC'), round(m.document.size / 1e6, 2), 'MB')
    if len(sys.argv) > 1:
        m = found[int(sys.argv[1])]
        b = await c.download_media(m, bytes)
        if b[:2] == b'\x1f\x8b':
            b = gzip.decompress(b)
        bk = json.loads(b.decode())
        print('tracked calls in this backup:', len(bk.get('tracked') or {}))
        for k, f in FILES:
            if bk.get(k) is not None:
                p = D + '/' + f
                if os.path.exists(p):
                    shutil.copy(p, p + '.pre_restore')
                try:
                    cur = json.load(open(p))
                except Exception:
                    cur = None
                new = bk[k]
                if isinstance(new, dict) and isinstance(cur, dict):
                    for kk, vv in new.items():
                        if kk not in cur:
                            cur[kk] = vv
                        elif isinstance(vv, list) and isinstance(cur[kk], list):
                            cur[kk] = cur[kk] + [x for x in vv if x not in cur[kk]]
                    new = cur
                json.dump(new, open(p, 'w'), ensure_ascii=False)
                print('restored', f)
    await c.disconnect()

asyncio.run(main())
