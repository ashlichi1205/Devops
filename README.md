# UptimeWatch — Website Reliability Monitoring Platform

UptimeWatch checks websites on a schedule and shows their current availability, response time, HTTP status, and rolling 24-hour uptime. It is a small portfolio project designed for a quick end-to-end demo.

## What it demonstrates

- **Flask + Gunicorn** for the dashboard, monitor management, JSON API, and health endpoint
- **PostgreSQL** for monitor configuration and check history
- **A separate Python worker** that performs one lightweight HTTPS GET per due monitor
- **Docker + Docker Compose** for the web app, worker, and database, with persistent database storage and health checks
- **GitHub Actions** for source checks, image build, and SSH-based deployment to **AWS EC2**

## Run locally

Install Docker Engine and Docker Compose. From this folder:

```bash
cp .env.example .env
# Edit .env and set POSTGRES_PASSWORD to a long random value.
docker compose up -d --build
```

Open `http://localhost`. Add a website you own or are authorized to monitor. Checks start shortly after adding it. The API is at `http://localhost/api/monitors`; the app and database health endpoint is `http://localhost/health`.

Useful commands:

```bash
docker compose ps
docker compose logs -f app worker
docker compose down
```

`docker compose down` preserves the PostgreSQL data volume. To delete the database and its history too, use `docker compose down -v`.

## Deploy to AWS EC2

1. Launch Ubuntu 24.04 EC2. In the security group, allow inbound TCP 80 for your demo audience and TCP 22 from your own IP only.
2. From the project folder, copy and run the bootstrap script (replace the host with your instance IP):

   ```bash
   scp ec2-bootstrap.sh ubuntu@EC2_PUBLIC_IP:/tmp/uptimewatch-ec2-bootstrap.sh
   ssh ubuntu@EC2_PUBLIC_IP 'bash /tmp/uptimewatch-ec2-bootstrap.sh'
   ```

3. SSH to the instance and create `/opt/uptimewatch/.env` with a strong password:

   ```dotenv
   POSTGRES_PASSWORD=replace-with-a-long-random-password
   ```

   Restrict it: `sudo chmod 600 /opt/uptimewatch/.env`. The deployment workflow keeps this server-side file when it copies new app versions.
4. Push the project to a GitHub repository's `main` branch. Add these repository Actions secrets:
   - `EC2_HOST`: EC2 public IPv4 address or DNS name
   - `EC2_USER`: usually `ubuntu`
   - `EC2_SSH_KEY`: private SSH key matching the EC2 key pair; never commit it
5. Push to `main` and watch the Actions workflow. It compiles the Python files, builds the image, copies the app to EC2, then runs Compose there.
6. Open `http://<EC2_PUBLIC_IP>` and check `/health`.

For a real public service, add a domain, HTTPS, authentication, alerting, backups, and a managed database. This demo has no login and its dashboard is public. Do not put private, internal, or third-party URLs into it.

## Monitor behavior and safeguards

- HTTPS only, standard port 443 only; hostnames must resolve to public IP addresses.
- Redirects are not followed. Each check sends one GET request and reads no response body.
- Frequency choices are 1, 5, 10, or 30 minutes, with a maximum of 20 monitors.
- A 2xx or 3xx response is shown as Up; request failures and other status codes show Down.
- Check history older than 30 days is removed by the worker.

Use this only for services you own or have permission to monitor. It is a learning demo, not an SLA measurement system. DNS and network behavior can change between validation and connection; production deployments should enforce outbound network policy as well.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Dashboard with state, latency, and rolling 24-hour uptime |
| POST | `/monitors` | Add a website monitor |
| POST | `/monitors/<id>/toggle` | Pause or resume checks |
| POST | `/monitors/<id>/delete` | Remove monitor and history |
| GET | `/api/monitors` | JSON monitor status |
| GET | `/health` | Application-to-database health check |

## Two-hour implementation and demo plan

- **0–20 min:** inspect the code, run Compose, add a website you own, and view the first check.
- **20–45 min:** create a GitHub repository and push to `main`.
- **45–75 min:** start/configure EC2 and install Docker with the bootstrap script.
- **75–95 min:** set the EC2 `.env` and GitHub Actions secrets, then watch deployment.
- **95–110 min:** demonstrate current status, latency, API, health endpoint, and worker logs.
- **110–120 min:** capture screenshots and record real check/deployment timings for your explanation.

AWS account access, permissions, or setup delays may exceed this time. The local Compose version demonstrates the same architecture without AWS.

## Architecture

```text
Website owner
    │ adds HTTPS URL
    ▼
UptimeWatch dashboard ── PostgreSQL (monitors + check history)
    │                           ▲
    │ status/API                 │ writes check result
    ▼                           │
Browser / API              Monitor worker ── one HTTPS GET per due check
                                │
Git push → GitHub Actions → SSH / rsync → EC2 Docker Compose
```

## Project improvement story

This project replaces repeated manual website spot-checking with scheduled, recorded checks and a dashboard. The worker and web app run as separate containers, while Compose keeps the database persistent across app rebuilds. During your demo, measure how long a deployment takes and compare the time spent checking manually with the automated process. Avoid claiming percentage improvements until you have collected those measurements.

## Resume bullets

- Built **UptimeWatch**, a website reliability monitoring platform using Flask, PostgreSQL, Docker Compose, and AWS EC2 to track HTTPS availability, HTTP status, response time, and rolling uptime.
- Automated container build and EC2 deployment with GitHub Actions, replacing the manual copy-and-restart release process with a repeatable push-to-deploy workflow.
- Separated scheduled checks from the web application and added health checks, persistent database storage, public-host validation, and configurable polling intervals.

Add a measured deployment time or monitoring result only after capturing it from your own run.

## One-minute presentation script

“I built UptimeWatch to replace repeated manual website checks with scheduled monitoring. The Flask dashboard shows availability, status code, response time, and rolling uptime. A separate worker sends a single lightweight HTTPS request at the chosen interval and records the result in PostgreSQL. Docker Compose runs the app, worker, and database with persistent storage. GitHub Actions builds the project and deploys it to EC2 when I push to main. I’ll show a monitor I’m authorized to check, its latest result, the API and health endpoint, and the deployment run.”
