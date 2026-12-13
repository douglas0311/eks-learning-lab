# Ledgerly Desktop Agent - Installation Guide

Ledgerly is an invoicing and billing platform. The Ledgerly Desktop Agent syncs your local invoice drafts with the Ledgerly cloud.

## System requirements

| Operating system | Minimum version | Minimum RAM | Free disk space |
|------------------|-----------------|-------------|-----------------|
| Windows | Windows 10 (64-bit) | 4 GB | 500 MB |
| macOS | macOS 12 Monterey | 4 GB | 500 MB |
| Linux | Ubuntu 20.04 or later | 4 GB | 500 MB |

## Installing on Windows

1. Sign in to the Ledgerly web portal and open **Settings > Downloads**.
2. Download the file `ledgerly-agent-setup.exe`.
3. Double-click the file and accept the User Account Control prompt.
4. Follow the installer wizard and click **Install**.
5. When the installer finishes, click **Launch Ledgerly** and sign in with your account.

## Installing on macOS

1. Sign in to the Ledgerly web portal and open **Settings > Downloads**.
2. Download the file `ledgerly-agent.dmg`.
3. Open the file and drag the **Ledgerly** icon into the **Applications** folder.
4. Open Ledgerly from the Applications folder. If macOS asks for confirmation, click **Open**.
5. Sign in with your account.

## Installing on Linux (Ubuntu)

1. Sign in to the Ledgerly web portal and open **Settings > Downloads**.
2. Download the file `ledgerly-agent.deb`.
3. Run `sudo dpkg -i ledgerly-agent.deb` in a terminal.
4. Start the agent with `ledgerly-agent start`.
5. Sign in by running `ledgerly-agent login`.

## Verifying the installation

After you sign in, the agent icon shows a green dot when it is connected. You can also run `ledgerly-agent status` in a terminal. The expected output is `Status: connected`.
