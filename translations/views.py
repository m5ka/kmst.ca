import copy
import re
from functools import cached_property
from pathlib import Path
from threading import Lock

import polib
from django.conf import settings
from django.contrib import messages
from django.http import HttpResponseRedirect
from rosetta.views import TranslationFormView

from translations.catalogue import format_errors, is_key

FIELD = re.compile(r"^m_([0-9a-f]+)(?:_([0-9]+))?$")

# Saving reads, changes and rewrites the whole file.
_saving = Lock()


class SafeTranslationFormView(TranslationFormView):
    """Rosetta's editor, refusing translations that would break the site."""

    def post(self, request, *args, **kwargs):
        with _saving:
            rejected = self._drop_broken(request)
            response = super().post(request, *args, **kwargs)
            # Rosetta records the editor's name and email address here, which
            # would end up in git when the file is downloaded and committed.
            if self.po_file.metadata.get("Last-Translator"):
                self.po_file.metadata["Last-Translator"] = ""
                self.po_file.save()
        for text in rejected:
            messages.error(
                request,
                "Not saved, because its placeholders (such as %(name)s) or tags (such "
                f"as <a>) don't match the original: {text}",
            )
        return HttpResponseRedirect(request.get_full_path()) if rejected else response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # A key says little: show the default text with it. The page's warning about
        # placeholders also compares translations to what is shown here.
        for message in context["rosetta_messages"]:
            default = self.defaults.find(message.msgid)
            if is_key(message.msgid) and default is not None:
                message.msgid = f"{message.msgid}\n{default.msgstr}"
        return context

    @cached_property
    def defaults(self) -> polib.POFile:
        """The repository's version of the file being edited."""
        file = Path(*Path(self.po_file_path).parts[-3:])  # language/LC_MESSAGES/…
        return polib.pofile(str(settings.REPO_LOCALE_DIR / file))

    def _drop_broken(self, request) -> list[str]:
        """Remove broken translations from the submitted form; return their text."""
        submitted = {}
        for name, text in request.POST.items():
            if match := FIELD.match(name):
                submitted.setdefault(match[1], []).append((name, match[2], text))

        data, rejected = request.POST.copy(), []
        for md5hash, fields in submitted.items():
            entry = self.po_file.find(md5hash, "md5hash")
            if entry is None:
                continue  # Rosetta reports these itself
            edit = copy.copy(entry)
            edit.msgstr_plural = dict(entry.msgstr_plural)
            for _, plural, text in fields:
                if plural is None:
                    edit.msgstr = self.fix_nls(entry.msgid, text)
                else:
                    edit.msgstr_plural[int(plural)] = self.fix_nls(
                        entry.msgid_plural, text
                    )
            changed = (edit.msgstr, edit.msgstr_plural) != (
                entry.msgstr,
                entry.msgstr_plural,
            )
            if changed and format_errors(
                edit, self.po_file.metadata, self.defaults.find(entry.msgid)
            ):
                for name, _, _ in fields:
                    del data[name]
                rejected.append(" / ".join(text for _, _, text in fields))
        request.POST = data
        return rejected
