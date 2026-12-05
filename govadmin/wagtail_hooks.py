from wagtail import hooks


@hooks.register("construct_settings_menu")
def hide_user_accounts(request, menu_items):
    """Accounts are managed in the government admin portal, not the CMS."""
    menu_items[:] = [item for item in menu_items if item.name != "users"]
