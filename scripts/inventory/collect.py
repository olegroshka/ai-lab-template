# For agents: run once on each machine during onboarding, and again after a hardware change. See runbooks/onboard-node.md.
"""Read-only machine inventory for Windows, Linux and macOS, redacted before anything is written.

    python scripts/inventory/collect.py --node <node> --out inventory/nodes/<node> [--baseline <commit>]

Writes <UTC>-inventory.json and <UTC>-inventory.md into --out, and never overwrites a file.
It reads system files, the registry and a few read-only commands (nvidia-smi queries, sysctl, system_profiler),
each with a timeout. It needs no admin rights, opens no network connection, starts or stops nothing and loads
no model. Engines and tools are found by looking them up on PATH; they are not run.
User names, the host name, home paths, serial numbers, UUIDs, MAC addresses and IP addresses are redacted.
Standard library only.
"""
from __future__ import annotations

import argparse
import ctypes
import getpass
import ipaddress
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

VERSION = "collect.py/1.1"
TIMEOUT = 15
NODE_RE = re.compile(r"^[a-z][a-z0-9-]{0,39}$")
# Looked up on PATH only. Versions are left for the node agent to add from each engine's own --version, once released.
ENGINES = {
    "llama-server": "llama.cpp server", "llama-cli": "llama.cpp CLI", "llama-swap": "llama-swap",
    "ollama": "Ollama", "lms": "LM Studio CLI", "vllm": "vLLM", "mlx_lm.server": "MLX LM server",
    "koboldcpp": "KoboldCpp", "whisper-server": "whisper.cpp server", "whisper-cli": "whisper.cpp CLI",
    "litellm": "LiteLLM",
}
TOOLS = {
    "git": "Git", "docker": "Docker", "podman": "Podman", "nvidia-smi": "NVIDIA driver tool",
    "nvcc": "CUDA compiler", "rocm-smi": "ROCm tool", "tailscale": "Tailscale", "wg": "WireGuard",
    "zerotier-cli": "ZeroTier", "wsl": "WSL", "uv": "uv", "conda": "conda",
}
LINUX_FS = {"ext2", "ext3", "ext4", "xfs", "btrfs", "zfs", "f2fs", "ntfs", "ntfs3", "fuseblk", "vfat", "exfat", "bcachefs"}
PCI_VENDORS = {"0x10de": "NVIDIA", "0x1002": "AMD", "0x8086": "Intel"}
KEEP = {"schema_version", "kind", "node", "observed_at", "collector", "baseline_commit"}  # written by us, never redacted
VERSION_KEYS = {"driver", "version", "release"}  # OS and driver versions: no names or addresses, and dotted numbers


# ---- redaction ------------------------------------------------------------------------------

