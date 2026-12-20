"""本地预览 demo 生成产物：先运行 `bash demo/build.sh`，再运行本脚本并访问 http://127.0.0.1:8765/。"""

import http.server
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
http.server.HTTPServer(("127.0.0.1", 8765), http.server.SimpleHTTPRequestHandler).serve_forever()
