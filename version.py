"""Single source of truth for Ash Upwork Job Hunter application metadata and release info."""

APP_NAME = "Ash Upwork Job Hunter"
APP_SUBTITLE = "BY JAMIL MOLLICK"
APP_TAGLINE = "Smart Upwork Job Scanner & Proposal Engine"
APP_VERSION = "1.10.0"
APP_PUBLISHER = "Jamil Mollick"
APP_COPYRIGHT = "© 2026 Ash Upwork Job Hunter by Jamil Mollick."
APP_EXE_NAME = "AshUpworkJobHunter.exe"
APP_ID_GUID = "{B4E7F2A9-3C18-4D65-9E41-7A2F8B6C0D19}"
INNO_APP_ID = f"{APP_ID_GUID}_is1"

# Shared Multi-User Cloud Sync Hub (Cloudflare Workers + D1)
CLOUD_SYNC_URL = "https://jobs.diginovatech.com"

# GitHub repository & AppUpdateHelper manifest URL
GITHUB_REPO = "jamesmollik360-arch/ash-upwork-job-hunter"
INSTALLER_ASSET_PATTERN = "AshUpworkJobHunter_Setup_*.exe"
APP_UPDATE_HELPER_MANIFEST_URL = (
    "https://raw.githubusercontent.com/jamesmollik360-arch/app-updates/main/manifest.json"
)