class Redactor:
    """Replaces identifying values with placeholders and counts each replacement."""

    def __init__(self, users=None, hosts=None, homes=None):
        self.count = 0
        users = set(users if users is not None else _current_users())
        hosts = set(hosts if hosts is not None else _current_hosts())
        homes = set(homes if homes is not None else {str(Path.home())})
        self.rules = []
        for home in sorted(homes, key=len, reverse=True):
            for form in {home, home.replace("\\", "/")}:
                if len(form) > 3:
                    self.rules.append((re.compile(re.escape(form), re.I), "<home>"))
        name = r"[^\\/\s\"'<>|:*?]+"
        self.rules += [
            (re.compile(r"[A-Za-z]:(?:\\\\|\\|/)+Users(?:\\\\|\\|/)+" + name, re.I), "<home>"),
            (re.compile(r"(?<![\w.])/(?:home|Users)/" + name), "<home>"),
            (re.compile(r"(?<![\w.])/(?:run/)?media/" + name), "/media/<user>"),
            (re.compile(r"\bGPU-[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}\b"), "<uuid>"),
            (re.compile(r"\b[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}\b"), "<uuid>"),
            (re.compile(r"(?i)\b(serial(?:[ _-]?(?:number|no))?\b[\"']?\s*[:=]\s*[\"']?)[^\s,;\"']+"), r"\1<serial>"),
            (re.compile(r"(?<![\w:-])[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}(?![\w:-])"), "<mac>"),
        ]
        # Longest first, so a host named after its user ("<user>-desk") is replaced whole.
        names = {v: "<host>" for v in hosts if v and len(v) >= 2}
        names.update({v: "<user>" for v in users if v and len(v) >= 2})
        self.names = [(name_pattern(v), names[v]) for v in sorted(names, key=len, reverse=True)]

    def text(self, value, key=None):
        for rx, placeholder in self.rules:
            value, n = rx.subn(placeholder, value)
            self.count += n
        if key in VERSION_KEYS:
            return value  # e.g. a host named like the OS must not turn "Ubuntu 24.04" into "<host> 24.04"
        for rx, placeholder in self.names:
            value, n = rx.subn(placeholder, value)
            self.count += n
        return self._ips(value)

    def _ips(self, value):
        def v4(m):
            try:
                ipaddress.IPv4Address(m.group(0))
            except ValueError:
                return m.group(0)
            self.count += 1
            return "<ip>"

        def v6(m):
            raw = m.group(0)
            if len([g for g in raw.split(":") if g]) < 2:
                return raw
            try:
                ipaddress.IPv6Address(raw.split("%")[0])
            except ValueError:
                return raw
            self.count += 1
            return "<ip>"

        value = re.sub(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.]*\w)", v4, value)
        return re.sub(r"(?<![\w:.])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?:%\w+)?(?![\w:])", v6, value)

    def record(self, value, key=None):
        if key in KEEP:
            return value
        if isinstance(value, str):
            return self.text(value, key)
        if isinstance(value, list):
            return [self.record(item, key) for item in value]
        if isinstance(value, dict):
            return {k: self.record(v, k) for k, v in value.items()}
        return value


def name_pattern(value):
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", re.I)


def _current_users():
    names = {os.environ.get(var) for var in ("USER", "USERNAME", "LOGNAME")}
    try:
        names.add(getpass.getuser())
    except Exception:  # no user database entry, e.g. in some containers
        pass
    names.add(Path.home().name)
    return {n for n in names if n and n.lower() not in {"root", "user", "admin", "administrator"}}


def _current_hosts():
    hosts = {os.environ.get("COMPUTERNAME"), platform.node()}
    try:
        hosts.add(socket.gethostname())  # local call; no network
    except OSError:
        pass
    return {h for h in hosts if h} | {h.split(".")[0] for h in hosts if h}


# ---- probes ---------------------------------------------------------------------------------

def run(argv):
    """Run one read-only command with a timeout; its stdout, or None on any failure."""
    try:
        done = subprocess.run(argv, capture_output=True, timeout=TIMEOUT, check=False, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


def read_text(path, limit=1 << 20):
    try:
        with open(path, encoding="utf-8", errors="replace") as stream:
            return stream.read(limit)
    except OSError:
        return None


def to_int(value):
    try:
        return int(str(value).strip().split()[0])
    except (ValueError, IndexError, TypeError):
        return None


def os_facts(system):
    facts = {"family": {"Windows": "windows", "Linux": "linux", "Darwin": "macos"}.get(system, "other"),
             "release": None, "version": None, "arch": platform.machine() or None}
    if system == "Linux":
        text = read_text("/etc/os-release") or ""
        m = re.search(r'^PRETTY_NAME="?([^"\n]+)"?', text, re.M)
        facts["release"] = m.group(1) if m else None
        facts["version"] = "kernel " + platform.release()
    elif system == "Windows":
        release, version = platform.release(), platform.version()
        build = to_int(version.split(".")[-1]) if version else None  # "10.0.22631" gives 22631
        if release == "10" and build and build >= 22000:
            release = "11"  # Python before 3.12 calls Windows 11 "10"; build 22000 is the first Windows 11
        facts["release"] = "Windows " + release
        facts["version"] = version
    elif system == "Darwin":
        facts["release"] = "macOS " + (platform.mac_ver()[0] or "unknown")
        facts["version"] = "Darwin " + platform.release()
    return facts


def cpu_model(system):
    if system == "Linux":
        text = read_text("/proc/cpuinfo") or ""
        for key in ("model name", "Model", "Hardware", "cpu model"):
            m = re.search(r"^" + key + r"\s*:\s*(.+)$", text, re.M)
            if m:
                return m.group(1).strip()
    elif system == "Windows":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    elif system == "Darwin":
        out = run(["sysctl", "-n", "machdep.cpu.brand_string"])
        if out and out.strip():
            return out.strip()
    return platform.processor() or None


def memory_bytes(system):
    if system == "Linux":
        m = re.search(r"^MemTotal:\s*(\d+)\s*kB", read_text("/proc/meminfo") or "", re.M)
        return int(m.group(1)) * 1024 if m else None
    if system == "Windows":
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                (n, ctypes.c_uint64) for n in ("total_phys", "avail_phys", "total_page", "avail_page",
                                               "total_virtual", "avail_virtual", "avail_extended")]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(status.total_phys)
        return None
    if system == "Darwin":
        return to_int(run(["sysctl", "-n", "hw.memsize"]))
    return None


