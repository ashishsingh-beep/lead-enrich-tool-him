"""
Automation workers — Phase 5 (optional):
  apollo_sequence_worker  → push enriched contacts to Apollo email sequence
  expandi_linkedin_worker → push Hot/Warm contacts to Expandi LinkedIn campaign
"""
from utils.apollo import apollo_create_sequence
from utils.expandi import expandi_create_campaign, expandi_add_leads, build_expandi_leads


def apollo_sequence_worker(job_id, cfg, DATA, job_emit, job_done):
    """Push enriched contacts into an Apollo email sequence."""
    apollo_key    = cfg.get("apolloKey", "")
    sequence_name = cfg.get("apolloSequenceName", "Wildnet Edge Outreach")

    master = DATA.get("master", [])
    if not master:
        job_emit(job_id, "log", msg="No master contacts to push to Apollo. Run Enrich first.", level="err")
        job_done(job_id, {"pushed": 0})
        return

    # Only push contacts with email
    contacts = [
        {
            "first_name": r.get("Name","").split()[0] if r.get("Name") else "",
            "last_name":  " ".join(r.get("Name","").split()[1:]) if r.get("Name") else "",
            "email":      r.get("Email",""),
            "company":    r.get("Company",""),
            "title":      r.get("Title",""),
        }
        for r in master if r.get("Email")
    ]

    if not contacts:
        job_emit(job_id, "log", msg="No contacts with email found. Enrich emails first.", level="err")
        job_done(job_id, {"pushed": 0})
        return

    job_emit(job_id, "log", msg=f"📨 Pushing {len(contacts)} contacts to Apollo sequence: '{sequence_name}'...", level="info")

    try:
        success, result = apollo_create_sequence(apollo_key, sequence_name, contacts)
        if success:
            job_emit(job_id, "log",
                msg=f"✅ Apollo sequence created. Added: {result['added']} | Failed: {len(result['errors'])}",
                level="ok")
            if result["errors"]:
                for e in result["errors"][:5]:
                    job_emit(job_id, "log", msg=f"  ⚠ {e}", level="warn")
            job_done(job_id, {"pushed": result["added"], "sequence_id": result.get("sequence_id")})
        else:
            job_emit(job_id, "log", msg=f"Apollo sequence failed: {result}", level="err")
            job_done(job_id, {"pushed": 0})
    except Exception as e:
        job_emit(job_id, "log", msg=f"Apollo sequence error: {str(e)}", level="err")
        job_done(job_id, {"pushed": 0})


def expandi_linkedin_worker(job_id, cfg, DATA, job_emit, job_done):
    """Push Hot + Warm contacts to Expandi LinkedIn campaign."""
    expandi_key     = cfg.get("expandiKey", "")
    campaign_name   = cfg.get("expandiCampaignName", "Wildnet Edge LinkedIn")
    campaign_type   = cfg.get("expandiCampaignType", "connector")  # connector | message | inmail

    if not expandi_key:
        job_emit(job_id, "log", msg="Expandi API key not set. Add it in Settings.", level="err")
        job_done(job_id, {"pushed": 0})
        return

    contacts  = DATA.get("contacts", [])
    outreach  = DATA.get("outreach", [])

    if not contacts:
        job_emit(job_id, "log", msg="No enriched contacts found. Run Enrich first.", level="err")
        job_done(job_id, {"pushed": 0})
        return

    # Build Expandi lead payloads (Hot + Warm with LinkedIn URLs only)
    leads = build_expandi_leads(contacts, outreach)

    if not leads:
        job_emit(job_id, "log", msg="No Hot/Warm contacts with LinkedIn URLs found.", level="warn")
        job_done(job_id, {"pushed": 0})
        return

    job_emit(job_id, "log", msg=f"🔗 Creating Expandi campaign: '{campaign_name}' ({campaign_type})...", level="info")

    try:
        status, camp_data = expandi_create_campaign(expandi_key, campaign_name, campaign_type)
        if status not in (200, 201):
            job_emit(job_id, "log", msg=f"Expandi campaign creation failed ({status}): {str(camp_data)[:200]}", level="err")
            job_done(job_id, {"pushed": 0})
            return

        campaign_id = (camp_data.get("campaign") or camp_data).get("id")
        if not campaign_id:
            # Try to use a pre-configured campaign ID if creation didn't return one
            campaign_id = cfg.get("expandiCampaignId", "")

        if not campaign_id:
            job_emit(job_id, "log", msg="Could not get Expandi campaign ID. Set expandiCampaignId in config.", level="err")
            job_done(job_id, {"pushed": 0})
            return

        job_emit(job_id, "log", msg=f"✅ Campaign ready (ID: {campaign_id}). Pushing {len(leads)} leads...", level="ok")

        results = expandi_add_leads(expandi_key, campaign_id, leads)

        job_emit(job_id, "log",
            msg=f"LinkedIn automation: {results['added']} leads added | {results['failed']} failed",
            level="ok" if results["added"] > 0 else "warn")

        for e in results.get("errors", [])[:5]:
            job_emit(job_id, "log", msg=f"  ⚠ {e}", level="warn")

        job_done(job_id, {
            "pushed":      results["added"],
            "failed":      results["failed"],
            "campaign_id": campaign_id,
        })
    except Exception as e:
        job_emit(job_id, "log", msg=f"Expandi error: {str(e)}", level="err")
        job_done(job_id, {"pushed": 0})
