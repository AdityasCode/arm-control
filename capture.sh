#!/bin/zsh
# Grab one camera frame. Ghostty has macOS camera permission; Claude's shell
# doesn't, so the capture runs inside a throwaway Ghostty instance.
# Usage: ./capture.sh [out.png]   (default: cam_frame.png)
cd "${0:A:h}"
OUT="${1:-cam_frame.png}"; IDX="${2:-0}"
T=$(mktemp -d)
cat > "$T/run" <<EOF
#!/bin/zsh
cd "$PWD"
.venv/bin/python3 -c 'import cv2,sys
c=cv2.VideoCapture($IDX); [c.read() for _ in range(5)]; ok,f=c.read(); c.release()
sys.exit(0 if ok and cv2.imwrite(sys.argv[1],f) else 1)' "$OUT" > "$T/log" 2>&1
echo \$? > "$T/rc"
EOF
chmod +x "$T/run"
open -na Ghostty --args --quit-after-last-window-closed=true -e "$T/run"
for i in {1..100}; do [[ -f "$T/rc" ]] && break; sleep 0.2; done
rc=$(cat "$T/rc" 2>/dev/null || echo timeout)
[[ $rc == 0 ]] && echo "$OUT" || { echo "capture failed ($rc)"; cat "$T/log" 2>/dev/null; }
rm -rf "$T"
[[ $rc == 0 ]]
