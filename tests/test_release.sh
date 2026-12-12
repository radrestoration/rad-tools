#!/bin/bash
# Runs release.mk for real in a throwaway repo (local bare remote, stub gh).   usage: tests/test_release.sh
set -u
here=$(cd "$(dirname "$0")/.." && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; fail=0
ok()  { echo "  ok   $1"; }
bad() { echo "  FAIL $1"; fail=1; }
check() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }
git init -q --bare "$T/remote.git"
mkdir "$T/port" "$T/bin"; cd "$T/port"
git init -q; git config user.email t@t; git config user.name t; git remote add origin "$T/remote.git"
printf '#!/bin/sh\necho "gh $*" >> %s/gh.log\n' "$T" > "$T/bin/gh"; chmod +x "$T/bin/gh"; export PATH="$T/bin:$PATH"
cat > Makefile <<MK
RELEASE_NAME := Test-Port
RELEASE_ZIPS := build/a.zip build/b.zip
RAD_TOOLS := $here
include \$(RAD_TOOLS)/release.mk
build/%.zip: readme.txt
	@mkdir -p build && zip -q -j -X \$@ readme.txt
MK
echo build/ > .gitignore; echo hi > readme.txt
printf '# Changes\n\n## v1.0.0-rc1\n\n- first thing\n\n## [v0.9.0] - 2026-01-01\n\n- older\n\n## v1.0.0\n\n- final\n' > CHANGELOG.md
git add -A; git commit -qm init
make release >/dev/null 2>&1; check "release on a clean tree builds both zips + SHA256SUMS" "[ -f build/release/a-$(git describe --tags --always).zip ] && [ -f build/release/b-$(git describe --tags --always).zip ] && [ -s build/release/SHA256SUMS ]"
v=$(git describe --tags --always); check "VERSION.txt inside each zip" "unzip -p build/release/a-$v.zip VERSION.txt | head -1 | grep -qx 'Test-Port $v'"
check "the checksums verify" "(cd build/release && sha256sum -c --quiet SHA256SUMS)"
touch stray.txt; make release >/dev/null 2>&1 && bad "an untracked file refuses the release" || ok "an untracked file refuses the release"; rm stray.txt
echo x >> readme.txt; make release >/dev/null 2>&1 && bad "a modified tracked file refuses" || ok "a modified tracked file refuses"; git checkout -q readme.txt
make publish >/dev/null 2>&1 && bad "publish without TAG refuses" || ok "publish without TAG refuses"
make publish TAG=1.0 >/dev/null 2>&1 && bad "a malformed tag refuses" || ok "a malformed tag refuses"
make publish TAG=v2.0.0 >/dev/null 2>&1 && bad "a tag with no changelog section refuses" || ok "a tag with no changelog section refuses"
out=$(make publish TAG=v1.0.0-rc1 DRY=1 2>&1); check "DRY run shows the rc1 notes only, as a pre-release" "echo \"\$out\" | grep -q 'first thing' && ! echo \"\$out\" | grep -q final && echo \"\$out\" | grep -q -- '--prerelease'"
out=$(make publish TAG=v0.9.0 DRY=1 2>&1); check "a [bracketed] heading with a date is found" "echo \"\$out\" | grep -q older"
out=$(make publish TAG=v1.0.0 DRY=1 2>&1); check "v1.0.0 does not pick up v1.0.0-rc1's notes (exact match)" "echo \"\$out\" | grep -q final && ! echo \"\$out\" | grep -q 'first thing' && ! echo \"\$out\" | grep -q -- --prerelease"
check "DRY run made no tag" "[ -z \"\$(git tag)\" ]"
make publish TAG=v1.0.0 >/dev/null 2>&1; check "publish makes the tag, pushes it, calls gh with the zips" "git tag | grep -qx v1.0.0 && git --git-dir=$T/remote.git tag | grep -qx v1.0.0 && grep -q 'release create v1.0.0 build/release/a-v1.0.0.zip build/release/b-v1.0.0.zip build/release/SHA256SUMS' $T/gh.log && ! grep -q prerelease $T/gh.log"
check "the zip is named for the tag and holds VERSION.txt for it" "unzip -p build/release/a-v1.0.0.zip VERSION.txt | head -1 | grep -qx 'Test-Port v1.0.0'"
make publish TAG=v1.0.0 >/dev/null 2>&1 && bad "an existing tag refuses" || ok "an existing tag refuses"
# a failing build must leave no tag
printf '# C\n\n## v1.1.0\n\n- x\n' >> CHANGELOG.md; git commit -qam c
make publish TAG=v1.1.0 RELEASE_BUILD_CMD=false >/dev/null 2>&1; check "a failed build leaves no tag" "! git tag | grep -qx v1.1.0"
[ $fail = 0 ] && echo "release.mk: all passed" || { echo "release.mk: FAILED"; exit 1; }
