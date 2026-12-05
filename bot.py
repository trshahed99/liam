#!/usr/bin/env python3
"""
Telegram Bot Hosting Panel - ULTIMATE PROFESSIONAL EDITION (FINAL FIXED)
================================================================
✅ Fixed: Message User shows username/name instead of ID
✅ Fixed: Broadcast shows proper confirmation
✅ Fixed: Channel add with private/public support
✅ Fixed: Add/Cut host balance properly
✅ Fixed: All callback handlers - NO AttributeError
"""

import os
import sys
import shutil
import subprocess
import sqlite3
import zipfile
import re
import signal
import time
import json
import threading
import random
import socket
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Any
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import pytz

# ========== AUTO INSTALL PSUTIL ==========
try:
    import psutil
except ImportError:
    print("📦 Installing psutil...")
    subprocess.run([sys.executable, "-m", "pip", "install", "psutil", "--quiet"], capture_output=True)
    import psutil

# ========== CONFIGURATION ==========
BOT_TOKEN = "9278282532:AAEGo2YjcDff5dNa_D9iOOpc5bTi_stakTU"
MASTER_ADMIN_ID = 8049361565
REFERRAL_BONUS = 0.30
FREE_HOST_LIMIT = 3
TIMEZONE = "Asia/Dhaka"
ADMIN_SECURITY_PASSWORD = "admin123"

BASE_DIR = Path(__file__).parent
BOTS_DIR = BASE_DIR / "hosted_bots"
DB_PATH = BASE_DIR / "panel.db"
USERS_DB_PATH = BASE_DIR / "users.db"

BOTS_DIR.mkdir(exist_ok=True)
running_processes = {}

# Port management
USED_PORTS = set()
PORT_RANGE_START = 8000
PORT_RANGE_END = 9000

def get_current_time():
    tz = pytz.timezone(TIMEZONE)
    return datetime.now(tz)

