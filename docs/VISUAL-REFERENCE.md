# VISUAL-REFERENCE — what 13 distros look like, and what VIGIL takes from each

ملخص بالعربي: كل صورة هنا مأخوذة من موقع المشروع نفسه بتاريخ 16 ديسمبر 2026، والسطر الرمادي تحت كل صورة بيقول الحقيقة: هل دي صورة سطح المكتب فعلاً ولا صورة تسويقية. أربع خانات سايبينها فاضية عن قصد لأن مفيش صورة سطح مكتب اتلقت في الجولة دي، ومحطّناش صورة بديلة مكانها. تحت الجدول ثلاث تغييرات ملموسة في شكل VIGIL مبنية على اللي شفناه، مش على الذاكرة.

Board image: `docs/visual-reference-board.png` (also delivered as `vigil-visual-reference-board.png`).

Rule applied: no distro's look is described from memory. Each line below is tied to the image that was actually downloaded, and the caption says whether that image is a desktop or marketing art. Where a project published no desktop shot in this pass, the slot is empty.

| # | Distro | Image (exact URL) | What the image actually is | Design idea it carries | VIGIL takes | VIGIL leaves |
|---|--------|-------------------|----------------------------|------------------------|-------------|--------------|
| 1 | Kali Linux | https://www.kali.org/images/kali-desktop-xfce.jpg | official desktop screenshot (XFCE) | one hero desktop; the brand is the installer and the wallpaper, not the chrome | dark desktop, cyan-on-charcoal accent, panel + launcher visible in the shot | the dragon mark, the hacker-cyan palette |
| 2 | Parrot OS | https://parrotsec.org/_next/static/media/htbScreenshot.f0637202.avif | hero: a terminal ad, not a desktop | neon-on-black; the terminal *is* the product shot | near-black surface with a single saturated accent | the terminal-as-hero framing (VIGIL shows the launcher, not a shell) |
| 3 | BlackArch | https://www.blackarch.org/images/screenshots/thumbnails/menu_slim.jpg | screenshot page thumbnail | screenshots filed by window manager, not by task | filing screenshots by what they show | the thumbnail-only gallery with no full-size link |
| 4 | Ubuntu | https://ubuntu.com/desktop | no desktop shot found on the site this pass (hero is https://assets.ubuntu.com/v1/1ce22427-hero-img.jpg, a conference photo) | warm gradient, product marketing | nothing visual; the lesson is the gap | marketing photography in place of a desktop |
| 5 | Linux Mint | https://linuxmint.com/web/img/screenshots/c5.jpg (page: https://linuxmint.com/screenshots.php) | official screenshot page, full size | quiet green, classic desktop: panel, desktop icons, one file window | classic panel + plain file window as the "known shape" baseline | the light-grey default palette |
| 6 | Zorin OS | https://assets.zorincdn.com/zorin.com/images/home/layouts/18/large.png | the three-layout picker | Windows-shaped by design; the first choice offered is *how much desktop do you want* | the layout picker as a first-run step | the Windows imitation itself |
| 7 | Pop!_OS | https://cdn11.bigcommerce.com/s-pywjnxrcr2/images/stencil/original/image-manager/pop-auto-tiling.png (page: https://system76.com/pop) | product page: auto-tiling shot | full-bleed art, minimal chrome, tiling shown as the feature | tiling shown in the product shot rather than described | the full-bleed artwork as the hero |
| 8 | Tails | not sourced this pass | slot left empty | — | — | — |
| 9 | Whonix | https://www.whonix.org/w/images/thumb/6/60/Hero-image-v2.jpg/934px-Hero-image-v2.jpg | hero: a laptop mockup | the two-machine split is the story, told in the first screen | the idea of showing the *architecture* in the hero | a laptop mockup instead of a desktop |
| 10 | Qubes OS | https://doc.qubes-os.org/en/latest/_images/qubes-os-update.png | a dialog from their docs | screenshots live in documentation, not on the front page | docs screenshots as first-class evidence | burying the look inside docs |
| 11 | Garuda | not sourced this pass | slot left empty | — | — | — |
| 12 | antiX | not sourced this pass | slot left empty | — | — | — |
| 13 | Debian | https://www.debian.org/Pics/calamares-installer.png | their installer, not a desktop | plain by policy | the plainness as a floor, not a target | installer shots standing in for a desktop |

## Three concrete changes to VIGIL's look, from the board

1. **One hero desktop per release, captured from the installed system, with the panel and launcher in frame.** Kali is the only tile here whose site shows you the actual desktop, and it is also the only tile where you can tell what you are getting. Every screenshot VIGIL ships must be a capture of the real machine at 1920x1080, not art, and the panel plus the launcher mark must be inside the frame.

2. **A first-run "how much do you want to see" step with three previews, taken from Zorin's layout picker.** VIGIL already has the SIMPLE/ADVANCED switch in the launcher. Zorin's shot shows the stronger version: show the three states as pictures *before* the desktop loads, so a beginner never meets the full wall of tools first. Same switch, one step earlier.

3. **Finish the single dark surface.** Kali, Parrot and Pop all present one continuous dark field with one accent; VIGIL still has bright chrome left in the file manager and the default window titlebars. Ship the dark GTK variant with the Vigil xfwm4 theme by default and make the dock strip solid, so the desktop reads as one surface instead of a dark panel on a light frame.

## Provenance

- All images downloaded 16 Dec 2026 into the build workspace; each tile in the board is the file named in the table.
- Captions state what each image is; four slots are deliberately empty (Tails, Garuda, antiX not sourced in this pass; Ubuntu has no desktop shot on its own site).
- No distro's look is described from memory. Nothing here is a claim about a distro's current release beyond the image the project publishes.
