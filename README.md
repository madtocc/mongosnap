# MongoDB Backup and Restore Tool

A tool to backup and restore MongoDB databases to/from local or remote instances.

## Prerequisites

- Python 3.8+
- [MongoDB Database Tools](https://www.mongodb.com/try/download/database-tools) (`mongodump` and `mongorestore`)
- [uv](https://github.com/astral-sh/uv) (optional)

## Setup

1. Create a `.env` file in the same directory as the script:

```env
LOCAL_MONGO_URI=mongodb://localhost:27017
REMOTE_MONGO_URI=mongodb+srv://user:password@cluster.mongodb.net
DEFAULT_DB_NAME=mydb
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `LOCAL_MONGO_URI` | Local MongoDB connection string | `mongodb://localhost:27017` |
| `REMOTE_MONGO_URI` | Remote MongoDB connection string | (required for remote operations) |
| `DEFAULT_DB_NAME` | Default database name for interactive restore | (prompts user if not set) |

## Usage

### Interactive Mode

Run the script without any arguments to launch the interactive menu:

```bash
python mongo.py
```

This displays a menu where you can:
1. Get your public IP (for MongoDB Atlas allowlist)
2. Backup a database
3. Restore a database

The interactive mode guides you through each operation with prompts.

### Command Line Mode

You can also use direct commands for scripting or quick operations:

### Get Your Public IP

Get your public IP address formatted for MongoDB Atlas allowlist:

```bash
python mongo.py get-ip
```

The IP is automatically copied to your clipboard (macOS/Linux).

### Backup

Backup a database from local or remote:

```bash
# Backup from remote
python mongo.py backup --source remote --db mydb --out ./dumps

# Backup from local
python mongo.py backup --source local --db mydb --out ./dumps

# Backup without timestamp in folder name
python mongo.py backup --source local --db mydb --out ./dumps --no-timestamp
```

Backups are saved to: `./dumps/YYYYMMDD_HHMMSS-dbname-source/`

### Restore

#### Interactive Mode (Recommended)

Simply run restore without arguments to enter interactive mode:

```bash
python mongo.py restore
```

This will:
1. List all available backups
2. Prompt you to select one
3. Ask for database name (uses `DEFAULT_DB_NAME` if set)
4. Ask for target (local/remote)
5. Ask whether to drop existing database
6. Show summary and confirm before proceeding

#### Direct Mode

Restore with specific arguments:

```bash
# Restore to local
python mongo.py restore --target local --db mydb --from ./dumps/20251007_100434-mydb-remote

# Restore to local and drop existing database first
python mongo.py restore --target local --db mydb --from ./dumps/20251007_100434-mydb-remote --drop

# Restore to remote
python mongo.py restore --target remote --db mydb --from ./dumps/20251007_100434-mydb-local
```

### Command Options

#### `backup`

| Option | Required | Description |
|--------|----------|-------------|
| `--source` | Yes | Source location: `local` or `remote` |
| `--db` | Yes | Database name to backup |
| `--out` | Yes | Output directory for backup |
| `--name` | No | Custom name for the backup folder (defaults to db name) |
| `--uri` | No | Custom MongoDB URI (overrides env) |
| `--no-timestamp` | No | Don't add timestamp to backup directory |

#### `restore`

| Option | Required | Description |
|--------|----------|-------------|
| `--target` | No* | Target location: `local` or `remote` |
| `--db` | No* | Database name to restore to |
| `--from` | No* | Path to the backup dump directory |
| `--dir` | No | Directory to scan for backups (default: `./dumps`) |
| `--uri` | No | Custom MongoDB URI (overrides env) |
| `--drop` | No | Drop the database before restoring |

*If any of `--target`, `--db`, or `--from` is missing, interactive mode is used.

#### `get-ip`

| Option | Description |
|--------|-------------|
| `--no-copy` | Don't copy the IP to clipboard |

## Running with uv

The script includes inline metadata for [uv](https://github.com/astral-sh/uv), so you can run it directly:

```bash
./mongo.py backup --source local --db mydb --out ./dumps
```

Or explicitly with uv:

```bash
uv run mongo.py backup --source local --db mydb --out ./dumps
```
