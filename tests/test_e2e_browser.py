from __future__ import annotations

import os
import re
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright


def _find_windows_browser() -> str | None:
    candidates = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        / "Google"
        / "Chrome"
        / "Application"
        / "chrome.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        / "Google"
        / "Chrome"
        / "Application"
        / "chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", ""))
        / "Google"
        / "Chrome"
        / "Application"
        / "chrome.exe",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        / "Microsoft"
        / "Edge"
        / "Application"
        / "msedge.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        / "Microsoft"
        / "Edge"
        / "Application"
        / "msedge.exe",
    ]
    for path in candidates:
        if str(path) and path.is_file():
            return str(path)
    return None


def _launch_browser(pw):
    exe = _find_windows_browser()
    if exe:
        return pw.chromium.launch(executable_path=exe, headless=True)
    for channel in ("msedge", "chrome"):
        try:
            return pw.chromium.launch(channel=channel, headless=True)
        except Exception:
            continue
    return pw.chromium.launch(headless=True)


def test_real_browser_full_e2e_workbench(live_server: str) -> None:
    page_errors: list[str] = []
    console_errors: list[str] = []

    with sync_playwright() as pw:
        browser = _launch_browser(pw)
        try:
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.on("pageerror", lambda exc: page_errors.append(str(exc)))
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text)
                if msg.type == "error"
                else None,
            )

            page.goto(live_server, wait_until="networkidle")
            page.wait_for_selector("#workbenchShell:not([hidden])", timeout=10000)
            page.wait_for_function(
                "() => document.querySelector('#energyPillValue')?.textContent?.includes('/100')",
                timeout=10000,
            )

            # 1. Desktop (1440x900) zero horizontal overflow
            desktop_overflow = page.evaluate(
                "() => document.documentElement.scrollWidth <= window.innerWidth"
            )
            assert desktop_overflow is True, "Desktop viewport has horizontal overflow"

            # 2. Mobile (390x844) zero horizontal overflow
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(150)
            mobile_overflow = page.evaluate(
                "() => document.documentElement.scrollWidth <= window.innerWidth"
            )
            assert mobile_overflow is True, "Mobile viewport has horizontal overflow"
            page.set_viewport_size({"width": 1440, "height": 900})
            page.wait_for_timeout(150)

            # 3. Native <dialog> (#energyModal): :user-invalid + ARIA error announcement + valid submit
            initial_energy_text = page.locator("#energyPillValue").inner_text()
            page.click("#energyCheckinBtn")
            page.wait_for_selector("dialog#energyModal[open]", timeout=5000)

            page.fill("#engSleep", "30")  # invalid (> 24)
            page.click("#energyForm button[type='submit']")
            page.wait_for_function(
                "() => document.querySelector('#engSleep')?.getAttribute('aria-invalid') === 'true'",
                timeout=5000,
            )
            sleep_err_text = page.locator("#engSleep-error .error-text").inner_text().strip()
            assert sleep_err_text != ""
            is_user_invalid = page.evaluate(
                "() => { const el = document.querySelector('#engSleep'); return el.matches(':user-invalid') || el.classList.contains('user-invalid-fallback'); }"
            )
            assert is_user_invalid is True

            # Fix values and submit valid energy log -> topbar energy pulse updates
            page.fill("#engPhysical", "10")
            page.fill("#engFocus", "10")
            page.fill("#engCalm", "9")
            page.fill("#engSleep", "8")
            page.fill("#engLoad", "3")
            with page.expect_response(
                lambda r: r.url.endswith("/api/energy") and r.request.method == "POST"
            ):
                page.click("#energyForm button[type='submit']")

            page.wait_for_function(
                "() => !document.querySelector('#energyModal').open", timeout=5000
            )
            page.wait_for_function(
                "(prev) => document.querySelector('#energyPillValue')?.textContent !== prev",
                arg=initial_energy_text,
                timeout=10000,
            )
            updated_energy_text = page.locator("#energyPillValue").inner_text()
            assert updated_energy_text != initial_energy_text
            assert "/100" in updated_energy_text

            # 4. Native <dialog> (#projectModal) open & Escape close
            page.click("#newProjectBtn")
            page.wait_for_selector("dialog#projectModal[open]", timeout=5000)
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => !document.querySelector('#projectModal').open", timeout=5000
            )

            # 5. Keyboard tab switching (ArrowRight / ArrowLeft) + Stage 1 checklist persistence
            page.locator("#tab-checklist").focus()
            page.keyboard.press("ArrowRight")
            assert page.locator("#tab-mentor").get_attribute("aria-selected") == "true"
            assert page.locator("#panel-mentor").get_attribute("hidden") is None
            page.keyboard.press("ArrowLeft")
            assert page.locator("#tab-checklist").get_attribute("aria-selected") == "true"

            # Switch to Stage 1 in stepper and persist a checklist item + evidence note
            page.click('.stage-step[data-stage-num="1"]')
            first_card = page.locator("#checklistItems .checklist-card").first
            first_card.locator(".checklist-evidence-input").fill("E2E Mom Test verified evidence")
            first_card.locator(".checklist-checkbox").check()
            with page.expect_response(
                lambda r: "/api/checklists/" in r.url and r.request.method == "PATCH"
            ):
                first_card.locator(".checklist-save-btn").click()

            # Reload and verify persistence
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#workbenchShell:not([hidden])", timeout=10000)
            page.click('.stage-step[data-stage-num="1"]')
            reloaded_card = page.locator("#checklistItems .checklist-card").first
            assert reloaded_card.locator(".checklist-checkbox").is_checked() is True
            assert (
                reloaded_card.locator(".checklist-evidence-input").input_value()
                == "E2E Mom Test verified evidence"
            )

            # 6. Live SSE Super Mentor Q&A -> Archive -> Tab 3 Global Hybrid RAG <search>
            page.click("#tab-mentor")
            page.fill("#mentorQuestion", "E2E_MENTOR_SIGNAL_77 当前阶段应该砍掉什么？")
            page.click("#mentorAskBtn")
            page.wait_for_function(
                "() => (document.querySelector('#mentorAnswerText')?.textContent || '').trim().length > 20",
                timeout=15000,
            )
            page.wait_for_function(
                "() => Array.from(document.querySelectorAll('#qaArchiveList .archive-card')).some(el => el.textContent.includes('E2E_MENTOR_SIGNAL_77'))",
                timeout=10000,
            )

            # Search in Tab 3 Global Hybrid RAG <search>
            page.click("#tab-docs")
            page.fill("#ragQueryInput", "E2E_MENTOR_SIGNAL_77")
            page.click("#ragSearchBtn")
            page.wait_for_selector("#ragResultsList .rag-hit-card", timeout=10000)
            rag_text = page.locator("#ragResultsList").inner_text()
            assert "E2E_MENTOR_SIGNAL_77" in rag_text
            citation_text = page.locator("#ragResultsList .citation-chip").first.inner_text()
            assert re.search(r"\[.+:.+#L\d+-L\d+\]", citation_text)

            # 7. Tab 4 WorkflowViz SVG critical-path edge geometry & CPM table toggle
            page.click("#tab-workflow")
            page.wait_for_selector("#workflowRoot .wf-node", timeout=10000)
            page.wait_for_function(
                "() => document.querySelectorAll('#workflowRoot svg.workflow-edges path.wf-edge-path').length >= 4",
                timeout=10000,
            )
            geom = page.evaluate(
                """() => {
                    const canvas = document.querySelector('#workflowRoot .workflow-canvas');
                    const svg = document.querySelector('#workflowRoot svg.workflow-edges');
                    const paths = Array.from(svg.querySelectorAll('path.wf-edge-path'));
                    const labels = Array.from(document.querySelectorAll('#workflowRoot .wf-edge-label'));
                    const cRect = canvas.getBoundingClientRect();
                    const sRect = svg.getBoundingClientRect();
                    const validPaths = paths.every(p => {
                        const d = p.getAttribute('d') || '';
                        return d.startsWith('M ') && !d.includes('NaN') && !d.includes('undefined') && p.getTotalLength() > 10;
                    });
                    const critPaths = paths.filter(p => p.classList.contains('is-critical')).length;
                    const labelsInside = labels.every(lbl => {
                        const r = lbl.getBoundingClientRect();
                        return r.width > 0 && r.height > 0 && r.left >= cRect.left - 4 && r.right <= cRect.right + 8;
                    });
                    return {
                        pathCount: paths.length,
                        critPaths,
                        validPaths,
                        labelsInside,
                        svgWidth: sRect.width,
                        svgHeight: sRect.height,
                    };
                }"""
            )
            assert geom["pathCount"] >= 4
            assert geom["critPaths"] >= 1
            assert geom["validPaths"] is True
            assert geom["labelsInside"] is True
            assert geom["svgWidth"] > 50 and geom["svgHeight"] > 50

            page.click("#wfViewTableBtn")
            page.wait_for_selector("#workflowTableBody tr", timeout=5000)
            assert page.locator("#workflowTableBody tr").count() >= 5
            page.click("#wfViewDagBtn")

            # 8. Tab 5 Risk Scan + Decision Fusion SSE -> 4-tier DecisionChainViz
            page.click("#tab-riskDecision")
            page.click("#scanRisksBtn")
            page.wait_for_selector("#riskList .risk-card", timeout=10000)

            page.fill("#decisionPriorInput", "先做 48 小时低成本可逆探针验证")
            page.fill(
                "#decisionPromptInput",
                "应该全职辞职并投入不可逆重资产开发，还是先做 48 小时可逆验证探针？",
            )
            page.click("#runDecisionBtn")

            page.wait_for_selector("#chainVizSection:not([hidden])", timeout=15000)
            page.wait_for_function(
                "() => document.querySelectorAll('#chainVizSection .chain-tier').length === 4 && !document.querySelector('#decisionOutcomeBox').hidden",
                timeout=15000,
            )
            assert page.locator("#chainVizSection .chain-tier").count() == 4
            assert page.locator("#chainVizSection svg.chain-edges path").count() >= 3

            # Click a tier node and confirm inspector updates
            understand_node = page.locator('#chainVizSection .chain-node[data-node-id="understand"]')
            understand_node.click()
            assert understand_node.get_attribute("aria-pressed") == "true"
            assert len(page.locator("#chainVizSection .chain-inspector").inner_text().strip()) > 10

            assert page_errors == [], f"Uncaught page errors: {page_errors}"
            assert console_errors == [], f"Console errors: {console_errors}"
        finally:
            browser.close()
