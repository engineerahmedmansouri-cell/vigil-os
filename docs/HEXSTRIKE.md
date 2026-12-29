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

## What is installed, and what is not

`hexstrike-ai` is a Kali package and VIGIL's base is Debian 13 (trixie), which
does not carry it. Its dependency list includes `python3-mcp`, which trixie does
not carry either — it exists in Debian sid only, and it pulls further packages
that are not in trixie.

So on the current image the menu shows it **NOT INSTALLED**, and the record says
why. There are two honest ways to change that, and both are a decision rather
than a detail:

1. **Add Kali's repository to the image.** One line in the sources list, and the
   package installs with its dependencies. The cost is real: a Debian stable base
   with a rolling repository beside it is how a machine ends up with half of one
   distribution and half of another, and the next `apt upgrade` is when it shows.
2. **Vendor it.** Take the Kali package's upstream source (the same commit the
   package is built from), put it under `/opt/hexstrike`, and install its Python
   dependencies into a virtual environment of its own. Nothing from another
   distribution enters the system packages, and the cost is that it is not an
   apt package any more: it does not update with the system and it has to be
   rebuilt when its dependencies move.

Until one of those is chosen, this page describes what the tool is and how it
must behave, not something the image does today.
