# Ledgerly Desktop Agent - Uninstall Guide

## What uninstalling removes

Uninstalling the Ledgerly Desktop Agent removes the application and its local cache only. Your invoices, customers and settings stored in the Ledgerly cloud are NOT deleted. You can sign in to the web portal at any time to see them.

Any invoice drafts that were not yet synced to the cloud are lost when you uninstall. Sync your drafts before you uninstall.

## Uninstalling on Windows

1. Open **Settings > Apps > Installed apps**.
2. Find **Ledgerly Desktop Agent** and click **Uninstall**.
3. Confirm the prompt and wait for the uninstaller to finish.

## Uninstalling on macOS

1. Quit Ledgerly from the menu bar icon.
2. Open the **Applications** folder and drag **Ledgerly** to the Trash.
3. To remove the local cache, delete the folder `~/Library/Application Support/Ledgerly`.

## Uninstalling on Linux (Ubuntu)

1. Stop the agent with `ledgerly-agent stop`.
2. Run `sudo apt remove ledgerly-agent`.
3. To remove the local cache, delete the folder `~/.ledgerly`.

## Reinstalling

After uninstalling you can reinstall at any time by following the Installation Guide. Signing in again restores your synced data.
