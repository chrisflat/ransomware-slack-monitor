# ransomware-slack-monitor
Monitor for Using Ransomware.live API and Google Sheets to Track Clients and Customers to check for supply chain attacks



# MSP Ransomware & Supply-Chain Threat Monitor

An automated, serverless threat-intelligence pipeline designed for Managed Service Providers (MSPs). It polls the **Ransomware.live PRO API** every hour, cross-references newly discovered ransomware victims against a centralized **Google Sheets** watchlist of direct clients and third-party vendors, and routes severity-tiered alerts to **Slack**.



## Architecture & Workflow

Google Cloud Scheduler (Hourly Cron: 0 * * * *)
│  (Authenticated OIDC Token)
▼
Google Cloud Run Function (Python 3.12+)
├──► Google Sheets API (Fetches live Client & Vendor rows)
├──► Ransomware.live PRO API (/victims/recent)
│      └── Filters entries discovered in the last 65 minutes
│      └── Matches exact domains & word-boundary company names
▼
Slack Incoming Webhook
├──► 🔴 P1 Incident Alert (Direct Client breach)
└──► 🟠 Supply-Chain Advisory (Vendor/Supplier breach + mapped Parent Clients)


## Key Features

* **Zero-Code Watchlist Management:** Account managers and vCISOs add, edit, or remove monitored clients and suppliers directly in Google Sheets—no code changes or redeployments required.
* **Relationship-Tiered Alerting:**
  * **Direct Clients (`#FF0000` Red):** Triggers an immediate P1 Incident Response alert with containment checklists.
  * **Vendors / Suppliers (`#FFA500` Amber):** Triggers a Supply-Chain Advisory that explicitly lists which **Parent Clients** rely on that vendor, prompting SSO/API audits and BEC phishing warnings.
* **Duplicate Alert Suppression:** Evaluates the `discovered` UTC timestamp from Ransomware.live against a 65-minute lookback window (`LOOKBACK_MINUTES = 65`) so hourly runs never re-alert on older postings.
* **False-Positive Prevention:** Normalizes URLs (stripping `http(s)://`, `www.`, and paths) for exact domain/subdomain matching and uses regex word boundaries (`\b`) so short acronyms (e.g., `FMA`, `CPC`) do not trigger on unrelated company names.
* **Infostealer Credential Intelligence:** Extracts employee, user, and third-party infostealer log counts from the Ransomware.live PRO payload to highlight immediate password-reset exposure.

---

## Prerequisites

