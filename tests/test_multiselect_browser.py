import re

import pytest
from playwright.sync_api import expect

GROUPS = [
    {
        "label": "Byzantime",
        "items": [
            {"value": 1, "text": "Secretariat", "meta": "SEC", "checked": True},
            {"value": 2, "text": "Bevrage", "meta": "BVR", "checked": True},
            {"value": 3, "text": "Docs site", "meta": "DOC"},
        ],
    },
    {
        "label": "Neo Geo Ltd",
        "items": [
            {"value": 4, "text": "Neo Geo", "meta": "NEO"},
            {"value": 5, "text": "Neo Geo infra", "meta": "NGI"},
        ],
    },
]

TEMPLATE = """
{% from "jinja_ui_kit/components/modal/macro.html" import modal %}
{% from "jinja_ui_kit/components/multiselect/macro.html" import multiselect %}
{% call modal(modal_params) %}
  <form id="f" style="padding: 20px">
    <p id="other">Other text</p>
    {{ multiselect(params) }}
    <button type="submit" id="submit">Save</button>
  </form>
{% endcall %}
"""

RECORD = """() => {
  window.changes = [];
  window.escapes = 0;
  window.submits = 0;
  document.addEventListener('change', (e) => window.changes.push(e.target.value));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') window.escapes += 1;
  });
  document.addEventListener('submit', (e) => {
    e.preventDefault();
    window.submits += 1;
  });
}"""


@pytest.fixture
def open_page(render_page):
    def open_page(modal=None, **params):
        page = render_page(
            TEMPLATE,
            modal_params={"id": "m", "autoOpen": True, **(modal or {})},
            params={
                "name": "project",
                "label": "Projects",
                "placeholder": "Add project…",
                "filter": "Search projects",
                "selectAll": True,
                "groups": GROUPS,
                **params,
            },
        )
        page.evaluate(RECORD)
        page.dialogs = []
        page.on("dialog", lambda d: (page.dialogs.append(d.message), d.dismiss()))
        return page

    return open_page


@pytest.fixture
def page(open_page):
    return open_page()


def chips(page):
    return page.locator("[data-jui-multiselect-chips] button")


def search(page):
    return page.get_by_role("combobox", name="Search projects")


def panel(page):
    return page.locator("#project-panel")


def box(page, value):
    return page.locator(f"#project-{value}")


def changes(page):
    return page.evaluate("window.changes")


def modal_open(page):
    return page.evaluate("!document.getElementById('m').matches('.hidden')")


def test_ticked_items_show_as_chips_that_untick_their_box(page):
    expect(chips(page)).to_have_text(
        [re.compile(r"Secretariat\s*SEC"), re.compile(r"Bevrage\s*BVR")]
    )

    page.get_by_role("button", name="Remove Bevrage").click()

    expect(box(page, 2)).not_to_be_checked()
    expect(chips(page)).to_have_text([re.compile("Secretariat")])
    assert changes(page) == ["2"]
    expect(panel(page)).to_be_hidden()
    expect(search(page)).to_be_focused()


def test_ticking_an_item_adds_its_chip(page):
    search(page).click()

    box(page, 5).check()

    expect(chips(page)).to_have_text(
        [
            re.compile("Secretariat"),
            re.compile("Bevrage"),
            re.compile(r"Neo Geo infra\s*NGI"),
        ]
    )


def test_typing_filters_items_hiding_groups_left_empty(page):
    search(page).fill("neo")

    expect(box(page, 1)).to_be_hidden()
    expect(box(page, 4)).to_be_visible()
    expect(page.get_by_text("Byzantime")).to_be_hidden()
    search(page).fill("zzz")
    expect(page.get_by_text("No matches")).to_be_visible()


def test_search_matches_meta(page):
    search(page).fill("ngi")

    expect(box(page, 5)).to_be_visible()
    expect(box(page, 4)).to_be_hidden()


def test_select_all_ticks_the_shown_items_of_its_group_with_one_change(page):
    search(page).click()
    search(page).fill("infra")

    page.get_by_role("button", name="Select all in Neo Geo Ltd").click()

    expect(box(page, 5)).to_be_checked()
    expect(box(page, 4)).not_to_be_checked()
    assert changes(page) == ["5"]


def test_escape_clears_and_closes_the_list_without_closing_the_modal(page):
    search(page).fill("neo")

    page.keyboard.press("Escape")

    expect(panel(page)).to_be_hidden()
    expect(search(page)).to_have_value("")
    expect(search(page)).to_have_attribute("aria-expanded", "false")
    expect(search(page)).to_be_focused()
    assert page.evaluate("window.escapes") == 0
    assert modal_open(page)


