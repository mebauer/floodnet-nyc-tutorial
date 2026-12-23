# Re-execute the tutorial notebooks in order, saving outputs in place.
# Run inside the floodnet_env conda environment.
#   make test         run the tests in tests/ (seconds, no network)
#   make notebooks    re-run notebooks 01-09 on the data already in data/
#   make refresh      download new data (notebook 00), then re-run 01-09
#   make engineering  re-run notebooks 10-20, only when asked: they teach
#                     methods and don't need the latest data. They download
#                     rain and tide records if FloodNet's data have moved on.

NOTEBOOKS   := $(sort $(wildcard notebooks/[0-9][0-9]-*.ipynb))
ANALYSIS    := $(filter notebooks/0%,$(filter-out notebooks/00-%,$(NOTEBOOKS)))
ENGINEERING := $(filter notebooks/1% notebooks/2%,$(NOTEBOOKS))
JUPYTER     ?= jupyter
EXECUTE      = $(JUPYTER) nbconvert --to notebook --execute --inplace

.PHONY: test notebooks refresh engineering

test:
	@python -m pytest

# All in order: 11-14 read the rain records notebook 10 writes, and 17 reads
# 15's storage curve and 16's area. 20 reads the model 19 saves.
engineering:
	@$(MAKE) --no-print-directory notebooks ANALYSIS="$(ENGINEERING)"

# nbconvert leaves a notebook unchanged if any cell fails; stop there.
notebooks:
	@test -n "$(ANALYSIS)" || { echo "No notebooks found."; exit 1; }
	@for nb in $(ANALYSIS); do \
		echo "== $$nb"; \
		$(EXECUTE) "$$nb" || exit 1; \
	done

# Start from a clean data/ so a failed download can be undone with git.
refresh:
	@test -z "$$(git status --porcelain -- data/)" || { \
		echo "data/ has uncommitted changes. Commit or restore them before refreshing."; \
		exit 1; }
	@echo "== notebooks/00-download-data.ipynb"
	@$(EXECUTE) notebooks/00-download-data.ipynb || { \
		echo "Download failed; data/ may be partly updated. Undo with:"; \
		echo "  git restore data/ && git clean -fd data/"; \
		exit 1; }
	@$(MAKE) --no-print-directory notebooks
