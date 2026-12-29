#!/bin/sh
# works.sh NAME: what a project is for, in one small use of it. That it loads is not enough: rgrpc without gRPC
# loads, and each of its functions fails. Run in the box, by `box.sh grade`. Tried in a system made by hand,
# without pkgpls, before the first run of a set.
case $1 in
rsvg)
    Rscript -e 'svg <- "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"9\" height=\"9\"><rect width=\"9\" height=\"9\"/></svg>"
        png <- rsvg::rsvg_png(charToRaw(svg)); stopifnot(identical(png[2:4], charToRaw("PNG")))'
    ;;
watcher)
    Rscript -e 'at <- tempfile(); dir.create(at); seen <- NULL
        w <- watcher::watcher(at, callback = function(paths) seen <<- paths, latency = 0.2); w$start()
        Sys.sleep(1); file.create(file.path(at, "new"))
        for (i in 1:40) { later::run_now(0.25); if (length(seen)) break }
        stopifnot(any(basename(seen) == "new"))'
    ;;
simStateSpace)
    Rscript -e 'one <- diag(2); library(simStateSpace)
        s <- SimSSMFixed(n = 2, time = 9, mu0 = c(0, 0), sigma0_l = one, alpha = c(0, 0), beta = one / 2, psi_l = one,
                         nu = c(0, 0), lambda = one, theta_l = one, type = 0)
        stopifnot(nrow(as.data.frame(s)) == 18)'
    ;;
Compress::Snappy)
    perl -MCompress::Snappy -e '$_ = "snappy " x 99; $z = compress($_); exit !(length $z < length && decompress($z) eq $_)'
    ;;
Game::Brandubh)
    perl -MGame::Brandubh -e 'my $game = Game::Brandubh->new; exit !(@{ $game->legal } > 0 && $game->turn)'
    ;;
rbsecp256k1)
    ruby -e 'require "rbsecp256k1"; require "digest"
        context = Secp256k1::Context.create; pair = context.generate_key_pair; said = Digest::SHA256.digest("a")
        signature = context.sign(pair.private_key, said)
        exit context.verify(signature, pair.public_key, said)'
    ;;
git2r)
    Rscript -e 'at <- tempfile(); dir.create(at); repo <- git2r::init(at); git2r::config(repo, user.name = "a", user.email = "a@b.c")
        writeLines("one", file.path(at, "one")); git2r::add(repo, "one"); git2r::commit(repo, "first")
        stopifnot(length(git2r::commits(repo)) == 1)'
    ;;
RDieHarder)
    Rscript -e 'library(RDieHarder); p <- dieharder(rng = "mt19937", test = 15, psamples = 5, seed = 1)$p.value
        stopifnot(is.finite(p), p >= 0, p <= 1)'
    ;;
SuperGauss)
    Rscript -e 'library(SuperGauss); acf <- exp(-(1:5)); Tz <- Toeplitz$new(acf = acf); x <- 1:5
        stopifnot(all.equal(as.vector(solve(Tz, x)), as.vector(solve(toeplitz(acf), x))))'
    ;;
B::Utils)
    perl -MB::Utils=all_roots,walkallops_simple -e 'my $n = 0; walkallops_simple(sub { $n++ }); exit !($n > 9)'
    ;;
Markdown::Simple)
    perl -MMarkdown::Simple -e 'exit !(markdown_to_html("**a**\n") =~ m{<p><strong>a</strong></p>})'
    ;;
rcee_packaged_tarball)
    ruby -e 'require "rcee/packaged_tarball"; said = RCEE::PackagedTarball::Extension.do_something
        exit said == "libyaml version 0.2.5"'
    ;;
*) echo "no check for $1" >&2 && exit 2 ;;
esac