def test_escape_with_list_closed_and_no_query_closes_the_modal(page):
    search(page).fill("neo")
    page.keyboard.press("Escape")

    page.keyboard.press("Escape")

    assert not modal_open(page)


def test_click_elsewhere_in_the_modal_closes_the_list_only(page):
    search(page).click()
    expect(panel(page)).to_be_visible()

    page.locator("#other").click()

    expect(panel(page)).to_be_hidden()
    expect(search(page)).to_have_attribute("aria-expanded", "false")
    assert modal_open(page)


def test_tabbing_out_of_the_field_closes_the_list(page):
    search(page).click()

    page.keyboard.press("Tab")

    expect(panel(page)).to_be_hidden()
    expect(search(page)).not_to_be_focused()


def test_arrow_keys_move_from_the_field_through_shown_items_and_back(page):
    search(page).fill("neo")

    page.keyboard.press("ArrowDown")
    expect(box(page, 4)).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(box(page, 5)).to_be_focused()
    page.keyboard.press("ArrowUp")
    page.keyboard.press("ArrowUp")
    expect(search(page)).to_be_focused()
    expect(panel(page)).to_be_visible()


def test_ticking_an_item_clears_the_search_and_keeps_focus_in_the_field(page):
    search(page).fill("docs")

    page.get_by_text("Docs site").click()

    expect(box(page, 3)).to_be_checked()
    expect(search(page)).to_have_value("")
    expect(search(page)).to_be_focused()
    expect(panel(page)).to_be_visible()
    expect(box(page, 4)).to_be_visible()


def test_backspace_in_the_empty_field_removes_the_last_chip(page):
    search(page).focus()

    page.keyboard.press("Backspace")

    expect(box(page, 2)).not_to_be_checked()
    expect(chips(page)).to_have_text([re.compile("Secretariat")])
    assert changes(page) == ["2"]


def test_enter_ticks_the_only_match_without_submitting_the_form(page):
    search(page).fill("infra")

    page.keyboard.press("Enter")

    expect(box(page, 5)).to_be_checked()
    search(page).fill("neo")
    page.keyboard.press("Enter")
    expect(box(page, 4)).not_to_be_checked()
    assert page.evaluate("window.submits") == 0


def test_form_posts_the_ticked_values(page):
    search(page).fill("infra")
    page.keyboard.press("Enter")

    values = page.evaluate(
        "[...new FormData(document.getElementById('f')).getAll('project')]"
    )

    assert values == ["1", "2", "5"]


def test_a_search_query_does_not_mark_a_guarded_modal_dirty(open_page):
    page = open_page(modal={"enableDirtyGuard": True})
    search(page).fill("neo")
    page.locator("#other").click()

    page.evaluate(
        "document.getElementById('m')"
        ".dispatchEvent(new CustomEvent('closeModal', {bubbles: true}))"
    )

    assert page.dialogs == []
    assert not modal_open(page)


def test_ticking_an_item_marks_a_guarded_modal_dirty(open_page):
    page = open_page(modal={"enableDirtyGuard": True})
    search(page).click()
    box(page, 3).check()

    page.evaluate(
        "document.getElementById('m')"
        ".dispatchEvent(new CustomEvent('closeModal', {bubbles: true}))"
    )

    assert page.dialogs == ["Discard unsaved changes?"]
    assert modal_open(page)


@pytest.mark.parametrize("key", ["Enter", " "])
def test_without_filter_the_field_toggles_the_list_by_key(open_page, key):
    page = open_page(filter=None)
    field = page.get_by_role("button", name="Projects")
    field.focus()

    page.keyboard.press(key)
    expect(panel(page)).to_be_visible()
    expect(field).to_have_attribute("aria-expanded", "true")
    page.keyboard.press(key)

    expect(panel(page)).to_be_hidden()
    assert page.evaluate("window.submits") == 0


def test_without_filter_the_field_toggles_the_list_by_click(open_page):
    page = open_page(filter=None)
    field = page.get_by_role("button", name="Projects")

    field.click()
    expect(panel(page)).to_be_visible()
    field.click()

    expect(panel(page)).to_be_hidden()


def test_without_filter_arrow_down_reaches_the_first_box(open_page):
    page = open_page(filter=None)
    page.get_by_role("button", name="Projects").focus()

    page.keyboard.press("ArrowDown")

    expect(panel(page)).to_be_visible()
    expect(box(page, 1)).to_be_focused()