def nvidia_gpus():
    smi = shutil.which("nvidia-smi")
    out = run([smi, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"]) if smi else None
    gpus = []
    for row in (out or "").splitlines():
        cells = [c.strip() for c in row.split(",")]
        if len(cells) == 3 and cells[0]:
            gpus.append({"vendor": "NVIDIA", "model": cells[0], "memory_mib": to_int(cells[1]),
                         "driver": cells[2] or None, "source": "nvidia-smi --query-gpu"})
    return gpus


def linux_gpus(skip_nvidia):
    gpus = []
    for card in sorted(Path("/sys/class/drm").glob("card[0-9]*")):
        if "-" in card.name:
            continue  # a connector such as card0-HDMI-A-1
        device = card / "device"
        vendor_id = (read_text(device / "vendor") or "").strip()
        vendor = PCI_VENDORS.get(vendor_id, vendor_id or None)
        if vendor == "NVIDIA" and skip_nvidia:
            continue
        vram = to_int(read_text(device / "mem_info_vram_total"))
        driver = device / "driver"
        name = (read_text(device / "product_name") or "").strip()  # some drivers, such as amdgpu, give one
        pci = "PCI device " + (read_text(device / "device") or "unknown").strip() + "; look the name up with lspci -nn"
        gpus.append({"vendor": vendor, "model": name or pci,
                     "memory_mib": vram // (1 << 20) if vram else None,
                     "driver": driver.resolve().name if driver.exists() else None,
                     "source": "/sys/class/drm"})
    return gpus


def windows_gpus(skip_nvidia):
    try:
        import winreg
    except ImportError:
        return []
    gpus = []
    path = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path)
    except OSError:
        return gpus
    with root:
        for i in range(64):
            try:
                sub = winreg.EnumKey(root, i)
            except OSError:
                break
            if not sub.isdigit():
                continue
            try:
                with winreg.OpenKey(root, sub) as key:
                    values = {}
                    for name in ("DriverDesc", "DriverVersion", "ProviderName",
                                 "HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
                        try:
                            values[name] = winreg.QueryValueEx(key, name)[0]
                        except OSError:
                            pass
            except OSError:
                continue
            desc = values.get("DriverDesc")
            if not desc or (skip_nvidia and "nvidia" in desc.lower()):
                continue
            size = values.get("HardwareInformation.qwMemorySize", values.get("HardwareInformation.MemorySize"))
            if isinstance(size, bytes):
                size = int.from_bytes(size[:8], "little")
            gpus.append({"vendor": values.get("ProviderName"), "model": desc,
                         "memory_mib": int(size) // (1 << 20) if isinstance(size, int) and size > 0 else None,
                         "driver": values.get("DriverVersion"), "source": "Windows display adapter registry"})
    return gpus


def mac_gpus():
    out = run(["system_profiler", "SPDisplaysDataType", "-json"])
    try:
        items = json.loads(out or "{}").get("SPDisplaysDataType", [])
    except ValueError:
        return []
    gpus = []
    for item in items:
        vram = item.get("spdisplays_vram") or item.get("spdisplays_vram_shared") or ""
        m = re.match(r"(\d+)\s*(GB|MB)", str(vram))
        mib = (int(m.group(1)) * (1024 if m.group(2) == "GB" else 1)) if m else None
        gpus.append({"vendor": item.get("spdisplays_vendor") or None, "model": item.get("sppci_model") or None,
                     "memory_mib": mib, "driver": None,
                     "source": "system_profiler SPDisplaysDataType" + ("" if mib else "; unified memory, see RAM")})
    return gpus


def gpu_list(system):
    gpus = nvidia_gpus()
    if system == "Linux":
        gpus += linux_gpus(skip_nvidia=bool(gpus))
    elif system == "Windows":
        gpus += windows_gpus(skip_nvidia=bool(gpus))
    elif system == "Darwin":
        gpus += mac_gpus()
    return gpus


def disk_list(system):
    mounts = []
    if system == "Linux":
        seen = set()
        for line in (read_text("/proc/mounts") or "").splitlines():
            parts = line.split()
            if len(parts) < 3 or parts[2] not in LINUX_FS or parts[0] in seen:
                continue
            if parts[1].startswith(("/snap/", "/var/lib/docker", "/boot/efi")):
                continue
            seen.add(parts[0])
            mounts.append((parts[1].replace("\\040", " "), parts[2]))
    elif system == "Windows":
        kernel = ctypes.windll.kernel32
        mask = kernel.GetLogicalDrives()
        for i in range(26):
            if mask & (1 << i):
                root = f"{chr(65 + i)}:\\"
                if kernel.GetDriveTypeW(root) == 3:  # fixed disks only; no network shares or empty card readers
                    fs = ctypes.create_unicode_buffer(64)
                    ok = kernel.GetVolumeInformationW(root, None, 0, None, None, None, fs, 64)
                    mounts.append((root, fs.value if ok else None))
    elif system == "Darwin":
        mounts.append(("/", None))
        # Local volumes only: a network share under /Volumes would mean network I/O, and its name may be personal.
        for line in (run(["mount"]) or "").splitlines():
            m = re.match(r"^\S+ on (/Volumes/.+) \(([^,)]+)((?:, [^,)]+)*)\)$", line)
            if m and "local" in [option.strip() for option in m.group(3).split(",")]:
                mounts.append((m.group(1), m.group(2)))
    else:
        mounts.append(("/", None))
    disks = []
    for mount, fs in mounts:
        try:
            usage = shutil.disk_usage(mount)
        except OSError:
            continue
        disks.append({"mount": mount, "filesystem": fs, "total_bytes": usage.total, "free_bytes": usage.free})
    return disks


def found_on_path(table):
    found = []
    for command, name in table.items():
        path = shutil.which(command)
        if path:
            found.append({"name": name, "path": path})
    return found


def collect(node, baseline=None, now=None):
    """The raw facts, before redaction."""
    system = platform.system()
    now = now or datetime.now(timezone.utc)
    record = {
        "schema_version": 1,
        "kind": "inventory",
        "node": node,
        "observed_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "collector": VERSION,
        "baseline_commit": baseline,
        "os": os_facts(system),
        "cpu": {"model": cpu_model(system), "logical_cores": os.cpu_count()},
        "memory": {"total_bytes": memory_bytes(system)},
        "gpus": gpu_list(system),
        "disks": disk_list(system),
        "engines": found_on_path(ENGINES),
        "tools": found_on_path(TOOLS) + [{"name": "Python " + platform.python_version(), "path": sys.executable}],
    }
    unknown = [f"{section}.{key}" for section in ("os", "cpu", "memory")
               for key, value in record[section].items() if value is None]
    if not record["gpus"]:
        unknown.append("gpus: none found by nvidia-smi or the OS; check by hand if the machine has one")
    unknown += ["engine versions: not queried; add them from each engine's own --version once released",
                "GPU power limits, PCIe link and memory channels: not collected"]
    record["unknown"] = unknown
    return record


def redact(record, redactor=None):
    redactor = redactor or Redactor()
    clean = redactor.record(record)
    clean["redactions"] = redactor.count
    return clean


# ---- output ---------------------------------------------------------------------------------

def gib(n):
    return "unknown" if n is None else f"{n / (1 << 30):.1f} GiB"


def markdown(record):
    r = record
    lines = [
        f"*For agents and the owner: inventory of {r['node']} at {r['observed_at']}, from {r['collector']}. "
        "A dated record: never edit it; write a new one.*",
        "",
        f"# Inventory of {r['node']}, {r['observed_at']}",
        "",
        f"- **Baseline commit:** {r['baseline_commit'] or 'not given'}",
        f"- **OS:** {r['os']['release'] or 'unknown'} ({r['os']['version'] or 'unknown'}), {r['os']['arch'] or 'unknown'}",
        f"- **CPU:** {r['cpu']['model'] or 'unknown'}, {r['cpu']['logical_cores'] or 'unknown'} logical cores",
        f"- **RAM:** {gib(r['memory']['total_bytes'])}",
        f"- **Redactions made:** {r['redactions']}",
        "",
        "## GPUs",
        "",
        "| Vendor | Model | Memory | Driver | Source |",
        "|---|---|---|---|---|",
    ]
    for g in r["gpus"] or [{"vendor": "none found", "model": "", "memory_mib": None, "driver": "", "source": ""}]:
        memory = f"{g['memory_mib']} MiB" if g["memory_mib"] else "unknown"
        lines.append(f"| {g['vendor'] or 'unknown'} | {g['model'] or ''} | {memory} | {g['driver'] or ''} | {g['source']} |")
    lines += ["", "## Disks", "", "| Mount | Filesystem | Size | Free |", "|---|---|---|---|"]
    for d in r["disks"]:
        lines.append(f"| `{d['mount']}` | {d['filesystem'] or 'unknown'} | {gib(d['total_bytes'])} | {gib(d['free_bytes'])} |")
    for title, key in (("Engines found on PATH", "engines"), ("Tools found", "tools")):
        lines += ["", f"## {title}", ""]
        lines += [f"- {e['name']}: `{e['path']}`" for e in r[key]] or ["- none"]
    lines += ["", "## Unknown", ""] + [f"- {u}" for u in r["unknown"]]
    return "\n".join(lines) + "\n"


def write_record(record, out_dir):
    """Write <stamp>-inventory.json and .md; refuse to replace either. Returns both paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = record["observed_at"].replace("-", "").replace(":", "")
    paths = (out_dir / f"{stamp}-inventory.json", out_dir / f"{stamp}-inventory.md")
    for path in paths:
        if path.exists():
            raise FileExistsError(f"{path.name} exists; records are never overwritten")
    with open(paths[0], "x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    with open(paths[1], "x", encoding="utf-8", newline="\n") as stream:
        stream.write(markdown(record))
    return paths


def leftovers(record, names):
    """User or host names still present after redaction, outside the fields that cannot hold them (should be none)."""
    def strip(value, key=None):
        if key in KEEP or key in VERSION_KEYS:
            return None
        if isinstance(value, dict):
            return {k: strip(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [strip(v, key) for v in value]
        return value
    text = json.dumps(strip(record), ensure_ascii=False)
    return sorted(v for v in names if v and len(v) >= 2 and name_pattern(v).search(text))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--node", required=True, help="this machine's node id, as in owner.md")
    parser.add_argument("--out", required=True, type=Path, help="folder for the record, e.g. inventory/nodes/<node>")
    parser.add_argument("--baseline", help="the commit you started from: git rev-parse HEAD")
    args = parser.parse_args(argv)
    if not NODE_RE.fullmatch(args.node):
        parser.error("--node: lowercase letters, digits and hyphens, starting with a letter")
    if args.baseline and not re.fullmatch(r"[0-9a-f]{7,64}", args.baseline):
        parser.error("--baseline: a commit id in hex")
    users, hosts = _current_users(), _current_hosts()
    record = redact(collect(args.node, args.baseline), Redactor(users, hosts))
    left = leftovers(record, users | hosts)
    if left:
        sys.exit(f"stopped: {len(left)} identifying value(s) survived redaction; nothing was written")
    for path in write_record(record, args.out):
        print(path.as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main())
