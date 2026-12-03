"""Actual local Chromium keyboard and DOM exercise, not a WCAG audit."""
from pathlib import Path
from playwright.sync_api import sync_playwright
HTML=Path(__file__).with_name('contest.html')

def run():
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
        page=browser.new_page(); page.set_content(HTML.read_text()); focus=[]
        for _ in range(3):
            page.keyboard.press('Tab');focus.append(page.evaluate('document.activeElement.id'))
        page.keyboard.press('Shift+Tab'); page.keyboard.type('Please review the source evidence');page.keyboard.press('Tab');page.keyboard.press('Enter')
        status=page.locator('[role=status]').inner_text(); label=page.get_by_label('Reason for contesting').count()
        invalid=page.evaluate("document.getElementById('reason').getAttribute('aria-invalid')")
        # Intentionally broken negative control: no accessible label and skipped keyboard button.
        page.set_content('<input id="unlabelled"><button tabindex="-1">Submit</button>')
        bad_label=page.get_by_label('Reason for contesting').count()
        page.keyboard.press('Tab'); bad_focus=page.evaluate('document.activeElement.id')
        browser.close()
    return {'focus_order':focus,'label_matches':label,'status':status,'aria_invalid':invalid,'negative_label_matches':bad_label,'negative_first_focus':bad_focus}
