# kmst.ca

**kmst.ca** is Cassony's all-in-one Oderian-language government portal.

## Translations

Django's built-in messages are translated into Oderian in `locale/`. On the live
site, superusers and groups with the "Can edit website translations" permission can
change them under **Translations** in the CMS, and changes show immediately.

Those edits are kept on the `live_translations` volume, not in git, so include it in
backups. Each time the site starts, new messages and changed defaults from `locale/`
are merged in; where a message was edited on the site, the edit wins. Clearing a
translation in the editor returns it to the default. To bring edits back into git,
use "Download this catalog" in the editor and commit the `django.po` it contains.
