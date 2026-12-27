# Local n8n Community Edition setup

No paid cloud subscription or AI API is needed for Project 01. You only need a computer with internet access initially to install software and download the image. Never expose the local installation publicly.

## Option A: Docker Compose (recommended for portability)

Use Docker Desktop on Windows 11, with WSL 2 enabled. Install from [Docker](https://docs.docker.com/desktop/setup/install/windows-install/) and start Docker Desktop. On a Linux server use Docker Engine with the Compose plugin instead.

Download the repo as a ZIP from GitHub and extract it, or run the following in PowerShell if Git is installed:

```powershell
git clone https://github.com/geeameal/n8n-automation-portfolio.git
cd n8n-automation-portfolio
docker version
docker compose version
docker compose up -d
docker compose logs --tail=50 n8n
Start-Process "http://localhost:5678"
```

Run the Docker commands from the extracted repository folder if using ZIP. The Compose file pins n8n 3.7.6 (stable in the official Docker docs when authored); confirm the image pulls and workflow runs. The owner account is created on the first visit. Do not store the password in this repository. Import Project 01 workflow.json, run it, and confirm the expected results.

Stop the container when finished:

```powershell
docker compose stop
```

Resume:

```powershell
docker compose up -d
```

The named volume persists database/settings between starts. Do not run `docker compose down -v` unless deliberately deleting your n8n data. Back up the data volume securely before future upgrades or migrations.

Check the running version:

```powershell
docker compose exec n8n n8n --version
```

## Option B: Lightweight native Windows setup (n8n 2.x)

If Docker Desktop is too heavy, install Node.js 24 LTS from https://nodejs.org/en/download and reopen PowerShell. Official n8n npm docs require Node 20.19 through 24.x; n8n 3.x is Docker-distributed, so the npm method installs the last 2.x line.

```powershell
node --version
npm.cmd --version
npm.cmd install -g n8n
n8n.cmd --version
$env:N8N_HOST = "localhost"
$env:N8N_LISTEN_ADDRESS = "127.0.0.1"
$env:GENERIC_TIMEZONE = "Asia/Manila"
$env:TZ = "Asia/Manila"
$env:N8N_DIAGNOSTICS_ENABLED = "false"
n8n.cmd start
```

Open http://localhost:5678 in your browser. Keep PowerShell open while n8n runs; Ctrl+C stops the local service. Repeat the environment assignments and start command on later sessions. Default data lives in the user profile .n8n directory. Back it up securely. Do not commit it. Run only one of the two installation options at a time.

Reference: [n8n npm installation](https://docs.n8n.io/hosting/installation/npm/), [Docker installation](https://docs.n8n.io/hosting/installation/docker/), [Community edition](https://docs.n8n.io/hosting/community-edition-features/).

## Future Raspberry Pi 4 deployment

Use a 64-bit Raspberry Pi OS or another supported 64-bit Linux distribution. Verify ARM64 image availability and resource usage, then consider running the same Compose configuration. With 2 GB RAM, start with small scheduled, serial workflows; avoid running a large Ollama model or QGIS on the Pi simultaneously. Keep a persistent SSD or reliable backup, limit execution retention, and monitor memory. The laptop can remain the separate GIS/AI worker. This hardware has not yet been tested for this project.

For access beyond localhost or always-on services, set up authentication, TLS, firewall restrictions, backups and update management first. Do not publish port 5678 directly to the internet.
