cd /tmp && npm i -s playwright@1.48.2 >/dev/null 2>&1; cp $GITHUB_WORKSPACE/pw.js /tmp/pw.js; node /tmp/pw.js 2>&1 | sed -E 's/(ca-pub-)[0-9]+/\1X/g'
