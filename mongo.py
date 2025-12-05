#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.8"
# dependencies = [
#     "python-dotenv",
# ]
# ///
"""
MongoDB Backup and Restore Tool

A flexible CLI tool to backup and restore MongoDB databases to/from local or remote instances.
"""

import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

# Load .env file if it exists
try:
    from dotenv import load_dotenv
    # Try to load .env from the script's directory
    script_dir = Path(__file__).parent
    env_path = script_dir / ".env"
    if env_path.exists():
        load_dotenv(env_path)
except ImportError:
    # dotenv not installed, will use system environment variables only
    pass


class MongoDBManager:
    """Manages MongoDB backup and restore operations."""

    def __init__(self):
        self.local_uri = os.getenv("LOCAL_MONGO_URI", "mongodb://localhost:27017")
        self.remote_uri = os.getenv("REMOTE_MONGO_URI", "")
        self.default_db_name = os.getenv("DEFAULT_DB_NAME", "")

    def list_backups(self, backup_dir: str = "./dumps") -> List[Tuple[int, Path, str]]:
        """
        List available backups in the specified directory.

        Returns:
            List of tuples: (index, path, formatted_info)
        """
        backup_path = Path(backup_dir)
        if not backup_path.exists():
            return []

        backups = []
        for item in sorted(backup_path.iterdir(), reverse=True):
            if item.is_dir() and not item.name.startswith("."):
                # Check if it contains backup files
                has_bson = any(item.glob("*.bson"))
                if has_bson:
                    backups.append(item)

        return [(i + 1, path, path.name) for i, path in enumerate(backups)]

    def interactive_backup(self, output_dir: str = "./dumps") -> None:
        """Interactive backup with user prompts."""
        print("\n=== Backup MongoDB Database ===\n")

        # Get database name
        if self.default_db_name:
            db_name = input(f"Enter database name [{self.default_db_name}]: ").strip() or self.default_db_name
        else:
            while True:
                db_name = input("Enter database name: ").strip()
                if db_name:
                    break
                print("Error: Database name is required")

        # Get source location
        print("\nWhere do you want to backup from?")
        print("  1. Local")
        print("  2. Remote")
        while True:
            source_choice = input("Select source (1 or 2): ").strip()
            if source_choice == "1":
                source = "local"
                break
            elif source_choice == "2":
                source = "remote"
                break
            else:
                print("Error: Please enter 1 or 2")

        # Get backup name (optional)
        backup_name = input(f"\nBackup name (leave empty for '{db_name}'): ").strip() or db_name

        # Confirm
        print("\n" + "=" * 60)
        print("Backup Summary:")
        print("=" * 60)
        print(f"  Database:    {db_name}")
        print(f"  Backup name: {backup_name}")
        print(f"  Source:      {source}")
        print(f"  Output:      {output_dir}")
        print("=" * 60)

        confirm = input("\nProceed with backup? (y/N): ").strip().lower()
        if confirm != "y":
            print("Cancelled")
            sys.exit(0)

        print()
        self.backup(
            source=source,
            db_name=db_name,
            output_dir=output_dir,
            backup_name=backup_name,
        )

    def interactive_restore(self, backup_dir: str = "./dumps") -> None:
        """Interactive restore with user prompts."""
        print("Scanning for available backups...\n")

        backups = self.list_backups(backup_dir)

        if not backups:
            print(f"Error: No backups found in {backup_dir}")
            print(f"Hint: Run a backup first: python mongo.py backup --source local --db dbname --out {backup_dir}")
            sys.exit(1)

        print("Available backups:")
        print("-" * 60)
        for idx, path, name in backups:
            # Parse backup name to show details
            parts = name.split("-")
            if len(parts) >= 3:
                timestamp = parts[0]
                db_name = "-".join(parts[1:-1])
                source = parts[-1]
                print(f"  {idx}. {name}")
                print(f"     DB: {db_name} | Source: {source} | Date: {timestamp}")
            else:
                print(f"  {idx}. {name}")
            print()

        # Get backup selection
        while True:
            try:
                choice = input("Select backup number (or 'q' to quit): ").strip()
                if choice.lower() == "q":
                    print("Cancelled")
                    sys.exit(0)
                choice_num = int(choice)
                if 1 <= choice_num <= len(backups):
                    selected_backup = backups[choice_num - 1][1]
                    break
                else:
                    print(f"Error: Please enter a number between 1 and {len(backups)}")
            except ValueError:
                print("Error: Please enter a valid number")

        print(f"\nSelected: {selected_backup.name}\n")

        # Get database name
        if self.default_db_name:
            db_name = input(f"Enter database name [{self.default_db_name}]: ").strip() or self.default_db_name
        else:
            while True:
                db_name = input("Enter database name: ").strip()
                if db_name:
                    break
                print("Error: Database name is required")

        # Get target location
        print("\nWhere do you want to restore?")
        print("  1. Local")
        print("  2. Remote")
        while True:
            target_choice = input("Select target (1 or 2): ").strip()
            if target_choice == "1":
                target = "local"
                break
            elif target_choice == "2":
                target = "remote"
                break
            else:
                print("Error: Please enter 1 or 2")

        # Ask about drop
        drop_choice = input("\nDrop existing database before restore? (y/N): ").strip().lower()
        drop = drop_choice == "y"

        # Confirm
        print("\n" + "=" * 60)
        print("Restore Summary:")
        print("=" * 60)
        print(f"  Backup:   {selected_backup.name}")
        print(f"  Database: {db_name}")
        print(f"  Target:   {target}")
        print(f"  Drop:     {'Yes' if drop else 'No'}")
        print("=" * 60)

        confirm = input("\nProceed with restore? (y/N): ").strip().lower()
        if confirm != "y":
            print("Cancelled")
            sys.exit(0)

        print()
        self.restore(
            target=target,
            db_name=db_name,
            dump_path=str(selected_backup),
            drop=drop,
        )

    def _get_connection_uri(self, location: str) -> str:
        """Get the MongoDB connection URI based on location."""
        if location == "local":
            return self.local_uri
        elif location == "remote":
            if not self.remote_uri:
                raise ValueError(
                    "REMOTE_MONGO_URI environment variable is not set. "
                    "Please set it or use --uri flag."
                )
            return self.remote_uri
        else:
            raise ValueError(f"Invalid location: {location}")

    def backup(
        self,
        source: str,
        db_name: str,
        output_dir: str,
        uri: Optional[str] = None,
        timestamp: bool = True,
        backup_name: Optional[str] = None,
    ) -> None:
        """
        Backup a MongoDB database.

        Args:
            source: 'local' or 'remote'
            db_name: Name of the database to backup
            output_dir: Directory to store the backup
            uri: Optional custom MongoDB URI
            timestamp: Add timestamp to output directory
            backup_name: Optional custom name for the backup folder (defaults to db_name)
        """
        connection_uri = uri or self._get_connection_uri(source)
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        folder_name = backup_name or db_name

        # Determine output path
        if timestamp:
            final_path = Path(output_dir) / f"{timestamp_str}-{folder_name}-{source}"
        else:
            final_path = Path(output_dir) / folder_name

        # mongodump creates a temp dir, we'll flatten it after
        temp_output = Path(output_dir) / f".temp_dump_{timestamp_str}"

        print(f"Backing up {source} database: {db_name}")
        print(f"Output: {final_path}")

        cmd = [
            "mongodump",
            f"--uri={connection_uri}",
            f"--db={db_name}",
            f"--out={temp_output}",
        ]

        try:
            result = subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
            )

            # Move files from temp_output/db_name/ to final_path/
            nested_dump = temp_output / db_name
            if nested_dump.exists():
                final_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(nested_dump), str(final_path))
                # Clean up temp directory
                if temp_output.exists():
                    shutil.rmtree(temp_output)

            print("Backup completed successfully!")
            print(f"Backup location: {final_path}")
        except subprocess.CalledProcessError as e:
            print("Backup failed!")
            print(f"Error: {e.stderr}")
            sys.exit(1)
        except FileNotFoundError:
            print("Error: mongodump command not found.")
            print("Please install MongoDB Database Tools: https://www.mongodb.com/try/download/database-tools")
            sys.exit(1)

    def restore(
        self,
        target: str,
        db_name: str,
        dump_path: str,
        uri: Optional[str] = None,
        drop: bool = False,
    ) -> None:
        """
        Restore a MongoDB database from a backup.

        Args:
            target: 'local' or 'remote'
            db_name: Name of the database to restore to
            dump_path: Path to the dump directory
            uri: Optional custom MongoDB URI
            drop: Drop the database before restoring
        """
        connection_uri = uri or self._get_connection_uri(target)

        dump_path_obj = Path(dump_path)
        if not dump_path_obj.exists():
            print(f"Error: Dump path does not exist: {dump_path}")
            sys.exit(1)

        print(f"Restoring to {target} database: {db_name}")
        print(f"From: {dump_path}")
        if drop:
            print("Warning: Will drop existing database before restore")

        cmd = [
            "mongorestore",
            f"--uri={connection_uri}",
            f"--db={db_name}",
        ]

        if drop:
            cmd.append("--drop")

        cmd.append(str(dump_path))

        try:
            result = subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
            )
            print("Restore completed successfully!")
        except subprocess.CalledProcessError as e:
            print("Restore failed!")
            print(f"Error: {e.stderr}")
            sys.exit(1)
        except FileNotFoundError:
            print("Error: mongorestore command not found.")
            print("Please install MongoDB Database Tools: https://www.mongodb.com/try/download/database-tools")
            sys.exit(1)

    def get_my_ip(self, copy_to_clipboard: bool = True) -> None:
        """
        Get the current public IP address formatted for MongoDB allowlist.

        Args:
            copy_to_clipboard: Whether to copy the IP to clipboard
        """
        print("Detecting public IP address...")

        cmd = [
            "dig",
            "-4",
            "+short",
            "myip.opendns.com",
            "@resolver1.opendns.com",
        ]

        try:
            result = subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
            )

            ip_address = result.stdout.strip()
            if not ip_address:
                print("Error: Could not detect IP address")
                sys.exit(1)

            # Format for MongoDB allowlist (CIDR notation)
            formatted_ip = f"{ip_address}/32"

            print(f"\nYour public IP address:")
            print(f"   {formatted_ip}")
            print(f"\nHint: Add this IP to your MongoDB Atlas Network Access allowlist")

            # Try to copy to clipboard
            if copy_to_clipboard:
                try:
                    # Try pbcopy (macOS)
                    subprocess.run(
                        ["pbcopy"],
                        input=formatted_ip.encode(),
                        check=True,
                        capture_output=True,
                    )
                    print("Copied to clipboard!")
                except (subprocess.CalledProcessError, FileNotFoundError):
                    # Try xclip (Linux)
                    try:
                        subprocess.run(
                            ["xclip", "-selection", "clipboard"],
                            input=formatted_ip.encode(),
                            check=True,
                            capture_output=True,
                        )
                        print("Copied to clipboard!")
                    except (subprocess.CalledProcessError, FileNotFoundError):
                        # Clipboard copy not available
                        pass

        except subprocess.CalledProcessError as e:
            print("Failed to detect IP address!")
            print(f"Error: {e.stderr}")
            sys.exit(1)
        except FileNotFoundError:
            print("Error: 'dig' command not found.")
            print("Please install dnsutils (Linux) or bind (macOS)")
            sys.exit(1)


