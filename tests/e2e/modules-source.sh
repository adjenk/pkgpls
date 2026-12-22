#!/bin/sh
# What languages and frameworks load by name: each command below fails for something that is not
# there, pkgpls reads the failure, what it names is installed, and the command has to pass.
# Run as root in a throwaway system with this repository at /src:
#   docker run --rm -v "$PWD:/src:ro" debian:13 sh /src/tests/e2e/modules-source.sh
# Prints one line per case: OK and what was installed, or where it stopped.
set -u
logs=${LOGS:-/tmp}
pkgpls() { PYTHONPATH=/src/src python3 -m pkgpls "$@"; }
if command -v apt-get >/dev/null; then
    apt-get update -q >/dev/null 2>&1
    install() { apt-get install -qy --no-install-recommends "$@" >/tmp/install 2>&1; }
    base="python3 perl php-cli gstreamer1.0-tools gstreamer1.0-plugins-base gfortran texlive-latex-base python3-gi"
elif command -v zypper >/dev/null; then
    zypper -qn refresh >/dev/null 2>&1
    install() { zypper -qn install --no-recommends "$@" >/tmp/install 2>&1; }
    base="python3 perl php8-cli gstreamer-utils gstreamer-plugins-base gcc-fortran texlive-latex-bin python3-gobject"
elif command -v dnf >/dev/null; then
    install() { dnf install -qy --setopt=install_weak_deps=False "$@" >/tmp/install 2>&1; }
    base="python3 perl-interpreter php-cli gstreamer1 gstreamer1-plugins-base-tools gcc-gfortran texlive-latex python3-gobject-base"
elif command -v pacman >/dev/null; then
    pacman -Sy >/dev/null 2>&1
    install() { pacman -S --noconfirm --needed "$@" >/tmp/install 2>&1; }
    base="python perl php gstreamer gcc-fortran texlive-latex python-gobject"
else
    install() { apk add -q "$@" >/tmp/install 2>&1; }
    base="python3 perl php85-cli py3-gobject3"
fi
for one in $base; do install "$one" || echo "base: $one not installed"; done
mkdir -p /tmp/work && cd /tmp/work || exit 1
cat >nc.f90 <<'F'
program t
use netcdf
print *, nf90_strerror(0)
end program
F
printf '%s\n' '\documentclass{article}' '\usepackage{siunitx}' '\begin{document}' '\num{1}' \
    '\end{document}' >s.tex
php=$(command -v php || command -v php85)
# name|command
cat >cases <<C
perl-xs|perl -MXML::Parser -e 'print "ok\n"'
perl-core|perl -MFindBin -MIPC::Cmd -e 'print "ok\n"'
perl-db|perl -MDBI -MJSON::XS -e 'print "ok\n"'
php-function|$php -r 'echo mb_strlen("abc"), "\n";'
php-gd|$php -r 'echo imagecreatetruecolor(1, 1) ? "ok\n" : "";'
typelib|python3 -c 'import gi; gi.require_version("Gtk", "4.0"); from gi.repository import Gtk'
typelib-soup|python3 -c 'import gi; gi.require_version("Soup", "3.0"); from gi.repository import Soup'
tkinter|python3 -c 'import tkinter'
venv|rm -rf v; python3 -m venv v
latex|pdflatex -interaction=nonstopmode s.tex
gstreamer|gst-launch-1.0 videotestsrc num-buffers=1 ! vp8enc ! fakesink
fortran|gfortran -I/usr/include -I/usr/lib64/gfortran/modules -c nc.f90
libraries|python3 -c 'import dbus'
C
while IFS='|' read -r name command; do
    got="" status="" refused=""
    for round in 1 2 3 4 5; do
        sh -c "$command" >/tmp/log 2>&1 && status="OK rounds=$round" && break
        new=""
        for package in $(pkgpls find - --format packages </tmp/log 2>/dev/null); do
            case " $got " in *" $package "*) ;; *) new="$new $package" ;; esac
        done
        if [ -z "$new" ] && [ -n "$refused" ]; then
            status="install refused:$refused"
            cp /tmp/install "$logs/module-$name.log"
            break
        elif [ -z "$new" ]; then
            status="no answer, round $round: $(grep -v '^ *$' /tmp/log | tail -2 | tr '\n' ' ' | cut -c1-200)"
            cp /tmp/log "$logs/module-$name.log"
            break
        fi
        got="$got$new"
        # shellcheck disable=SC2086
        install $new || refused="$refused$new" # a service that did not start can be enough of an error
    done
    echo "$name ${status:-gave up} |$got"
done <cases
