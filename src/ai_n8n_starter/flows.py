"""Starter workflow blueprints for n8n level 1."""

from __future__ import annotations

FLOWS = {
    "outreach-webhook": {
        "name": "outreach-webhook",
        "goal": "Receive a lead, score it, and send a tailored follow-up email draft.",
        "trigger": "Webhook",
        "nodes": ("Webhook", "Set", "IF", "OpenAI or Ollama HTTP", "Email"),
        "credentials": ("smtp", "llm-http"),
    },
    "sheet-to-summary": {
        "name": "sheet-to-summary",
        "goal": "Pull rows from a sheet and generate a daily status summary.",
        "trigger": "Cron",
        "nodes": ("Cron", "Google Sheets", "Code", "OpenAI or Ollama HTTP", "Slack"),
        "credentials": ("google-sheets", "slack", "llm-http"),
    },
    "whatsapp-intake": {
        "name": "whatsapp-intake",
        "goal": "Accept a customer message, classify the request, and route it to the right owner.",
        "trigger": "Webhook or WhatsApp",
        "nodes": ("Webhook", "Set", "OpenAI or Ollama HTTP", "Switch", "Notion or Email"),
        "credentials": ("whatsapp", "llm-http", "notion-or-smtp"),
    },
}

SETUP_STEPS = (
    "Install Docker Desktop or run n8n with Node.js locally.",
    "Start n8n with a persistent volume so workflows survive restarts.",
    "Use a local `.env` file for basic auth, webhook URL, and API keys if needed.",
    "Test each node with mock data before connecting real accounts.",
)

CHECKLIST = (
    "Define the trigger and expected payload before adding AI nodes.",
    "Keep one node responsible for one transformation.",
    "Log the raw input and final output for debugging.",
    "Add error paths for failed HTTP calls and missing fields.",
    "Use local or free providers first, then swap credentials later.",
)
