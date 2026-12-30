"""`python -m pkgpls`. What it changes in a system, and what it does not, is said at the end of
`pkgpls --help`, and what `get` does at the end of `pkgpls get --help`."""

import sys

from .cli import main

sys.exit(main())
