# HexStrike AI in VIGIL

HexStrike AI (`0x4m4/hexstrike-ai`, MIT) is an MCP server: it hands a set of
pentest tools to an AI client so a model can pick a tool, run it and read the
result. It is packaged in Kali as `hexstrike-ai` and it ships two commands:

| Command | What it is |
| --- | --- |
| `hexstrike_server` | A local Flask API on `127.0.0.1:8888` that runs the tools |
| `hexstrike_mcp` | The MCP client a model connects to; it talks to that local API |

## Only hosts you are allowed to test

This is the rule, and it is the whole rule: **use it against hosts you are
permitted to test** — your own sites and machines, or a bug-bounty program whose
scope you are inside. Nothing else. A model driving the tools does not change
what is allowed; it only makes it faster to do something you were already
entitled to do. Being in scope on a program means staying inside its written
scope: its domains, its rate limits, its excluded targets.

## It stays on this machine

The server binds `127.0.0.1` by default:

```python
API_HOST = os.environ.get('HEXSTRIKE_HOST', '127.0.0.1')
API_PORT = int(os.environ.get('HEXSTRIKE_PORT', 8888))
```

The launcher at `/usr/local/bin/hexstrike_server` sets `HEXSTRIKE_HOST=127.0.0.1`
itself and does not pass your environment's value through, so exporting it
changes nothing. Setting it to `0.0.0.0` would put a tool runner on your network
for anyone to reach, which is the opposite of what this distro is for, and the
launcher is there so that it cannot happen by accident.

The check in `vigil-hexstrike-check` is what proves it: it starts the server,
reads the listening sockets, fails if anything is listening on a non-loopback
address, asks `GET /health`, and stops the server again.

Nothing starts it at boot. The package ships no systemd unit and no autostart
entry, and VIGIL adds none: it runs when you start it.

## Running it

```bash
# 1. the API server, in one terminal (it stays in the foreground)
hexstrike_server

# 2. the MCP client, in another, is what a model connects to
hexstrike_mcp --server http://127.0.0.1:8888
```

`hexstrike_mcp` speaks MCP on stdin/stdout, so your MCP client starts it rather
than you typing into it. A typical client entry looks like this:

```json
{
  "mcpServers": {
    "hexstrike": {
      "command": "hexstrike_mcp",
      "args": ["--server", "http://127.0.0.1:8888"]
    }
  }
}
```

Point your client's config file at that and the model sees HexStrike's tools. The
model still needs a key of its own for whatever client you use; VIGIL does not
carry one and does not talk to any model service by itself.

## Where it comes from, and why that is safe

Kali's repository is in the image, and it is pinned to 100:

```
Package: *
Pin: origin http.kali.org
Pin-Priority: 100
```

A pin of 100 means apt takes a package from Kali only when no other source on the
machine has that name. Debian's sources sit at 500, so Debian wins every
comparison it takes part in: nothing from kali-rolling can upgrade, or be offered
as an upgrade for, a package Debian provides.

Nothing in this image comes from Kali. `/usr/lib/vigil/vigil/data/tools-from-kali.json`
records what did, with versions and the reason the pin allowed it; it is an empty
list, and HexStrike is not in it. If a future `apt upgrade` ever proposes a Kali
version of a Debian package, the pin has been removed or overridden - put it back.

## What is installed, and how

HexStrike is **not** an installed package. It lives in `/opt/hexstrike`:

```
/opt/hexstrike/usr/share/hexstrike-ai/   the upstream source, unpacked from the
                                         Kali package (hash-pinned in the build)
/opt/hexstrike/venv/                     a virtual environment on Debian's python3
/opt/hexstrike/versions.txt              every Python package in that venv, with
                                         the exact version this image was built with
/usr/local/bin/hexstrike_server          launcher: the venv's interpreter, 127.0.0.1
/usr/local/bin/hexstrike_mcp             launcher: the venv's interpreter
```

**Why a venv and not a package.** Kali's `hexstrike-ai` depends on `mitmproxy`,
and Kali's `mitmproxy` depends on `python3-supported-min >= 3.14` — Kali's Python
3.14. Installing it by name makes apt want to replace Debian 13's Python, which
is the interpreter the rest of the image is built against. The pin refused it,
correctly:

```
mitmproxy : Depends: python3-supported-min (>= 3.14) or python3-backports.zstd
1. python3:amd64=3.14.8-1 is not selected for install
2. python3:amd64=3.14.8-1 is selected as an upgrade because hexstrike-ai
   Depends mitmproxy, which Depends python3-supported-min (>= 3.14)
```

So the base stays Debian's Python. HexStrike gets its dependencies from PyPI
inside its own venv, where they cannot touch a single system file. The price is
honest and small: it does not update with `apt upgrade`, and it has to be rebuilt
when upstream moves.

**Updating it.** Reinstall the venv's Python packages, then restart the server:

```bash
sudo /opt/hexstrike/venv/bin/pip install --upgrade flask psutil requests \
     aiohttp beautifulsoup4 selenium mitmproxy mcp
sudo /opt/hexstrike/venv/bin/pip freeze > /opt/hexstrike/versions.txt
vigil-hexstrike-check        # it must still pass before you trust it
```

To move the source itself, replace `/opt/hexstrike/usr/share/hexstrike-ai` with a
newer upstream tree (or unpack a newer Kali package with `dpkg-deb -x`), then run
the check again.

**Removing it cleanly.**

```bash
sudo rm -rf /opt/hexstrike
sudo rm -f /usr/local/bin/hexstrike_server /usr/local/bin/hexstrike_mcp
```

Nothing else refers to it: no systemd unit, no apt package, no system
site-package, nothing at boot. After that the catalogue entry reads NOT INSTALLED
on its own, because the launchers are gone.

**What it can actually do.** HexStrike is a bridge: what it can do is what is
underneath it. `vigil-hexstrike-check --tools` counts the tool names in its own
table that this machine can run, and the build records that line in the log. A
tool in the table whose binary is not on this machine does nothing when called.
