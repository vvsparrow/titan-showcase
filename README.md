# 🤖 Project TITAN: IPsvn Billing Bot (v2.5 Production)

Autonomous Telegram billing system with **PayKeeper SBP** integration, 54-FZ compliance, and Multi-Admin targeted management.

## 🚀 Key Features (v2.5)

*   **PayKeeper SBP & QR:** Direct integration with PayKeeper API. Generates dynamic SBP links and QR codes for instant fee-free payments.
*   **Legal Compliance (54-FZ):** Mandatory one-time Email collection for automated fiscal receipt delivery.
*   **Autonomous Billing Engine:**
    *   **19th (10:00 AM):** Automatic balance deduction and status notification.
    *   **20th-25th (10:00 AM):** Daily polite reminders to debtors with **active payment buttons**.
    *   **26th (10:00 AM):** Service suspension and automated late fee (penalty) application.
*   **Individual Admin CRM:**
    *   Owner and Partner see only their respective clients in statistics.
    *   **Targeted Reporting:** Separate automated delivery reports for each administrator.
    *   Direct messaging to clients by internal ID.
*   **Smart Timezone Sync:** Native support for **Asia/Novosibirsk (UTC+7)** timezone within Docker containers.
*   **Robust Security:** Closed DB ports, Traefik Reverse Proxy, and "First-to-Approve" ownership protection.

## 📢 Changelog (v2.5 Hotfix)

*   **CRITICAL:** Fixed payment button callback in automated reminders (`pay_debt` handler linked).
*   **Payment Gateway:** Full migration to PayKeeper (SBP/QR flow).
*   **Infrastructure:** Updated web-admin container to v2.1.

## 🛠 Tech Stack

*   **Core:** Python 3.11, Aiogram 3.x (Asynchronous)
*   **Automation:** APScheduler (Cron-based tasks)
*   **Database:** PostgreSQL 15 (Alpine) + asyncpg (Connection Pooling)
*   **Bank API:** PayKeeper (JSON API)
*   **Infrastructure:** Docker & Docker Compose (Traefik Proxy)

## ⚙ Development Workflow (The Samurai Code)

To maintain 99.9% uptime, follow the ritual:

1.  **Work in `dev` branch:** `git status` -> `git add .` -> `git commit -m "feat: description"` -> `git push origin dev`
2.  **Code Review (GitHub):** Open Pull Request -> Check **Diff** -> **Merge**.
3.  **Deploy on Server:**
    ```bash
    cd /opt/billing-bot
    git pull origin main
    docker compose up -d --build
    ```
