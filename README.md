# Terminal Simulator

A Python-based TCP terminal simulator that provides an interactive remote command-line interface. The client sends supported commands to the server, which executes them locally and returns the results.

## Features
- SHA-256 shared-secret challenge authentication.
- Interactive remote terminal.
- Supported commands: `ls`, `pwd`, `cd`, `cat`, and `sha256`.
- File uploads and downloads using Base64 encoding.
- SHA-256 checks to prevent unnecessary file transfers.
- Optional debug output (`-d` / `--debug`).

## Requirements
- Python 3
- No third-party packages.
- Two terminals or machines on an accessible network.

## Setup

Set the same shared secret for both processes.

**Start the server:**
```bash
SECRET526=mysecret ./server.py 5000
```

**Start the client:**
```bash
SECRET526=mysecret ./client.py <server-hostname> 5000
```

Replace `<server-hostname>` with the server's IP address or hostname.

## Commands

| Command | Description |
|---|---|
| `ls` | List server directory contents |
| `pwd` | Display server working directory |
| `cd <dirname>` | Change server directory |
| `cat <filename>` | Display file contents |
| `sha256 <filename>` | Calculate file hash |
| `upload <filename>` | Upload a client file |
| `download <filename>` | Download a server file |
| `clear` | Clear client terminal |

## How It Works

1. The client connects to the server over TCP.
2. The server generates a random authentication challenge.
3. The client hashes the challenge with the shared secret using SHA-256.
4. The server validates the response and accepts or rejects the connection.
5. Commands are transmitted using `LineSocket`, which handles newline-delimited ASCII messages.
6. The server processes supported commands and returns results.
7. File transfers use Base64 encoding and SHA-256 checks to verify file contents and avoid redundant transfers.

## Protocol

- **Authentication:** Random challenge followed by SHA-256 verification.
- **Success:** `OK <number-of-lines>` followed by response lines.
- **Failure:** `ERR <message>`.
- **File transfers:** Base64-encoded data with SHA-256 verification.

## File Structure

| File | Purpose |
|---|---|
| `client.py` | Interactive client, authentication, and file transfers |
| `server.py` | TCP server, authentication, command handling, and file operations |
| `common.py` | Shared `LineSocket`, debug output, and secret lookup |

## Limitations

- Only supported commands are processed; this is not a general-purpose shell.
- The server handles one client at a time.
- Upload filenames must contain printable ASCII characters.
- The shared secret must remain private.
- Intended for educational use in trusted environments.

Use `-d` or `--debug` for additional output. Press `Ctrl+C` to stop the client or server.
