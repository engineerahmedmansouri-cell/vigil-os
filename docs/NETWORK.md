# The network panel

    src/vigil/network.py        the panel and its one action
    src/bin/vigil-network       entry point
    tools/qa/capture-network.sh   the two captures

## What it answers

Which interfaces exist, what each one is doing, and how this machine reaches the
network right now. The sentence at the top is the answer to the only question
most people have:

> Connected. This machine reaches the network through eth0, wired, gateway 172.20.0.1.

Every field is read at the moment the window opens, from the source that owns it:

| Fact | Source |
|---|---|
| link state | `/sys/class/net/<if>/operstate`, `carrier` |
| MAC address | `/sys/class/net/<if>/address` |
| addresses | `ip -4 addr show` |
| default route and gateway | `/proc/net/route` (RTF_GATEWAY rows only) |
| SSID, wireless only | `iwgetid -r`, when wireless-tools is installed |

A fact that cannot be read says so ("no IPv4 address", "no address reported")
instead of showing a green dot.

### The link state, and the loopback trap

`operstate` is the driver's answer and it is not always one of up/down: loopback
reports `unknown` on every Linux system, because a loopback has no carrier to
report on. Printing that as UNKNOWN tells a person their loopback is broken when
it is working, so `link_state()` decides instead:

| what was read | state |
|---|---|
| `lo` | up, by definition |
| operstate `up` | up |
| operstate `unknown` + carrier `1` | up |
| operstate `unknown` + no carrier file + holds an address | up |
| operstate `unknown` + carrier `0`/unreadable + no address | unknown, with the reason shown in the row |
| anything else | down |

`tests/test_network.py` pins that rule, including the case the pixels cannot
show: a genuinely unknown interface prints what was read rather than a bare
word. The kernel's pseudo-devices (`gre*`, `ip6*`,
`sit*`, `tunl*`, `bond*`, `erspan*` and friends) are left out unless they are up
or hold an address: a list of eleven tunnels that nobody can act on is noise
pretending to be information.

## The one action, and why it is shaped this way

Each interface can be brought up or brought down. The two requirements from the
brief, applied literally:

- **Show what it will change before it changes it.** Pressing the button opens a
  preview that names the interface, prints the exact command (`ip link set eth0
  up`), and says what is and is not touched. Only APPLY runs it.
- **Make a wrong interface impossible rather than discouraged.** The interface is
  never typed: it comes from the row that was pressed. There is no free-text
  field to get wrong.

The button label and the preview's command are derived from the same function,
`_want_for()`, because an earlier version had the row offering "BRING DOWN"
while the preview described `ip link set eth0 up`. That contradiction is exactly
what a preview exists to prevent, and it was caught by looking at two captures
side by side rather than by a test.

While the preview is open the window behind it is dimmed and cannot be clicked
through, so a row under the dialog never looks pressable.

Without root the command is refused and the footer says what came back; nothing
is pretended. There is no fake toggle and no icon that means "connected".

## Not done

- No wireless selection yet: the SSID is shown when wireless-tools is present,
  but joining a network is a separate flow with its own preview.
- No DNS or routing edits beyond bringing a link up or down.
- NetworkManager is not used or required. If the base later moves to it, this
  panel is where the `nmcli` path would go, behind the same preview.