1. **Ransomware.live PRO API Key** (from [my.ransomware.live](https://my.ransomware.live))
2. **Slack Incoming Webhook URL** pointing to your SOC or security alerts channel
3. **Google Cloud Platform (GCP) Project** with billing enabled (runs comfortably within the GCP Always Free tier)

---

## Setup Guide

### 1. Prepare the Google Sheet
1. Create a new Google Sheet and name the first tab `Sheet1`.
2. Add the following exact headers in **Row 1**:

| Column A | Column B | Column C | Column D | Column E |
| :--- | :--- | :--- | :--- | :--- |
| **Entity Name** | **Domain** | **Type** | **Parent Client** | **Context / Notes** |
| Acme Corp | acmecorp.com | Direct Client | | P1 IR playbook immediately. |
| Global Freight | globalfreight.com | Vendor / Supplier | Acme Corp, Beta LLC | Check EDI & warn AP team of BEC. |

3. Copy the **Spreadsheet ID** from the URL (`https://docs.google.com/spreadsheets/d/<SPREADSHEET_ID>/edit`).
4. Click **Share** in the top-right corner and grant **Viewer** access to your GCP default compute service account (`<PROJECT_NUMBER>-compute@developer.gserviceaccount.com`).

### 2. Enable Required GCP APIs
In the Google Cloud Console, enable:
* **Cloud Run Admin API**
* **Cloud Build API**
* **Cloud Scheduler API**
* **Google Sheets API**

### 3. Deploy the Cloud Run Function
1. Navigate to **Cloud Run** → **Create Service** (or **Write a function**).
2. Configure the service settings:
   * **Runtime:** Python 3.12+
   * **Function Entry Point:** `check_ransomware`
   * **Authentication:** Select **Require authentication** (blocks unauthorized internet traffic).
   * **Scaling:** Minimum instances `0`, Maximum instances `1`.
3. Under **Containers, Networking, Security → Variables & Secrets**, add three environment variables:
   * `SLACK_WEBHOOK_URL`: Your Slack Incoming Webhook URL
   * `RANSOMWARE_LIVE_API_KEY`: Your Ransomware.live PRO API key
   * `GOOGLE_SHEET_ID`: Your Google Sheet ID
4. Upload `main.py` and `requirements.txt` from this repository and click **Deploy**.
5. Copy the generated **Service URL** (e.g., `https://ransomware-slack-monitor-xxxxx.run.app`).

### 4. Configure Cloud Scheduler (Hourly Automation)
1. Navigate to **Cloud Scheduler** → **Create Job**.
2. **Schedule:**
   * **Frequency:** `0 * * * *` (runs at the top of every hour)
   * **Timezone:** Select your local timezone
3. **Execution Target:**
   * **Target type:** `HTTP`
   * **URL:** Paste your Cloud Run Service URL
   * **HTTP method:** `POST`
   * **Auth header:** Select **Add OIDC token**
   * **Service account:** Select `<PROJECT_NUMBER>-compute@developer.gserviceaccount.com` *(ensure this account holds the `Cloud Run Invoker` IAM role)*
   * **Audience:** Paste your Cloud Run Service URL
4. Click **Create**, then select **Force Run** from the job's action menu to verify a `200` execution status.

---

## Repository Structure

```text
├── main.py              # Cloud Function entrypoint, Sheets loader, matcher & Slack formatter
├── requirements.txt     # Python dependencies (functions-framework, requests, google-api-python-client)
└── README.md            # Setup and architecture documentation



```markdown
# MSP Ransomware & Supply-Chain Threat Monitor

An automated, serverless threat-intelligence pipeline designed for Managed Service Providers (MSPs). It polls the **Ransomware.live PRO API** every hour, cross-references newly discovered ransomware victims against a centralized **Google Sheets** watchlist of direct clients and third-party vendors, and routes severity-tiered alerts to **Slack**.

---

## Architecture & Workflow


```

Google Cloud Scheduler (Hourly Cron: 0 * * * *)
│  (Authenticated OIDC Token)
▼
Google Cloud Run Function (Python 3.12+)
├──► Google Sheets API (Fetches live Client & Vendor rows)
├──► Ransomware.live PRO API (/victims/recent)
│      └── Filters entries discovered in the last 65 minutes
│      └── Matches exact domains & word-boundary company names
▼
Slack Incoming Webhook
├──► 🔴 P1 Incident Alert (Direct Client breach)
└──► 🟠 Supply-Chain Advisory (Vendor/Supplier breach + mapped Parent Clients)

```

---

## Key Features

* **Zero-Code Watchlist Management:** Account managers and vCISOs add, edit, or remove monitored clients and suppliers directly in Google Sheets—no code changes or redeployments required.
* **Relationship-Tiered Alerting:**
  * **Direct Clients (`#FF0000` Red):** Triggers an immediate P1 Incident Response alert with containment checklists.
  * **Vendors / Suppliers (`#FFA500` Amber):** Triggers a Supply-Chain Advisory that explicitly lists which **Parent Clients** rely on that vendor, prompting SSO/API audits and BEC phishing warnings.
* **Duplicate Alert Suppression:** Evaluates the `discovered` UTC timestamp from Ransomware.live against a 65-minute lookback window (`LOOKBACK_MINUTES = 65`) so hourly runs never re-alert on older postings.
* **False-Positive Prevention:** Normalizes URLs (stripping `http(s)://`, `www.`, and paths) for exact domain/subdomain matching and uses regex word boundaries (`\b`) so short acronyms (e.g., `FMA`, `CPC`) do not trigger on unrelated company names.
* **Infostealer Credential Intelligence:** Extracts employee, user, and third-party infostealer log counts from the Ransomware.live PRO payload to highlight immediate password-reset exposure.

---

## Prerequisites

1. **Ransomware.live PRO API Key** (from [my.ransomware.live](https://my.ransomware.live))
2. **Slack Incoming Webhook URL** pointing to your SOC or security alerts channel
3. **Google Cloud Platform (GCP) Project** with billing enabled (runs comfortably within the GCP Always Free tier)

---

## Setup Guide

### 1. Prepare the Google Sheet
1. Create a new Google Sheet and name the first tab `Sheet1`.
2. Add the following exact headers in **Row 1**:

| Column A | Column B | Column C | Column D | Column E |
| :--- | :--- | :--- | :--- | :--- |
| **Entity Name** | **Domain** | **Type** | **Parent Client** | **Context / Notes** |
| Acme Corp | acmecorp.com | Direct Client | | P1 IR playbook immediately. |
| Global Freight | globalfreight.com | Vendor / Supplier | Acme Corp, Beta LLC | Check EDI & warn AP team of BEC. |

3. Copy the **Spreadsheet ID** from the URL (`https://docs.google.com/spreadsheets/d/<SPREADSHEET_ID>/edit`).
4. Click **Share** in the top-right corner and grant **Viewer** access to your GCP default compute service account (`<PROJECT_NUMBER>-compute@developer.gserviceaccount.com`).

### 2. Enable Required GCP APIs
In the Google Cloud Console, enable:
* **Cloud Run Admin API**
* **Cloud Build API**
* **Cloud Scheduler API**
* **Google Sheets API**

### 3. Deploy the Cloud Run Function
1. Navigate to **Cloud Run** → **Create Service** (or **Write a function**).
2. Configure the service settings:
   * **Runtime:** Python 3.12+
   * **Function Entry Point:** `check_ransomware`
   * **Authentication:** Select **Require authentication** (blocks unauthorized internet traffic).
   * **Scaling:** Minimum instances `0`, Maximum instances `1`.
3. Under **Containers, Networking, Security → Variables & Secrets**, add three environment variables:
   * `SLACK_WEBHOOK_URL`: Your Slack Incoming Webhook URL
   * `RANSOMWARE_LIVE_API_KEY`: Your Ransomware.live PRO API key
   * `GOOGLE_SHEET_ID`: Your Google Sheet ID
4. Upload `main.py` and `requirements.txt` from this repository and click **Deploy**.
5. Copy the generated **Service URL** (e.g., `https://ransomware-slack-monitor-xxxxx.run.app`).

### 4. Configure Cloud Scheduler (Hourly Automation)
1. Navigate to **Cloud Scheduler** → **Create Job**.
2. **Schedule:**
   * **Frequency:** `0 * * * *` (runs at the top of every hour)
   * **Timezone:** Select your local timezone
3. **Execution Target:**
   * **Target type:** `HTTP`
   * **URL:** Paste your Cloud Run Service URL
   * **HTTP method:** `POST`
   * **Auth header:** Select **Add OIDC token**
   * **Service account:** Select `<PROJECT_NUMBER>-compute@developer.gserviceaccount.com` *(ensure this account holds the `Cloud Run Invoker` IAM role)*
   * **Audience:** Paste your Cloud Run Service URL
4. Click **Create**, then select **Force Run** from the job's action menu to verify a `200` execution status.

---

## Repository Structure

```text
├── main.py              # Cloud Function entrypoint, Sheets loader, matcher & Slack formatter
├── requirements.txt     # Python dependencies (functions-framework, requests, google-api-python-client)
└── README.md            # Setup and architecture documentation

```

---

## Security Best Practices

* **Never commit credentials** (`SLACK_WEBHOOK_URL`, `RANSOMWARE_LIVE_API_KEY`, or `GOOGLE_SHEET_ID`) into `main.py`. Always inject them via Cloud Run environment variables or Google Secret Manager.
* Keep **Require authentication** enabled on your Cloud Run endpoint so only your authenticated Cloud Scheduler service account can invoke the function.

```

```

```

```
