# Troubleshooting

## It says the case folder could not be created

The case folder location may not be writable (read-only disk, network folder without permission). Choose another
folder in *Tools › Settings › Cases* and try again.

## The program does not open a second time

If Proofshot is already running, a second copy does not start; the running window comes to the front. If you do not
see it, look at the taskbar.

## The license window says "The program file was changed"

Pro is off, but the free features keep working. Download the program from gelkansoft.com and reinstall it.

## The timestamp or the Pro activation fails although the internet works

If Windows is set to use only a SOCKS proxy (the proxy address starts with "socks="), Proofshot cannot send the timestamp
request or the Pro activation through it; it sends them directly or through an HTTP proxy. Capturing is not affected:
the browser uses the SOCKS proxy itself, and the package is saved without a timestamp. Ask your network administrator for
an HTTP proxy address, or timestamp and activate on a connection without the SOCKS setting.

## Before asking for support

Use *Help › Open log folder for support* to find the log file and attach it to your e-mail. The log contains no captured
addresses and no file paths.
