# Aegis 🛡️

> A research prototype for submitting reports through a Cloudflare Worker to a FastAPI server. Use synthetic reports for local testing. The server receives plaintext before encryption, and submission content can identify its author.

---

## Architecture

```
Submitter (ideally via Tor Browser)
        │
        ▼
┌─────────────────────────────────────┐
│           Cloudflare Edge           │
│  ┌──────────────────────────────┐   │
│  │ WAF + DDoS (Project Galileo) │   │
│  └──────────────────────────────┘   │
│  ┌──────────────────────────────┐   │
│  │ Worker — filters request     │   │
│  │ headers, hashed rate limit   │   │
│  └──────────────────────────────┘   │
└─────────────────────────────────────┘
        │
        ▼  Cloudflare Tunnel (outbound-only, no open inbound ports)
┌─────────────────────────────────────┐
│           Origin Server             │
│  FastAPI — encrypts with journalist │
│  public key. Stores ciphertext only │
└─────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────┐
│  Database (SQLite dev / Postgres)   │
│  Ciphertext and metadata            │
└─────────────────────────────────────┘

Admin Panel → Cloudflare Access (ZTNA + FIDO2 MFA + mTLS)
Decryption  → Offline only, journalist's air-gapped machine
```

---

## Stack

| Layer | Technology |
|---|---|
| Backend API | FastAPI (Python 3.11) |
| Edge Proxy | Cloudflare Tunnel (`cloudflared`) |
| PII Stripping | Cloudflare Worker (JS) |
| DDoS / WAF | Project Galileo |
| Admin Auth | Cloudflare Access (ZTNA) |
| Encryption | RSA-4096 + AES-256-GCM hybrid |
| Storage | SQLite (dev) / PostgreSQL (prod) |
| Container | Docker + Docker Compose |

---

## Quickstart

### 1. Clone and configure

```bash
git clone https://github.com/n-a-n-d-a-n/aegis.git
cd aegis
cp .env.example .env
# Fill in your values
```

### 2. Generate journalist keypair

```bash
# Ideally run on an air-gapped machine
python scripts/keygen.py

# Produces:
#   journalist_public.pem  → copy to backend/keys/
#   journalist_private.pem → NEVER on server — store offline on encrypted USB
```

### 3. Run with Docker

```bash
docker-compose up -d
```

### 4. Deploy Cloudflare Tunnel

```bash
bash scripts/setup.sh
```

Full walkthrough → [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)

---

## Security Properties

| Property | Implementation |
|---|---|
| Request headers | The Worker forwards selected headers. It reads an IP address for rate limiting. Hosting providers may retain their own logs. |
| Encryption at rest | The API encrypts messages and attachments before storage. Plaintext is available to the API during processing. |
| Stored metadata | Records include an ID, timestamp and optional file extension. Embedded document metadata can remain in attachments. |
| Access controls | A tunnel and Cloudflare Access require separate configuration. The API does not enforce administrator authentication itself. |

For a local check, run `python -m pytest tests/ -q` from `backend/` after installing its requirements. The tests use temporary keys and a separate SQLite database. They cover encryption round trips and API behaviour. They do not verify anonymity.

---

## Decrypting Submissions (Journalist Side)

```bash
# Always run offline, on journalist's local machine
python scripts/decrypt.py \
  --key journalist_private.pem \
  --id <submission_id>
```

---

## Docs

- [Deployment Guide](docs/DEPLOYMENT.md)
- [Threat Model](docs/THREAT_MODEL.md)
- [OpSec Guide](docs/OPSEC.md)

---

## Project Galileo

This platform is designed to be eligible for
[Cloudflare Project Galileo](https://www.cloudflare.com/galileo/) —
free enterprise WAF and DDoS protection for journalism and civil society orgs.
Apply before going live.

---

## Disclaimer

Educational/research project demonstrating privacy-preserving infrastructure
patterns. Real-world deployment requires additional operational security measures
beyond what code alone provides. Read [docs/OPSEC.md](docs/OPSEC.md) carefully.

---

## License

MIT
