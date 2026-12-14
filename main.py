import functions_framework
import requests
import os
import re
from datetime import datetime, timezone
import google.auth
from googleapiclient.discovery import build

# Grab credentials from Google Cloud Environment Variables
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL")
RANSOMWARE_API_KEY = os.environ.get("RANSOMWARE_LIVE_API_KEY")
GOOGLE_SHEET_ID = os.environ.get("GOOGLE_SHEET_ID")

# Adjust tab name if yours is not named Sheet1
SHEET_RANGE = "Sheet1!A2:E"

BASE_URL = "https://api-pro.ransomware.live"
LOOKBACK_MINUTES = 65

def fetch_watchlist_from_sheet():
    """Pulls live client and vendor rows from Google Sheets using Cloud Run's IAM identity."""
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"])
    service = build("sheets", "v4", credentials=creds, cache_discovery=False)
    
    result = service.spreadsheets().values().get(
        spreadsheetId=GOOGLE_SHEET_ID,
        range=SHEET_RANGE
    ).execute()
    
    rows = result.get("values", [])
    watchlist = []
    
    for row in rows:
        # Pad short rows if trailing columns (like Notes) are left blank
        padded = row + [""] * (5 - len(row))
        entity_name = padded[0].strip()
        domain = padded[1].strip()
        
        if not entity_name and not domain:
            continue
            
        entity_type = padded[2].strip() or "Direct Client"
        parent_clients = [c.strip() for c in padded[3].split(",") if c.strip()]
        context_note = padded[4].strip() or "Review exposure immediately."
        
        watchlist.append({
            "name": entity_name,
            "domain": domain,
            "type": entity_type,
            "affected_clients": parent_clients,
            "context": context_note
        })
        
    return watchlist

def clean_domain(url_str):
    """Normalizes URLs by removing protocols, www., and trailing paths."""
    if not url_str:
        return ""
    cleaned = url_str.lower().strip()
    cleaned = re.sub(r'^https?://', '', cleaned)
    cleaned = re.sub(r'^www\.', '', cleaned)
    cleaned = cleaned.split('/')[0]
    return cleaned

def is_match(entity, posted_name, posted_site):
    """Checks for exact domain matches or whole-word company name matches."""
    entity_name = entity["name"].lower().strip()
    entity_domain = clean_domain(entity["domain"])
    clean_posted_site = clean_domain(posted_site)

    if entity_domain and clean_posted_site:
        if clean_posted_site == entity_domain or clean_posted_site.endswith("." + entity_domain):
            return True

    if entity_name and posted_name:
        pattern = r'\b' + re.escape(entity_name) + r'\b'
        if re.search(pattern, posted_name):
            return True

    return False

def format_infostealer_summary(infostealer_data):
    if not isinstance(infostealer_data, dict):
        return "None reported"
    emp = infostealer_data.get("employees", 0)
    usr = infostealer_data.get("users", 0)
    tp = infostealer_data.get("thirdparties", 0)
    if emp or usr or tp:
        return f"⚠️ Employees: {emp} | Users: {usr} | 3rd-Party: {tp}"
    return "0 compromised credentials logged"

def send_to_slack(victim_obj, matched_entity):
    victim_name = victim_obj.get("victim", "Unknown")
    group_name = victim_obj.get("group", "Unknown Group")
    website = victim_obj.get("website") or "N/A"
    permalink = victim_obj.get("permalink", "")
    stealer_summary = format_infostealer_summary(victim_obj.get("infostealer"))

    entity_type = matched_entity.get("type", "Direct Client")
    affected = matched_entity.get("affected_clients", [])
    context_note = matched_entity.get("context", "Review exposure immediately.")

    if "vendor" in entity_type.lower() or "supplier" in entity_type.lower():
        header_text = f"⚠️ *SUPPLY-CHAIN ADVISORY: Vendor '{matched_entity['name']}' Breached* ⚠️"
        color = "#FFA500"
        client_list_str = ", ".join(affected) if affected else "Review client vendor matrix"
        action_steps = (
            f"1. *Parent Client(s) to Notify:* {client_list_str}\n"
            "2. Audit SSO/OAuth apps, API keys, or site-to-site VPNs linked to this vendor.\n"
            "3. Alert client Finance/AP teams to watch for invoice/wire-fraud BEC phishing."
        )
    else:
        header_text = f"🚨 *P1 CLIENT INCIDENT: {matched_entity['name']} Listed on Leak Site* 🚨"
        color = "#FF0000"
        action_steps = (
            "1. Trigger P1 Incident Response & verify EDR/RMM isolation.\n"
            "2. Check firewall/VPN logs and reset privileged & service accounts.\n"
            "3. Notify Primary Client Executive / vCISO."
        )

    fields = [
        {"title": "Relationship Tier", "value": entity_type, "short": True},
        {"title": "Threat Actor / Group", "value": group_name, "short": True},
        {"title": "Reported Victim", "value": victim_name, "short": True},
        {"title": "Reported Website", "value": website, "short": True},
        {"title": "Infostealer Logs", "value": stealer_summary, "short": False},
        {"title": "MSP Context", "value": context_note, "short": False},
        {"title": "Required MSP Follow-Up", "value": action_steps, "short": False}
    ]

    if permalink:
        fields.append({"title": "Intel Link", "value": permalink, "short": False})

    payload = {
        "text": header_text,
        "attachments": [
            {
                "color": color,
                "fields": fields,
                "footer": "MSP Threat Intel Monitor • Google Sheets + Ransomware.live PRO"
            }
        ]
    }

    try:
        requests.post(SLACK_WEBHOOK_URL, json=payload)
    except Exception as e:
        print(f"Error notifying Slack: {e}")

@functions_framework.http
def check_ransomware(request):
    """HTTP Cloud Function entry point for Google Cloud."""
    if not RANSOMWARE_API_KEY or not SLACK_WEBHOOK_URL or not GOOGLE_SHEET_ID:
        return "Missing configuration settings (check API key, Slack URL, or Sheet ID).", 500
        
    try:
        watchlist = fetch_watchlist_from_sheet()
    except Exception as e:
        return f"Failed to read Google Sheet: {str(e)}", 500

    headers = {
        "X-API-KEY": RANSOMWARE_API_KEY,
        "User-Agent": "MSP-Ransomware-Monitor/4.0"
    }
    
    try:
        response = requests.get(f"{BASE_URL}/victims/recent", headers=headers)
        if response.status_code != 200:
            return f"API Connection Error: {response.status_code}", response.status_code
            
        recent_victims = response.json().get("victims", [])
        now_utc = datetime.now(timezone.utc)
        
        for victim in recent_victims:
            discovered_str = victim.get("discovered")
            if discovered_str:
                try:
                    discovered_dt = datetime.fromisoformat(discovered_str)
                    age_in_minutes = (now_utc - discovered_dt).total_seconds() / 60
                    if age_in_minutes > LOOKBACK_MINUTES:
                        continue
                except Exception:
                    pass
            
            posted_name = victim.get("victim", "").lower()
            posted_site = victim.get("website", "").lower()
            
            for entity in watchlist:
                if is_match(entity, posted_name, posted_site):
                    send_to_slack(victim, entity)
                    break
                    
        return f"Check completed successfully against {len(watchlist)} rows from Google Sheets.", 200
    except Exception as e:
        return f"Execution failed: {str(e)}", 500
