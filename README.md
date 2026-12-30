# Spotter

A home-workout trainer you run on your own server. It builds a plan from the kit you have, shows how to do each exercise, tracks progress for everyone in the house, and works on a phone with the server switched off.

One Docker container, one SQLite file, no accounts and no cloud.

## Start it

You need Docker with the compose plugin.

```
git clone <this repository's address> spotter
cd spotter
docker compose up -d --build spotter
```

Open `http://<your server's address>:8085`. The first visit walks you through setting up a profile and the kit you own.

## Phones: offline use and reminders

Phones only allow offline use and notifications over HTTPS. The second container (Caddy) provides that with a free DuckDNS name, without opening anything to the internet.

1. Create a name at duckdns.org and point it at your server's address on your home network.
2. Copy `.env.example` to `.env` and fill in the name and your DuckDNS token.
3. Run `docker compose up -d --build`.
4. Open `https://<your name>.duckdns.org:8443` on the phone and add it to the Home Screen.

## Update

```
git pull
docker compose up -d --build
```

## Your data

Everything personal is in the `data` folder next to this file: the database, daily backups, and any clips you add. Copy that folder to back it up. It is never part of this repository, and neither is `.env`.

The time zone is set in `docker-compose.yml` (`TZ=Europe/London`). Change it if you live elsewhere.
