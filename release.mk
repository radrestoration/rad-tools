# Shared release rules for the Rad Restoration ports:  make release  /  make publish TAG=vX.Y.Z[-suffix]
#
# A port sets its variables, then includes this file:
#
#     RELEASE_NAME := Galaforce2-C64            # first line of VERSION.txt
#     RELEASE_ZIPS = $(ZIP)                     # the zips a release ships (use = if they depend on RELEASE_BUILD)
#     RAD_TOOLS ?= ../../tools/rad-tools              # a checkout of rad-tools; override on the command line or in tools.cfg
#     include $(RAD_TOOLS)/release.mk
#
# Optional, with their defaults:
#     RELEASE_BUILD_CMD  $(MAKE) $(RELEASE_ZIPS)   how the zips get built.  A port that wants its release isolated from
#                                                  normal builds sets e.g.  $(MAKE) -B B=build/release-build zip
#     RELEASE_DIR        build/release             where the versioned zips, VERSION.txt, SHA256SUMS, NOTES.md go
#     RELEASE_VERSION    git describe              publish passes the tag
#     RELEASE_ZIPCMD     zip                       (not called ZIP: ports use that name for their own zip file)
#     CHANGELOG          CHANGELOG.md
#
# make release                  the release zips named with the version, VERSION.txt added inside each, and SHA256SUMS
#                               -> $(RELEASE_DIR)  (committed tree only: tracked changes AND untracked files refuse)
# make publish TAG=v0.1.0-rc1   build the release, tag it, push the tag, and a GitHub release with those zips (gh, logged
#                               in); a "-" in the tag makes it a pre-release.  The notes are that tag's "## vX.Y.Z"
#                               section of CHANGELOG.md (to the next "## "; "## [vX.Y.Z]" and trailing text are fine).
#                               The tag is made only after the build has worked.  DRY=1 prints what it would do.
# The version is `git describe`: the tag itself on a tagged commit, else tag-N-gHASH.
#
# The port needs build/ (or whatever its build products are) in .gitignore, or the clean-tree check will refuse.

RELEASE_VERSION   ?= $(shell git describe --tags --always 2>/dev/null)
RELEASE_DIR       ?= build/release
RELEASE_ZIPCMD    ?= zip
RELEASE_BUILD_CMD ?= $(MAKE) $(RELEASE_ZIPS)
CHANGELOG         ?= CHANGELOG.md
export TAG RELEASE_VERSION RELEASE_NAME RELEASE_DIR CHANGELOG

.PHONY: release publish check-release

release: ## versioned zips + SHA256SUMS -> build/release/ (refuses uncommitted or untracked files)
	@test -n "$(RELEASE_NAME)" || { echo "release: the port has not set RELEASE_NAME" >&2; exit 1; }
	@test -n "$(strip $(RELEASE_ZIPS))" || { echo "release: the port has not set RELEASE_ZIPS" >&2; exit 1; }
	@git rev-parse -q --verify HEAD >/dev/null || { echo "release: not a git repository with a commit" >&2; exit 1; }
	@status=$$(git status --porcelain --untracked-files=normal) || exit 1; \
	  test -z "$$status" || { echo "release: uncommitted changes or untracked files - commit first:" >&2; echo "$$status" >&2; exit 1; }
	@printf '%s\n' "$$RELEASE_VERSION" | grep -Eq '^[A-Za-z0-9][A-Za-z0-9._-]*$$' || { echo "release: invalid version '$$RELEASE_VERSION'" >&2; exit 1; }
	$(RELEASE_BUILD_CMD)
	@rm -rf "$(RELEASE_DIR)" && mkdir -p "$(RELEASE_DIR)"
	@printf '%s\n' "$(RELEASE_NAME) $$RELEASE_VERSION" "commit $$(git rev-parse HEAD)" "built $$(date -u +%Y-%m-%dT%H:%MZ)" > "$(RELEASE_DIR)/VERSION.txt"
	@for z in $(RELEASE_ZIPS); do n=$$(basename "$$z" .zip); cp "$$z" "$(RELEASE_DIR)/$$n-$$RELEASE_VERSION.zip" && \
	  $(RELEASE_ZIPCMD) -j -X -q "$(RELEASE_DIR)/$$n-$$RELEASE_VERSION.zip" "$(RELEASE_DIR)/VERSION.txt" || exit 1; done
	@cd "$(RELEASE_DIR)" && sha256sum *.zip > SHA256SUMS
	@ls -l "$(RELEASE_DIR)"

