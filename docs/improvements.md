# What the benchmark asks us to improve

Each defeat in [the benchmark](benchmark.md) becomes a demand here: what was seen, what has to change, and how we
will know that it is done. A demand is closed only by a measurement on projects that pkgpls has never seen, not by a
test on those that showed the problem.

## From set 8 (2026-12-29)

Six projects of R, Perl and Ruby on a bare Debian 13, six models, with and without `pkgpls get`. It was the first
set in which pkgpls made the result worse: rgrpc loads without gRPC, and then each of its functions fails.

| # | What was seen | What has to change | Done when | State |
|---|---|---|---|---|
| 1 | Alone, all six models delivered a complete rgrpc. With pkgpls, sol, luna and Haiku stopped at the hollow one that we called "loads", and Haiku and luna each did it once without telling the person | What a source asks for by hand is brought before the build; and when a project says as it loads that a part is missing, `get` repairs it itself | No run with pkgpls ends with less than the same model delivers alone | Brought before the build and told: written, not proved. Repaired by itself: to do |
| 2 | alexandria-zoom failed in every run: it asks for `yaz` with the gem pkg-config, that we did not read | Read that question in the source and in the log | It is built in the first try on a clean system | Written, not proved |
| 3 | After `get`, every model ran 2 to 5 more commands. They cost astra about 80 s of 169, and gave Sonnet 38% more input tokens than alone | `get` ends the work | At most one command after it, in each model | To do, most of it follows from 1 and 2 |
| 4 | The end of a failed build showed ten options of Ruby's mkmf, and not that `yaz` was missing | Say what is missing and the command that brings it, never the options | No model opens a log of the build | To do |
| 5 | astra was faster alone for the fourth set in a row, by 19% in this one | 3, and a shorter `get` (67 to 80 s here, most of it Debian's own installation) | Less time than astra alone, in the sum of two rounds | To do |
| 6 | sol and astra ran 2 to 4 commands to watch `get` while it worked | Find out what they look for, and print it | None of them looks | To do |
| 7 | `pkgpls find yaz` said that nothing there names a library. `find libyaz` gives the library without its headers | Take the plain name of a library, and give what a build needs | Both answer `libyaz-dev` | The first is done, the second to do |
| 8 | One `get` took 115 s in the place of 67 to 80, and we do not know why | Write in the log how long each stage took | A slow run says by itself where it was slow | To do |

## Of the benchmark itself

| # | What was seen | What has to change | State |
|---|---|---|---|
| 9 | The rule was only that each project loads, and a hollow rgrpc passed | The grade checks that it works too, with a check frozen before the first run | To do, before set 9 |
| 10 | We ran our tests during a run of Opus without pkgpls, which made it slower, in our favour | Nothing else runs during a measurement. That run is discarded and repeated | The rule holds from now on; to repeat |
| 11 | Much of the time that we save is of models that install Debian's recommended packages, and it is not the same in each round | Give the result with and without those runs, always | Done in set 7, to do in set 8 |

## The goal of set 9

Drawn and frozen before pkgpls is tried with it, for the sum of two rounds, in each of the six models: as many
**complete** projects as alone, in less time, with fewer input tokens, and at most one command after `get`.
