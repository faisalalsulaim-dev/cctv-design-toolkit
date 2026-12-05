from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright


def main():
    with sync_playwright() as playwright, TemporaryDirectory() as temporary:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1450, "height": 940})
            page.goto("http://127.0.0.1:8000/")
            expect(page.locator("#schedule tr")).to_have_count(5)
            expect(page.get_by_label("Project totals")).to_contain_text("8.49 TB")
            export = page.get_by_role("button", name="Export Excel")
            expect(export).to_be_enabled()
            page.screenshot(path="calculator.png", animations="disabled")

            with page.expect_download() as download:
                export.click()
            path = Path(temporary) / download.value.suggested_filename
            assert path.suffix == ".xlsx"
            download.value.save_as(path)

            workbook = load_workbook(path, read_only=True)
            try:
                assert workbook.sheetnames == [
                    "Design Summary", "Camera Schedule", "Bill of Quantities", "PoE Budget",
                ]
                assert workbook["Camera Schedule"].max_row == 6
            finally:
                workbook.close()
        finally:
            browser.close()


if __name__ == "__main__":
    main()
