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
