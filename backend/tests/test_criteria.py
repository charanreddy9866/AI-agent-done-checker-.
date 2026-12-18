import pytest

from app.engine.criteria import MAX_CRITERIA, categories_for, extract_criteria
from app.engine.text import keywords
from app.engine.types import Category


def test_bullets_numbers_and_checkboxes_become_criteria() -> None:
    task = "# Login\nBuild the login page:\n- Validate the email field\n* [ ] Show an error message\n2. Lock after five attempts"
    assert extract_criteria(task) == [
        "Validate the email field",
        "Show an error message",
        "Lock after five attempts",
    ]


def test_obligations_outside_the_list_are_kept() -> None:
    task = "The page must load within two seconds. Here is some background.\n- Add the search box"
    assert extract_criteria(task) == ["Add the search box", "The page must load within two seconds."]


def test_prose_is_split_into_sentences() -> None:
    assert extract_criteria("Add a search box. Sort results by date!") == [
        "Add a search box.",
        "Sort results by date!",
    ]


def test_duplicates_headings_and_empty_text_are_dropped() -> None:
    assert extract_criteria("- Add dark mode\n- add dark mode.\n- Settings:\n- it") == ["Add dark mode"]
    assert extract_criteria("") == []
    assert extract_criteria("   \n\n") == []


def test_the_number_of_criteria_is_limited() -> None:
    assert len(extract_criteria("\n".join(f"- Handle case{i} input" for i in range(200)))) == MAX_CRITERIA


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("All unit tests pass", [Category.TESTS]),
        ("Push the changes to GitHub", [Category.PUSH]),
        ("The site is deployed", [Category.DEPLOY]),
        ("The /users endpoint returns 200", [Category.API]),
        ("Database migrated to the new schema", [Category.MIGRATION]),
        ("README explains the setup", [Category.DOCS]),
        ("Add a logout button", [Category.CODE]),
        ("Tests pass and the site is deployed", [Category.TESTS, Category.DEPLOY]),
    ],
)
def test_each_statement_needs_the_right_evidence(text: str, expected: list[Category]) -> None:
    assert categories_for(text) == expected


def test_keywords_match_across_word_forms_and_code_names() -> None:
    assert keywords("resetting passwords") == keywords("resetPassword") == keywords("reset_password")
