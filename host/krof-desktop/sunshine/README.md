# Sunshine with the monitor in standby

This is a manually installed trial for the RX 7900 XTX and COSMIC/Wayland on
`krof-desktop`. It uses AMD's runtime connector controls on unused
`HDMI-A-1` while the monitor remains attached to `DP-1`. The trial must pass
on the installed kernel and Sunshine release before enabling boot startup.

Run the commands from a **separate laptop SSH session over Tailscale**. Verify
a fresh SSH connection and `sudo -v` first. Keep that terminal open during
each trial. Save work in any running game or stream. The timer runs in the
system manager and can recover a failed desktop configuration. A kernel or GPU
hang can still require physical intervention.

## Install and try the display

From this directory on the desktop:

```sh
sudo /usr/bin/python3 -I ./sunshine-display preflight
sudo install -o root -g root -m 0755 sunshine-display /usr/local/sbin/sunshine-display
sudo install -o root -g root -m 0644 sunshine-display-{boot.service,rollback.service,rollback.timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo /usr/local/sbin/sunshine-display preview
```

After the preview starts, set the Moonlight client to 1080p, 60 fps, and SDR.
Open Desktop and check video, keyboard/mouse or gamepad, and audio. Check the
actual output through SSH:

```sh
sudo /usr/local/sbin/sunshine-display status
journalctl --user -u app-dev.lizardbyte.app.Sunshine.service -n 75 --no-pager
```

The actual Sunshine connector ID must match the expected virtual connector.
The installed Sunshine version uses numeric KMS capture indexes. The preview
starts with index 0. If it captures the physical display, run
`sudo /usr/local/sbin/sunshine-display select 1`, reconnect, and check again.
The log should show KMS capture and a Vulkan hardware encoder during the stream.
Stop if the connector cannot be forced, COSMIC rejects 1080p/60, or the virtual
display cannot capture reliably. Run the rollback command below from SSH if
a trial fails.

For the first successful preview, deliberately let the five-minute timer
expire. Check that the physical output is enabled again, the fake output is
disconnected, and the original Moonlight Desktop app works. Then run preview
again, selecting the working index if needed. Play a game over Moonlight
before moving on. The physical output stays active during this test.

```sh
sudo /usr/local/sbin/sunshine-display remote
```

Reconnect and repeat the checks with DP-1 disabled. With the virtual output
alone, this setup uses KMS index 0. Test another disconnect/reconnect and check
that hardware encoding, input, and audio still work. The physical connection
can report connected with the output disabled. The monitor should enter
standby after losing its signal. Once satisfied, disarm the timer:

```sh
sudo /usr/local/sbin/sunshine-display confirm
```

## Test startup without someone at the desktop

After the display trial passes, test local restoration with
`sudo /usr/local/sbin/sunshine-display local`. It restores the physical
mode and removes the emulated output. Check the physical mode using
`cosmic-randr list` in the COSMIC session and test the original Moonlight
stream again. Return to remote with the same preview, optional select,
remote, and confirm sequence.

With remote setup confirmed, check that SSH still works. When it is safe
to interrupt the host workloads, stage the startup test and reboot
within five minutes:

```sh
sudo /usr/local/sbin/sunshine-display persist && sudo systemctl reboot
```

Reconnect to SSH after boot and confirm that Moonlight shows the normal
desktop at 1080p/60 with no local login. Test a Sunshine user service restart
from SSH and reconnect to Moonlight. Use an idle period longer than your usual
streaming break to verify the machine stays available. COSMIC's idle screen
blanking also triggers its automatic lock, so both the blanking and AC suspend
timeouts are set to Never through its existing configuration. Manual locking
and logout still require a login. The autologin added to greetd is for the first
desktop session on each boot.

The boot timer has a fresh five-minute window. After the post-reboot capture
test, use `sudo /usr/local/sbin/sunshine-display confirm` to disarm it.
The idle-duration check can continue after confirmation.

## Restore the previous setup

```sh
sudo /usr/local/sbin/sunshine-display rollback
```

This disables the boot unit, restores the physical display and its saved mode,
removes the connector override and Sunshine service drop-in, and restores the
greeter and idle settings if they were changed. Sunshine's saved configuration
and pairings are used again. If a failed autologin left no desktop session,
rollback restores the greeter file for the next start. The SSH connection can
then be used for a controlled reboot if needed.

The controller keeps protected backups in `/var/lib/sunshine-display`. Review
the timer and recovery log with `sudo journalctl -u sunshine-display-rollback.service`.
The EDID, saved display information and application settings belong outside Git.
For an installed, confirmed setup, `local` leaves autologin configured and
disables automatic creation of the virtual display. To return to monitor
standby, repeat the preview, remote, and confirm sequence.

## Optional private display panel

Install this extension **after** the original unattended boot test has been
accepted. The controller must be in local or persistent mode. For an existing
installation, skip the original trial instructions above. Use a separate
laptop SSH connection over Tailscale, check sudo and keep the connection open.
Save games and end any stream before commissioning. Run from this directory
on the host as the desktop user.

```sh
./install-panel
```

