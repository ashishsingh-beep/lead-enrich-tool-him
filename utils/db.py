import os
import uuid
from datetime import datetime, timedelta
from supabase import create_client, Client

SUPABASE_URL = "https://sqytydkhhldmqeoqdizi.supabase.co"
SUPABASE_ANON_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InNxeXR5ZGtoaGxkbXFlb3FkaXppIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzU3Mjk5NzAsImV4cCI6MjA5MTMwNTk3MH0.7QbccjB9ZTu00PabNjNNzavso88dPpUNkGnD4YIyYAE"

supabase: Client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)

def extract_slug(url):
    """Extract LinkedIn slug from URL."""
    if not url: return ""
    url = url.strip().rstrip("/")
    if "/in/" in url:
        return url.split("/in/")[-1].split("?")[0].split("/")[0]
    return url.split("/")[-1].split("?")[0]

def format_name(slug):
    """Format slug (abc-dev) to name (Abc Dev)."""
    if not slug: return "Unknown User"
    return " ".join([word.capitalize() for word in slug.replace("-", " ").replace(".", " ").split()])

def sync_to_db(master, cfg, job_emit=None):
    """Sync enriched results to Supabase in automated mode."""
    user_url = cfg.get("autoLinkedinUrl", "")
    campaign_name = cfg.get("autoCampaignName", "Wildnet Automated Campaign")
    
    if not user_url:
        if job_emit: job_emit("Sync error: Missing LinkedIn Profile URL", level="err")
        return

    user_slug = extract_slug(user_url)
    display_name = format_name(user_slug)

    try:
        # 1. Upsert User
        user_data = {
            "user_linkedin_profile_id": user_slug,
            "display_name": display_name,
            "profile_url": user_url
        }
        # Check if exists to avoid updating profile_url as requested
        res = supabase.table("users").select("user_linkedin_profile_id").eq("user_linkedin_profile_id", user_slug).execute()
        if not res.data:
            supabase.table("users").insert(user_data).execute()
        
        # 2. Upsert Settings (Overwrite message_provider = csv)
        settings_res = supabase.table("settings").select("id").eq("user_linkedin_profile_id", user_slug).execute()
        settings_data = {
            "user_linkedin_profile_id": user_slug,
            "message_provider": "csv",
            "updated_at": datetime.utcnow().isoformat() + "Z"
        }
        if settings_res.data:
            supabase.table("settings").update(settings_data).eq("user_linkedin_profile_id", user_slug).execute()
        else:
            supabase.table("settings").insert(settings_data).execute()

        # 3. Create New Campaign
        scheduled_at = (datetime.utcnow() + timedelta(minutes=3)).isoformat() + "Z" # 2-5 mins (picked 3), UTC
        campaign_id = str(uuid.uuid4())
        campaign_data = {
            "id": campaign_id,
            "user_linkedin_profile_id": user_slug,
            "name": campaign_name,
            "status": "active",
            "scheduled_at": scheduled_at
        }
        supabase.table("campaigns").insert(campaign_data).execute()

        # 4. Insert Leads
        leads_to_insert = []
        for r in master:
            # Map based on schema
            lead_url = r.get("LinkedIn", "")
            lead_slug = extract_slug(lead_url)
            location = ", ".join(filter(None, [r.get("City"), r.get("State")]))
            
            leads_to_insert.append({
                "id": str(uuid.uuid4()),
                "user_linkedin_profile_id": user_slug,
                "campaign_id": campaign_id,
                "lead_linkedin_url": lead_url,
                "lead_linkedin_slug": lead_slug,
                "full_name": r.get("Name", ""),
                "headline": r.get("Title", ""),
                "company": r.get("Company", ""),
                "location": location,
                "status": "lead",
                "custom_note": r.get("linkedinConnect", ""),
                "custom_message": r.get("linkedinMsg1", ""),
                "follow_up_count": 0,
                "email_1_subject": r.get("email1Subject", ""),
                "email_1_body": r.get("email1Body", ""),
                "email_2_subject": r.get("followUp1Subject", ""),
                "email_2_body": r.get("followUp1Body", ""),
                "email_3_subject": r.get("followUp2Subject", ""),
                "email_3_body": r.get("followUp2Body", ""),
                "email_id": r.get("Email", ""),
                "phone_no": r.get("Phone", ""),
                "city": r.get("City", ""),
                "state": r.get("State", ""),
                "country": r.get("Country", ""),
                "timezone": r.get("Timezone", "")
            })
        
        if leads_to_insert:
            # Supabase handles bulk insert with list
            supabase.table("leads").insert(leads_to_insert).execute()
            if job_emit: job_emit(f"✅ Successfully synced {len(leads_to_insert)} leads to Supabase.", level="ok")

    except Exception as e:
        if job_emit: job_emit(f"❌ Database Sync Error: {str(e)}", level="err")
        print(f"DB Sync Error: {e}")
