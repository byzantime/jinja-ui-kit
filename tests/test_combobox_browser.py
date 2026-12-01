import pytest

from jinja_ui_kit.assets import get_js_path

COMBOBOX = """
{% from "jinja_ui_kit/components/combobox/macro.html" import combobox %}
<form id="f">
  {{ combobox({
    'name': 'zone',
    'id': 'zone',
    'label': {'text': 'Time zone'},
    'value': 'Pacific/Auckland',
    'items': [
      {'value': 'Pacific/Auckland', 'text': 'Auckland', 'meta': 'New Zealand'},
      {'value': 'Europe/Berlin', 'text': 'Berlin', 'meta': 'Germany'},
      {'value': 'Europe/Busingen', 'text': 'Busingen', 'meta': 'Germany'},
      {'value': 'Europe/London', 'text': 'London', 'meta': 'United Kingdom'},
      {'value': 'UTC', 'text': 'UTC'},
    ],
  }) }}
</form>
"""

IN_MODAL = (
    '{% from "jinja_ui_kit/components/modal/macro.html" import modal %}'
    "{% call modal({'id': 'm', 'autoOpen': true, 'enableDirtyGuard': guard}) %}"
    + COMBOBOX
    + "{% endcall %}"
)

RECORD_CHANGES = """() => {
  window.changes = [];
  document.addEventListener('change', (e) => {
    if (e.target.form) window.changes.push(e.target.value);
  });
}"""

AUCKLAND = "Auckland · New Zealand"


@pytest.fixture
def page(render_page):
    page = render_page(COMBOBOX)
    page.evaluate(RECORD_CHANGES)
    return page


def box(page):
    return page.get_by_role("combobox", name="Time zone")


def shown(page):
    return page.locator("[data-jui-combobox-option]:visible")


def changes(page):
    return page.evaluate("window.changes")


def posted(page):
    return page.evaluate(
        "() => [...new FormData(document.getElementById('f')).entries()]"
    )


def test_filter_matches_text_and_meta_with_every_word(page):
    box(page).fill("germany")
    assert shown(page).all_inner_texts() == ["Berlin Germany", "Busingen Germany"]

    box(page).fill("germ  BUS")
    assert shown(page).all_inner_texts() == ["Busingen Germany"]

    box(page).fill("utc")
    assert shown(page).all_inner_texts() == ["UTC"]
    assert page.get_by_text("No matches").is_hidden()

    box(page).fill("zzz")
    assert shown(page).count() == 0
    assert page.get_by_text("No matches").is_visible()


def test_keyboard_choice_fires_one_change_and_posts_value(page):
    box(page).fill("germany")
    page.keyboard.press("ArrowDown")
    busingen = shown(page).nth(1).get_attribute("id")
    assert box(page).get_attribute("aria-activedescendant") == busingen
    page.keyboard.press("Enter")

    assert changes(page) == ["Europe/Busingen"]
    assert box(page).input_value() == "Busingen · Germany"
    assert page.get_by_role("listbox").is_hidden()
    assert posted(page) == [["zone", "Europe/Busingen"]]


def test_loading_the_js_twice_still_fires_one_change(page):
    page.add_script_tag(path=get_js_path())

    box(page).fill("berlin")
    page.keyboard.press("Enter")

    assert changes(page) == ["Europe/Berlin"]


def test_text_box_change_never_reaches_the_form(page):
    box(page).fill("berlin")
    page.keyboard.press("Enter")
    page.keyboard.press("Tab")

    assert changes(page) == ["Europe/Berlin"]


@pytest.mark.parametrize("leave", ["Escape", "Tab", "click outside"])
def test_leaving_restores_the_choice(page, leave):
    box(page).fill("berlin")
    if leave == "click outside":
        page.mouse.click(5, 700)
    else:
        page.keyboard.press(leave)

    assert box(page).input_value() == AUCKLAND
    assert page.get_by_role("listbox").is_hidden()
    assert changes(page) == []
    assert posted(page) == [["zone", "Pacific/Auckland"]]


def test_works_after_form_is_swapped(page):
    page.evaluate(
        "() => { const f = document.getElementById('f'); f.outerHTML = f.outerHTML; }"
    )

    box(page).click()
    page.get_by_role("option", name="UTC").click()

    assert changes(page) == ["UTC"]
    assert box(page).input_value() == "UTC"
    assert posted(page) == [["zone", "UTC"]]


def open_in_modal(render_page, guard=False):
    page = render_page(IN_MODAL, guard=guard)
    page.evaluate(RECORD_CHANGES)
    page.dialogs = []

    def dismiss(dialog):
        page.dialogs.append(dialog.message)
        dialog.dismiss()

    page.on("dialog", dismiss)
    return page


def modal_is_open(page):
    return page.evaluate("() => !document.getElementById('m').matches('.hidden')")


def close_modal(page):
    page.evaluate(
        "document.getElementById('m')"
        ".dispatchEvent(new CustomEvent('closeModal', {bubbles: true}))"
    )


def test_click_chooses_inside_modal(render_page):
    page = open_in_modal(render_page)

    box(page).click()
    page.get_by_role("option", name="London").click()

    assert changes(page) == ["Europe/London"]
    assert box(page).input_value() == "London · United Kingdom"
    assert modal_is_open(page)


def test_escape_closes_list_but_not_modal(render_page):
    page = open_in_modal(render_page)

    box(page).fill("berlin")
    page.keyboard.press("Escape")

    assert page.get_by_role("listbox").is_hidden()
    assert modal_is_open(page)
    page.keyboard.press("Escape")
    assert not modal_is_open(page)


def test_dirty_guard_ignores_typing(render_page):
    page = open_in_modal(render_page, guard=True)

    box(page).fill("berlin")
    page.keyboard.press("Escape")
    close_modal(page)

    assert page.dialogs == []
    assert not modal_is_open(page)


def test_dirty_guard_sees_a_new_choice_but_not_a_reverted_one(render_page):
    page = open_in_modal(render_page, guard=True)

    box(page).click()
    page.get_by_role("option", name="UTC").click()
    close_modal(page)
    assert len(page.dialogs) == 1
    assert modal_is_open(page)

    box(page).click()
    page.get_by_role("option", name="Auckland").click()
    close_modal(page)
    assert len(page.dialogs) == 1
    assert not modal_is_open(page)


def test_open_list_is_not_clipped_by_the_modal_body(render_page):
    page = open_in_modal(render_page)

    box(page).click()

    # The modal body scrolls, so an `absolute` list would be cut off at its
    # edge and scrolling to the chosen option would hide the text box.
    assert box(page).is_visible()
    london = page.get_by_role("option", name="London")
    hit = page.evaluate(
        """(el) => {
          const r = el.getBoundingClientRect();
          return el.contains(document.elementFromPoint(r.x + 5, r.y + r.height / 2));
        }""",
        london.element_handle(),
    )
    assert hit