def test_disabled_field_does_not_open(open_page):
    page = open_page(disabled=True)

    page.locator("#project").click(force=True)

    expect(panel(page)).to_be_hidden()


def close_modal(page):
    page.evaluate(
        "document.getElementById('m')"
        ".dispatchEvent(new CustomEvent('closeModal', {bubbles: true}))"
    )


def test_select_all_marks_boxes_without_their_own_change_dirty(open_page):
    page = open_page(modal={"enableDirtyGuard": True})
    search(page).click()
    page.get_by_role("button", name="Select all in Neo Geo Ltd").click()
    box(page, 5).click()
    box(page, 5).click()

    close_modal(page)

    assert page.dialogs == ["Discard unsaved changes?"]
    assert modal_open(page)


def test_a_box_ticked_by_enter_then_reticked_by_hand_stays_dirty(open_page):
    page = open_page(modal={"enableDirtyGuard": True})
    search(page).fill("infra")
    page.keyboard.press("Enter")
    box(page, 5).click()
    box(page, 5).click()

    close_modal(page)

    assert page.dialogs == ["Discard unsaved changes?"]


def test_close_on_select_closes_the_list_after_a_tick_and_typing_reopens(open_page):
    page = open_page(closeOnSelect=True)
    search(page).fill("docs")

    page.get_by_text("Docs site").click()

    expect(box(page, 3)).to_be_checked()
    expect(chips(page)).to_have_text(
        [re.compile("Secretariat"), re.compile("Bevrage"), re.compile("Docs site")]
    )
    expect(search(page)).to_have_value("")
    expect(search(page)).to_be_focused()
    expect(panel(page)).to_be_hidden()
    expect(search(page)).to_have_attribute("aria-expanded", "false")
    assert modal_open(page)
    page.keyboard.type("neo")
    expect(panel(page)).to_be_visible()
    expect(box(page, 4)).to_be_visible()


def test_close_on_select_closes_the_list_after_a_space_tick(open_page):
    page = open_page(closeOnSelect=True)
    search(page).focus()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    expect(box(page, 3)).to_be_focused()

    page.keyboard.press(" ")

    expect(box(page, 3)).to_be_checked()
    expect(panel(page)).to_be_hidden()
    expect(search(page)).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(panel(page)).to_be_visible()
    expect(box(page, 1)).to_be_focused()


def test_close_on_select_closes_the_list_when_enter_ticks_the_only_match(
    open_page,
):
    page = open_page(closeOnSelect=True)
    search(page).fill("infra")

    page.keyboard.press("Enter")

    expect(box(page, 5)).to_be_checked()
    expect(panel(page)).to_be_hidden()
    expect(search(page)).to_have_value("")
    expect(search(page)).to_be_focused()
    assert page.evaluate("window.submits") == 0


def test_close_on_select_closes_the_list_after_select_all(open_page):
    page = open_page(closeOnSelect=True)
    search(page).click()

    page.get_by_role("button", name="Select all in Neo Geo Ltd").click()

    expect(box(page, 4)).to_be_checked()
    expect(box(page, 5)).to_be_checked()
    expect(panel(page)).to_be_hidden()
    expect(search(page)).to_be_focused()
    assert modal_open(page)


def test_close_on_select_closes_the_list_after_select_all_ticks_nothing(open_page):
    page = open_page(closeOnSelect=True)
    search(page).click()

    page.get_by_role("button", name="Select all in Byzantime").click()
    search(page).click()
    expect(panel(page)).to_be_visible()

    page.get_by_role("button", name="Select all in Byzantime").click()

    expect(panel(page)).to_be_hidden()
    assert changes(page) == ["3"]


def test_close_on_select_without_filter_focuses_the_field(open_page):
    page = open_page(closeOnSelect=True, filter=None)
    field = page.get_by_role("button", name="Projects")
    field.click()

    box(page, 4).check()

    expect(panel(page)).to_be_hidden()
    expect(field).to_be_focused()
    expect(field).to_have_attribute("aria-expanded", "false")
    page.keyboard.press("ArrowDown")
    expect(panel(page)).to_be_visible()


def test_close_on_select_leaves_the_list_closed_after_removing_a_chip(open_page):
    page = open_page(closeOnSelect=True)

    page.get_by_role("button", name="Remove Bevrage").click()

    expect(box(page, 2)).not_to_be_checked()
    expect(panel(page)).to_be_hidden()
    expect(search(page)).to_be_focused()
