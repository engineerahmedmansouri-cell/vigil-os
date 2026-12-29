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

So do not set `HEXSTRIKE_HOST`. Setting it to `0.0.0.0` would put a tool runner
on your network for anyone to reach, which is the opposite of what this distro is
for. The check in `vigil-hexstrike-check` starts the server, reads the listening
sockets, and fails if anything is listening on a non-loopback address.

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
as an upgrade for, a package Debian provides. Kali supplies what Debian does not
have and nothing else.

If a future `apt upgrade` ever proposes a Kali version of a Debian package, the
pin has been removed or overridden - put it back, and read
`/usr/lib/vigil/vigil/data/tools-from-kali.json`, which records every package this
image took from Kali, its version, and that reason. `apt-cache policy <name>`
answers the same question for one package at a time.

## What is installed, and what is not

`hexstrike-ai` is a Kali package and VIGIL's base is Debian 13 (trixie), which
does not carry it. Its dependency list includes `python3-mcp`, which trixie does
not carry either — it exists in Debian sid only, and it pulls further packages
that are not in trixie.

It is installed from Kali, by name, with the pin above deciding every dependency
it pulls. `python3-mcp`, `mitmproxy`, `python3-httpx2`,
`python3-opentelemetry-api` and `python3-typing-inspection` come from Kali for the
same reason and are recorded with it.

The alternative, recorded here because it was a real choice and not a detail:
vendor it. Take the Kali package's upstream source, put it under `/opt/hexstrike`,
and install its Python dependencies into a virtual environment of its own. Nothing
from another distribution enters the system packages, and the cost is that it is
no longer an apt package: it does not update with the system, and it has to be
rebuilt whenever its dependencies move.

The pinned Kali source was chosen instead, because the base decision of 16
December already says Kali is where tools Debian does not carry come from, and
because a pin is a rule a machine enforces while a vendored tree is a rule
someone has to remember.
