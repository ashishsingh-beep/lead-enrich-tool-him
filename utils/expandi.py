"""
Expandi LinkedIn Automation Client
===================================
Expandi is a cloud-based LinkedIn automation tool with a REST API.
It handles connection requests, follow-up messages, and sequences safely
within LinkedIn's rate limits to prevent account bans.

SETUP:
1. Create account at https://expandi.io
2. Connect your LinkedIn account inside Expandi dashboard
3. Get API key from Expandi Settings → API
4. Set EXPANDI_API_KEY and EXPANDI_CAMPAIGN_ID in the app config

API Docs: https://help.expandi.io/en/articles/api
"""

import requests
import time

EXPANDI_BASE = "https://api.expandi.io"


def expandi_headers(api_key):
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }


def expandi_get_campaigns(api_key):
    """List all campaigns in your Expandi account."""
    r = requests.get(
        f"{EXPANDI_BASE}/api/v1/campaigns",
        headers=expandi_headers(api_key),
        timeout=30,
    )
    return r.status_code, r.json()


def expandi_create_campaign(api_key, campaign_name, campaign_type="connector"):
    """
    Create a new LinkedIn campaign.
    campaign_type options: 'connector' (connect + follow-up) | 'message' (message only) | 'inmail'
    """
    r = requests.post(
        f"{EXPANDI_BASE}/api/v1/campaigns",
        headers=expandi_headers(api_key),
        json={
            "name": campaign_name,
            "campaign_type": campaign_type,
            "status": "active",
        },
        timeout=30,
    )
    return r.status_code, r.json()


def expandi_add_leads(api_key, campaign_id, leads):
    """
    Add LinkedIn leads to a campaign.
    leads: list of dicts with keys:
        - linkedin_url (required)
        - first_name, last_name, company, title (optional, for personalization)
        - connect_note (optional, <300 chars)
        - message_1, message_2 (optional follow-up messages)
    """
    results = {"added": 0, "failed": 0, "errors": []}

    for lead in leads:
        linkedin_url = lead.get("linkedin_url") or lead.get("linkedin", "")
        if not linkedin_url or "linkedin.com" not in str(linkedin_url):
            results["failed"] += 1
            results["errors"].append(f"No valid LinkedIn URL for {lead.get('fullName', '?')}")
            continue

        payload = {
            "campaign_id": campaign_id,
            "linkedin_url": linkedin_url,
            "first_name": lead.get("first_name", lead.get("fullName", "").split()[0] if lead.get("fullName") else ""),
            "last_name": lead.get("last_name", " ".join(lead.get("fullName", "").split()[1:]) if lead.get("fullName") else ""),
            "company_name": lead.get("company", ""),
            "position": lead.get("title", ""),
        }

        # Attach personalized messages if provided
        if lead.get("connect_note"):
            payload["connect_note"] = lead["connect_note"][:299]  # Expandi enforces <300
        if lead.get("message_1"):
            payload["message_1"] = lead["message_1"]
        if lead.get("message_2"):
            payload["message_2"] = lead["message_2"]

        r = requests.post(
            f"{EXPANDI_BASE}/api/v1/leads",
            headers=expandi_headers(api_key),
            json=payload,
            timeout=30,
        )

        if r.status_code in (200, 201):
            results["added"] += 1
        else:
            results["failed"] += 1
            try:
                err = r.json().get("message", r.text[:100])
            except Exception:
                err = r.text[:100]
            results["errors"].append(f"{lead.get('fullName', '?')}: {err}")

        time.sleep(0.5)  # Stay within Expandi rate limits

    return results


def expandi_get_campaign_stats(api_key, campaign_id):
    """Get stats for a specific campaign."""
    r = requests.get(
        f"{EXPANDI_BASE}/api/v1/campaigns/{campaign_id}/stats",
        headers=expandi_headers(api_key),
        timeout=30,
    )
    return r.status_code, r.json()


def build_expandi_leads(contacts, outreach_data):
    """
    Merge contact data with generated outreach to build Expandi lead payloads.
    Only includes Hot and Warm contacts with LinkedIn URLs.
    """
    outreach_map = {
        o.get("fullName", "").lower(): o
        for o in (outreach_data or [])
    }

    leads = []
    for c in contacts:
        tier = c.get("tier", "Cold")
        if tier == "Cold":
            continue  # Skip cold contacts for LinkedIn (save credits)

        linkedin_url = c.get("linkedin", "")
        if not linkedin_url:
            continue

        name_key = c.get("fullName", "").lower()
        o = outreach_map.get(name_key, {})

        leads.append({
            "fullName": c.get("fullName", ""),
            "linkedin_url": linkedin_url,
            "company": c.get("company", ""),
            "title": c.get("title", ""),
            "tier": tier,
            "connect_note": o.get("linkedinConnect", ""),
            "message_1": o.get("linkedinMsg1", ""),
            "message_2": o.get("linkedinFollowUp", ""),
        })

    return leads
