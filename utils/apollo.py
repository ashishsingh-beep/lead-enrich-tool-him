"""Apollo API client — all filter params wired cleanly."""
import requests
import time

APOLLO_BASE = "https://api.apollo.io/v1"

FUNDING_STAGES = [
    "seed", "series_a", "series_b", "series_c", "series_d_plus",
    "private_equity", "public", "bootstrapped"
]

REVENUE_RANGES = [
    "1_1000000", "1000000_10000000", "10000000_50000000",
    "50000000_200000000", "200000000_1000000000", "1000000000_max"
]

REVENUE_LABELS = {
    "1_1000000": "Under $1M",
    "1000000_10000000": "$1M–$10M",
    "10000000_50000000": "$10M–$50M",
    "50000000_200000000": "$50M–$200M",
    "200000000_1000000000": "$200M–$1B",
    "1000000000_max": "$1B+",
}


def apollo_search(api_key, roles, sizes, locations, industries,
                  exclude_keywords=None, tech_uids=None,
                  person_keywords=None, funding_stages=None,
                  revenue_range=None, page=1):
    """
    Full Apollo people search with all supported filter params.
    """
    industry_tags = [t.strip() for t in industries.split(",") if t.strip()]

    payload = {
        "page": page,
        "per_page": 100,
        "person_titles": roles,
        "organization_num_employees_ranges": sizes,
        "person_locations": locations,
        "q_organization_keyword_tags": industry_tags,
        "person_seniorities": ["c_suite", "vp", "director"],
    }

    if exclude_keywords:
        tags = [t.strip() for t in exclude_keywords.split(",") if t.strip()]
        if tags:
            payload["q_not_organization_keyword_tags"] = tags

    if tech_uids:
        uids = [t.strip() for t in tech_uids.split(",") if t.strip()]
        if uids:
            payload["currently_using_any_of_following_technology_uids"] = uids

    if person_keywords:
        payload["person_keywords"] = [person_keywords.strip()]

    if funding_stages:
        payload["organization_latest_funding_stage_cd"] = funding_stages

    if revenue_range:
        payload["revenue_range"] = {"min": revenue_range.split("_")[0],
                                     "max": revenue_range.split("_")[1] if "_" in revenue_range else None}

    r = requests.post(
        f"{APOLLO_BASE}/mixed_people/api_search",
        headers={
            "Content-Type": "application/json",
            "Cache-Control": "no-cache",
            "X-Api-Key": api_key,
        },
        json=payload,
        timeout=30,
    )
    return r.status_code, r.json()


def apollo_enrich(api_key, person_id):
    """Enrich a single person by Apollo ID, revealing emails."""
    r = requests.post(
        f"{APOLLO_BASE}/people/match",
        headers={
            "Content-Type": "application/json",
            "Cache-Control": "no-cache",
            "X-Api-Key": api_key,
        },
        json={"id": person_id, "reveal_personal_emails": True},
        timeout=30,
    )
    return r.json()


def apollo_create_sequence(api_key, sequence_name, contacts):
    """
    Push enriched contacts into an Apollo email sequence.
    Requires Apollo Sequences feature (Growth plan+).
    contacts: list of dicts with keys: first_name, last_name, email, company
    """
    # Step 1: Create or find sequence
    seq_resp = requests.post(
        f"{APOLLO_BASE}/emailer_campaigns",
        headers={
            "Content-Type": "application/json",
            "Cache-Control": "no-cache",
            "X-Api-Key": api_key,
        },
        json={"name": sequence_name, "active": True},
        timeout=30,
    )
    if seq_resp.status_code not in (200, 201):
        return False, f"Sequence creation failed: {seq_resp.status_code}"

    seq_data = seq_resp.json()
    seq_id = (seq_data.get("emailer_campaign") or {}).get("id")
    if not seq_id:
        return False, "Could not extract sequence ID"

    # Step 2: Push contacts
    added = 0
    errors = []
    for c in contacts:
        if not c.get("email"):
            continue
        cr = requests.post(
            f"{APOLLO_BASE}/contacts",
            headers={
                "Content-Type": "application/json",
                "Cache-Control": "no-cache",
                "X-Api-Key": api_key,
            },
            json={
                "first_name": c.get("first_name", ""),
                "last_name": c.get("last_name", ""),
                "email": c.get("email", ""),
                "organization_name": c.get("company", ""),
                "title": c.get("title", ""),
            },
            timeout=30,
        )
        if cr.status_code in (200, 201):
            contact_id = (cr.json().get("contact") or {}).get("id")
            if contact_id:
                # Add to sequence
                requests.post(
                    f"{APOLLO_BASE}/emailer_campaigns/{seq_id}/add_contact_ids",
                    headers={
                        "Content-Type": "application/json",
                        "Cache-Control": "no-cache",
                        "X-Api-Key": api_key,
                    },
                    json={"contact_ids": [contact_id]},
                    timeout=30,
                )
                added += 1
        else:
            errors.append(c.get("email"))
        time.sleep(0.3)

    return True, {"sequence_id": seq_id, "added": added, "errors": errors}