Review the personal Tailscale login and private URL printed locally before
accepting. The installer adds the distribution aiohttp package, a restricted
service account, root-owned files, systemd sockets and a persistent Serve
route on HTTPS port 8443. It backs up the installed controller and leaves the
running Sunshine process alone. If a step fails, inspect the installed files
and follow the removal instructions before reinstalling. Keep the owner and
origin settings outside Git. Never expose the socket through Funnel.

Open the printed URL on a phone and laptop signed into that Tailscale account.
Verify another user cannot open it. The panel requires a user identity and
rejects tagged clients. Tailnet grants must allow access to port 8443.
Tailscale Serve supplies identity over a root-only Unix socket. The web worker
has a separate fixed-command socket. It cannot run shell commands or invoke
the installation rollback. Leave the existing HTTPS 443 routes in place.

### Commission switches

1. Start from Monitor. Confirm the original Desktop entry streams the physical
   display. Tap Virtual and let the first switch time out deliberately. Check
   after five minutes that Monitor returned and that Moonlight can reconnect.
2. Select Virtual again, reconnect to Desktop and check 1080p60 SDR video,
   audio, input, and gameplay. Confirm the monitor loses signal. Tap Keep
   display before the countdown ends. Check the next boot selection.
3. Select Monitor, reconnect to Desktop, check native settings and repeat
   the tests before keeping it. Verify the active-stream warning and cancel
   it once. Mode changes through the panel restart Sunshine.
4. After both manual checks, a fresh stream on the expected connector accepts
   a switch automatically. An idle Monitor can also be kept manually at the
   desk. Without a verified connection Virtual reverts after five minutes.
   Disconnecting after acceptance leaves the mode unchanged. A journal event
   indicates connection state. It cannot establish picture quality or audio.
5. Repeat both directions, restart Sunshine and test Steam Big Picture and
   Steam Link. Check KMS connector IDs against the live Radeon sysfs values
   and Vulkan encoder in the Sunshine user journal. Steam may request portal
   consent separately. Test one controlled reboot per accepted mode during
   a maintenance window after rechecking laptop SSH. Avoid rebooting mid-switch.

### Optional Moonlight tiles

Only after both panel trials succeed, enable the experimental launch hooks.
This allows every paired client to wake the physical monitor and expose
desktop content in the room. The desktop user controls its Sunshine unit and
must also be trusted. Run in the desktop user's SSH shell.

```sh
sudo install -m 0644 /dev/null /etc/sunshine-display/tiles
systemctl --user restart app-dev.lizardbyte.app.Sunshine.service
```

Refresh the Moonlight application list. End the previous Desktop session
before choosing a different tile. Launch **Virtual Desktop**, then **Monitor
Desktop** and repeat. Check the actual stream and saved boot mode after each
launch. Steam Big Picture uses the active output. Original app definitions
and pairings stay in place. The temporary application list filters the
obsolete HDMI-1 Xrandr step. Edit application definitions with tiles disabled
in local mode so edits persist.

If a tile fails, times out, captures the wrong output, or produces a black
screen, disable both entries and use the panel and original Desktop entry.

```sh
sudo rm -f /etc/sunshine-display/tiles
sudo /usr/local/sbin/sunshine-display recover
```

### SSH recovery and removal

```sh
sudo /usr/local/sbin/sunshine-display status --json
sudo /usr/local/sbin/sunshine-display switch remote  # or switch local
sudo /usr/local/sbin/sunshine-display accept         # after verification
# During a pending switch, undo it with the following command.
sudo /usr/local/sbin/sunshine-display cancel
# Restore the physical output independently of the browser.
sudo /usr/local/sbin/sunshine-display recover
```

Recovery preserves autologin. If the compositor is down or the monitor is
physically disconnected, first restore access to that session or display.
The timer cannot recover a GPU or kernel hang. Check the system journal for
`sunshine-control@*` and `sunshine-switch-*` units. Do not use the original
full rollback for ordinary switches.

To remove this extension after installation, verify that the 8443 route still
belongs to this panel. Run from Bash over SSH. Skip any step for components
that were never installed. Stop if monitor recovery fails.

```bash
sudo tailscale serve --https=8443 off
sudo systemctl disable --now sunshine-panel.socket sunshine-control.socket
sudo systemctl stop sunshine-panel.service
sudo rm -f /etc/sunshine-display/tiles
sudo /usr/local/sbin/sunshine-display recover
sudo systemctl stop sunshine-switch-{check,deadline}.timer
sudo install -m 0755 /var/lib/sunshine-display/pre-panel /usr/local/sbin/sunshine-display
sudo rm -f /etc/systemd/system/sunshine-{panel.socket,panel.service,control.socket,control@.service,switch-{check,deadline}.{service,timer}}
sudo systemctl daemon-reload
sudo rm -f /usr/local/lib/sunshine-panel/panel.{py,html} /etc/sunshine-display/panel.env
```

Keep the backup, restricted account and shared Python packages. Move the
pre-panel backup to another protected location before reinstalling. Merging
does not install or activate anything.

### Offline validation

With Python 3.12 and aiohttp installed, run from this directory.

```bash
python3 -B test_panel.py
bash -n install-panel
systemd-analyze verify sunshine-*.service sunshine-*.socket sunshine-*.timer
```

Unit verification expects the original controller installed at its documented
path. Automated tests simulate switching and exercise HTTP authorization.
Live COSMIC, systemd, Tailscale and Moonlight commissioning is separate.
