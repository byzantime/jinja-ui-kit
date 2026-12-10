import re

from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader, PrefixLoader

KIT_LOADER = PrefixLoader(
    {"jinja_ui_kit": FileSystemLoader("src/jinja_ui_kit/templates")}
)

SOURCE = (
    '{% from "jinja_ui_kit/components/multiselect/macro.html" import multiselect %}'
    "{{ multiselect(params) }}"
)

ITEMS = [
    {"value": "a", "text": "Alpha", "meta": "AL", "checked": True},
    {"value": "b", "text": "Beta"},
]


def render(loader=KIT_LOADER, **params):
    env = Environment(loader=loader, autoescape=True)
    params = {"name": "pick", "label": "Pick", "items": ITEMS, **params}
    return env.from_string(SOURCE).render(params=params)


def tag(html, marker):
    match = re.search(rf"<\w+\b[^>]*{marker}[^>]*>", html)
    assert match, marker
    return match.group(0)


def test_items_render_as_native_checkboxes():
    html = render()

    alpha = tag(html, r'id="pick-a"')
    beta = tag(html, r'id="pick-b"')
    assert 'type="checkbox"' in alpha
    assert 'name="pick"' in alpha
    assert 'value="a"' in alpha
    assert "checked" in alpha
    assert "checked" not in beta


def test_checked_items_render_as_chips():
    html = render()

    chip = tag(html, r'data-jui-multiselect-remove="pick-a"')
    assert 'aria-label="Remove Alpha"' in chip
    assert 'data-jui-multiselect-remove="pick-b"' not in html


def test_groups_take_precedence_over_items():
    html = render(groups=[{"label": "Group", "items": [{"value": "g", "text": "G"}]}])

    assert 'id="pick-g"' in html
    assert 'id="pick-a"' not in html
    assert "Group" in html


def test_filter_renders_combobox_named_by_filter_and_labelled():
    html = render(filter="Search picks", placeholder="Add…")

    search = tag(html, r"data-jui-multiselect-filter")
    assert 'role="combobox"' in search
    assert 'aria-expanded="false"' in search
    assert 'aria-controls="pick-panel"' in search
    assert 'aria-label="Search picks"' in search
    assert 'placeholder="Add…"' in search
    assert 'id="pick-search"' in search
    assert 'for="pick-search"' in tag(html, r'id="pick-label"')
    assert 'id="pick-panel"' in html
    assert "No matches" in html


def test_filter_true_is_named_search():
    html = render(filter=True)

    assert 'aria-label="Search"' in tag(html, r"data-jui-multiselect-filter")


def test_search_input_never_marks_a_guarded_modal_dirty():
    html = render(filter=True)

    assert "data-jui-dirty-ignore" in tag(html, r"data-jui-multiselect-filter")


def test_without_filter_the_field_is_a_button_with_no_input():
    html = render()

    field = tag(html, r'id="pick"')
    assert 'role="button"' in field
    assert 'tabindex="0"' in field
    assert 'aria-expanded="false"' in field
    assert 'aria-controls="pick-panel"' in field
    assert 'aria-labelledby="pick-label"' in field
    assert 'type="text"' not in html
    assert "No matches" not in html


def test_hint_and_error_describe_the_entry():
    with_filter = render(filter=True, hint="Some hint", errorMessage="Pick one")
    without = render(hint="Some hint", errorMessage="Pick one")

    described = 'aria-describedby="pick-hint pick-error"'
    assert described in tag(with_filter, r"data-jui-multiselect-filter")
    assert described in tag(without, r'id="pick"')
    assert 'id="pick-hint"' in without
    assert 'id="pick-error"' in without
    assert "border-danger-500" in tag(without, r'id="pick"')


def test_disabled_disables_every_control():
    html = render(filter=True, disabled=True)

    assert "data-jui-multiselect-disabled" in tag(html, r"data-jui-multiselect ")
    assert "disabled" in tag(html, r"data-jui-multiselect-filter")
    assert "disabled" in tag(html, r'id="pick-b"')
    assert "disabled" in tag(html, r'data-jui-multiselect-remove="pick-a"')


def test_close_on_select_is_marked_on_the_root():
    on = render(closeOnSelect=True)
    off = render()

    assert "data-jui-multiselect-close-on-select" in tag(on, r"data-jui-multiselect ")
    assert "data-jui-multiselect-close-on-select" not in off


def test_select_all_names_its_group():
    html = render(selectAll=True, groups=[{"label": "Team", "items": ITEMS}])

    assert 'aria-label="Select all in Team"' in tag(
        html, r"data-jui-multiselect-select-all"
    )


def test_theme_override_applies():
    override = PrefixLoader(
        {
            "jinja_ui_kit": DictLoader(
                {
                    "theme.html": '{% set multiselect_field = "field-custom" %}'
                    '{% set multiselect_chip = "chip-custom" %}'
                }
            )
        }
    )

    html = render(loader=ChoiceLoader([override, KIT_LOADER]))

    assert "field-custom" in tag(html, r'id="pick"')
    assert "chip-custom" in tag(html, r'data-jui-multiselect-remove="pick-a"')
