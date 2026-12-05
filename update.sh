#!/bin/bash
cd /opt/bot
R=https://raw.githubusercontent.com/realfarhad55-art/wizu/main
for f in "$@"; do
  cp $f.py $f.py.bak
  curl -fsSL -o /tmp/$f.new "$R/$f.py?x=$(date +%s)" && python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" /tmp/$f.new && cp /tmp/$f.new $f.py && echo "$f updated ($(wc -c < $f.py) bytes)"
done
systemctl restart bot; sleep 25; systemctl is-active bot; ss -ltnp | grep -E "8085|3002"
