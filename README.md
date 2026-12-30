# Spotter

A home-workout trainer you run yourself. It builds a plan from the kit you have, shows how to do each exercise, and tracks progress for everyone in the house.

One Docker container, one database file, no accounts and no cloud.

There are two ways to run it. Pick one.

| | On your laptop or desktop | On a home server |
|---|---|---|
| Good for | Trying it out, or using it at the computer | Using it from phones around the house, any time |
| Reachable when | The computer is on, awake and Docker is running | Always, as long as the server is on |
| Phone offline mode and reminders | Possible but fiddly, see the last section | Yes |

## Option A: on your laptop or desktop

1. Install **Docker Desktop** from docker.com and start it. Wait until it says it is running.
2. Get the code. On this repository's page press **Code → Download ZIP**, then unzip it somewhere you will keep it, such as your Documents folder.
3. Open a terminal in that folder. On Windows: open the folder, then right-click and choose "Open in Terminal". On a Mac: right-click the folder and choose "New Terminal at Folder".
4. Start Spotter:
   ```
   docker compose up -d spotter
   ```
   The first time downloads Spotter, which takes a minute or two.
5. Open `http://localhost:8085` in your browser. The first visit walks you through your profile and the kit you own.

Things to know:

- Spotter starts again by itself whenever Docker Desktop starts. In Docker Desktop's settings, turn on "Start Docker Desktop when you sign in" if you want it always there.
- To stop it: `docker compose down` in the same folder. Your data is kept.
- To use it from a phone on the same Wi-Fi, open `http://<your computer's IP address>:8085` on the phone. The computer has to be awake. Your firewall may ask whether to allow it.

## Option B: on a home server

You need a Linux machine with Docker and the compose plugin.

1. Get the code:
   ```
   git clone <this repository's address> spotter
   cd spotter
   ```
2. Start it:
   ```
   docker compose up -d spotter
   ```
3. Open `http://<your server's address>:8085` from any device on your network.

## Home, park or gym

Pressing Start asks where you are training. The same workout is built from what that place has:

- **Home** uses the kit you entered.
- **Park** needs "A park" ticked in your profile and what your park has ticked on the Kit page.
- **Gym** needs "A gym" ticked in your profile. Your first gym session asks what your gym has.

Each person sets their own places in their profile. With only one place, Start goes straight in.

Cardio is off by default. Each person can set it to Low, Regular or High in their profile.

## Updating

Open **Updates** in Spotter's menu. When a new version is out it says so, shows what changed, and has an **Update now** button. Spotter downloads the new version and restarts by itself, and your profiles and history are kept.

If the button is not there, or something went wrong, do it by hand in the Spotter folder:

```
docker compose pull
docker compose up -d
```

How it works: a small second container, the updater, starts alongside Spotter. It is the only part that can control Docker, it cannot be reached from outside your machine, and it only acts when the button is pressed. Spotter asks GitHub about twice a day whether a newer version exists and sends nothing about you. Add `SPOTTER_UPDATES=off` under `environment` in `docker-compose.yml` to stop that.

## Your data

Everything personal is in the `data` folder next to this file: the database, a daily backup of it, and any clips you add. Copy that folder to back it up or to move to another machine.

The time zone is set in `docker-compose.yml` (`TZ=Europe/London`). Change it if you live elsewhere.

## Optional: phone offline mode and reminders

Phones only allow offline use and notifications over HTTPS. A second container (Caddy) provides that using a free DuckDNS name. Nothing is opened to the internet.

1. Create a name at duckdns.org and point it at the address of the machine running Spotter on your home network.
2. Copy `.env.example` to `.env` and fill in the name and your DuckDNS token.
3. Run `docker compose up -d --build` (without the word `spotter`, so the HTTPS container is built and started too).
4. On the phone, open `https://<your name>.duckdns.org:8443` and add it to the Home Screen.

This suits a server, whose address stays the same. A laptop's address on the network can change, and each time it does the DuckDNS name has to be pointed at the new one. Reminders are only sent while Spotter is running.

## Building from the code

To run your own changes instead of the published copy, add this line to `.env` (create the file if you have none):

```
COMPOSE_FILE=docker-compose.yml:docker-compose.build.yml
```

On Windows use `;` in place of `:`. After that, `docker compose up -d --build` builds Spotter from this folder.