# the "## <TAG>" section of the changelog, to the next "## " (the tag compared exactly, not as a pattern)
RELEASE_NOTES = awk -v t="$$TAG" '/^\#\# /{ h = substr($$0, 4); sub(/^\[/, "", h); sub(/[] ].*$$/, "", h); p = (h == t); next } p' "$(CHANGELOG)"

publish: ## tag TAG=vX.Y.Z[-suffix], build the release, push the tag, GitHub release (gh); DRY=1 to preview
	@printf '%s\n' "$$TAG" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+(-[A-Za-z0-9][A-Za-z0-9.-]*)?$$' || { echo "publish: TAG=vX.Y.Z[-suffix] required" >&2; exit 1; }
	@status=$$(git status --porcelain --untracked-files=normal) || exit 1; \
	  test -z "$$status" || { echo "publish: uncommitted changes or untracked files - commit first:" >&2; echo "$$status" >&2; exit 1; }
	@! git rev-parse -q --verify "refs/tags/$$TAG" >/dev/null || { echo "publish: tag $$TAG already exists" >&2; exit 1; }
	@$(RELEASE_NOTES) | grep -q '[^[:space:]]' || { echo "publish: $(CHANGELOG) has no '## $$TAG' section with text in it" >&2; exit 1; }
	@if [ -n "$(DRY)" ]; then \
	  echo "would: build the release as $$TAG, git tag $$TAG, git push origin $$TAG, gh release create $$TAG <zips> SHA256SUMS$$(case "$$TAG" in *-*) echo ' --prerelease';; esac)"; \
	  echo "---- release notes ----"; $(RELEASE_NOTES); \
	else \
	  $(MAKE) release RELEASE_VERSION="$$TAG" && $(RELEASE_NOTES) > "$(RELEASE_DIR)/NOTES.md" && \
	  git tag "$$TAG" && git push origin "$$TAG" && \
	  gh release create "$$TAG" "$(RELEASE_DIR)"/*.zip "$(RELEASE_DIR)/SHA256SUMS" --title "$$TAG" --notes-file "$(RELEASE_DIR)/NOTES.md" $$(case "$$TAG" in *-*) echo --prerelease;; esac); \
	fi

# the mechanical part of docs/RELEASE-CHECKLIST.md: what can be checked without a person
check-release: ## changelog, README, screenshots, ignored build, clean tree, remote
	@ok=1; chk() { if eval "$$2"; then echo "  ok   $$1"; else echo "  FAIL $$1"; ok=0; fi; }; \
	  echo "$(RELEASE_NAME): release checklist (the rest is by hand: docs/RELEASE-CHECKLIST.md in rad-tools)"; \
	  chk "RELEASE_NAME and RELEASE_ZIPS set" 'test -n "$(RELEASE_NAME)" && test -n "$(strip $(RELEASE_ZIPS))"'; \
	  chk "$(CHANGELOG) exists with a ## section" 'grep -q "^## " "$(CHANGELOG)"'; \
	  chk "README.md exists" 'test -f README.md'; \
	  chk "README credits Rad Restoration" 'grep -qi "rad restoration" README.md'; \
	  chk "README has a controls section" 'grep -qi "controls\|keys\|joystick" README.md'; \
	  chk "screenshots/ has pictures (png)" 'ls screenshots/*.png >/dev/null 2>&1'; \
	  chk "build products are git-ignored" 'git check-ignore -q build/x 2>/dev/null || git check-ignore -q build'; \
	  chk "no uncommitted or untracked files" 'test -z "$$(git status --porcelain --untracked-files=normal)"'; \
	  chk "a remote called origin" 'git remote get-url origin >/dev/null 2>&1'; \
	  if [ -n "$(TAG)" ]; then if TAG="$(TAG)"; $(RELEASE_NOTES) | grep -q '[^[:space:]]'; then echo "  ok   $(CHANGELOG) has a ## $(TAG) section"; else echo "  FAIL $(CHANGELOG) has no ## $(TAG) section"; ok=0; fi; fi; \
	  test $$ok = 1
