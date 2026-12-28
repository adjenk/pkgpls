#!/bin/sh
# shim.sh DIR SRC: puts in DIR a pkgpls and a pkgpls-hook that run the code in SRC, to go first in PATH
mkdir -p "$1"
printf '#!/bin/sh\nPYTHONPATH=%s exec python3 -m pkgpls "$@"\n' "$2" >"$1/pkgpls"
printf '#!/bin/sh\nPYTHONPATH=%s exec python3 -m pkgpls hook\n' "$2" >"$1/pkgpls-hook"
chmod +x "$1/pkgpls" "$1/pkgpls-hook"