def interactive_menu() -> None:
    """Show interactive main menu."""
    manager = MongoDBManager()

    print("\n" + "=" * 60)
    print("MongoDB Backup and Restore Tool")
    print("=" * 60)
    print("\nWhat would you like to do?\n")
    print("  1. Get my IP (for MongoDB Atlas allowlist)")
    print("  2. Backup a database")
    print("  3. Restore a database")
    print("  4. Exit")
    print()

    while True:
        choice = input("Select an option (1-4): ").strip()
        if choice == "1":
            print()
            manager.get_my_ip()
            break
        elif choice == "2":
            manager.interactive_backup()
            break
        elif choice == "3":
            print()
            manager.interactive_restore()
            break
        elif choice == "4":
            print("Goodbye!")
            sys.exit(0)
        else:
            print("Error: Please enter a number between 1 and 4")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="MongoDB Backup and Restore Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="See README.md for usage examples and documentation.",
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Backup command
    backup_parser = subparsers.add_parser("backup", help="Backup a MongoDB database")
    backup_parser.add_argument(
        "--source",
        required=True,
        choices=["local", "remote"],
        help="Source location (local or remote)",
    )
    backup_parser.add_argument(
        "--db",
        required=True,
        help="Database name to backup",
    )
    backup_parser.add_argument(
        "--out",
        required=True,
        help="Output directory for backup",
    )
    backup_parser.add_argument(
        "--uri",
        help="Custom MongoDB connection URI (overrides default)",
    )
    backup_parser.add_argument(
        "--no-timestamp",
        action="store_true",
        help="Don't add timestamp to backup directory",
    )
    backup_parser.add_argument(
        "--name",
        help="Custom name for the backup folder (defaults to database name)",
    )

    # Restore command
    restore_parser = subparsers.add_parser(
        "restore", help="Restore a MongoDB database from backup (interactive mode if no args)"
    )
    restore_parser.add_argument(
        "--target",
        choices=["local", "remote"],
        help="Target location (local or remote)",
    )
    restore_parser.add_argument(
        "--db",
        help="Database name to restore to",
    )
    restore_parser.add_argument(
        "--from",
        dest="dump_path",
        help="Path to the backup dump directory",
    )
    restore_parser.add_argument(
        "--dir",
        default="./dumps",
        help="Directory to scan for backups in interactive mode (default: ./dumps)",
    )
    restore_parser.add_argument(
        "--uri",
        help="Custom MongoDB connection URI (overrides default)",
    )
    restore_parser.add_argument(
        "--drop",
        action="store_true",
        help="Drop the database before restoring",
    )

    # Get IP command
    ip_parser = subparsers.add_parser(
        "get-ip", help="Get your public IP address formatted for MongoDB allowlist"
    )
    ip_parser.add_argument(
        "--no-copy",
        action="store_true",
        help="Don't copy the IP to clipboard",
    )

    args = parser.parse_args()

    if not args.command:
        # No command provided, launch interactive menu
        try:
            interactive_menu()
        except KeyboardInterrupt:
            print("\nOperation cancelled by user")
            sys.exit(130)
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(1)
        return

    manager = MongoDBManager()

    try:
        if args.command == "backup":
            manager.backup(
                source=args.source,
                db_name=args.db,
                output_dir=args.out,
                uri=args.uri,
                timestamp=not args.no_timestamp,
                backup_name=args.name,
            )
        elif args.command == "restore":
            # Check if required args are provided, otherwise use interactive mode
            if not args.target or not args.db or not args.dump_path:
                manager.interactive_restore(backup_dir=args.dir)
            else:
                manager.restore(
                    target=args.target,
                    db_name=args.db,
                    dump_path=args.dump_path,
                    uri=args.uri,
                    drop=args.drop,
                )
        elif args.command == "get-ip":
            manager.get_my_ip(copy_to_clipboard=not args.no_copy)
    except KeyboardInterrupt:
        print("\nOperation cancelled by user")
        sys.exit(130)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