def is_port_in_use(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            return s.connect_ex(('localhost', port)) == 0
    except:
        return False

def get_available_port() -> int:
    global USED_PORTS
    
    for port in list(USED_PORTS):
        if not is_port_in_use(port):
            USED_PORTS.discard(port)
    
    start_port = random.randint(PORT_RANGE_START, PORT_RANGE_START + 100)
    for i in range(1000):
        port = start_port + i
        if port > PORT_RANGE_END:
            port = PORT_RANGE_START + (i % 100)
        if port not in USED_PORTS and not is_port_in_use(port):
            USED_PORTS.add(port)
            return port
    
    for _ in range(50):
        port = random.randint(9001, 65000)
        if port not in USED_PORTS and not is_port_in_use(port):
            USED_PORTS.add(port)
            return port
    
    return 8000 + (int(time.time()) % 1000)

def get_all_used_ports() -> List[int]:
    global USED_PORTS
    for port in list(USED_PORTS):
        if not is_port_in_use(port):
            USED_PORTS.discard(port)
    return list(USED_PORTS)

def extract_channel_username(input_str: str) -> Tuple[Optional[str], bool]:
    """Extract channel username from various formats. Returns (username, is_private)"""
    input_str = input_str.strip()
    
    # Check if it's a private channel (+123456789 or +username)
    if input_str.startswith('+'):
        username = input_str[1:].strip()
        if username:
            return username, True
    
    # Check if it's a public channel (@username)
    if input_str.startswith('@'):
        username = input_str[1:].strip()
        if username:
            return username, False
    
    # Check if it's a full URL
    url_pattern = r'(?:https?://)?(?:www\.)?t\.me/([^/?]+)'
    match = re.search(url_pattern, input_str)
    if match:
        username = match.group(1)
        if username:
            return username, False
    
    # Check if it's a private channel with only numbers (ID)
    if input_str.isdigit():
        return input_str, True
    
    # Default: treat as public channel
    return input_str, False

# ========== SECURITY CHECKER ==========
class SecurityChecker:
    DEFAULT_DANGEROUS_IMPORTS = ['subprocess', 'socket']
    DEFAULT_DANGEROUS_PATTERNS = [
        (r'os\.system\s*\(', 'os.system() execution'),
        (r'os\.popen\s*\(', 'os.popen() execution'),
        (r'eval\s*\(', 'eval() execution'),
        (r'exec\s*\(', 'exec() execution'),
        (r'__import__\s*\(', 'Dynamic import'),
        (r'base64\.b\d+decode', 'Base64 decode'),
        (r'compile\s*\(', 'compile() execution'),
        (r'\/etc\/passwd', '/etc/passwd access'),
        (r'\/etc\/shadow', '/etc/shadow access'),
        (r'panel\.db', 'Database access'),
        (r'users\.db', 'Database access'),
        (r'socket\.', 'Socket connection'),
        (r'rm\s+-rf', 'Force delete'),
    ]
    
    DANGEROUS_IMPORTS = DEFAULT_DANGEROUS_IMPORTS.copy()
    DANGEROUS_PATTERNS = DEFAULT_DANGEROUS_PATTERNS.copy()
    
    @classmethod
    def reset_to_defaults(cls):
        cls.DANGEROUS_IMPORTS = cls.DEFAULT_DANGEROUS_IMPORTS.copy()
        cls.DANGEROUS_PATTERNS = cls.DEFAULT_DANGEROUS_PATTERNS.copy()
    
    @classmethod
    def add_import(cls, import_name: str):
        if import_name not in cls.DANGEROUS_IMPORTS:
            cls.DANGEROUS_IMPORTS.append(import_name)
    
    @classmethod
    def remove_import(cls, import_name: str):
        if import_name in cls.DANGEROUS_IMPORTS:
            cls.DANGEROUS_IMPORTS.remove(import_name)
    
    @classmethod
    def add_pattern(cls, pattern: str, description: str):
        cls.DANGEROUS_PATTERNS.append((pattern, description))
    
    @classmethod
    def remove_pattern(cls, index: int):
        if 0 <= index < len(cls.DANGEROUS_PATTERNS):
            cls.DANGEROUS_PATTERNS.pop(index)
    
    @classmethod
    def scan_content(cls, content: str, filename: str = "unknown", admin_bypass: bool = False) -> Tuple[bool, List[str]]:
        if admin_bypass:
            return True, []
        
        warnings = []
        
        import_pattern = r'^(?:from\s+(\S+)\s+import|import\s+(\S+))'
        for match in re.finditer(import_pattern, content, re.MULTILINE):
            module = match.group(1) or match.group(2)
            if module:
                module_name = module.split('.')[0]
                if module_name in cls.DANGEROUS_IMPORTS:
                    warnings.append(f"Dangerous import: {module}")
        
        for pattern, desc in cls.DANGEROUS_PATTERNS:
            if re.search(pattern, content, re.IGNORECASE):
                warnings.append(f"{desc} detected")
        
        return len(warnings) == 0, warnings
    
    @classmethod
    def scan_file(cls, file_path: str, admin_bypass: bool = False) -> Tuple[bool, List[str]]:
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            return cls.scan_content(content, admin_bypass=admin_bypass)
        except Exception as e:
            return False, [f"Cannot read: {str(e)}"]
    
    @classmethod
    def scan_zip(cls, zip_path: str, admin_bypass: bool = False) -> Tuple[bool, List[str]]:
        all_warnings = []
        try:
            with zipfile.ZipFile(zip_path, 'r') as zf:
                for member in zf.namelist():
                    if member.endswith('.py'):
                        try:
                            content = zf.read(member).decode('utf-8', errors='ignore')
                            safe, warnings = cls.scan_content(content, member, admin_bypass=admin_bypass)
                            if warnings:
                                all_warnings.extend([f"{member}: {w}" for w in warnings])
                        except:
                            all_warnings.append(f"{member}: Cannot scan")
            return len(all_warnings) == 0, all_warnings
        except Exception as e:
            return False, [f"Zip error: {str(e)}"]

# ========== USER DATABASE ==========
class UserDatabase:
    def __init__(self):
        self.conn = sqlite3.connect(USERS_DB_PATH, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                full_name TEXT,
                username TEXT,
                photo_file_id TEXT,
                joined_date TEXT,
                host_balance REAL DEFAULT 3,
                hosted_count INTEGER DEFAULT 0,
                total_referrals INTEGER DEFAULT 0,
                referral_income REAL DEFAULT 0,
                referred_by INTEGER DEFAULT NULL,
                is_banned INTEGER DEFAULT 0,
                is_muted INTEGER DEFAULT 0
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                added_by INTEGER,
                added_date TEXT
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS force_channels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_username TEXT UNIQUE,
                added_by INTEGER,
                added_date TEXT,
                is_private INTEGER DEFAULT 1
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        self.cursor.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", ('ref_bonus', str(REFERRAL_BONUS)))
        self.cursor.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", ('free_limit', str(FREE_HOST_LIMIT)))
        self.cursor.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", ('faq_content', 'Welcome to Bot Hosting Panel!\n\nYou can host your Python bots here.\n\nContact admin for support.'))
        self.cursor.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", ('security_enabled', 'true'))
        self.cursor.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", ('security_imports', ','.join(SecurityChecker.DEFAULT_DANGEROUS_IMPORTS)))
        self.cursor.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", ('security_patterns', json.dumps(SecurityChecker.DEFAULT_DANGEROUS_PATTERNS)))
        self.cursor.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", ('admin_password', ADMIN_SECURITY_PASSWORD))
        
        self.cursor.execute("INSERT OR IGNORE INTO admins (user_id, added_by, added_date) VALUES (?, ?, ?)", 
                           (MASTER_ADMIN_ID, MASTER_ADMIN_ID, get_current_time().isoformat()))
        
        self.conn.commit()
        self.load_security_config()

    def load_security_config(self):
        imports_str = self.get_config('security_imports')
        if imports_str:
            SecurityChecker.DANGEROUS_IMPORTS = imports_str.split(',')
        
        patterns_str = self.get_config('security_patterns')
        if patterns_str:
            try:
                SecurityChecker.DANGEROUS_PATTERNS = json.loads(patterns_str)
            except:
                pass

    def user_exists(self, user_id: int) -> bool:
        self.cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
        return self.cursor.fetchone() is not None

    def is_admin(self, user_id: int) -> bool:
        self.cursor.execute("SELECT * FROM admins WHERE user_id = ?", (user_id,))
        return self.cursor.fetchone() is not None

    def get_all_admins(self) -> List[tuple]:
        self.cursor.execute("SELECT * FROM admins ORDER BY id")
        return self.cursor.fetchall()

    def add_admin(self, user_id: int, added_by: int) -> Tuple[bool, str]:
        if not self.user_exists(user_id):
            return False, "User not found in database! User must start the bot first."
        
        try:
            self.cursor.execute("INSERT OR IGNORE INTO admins (user_id, added_by, added_date) VALUES (?, ?, ?)",
                               (user_id, added_by, get_current_time().isoformat()))
            self.conn.commit()
            if self.cursor.rowcount > 0:
                return True, "Admin added successfully!"
            else:
                return False, "User is already an admin!"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def remove_admin(self, user_id: int) -> Tuple[bool, str]:
        if user_id == MASTER_ADMIN_ID:
            return False, "Cannot remove master admin!"
        
        if not self.is_admin(user_id):
            return False, "User is not an admin!"
        
        try:
            self.cursor.execute("DELETE FROM admins WHERE user_id = ?", (user_id,))
            self.conn.commit()
            if self.cursor.rowcount > 0:
                return True, "Admin removed successfully!"
            else:
                return False, "Failed to remove admin!"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def get_force_channels(self) -> List[tuple]:
        self.cursor.execute("SELECT channel_username, is_private FROM force_channels")
        return self.cursor.fetchall()

    def add_force_channel(self, channel_username: str, added_by: int, is_private: int = 1) -> Tuple[bool, str]:
        channel_username = channel_username.lstrip('@')
        
        try:
            self.cursor.execute("INSERT OR IGNORE INTO force_channels (channel_username, added_by, added_date, is_private) VALUES (?, ?, ?, ?)",
                               (channel_username, added_by, get_current_time().isoformat(), is_private))
            self.conn.commit()
            if self.cursor.rowcount > 0:
                return True, f"Channel @{channel_username} added successfully!"
            else:
                return False, f"Channel @{channel_username} already exists!"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def remove_force_channel(self, channel_username: str) -> Tuple[bool, str]:
        channel_username = channel_username.lstrip('@')
        
        self.cursor.execute("SELECT channel_username FROM force_channels WHERE channel_username = ?", (channel_username,))
        if not self.cursor.fetchone():
            return False, f"Channel @{channel_username} not found!"
        
        try:
            self.cursor.execute("DELETE FROM force_channels WHERE channel_username = ?", (channel_username,))
            self.conn.commit()
            if self.cursor.rowcount > 0:
                return True, f"Channel @{channel_username} removed successfully!"
            else:
                return False, "Failed to remove channel!"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def get_config(self, key: str) -> Optional[str]:
        self.cursor.execute("SELECT value FROM config WHERE key = ?", (key,))
        row = self.cursor.fetchone()
        return row[0] if row else None

    def set_config(self, key: str, value: str) -> None:
        self.cursor.execute("INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)", (key, str(value)))
        self.conn.commit()
        if key in ['security_imports', 'security_patterns']:
            self.load_security_config()

    def get_user(self, user_id: int) -> Optional[tuple]:
        self.cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return self.cursor.fetchone()

    def get_user_by_id_or_username(self, search: str) -> List[tuple]:
        if str(search).isdigit():
            self.cursor.execute("SELECT * FROM users WHERE user_id = ?", (int(search),))
        else:
            self.cursor.execute("SELECT * FROM users WHERE username LIKE ? OR full_name LIKE ?", (f"%{search}%", f"%{search}%"))
        return self.cursor.fetchall()

    def get_all_users(self) -> List[tuple]:
        self.cursor.execute("SELECT * FROM users ORDER BY total_referrals DESC")
        return self.cursor.fetchall()

    def get_top_users(self, limit: int = 10) -> List[tuple]:
        self.cursor.execute("SELECT * FROM users ORDER BY total_referrals DESC LIMIT ?", (limit,))
        return self.cursor.fetchall()

    def add_user(self, user_id: int, full_name: str, username: str, photo_file_id: str, referred_by: int = None):
        joined_date = get_current_time().strftime("%Y-%m-%d %H:%M:%S")
        host_balance = float(self.get_config('free_limit') or FREE_HOST_LIMIT)
        
        self.cursor.execute('''
            INSERT OR IGNORE INTO users (user_id, full_name, username, photo_file_id, joined_date, host_balance, referred_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, full_name, username, photo_file_id, joined_date, host_balance, referred_by))
        self.conn.commit()
        
        referred = None
        bonus = None
        if referred_by and referred_by != user_id:
            bonus = float(self.get_config('ref_bonus') or REFERRAL_BONUS)
            self.add_host_balance(referred_by, bonus)
            self.update_referral_stats(referred_by, bonus)
            self.add_host_balance(user_id, bonus)
            referred = referred_by
        
        return self.cursor.rowcount > 0, referred, bonus

    def update_profile_photo(self, user_id: int, photo_file_id: str) -> None:
        self.cursor.execute("UPDATE users SET photo_file_id = ? WHERE user_id = ?", (photo_file_id, user_id))
        self.conn.commit()

    def update_username(self, user_id: int, username: str) -> None:
        self.cursor.execute("UPDATE users SET username = ? WHERE user_id = ?", (username, user_id))
        self.conn.commit()

    def get_host_balance(self, user_id: int) -> float:
        self.cursor.execute("SELECT host_balance FROM users WHERE user_id = ?", (user_id,))
        row = self.cursor.fetchone()
        return row[0] if row else 0

    def add_host_balance(self, user_id: int, amount: float) -> None:
        self.cursor.execute("UPDATE users SET host_balance = host_balance + ? WHERE user_id = ?", (amount, user_id))
        self.conn.commit()

    def cut_host_balance(self, user_id: int, amount: float) -> None:
        self.cursor.execute("UPDATE users SET host_balance = host_balance - ? WHERE user_id = ?", (amount, user_id))
        self.conn.commit()

    def increment_hosted_count(self, user_id: int) -> None:
        self.cursor.execute("UPDATE users SET hosted_count = hosted_count + 1, host_balance = host_balance - 1 WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def decrement_hosted_count(self, user_id: int) -> None:
        self.cursor.execute("UPDATE users SET hosted_count = hosted_count - 1, host_balance = host_balance + 1 WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def update_referral_stats(self, user_id: int, bonus: float) -> None:
        self.cursor.execute("UPDATE users SET total_referrals = total_referrals + 1, referral_income = referral_income + ? WHERE user_id = ?", (bonus, user_id))
        self.conn.commit()

    def ban_user(self, user_id: int) -> None:
        self.cursor.execute("UPDATE users SET is_banned = 1 WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def unban_user(self, user_id: int) -> None:
        self.cursor.execute("UPDATE users SET is_banned = 0 WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def mute_user(self, user_id: int) -> None:
        self.cursor.execute("UPDATE users SET is_muted = 1 WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def unmute_user(self, user_id: int) -> None:
        self.cursor.execute("UPDATE users SET is_muted = 0 WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def get_total_users(self) -> int:
        self.cursor.execute("SELECT COUNT(*) FROM users")
        return self.cursor.fetchone()[0]

    def get_user_name(self, user_id: int) -> str:
        user = self.get_user(user_id)
        if user:
            return user[2]  # full_name
        return str(user_id)

    def close(self):
        self.conn.close()

# ========== PROJECT DATABASE ==========
class Database:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_name TEXT UNIQUE,
                folder_path TEXT,
                main_file TEXT,
                process_pid INTEGER,
                status TEXT DEFAULT 'stopped',
                created_at TEXT,
                last_started TEXT,
                port INTEGER,
                user_id INTEGER
            )
        ''')
        self.conn.commit()

    def add_project(self, name: str, folder: str, main_file: str, pid: int, port: int, user_id: int) -> int:
        self.cursor.execute('''
            INSERT INTO projects (project_name, folder_path, main_file, process_pid, port, created_at, status, user_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (name, folder, main_file, pid, port, get_current_time().isoformat(), 'running', user_id))
        self.conn.commit()
        return self.cursor.lastrowid

    def get_all_projects(self) -> List[tuple]:
        self.cursor.execute("SELECT * FROM projects ORDER BY created_at DESC")
        return self.cursor.fetchall()

    def get_user_projects(self, user_id: int) -> List[tuple]:
        self.cursor.execute("SELECT * FROM projects WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
        return self.cursor.fetchall()

    def get_project(self, pid: int) -> Optional[tuple]:
        self.cursor.execute("SELECT * FROM projects WHERE id = ?", (pid,))
        return self.cursor.fetchone()

    def update_status(self, pid: int, status: str, process_pid: int = None) -> None:
        if process_pid is not None:
            self.cursor.execute("UPDATE projects SET status = ?, last_started = ?, process_pid = ? WHERE id = ?",
                                (status, get_current_time().isoformat(), process_pid, pid))
        else:
            self.cursor.execute("UPDATE projects SET status = ?, last_started = ? WHERE id = ?",
                                (status, get_current_time().isoformat(), pid))
        self.conn.commit()

    def update_project_main_file(self, pid: int, main_file: str) -> None:
        self.cursor.execute("UPDATE projects SET main_file = ? WHERE id = ?", (main_file, pid))
        self.conn.commit()

    def update_port(self, pid: int, port: int) -> None:
        self.cursor.execute("UPDATE projects SET port = ? WHERE id = ?", (port, pid))
        self.conn.commit()

    def delete_project(self, pid: int) -> None:
        self.cursor.execute("DELETE FROM projects WHERE id = ?", (pid,))
        self.conn.commit()

    def close(self):
        self.conn.close()

# ========== PROCESS MANAGER ==========
class ProcessManager:
    @staticmethod
    def is_running(pid: int) -> bool:
        if not pid:
            return False
        try:
            os.kill(pid, 0)
            return True
        except (ProcessLookupError, OSError):
            return False

    @staticmethod
    def install_requirements(folder: str) -> Tuple[bool, str]:
        req = Path(folder) / "requirements.txt"
        if req.exists():
            try:
                subprocess.run(["pip3", "install", "-r", str(req)], capture_output=True, timeout=120)
                return True, "OK"
            except Exception as e:
                return False, str(e)
        return True, "No requirements"

    @staticmethod
    def start_process(folder: str, main_file: str, name: str, port: int = None) -> Tuple[bool, Optional[int], str]:
        file_path = Path(folder) / main_file
        if not file_path.exists():
            return False, None, "Main file not found"

        ProcessManager.install_requirements(folder)

        cmd = ["python3", str(file_path)]
        env = os.environ.copy()
        if port:
            env["PORT"] = str(port)

        log_file = Path(folder) / "output.log"
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=open(log_file, 'a'),
                stderr=subprocess.STDOUT,
                env=env,
                cwd=str(folder),
                start_new_session=True,
                stdin=subprocess.DEVNULL
            )
            pid = proc.pid
            running_processes[name] = {"pid": pid, "folder": str(folder), "port": port}
            return True, pid, f"Started with PID {pid} on port {port}"
        except Exception as e:
            return False, None, str(e)

    @staticmethod
    def stop_process(name: str, pid: int) -> Tuple[bool, str]:
        try:
            os.kill(pid, signal.SIGTERM)
            time.sleep(1)
            if ProcessManager.is_running(pid):
                os.kill(pid, signal.SIGKILL)
            if name in running_processes:
                del running_processes[name]
            return True, "Stopped"
        except ProcessLookupError:
            if name in running_processes:
                del running_processes[name]
            return True, "Already stopped"
        except Exception as e:
            return False, str(e)

    @staticmethod
    def restart_process(folder: str, main_file: str, name: str, old_pid: int, port: int = None) -> Tuple[bool, Optional[int], str]:
        ProcessManager.stop_process(name, old_pid)
        return ProcessManager.start_process(folder, main_file, name, port)

    @staticmethod
    def get_logs(folder: str, lines: int = 50) -> str:
        log = Path(folder) / "output.log"
        if log.exists():
            try:
                with open(log, 'r') as f:
                    all_lines = f.readlines()
                    last = all_lines[-lines:] if len(all_lines) > lines else all_lines
                    return ''.join(last)
            except:
                return "Could not read log"
        return "No log file"

# ========== MAIN BOT ==========
class HostingBot:
    def __init__(self):
        self.db = Database()
        self.user_db = UserDatabase()
        self.pm = ProcessManager()
        self.user_sessions = {}
        self.admin_sessions = {}
        self.file_edit_sessions = {}
        self.security_bypass_sessions = {}
        self.broadcast_sessions = {}
        self.bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
        self.register_handlers()
        self.restore_projects()

    def check_force_join(self, user_id: int) -> Tuple[bool, Optional[str]]:
        channels = self.user_db.get_force_channels()
        for channel, is_private in channels:
            try:
                member = self.bot.get_chat_member(f"@{channel}", user_id)
                if member.status not in ['member', 'administrator', 'creator']:
                    return False, channel
            except:
                return False, channel
        return True, None

    def restore_projects(self):
        print("🔄 Restoring running projects...")
        for proj in self.db.get_all_projects():
            if len(proj) >= 10:
                pid, name, folder, main_file, proc_pid, status, _, _, port, _ = proj[:10]
                if status == "running":
                    if self.pm.is_running(proc_pid):
                        running_processes[name] = {"pid": proc_pid, "folder": folder, "port": port}
                        if port:
                            USED_PORTS.add(port)
                        print(f"✅ Adopted {name} (Port: {port})")
                    else:
                        if not port or is_port_in_use(port):
                            port = get_available_port()
                        ok, new_pid, msg = self.pm.start_process(folder, main_file, name, port)
                        if ok:
                            self.db.update_status(pid, "running", new_pid)
                            self.db.update_port(pid, port)
                            USED_PORTS.add(port)
                            print(f"✅ Restarted {name} (Port: {port})")
                        else:
                            self.db.update_status(pid, "stopped")
        print(f"🎉 Restore complete. Used ports: {list(USED_PORTS)}")

    def get_main_menu(self, is_admin: bool = False) -> InlineKeyboardMarkup:
        kb = InlineKeyboardMarkup(row_width=2)
        buttons = [
            InlineKeyboardButton("📤 Upload Bot", callback_data="upload"),
            InlineKeyboardButton("📋 My Projects", callback_data="list"),
            InlineKeyboardButton("🟢 Running", callback_data="running"),
            InlineKeyboardButton("🔴 Stopped", callback_data="stopped"),
            InlineKeyboardButton("👤 Profile", callback_data="profile"),
            InlineKeyboardButton("👥 Referral", callback_data="referral"),
            InlineKeyboardButton("❓ FAQ", callback_data="faq"),
            InlineKeyboardButton("💰 Balance", callback_data="balance")
        ]
        if is_admin:
            buttons.append(InlineKeyboardButton("🛠 Admin Panel", callback_data="admin_panel"))
        kb.add(*buttons)
        return kb

    def get_disk_usage(self) -> str:
        try:
            usage = psutil.disk_usage('/')
            total = usage.total / (1024**3)
            used = usage.used / (1024**3)
            free = usage.free / (1024**3)
            percent = usage.percent
            disk_io = psutil.disk_io_counters()
            
            text = f"""💾 <b>DISK USAGE</b>
━━━━━━━━━━━━━━━━━━━━━━━━

📊 <b>Storage Overview</b>
├ 💿 Total: <code>{total:.2f} GB</code>
├ 📁 Used: <code>{used:.2f} GB</code>
├ 📂 Free: <code>{free:.2f} GB</code>
└ 📈 Used: <b>{percent}%</b>

{'█' * int(percent/5)}{'░' * (20 - int(percent/5))}

━━━━━━━━━━━━━━━━━━━━━━━━
📤 <b>Disk Activity</b>
├ Read: <code>{disk_io.read_bytes / (1024**3):.2f} GB</code>
└ Write: <code>{disk_io.write_bytes / (1024**3):.2f} GB</code>

━━━━━━━━━━━━━━━━━━━━━━━━
📁 <b>Project Storage</b>
├ Hosted Bots: <code>{len(self.db.get_all_projects())}</code>
└ Total Size: <code>{self.get_projects_size():.2f} MB</code>"""
            return text
        except Exception as e:
            return f"❌ Cannot get disk info: {str(e)}"
    
    def get_projects_size(self) -> float:
        total = 0
        for proj in self.db.get_all_projects():
            if len(proj) >= 3:
                folder = Path(proj[2])
                if folder.exists():
                    for f in folder.rglob("*"):
                        if f.is_file():
                            total += f.stat().st_size
        return total / (1024**2)

    def get_server_stats(self) -> str:
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            cpu_freq = psutil.cpu_freq()
            ram = psutil.virtual_memory()
            ram_total = ram.total / (1024**3)
            ram_used = ram.used / (1024**3)
            ram_free = ram.available / (1024**3)
            ram_percent = ram.percent
            net = psutil.net_io_counters()
            net_sent = net.bytes_sent / (1024**2)
            net_recv = net.bytes_recv / (1024**2)
            load_avg = os.getloadavg() if hasattr(os, 'getloadavg') else (0, 0, 0)
            process_count = len(psutil.pids())
            
            used_ports = get_all_used_ports()
            port_info = ", ".join(str(p) for p in sorted(used_ports)[:15])
            if len(used_ports) > 15:
                port_info += f" ... (+{len(used_ports)-15})"
            
            text = f"""⚡ <b>SERVER PERFORMANCE</b>
━━━━━━━━━━━━━━━━━━━━━━

<b>🖥️ CPU</b>
├ Usage: <b>{cpu_percent}%</b>
├ Cores: <code>{cpu_count}</code>
├ Frequency: <code>{cpu_freq.current:.0f} MHz</code>
└ Load: {load_avg[0]:.2f} / {load_avg[1]:.2f} / {load_avg[2]:.2f}

{'█' * int(cpu_percent/5)}{'░' * (20 - int(cpu_percent/5))}

━━━━━━━━━━━━━━━━━━━━━━
<b>💾 RAM</b>
├ Total: <code>{ram_total:.2f} GB</code>
├ Used: <code>{ram_used:.2f} GB</code>
├ Free: <code>{ram_free:.2f} GB</code>
└ Usage: <b>{ram_percent}%</b>

{'█' * int(ram_percent/5)}{'░' * (20 - int(ram_percent/5))}

━━━━━━━━━━━━━━━━━━━━━━
<b>🌐 NETWORK</b>
├ Total Sent: <code>{net_sent:.2f} MB</code>
├ Total Received: <code>{net_recv:.2f} MB</code>
└ Active Processes: <code>{process_count}</code>

━━━━━━━━━━━━━━━━━━━━━━
<b>🔌 USED PORTS</b>
└ {port_info if port_info else 'None'}

━━━━━━━━━━━━━━━━━━━━━━
<b>🤖 BOT STATUS</b>
├ Running Bots: <code>{len([p for p in self.db.get_all_projects() if p[5] == 'running'])}</code>
├ Total Bots: <code>{len(self.db.get_all_projects())}</code>
└ Users: <code>{self.user_db.get_total_users()}</code>"""
            return text
        except Exception as e:
            return f"❌ Cannot get server stats: {str(e)}"

    def send_ref_notification(self, user_id: int, bonus: float, referrer_id: int):
        text = f"""🎉 <b>Referral Bonus Received!</b> 🎉

┌─────────────────
│ Someone joined using your referral link!
├─────────────────
│ 💰 <b>Bonus:</b> +{bonus} Host balance
│ 📊 <b>Current Balance:</b> {self.user_db.get_host_balance(user_id)} Host
└─────────────────

✨ Keep sharing your referral link to earn more!"""
        try:
            self.bot.send_message(user_id, text, parse_mode='HTML')
        except:
            pass

    # ========== CHANNEL TYPE CALLBACK (Moved to class method) ==========
    def channel_type_callback(self, call):
        uid = call.from_user.id
        if uid not in self.admin_sessions or self.admin_sessions[uid].get("action") != "add_channel_confirm":
            self.bot.answer_callback_query(call.id, "❌ Session expired!")
            return
        
        is_private = 1 if call.data == "channel_private" else 0
        channel = self.admin_sessions[uid].get("channel")
        
        success, message = self.user_db.add_force_channel(channel, uid, is_private)
        self.bot.answer_callback_query(call.id, message)
        
        if success:
            kb = InlineKeyboardMarkup()
            kb.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
            self.bot.edit_message_text(
                f"✅ {message}\n\n"
                f"📢 Channel: @{channel}\n"
                f"🔒 Type: {'Private' if is_private else 'Public'}",
                call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML'
            )
        else:
            self.bot.edit_message_text(
                f"❌ {message}",
                call.message.chat.id, call.message.message_id, parse_mode='HTML'
            )
        
        del self.admin_sessions[uid]

    # ========== REGISTER ALL HANDLERS ==========
    def register_handlers(self):
        
        @self.bot.message_handler(commands=['start'])
        def start(msg):
            user_id = msg.from_user.id
            
            joined, failed_channel = self.check_force_join(user_id)
            if not joined:
                channels = self.user_db.get_force_channels()
                kb = InlineKeyboardMarkup(row_width=1)
                for ch, _ in channels:
                    kb.add(InlineKeyboardButton(f"📢 Join @{ch}", url=f"https://t.me/{ch}"))
                kb.add(InlineKeyboardButton("🔄 Check Again", callback_data="check_join"))
                self.bot.reply_to(msg, f"⚠️ <b>Please join our channel first!</b>\n\nAfter joining, click the button below.", 
                                 reply_markup=kb, parse_mode='HTML')
                return
            
            referrer_id = None
            if msg.text and len(msg.text.split()) > 1:
                try:
                    referrer_id = int(msg.text.split()[1])
                    if referrer_id == user_id:
                        referrer_id = None
                except:
                    pass
            
            user = self.user_db.get_user(user_id)
            if not user:
                photo_file_id = None
                try:
                    photos = self.bot.get_user_profile_photos(user_id, limit=1)
                    if photos.total_count > 0:
                        photo_file_id = photos.photos[0][-1].file_id
                except:
                    pass
                
                result, referred, bonus = self.user_db.add_user(
                    user_id, 
                    msg.from_user.first_name or "User",
                    msg.from_user.username,
                    photo_file_id,
                    referrer_id
                )
                
                if referred and bonus:
                    self.send_ref_notification(referred, bonus, user_id)
                    text = f"""🎁 <b>Welcome Bonus!</b> 🎁

┌─────────────────
│ Thanks for joining through referral!
├─────────────────
│ 💰 <b>Bonus:</b> +{bonus} Host balance
│ 👤 <b>Referred by:</b> <code>{referred}</code>
│ 📊 <b>Current Balance:</b> {self.user_db.get_host_balance(user_id)} Host
└─────────────────

🚀 Start hosting your bots now!"""
                    try:
                        self.bot.send_message(user_id, text, parse_mode='HTML')
                    except:
                        pass
            elif user and user[3] != msg.from_user.username:
                self.user_db.update_username(user_id, msg.from_user.username)
            
            user = self.user_db.get_user(user_id)
            if user and user[11] == 1:
                self.bot.reply_to(msg, "⛔ <b>You are banned from using this bot!</b>\nContact admin for assistance.", parse_mode='HTML')
                return
            
            is_admin = self.user_db.is_admin(user_id)
            text = f"""🚀 <b>BOT HOSTING PANEL</b> 🚀

╔═══════◇◆◇═══════╗
║✨ Welcome to the ultimate
║      bot hosting solution!
║📤 Upload your Python bot 
║      and host it instantly
║💰 Earn host Balance
║      through referrals
╚═══════◇◆◇═══════╝

<b>📊 Your Status:</b>
├ 💰 Balance: <code>{user[6] if user else FREE_HOST_LIMIT}</code> Host
├ 🏪 Hosted: <code>{user[7] if user else 0}</code> Bots
└ 👥 Referrals: <code>{user[8] if user else 0}</code>

<i>Click a button below to get started!</i>"""
            
            self.bot.reply_to(msg, text, reply_markup=self.get_main_menu(is_admin), parse_mode='HTML')

        @self.bot.message_handler(commands=['disk'])
        def disk_cmd(msg):
            user_id = msg.from_user.id
            user = self.user_db.get_user(user_id)
            if user and user[11] == 1:
                self.bot.reply_to(msg, "⛔ You are banned!", parse_mode='HTML')
                return
            text = self.get_disk_usage()
            kb = InlineKeyboardMarkup()
            kb.add(InlineKeyboardButton("🔙 Back to Menu", callback_data="back"))
            self.bot.reply_to(msg, text, reply_markup=kb, parse_mode='HTML')

        @self.bot.message_handler(commands=['speed'])
        def speed_cmd(msg):
            user_id = msg.from_user.id
            user = self.user_db.get_user(user_id)
            if user and user[11] == 1:
                self.bot.reply_to(msg, "⛔ You are banned!", parse_mode='HTML')
                return
            text = self.get_server_stats()
            kb = InlineKeyboardMarkup()
            kb.add(InlineKeyboardButton("🔙 Back to Menu", callback_data="back"))
            self.bot.reply_to(msg, text, reply_markup=kb, parse_mode='HTML')

        # ========== CANCEL COMMAND ==========
        @self.bot.message_handler(commands=['cancel'])
        def cancel_cmd(msg):
            uid = msg.from_user.id
            if uid in self.admin_sessions:
                del self.admin_sessions[uid]
            if uid in self.broadcast_sessions:
                del self.broadcast_sessions[uid]
            if uid in self.user_sessions:
                del self.user_sessions[uid]
            if uid in self.file_edit_sessions:
                del self.file_edit_sessions[uid]
            self.bot.reply_to(msg, "✅ <b>Operation cancelled!</b>", parse_mode='HTML')

        # ========== CALLBACK HANDLER ==========
        @self.bot.callback_query_handler(func=lambda call: True)
        def callback(call):
            if call.data == "check_join":
                joined, _ = self.check_force_join(call.from_user.id)
                if joined:
                    start(call.message)
                else:
                    self.bot.answer_callback_query(call.id, "❌ Still not joined all channels!", show_alert=True)
                return
            
            # ========== BROADCAST CONFIRMATION BUTTONS ==========
            if call.data == "broadcast_confirm_send":
                uid = call.from_user.id
                if uid in self.admin_sessions and self.admin_sessions[uid].get("action") == "broadcast_confirm":
                    if uid in self.broadcast_sessions:
                        broadcast_msg = self.broadcast_sessions[uid]
                        self.send_broadcast(call.message, broadcast_msg["message"])
                        del self.broadcast_sessions[uid]
                    del self.admin_sessions[uid]
                    self.bot.answer_callback_query(call.id, "✅ Broadcast sent!")
                return
            
            if call.data == "broadcast_confirm_cancel":
                uid = call.from_user.id
                if uid in self.broadcast_sessions:
                    del self.broadcast_sessions[uid]
                if uid in self.admin_sessions:
                    del self.admin_sessions[uid]
                self.bot.answer_callback_query(call.id, "❌ Broadcast cancelled!")
                self.admin_panel(call)
                return
            
            # ========== MESSAGE USER CONFIRMATION BUTTONS ==========
            if call.data == "msg_confirm_send":
                uid = call.from_user.id
                if uid in self.admin_sessions and self.admin_sessions[uid].get("action") == "msg_confirm":
                    target_id = self.admin_sessions[uid].get("target_id")
                    content = self.admin_sessions[uid].get("msg_content")
                    
                    # Get user name for display
                    user_name = self.user_db.get_user_name(target_id)
                    
                    try:
                        if content.text:
                            self.bot.send_message(target_id, content.text, parse_mode='HTML')
                        elif content.photo:
                            caption = content.caption or ""
                            self.bot.send_photo(target_id, content.photo[-1].file_id, caption=caption, parse_mode='HTML')
                        elif content.video:
                            caption = content.caption or ""
                            self.bot.send_video(target_id, content.video.file_id, caption=caption, parse_mode='HTML')
                        elif content.document:
                            caption = content.caption or ""
                            self.bot.send_document(target_id, content.document.file_id, caption=caption, parse_mode='HTML')
                        elif content.audio:
                            caption = content.caption or ""
                            self.bot.send_audio(target_id, content.audio.file_id, caption=caption, parse_mode='HTML')
                        elif content.voice:
                            caption = content.caption or ""
                            self.bot.send_voice(target_id, content.voice.file_id, caption=caption, parse_mode='HTML')
                        elif content.animation:
                            caption = content.caption or ""
                            self.bot.send_animation(target_id, content.animation.file_id, caption=caption, parse_mode='HTML')
                        elif content.sticker:
                            self.bot.send_sticker(target_id, content.sticker.file_id)
                        elif content.location:
                            self.bot.send_location(target_id, content.location.latitude, content.location.longitude)
                        elif content.poll:
                            self.bot.send_poll(target_id, content.poll.question, [opt.text for opt in content.poll.options])
                        
                        # Show user name instead of just ID
                        self.bot.edit_message_text(
                            f"✅ <b>Message sent to</b> <code>{user_name}</code> (<code>{target_id}</code>)!",
                            call.message.chat.id, call.message.message_id, parse_mode='HTML'
                        )
                    except Exception as e:
                        self.bot.edit_message_text(
                            f"❌ <b>Failed to send:</b> <code>{str(e)[:100]}</code>",
                            call.message.chat.id, call.message.message_id, parse_mode='HTML'
                        )
                    
                    del self.admin_sessions[uid]
                return
            
            if call.data == "msg_confirm_cancel":
                uid = call.from_user.id
                if uid in self.admin_sessions:
                    del self.admin_sessions[uid]
                self.bot.answer_callback_query(call.id, "❌ Message cancelled!")
                self.admin_panel(call)
                return
            
            # ========== CHANNEL CONFIRMATION ==========
            if call.data.startswith("channel_private") or call.data.startswith("channel_public"):
                self.channel_type_callback(call)
                return
            
            if call.data == "profile":
                self.show_profile(call)
            elif call.data == "referral":
                self.show_referral(call)
            elif call.data == "faq":
                self.show_faq(call)
            elif call.data == "balance":
                self.show_balance(call)
            elif call.data == "admin_panel":
                if not self.user_db.is_admin(call.from_user.id):
                    self.bot.answer_callback_query(call.id, "⛔ Unauthorized access!")
                    return
                self.admin_panel(call)
            elif call.data == "upload":
                self.user_sessions[call.from_user.id] = {"step": "waiting_file"}
                self.bot.edit_message_text("📁 <b>Upload Bot</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\nSend your <code>.py</code> or <code>.zip</code> file to upload.\n\n⚠️ Security scanning will be performed before deployment.\n\n📌 <b>Process:</b>\n1️⃣ Send your code file\n2️⃣ Send requirements.txt (or type 'skip')\n3️⃣ Give a project name", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "list":
                self.show_list(call, "all")
            elif call.data == "running":
                self.show_list(call, "running")
            elif call.data == "stopped":
                self.show_list(call, "stopped")
            elif call.data.startswith("view_"):
                self.show_details(call, int(call.data.split("_")[1]))
            elif call.data.startswith("start_"):
                self.start_project(call, int(call.data.split("_")[1]))
            elif call.data.startswith("stop_"):
                self.stop_project(call, int(call.data.split("_")[1]))
            elif call.data.startswith("restart_"):
                self.restart_project(call, int(call.data.split("_")[1]))
            elif call.data.startswith("logs_"):
                self.show_logs(call, int(call.data.split("_")[1]))
            
            # ========== DELETE HANDLERS ==========
            elif call.data.startswith("delete_file_"):
                try:
                    parts = call.data.split("_")
                    project_id = int(parts[2])
                    filename = "_".join(parts[3:])
                    if filename.endswith('.txt'):
                        self.bot.answer_callback_query(call.id, "⚠️ Cannot delete .txt files!", show_alert=True)
                        return
                    self.delete_file_prompt(call, project_id, filename)
                except ValueError:
                    self.bot.answer_callback_query(call.id, "❌ Invalid file format!")
                except Exception as e:
                    self.bot.answer_callback_query(call.id, f"❌ Error: {str(e)[:50]}")
            
            elif call.data.startswith("admin_delete_file_"):
                try:
                    parts = call.data.split("_")
                    project_id = int(parts[3])
                    filename = "_".join(parts[4:])
                    if filename.endswith('.txt'):
                        self.bot.answer_callback_query(call.id, "⚠️ Cannot delete .txt files!", show_alert=True)
                        return
                    self.delete_file_prompt(call, project_id, filename)
                except ValueError:
                    self.bot.answer_callback_query(call.id, "❌ Invalid file format!")
                except Exception as e:
                    self.bot.answer_callback_query(call.id, f"❌ Error: {str(e)[:50]}")
            
            elif call.data.startswith("delete_"):
                try:
                    project_id = int(call.data.split("_")[1])
                    self.delete_project(call, project_id)
                except ValueError:
                    self.bot.answer_callback_query(call.id, "❌ Invalid project ID!")
                except Exception as e:
                    self.bot.answer_callback_query(call.id, f"❌ Error: {str(e)[:50]}")
            
            elif call.data.startswith("download_project_"):
                self.download_project_zip(call, int(call.data.split("_")[2]))
            elif call.data.startswith("edit_files_"):
                self.show_project_files(call, int(call.data.split("_")[2]))
            elif call.data.startswith("more_view_"):
                self.more_view_files(call, int(call.data.split("_")[2]))
            elif call.data.startswith("admin_more_view_"):
                self.admin_more_view_files(call, int(call.data.split("_")[3]))
            elif call.data.startswith("download_single_file_"):
                parts = call.data.split("_")
                self.download_single_file(call, int(parts[3]), "_".join(parts[4:]))
            elif call.data.startswith("admin_download_single_"):
                parts = call.data.split("_")
                self.download_single_file(call, int(parts[3]), "_".join(parts[4:]))
            elif call.data.startswith("admin_view_"):
                self.admin_show_details(call, int(call.data.split("_")[2]))
            elif call.data.startswith("admin_edit_files_"):
                self.admin_show_project_files(call, int(call.data.split("_")[3]))
            elif call.data.startswith("admin_download_zip_"):
                self.download_project_zip(call, int(call.data.split("_")[3]))
            elif call.data.startswith("edit_file_"):
                parts = call.data.split("_")
                self.edit_file_content(call, int(parts[2]), "_".join(parts[3:]))
            elif call.data.startswith("admin_edit_file_"):
                parts = call.data.split("_")
                self.edit_file_content(call, int(parts[3]), "_".join(parts[4:]))
            elif call.data.startswith("add_file_"):
                self.file_edit_sessions[call.from_user.id] = {"action": "add_file", "project_id": int(call.data.split("_")[2])}
                self.bot.edit_message_text("📝 <b>Create new file</b>\n\nSend the file name (e.g., <code>newfile.py</code>):\n\n<i>⚠️ Only .py files can be added</i>", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data.startswith("set_main_"):
                parts = call.data.split("_")
                self.set_main_file(call, int(parts[2]), "_".join(parts[3:]))
            elif call.data.startswith("resend_project_"):
                self.file_edit_sessions[call.from_user.id] = {"action": "resend_project", "project_id": int(call.data.split("_")[2])}
                self.bot.edit_message_text("📁 <b>Replace project files</b>\n\nSend the new <code>.py</code> or <code>.zip</code> file to replace the project:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "back" or call.data == "back_admin":
                start(call.message)
            elif call.data.startswith("user_details_"):
                self.user_details_menu(call, call.data.split("_")[2])
            elif call.data == "admin_stats":
                self.admin_stats(call)
            elif call.data == "admin_export_stats":
                self.export_stats(call)
            elif call.data == "admin_config":
                self.admin_config(call)
            elif call.data == "admin_toggle_security":
                current = self.user_db.get_config('security_enabled')
                new = "false" if current == "true" else "true"
                self.user_db.set_config('security_enabled', new)
                self.bot.answer_callback_query(call.id, f"Security checker {'ENABLED' if new=='true' else 'DISABLED'}")
                self.admin_config(call)
            elif call.data == "admin_bot_db":
                self.admin_download_dbs(call)
            elif call.data == "admin_hosted_db":
                self.admin_list_projects_for_download(call)
            elif call.data == "admin_user_details":
                self.admin_sessions[call.from_user.id] = {"action": "search_user"}
                self.bot.edit_message_text("🔍 <b>Search User</b>\n\nSend User ID, Username, or Full Name:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_add_host":
                self.admin_sessions[call.from_user.id] = {"action": "add_host"}
                self.bot.edit_message_text("➕ <b>Add Host Balance</b>\n\nSend format: <code>user_id amount</code>\nExample: <code>123456789 5</code>", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_cut_host":
                self.admin_sessions[call.from_user.id] = {"action": "cut_host"}
                self.bot.edit_message_text("➖ <b>Cut Host Balance</b>\n\nSend format: <code>user_id amount</code>\nExample: <code>123456789 2</code>", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data.startswith("admin_addhostuser_"):
                target = int(call.data.split("_")[2])
                self.admin_sessions[call.from_user.id] = {"action": "add_host_target", "target_id": target}
                self.bot.edit_message_text(f"💰 <b>Add Host Balance to user {target}</b>\nSend amount:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data.startswith("admin_cuthostuser_"):
                target = int(call.data.split("_")[2])
                self.admin_sessions[call.from_user.id] = {"action": "cut_host_target", "target_id": target}
                self.bot.edit_message_text(f"💰 <b>Cut Host Balance from user {target}</b>\nSend amount:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data.startswith("admin_banuser_"):
                target = int(call.data.split("_")[2])
                self.user_db.ban_user(target)
                self.bot.answer_callback_query(call.id, f"User {target} banned")
                self.user_details_menu(call, str(target))
            elif call.data.startswith("admin_unbanuser_"):
                target = int(call.data.split("_")[2])
                self.user_db.unban_user(target)
                self.bot.answer_callback_query(call.id, f"User {target} unbanned")
                self.user_details_menu(call, str(target))
            elif call.data.startswith("admin_muteuser_"):
                target = int(call.data.split("_")[2])
                self.user_db.mute_user(target)
                self.bot.answer_callback_query(call.id, f"User {target} muted")
                self.user_details_menu(call, str(target))
            elif call.data.startswith("admin_unmuteuser_"):
                target = int(call.data.split("_")[2])
                self.user_db.unmute_user(target)
                self.bot.answer_callback_query(call.id, f"User {target} unmuted")
                self.user_details_menu(call, str(target))
            elif call.data.startswith("admin_msguser_"):
                target = int(call.data.split("_")[2])
                self.admin_sessions[call.from_user.id] = {"action": "msg_user", "target_id": target}
                self.bot.edit_message_text(f"💬 <b>Message User</b>\n\nSend your message now (text, photo, video, etc. with HTML support):\n\n<i>You can send any media with caption</i>", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_ban":
                self.admin_sessions[call.from_user.id] = {"action": "ban"}
                self.bot.edit_message_text("⛔ <b>Ban User</b>\n\nSend User ID to ban:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_unban":
                self.admin_sessions[call.from_user.id] = {"action": "unban"}
                self.bot.edit_message_text("🔐 <b>Unban User</b>\n\nSend User ID to unban:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_mute":
                self.admin_sessions[call.from_user.id] = {"action": "mute"}
                self.bot.edit_message_text("🔕 <b>Mute User</b>\n\nSend User ID to mute:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_unmute":
                self.admin_sessions[call.from_user.id] = {"action": "unmute"}
                self.bot.edit_message_text("🔊 <b>Unmute User</b>\n\nSend User ID to unmute:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_msg_user":
                self.admin_sessions[call.from_user.id] = {"action": "msg_user_prompt"}
                self.bot.edit_message_text("💬 <b>Message User</b>\n\nSend User ID:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_broadcast":
                self.admin_sessions[call.from_user.id] = {"action": "broadcast_prompt"}
                self.bot.edit_message_text("📢 <b>Broadcast Message</b>\n\nSend the message/media to broadcast to all users:\n\n<i>Supports: Text, Photos, Videos, Documents, Audio, Voice, Poll with HTML captions</i>\n\nTo cancel, send /cancel", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_add_admin":
                self.admin_sessions[call.from_user.id] = {"action": "add_admin"}
                self.bot.edit_message_text("👑 <b>Add Admin</b>\n\nSend User ID to add as admin:\n\n<i>User must have started the bot first</i>", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_remove_admin":
                self.admin_sessions[call.from_user.id] = {"action": "remove_admin"}
                self.bot.edit_message_text("👑 <b>Remove Admin</b>\n\nSend User ID to remove from admin:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_list_admins":
                self.admin_list_admins(call)
            elif call.data == "admin_add_channel":
                self.admin_sessions[call.from_user.id] = {"action": "add_channel"}
                self.bot.edit_message_text("📢 <b>Add Force Join Channel/Group</b>\n\nSend channel/group:\n• Private: <code>+123456789</code> or <code>+channel_id</code>\n• Public: <code>@channel</code> or <code>https://t.me/channel</code>\n\n<i>Examples:</i>\n<code>@MyChannel</code>\n<code>https://t.me/MyChannel</code>\n<code>+1234567890</code>", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_remove_channel":
                self.admin_sessions[call.from_user.id] = {"action": "remove_channel"}
                self.bot.edit_message_text("📢 <b>Remove Force Join Channel/Group</b>\n\nSend channel/group username to remove:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_list_channels":
                self.admin_list_channels(call)
            elif call.data == "admin_set_ref_bonus":
                self.admin_sessions[call.from_user.id] = {"action": "set_ref_bonus"}
                self.bot.edit_message_text("💰 <b>Set Referral Bonus</b>\n\nSend new referral bonus amount:\nExample: <code>0.5</code> (means 0.5 Host)", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_set_free_limit":
                self.admin_sessions[call.from_user.id] = {"action": "set_free_limit"}
                self.bot.edit_message_text("🎁 <b>Set Free Host Limit</b>\n\nSend new free host limit for new users:\nExample: <code>3</code>", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_edit_faq":
                self.admin_sessions[call.from_user.id] = {"action": "add_faq"}
                self.bot.edit_message_text("❓ <b>Edit FAQ</b>\n\nSend the new FAQ content:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_projects_next":
                uid = call.from_user.id
                if uid in self.admin_sessions and "projects_page" in self.admin_sessions[uid]:
                    self.admin_sessions[uid]["projects_page"] = self.admin_sessions[uid].get("projects_page", 0) + 1
                    self._show_projects_page(call, uid)
            elif call.data == "admin_projects_prev":
                uid = call.from_user.id
                if uid in self.admin_sessions and "projects_page" in self.admin_sessions[uid]:
                    self.admin_sessions[uid]["projects_page"] = max(0, self.admin_sessions[uid].get("projects_page", 0) - 1)
                    self._show_projects_page(call, uid)
            elif call.data == "admin_search_pid":
                self.admin_sessions[call.from_user.id] = {"action": "search_project_pid"}
                self.bot.edit_message_text("🔍 <b>Search by Project ID</b>\n\nSend Project ID:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_search_port":
                self.admin_sessions[call.from_user.id] = {"action": "search_project_port"}
                self.bot.edit_message_text("🔍 <b>Search by Port</b>\n\nSend Port Number:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_search_uid":
                self.admin_sessions[call.from_user.id] = {"action": "search_project_uid"}
                self.bot.edit_message_text("🔍 <b>Search by User ID</b>\n\nSend User ID:", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_security_settings":
                self.admin_security_settings(call)
            elif call.data == "admin_security_reset":
                SecurityChecker.reset_to_defaults()
                self.user_db.set_config('security_imports', ','.join(SecurityChecker.DEFAULT_DANGEROUS_IMPORTS))
                self.user_db.set_config('security_patterns', json.dumps(SecurityChecker.DEFAULT_DANGEROUS_PATTERNS))
                self.bot.answer_callback_query(call.id, "✅ Security settings reset to defaults!")
                self.admin_security_settings(call)
            elif call.data == "admin_add_import":
                self.admin_sessions[call.from_user.id] = {"action": "add_import"}
                self.bot.edit_message_text("➕ <b>Add Dangerous Import</b>\n\nSend import name to add (e.g., <code>requests</code>):", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data.startswith("admin_remove_import_"):
                import_name = call.data.split("_")[3]
                SecurityChecker.remove_import(import_name)
                self.user_db.set_config('security_imports', ','.join(SecurityChecker.DANGEROUS_IMPORTS))
                self.bot.answer_callback_query(call.id, f"✅ Removed: {import_name}")
                self.admin_security_settings(call)
            elif call.data == "admin_add_pattern":
                self.admin_sessions[call.from_user.id] = {"action": "add_pattern_step1"}
                self.bot.edit_message_text("➕ <b>Add Dangerous Pattern</b>\n\nStep 1: Send the regex pattern (e.g., <code>os\\.system\\s*\\(</code>):", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data.startswith("admin_remove_pattern_"):
                index = int(call.data.split("_")[3])
                SecurityChecker.remove_pattern(index)
                self.user_db.set_config('security_patterns', json.dumps(SecurityChecker.DANGEROUS_PATTERNS))
                self.bot.answer_callback_query(call.id, f"✅ Pattern removed!")
                self.admin_security_settings(call)
            elif call.data == "admin_ports":
                self.admin_show_ports(call)
            elif call.data == "admin_set_password":
                self.admin_sessions[call.from_user.id] = {"action": "set_admin_password"}
                self.bot.edit_message_text("🔑 <b>Set Admin Security Password</b>\n\nSend new password:\n\n<i>This password will be used to bypass security checks when uploading bots.</i>", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_security_bypass":
                self.admin_sessions[call.from_user.id] = {"action": "security_bypass"}
                self.bot.edit_message_text("🔓 <b>Security Bypass</b>\n\nEnter admin password to bypass security for this upload:\n\n<i>Password can be set in Security Settings</i>\n\nTo cancel, send /cancel", 
                                           call.message.chat.id, call.message.message_id, parse_mode='HTML')
            elif call.data == "admin_broadcast_back":
                if call.from_user.id in self.broadcast_sessions:
                    del self.broadcast_sessions[call.from_user.id]
                self.bot.answer_callback_query(call.id, "✅ Broadcast cancelled!")
                self.admin_panel(call)
            elif call.data == "admin_msg_back":
                if call.from_user.id in self.admin_sessions:
                    if "target_id" in self.admin_sessions[call.from_user.id]:
                        del self.admin_sessions[call.from_user.id]["target_id"]
                self.bot.answer_callback_query(call.id, "✅ Message cancelled!")
                self.admin_panel(call)
            elif call.data == "none":
                self.bot.answer_callback_query(call.id, "🔍 Use search buttons below")
            else:
                self.bot.answer_callback_query(call.id, "❌ Unknown action")

        # ========== SECURITY PATTERN HANDLER ==========
        @self.bot.message_handler(func=lambda m: m.from_user.id in self.admin_sessions and self.admin_sessions[m.from_user.id].get("action") == "add_pattern_step1")
        def handle_add_pattern_step1(msg):
            uid = msg.from_user.id
            pattern = msg.text.strip()
            self.admin_sessions[uid] = {"action": "add_pattern_step2", "pattern": pattern}
            self.bot.reply_to(msg, "📝 <b>Step 2: Send description for this pattern</b>\n(e.g., <code>os.system() execution</code>):", parse_mode='HTML')

        @self.bot.message_handler(func=lambda m: m.from_user.id in self.admin_sessions and self.admin_sessions[m.from_user.id].get("action") == "add_pattern_step2")
        def handle_add_pattern_step2(msg):
            uid = msg.from_user.id
            description = msg.text.strip()
            pattern = self.admin_sessions[uid].get("pattern")
            SecurityChecker.add_pattern(pattern, description)
            self.user_db.set_config('security_patterns', json.dumps(SecurityChecker.DANGEROUS_PATTERNS))
            self.bot.reply_to(msg, f"✅ Pattern added successfully!\n\n🔍 Pattern: <code>{pattern}</code>\n📝 Description: {description}", parse_mode='HTML')
            del self.admin_sessions[uid]

        # ========== ADD IMPORT HANDLER ==========
        @self.bot.message_handler(func=lambda m: m.from_user.id in self.admin_sessions and self.admin_sessions[m.from_user.id].get("action") == "add_import")
        def handle_add_import(msg):
            uid = msg.from_user.id
            import_name = msg.text.strip()
            SecurityChecker.add_import(import_name)
            self.user_db.set_config('security_imports', ','.join(SecurityChecker.DANGEROUS_IMPORTS))
            self.bot.reply_to(msg, f"✅ Added dangerous import: <code>{import_name}</code>", parse_mode='HTML')
            del self.admin_sessions[uid]

        # ========== SET ADMIN PASSWORD ==========
        @self.bot.message_handler(func=lambda m: m.from_user.id in self.admin_sessions and self.admin_sessions[m.from_user.id].get("action") == "set_admin_password")
        def handle_set_admin_password(msg):
            uid = msg.from_user.id
            password = msg.text.strip()
            if len(password) < 4:
                self.bot.reply_to(msg, "❌ Password must be at least 4 characters long!", parse_mode='HTML')
                return
            self.user_db.set_config('admin_password', password)
            self.bot.reply_to(msg, f"✅ Admin password set successfully!\n\n🔑 New Password: <code>{password}</code>\n\n<i>Use this password to bypass security checks</i>", parse_mode='HTML')
            del self.admin_sessions[uid]

        # ========== SECURITY BYPASS HANDLER ==========
        @self.bot.message_handler(func=lambda m: m.from_user.id in self.admin_sessions and self.admin_sessions[m.from_user.id].get("action") == "security_bypass")
        def handle_security_bypass(msg):
            uid = msg.from_user.id
            password = msg.text.strip()
            stored_password = self.user_db.get_config('admin_password') or ADMIN_SECURITY_PASSWORD
            
            if password == stored_password:
                self.security_bypass_sessions[uid] = True
                self.bot.reply_to(msg, "✅ <b>Security bypass activated!</b>\n\nYou can now upload files without security scanning.\n\n⚠️ <b>Warning:</b> Use this carefully, you are responsible for any uploaded code!", parse_mode='HTML')
            else:
                self.bot.reply_to(msg, "❌ <b>Invalid password!</b>\n\nPlease try again or contact admin.", parse_mode='HTML')
            
            del self.admin_sessions[uid]

        # ========== BROADCAST HANDLER ==========
        @self.bot.message_handler(func=lambda m: m.from_user.id in self.admin_sessions and self.admin_sessions[m.from_user.id].get("action") == "broadcast_prompt")
        def handle_broadcast(msg):
            uid = msg.from_user.id
            
            self.broadcast_sessions[uid] = {"message": msg}
            
            kb = InlineKeyboardMarkup(row_width=2)
            kb.add(
                InlineKeyboardButton("✅ Send Broadcast", callback_data="broadcast_confirm_send"),
                InlineKeyboardButton("❌ Cancel Broadcast", callback_data="broadcast_confirm_cancel")
            )
            
            msg_type = "Text" if msg.text else "Media"
            caption_info = " with HTML caption" if msg.caption else ""
            self.bot.reply_to(msg, 
                f"📢 <b>Broadcast Ready!</b>\n\n"
                f"Message type: {msg_type}{caption_info}\n"
                f"Recipients: All users ({self.user_db.get_total_users()})\n\n"
                f"Click <b>Send Broadcast</b> to confirm or <b>Cancel</b> to abort.",
                reply_markup=kb, parse_mode='HTML'
            )
            
            self.admin_sessions[uid]["action"] = "broadcast_confirm"

        # ========== MESSAGE USER HANDLER ==========
        @self.bot.message_handler(func=lambda m: m.from_user.id in self.admin_sessions and self.admin_sessions[m.from_user.id].get("action") == "msg_user")
        def handle_msg_user(msg):
            uid = msg.from_user.id
            target_id = self.admin_sessions[uid]["target_id"]
            target_name = self.user_db.get_user_name(target_id)
            
            kb = InlineKeyboardMarkup(row_width=2)
            kb.add(
                InlineKeyboardButton("✅ Send Message", callback_data="msg_confirm_send"),
                InlineKeyboardButton("❌ Cancel", callback_data="msg_confirm_cancel")
            )
            
            msg_type = "Text" if msg.text else "Media"
            caption_info = " with HTML caption" if msg.caption else ""
            self.bot.reply_to(msg, 
                f"💬 <b>Message ready to send!</b>\n\n"
                f"To: <code>{target_name}</code> (<code>{target_id}</code>)\n"
                f"Type: {msg_type}{caption_info}\n\n"
                f"Click <b>Send Message</b> to confirm or <b>Cancel</b> to abort.",
                reply_markup=kb, parse_mode='HTML'
            )
            
            self.admin_sessions[uid]["msg_content"] = msg
            self.admin_sessions[uid]["action"] = "msg_confirm"

        # ========== ADD CHANNEL HANDLER ==========
        @self.bot.message_handler(func=lambda m: m.from_user.id in self.admin_sessions and self.admin_sessions[m.from_user.id].get("action") == "add_channel")
        def handle_add_channel(msg):
            uid = msg.from_user.id
            input_str = msg.text.strip()
            
            # Extract channel username and detect type
            channel, is_private = extract_channel_username(input_str)
            
            if not channel:
                self.bot.reply_to(msg, "❌ Invalid channel format!\n\nUse:\n• @channelname\n• https://t.me/channelname\n• +channel_id\n• +123456789", parse_mode='HTML')
                del self.admin_sessions[uid]
                return
            
            # Ask for confirmation with detected type
            type_text = "Private" if is_private else "Public"
            if is_private:
                type_text += " (using ID/Private channel)"
            else:
                type_text += " (using username)"
            
            kb = InlineKeyboardMarkup(row_width=2)
            kb.add(
                InlineKeyboardButton("✅ Confirm Add", callback_data=f"channel_{'private' if is_private else 'public'}"),
                InlineKeyboardButton("❌ Cancel", callback_data="admin_panel")
            )
            
            self.admin_sessions[uid] = {"action": "add_channel_confirm", "channel": channel, "is_private": is_private}
            self.bot.reply_to(msg, 
                f"📢 <b>Channel/Group Details</b>\n\n"
                f"📌 <b>Identifier:</b> <code>{channel}</code>\n"
                f"🔒 <b>Detected Type:</b> {type_text}\n\n"
                f"Is this correct?\n"
                f"If wrong, send /cancel and try again with proper format.",
                reply_markup=kb, parse_mode='HTML'
            )

        # ========== DOCUMENT HANDLER ==========
        @self.bot.message_handler(content_types=['document'])
        def handle_doc(msg):
            uid = msg.from_user.id
            
            if uid in self.admin_sessions:
                action = self.admin_sessions[uid].get("action")
                if action in ["msg_user", "broadcast_prompt", "msg_confirm", "broadcast_confirm"]:
                    return
            
            user = self.user_db.get_user(uid)
            if user and user[12] == 1:
                self.bot.reply_to(msg, "🔇 <b>You are muted!</b>\nContact admin for assistance.", parse_mode='HTML')
                return
            
            if uid in self.file_edit_sessions and self.file_edit_sessions[uid].get("action") == "resend_project":
                self.process_resend_project(msg, uid)
                return
            
            if uid not in self.user_sessions or self.user_sessions[uid].get("step") != "waiting_file":
                return
            
            doc = msg.document
            file_name = doc.file_name
            
            if not (file_name.endswith('.py') or file_name.endswith('.zip')):
                self.bot.reply_to(msg, "❌ <b>Invalid file!</b>\nPlease send a <code>.py</code> or <code>.zip</code> file.", parse_mode='HTML')
                return
            
            balance = self.user_db.get_host_balance(uid)
            if balance < 1:
                self.bot.reply_to(msg, "❌ <b>Insufficient Host Balance!</b>\n\nUse referral system to earn more host balance.", parse_mode='HTML')
                del self.user_sessions[uid]
                return
            
            status_msg = self.bot.reply_to(msg, "🔍 <b>Scanning file for security threats...</b>", parse_mode='HTML')
            file_info = self.bot.get_file(doc.file_id)
            temp_file = Path(f"/tmp/{file_name}")
            downloaded = self.bot.download_file(file_info.file_path)
            with open(temp_file, 'wb') as f:
                f.write(downloaded)
            
            admin_bypass = uid in self.security_bypass_sessions and self.security_bypass_sessions[uid]
            
            if self.user_db.get_config('security_enabled') == 'true' and not admin_bypass:
                is_safe = False
                warnings = []
                if file_name.endswith('.py'):
                    is_safe, warnings = SecurityChecker.scan_file(str(temp_file))
                else:
                    is_safe, warnings = SecurityChecker.scan_zip(str(temp_file))
                
                if not is_safe:
                    error_text = f"🚫 <b>SECURITY ALERT!</b>\n\nYour file contains malicious code and has been rejected.\n\n<b>Issues found:</b>\n"
                    for w in warnings[:5]:
                        error_text += f"⚠️ {w}\n"
                    error_text += f"\n<i>Please remove malicious code and try again.</i>"
                    error_text += f"\n\n<i>Admin can bypass this with security password.</i>"
                    self.bot.edit_message_text(error_text, status_msg.chat.id, status_msg.message_id, parse_mode='HTML')
                    temp_file.unlink()
                    del self.user_sessions[uid]
                    return
            elif admin_bypass:
                self.bot.edit_message_text(
                    f"🔓 <b>Security bypass active!</b>\n\n"
                    f"⏭️ Security check <b>SKIPPED</b> for this upload.\n"
                    f"📄 <b>File:</b> <code>{file_name}</code>",
                    status_msg.chat.id, status_msg.message_id, parse_mode='HTML'
                )
            
            self.user_sessions[uid]["temp_file"] = str(temp_file)
            self.user_sessions[uid]["file_name"] = file_name
            self.user_sessions[uid]["step"] = "waiting_requirements"
            
            self.bot.edit_message_text(
                f"✅ <b>Security scan {'passed' if self.user_db.get_config('security_enabled')=='true' and not admin_bypass else 'bypassed'}!</b>\n\n"
                f"📄 <b>File:</b> <code>{file_name}</code>\n\n"
                f"📦 <b>Now send your requirements.txt file</b>\n"
                f"(or type <code>skip</code> to continue without requirements):",
                status_msg.chat.id, status_msg.message_id, parse_mode='HTML'
            )

        # ========== REQUIREMENTS HANDLER ==========
        @self.bot.message_handler(func=lambda m: m.from_user.id in self.user_sessions and self.user_sessions[m.from_user.id].get("step") == "waiting_requirements")
        def handle_requirements(msg):
            uid = msg.from_user.id
            text = msg.text.strip().lower() if msg.text else ""
            
            if text == "skip":
                self.user_sessions[uid]["requirements"] = None
            else:
                admin_bypass = uid in self.security_bypass_sessions and self.security_bypass_sessions[uid]
                
                dangerous_pkgs = SecurityChecker.DANGEROUS_IMPORTS
                req_text = msg.text.lower() if msg.text else ""
                
                if not admin_bypass:
                    for danger in dangerous_pkgs:
                        if danger in req_text:
                            self.bot.reply_to(msg, f"🚫 <b>Security Alert!</b>\n\nRequirements file contains dangerous package: <code>{danger}</code>\n\nRejected.", parse_mode='HTML')
                            temp_file = Path(self.user_sessions[uid].get("temp_file", ""))
                            if temp_file.exists():
                                temp_file.unlink()
                            del self.user_sessions[uid]
                            return
                else:
                    self.bot.reply_to(msg, "🔓 <b>Security bypass active!</b> Requirements accepted.", parse_mode='HTML')
                
                req_temp = Path(f"/tmp/requirements_{uid}.txt")
                with open(req_temp, 'w') as f:
                    f.write(msg.text)
                self.user_sessions[uid]["requirements"] = str(req_temp)
            
            self.user_sessions[uid]["step"] = "waiting_name"
            self.bot.reply_to(msg, "📝 <b>Now send a project name</b>\n(no spaces, use underscore):", parse_mode='HTML')

        # ========== PROJECT NAME HANDLER ==========
        @self.bot.message_handler(func=lambda m: m.from_user.id in self.user_sessions and self.user_sessions[m.from_user.id].get("step") == "waiting_name")
        def handle_project_name(msg):
            uid = msg.from_user.id
            name = msg.text.strip().replace(" ", "_")
            
            if not re.match(r'^[a-zA-Z0-9_-]+$', name):
                self.bot.reply_to(msg, "❌ <b>Invalid name!</b>\nUse letters, numbers, underscore or hyphen.", parse_mode='HTML')
                return
            
            self.user_sessions[uid]["name"] = name
            self.finalize_upload(msg, uid)

        # ========== TEXT HANDLER ==========
        @self.bot.message_handler(func=lambda m: True)
        def handle_text(msg):
            uid = msg.from_user.id
            
            # File edit session
            if uid in self.file_edit_sessions:
                action = self.file_edit_sessions[uid].get("action")
                
                if action == "edit_content":
                    project_id = self.file_edit_sessions[uid]["project_id"]
                    file_path = self.file_edit_sessions[uid]["file_path"]
                    proj = self.db.get_project(project_id)
                    if proj:
                        folder_path = proj[2]
                        full_path = Path(folder_path) / file_path
                        with open(full_path, 'w', encoding='utf-8') as f:
                            f.write(msg.text)
                        self.bot.reply_to(msg, f"✅ File <code>{file_path}</code> updated successfully!", parse_mode='HTML')
                        
                        pid, name, folder, main_file, proc_pid, status, _, _, port, _ = proj
                        if proc_pid and self.pm.is_running(proc_pid):
                            self.pm.stop_process(name, proc_pid)
                            time.sleep(1)
                        if port and is_port_in_use(port):
                            port = get_available_port()
                        ok, new_pid, msg_txt = self.pm.start_process(folder, main_file, name, port)
                        if ok:
                            self.db.update_status(project_id, "running", new_pid)
                            self.db.update_port(project_id, port)
                            self.bot.send_message(msg.chat.id, f"🔄 <b>{name}</b> restarted after file update on port {port}!", parse_mode='HTML')
                    del self.file_edit_sessions[uid]
                    return
                
                elif action == "delete_file_confirm":
                    project_id = self.file_edit_sessions[uid]["project_id"]
                    file_path = self.file_edit_sessions[uid]["file_path"]
                    if msg.text.lower() == 'yes':
                        proj = self.db.get_project(project_id)
                        if proj:
                            folder_path = proj[2]
                            full_path = Path(folder_path) / file_path
                            if full_path.exists() and full_path.is_file():
                                os.remove(full_path)
                                self.bot.reply_to(msg, f"✅ File <code>{file_path}</code> deleted successfully!", parse_mode='HTML')
                            else:
                                self.bot.reply_to(msg, "❌ File not found")
                    else:
                        self.bot.reply_to(msg, "❌ Deletion cancelled.")
                    del self.file_edit_sessions[uid]
                    return
                
                elif action == "add_file":
                    filename = msg.text.strip()
                    if not filename.endswith('.py'):
                        self.bot.reply_to(msg, "❌ <b>Only .py files can be added!</b>\nPlease send a filename ending with .py", parse_mode='HTML')
                        return
                    if not re.match(r'^[a-zA-Z0-9_\-\.]+$', filename):
                        self.bot.reply_to(msg, "❌ <b>Invalid filename!</b>\nUse letters, numbers, dot, underscore or hyphen.", parse_mode='HTML')
                        return
                    self.file_edit_sessions[uid] = {"action": "add_file_content", "project_id": self.file_edit_sessions[uid]["project_id"], "filename": filename}
                    self.bot.reply_to(msg, f"📝 <b>Send content for</b> <code>{filename}</code>:", parse_mode='HTML')
                    return
                
                elif action == "add_file_content":
                    project_id = self.file_edit_sessions[uid]["project_id"]
                    filename = self.file_edit_sessions[uid]["filename"]
                    proj = self.db.get_project(project_id)
                    if proj:
                        folder_path = proj[2]
                        full_path = Path(folder_path) / filename
                        with open(full_path, 'w', encoding='utf-8') as f:
                            f.write(msg.text)
                        self.bot.reply_to(msg, f"✅ File <code>{filename}</code> created successfully!", parse_mode='HTML')
                    del self.file_edit_sessions[uid]
                    return
            
            # Admin actions
            if uid in self.admin_sessions:
                action = self.admin_sessions[uid].get("action")
                
                if action == "search_user":
                    users = self.user_db.get_user_by_id_or_username(msg.text)
                    if not users:
                        self.bot.reply_to(msg, "❌ No user found")
                    elif len(users) == 1:
                        self.user_details_menu(msg, str(users[0][1]))
                    else:
                        kb = InlineKeyboardMarkup(row_width=1)
                        for user in users[:10]:
                            _, uid_val, name, username, _, _, _, _, _, _, _, _, _ = user
                            kb.add(InlineKeyboardButton(f"{name[:20]} (@{username or 'N/A'})", callback_data=f"user_details_{uid_val}"))
                        kb.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
                        self.bot.reply_to(msg, f"🔍 <b>Found {len(users)} users:</b>", reply_markup=kb, parse_mode='HTML')
                    del self.admin_sessions[uid]
                
                elif action == "add_admin":
                    try:
                        target_id = int(msg.text)
                        success, message = self.user_db.add_admin(target_id, uid)
                        self.bot.reply_to(msg, f"{'✅' if success else '❌'} {message}", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid user ID!\n\nPlease send a valid numeric User ID.", parse_mode='HTML')
                    del self.admin_sessions[uid]
                
                elif action == "remove_admin":
                    try:
                        target_id = int(msg.text)
                        success, message = self.user_db.remove_admin(target_id)
                        self.bot.reply_to(msg, f"{'✅' if success else '❌'} {message}", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid user ID!\n\nPlease send a valid numeric User ID.", parse_mode='HTML')
                    del self.admin_sessions[uid]
                
                elif action == "remove_channel":
                    channel = msg.text.strip().lstrip('@')
                    success, message = self.user_db.remove_force_channel(channel)
                    self.bot.reply_to(msg, f"{'✅' if success else '❌'} {message}", parse_mode='HTML')
                    del self.admin_sessions[uid]
                
                elif action == "add_host":
                    try:
                        parts = msg.text.split()
                        target_id = int(parts[0])
                        amount = float(parts[1])
                        self.user_db.add_host_balance(target_id, amount)
                        target_name = self.user_db.get_user_name(target_id)
                        self.bot.reply_to(msg, f"✅ Added <code>{amount}</code> Host to <code>{target_name}</code> (<code>{target_id}</code>)", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid format. Use: <code>user_id amount</code>", parse_mode='HTML')
                    del self.admin_sessions[uid]
                
                elif action == "cut_host":
                    try:
                        parts = msg.text.split()
                        target_id = int(parts[0])
                        amount = float(parts[1])
                        self.user_db.cut_host_balance(target_id, amount)
                        target_name = self.user_db.get_user_name(target_id)
                        self.bot.reply_to(msg, f"✅ Cut <code>{amount}</code> Host from <code>{target_name}</code> (<code>{target_id}</code>)", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid format. Use: <code>user_id amount</code>", parse_mode='HTML')
                    del self.admin_sessions[uid]
                
                elif action == "add_host_target":
                    try:
                        amount = float(msg.text.strip())
                        target = self.admin_sessions[uid]["target_id"]
                        self.user_db.add_host_balance(target, amount)
                        target_name = self.user_db.get_user_name(target)
                        self.bot.reply_to(msg, f"✅ Added <code>{amount}</code> Host to <code>{target_name}</code> (<code>{target}</code>)", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid amount.")
                    del self.admin_sessions[uid]
                
                elif action == "cut_host_target":
                    try:
                        amount = float(msg.text.strip())
                        target = self.admin_sessions[uid]["target_id"]
                        self.user_db.cut_host_balance(target, amount)
                        target_name = self.user_db.get_user_name(target)
                        self.bot.reply_to(msg, f"✅ Cut <code>{amount}</code> Host from <code>{target_name}</code> (<code>{target}</code>)", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid amount.")
                    del self.admin_sessions[uid]
                
                elif action == "ban":
                    try:
                        target_id = int(msg.text)
                        if not self.user_db.user_exists(target_id):
                            self.bot.reply_to(msg, "❌ User not found in database!", parse_mode='HTML')
                            del self.admin_sessions[uid]
                            return
                        self.user_db.ban_user(target_id)
                        target_name = self.user_db.get_user_name(target_id)
                        self.bot.reply_to(msg, f"✅ <code>{target_name}</code> (<code>{target_id}</code>) banned", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid user ID")
                    del self.admin_sessions[uid]
                
                elif action == "unban":
                    try:
                        target_id = int(msg.text)
                        if not self.user_db.user_exists(target_id):
                            self.bot.reply_to(msg, "❌ User not found in database!", parse_mode='HTML')
                            del self.admin_sessions[uid]
                            return
                        self.user_db.unban_user(target_id)
                        target_name = self.user_db.get_user_name(target_id)
                        self.bot.reply_to(msg, f"✅ <code>{target_name}</code> (<code>{target_id}</code>) unbanned", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid user ID")
                    del self.admin_sessions[uid]
                
                elif action == "mute":
                    try:
                        target_id = int(msg.text)
                        if not self.user_db.user_exists(target_id):
                            self.bot.reply_to(msg, "❌ User not found in database!", parse_mode='HTML')
                            del self.admin_sessions[uid]
                            return
                        self.user_db.mute_user(target_id)
                        target_name = self.user_db.get_user_name(target_id)
                        self.bot.reply_to(msg, f"🔇 <code>{target_name}</code> (<code>{target_id}</code>) muted", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid user ID")
                    del self.admin_sessions[uid]
                
                elif action == "unmute":
                    try:
                        target_id = int(msg.text)
                        if not self.user_db.user_exists(target_id):
                            self.bot.reply_to(msg, "❌ User not found in database!", parse_mode='HTML')
                            del self.admin_sessions[uid]
                            return
                        self.user_db.unmute_user(target_id)
                        target_name = self.user_db.get_user_name(target_id)
                        self.bot.reply_to(msg, f"🔊 <code>{target_name}</code> (<code>{target_id}</code>) unmuted", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid user ID")
                    del self.admin_sessions[uid]
                
                elif action == "msg_user_prompt":
                    try:
                        target_id = int(msg.text)
                        if not self.user_db.user_exists(target_id):
                            self.bot.reply_to(msg, "❌ User not found in database!", parse_mode='HTML')
                            del self.admin_sessions[uid]
                            return
                        self.admin_sessions[uid] = {"action": "msg_user", "target_id": target_id}
                        self.bot.reply_to(msg, "💬 <b>Send message to user</b>\n\nSend text, photo, video, document, audio, poll, or any media.\n\n<i>Supports HTML formatting in text and captions!</i>", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid user ID")
                        del self.admin_sessions[uid]
                
                elif action == "set_ref_bonus":
                    try:
                        amount = float(msg.text)
                        self.user_db.set_config("ref_bonus", amount)
                        self.bot.reply_to(msg, f"✅ Referral bonus set to <code>{amount}</code> Host", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid amount")
                    del self.admin_sessions[uid]
                
                elif action == "set_free_limit":
                    try:
                        limit = int(msg.text)
                        self.user_db.set_config("free_limit", limit)
                        self.bot.reply_to(msg, f"✅ Free host limit set to <code>{limit}</code>", parse_mode='HTML')
                    except:
                        self.bot.reply_to(msg, "❌ Invalid number")
                    del self.admin_sessions[uid]
                
                elif action == "add_faq":
                    self.user_db.set_config("faq_content", msg.text)
                    self.bot.reply_to(msg, "✅ FAQ updated successfully!", parse_mode='HTML')
                    del self.admin_sessions[uid]
                
                elif action == "search_project_pid":
                    try:
                        project_id = int(msg.text.strip())
                        project = self.db.get_project(project_id)
                        if project:
                            self.admin_show_details(msg, project_id)
                        else:
                            self.bot.reply_to(msg, "❌ Project not found!")
                    except:
                        self.bot.reply_to(msg, "❌ Invalid Project ID")
                    del self.admin_sessions[uid]
                    return
                
                elif action == "search_project_port":
                    try:
                        port = int(msg.text.strip())
                        found = False
                        for proj in self.db.get_all_projects():
                            if len(proj) >= 9 and proj[8] == port:
                                self.admin_show_details(msg, proj[0])
                                found = True
                                break
                        if not found:
                            self.bot.reply_to(msg, "❌ No project found with this port!")
                    except:
                        self.bot.reply_to(msg, "❌ Invalid Port")
                    del self.admin_sessions[uid]
                    return
                
                elif action == "search_project_uid":
                    try:
                        user_id = int(msg.text.strip())
                        projects = [p for p in self.db.get_all_projects() if len(p) >= 10 and p[9] == user_id]
                        if projects:
                            if len(projects) == 1:
                                self.admin_show_details(msg, projects[0][0])
                            else:
                                kb = InlineKeyboardMarkup(row_width=1)
                                for proj in projects[:15]:
                                    kb.add(InlineKeyboardButton(
                                        f"{'🟢' if proj[5]=='running' else '🔴'} {proj[1]} (Port: {proj[8]})", 
                                        callback_data=f"admin_view_{proj[0]}"
                                    ))
                                kb.add(InlineKeyboardButton("🔙 Back", callback_data="admin_hosted_db"))
                                self.bot.reply_to(msg, f"🔍 Found {len(projects)} projects for UID: {user_id}", reply_markup=kb)
                        else:
                            self.bot.reply_to(msg, "❌ No projects found for this user!")
                    except:
                        self.bot.reply_to(msg, "❌ Invalid User ID")
                    del self.admin_sessions[uid]
                    return
                
                return

    # ===================================================================
    # ALL METHODS (Profile, Referral, List, File mgmt, Admin, Projects)
    # ===================================================================
    
    def delete_project(self, call, pid):
        try:
            p = self.db.get_project(pid)
            if not p:
                self.bot.answer_callback_query(call.id, "❌ Project not found!")
                return

            pid, name, folder, _, proc_pid, status, _, _, port, user_id = p

            if proc_pid and self.pm.is_running(proc_pid):
                self.pm.stop_process(name, proc_pid)

            if port in USED_PORTS:
                USED_PORTS.discard(port)

            if os.path.exists(folder):
                shutil.rmtree(folder)

            self.db.delete_project(pid)
            self.user_db.decrement_hosted_count(user_id)

            self.bot.answer_callback_query(call.id, f"✅ {name} deleted successfully!")
            self.show_list(call, "all")

        except Exception as e:
            self.bot.answer_callback_query(call.id, f"❌ Error: {str(e)[:50]}")
            print(f"Delete error: {e}")

    def process_resend_project(self, msg, uid):
        try:
            session = self.file_edit_sessions[uid]
            project_id = session["project_id"]
            proj = self.db.get_project(project_id)

            if not proj:
                self.bot.reply_to(msg, "❌ Project not found!")
                del self.file_edit_sessions[uid]
                return

            pid, name, folder_path, main_file, proc_pid, status, _, _, port, _ = proj
            folder = Path(folder_path)

            doc = msg.document
            file_name = doc.file_name

            if not (file_name.endswith('.py') or file_name.endswith('.zip')):
                self.bot.reply_to(msg, "❌ Send a <code>.py</code> or <code>.zip</code> file", parse_mode='HTML')
                return

            file_info = self.bot.get_file(doc.file_id)
            temp_file = Path(f"/tmp/{file_name}")
            downloaded = self.bot.download_file(file_info.file_path)
            with open(temp_file, 'wb') as f:
                f.write(downloaded)

            admin_bypass = uid in self.security_bypass_sessions and self.security_bypass_sessions[uid]

            if self.user_db.get_config('security_enabled') == 'true' and not admin_bypass:
                if file_name.endswith('.py'):
                    is_safe, warnings = SecurityChecker.scan_file(str(temp_file))
                else:
                    is_safe, warnings = SecurityChecker.scan_zip(str(temp_file))
                if not is_safe:
                    self.bot.reply_to(msg, "🚫 <b>Security Alert!</b> File rejected.", parse_mode='HTML')
                    temp_file.unlink()
                    return

            if proc_pid and self.pm.is_running(proc_pid):
                self.pm.stop_process(name, proc_pid)

            for item in folder.iterdir():
                if item.is_file():
                    item.unlink()
                elif item.is_dir():
                    shutil.rmtree(item)

            shutil.copy(temp_file, folder / file_name)
            temp_file.unlink()

            if file_name.endswith('.zip'):
                with zipfile.ZipFile(folder / file_name, 'r') as zf:
                    zf.extractall(folder)
                os.remove(folder / file_name)

            py_files = list(folder.glob("*.py"))
            if py_files:
                main_file = py_files[0].name
                self.db.update_project_main_file(project_id, main_file)

            if not port or is_port_in_use(port):
                port = get_available_port()

            ok, new_pid, msg_txt = self.pm.start_process(str(folder), main_file, name, port)
            if ok:
                self.db.update_status(project_id, "running", new_pid)
                self.db.update_port(project_id, port)
                self.bot.reply_to(msg, f"✅ <b>{name}</b> replaced and restarted successfully on port {port}!", parse_mode='HTML')
            else:
                self.db.update_status(project_id, "stopped")
                self.bot.reply_to(msg, f"❌ Failed to restart: <code>{msg_txt}</code>", parse_mode='HTML')

            if uid in self.security_bypass_sessions:
                self.security_bypass_sessions[uid] = False

            del self.file_edit_sessions[uid]

        except Exception as e:
            self.bot.reply_to(msg, f"❌ Error: {str(e)[:100]}")
            print(f"Resend error: {e}")
            if uid in self.file_edit_sessions:
                del self.file_edit_sessions[uid]

    def admin_show_ports(self, call):
        used_ports = get_all_used_ports()
        running_bots = self.db.get_all_projects()
        
        text = f"""<b>🔌 PORT MANAGEMENT</b>
━━━━━━━━━━━━━━━━━━━━━━━━

<b>📊 Used Ports ({len(used_ports)})</b>
"""
        if used_ports:
            for port in sorted(used_ports)[:25]:
                bot_name = "Unknown"
                for proj in running_bots:
                    if len(proj) >= 9 and proj[8] == port:
                        bot_name = proj[1]
                        break
                text += f"├ Port <code>{port}</code> → {bot_name}\n"
            if len(used_ports) > 25:
                text += f"└ ... and {len(used_ports)-25} more ports\n"
        else:
            text += "├ No ports in use\n"
        
        text += f"""
<b>📈 Port Range</b>
├ Available Range: {PORT_RANGE_START} - {PORT_RANGE_END}
└ Free Ports: <code>{len(range(PORT_RANGE_START, PORT_RANGE_END+1)) - len(used_ports)}</code>

<i>Each bot gets a unique port automatically.</i>"""
        
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("🔄 Refresh", callback_data="admin_ports"))
        kb.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
        
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def admin_security_settings(self, call):
        imports = SecurityChecker.DANGEROUS_IMPORTS
        patterns = SecurityChecker.DANGEROUS_PATTERNS
        stored_password = self.user_db.get_config('admin_password') or ADMIN_SECURITY_PASSWORD
        
        text = f"""<b>🔒 SECURITY SETTINGS</b>
━━━━━━━━━━━━━━━━━━━━━━━━

<b>🔑 Admin Password</b>
└ <code>{'*' * len(stored_password)}</code>

<b>🚫 DANGEROUS IMPORTS ({len(imports)})</b>
"""
        for imp in imports:
            text += f"├ <code>{imp}</code>\n"
        
        text += f"""
<b>🔍 DANGEROUS PATTERNS ({len(patterns)})</b>
"""
        for i, (pattern, desc) in enumerate(patterns):
            display_pattern = pattern[:20] + "..." if len(pattern) > 20 else pattern
            text += f"├ <code>{display_pattern}</code> → {desc}\n"
        
        text += """
━━━━━━━━━━━━━━━━━━━━━━━━

<b>📝 Manage Security Rules:</b>
• Add/Remove imports
• Add/Remove patterns
• Set admin password
• Reset to defaults
• Bypass security with password"""
        
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(
            InlineKeyboardButton("🔑 Set Password", callback_data="admin_set_password"),
            InlineKeyboardButton("➕ Add Import", callback_data="admin_add_import"),
            InlineKeyboardButton("➕ Add Pattern", callback_data="admin_add_pattern")
        )
        
        if imports:
            import_buttons = []
            for imp in imports[:10]:
                import_buttons.append(InlineKeyboardButton(f"❌ {imp}", callback_data=f"admin_remove_import_{imp}"))
            for i in range(0, len(import_buttons), 2):
                if i+1 < len(import_buttons):
                    kb.add(import_buttons[i], import_buttons[i+1])
                else:
                    kb.add(import_buttons[i])
        
        for i, (pattern, desc) in enumerate(patterns[:10]):
            display = pattern[:12] + "..." if len(pattern) > 12 else pattern
            kb.add(InlineKeyboardButton(f"❌ {display}", callback_data=f"admin_remove_pattern_{i}"))
        
        kb.add(
            InlineKeyboardButton("🔄 Reset to Defaults", callback_data="admin_security_reset"),
            InlineKeyboardButton("🔓 Bypass Security", callback_data="admin_security_bypass"),
            InlineKeyboardButton("🔙 Back", callback_data="admin_config")
        )
        
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def admin_list_projects_for_download(self, call):
        projects = self.db.get_all_projects()
        uid = call.from_user.id
        
        if not projects:
            self.bot.edit_message_text("❌ No projects found.", call.message.chat.id, call.message.message_id)
            return
        
        if uid not in self.admin_sessions:
            self.admin_sessions[uid] = {}
        self.admin_sessions[uid]["projects_list"] = projects
        self.admin_sessions[uid]["projects_page"] = 0
        self.admin_sessions[uid]["projects_per_page"] = 15
        
        self._show_projects_page(call, uid)

    def _show_projects_page(self, call, uid):
        projects = self.admin_sessions[uid].get("projects_list", [])
        page = self.admin_sessions[uid].get("projects_page", 0)
        per_page = self.admin_sessions[uid].get("projects_per_page", 15)
        
        total_pages = (len(projects) + per_page - 1) // per_page
        start = page * per_page
        end = start + per_page
        page_projects = projects[start:end]
        
        text = f"<b>🏪 ALL HOSTED BOTS</b>\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
        text += f"📄 Page: {page+1}/{total_pages} | Total: {len(projects)}\n\n"
        
        kb = InlineKeyboardMarkup(row_width=1)
        
        for idx, proj in enumerate(page_projects):
            if len(proj) >= 10:
                pid, name, folder, main_file, proc_pid, status, created, last, port, user_id = proj[:10]
                emoji = "🟢" if status == "running" else "🔴"
                serial = start + idx + 1
                kb.add(InlineKeyboardButton(
                    f"{serial}. {emoji} {name[:20]} | UID:{user_id} | Port:{port or 'N/A'}", 
                    callback_data=f"admin_view_{pid}"
                ))
        
        nav_buttons = []
        if page > 0:
            nav_buttons.append(InlineKeyboardButton("⬅️ Prev", callback_data="admin_projects_prev"))
        if page < total_pages - 1:
            nav_buttons.append(InlineKeyboardButton("Next ➡️", callback_data="admin_projects_next"))
        if nav_buttons:
            kb.add(*nav_buttons)
        
        kb.add(InlineKeyboardButton("─── 🔍 SEARCH ───", callback_data="none"))
        kb.add(
            InlineKeyboardButton("🔍 Search By PID", callback_data="admin_search_pid"),
            InlineKeyboardButton("🔍 Search By Port", callback_data="admin_search_port"),
            InlineKeyboardButton("🔍 Search By UID", callback_data="admin_search_uid")
        )
        
        kb.add(InlineKeyboardButton("🏠 Back Home", callback_data="admin_panel"))
        
        if isinstance(call, telebot.types.CallbackQuery):
            self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
        else:
            self.bot.reply_to(call, text, reply_markup=kb, parse_mode='HTML')
    
    def show_profile(self, call):
        user_id = call.from_user.id
        user = self.user_db.get_user(user_id)
        if not user:
            self.bot.answer_callback_query(call.id, "User not found")
            return
        
        _, uid, full_name, username, photo_id, joined_date, balance, hosted_count, total_ref, ref_income, referred_by, is_banned, is_muted = user
        
        weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        now = get_current_time()
        weekday = weekdays[now.weekday()]
        
        text = f"""<b>👤 USER PROFILE</b>
━━━━━━━━━━━━━━━━━━━━━━━

📛 <b>Name:</b> {full_name}
🪪 <b>ID:</b> <code>{uid}</code>
👤 <b>Username:</b> @{username if username else 'N/A'}

━━━━━━━━━━━━━━━━━━━━━━━
<b>💰 BALANCE INFO</b>
├ 💰 <b>Balance:</b> {balance} Host
├ 🏪 <b>Hosted:</b> {hosted_count} bots
└ 🎁 <b>Available:</b> {balance} Host

━━━━━━━━━━━━━━━━━━━━━━━
<b>👥 REFERRAL INFO</b>
├ 👥 <b>Total Referrals:</b> {total_ref}
└ 💸 <b>Income:</b> {ref_income} Host

━━━━━━━━━━━━━━━━━━━━━━━
<b>⏰ TIME INFO</b>
├ 🕐 <b>Time:</b> {now.strftime('%H:%M:%S')}
├ 📅 <b>Date:</b> {now.strftime('%Y-%m-%d')}
├ 📆 <b>Day:</b> {weekday}
└ 📌 <b>Joined:</b> {joined_date[:10]}

<b>🎯 Status:</b> {'🔴 Banned' if is_banned else '🟢 Active'}"""
        
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("🔙 Back", callback_data="back"))
        
        if photo_id:
            try:
                self.bot.send_photo(call.message.chat.id, photo_id, caption=text, reply_markup=kb, parse_mode='HTML')
                self.bot.delete_message(call.message.chat.id, call.message.message_id)
            except:
                self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
        else:
            self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def show_balance(self, call):
        user_id = call.from_user.id
        balance = self.user_db.get_host_balance(user_id)
        
        text = f"""<b>💰 HOST BALANCE</b>
━━━━━━━━━━━━━━━━━━━━━━━━

┌─────────────────
│ 📊 <b>Current Balance</b>
├─────────────────
│ 💰 <b>Amount:</b> <code>{balance}</code> Host
└─────────────────

<b>📝 How to earn more:</b>
├ 👥 Invite friends using referral link
├ 🎁 Get {self.user_db.get_config('ref_bonus')} Host per referral
└ 🚀 Referral also gets bonus!

<i>Click Referral menu to get your link!</i>"""
        
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("🔙 Back", callback_data="back"))
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def show_referral(self, call):
        user_id = call.from_user.id
        user = self.user_db.get_user(user_id)
        if not user:
            self.bot.answer_callback_query(call.id, "User not found")
            return
        
        _, uid, full_name, username, _, _, balance, hosted_count, total_ref, ref_income, _, _, _ = user
        
        bot_username = self.bot.get_me().username
        ref_link = f"https://t.me/{bot_username}?start={uid}"
        bonus = float(self.user_db.get_config('ref_bonus') or REFERRAL_BONUS)
        
        # Get top users with at least 1 referral
        all_users = self.user_db.get_all_users()
        top_users = [u for u in all_users if u[8] > 0][:10]  # Only users with referrals
        
        text = f"""<b>🎁 REFERRAL SYSTEM</b>
━━━━━━━━━━━━━━━━━━━━━━━━

<b>🔗 Your Referral Link:</b>
<code>{ref_link}</code>

━━━━━━━━━━━━━━━━━━━━━━━━
<b>📊 YOUR STATS</b>
├ 👥 <b>Invites:</b> {total_ref}
├ 💰 <b>Bonus per Referral:</b> {bonus} Host
├ 💸 <b>Total Income:</b> {ref_income:.1f} Host
└ 👥 <b>Total Users:</b> {self.user_db.get_total_users()}

━━━━━━━━━━━━━━━━━━━━━━━━
<b>🏆 TOP REFERRAL LEADERS</b>
"""
        
        if not top_users:
            text += "\n<i>No one has referred anyone yet. Be the first!</i>"
        else:
            medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
            for i, tuser in enumerate(top_users[:10]):
                # User tuple: id, user_id, full_name, username, photo, joined, balance, hosted, referrals, income, referred_by, banned, muted
                _, tuid, tname, tusername, _, _, _, _, tref, tincome, _, _, _ = tuser
                
                # Skip bot itself
                if tuid == self.bot.get_me().id:
                    continue
                
                # Get username or show "N/A"
                display_username = f"@{tusername}" if tusername else "N/A"
                    
                medal = medals[i] if i < len(medals) else f"{i+1}️⃣"
                text += f"\n{medal} <b>{tname[:20]}</b>\n"
                text += f"   ├ 🆔: <code>{tuid}</code>\n"
                text += f"   ├ 👤: {display_username}\n"
                text += f"   ├ 👥: {tref} invites\n"
                text += f"   └ 💰: {tincome:.1f} Host\n"

        text += f"""
━━━━━━━━━━━━━━━━━━━━━━━━
<b>📝 HOW IT WORKS:</b>
1️⃣ Share your referral link
2️⃣ Friend joins using your link
3️⃣ Both get {bonus} Host bonus!
4️⃣ You earn more balance for hosting

<i>More referrals = More hosting power!</i>"""
        
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("🔙 Back", callback_data="back"))
        
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')

    def show_faq(self, call):
        faq_content = self.user_db.get_config("faq_content") or "No FAQ added yet."
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("🔙 Back", callback_data="back"))
        self.bot.edit_message_text(f"<b>❓ FREQUENTLY ASKED QUESTIONS</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n{faq_content}", 
                                   call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def show_project_files(self, call, project_id):
        proj = self.db.get_project(project_id)
        if not proj:
            self.bot.answer_callback_query(call.id, "Project not found")
            return
        
        pid, name, folder_path, main_file, proc_pid, status, created, last, port, user_id = proj
        folder = Path(folder_path)
        
        if not folder.exists():
            self.bot.edit_message_text("❌ Project folder not found", call.message.chat.id, call.message.message_id)
            return
        
        files = []
        for item in folder.iterdir():
            if item.is_file() and item.name != "output.log":
                files.append(item.name)
        
        text = f"<b>📁 PROJECT FILES: {name}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        text += f"📌 <b>Main File:</b> <code>{main_file}</code>\n"
        text += f"🔌 <b>Port:</b> <code>{port or 'N/A'}</code>\n\n"
        text += f"<b>📄 Files ({len(files)}):</b>\n"
        
        kb = InlineKeyboardMarkup(row_width=2)
        
        for file in files[:10]:
            if file == main_file:
                kb.add(InlineKeyboardButton(f"⭐ {file}", callback_data=f"edit_file_{project_id}_{file}"))
            else:
                if file.endswith('.txt'):
                    kb.add(InlineKeyboardButton(f"📄 {file} (read only)", callback_data="none"))
                else:
                    kb.add(InlineKeyboardButton(f"📝 {file}", callback_data=f"edit_file_{project_id}_{file}"))
        
        kb.add(InlineKeyboardButton("🔍 More View", callback_data=f"more_view_{project_id}"))
        kb.add(InlineKeyboardButton("➕ Add New File (.py)", callback_data=f"add_file_{project_id}"))
        kb.add(InlineKeyboardButton("🔄 Resend Project", callback_data=f"resend_project_{project_id}"))
        kb.add(InlineKeyboardButton("📦 Download ZIP", callback_data=f"download_project_{project_id}"))
        kb.add(InlineKeyboardButton("🔙 Back", callback_data=f"view_{project_id}"))
        
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def more_view_files(self, call, project_id):
        proj = self.db.get_project(project_id)
        if not proj:
            self.bot.answer_callback_query(call.id, "Project not found")
            return
        
        pid, name, folder_path, main_file, proc_pid, status, created, last, port, user_id = proj
        folder = Path(folder_path)
        
        if not folder.exists():
            self.bot.edit_message_text("❌ Project folder not found", call.message.chat.id, call.message.message_id)
            return
        
        files = []
        file_sizes = []
        for item in folder.iterdir():
            if item.is_file() and item.name != "output.log":
                files.append(item.name)
                size_kb = item.stat().st_size / 1024
                if size_kb < 1024:
                    file_sizes.append(f"{size_kb:.1f} KB")
                else:
                    file_sizes.append(f"{size_kb/1024:.1f} MB")
        
        text = f"<b>📁 ALL FILES - {name}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        kb = InlineKeyboardMarkup(row_width=1)
        
        for i, file in enumerate(files):
            size = file_sizes[i] if i < len(file_sizes) else "Unknown"
            is_main = "⭐ " if file == main_file else "📄 "
            text += f"{is_main}<code>{file}</code> - {size}\n"
            if file.endswith('.txt'):
                kb.add(InlineKeyboardButton(f"📄 {file} (read only)", callback_data="none"))
            else:
                kb.add(InlineKeyboardButton(f"📥 Download {file}", callback_data=f"download_single_file_{project_id}_{file}"))
                kb.add(InlineKeyboardButton(f"🗑️ Delete {file}", callback_data=f"delete_file_{project_id}_{file}"))
        
        text += f"\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
        text += f"<b>Total Files:</b> {len(files)}\n"
        text += f"🔌 <b>Port:</b> <code>{port or 'N/A'}</code>\n"
        
        kb.add(InlineKeyboardButton("📦 Download All (ZIP)", callback_data=f"download_project_{project_id}"))
        kb.add(InlineKeyboardButton("🔙 Back", callback_data=f"edit_files_{project_id}"))
        
        if len(text) > 4000:
            temp_file = folder / "file_list.txt"
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(text)
            with open(temp_file, 'rb') as f:
                self.bot.send_document(call.message.chat.id, f, caption=f"📁 File list for {name}", reply_markup=kb)
            os.remove(temp_file)
            self.bot.delete_message(call.message.chat.id, call.message.message_id)
        else:
            self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def admin_more_view_files(self, call, project_id):
        proj = self.db.get_project(project_id)
        if not proj:
            self.bot.answer_callback_query(call.id, "Project not found")
            return
        
        pid, name, folder_path, main_file, proc_pid, status, created, last, port, user_id = proj
        folder = Path(folder_path)
        
        if not folder.exists():
            self.bot.edit_message_text("❌ Project folder not found", call.message.chat.id, call.message.message_id)
            return
        
        files = []
        file_sizes = []
        for item in folder.iterdir():
            if item.is_file() and item.name != "output.log":
                files.append(item.name)
                size_kb = item.stat().st_size / 1024
                if size_kb < 1024:
                    file_sizes.append(f"{size_kb:.1f} KB")
                else:
                    file_sizes.append(f"{size_kb/1024:.1f} MB")
        
        text = f"<b>📁 ALL FILES - {name}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        text += f"👤 <b>Owner:</b> <code>{user_id}</code>\n"
        text += f"📌 <b>Main File:</b> <code>{main_file}</code>\n"
        text += f"🔄 <b>Status:</b> {'🟢 Running' if status == 'running' else '🔴 Stopped'}\n"
        text += f"🔌 <b>Port:</b> <code>{port or 'N/A'}</code>\n\n"
        
        kb = InlineKeyboardMarkup(row_width=1)
        
        for i, file in enumerate(files):
            size = file_sizes[i] if i < len(file_sizes) else "Unknown"
            is_main = "⭐ " if file == main_file else "📄 "
            text += f"{is_main}<code>{file}</code> - {size}\n"
            if file.endswith('.txt'):
                kb.add(InlineKeyboardButton(f"📄 {file} (read only)", callback_data="none"))
            else:
                kb.add(InlineKeyboardButton(f"📥 Download {file}", callback_data=f"admin_download_single_{project_id}_{file}"))
                kb.add(InlineKeyboardButton(f"🗑️ Delete {file}", callback_data=f"admin_delete_file_{project_id}_{file}"))
        
        text += f"\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
        text += f"<b>Total Files:</b> {len(files)}\n"
        
        kb.add(InlineKeyboardButton("📦 Download All (ZIP)", callback_data=f"admin_download_zip_{project_id}"))
        kb.add(InlineKeyboardButton("🔙 Back", callback_data=f"admin_edit_files_{project_id}"))
        
        if len(text) > 4000:
            temp_file = folder / "admin_file_list.txt"
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(text)
            with open(temp_file, 'rb') as f:
                self.bot.send_document(call.message.chat.id, f, caption=f"📁 Admin File List - {name}", reply_markup=kb)
            os.remove(temp_file)
            self.bot.delete_message(call.message.chat.id, call.message.message_id)
        else:
            self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def download_single_file(self, call, project_id, filename):
        proj = self.db.get_project(project_id)
        if not proj:
            self.bot.answer_callback_query(call.id, "Project not found")
            return
        
        folder_path = proj[2]
        file_path = Path(folder_path) / filename
        
        if not file_path.exists():
            self.bot.answer_callback_query(call.id, "File not found")
            return
        
        try:
            with open(file_path, 'rb') as f:
                self.bot.send_document(
                    call.message.chat.id,
                    f,
                    caption=f"📄 <b>{filename}</b>\n📁 Project: <code>{proj[1]}</code>",
                    parse_mode='HTML'
                )
            self.bot.answer_callback_query(call.id, "✅ File sent!")
        except Exception as e:
            self.bot.answer_callback_query(call.id, f"❌ Error: {str(e)[:50]}")
    
    def edit_file_content(self, call, project_id, filename):
        proj = self.db.get_project(project_id)
        if not proj:
            self.bot.answer_callback_query(call.id, "Project not found")
            return
        
        if filename.endswith('.txt'):
            self.bot.answer_callback_query(call.id, "⚠️ Cannot edit .txt files!", show_alert=True)
            return
        
        folder_path = proj[2]
        file_path = Path(folder_path) / filename
        
        if not file_path.exists():
            self.bot.answer_callback_query(call.id, "File not found")
            return
        
        file_size = file_path.stat().st_size
        
        if file_size > 3000:
            with open(file_path, 'rb') as f:
                self.bot.send_document(
                    call.message.chat.id, 
                    f, 
                    caption=f"📄 <b>{filename}</b>\n⚠️ File too large to edit in message!\n📦 Size: {file_size / 1024:.2f} KB\n\nDownload and edit locally, then use 'Resend Project' to update.",
                    parse_mode='HTML'
                )
            
            kb = InlineKeyboardMarkup()
            kb.add(InlineKeyboardButton("🔄 Resend Project", callback_data=f"resend_project_{project_id}"))
            if call.data.startswith("admin_"):
                kb.add(InlineKeyboardButton("🔙 Back", callback_data=f"admin_edit_files_{project_id}"))
            else:
                kb.add(InlineKeyboardButton("🔙 Back", callback_data=f"edit_files_{project_id}"))
            
            self.bot.edit_message_text(
                f"⚠️ <b>{filename}</b> is too large ({file_size / 1024:.2f} KB) to edit directly.\n\n"
                f"📥 File sent as document.\n"
                f"💡 Edit locally and use Resend Project.",
                call.message.chat.id, 
                call.message.message_id, 
                reply_markup=kb, 
                parse_mode='HTML'
            )
            self.bot.answer_callback_query(call.id, "File sent as document!")
            return
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except:
            with open(file_path, 'r') as f:
                content = f.read()
        
        if len(content) > 3500:
            content = content[:3500] + "\n\n... [Truncated]"
        
        text = f"<b>✏️ EDITING: {filename}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        text += f"<code>{content}</code>\n\n"
        text += f"📝 Send the new content for this file:"
        
        self.file_edit_sessions[call.from_user.id] = {
            "action": "edit_content",
            "project_id": project_id,
            "file_path": filename
        }
        
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("🗑️ Delete File", callback_data=f"delete_file_{project_id}_{filename}"))
        kb.add(InlineKeyboardButton("⭐ Set as Main", callback_data=f"set_main_{project_id}_{filename}"))
        if call.data.startswith("admin_"):
            kb.add(InlineKeyboardButton("🔙 Back", callback_data=f"admin_edit_files_{project_id}"))
        else:
            kb.add(InlineKeyboardButton("🔙 Back", callback_data=f"edit_files_{project_id}"))
        
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def delete_file_prompt(self, call, project_id, filename):
        if filename.endswith('.txt'):
            self.bot.answer_callback_query(call.id, "⚠️ Cannot delete .txt files!", show_alert=True)
            return
        
        self.file_edit_sessions[call.from_user.id] = {
            "action": "delete_file_confirm",
            "project_id": project_id,
            "file_path": filename
        }
        
        self.bot.edit_message_text(
            f"⚠️ <b>WARNING!</b>\n\nAre you sure you want to delete <code>{filename}</code>?\nThis action cannot be undone!\n\nSend <b>yes</b> to confirm or <b>no</b> to cancel.",
            call.message.chat.id, call.message.message_id,
            parse_mode='HTML'
        )
    
    def set_main_file(self, call, project_id, filename):
        proj = self.db.get_project(project_id)
        if proj:
            folder_path = proj[2]
            file_path = Path(folder_path) / filename
            if file_path.exists():
                self.db.update_project_main_file(project_id, filename)
                self.db.update_status(project_id, "stopped")
                self.bot.answer_callback_query(call.id, f"✅ Main file set to {filename}")
                
                pid, name, folder, old_main, proc_pid, status, _, _, port, _ = proj
                if proc_pid and self.pm.is_running(proc_pid):
                    self.pm.stop_process(name, proc_pid)
                    time.sleep(1)
                if port and is_port_in_use(port):
                    port = get_available_port()
                ok, new_pid, msg = self.pm.start_process(folder, filename, name, port)
                if ok:
                    self.db.update_status(project_id, "running", new_pid)
                    self.db.update_port(project_id, port)
                    self.bot.send_message(call.message.chat.id, f"🔄 <b>{name}</b> restarted with new main file on port {port}!", parse_mode='HTML')
                
                if call.data.startswith("admin_"):
                    self.admin_show_project_files(call, project_id)
                else:
                    self.show_project_files(call, project_id)
            else:
                self.bot.answer_callback_query(call.id, "File not found!")
        else:
            self.bot.answer_callback_query(call.id, "Project not found")
    
    def download_project_zip(self, call, project_id):
        proj = self.db.get_project(project_id)
        if not proj:
            self.bot.answer_callback_query(call.id, "Project not found")
            return
        
        pid, name, folder_path, main_file, proc_pid, status, created, last, port, user_id = proj
        
        folder = Path(folder_path)
        if not folder.exists():
            self.bot.answer_callback_query(call.id, "Project folder not found")
            return
        
        zip_name = f"{name}_backup_{get_current_time().strftime('%Y%m%d_%H%M%S')}.zip"
        zip_path = BASE_DIR / zip_name
        
        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for file_path in folder.rglob("*"):
                    if file_path.is_file():
                        arcname = file_path.relative_to(folder)
                        zf.write(file_path, arcname)
            
            with open(zip_path, 'rb') as f:
                self.bot.send_document(
                    call.message.chat.id, 
                    f, 
                    caption=f"📦 <b>{name}</b> Project Backup\n📁 Size: {zip_path.stat().st_size / 1024:.2f} KB\n👤 Owner: <code>{user_id}</code>\n🔌 Port: <code>{port or 'N/A'}</code>\n📅 {get_current_time().strftime('%Y-%m-%d %H:%M:%S')}", 
                    parse_mode='HTML'
                )
            
            os.remove(zip_path)
            self.bot.answer_callback_query(call.id, "✅ Project downloaded!")
        except Exception as e:
            self.bot.answer_callback_query(call.id, f"❌ Error: {str(e)[:50]}")
            if zip_path.exists():
                os.remove(zip_path)

    def admin_download_dbs(self, call):
        zip_name = f"databases_backup_{get_current_time().strftime('%Y%m%d_%H%M%S')}.zip"
        zip_path = BASE_DIR / zip_name
        
        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                if DB_PATH.exists():
                    zf.write(DB_PATH, "panel.db")
                if USERS_DB_PATH.exists():
                    zf.write(USERS_DB_PATH, "users.db")
            
            with open(zip_path, 'rb') as f:
                self.bot.send_document(
                    call.message.chat.id, 
                    f, 
                    caption=f"📊 <b>Database Backup</b>\n📁 panel.db + users.db\n📅 {get_current_time().strftime('%Y-%m-%d %H:%M:%S')}", 
                    parse_mode='HTML'
                )
            
            os.remove(zip_path)
            self.bot.answer_callback_query(call.id, "✅ Databases downloaded!")
        except Exception as e:
            self.bot.answer_callback_query(call.id, f"❌ Error: {str(e)[:50]}")
            if zip_path.exists():
                os.remove(zip_path)

    def admin_show_details(self, call_or_msg, project_id):
        proj = self.db.get_project(project_id)
        if not proj:
            if isinstance(call_or_msg, telebot.types.CallbackQuery):
                self.bot.answer_callback_query(call_or_msg.id, "Project not found")
            return
        
        pid, name, folder, main_file, proc_pid, status, created, last_started, port, user_id = proj
        
        real_status = "running" if self.pm.is_running(proc_pid) else "stopped"
        if real_status != status:
            self.db.update_status(pid, real_status)
            status = real_status
        
        folder_path = Path(folder)
        file_count = len([f for f in folder_path.iterdir() if f.is_file() and f.name != "output.log"]) if folder_path.exists() else 0
        
        text = f"""<b>🤖 PROJECT: {name}</b>
━━━━━━━━━━━━━━━━━━━━━━━━

<b>📊 STATUS</b>
├ Status: {'🟢 RUNNING' if status=='running' else '🔴 STOPPED'}
├ Main File: <code>{main_file}</code>
├ PID: <code>{proc_pid or 'N/A'}</code>
├ Port: <code>{port or 'N/A'}</code>
└ 📁 Files: <code>{file_count}</code>

<b>👤 OWNER</b>
└ User ID: <code>{user_id}</code>

<b>📅 TIMES</b>
├ Created: {created[:10] if created else 'N/A'}
└ Last Start: {last_started[:10] if last_started else 'N/A'}"""
        
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(
            InlineKeyboardButton("📁 Files & More View", callback_data=f"admin_edit_files_{project_id}"),
            InlineKeyboardButton("📦 Download ZIP", callback_data=f"admin_download_zip_{project_id}"),
            InlineKeyboardButton("🔙 Back", callback_data="admin_hosted_db")
        )
        
        if isinstance(call_or_msg, telebot.types.CallbackQuery):
            self.bot.edit_message_text(text, call_or_msg.message.chat.id, call_or_msg.message.message_id, reply_markup=kb, parse_mode='HTML')
        else:
            self.bot.reply_to(call_or_msg, text, reply_markup=kb, parse_mode='HTML')
    
    def admin_show_project_files(self, call, project_id):
        proj = self.db.get_project(project_id)
        if not proj:
            self.bot.answer_callback_query(call.id, "Project not found")
            return
        
        pid, name, folder_path, main_file, proc_pid, status, created, last, port, user_id = proj
        folder = Path(folder_path)
        
        if not folder.exists():
            self.bot.edit_message_text("❌ Project folder not found", call.message.chat.id, call.message.message_id)
            return
        
        files = []
        for item in folder.iterdir():
            if item.is_file() and item.name != "output.log":
                files.append(item.name)
        
        text = f"<b>📁 PROJECT FILES: {name}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
        text += f"👤 <b>Owner:</b> <code>{user_id}</code>\n"
        text += f"📌 <b>Main File:</b> <code>{main_file}</code>\n"
        text += f"🔌 <b>Port:</b> <code>{port or 'N/A'}</code>\n\n"
        text += f"<b>📄 Files ({len(files)}):</b>\n"
        
        kb = InlineKeyboardMarkup(row_width=2)
        
        for file in files[:10]:
            if file == main_file:
                kb.add(InlineKeyboardButton(f"⭐ {file}", callback_data=f"admin_edit_file_{project_id}_{file}"))
            else:
                if file.endswith('.txt'):
                    kb.add(InlineKeyboardButton(f"📄 {file} (read only)", callback_data="none"))
                else:
                    kb.add(InlineKeyboardButton(f"📝 {file}", callback_data=f"admin_edit_file_{project_id}_{file}"))
        
        kb.add(InlineKeyboardButton("🔍 More View (All Files)", callback_data=f"admin_more_view_{project_id}"))
        kb.add(InlineKeyboardButton("➕ Add New File (.py)", callback_data=f"add_file_{project_id}"))
        kb.add(InlineKeyboardButton("🔄 Resend Project", callback_data=f"resend_project_{project_id}"))
        kb.add(InlineKeyboardButton("📦 Download ZIP", callback_data=f"admin_download_zip_{project_id}"))
        kb.add(InlineKeyboardButton("🔙 Back", callback_data=f"admin_view_{project_id}"))
        
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def admin_panel(self, call):
        text = """<b>🛠 ADMIN CONTROL PANEL</b>
━━━━━━━━━━━━━━━━━━━━━━━━

<b>👥 USER MANAGEMENT</b>
├ 🔍 User Details
├ ⚡ Add/Cut Host
├ ⛔ Ban/Unban User
├ 🔕 Mute/Unmute User
└ 💬 Message User

<b>📢 SYSTEM MANAGEMENT</b>
├ 📢 Broadcast Message
├ 👑 Admin Management
├ 📢 Force Channels
└ ⚙ Configuration

<b>📊 DATA MANAGEMENT</b>
├ 📊 Statistics
├ 📈 Database Backup
└ 🏪 Hosted Bots (ZIP + More View)

<b>🔒 SECURITY MANAGEMENT</b>
├ 🔒 Security Settings (Imports & Patterns)
└ 🔑 Admin Password & Bypass

<b>🔌 PORT MANAGEMENT</b>
└ 📊 View Used Ports

Select an option below:"""
        
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(
            InlineKeyboardButton("🔍 User Details", callback_data="admin_user_details"),
            InlineKeyboardButton("📊 Stats", callback_data="admin_stats"),
            InlineKeyboardButton("⚡ Add Host", callback_data="admin_add_host"),
            InlineKeyboardButton("➖ Cut Host", callback_data="admin_cut_host"),
            InlineKeyboardButton("🔕 Mute", callback_data="admin_mute"),
            InlineKeyboardButton("🔊 Unmute", callback_data="admin_unmute"),
            InlineKeyboardButton("⛔ Ban", callback_data="admin_ban"),
            InlineKeyboardButton("🔐 Unban", callback_data="admin_unban"),
            InlineKeyboardButton("💬 Message User", callback_data="admin_msg_user"),
            InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast"),
            InlineKeyboardButton("👑 Add Admin", callback_data="admin_add_admin"),
            InlineKeyboardButton("👑 Remove Admin", callback_data="admin_remove_admin"),
            InlineKeyboardButton("📋 List Admins", callback_data="admin_list_admins"),
            InlineKeyboardButton("📢 Add Channel", callback_data="admin_add_channel"),
            InlineKeyboardButton("📢 Remove Channel", callback_data="admin_remove_channel"),
            InlineKeyboardButton("📋 List Channels", callback_data="admin_list_channels"),
            InlineKeyboardButton("⚙ Configuration", callback_data="admin_config"),
            InlineKeyboardButton("📈 Database Backup", callback_data="admin_bot_db"),
            InlineKeyboardButton("🏪 Hosted Bots", callback_data="admin_hosted_db"),
            InlineKeyboardButton("🔒 Security Settings", callback_data="admin_security_settings"),
            InlineKeyboardButton("🔌 View Ports", callback_data="admin_ports"),
            InlineKeyboardButton("🔙 Back", callback_data="back")
        )
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def admin_list_admins(self, call):
        admins = self.user_db.get_all_admins()
        text = "<b>👑 ADMIN LIST</b>\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
        for admin in admins:
            _, uid, added_by, added_date = admin
            user = self.user_db.get_user(uid)
            name = user[2] if user else "Unknown"
            text += f"\n🆔 <code>{uid}</code> - {name}\n"
            text += f"   ├ Added by: <code>{added_by}</code>\n"
            text += f"   └ Date: {added_date[:10]}\n"
        
        if not admins:
            text += "\nNo admins found."
        
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def admin_list_channels(self, call):
        channels = self.user_db.get_force_channels()
        text = "<b>📢 FORCE JOIN CHANNELS/GROUPS</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        if channels:
            for ch, is_private in channels:
                text += f"\n• @{ch} ({'Private' if is_private else 'Public'})\n"
        else:
            text += "\nNo channels added."
        
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def admin_stats(self, call):
        users = self.user_db.get_all_users()
        projects = self.db.get_all_projects()
        total_balance = sum(u[6] for u in users)
        total_hosted = sum(u[7] for u in users)
        
        total_files = 0
        for proj in projects:
            if len(proj) >= 3:
                folder_path = proj[2]
                if Path(folder_path).exists():
                    total_files += len([f for f in Path(folder_path).iterdir() if f.is_file() and f.name != "output.log"])
        
        used_ports = get_all_used_ports()
        
        text = f"""<b>📊 SYSTEM STATISTICS</b>
━━━━━━━━━━━━━━━━━━━━━━━━

<b>👥 USER STATS</b>
├ 👥 Total Users: <code>{len(users)}</code>
├ 💰 Total Balance: <code>{total_balance}</code> Host
├ 🏪 Total Hosted: <code>{total_hosted}</code>
└ 👥 Total Referrals: <code>{sum(u[8] for u in users)}</code>

<b>🤖 BOT STATS</b>
├ 🤖 Total Bots: <code>{len(projects)}</code>
├ 🟢 Running: <code>{sum(1 for p in projects if p[5] == 'running')}</code>
├ 🔴 Stopped: <code>{sum(1 for p in projects if p[5] != 'running')}</code>
└ 📁 Total Files: <code>{total_files}</code>

<b>🔌 PORT STATS</b>
├ Used Ports: <code>{len(used_ports)}</code>
└ Available Range: <code>{PORT_RANGE_START}-{PORT_RANGE_END}</code>

<b>⚙ SYSTEM CONFIG</b>
├ 👑 Admins: <code>{len(self.user_db.get_all_admins())}</code>
├ 📢 Force Channels: <code>{len(self.user_db.get_force_channels())}</code>
├ 💰 Ref Bonus: <code>{self.user_db.get_config('ref_bonus')}</code> Host
└ 🎁 Free Limit: <code>{self.user_db.get_config('free_limit')}</code> Host"""
        
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("📄 Export TXT", callback_data="admin_export_stats"))
        kb.add(InlineKeyboardButton("🔙 Back", callback_data="admin_panel"))
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def export_stats(self, call):
        users = self.user_db.get_all_users()
        timestamp = get_current_time().strftime("%Y%m%d_%H%M%S")
        filename = f"stats_{timestamp}.txt"
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("BOT HOSTING PANEL - STATISTICS EXPORT\n")
            f.write(f"Generated: {get_current_time()}\n")
            f.write("="*60 + "\n\n")
            f.write("USER LIST\n")
            f.write("-"*60 + "\n")
            for user in users:
                _, uid, name, username, _, joined, balance, hosted, ref, income, _, banned, _ = user
                f.write(f"ID: {uid} | Name: {name} | @{username or 'N/A'}\n")
                f.write(f"Joined: {joined} | Balance: {balance} | Hosted: {hosted}\n")
                f.write(f"Referrals: {ref} | Income: {income} | Banned: {banned}\n")
                f.write("-"*40 + "\n")
        
        with open(filename, 'rb') as f:
            self.bot.send_document(call.message.chat.id, f, caption=f"📊 Statistics Export\n📅 {get_current_time().strftime('%Y-%m-%d %H:%M:%S')}")
        os.remove(filename)
        self.bot.answer_callback_query(call.id, "Export sent!")
    
    def admin_config(self, call):
        ref_bonus = self.user_db.get_config('ref_bonus')
        free_limit = self.user_db.get_config('free_limit')
        sec_status = "🟢 ON" if self.user_db.get_config('security_enabled') == 'true' else "🔴 OFF"
        stored_password = self.user_db.get_config('admin_password') or ADMIN_SECURITY_PASSWORD
        
        text = f"""<b>⚙ CONFIGURATION SETTINGS</b>
━━━━━━━━━━━━━━━━━━━━━━━━

<b>💰 REFERRAL SYSTEM</b>
├ Bonus per Referral: <code>{ref_bonus}</code> Host
└ New user bonus: <code>{ref_bonus}</code> Host

<b>🎁 HOSTING SYSTEM</b>
├ Free Host Limit: <code>{free_limit}</code> Host
└ Cost per Host: <code>1</code> Host

<b>🔒 SECURITY</b>
├ Security Checker: <b>{sec_status}</b>
└ Admin Password: <code>{'*' * len(stored_password)}</code>

<b>📢 OTHER SETTINGS</b>
└ FAQ: Editable

Click below to modify settings:"""
        
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(
            InlineKeyboardButton("💰 Set Ref Bonus", callback_data="admin_set_ref_bonus"),
            InlineKeyboardButton("🎁 Set Free Limit", callback_data="admin_set_free_limit"),
            InlineKeyboardButton("❓ Edit FAQ", callback_data="admin_edit_faq"),
            InlineKeyboardButton(f"🔒 Security: {sec_status}", callback_data="admin_toggle_security"),
            InlineKeyboardButton("🔒 Security Rules", callback_data="admin_security_settings"),
            InlineKeyboardButton("🔙 Back", callback_data="admin_panel")
        )
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def user_details_menu(self, call_or_msg, user_id_str):
        try:
            user_id = int(user_id_str)
        except:
            return
        
        user = self.user_db.get_user(user_id)
        if not user:
            if isinstance(call_or_msg, telebot.types.CallbackQuery):
                self.bot.answer_callback_query(call_or_msg.id, "User not found")
            return
        
        _, uid, full_name, username, photo_id, joined_date, balance, hosted_count, total_ref, ref_income, referred_by, is_banned, is_muted = user
        
        text = f"""<b>🔍 USER DETAILS</b>
━━━━━━━━━━━━━━━━━━━━━━━━

<b>📛 BASIC INFO</b>
├ 🆔 ID: <code>{uid}</code>
├ 📛 Name: {full_name}
└ 👤 Username: @{username if username else 'N/A'}

<b>💰 BALANCE INFO</b>
├ 💰 Host Balance: <code>{balance}</code>
└ 🏪 Hosted Count: <code>{hosted_count}</code>

<b>👥 REFERRAL INFO</b>
├ 👥 Total Referrals: <code>{total_ref}</code>
└ 💸 Referral Income: <code>{ref_income}</code> Host

<b>📅 ACCOUNT INFO</b>
├ 📅 Joined: {joined_date[:10]}
├ 🔒 Status: {'🔴 Banned' if is_banned else '🟢 Active'}
└ 🔇 Muted: {'Yes' if is_muted else 'No'}"""
        
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(
            InlineKeyboardButton("⚡ Add Host", callback_data=f"admin_addhostuser_{uid}"),
            InlineKeyboardButton("➖ Cut Host", callback_data=f"admin_cuthostuser_{uid}"),
            InlineKeyboardButton("⛔ Ban" if not is_banned else "🔐 Unban", callback_data=f"admin_banuser_{uid}" if not is_banned else f"admin_unbanuser_{uid}"),
            InlineKeyboardButton("🔕 Mute" if not is_muted else "🔊 Unmute", callback_data=f"admin_muteuser_{uid}" if not is_muted else f"admin_unmuteuser_{uid}"),
            InlineKeyboardButton("💬 Message", callback_data=f"admin_msguser_{uid}"),
            InlineKeyboardButton("🔙 Back", callback_data="admin_panel")
        )
        
        if isinstance(call_or_msg, telebot.types.CallbackQuery):
            self.bot.edit_message_text(text, call_or_msg.message.chat.id, call_or_msg.message.message_id, reply_markup=kb, parse_mode='HTML')
        else:
            self.bot.reply_to(call_or_msg, text, reply_markup=kb, parse_mode='HTML')
    
    def show_list(self, call, ftype):
        uid = call.from_user.id
        projects = self.db.get_user_projects(uid)
        
        if ftype == "running":
            projects = [p for p in projects if p[5] == 'running']
        elif ftype == "stopped":
            projects = [p for p in projects if p[5] != 'running']
        
        if not projects:
            self.bot.edit_message_text("❌ No projects found.", call.message.chat.id, call.message.message_id)
            return
        
        kb = InlineKeyboardMarkup(row_width=1)
        for p in projects:
            pid, name, _, _, proc_pid, status, _, _, port, _ = p
            if status == "running" and not self.pm.is_running(proc_pid):
                self.db.update_status(pid, "stopped")
                status = "stopped"
            emoji = "🟢" if status == "running" else "🔴"
            kb.add(InlineKeyboardButton(f"{emoji} {name} (Port: {port or 'N/A'})", callback_data=f"view_{pid}"))
        
        kb.add(InlineKeyboardButton("🔙 Back", callback_data="back"))
        self.bot.edit_message_text(f"<b>📋 YOUR PROJECTS ({len(projects)})</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\nClick a project to manage:", 
                                   call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def show_details(self, call, pid):
        p = self.db.get_project(pid)
        if not p:
            self.bot.answer_callback_query(call.id, "Project not found")
            return
        
        pid, name, folder, main_file, proc_pid, status, created, last_started, port, user_id = p
        
        real_status = "running" if self.pm.is_running(proc_pid) else "stopped"
        if real_status != status:
            self.db.update_status(pid, real_status)
            status = real_status
        
        text = f"""<b>🤖 PROJECT: {name}</b>
━━━━━━━━━━━━━━━━━━━━━━━━

<b>📊 STATUS</b>
├ Status: {'🟢 RUNNING' if status=='running' else '🔴 STOPPED'}
├ Main File: <code>{main_file}</code>
├ PID: <code>{proc_pid or 'N/A'}</code>
└ Port: <code>{port or 'N/A'}</code>

<b>📅 TIMES</b>
├ Created: {created[:10] if created else 'N/A'}
└ Last Start: {last_started[:10] if last_started else 'N/A'}"""
        
        kb = InlineKeyboardMarkup(row_width=2)
        kb.add(
            InlineKeyboardButton("▶️ Start", callback_data=f"start_{pid}"),
            InlineKeyboardButton("⏸️ Stop", callback_data=f"stop_{pid}"),
            InlineKeyboardButton("🔄 Restart", callback_data=f"restart_{pid}"),
            InlineKeyboardButton("📄 Logs", callback_data=f"logs_{pid}"),
            InlineKeyboardButton("📁 Files", callback_data=f"edit_files_{pid}"),
            InlineKeyboardButton("📦 Download ZIP", callback_data=f"download_project_{pid}"),
            InlineKeyboardButton("🗑️ Delete", callback_data=f"delete_{pid}"),
            InlineKeyboardButton("🔙 Back", callback_data="list")
        )
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def start_project(self, call, pid):
        p = self.db.get_project(pid)
        if not p: 
            return
        pid, name, folder, main_file, proc_pid, status, _, _, port, _ = p
        self.bot.edit_message_text(f"🚀 Starting <code>{name}</code>...", call.message.chat.id, call.message.message_id, parse_mode='HTML')
        
        if self.pm.is_running(proc_pid):
            self.bot.edit_message_text("⚠️ Already running", call.message.chat.id, call.message.message_id)
        else:
            if not port or is_port_in_use(port):
                port = get_available_port()
            ok, new_pid, msg = self.pm.start_process(folder, main_file, name, port)
            if ok:
                self.db.update_status(pid, "running", new_pid)
                self.db.update_port(pid, port)
                self.bot.edit_message_text(f"✅ <code>{name}</code> started (PID {new_pid}, Port {port})", call.message.chat.id, call.message.message_id, parse_mode='HTML')
            else:
                self.bot.edit_message_text(f"❌ Failed: <code>{msg}</code>", call.message.chat.id, call.message.message_id, parse_mode='HTML')
        self.show_details(call, pid)
    
    def stop_project(self, call, pid):
        p = self.db.get_project(pid)
        if not p: 
            return
        pid, name, folder, main_file, proc_pid, status, _, _, port, _ = p
        
        if proc_pid and self.pm.is_running(proc_pid):
            ok, msg = self.pm.stop_process(name, proc_pid)
            if ok:
                self.db.update_status(pid, "stopped")
                if port in USED_PORTS:
                    USED_PORTS.discard(port)
                self.bot.edit_message_text(f"⏸️ <code>{name}</code> stopped", call.message.chat.id, call.message.message_id, parse_mode='HTML')
            else:
                self.bot.edit_message_text(f"❌ Stop failed: <code>{msg}</code>", call.message.chat.id, call.message.message_id, parse_mode='HTML')
        else:
            self.db.update_status(pid, "stopped")
            if port in USED_PORTS:
                USED_PORTS.discard(port)
            self.bot.edit_message_text(f"⏸️ <code>{name}</code> marked stopped", call.message.chat.id, call.message.message_id, parse_mode='HTML')
        self.show_details(call, pid)
    
    def restart_project(self, call, pid):
        p = self.db.get_project(pid)
        if not p: 
            return
        pid, name, folder, main_file, proc_pid, status, _, _, port, _ = p
        self.bot.edit_message_text(f"🔄 Restarting <code>{name}</code>...", call.message.chat.id, call.message.message_id, parse_mode='HTML')
        
        if not port or is_port_in_use(port):
            port = get_available_port()
        
        ok, new_pid, msg = self.pm.restart_process(folder, main_file, name, proc_pid, port)
        if ok:
            self.db.update_status(pid, "running", new_pid)
            self.db.update_port(pid, port)
            self.bot.edit_message_text(f"✅ <code>{name}</code> restarted (PID {new_pid}, Port {port})", call.message.chat.id, call.message.message_id, parse_mode='HTML')
        else:
            self.bot.edit_message_text(f"❌ Restart failed: <code>{msg}</code>", call.message.chat.id, call.message.message_id, parse_mode='HTML')
        self.show_details(call, pid)
    
    def show_logs(self, call, pid):
        p = self.db.get_project(pid)
        if not p: 
            return
        _, name, folder, _, _, _, _, _, _, _ = p
        logs = self.pm.get_logs(folder, 50)
        
        if len(logs) > 3800:
            logs = logs[-3800:] + "\n\n[Truncated]"
        
        text = f"<b>📄 LOGS: {name}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━\n<code>{logs}</code>"
        kb = InlineKeyboardMarkup()
        kb.add(InlineKeyboardButton("🔙 Back", callback_data=f"view_{pid}"))
        self.bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=kb, parse_mode='HTML')
    
    def finalize_upload(self, msg, uid):
        session = self.user_sessions[uid]
        temp_file = Path(session["temp_file"])
        file_name = session["file_name"]
        name = session["name"]
        
        folder = BOTS_DIR / f"{uid}_{name}"
        if folder.exists():
            self.bot.reply_to(msg, "❌ Project with this name already exists!", parse_mode='HTML')
            temp_file.unlink()
            del self.user_sessions[uid]
            return
        
        folder.mkdir()
        
        dest_file = folder / file_name
        shutil.copy(temp_file, dest_file)
        temp_file.unlink()
        
        if session.get("requirements"):
            req_path = Path(session["requirements"])
            shutil.copy(req_path, folder / "requirements.txt")
            req_path.unlink()
        
        if file_name.endswith('.zip'):
            self.bot.reply_to(msg, "📦 <b>Extracting files...</b>", parse_mode='HTML')
            with zipfile.ZipFile(dest_file, 'r') as zf:
                zf.extractall(folder)
            os.remove(dest_file)
        
        py_files = list(folder.glob("*.py"))
        if not py_files:
            self.bot.reply_to(msg, "❌ No <code>.py</code> file found!", parse_mode='HTML')
            shutil.rmtree(folder)
            del self.user_sessions[uid]
            return
        
        main_file = py_files[0].name
        port = get_available_port()
        
        self.bot.reply_to(msg, f"🚀 <b>Starting bot on port {port}...</b>", parse_mode='HTML')
        ok, pid, msg_txt = self.pm.start_process(str(folder), main_file, name, port)
        
        if ok:
            self.db.add_project(name, str(folder), main_file, pid, port, uid)
            self.user_db.increment_hosted_count(uid)
            self.bot.reply_to(
                msg, 
                f"✅ <b>{name}</b> deployed successfully!\n\n"
                f"📄 <b>Main File:</b> <code>{main_file}</code>\n"
                f"🆔 <b>Process ID:</b> <code>{pid}</code>\n"
                f"🔌 <b>Port:</b> <code>{port}</code>\n\n"
                f"📊 <b>Remaining Balance:</b> {self.user_db.get_host_balance(uid)} Host",
                parse_mode='HTML'
            )
        else:
            self.bot.reply_to(msg, f"❌ <b>Failed to start:</b>\n<code>{msg_txt}</code>", parse_mode='HTML')
            shutil.rmtree(folder)
        
        if uid in self.security_bypass_sessions:
            self.security_bypass_sessions[uid] = False
        
        del self.user_sessions[uid]

    # ========== SEND BROADCAST METHOD ==========
    def send_broadcast(self, msg, broadcast_msg):
        users = self.user_db.get_all_users()
        success = 0
        failed = 0
        
        status_msg = self.bot.reply_to(msg, "📢 <b>Broadcast started...</b>\n\nSending messages to all users...", parse_mode='HTML')
        
        for user in users:
            try:
                target_id = user[1]
                
                if broadcast_msg.text:
                    self.bot.send_message(target_id, broadcast_msg.text, parse_mode='HTML')
                elif broadcast_msg.photo:
                    caption = broadcast_msg.caption or ""
                    self.bot.send_photo(target_id, broadcast_msg.photo[-1].file_id, caption=caption, parse_mode='HTML')
                elif broadcast_msg.video:
                    caption = broadcast_msg.caption or ""
                    self.bot.send_video(target_id, broadcast_msg.video.file_id, caption=caption, parse_mode='HTML')
                elif broadcast_msg.document:
                    caption = broadcast_msg.caption or ""
                    self.bot.send_document(target_id, broadcast_msg.document.file_id, caption=caption, parse_mode='HTML')
                elif broadcast_msg.audio:
                    caption = broadcast_msg.caption or ""
                    self.bot.send_audio(target_id, broadcast_msg.audio.file_id, caption=caption, parse_mode='HTML')
                elif broadcast_msg.voice:
                    caption = broadcast_msg.caption or ""
                    self.bot.send_voice(target_id, broadcast_msg.voice.file_id, caption=caption, parse_mode='HTML')
                elif broadcast_msg.animation:
                    caption = broadcast_msg.caption or ""
                    self.bot.send_animation(target_id, broadcast_msg.animation.file_id, caption=caption, parse_mode='HTML')
                elif broadcast_msg.sticker:
                    self.bot.send_sticker(target_id, broadcast_msg.sticker.file_id)
                elif broadcast_msg.location:
                    self.bot.send_location(target_id, broadcast_msg.location.latitude, broadcast_msg.location.longitude)
                elif broadcast_msg.poll:
                    self.bot.send_poll(target_id, broadcast_msg.poll.question, [opt.text for opt in broadcast_msg.poll.options])
                
                success += 1
                time.sleep(0.05)
            except Exception as e:
                failed += 1
        
        self.bot.edit_message_text(
            f"✅ <b>Broadcast Completed!</b>\n\n"
            f"┌─────────────────\n"
            f"│ 📨 <b>Sent to:</b> {success}\n"
            f"│ ❌ <b>Failed:</b> {failed}\n"
            f"│ 👥 <b>Total:</b> {len(users)}\n"
            f"└─────────────────",
            status_msg.chat.id, status_msg.message_id, parse_mode='HTML'
        )

    def run(self):
        print("="*60)
        print("🤖 BOT HOSTING PANEL - ULTIMATE PROFESSIONAL EDITION (FINAL FIXED)")
        print("="*60)
        print(f"✅ Bot started successfully!")
        print(f"👑 Master Admin ID: {MASTER_ADMIN_ID}")
        print(f"🔒 Security Checker: {self.user_db.get_config('security_enabled')}")
        print(f"🔌 Port Range: {PORT_RANGE_START}-{PORT_RANGE_END}")
        print("="*60)
        
        try:
            self.bot.infinity_polling(timeout=30, long_polling_timeout=60)
        except KeyboardInterrupt:
            print("\n👋 Shutting down...")
            self.db.close()
            self.user_db.close()
            sys.exit(0)
        except Exception as e:
            print(f"❌ Error: {e}")
            self.db.close()
            self.user_db.close()
            sys.exit(1)

if __name__ == "__main__":
    bot = HostingBot()
    bot.run()
