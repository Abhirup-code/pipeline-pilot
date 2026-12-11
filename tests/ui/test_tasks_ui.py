"""End-to-end UI tests with Playwright (Python)."""
import pytest
from playwright.sync_api import Page, expect

@pytest.fixture
def page(base_url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto(base_url)
        yield pg
        b.close()

def add(page: Page, title: str):
    page.fill("#title", title)
    page.click("#add")

def test_page_title(page):
    expect(page).to_have_title("Task Tracker")

def test_add_task_appears_in_list(page):
    add(page, "UI task one")
    expect(page.locator("#list li .title", has_text="UI task one")).to_be_visible()

def test_empty_title_shows_error(page):
    add(page, "")
    expect(page.locator("#error")).to_have_text("title is required")

def test_mark_done_strikes_through(page):
    add(page, "Finish me")
    row = page.locator("#list li", has_text="Finish me")
    row.locator(".done").click()
    expect(row.locator(".title")).to_have_css("text-decoration-line", "line-through")

def test_delete_removes_task(page):
    add(page, "Delete me")
    row = page.locator("#list li", has_text="Delete me")
    row.locator(".del").click()
    expect(page.locator("#list li", has_text="Delete me")).to_have_count(0)

def test_html_in_title_is_escaped(page):
    add(page, "<b>bold</b>")
    expect(page.locator("#list li .title", has_text="<b>bold</b>")).to_be_visible()
    assert page.locator("#list li b").count() == 0

def test_a_task_past_the_default_page_size_still_appears(page, base_url):
    # The API pages at 50 and the page asked for the default, so the 51st task was invisible
    # and nothing on screen said so.
    import requests
    for i in range(60):
        requests.post(f"{base_url}/api/tasks", json={"title": f"bulk {i}"})
    page.reload()
    expect(page.locator("#list li .title", has_text="bulk 59")).to_be_visible()
    expect(page.locator("#list li")).to_have_count(60)

def test_it_says_so_when_there_are_more_tasks_than_it_can_show(page, base_url):
    import requests
    for i in range(205):
        requests.post(f"{base_url}/api/tasks", json={"title": f"bulk {i}"})
    page.reload()
    expect(page.locator("#more")).to_have_text("Showing 200 of 205 tasks.")

def test_it_says_nothing_when_everything_is_on_screen(page):
    add(page, "Only task")
    expect(page.locator("#more")).to_have_text("")

def test_an_ampersand_is_shown_exactly_as_it_was_typed(page):
    # Only < was escaped, so "AT&amp;T" was drawn as "AT&T": the title came back changed.
    add(page, "AT&amp;T outage")
    expect(page.locator("#list li .title")).to_have_text("AT&amp;T outage")

def test_a_plain_ampersand_survives_too(page):
    add(page, "Fish & chips")
    expect(page.locator("#list li .title")).to_have_text("Fish & chips")

def test_angle_brackets_are_still_text_and_not_markup(page):
    add(page, "<b>bold</b> & <i>italic</i>")
    expect(page.locator("#list li .title")).to_have_text("<b>bold</b> & <i>italic</i>")
    assert page.locator("#list li b").count() == 0
    assert page.locator("#list li i").count() == 0

def test_a_successful_action_clears_an_earlier_error(page):
    # The error only ever changed on add, so a failed add left its message on screen through
    # every Done and Delete that followed it.
    add(page, "Real task")
    add(page, "")
    expect(page.locator("#error")).to_have_text("title is required")
    page.locator("#list li", has_text="Real task").locator(".done").click()
    expect(page.locator("#error")).to_have_text("")

def test_deleting_clears_an_earlier_error_too(page):
    add(page, "Real task")
    add(page, "")
    page.locator("#list li", has_text="Real task").locator(".del").click()
    expect(page.locator("#error")).to_have_text("")

def test_a_failed_action_says_something(page, base_url):
    import requests
    add(page, "Doomed")
    # Wait for the row before deleting behind the page's back, or the delete can land while
    # the page is still redrawing and the click has nothing to hit.
    row = page.locator("#list li", has_text="Doomed")
    expect(row).to_be_visible()
    tid = requests.get(f"{base_url}/api/tasks").json()["tasks"][0]["id"]
    requests.delete(f"{base_url}/api/tasks/{tid}")
    row.locator(".done").click()
    expect(page.locator("#error")).to_have_text("not found")

def test_the_input_is_only_cleared_when_the_task_was_accepted(page):
    page.fill("#title", "x" * 101)
    page.click("#add")
    expect(page.locator("#error")).to_have_text("title too long")
    expect(page.locator("#title")).to_have_value("x" * 101)
