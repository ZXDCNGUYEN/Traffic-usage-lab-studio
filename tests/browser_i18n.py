"""Inventory visible strings that still need review after switching to English."""
import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import expect

import server
from browser_v4 import ADMIN_PAGES, add_admin_session, browser_assets, browser_context, open_page


@pytest.mark.browser
def test_english_inventory(run_server, browser_context):
    output = Path(os.environ.get("TRAFFIC_I18N_OUTPUT", ".screenshots/v4-i18n/english-inventory.json"))
    output.parent.mkdir(parents=True, exist_ok=True)
    vi = json.loads((server.WEB / "i18n" / "vi.json").read_text(encoding="utf-8"))
    en = json.loads((server.WEB / "i18n" / "en.json").read_text(encoding="utf-8"))
    vietnamese_phrases = sorted({text for key, text in vi.items() if text != en[key]})
    report = {}
    for name in sorted(path.name for path in server.WEB.glob("*.html")):
        with run_server() as (httpd, accounts, lab):
            base, context, page, _, failures = browser_context(httpd)
            if name in ADMIN_PAGES:
                add_admin_session(base, context, accounts, lab)
            open_page(page, base, name)
            select = page.locator("#language-select")
            select.select_option("en")
            expect(select).to_have_accessible_name("Language")
            expect(page.locator("html")).to_have_attribute("lang", "en")
            report[name] = page.evaluate(r"""phrases => {
                const source = new Set(phrases);
                const diacritics = /[ăâđêôơưàáảãạèéẻẽẹìíỉĩịòóỏõọùúủũụỳýỷỹỵ]/iu;
                const hits = new Map();
                const ignore = "script,style,textarea,[translate=no],[contenteditable],[hidden],option";
                const visible = element => !element.closest(ignore) &&
                    element.getClientRects().length && getComputedStyle(element).visibility !== "hidden";
                function check(text, element, attribute = "text") {
                    const value = (text || "").replace(/\s+/g, " ").trim();
                    if (!value || (!source.has(value) && !diacritics.test(value))) return;
                    const selector = element.id ? "#" + element.id : element.tagName.toLowerCase();
                    hits.set(JSON.stringify([attribute, value]), {attribute, selector, text: value});
                }
                const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                while (walker.nextNode()) {
                    const parent = walker.currentNode.parentElement;
                    if (visible(parent)) check(walker.currentNode.data, parent);
                }
                for (const element of document.querySelectorAll("[aria-label],[placeholder],[alt],[title],select")) {
                    if (!visible(element)) continue;
                    for (const attr of ["aria-label", "placeholder", "alt", "title"]) {
                        check(element.getAttribute(attr), element, attr);
                    }
                    if (element.tagName === "SELECT") {
                        for (const option of element.options) check(option.textContent, element, "option");
                    }
                }
                const title = document.querySelector("title");
                check(title.textContent, title);
                return [...hits.values()];
            }""", vietnamese_phrases)
            assert not failures, failures
            context.close()
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if os.environ.get("TRAFFIC_I18N_STRICT") == "1":
        pending = {name: len(items) for name, items in report.items() if items}
        assert not pending, f"Review English strings in {output}: {pending}"
