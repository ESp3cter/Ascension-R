# Run a community node

Ascension-R's multiplayer has no server of its own: with Multiplayer on Auto the players' PCs find each other. Some
cannot, because their provider or their router lets nothing in from outside (mobile data and many fibre providers put
their customers behind a shared address). Two such players only meet through somebody whose machine can be reached.

A community node is that somebody: a small program without the game, on a machine that is reachable and stays on. It
introduces players to each other, and carries the match for the pairs that cannot reach each other themselves. Players
need to do nothing: Auto finds it by itself. Anyone can run one, and more than one is better.

## What it takes

- A machine that others on the internet reach at one UDP port, 36102: a rented server (the smallest will do), or a PC
  at home whose router has a public address and forwards the port. **A connection behind a provider's shared address
  (CGNAT) cannot be one**, whatever the router is set to; the node says so itself, see below.
- A place near the players it is for. What it carries goes to the node and back out, so two players 250 ms from it are
  half a second from each other, and each sees the other's moves that much late. Up to 0.7.3 the game put such a player
  out (over 400 ms); since then up to 1000 ms are let through, and of several nodes the quickest is
  taken, unless a player chose another in the launcher.
- Python 3.9 or newer, or a folder with Ascension-R in it. Nothing else is installed.
- Little else. Measured in a match of two: 6.3 KB/s in and as much out for each pair it carries, about 23 MB an hour
  each way, and it used 27 MB of memory. All 64 pairs at once would be about 3.3 Mbit/s each way, and 3% of one core
  of a desktop PC. Larger matches were not measured. Players who reach each other cost it next to nothing.

## Start it

**In the launcher** (from 0.7.4 on): Multiplayer on Auto, then "Make this PC a community node". It runs while the launcher
or the game is open, on UDP port **36104**, for 24 pairs of players at most. The tab says whether the internet reaches it;
until a check has shown that, no player is sent to it. For a node that stays on, use one of the two below.

**Linux**, with `Ascension-R-node.pyz` (one file, with the releases from 0.7.4 on; from the repository,
`python3 scripts/community_node.py` writes it to `dist/node`):

    python3 Ascension-R-node.pyz

**Windows**, in a folder with Ascension-R (from 0.7.4 on): double-click `community-node.bat`. With a Python of your own,
`Ascension-R-node.pyz` works as well. If the Windows firewall asks, allow it.

Give it a name with `--name "Anna (Oslo)"` (24 letters at most): players see it in the launcher's list of nodes, with how
far it is from them and how many players are on it, never its address. The place helps them; what else you put there is
public.

Then open **UDP** port 36102 (not TCP): in the machine's firewall (`sudo ufw allow 36102/udp`), in the firewall your
server's provider has in its control panel, and, at home, forward it on the router to this machine. The node asks the
router for that itself where the router takes such questions (UPnP; `--no-upnp` leaves it).

## Is it reached?

It checks by itself, some seconds after it starts, and again later. One of these lines comes:

| The log says | What it means |
|---|---|
| `the port is open: a server this node never wrote to got through` | It works. |
| `the port is open: a player's node came in by itself` | It works. |
| `NOT PROVEN that the port is open` | Nothing came in from outside. Most likely the port is closed: look at the firewalls and the router. It is asked again every half hour, or start the node again. |
| `from outside it is port ..., not 36102` | It is reached now, but by a port the router picked. Forward 36102 to be sure of it. |

For the check it asks a few public STUN servers to answer from an address it never wrote to. They see this machine's
address, as every server does.

## Keep it running (Linux)

Put the file in `/opt/ascension-r-node`, and this in `/etc/systemd/system/ascension-r-node.service`:

    [Unit]
    Description=Ascension-R community node
    Wants=network-online.target
    After=network-online.target

    [Service]
    ExecStart=/usr/bin/python3 /opt/ascension-r-node/Ascension-R-node.pyz --no-upnp --name "Anna (Oslo)"
    Restart=on-failure
    RestartSec=30
    DynamicUser=yes
    ProtectHome=yes
    NoNewPrivileges=yes

    [Install]
    WantedBy=multi-user.target

Then `sudo systemctl enable --now ascension-r-node`, and `journalctl -u ascension-r-node -f` shows its log. To update it,
put the new file there and `sudo systemctl restart ascension-r-node`: players it carries lose their match, so look at the
log first.

## Limits

So that nobody takes it all, or uses it against others: 400 players' nodes at a time and 24 from one address, games
carried for 64 pairs (`--pairs`; a match of four has 6 pairs at most, one of eight 28), 64 KB/s for a pair, and 8 KB/s
of its own messages to one address. It carries between Ascension-R players' nodes it knows and to nowhere else: it is
no open proxy. Once an hour it logs how many players it had and how much it carried. `--help` lists every option.

## What you see, and what others see

- The node necessarily learns the IP address and the player name of everyone who uses it, as players' nodes do of each
  other. Its log leaves the addresses out (`--show-addresses` puts them in, to look into a problem). It keeps nothing
  else, and sends nothing to us.
- Your machine's address is on the BitTorrent DHT, under the multiplayer's key, and any player's PC can see it. If that
  is your home address, think about it first.
- The game's data goes through it unencrypted, as it goes between players, and so does the players' chat between those it
  carries for. The node keeps and logs none of it.
- The website's count of players leaves community nodes out.

Players can also name a node in the launcher, Multiplayer, Community nodes: `address:36102`. Auto finds it without that.
