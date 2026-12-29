"""What a project does, by what it brings itself: an example of its help, or its own tests.

That it loads is not that it works, and agents know it: after `pkgpls get` each model read manuals
to write a small use of each project, up to 13 commands of them. R's examples and Perl's t/ are
made to be run, by CRAN and by CPAN. What Ruby's README shows is not, and is not run here.
"""

from __future__ import annotations

import contextlib
import os
import re
import signal
import subprocess
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path

MAX_TESTS = 4  # seconds: tests that take minutes are not for here
MAX_SAID = 1 << 20
_NAME = "PKGPLS_NAME"

# The help that has the name of the package comes first, and then the others until one runs. What
# their authors do not run by default, \\dontrun and \\donttest, is not run here either
_R_TRIES = """
p <- Sys.getenv("PKGPLS_NAME"); suppressPackageStartupMessages(library(p, character.only = TRUE))
grDevices::pdf(NULL); why <- NULL; tries <- 0
db <- tools::Rd_db(p); names(db) <- sub("[.]Rd$", "", names(db))
for (one in unique(c(intersect(p, names(db)), names(db)))) {
  code <- tempfile()
  tools::Rd2ex(db[[one]], code, commentDontrun = TRUE, commentDonttest = TRUE)
  if (!file.exists(code)) next
  lines <- tryCatch(parse(code), error = function(e) NULL)
  uses <- intersect(all.names(lines), getNamespaceExports(p))
  if (!length(uses) || (tries <- tries + 1) > 5) next
  failed <- tryCatch({ setTimeLimit(elapsed = 6, transient = TRUE)
    capture.output(suppressWarnings(suppressMessages(source(code, new.env(globalenv())))))
    NULL }, error = conditionMessage)
  setTimeLimit()
  if (is.null(failed)) { cat("\\npkgpls-ran its own example", one, "\\n"); quit(status = 0) }
  if (is.null(why)) why <- paste0(one, ": ", failed)
}
if (!is.null(why)) cat("\\npkgpls-not", gsub("\\n", " ", why), "\\n")
"""
_PERL_SAYS = """
my $m = $ENV{PKGPLS_NAME}; (my $f = "$m.pm") =~ s{::}{/}g; require $f;
(my $pod = $INC{$f}) =~ s/pm$/pod/; print -e $pod ? $pod : $INC{$f}
"""
_RUBY_SAYS = """
s = Gem::Specification.find_all_by_name(ENV["PKGPLS_NAME"]).max_by(&:version)
print Dir[s.gem_dir + "/README*"].min if s
"""


def _said(argv: Sequence[str], name: str, folder: str | Path, most: float = 15) -> tuple[int, str]:
    """Its status and output. What it leaves running is stopped with it."""
    env = {**os.environ, _NAME: name, "NONINTERACTIVE_TESTING": "1"}
    with tempfile.TemporaryFile() as out:
        try:
            process = subprocess.Popen(  # noqa: S603  # fixed words, and a name that was checked
                argv,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                cwd=folder,
                env=env,
                start_new_session=True,
            )
        except OSError:
            return 127, ""
        try:
            code = process.wait(most)
        except subprocess.TimeoutExpired:
            code = 124
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        out.seek(max(0, out.seek(0, os.SEEK_END) - MAX_SAID))
        return code, out.read().decode(errors="replace")


def tried(kind: str, name: str) -> str:
    """What was run and how it ended, or nothing if it brings nothing to run in a short time."""
    if kind == "cran":
        with tempfile.TemporaryDirectory(prefix="pkgpls-try-") as folder:
            _, said = _said(["Rscript", "-e", _R_TRIES], name, folder)
        if ran := re.search(r"^pkgpls-ran (.{1,80}?) *$", said, re.M):
            return f"{ran[1]} ran"
        stops = re.search(r"^pkgpls-not (.{1,160})", said, re.M)
        # It wants another package, that it only suggests: this says nothing of it
        if stops and not re.search(r"no package called|elapsed time limit|required", stops[1]):
            return f"its own example stops, {stops[1].strip()}"
    if kind == "cpan" and (built := _built_at(name)):
        return _tested(built, name)
    return ""


def _tested(built: Path, name: str) -> str:
    """Those of its tests that end in a few seconds in all: Game::Brandubh has 37 files, and some
    of them take ten."""
    files = sorted(file.name for file in (built / "t").glob("*.t"))
    passed, start = 0, time.monotonic()
    for file in files:
        left = MAX_TESTS - (time.monotonic() - start)
        if left <= 0:
            break
        code, said = _said(["perl", "-Mblib", f"t/{file}"], name, built, left)
        if code == 124:
            break
        if code:
            return f"t/{file} of its own tests fails"
        passed += not re.search(r"^1\.\.0\b", said, re.M)  # it skips all that it has
    return f"{passed} of the {len(files)} files of its own tests ran and pass" if passed else ""


def _built_at(module: str) -> Path | None:
    """Where cpanm built it just now."""
    file = f"{module.replace('::', '/')}.pm"
    for folder in sorted((Path.home() / ".cpanm/work").glob("*/*/"), reverse=True):
        if (folder / "blib/lib" / file).exists() and (folder / "t").is_dir():
            return folder
    return None


def manual(kind: str, name: str) -> str:
    """The file or the command that says how it is used."""
    if kind == "cran":
        return f"Rscript -e 'help(package = \"{name}\")'"
    programs = {"cpan": ["perl", "-e", _PERL_SAYS], "gem": ["ruby", "-e", _RUBY_SAYS]}
    if kind not in programs:
        return ""
    code, said = _said(programs[kind], name, "/")
    path = said.strip()
    return path if not code and "\n" not in path and path[:1] == "/" else ""
