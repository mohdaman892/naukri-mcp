"""Synchronization service - applies approved changes to Naukri and verifies."""

from __future__ import annotations

from datetime import datetime

from ..connectors import ConnectorRegistry
from ..connectors.naukri import NaukriConnector
from ..database.repository import ProfileRepository
from ..models import ProposedChange, ApprovalStatus


class SynchronizationService:

    def __init__(self):
        self.repo = ProfileRepository()

    async def apply_approved_changes(self, change_ids: list[str] | None = None, wipe_stale: bool = True) -> list[dict]:
        """Apply only approved changes to Naukri. If wipe_stale is True, stale data is removed first."""
        if change_ids:
            changes = [self.repo.get_change(cid) for cid in change_ids]
            changes = [c for c in changes if c is not None]
        else:
            changes = self.repo.get_changes(status=ApprovalStatus.APPROVED.value)

        if not changes:
            return [{"message": "No approved changes to apply."}]

        naukri = ConnectorRegistry.get("naukri")
        if not naukri or not isinstance(naukri, NaukriConnector):
            return [{"message": "Naukri connector not available."}]

        results = []
        for change in changes:
            if change.status != ApprovalStatus.APPROVED.value:
                results.append({
                    "change_id": change.change_id,
                    "status": "skipped",
                    "message": f"Change is {change.status}, not approved.",
                })
                continue

            # Map field names to Naukri update fields
            field = change.field_name
            if field.startswith("project:") or field.startswith("employment:"):
                # These require manual entry on Naukri
                results.append({
                    "change_id": change.change_id,
                    "field": field,
                    "status": "manual_required",
                    "message": f"This field must be added/updated manually on Naukri. Proposed value:\n{change.proposed_value}",
                })
                self.repo.update_change_status(change.change_id, ApprovalStatus.PENDING.value)
                continue

            update_result = await naukri.update_field(field, change.proposed_value, wipe_stale=wipe_stale)

            if update_result.get("success"):
                self.repo.update_change_status(
                    change.change_id,
                    ApprovalStatus.APPLIED.value,
                    applied_at=datetime.utcnow(),
                )
                results.append({
                    "change_id": change.change_id,
                    "field": field,
                    "status": "applied",
                    "message": update_result.get("message", "Applied successfully."),
                })
            else:
                status = update_result.get("status", "error")
                if status == "unsupported":
                    results.append({
                        "change_id": change.change_id,
                        "field": field,
                        "status": "unsupported",
                        "message": update_result.get("message", "Field update not supported."),
                        "proposed_value": change.proposed_value,
                    })
                else:
                    self.repo.update_change_status(
                        change.change_id,
                        ApprovalStatus.FAILED.value,
                    )
                    results.append({
                        "change_id": change.change_id,
                        "field": field,
                        "status": "failed",
                        "message": update_result.get("message", "Update failed."),
                    })

        return results

    async def verify_changes(self, change_ids: list[str] | None = None) -> list[dict]:
        """Read Naukri profile and verify applied changes."""
        if change_ids:
            changes = [self.repo.get_change(cid) for cid in change_ids]
            changes = [c for c in changes if c and c.status == ApprovalStatus.APPLIED.value]
        else:
            changes = self.repo.get_changes(status=ApprovalStatus.APPLIED.value)

        if not changes:
            return [{"message": "No applied changes to verify."}]

        naukri = ConnectorRegistry.get("naukri")
        if not naukri or not isinstance(naukri, NaukriConnector):
            return [{"message": "Naukri connector not available."}]

        current = await naukri.read_current_profile()
        if not current.get("success"):
            return [{"message": f"Could not read Naukri profile: {current.get('error', 'Unknown error')}"}]

        profile_data = current.get("profile", {})
        skills_data = current.get("skills", [])

        results = []
        for change in changes:
            verified = False

            if change.field_name == "headline":
                verified = change.proposed_value.lower() in profile_data.get("headline", "").lower()
            elif change.field_name == "summary":
                # Check if significant portion of new summary is present
                proposed_words = set(change.proposed_value.lower().split()[:10])
                current_words = set(profile_data.get("summary", "").lower().split())
                overlap = len(proposed_words & current_words)
                verified = overlap >= len(proposed_words) * 0.5
            elif change.field_name == "skills":
                current_skills = {s.get("name", "").lower() for s in skills_data}
                new_skills = {s.strip().lower() for s in change.proposed_value.split(",")}
                added = new_skills & current_skills
                verified = len(added) >= len(new_skills) * 0.5

            if verified:
                self.repo.update_change_status(
                    change.change_id,
                    ApprovalStatus.VERIFIED.value,
                    verified_at=datetime.utcnow(),
                )
                results.append({
                    "change_id": change.change_id,
                    "field": change.field_name,
                    "status": "verified",
                    "message": "Change verified on Naukri profile.",
                })
            else:
                results.append({
                    "change_id": change.change_id,
                    "field": change.field_name,
                    "status": "unverified",
                    "message": "Could not verify change on Naukri. May need manual check.",
                })

        return results
