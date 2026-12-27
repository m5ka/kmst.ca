RUN=uv run
MANAGE=$(RUN) python manage.py

.PHONY: checkmigrations checkpy dev format live-messages messages migrate migrations superuser test

admin:
	@DJANGO_SUPERUSER_PASSWORD=admin $(MANAGE) createsuperuser --username admin --email "admin@localhost" --noinput

check: checkj2 checkmigrations checkpy

checkmigrations: messages
	@$(MANAGE) makemigrations --check

checkpy:
	@$(RUN) ruff check .
	@$(RUN) ruff format --check .

dev: messages live-messages
	@$(MANAGE) runserver

format:
	@$(RUN) ruff check --select I --fix .
	@$(RUN) ruff format .

# Compiles *.po catalogues with msgfmt directly: manage.py itself can't start
# until the default language's catalogue is compiled.
messages:
	@find locale -name "*.po" -exec sh -c \
		'for po; do msgfmt --check -o "$${po%.po}.mo" "$$po" || exit 1; done' _ {} +

# Updates the copy that the CMS's translation editor works on.
live-messages:
	@$(RUN) python -m translations.merge locale var/locale

migrate: messages
	@$(MANAGE) migrate

migrations:
	@$(MANAGE) makemigrations

superuser:
	@$(MANAGE) createsuperuser

test: messages
	@$(RUN) pytest
