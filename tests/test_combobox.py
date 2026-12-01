import unittest
from html.parser import HTMLParser

from jinja2 import Environment, FileSystemLoader, PrefixLoader

ITEMS = [
    {"value": "Pacific/Auckland", "text": "Auckland", "meta": "New Zealand"},
    {"value": "Europe/Berlin", "text": "Berlin", "meta": "Germany"},
    {"value": "UTC", "text": "UTC"},
]


class Elements(HTMLParser):
    """Collects every start tag as (tag, attrs) for attribute lookups."""

    def __init__(self):
        super().__init__()
        self.elements = []

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


def render(params):
    env = Environment(
        loader=PrefixLoader(
            {"jinja_ui_kit": FileSystemLoader("src/jinja_ui_kit/templates")}
        ),
        autoescape=True,
    )
    return env.from_string(
        '{% from "jinja_ui_kit/components/combobox/macro.html" import combobox %}'
        "{{ combobox(params) }}"
    ).render(params=params)


def elements(params):
    parser = Elements()
    parser.feed(render({"name": "zone", "items": ITEMS, **params}))
    return parser.elements


def text_box(params):
    return next(a for t, a in elements(params) if a.get("role") == "combobox")


def radios(params):
    return [a for t, a in elements(params) if a.get("type") == "radio"]


def checked_values(params):
    return [r["value"] for r in radios(params) if "checked" in r]


class ComboboxTests(unittest.TestCase):
    def test_label_hint_and_error_are_wired_to_the_text_box(self):
        params = {
            "label": {"text": "Time zone"},
            "hint": {"text": "Search by city"},
            "errorMessage": {"text": "Choose a time zone"},
            "describedBy": "extra",
        }
        found = elements(params)
        by_tag = {t: a for t, a in found if t in ("label", "ul")}
        ids = {a.get("id") for t, a in found}

        box = text_box(params)
        self.assertEqual(box["id"], "zone")
        self.assertNotIn("name", box)
        self.assertEqual(box["aria-describedby"], "extra zone-hint zone-error")
        self.assertLessEqual({"zone-hint", "zone-error"}, ids)
        self.assertIn("form-group--error", found[0][1]["class"])
        self.assertEqual(by_tag["label"]["for"], "zone")
        self.assertEqual(by_tag["ul"]["aria-labelledby"], by_tag["label"]["id"])

    def test_string_label_is_accepted(self):
        html = render({"name": "zone", "items": ITEMS, "label": "Time zone"})
        self.assertIn("Time zone", html)
        self.assertIn('aria-labelledby="zone-label"', html)

    def test_value_selected_and_checked_each_choose_an_option(self):
        def items(**extra):
            return [ITEMS[0], {**ITEMS[1], **extra}, ITEMS[2]]

        for params in (
            {"value": "Europe/Berlin"},
            {"items": items(selected=True)},
            {"items": items(checked=True)},
        ):
            with self.subTest(params=params):
                self.assertEqual(checked_values(params), ["Europe/Berlin"])
                self.assertEqual(text_box(params)["value"], "Berlin · Germany")

    def test_first_match_wins(self):
        params = {"value": "UTC", "items": [{**i, "selected": True} for i in ITEMS]}
        self.assertEqual(checked_values(params), ["Pacific/Auckland"])

    def test_option_without_meta_shows_plain_text(self):
        params = {"value": "UTC"}
        self.assertEqual(text_box(params)["value"], "UTC")
        options = [a for t, a in elements(params) if a.get("role") == "option"]
        self.assertEqual(
            [o["data-jui-combobox-label"] for o in options],
            ["Auckland · New Zealand", "Berlin · Germany", "UTC"],
        )

    def test_nothing_chosen_leaves_text_box_empty(self):
        self.assertEqual(checked_values({}), [])
        self.assertEqual(text_box({})["value"], "")

    def test_radios_carry_name_and_value(self):
        self.assertEqual(
            [(r["name"], r["value"]) for r in radios({})],
            [("zone", i["value"]) for i in ITEMS],
        )

    def test_disabled(self):
        params = {"items": [ITEMS[0], {**ITEMS[1], "disabled": True}]}
        self.assertEqual(["disabled" in r for r in radios(params)], [False, True])
        self.assertNotIn("disabled", text_box(params))

        params = {"disabled": True}
        self.assertIn("disabled", text_box(params))
        self.assertTrue(all("disabled" in r for r in radios(params)))

    def test_classes_append_and_attributes_land_on_text_box(self):
        box = text_box({"classes": "w-64", "attributes": {"data-x": "1"}})
        self.assertIn("rounded-md", box["class"])
        self.assertIn("w-64", box["class"])
        self.assertEqual(box["data-x"], "1")

    def test_text_box_is_ignored_by_the_modal_dirty_guard(self):
        self.assertIn("data-jui-dirty-ignore", text_box({}))


if __name__ == "__main__":
    unittest.main()
