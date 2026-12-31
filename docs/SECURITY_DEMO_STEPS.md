# Demo Security Setup (Windows Firewall & Local HTTPS)

Run these commands on your Windows demo laptop when presenting on venue Wi-Fi:

## 1. Windows Firewall (run in elevated PowerShell)
Allow inbound traffic only on the HTTPS reverse-proxy port (`8443`), keeping FastAPI (`8000`) and PostgreSQL (`5432`) bound to `127.0.0.1` only:
```powershell
New-NetFirewallRule -DisplayName "MuleTrace HTTPS Proxy" -Direction Inbound -LocalPort 8443 -Protocol TCP -Action Allow
```

## 2. Local HTTPS Reverse Proxy (Caddy)
Install Caddy (`winget install CaddyServer.Caddy`) and create a `Caddyfile`:
```caddy
https://localhost:8443 {
    tls internal
    handle /api/* {
        reverse_proxy 127.0.0.1:8000
    }
    handle {
        reverse_proxy 127.0.0.1:5173
    }
}
```
Start Caddy:
```powershell
caddy run --config Caddyfile
```
