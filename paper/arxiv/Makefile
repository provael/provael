# Build the arXiv draft. Requires tectonic (self-contained TeX; fetches its bundle on first use).
#   make          -> compile paper.pdf
#   make check    -> fail while any placeholder is still used (run before an upload)
.PHONY: all paper check clean

all: paper

paper:
	tectonic -X compile paper.tex --keep-logs

# The placeholder macros are defined once each; any further use means the paper is not finished.
check:
	@left=$$(grep -v '^\s*%' paper.tex | grep -v 'newcommand' | grep -c -E '\\(pending|pendingcell|citeneeded)\b' || true); \
	if [ "$$left" -gt 0 ]; then echo "  x $$left line(s) still use a placeholder"; exit 1; fi; \
	echo "  no placeholder left"

clean:
	rm -f paper.pdf paper.log
