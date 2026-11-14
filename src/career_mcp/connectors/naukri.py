"""Naukri connector - reads and updates Naukri.com profile via Playwright."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from datetime import datetime
from typing import Optional

from .base import BaseConnector, ConnectorResult
from ..models import ProfessionalProfile, Skill, Employment, SourceType
from ..config import load_config


PLAYWRIGHT_DATA_DIR = Path("playwright-data")


class NaukriConnector(BaseConnector):
    name = "naukri"
    description = "Naukri.com profile (via browser automation with manual login)"

    def __init__(self):
        self._config = load_config()
        self._browser = None
        self._context = None
        self._page = None

    async def is_available(self) -> bool:
        return bool(self._config.naukri_url)

    async def _ensure_browser(self):
        """Launch or reuse a persistent Playwright browser context."""
        if self._page and not self._page.is_closed():
            return

        try:
            from playwright.async_api import async_playwright
        except ImportError:
            raise RuntimeError(
                "Playwright not installed. Run: pip install playwright && python -m playwright install chromium"
            )

        pw = await async_playwright().start()
        PLAYWRIGHT_DATA_DIR.mkdir(exist_ok=True)
        self._context = await pw.chromium.launch_persistent_context(
            user_data_dir=str(PLAYWRIGHT_DATA_DIR),
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._page = self._context.pages[0] if self._context.pages else await self._context.new_page()

    async def _check_logged_in(self) -> bool:
        """Check if user is logged into Naukri."""
        try:
            await self._page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=20000)
            await self._page.wait_for_timeout(3000)
            clean_path = self._page.url.split("?")[0].lower()
            if "/login" in clean_path or "/register" in clean_path or "nlogin" in clean_path:
                return False
            if "/mnjuser/profile" in clean_path:
                return True
            profile_el = await self._page.query_selector(".widgetHead, .profileHead, .lazy-profile-header, [class*='resumeHeadline']")
            return profile_el is not None
        except Exception:
            return False

    async def wait_for_login(self, timeout_seconds: int = 180) -> bool:
        """Wait for the user to complete login in the visible browser window."""
        await self._ensure_browser()
        if await self._check_logged_in():
            return True

        print(f"\n[Browser Action Required] Chromium window is open.")
        print(f"Please log into your Naukri account in the Chromium window (waiting up to {timeout_seconds}s)...")
        await self._page.goto("https://www.naukri.com/nlogin/login?URL=//www.naukri.com/mnjuser/profile", wait_until="domcontentloaded")

        start_time = asyncio.get_event_loop().time()
        while asyncio.get_event_loop().time() - start_time < timeout_seconds:
            await self._page.wait_for_timeout(3000)
            clean_path = self._page.url.split("?")[0].lower()
            if "nlogin" not in clean_path and "/login" not in clean_path and "/register" not in clean_path:
                if "/mnjuser/profile" in clean_path or "my-naukri" in clean_path or "homepage" in clean_path:
                    print("[Success] Logged in to Naukri!")
                    # Ensure we are on the profile page
                    if "/mnjuser/profile" not in self._page.url:
                        await self._page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded")
                        await self._page.wait_for_timeout(3000)
                    return True

        return False

    async def fetch(self, **kwargs) -> ConnectorResult:
        result = ConnectorResult(source_name=self.name)

        if not await self.is_available():
            result.success = False
            result.error = "NAUKRI_PROFILE_URL not configured."
            return result

        try:
            await self._ensure_browser()

            if not await self._check_logged_in():
                result.success = False
                result.error = (
                    "Not logged into Naukri. Please:\n"
                    "1. A Chromium browser window should have opened.\n"
                    "2. Log into your Naukri account manually.\n"
                    "3. Run this tool again after login."
                )
                return result

            # Read profile data from the page
            profile_data = await self._read_profile()
            result.profile = profile_data["profile"]
            result.skills = profile_data["skills"]
            result.success = True
            result.count_items()

        except Exception as e:
            result.success = False
            result.error = f"Naukri fetch error: {e}"

        return result

    async def _read_profile(self) -> dict:
        """Read profile data from Naukri profile page."""
        page = self._page
        profile = ProfessionalProfile()
        skills = []

        await page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(3000)

        # Name
        name_el = await page.query_selector(".widgetHead .name, .profileHead .name, [class*='name']")
        if name_el:
            profile.name = (await name_el.inner_text()).strip()

        # Headline / Resume Headline
        headline_el = await page.query_selector("[class*='resumeHeadline'] .txt, [class*='headline']")
        if headline_el:
            profile.headline = (await headline_el.inner_text()).strip()

        # Summary / Profile Summary
        summary_el = await page.query_selector("[class*='profileSummary'] .txt, [class*='summary']")
        if summary_el:
            profile.summary = (await summary_el.inner_text()).strip()

        # Skills / Key Skills
        skill_els = await page.query_selector_all("[class*='keySkill'] .chip, [class*='skill'] .chip, [class*='keySkills'] span")
        for el in skill_els:
            text = (await el.inner_text()).strip()
            if text:
                skills.append(Skill(
                    name=text,
                    source=SourceType.NAUKRI,
                    evidence="Listed on Naukri profile",
                ))

        # Employment
        emp_sections = await page.query_selector_all("[class*='experience'] [class*='detail'], [class*='employment'] [class*='detail']")
        for section in emp_sections:
            title_el = await section.query_selector("[class*='title'], [class*='designation']")
            company_el = await section.query_selector("[class*='company'], [class*='org']")
            dur_el = await section.query_selector("[class*='duration'], [class*='period']")
            desc_el = await section.query_selector("[class*='description'], p")

            title = (await title_el.inner_text()).strip() if title_el else ""
            company = (await company_el.inner_text()).strip() if company_el else ""
            duration = (await dur_el.inner_text()).strip() if dur_el else ""
            description = (await desc_el.inner_text()).strip() if desc_el else ""

            if company or title:
                profile.employment.append(Employment(
                    company=company, title=title, description=description,
                    source=SourceType.NAUKRI,
                ))

        # Location
        loc_el = await page.query_selector("[class*='location'] .txt, [class*='location']")
        if loc_el:
            profile.location = (await loc_el.inner_text()).strip()

        return {"profile": profile, "skills": skills}

    async def update_field(self, field: str, value: str, wipe_stale: bool = True) -> dict:
        """
        Attempt to update a specific field on Naukri profile.
        Returns {"success": bool, "message": str}
        """
        supported_fields = {
            "headline": self._update_headline,
            "summary": self._update_summary,
            "skills": lambda val: self._update_skills(val, wipe_stale=wipe_stale),
        }

        if field not in supported_fields:
            return {
                "success": False,
                "message": f"Field '{field}' update is not supported. Supported: {list(supported_fields.keys())}",
                "status": "unsupported",
            }

        try:
            await self._ensure_browser()
            if not await self._check_logged_in():
                return {
                    "success": False,
                    "message": "Not logged into Naukri. Please log in manually in the browser window.",
                    "status": "auth_required",
                }
            return await supported_fields[field](value)
        except Exception as e:
            return {"success": False, "message": f"Update failed: {e}", "status": "error"}

    async def _update_headline(self, value: str) -> dict:
        page = self._page
        await page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(2000)

        # Click edit on resume headline section
        edit_btn = await page.query_selector("[class*='resumeHeadline'] [class*='edit'], [class*='resumeHeadline'] .editIcon")
        if not edit_btn:
            return {"success": False, "message": "Could not find headline edit button.", "status": "unsupported"}

        await edit_btn.click()
        await page.wait_for_timeout(1000)

        textarea = await page.query_selector("[class*='resumeHeadline'] textarea, .editForm textarea")
        if not textarea:
            return {"success": False, "message": "Could not find headline textarea.", "status": "unsupported"}

        # Clear stale data completely
        await textarea.fill("")
        await textarea.type(value, delay=20)

        save_btn = await page.query_selector("[class*='resumeHeadline'] button[type='submit'], .editForm button[type='submit'], button:has-text('Save')")
        if save_btn:
            await save_btn.click()
            await page.wait_for_timeout(2000)
            return {"success": True, "message": "Headline updated (previous stale headline replaced)."}

        return {"success": False, "message": "Could not find save button.", "status": "unsupported"}

    async def _update_summary(self, value: str) -> dict:
        page = self._page
        await page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(2000)

        edit_btn = await page.query_selector("[class*='profileSummary'] [class*='edit'], [class*='summary'] .editIcon")
        if not edit_btn:
            return {"success": False, "message": "Could not find summary edit button.", "status": "unsupported"}

        await edit_btn.click()
        await page.wait_for_timeout(1000)

        textarea = await page.query_selector("[class*='profileSummary'] textarea, .editForm textarea")
        if not textarea:
            return {"success": False, "message": "Could not find summary textarea.", "status": "unsupported"}

        # Clear stale data completely
        await textarea.fill("")
        await textarea.type(value, delay=20)

        save_btn = await page.query_selector("button[type='submit'], button:has-text('Save')")
        if save_btn:
            await save_btn.click()
            await page.wait_for_timeout(2000)
            return {"success": True, "message": "Summary updated (previous stale summary replaced)."}

        return {"success": False, "message": "Could not find save button.", "status": "unsupported"}

    async def _update_skills(self, value: str, wipe_stale: bool = True) -> dict:
        """Update skills. If wipe_stale is True, removes all existing chips first."""
        page = self._page
        await page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(2000)

        edit_btn = await page.query_selector("[class*='keySkill'] [class*='edit'], [class*='skill'] .editIcon")
        if not edit_btn:
            return {"success": False, "message": "Could not find skills edit button.", "status": "unsupported"}

        await edit_btn.click()
        await page.wait_for_timeout(1500)

        # Wipe existing stale skill chips if requested
        if wipe_stale:
            remove_buttons = await page.query_selector_all(
                ".chip [class*='cross'], .chip [class*='close'], .chip [class*='delete'], .chip a, .chip svg, .chip i"
            )
            for btn in remove_buttons:
                try:
                    await btn.click()
                    await page.wait_for_timeout(100)
                except Exception:
                    pass

        # Find skill input
        skill_input = await page.query_selector("[class*='keySkill'] input, .editForm input[type='text']")
        if not skill_input:
            return {"success": False, "message": "Could not find skill input field.", "status": "unsupported"}

        new_skills = [s.strip() for s in value.split(",") if s.strip()]
        added = 0
        for skill in new_skills:
            await skill_input.fill(skill)
            await page.wait_for_timeout(400)
            await page.keyboard.press("Enter")
            await page.wait_for_timeout(200)
            added += 1

        save_btn = await page.query_selector("button[type='submit'], button:has-text('Save')")
        if save_btn:
            await save_btn.click()
            await page.wait_for_timeout(2000)
            return {"success": True, "message": f"Wiped stale skills and added {added} fresh skills." if wipe_stale else f"Added {added} skills."}

        return {"success": False, "message": "Could not find save button.", "status": "unsupported"}

    async def wipe_all_stale_data(self, wait_for_login_prompt: bool = True) -> dict:
        """Wipe headline, summary, and skills completely from Naukri profile."""
        await self._ensure_browser()
        if not await self._check_logged_in():
            if wait_for_login_prompt:
                logged_in = await self.wait_for_login()
                if not logged_in:
                    return {"success": False, "message": "Login timeout. Please try again after logging in."}
            else:
                return {"success": False, "message": "Not logged into Naukri."}

        page = self._page
        results = {}

        # 1. Wipe headline
        try:
            h_res = await self._update_headline("")
            results["headline"] = h_res.get("success", False)
        except Exception as e:
            results["headline"] = f"Failed: {e}"

        # 2. Wipe summary
        try:
            s_res = await self._update_summary("")
            results["summary"] = s_res.get("success", False)
        except Exception as e:
            results["summary"] = f"Failed: {e}"

        # 3. Wipe skills
        try:
            sk_res = await self._update_skills("", wipe_stale=True)
            results["skills"] = sk_res.get("success", False)
        except Exception as e:
            results["skills"] = f"Failed: {e}"

        return {"success": True, "sections_wiped": results}

    async def read_current_profile(self) -> dict:
        """Read profile again for verification."""
        try:
            await self._ensure_browser()
            if not await self._check_logged_in():
                return {"success": False, "error": "Not logged in."}
            data = await self._read_profile()
            return {
                "success": True,
                "profile": data["profile"].model_dump(),
                "skills": [s.model_dump() for s in data["skills"]],
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def status(self) -> dict:
        base = super().status()
        base["url"] = self._config.naukri_url
        base["note"] = "Requires manual login via browser. Run career_sources_sync with source='naukri' to open browser."
        return base
