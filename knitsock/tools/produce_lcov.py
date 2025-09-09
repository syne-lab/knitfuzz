import subprocess
import sys
from os import path

HOME = path.expanduser("~")
BIN_FILE = path.join(HOME, "knitafl/linux/vmlinux")


def addrmap(binary):
    try:
        result = subprocess.run(
            ["objdump", "-d", "--no-show-raw-insn", binary],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout
    except subprocess.CalledProcessError:
        return None


def resolve_addr(addres: str, binary):
    """Use addr2line to resolve an address to file:line."""
    try:
        result = subprocess.run(
            ["addr2line", "-e", binary],
            capture_output=True,
            text=True,
            check=True,
            input=addres,
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError:
        return None


def main():
    coverage: dict[str, dict[int, int]] = {}
    totallines = []
    for line in addrmap(BIN_FILE).splitlines():
        if line.find("__sanitizer_cov_trace_pc") != -1:
            totallines.append(line.split()[0].strip(":"))
    addrs = "\n".join(totallines)
    lineinfos = resolve_addr(addrs, BIN_FILE)

    for lineinfo in lineinfos.splitlines():
        if not lineinfo or lineinfo == "??:0":
            print(f"[!] Failed to resolve {lineinfo}")
            continue

        # format: "file:line"
        if ":" not in lineinfo:
            print(f"[!] Unexpected addr2line output: {lineinfo}")
            continue
        linefields = lineinfo.split(":")
        file = linefields[0]
        lineno = linefields[1]
        if lineno.isdigit():
            if file not in coverage:
                coverage[file] = {}
            coverage[file][int(lineno)] = 0

    with open(sys.argv[1]) as f:
        lineinfos = resolve_addr(f.read(), BIN_FILE)

    for lineinfo in lineinfos.splitlines():
        if not lineinfo or lineinfo == "??:0":
            print(f"[!] Failed to resolve {lineinfo}")
            continue

        # format: "file:line"
        if ":" not in lineinfo:
            print(f"[!] Unexpected addr2line output: {lineinfo}")
            continue
        linefields = lineinfo.split(":")
        file = linefields[0]
        lineno = linefields[1]
        if lineno.isdigit():
            if file not in coverage:
                coverage[file] = {}
            if int(lineno) not in coverage[file]:
                coverage[file][int(lineno)] = 0
            coverage[file][int(lineno)] += 1

    # Write LCOV output
    with open("lcov.info", "w") as out:
        files = set(coverage.keys())
        for f in files:
            out.write(f"SF:{f}\n")
            for line, count in sorted(coverage[f].items()):
                out.write(f"DA:{line},{count}\n")
            out.write("end_of_record\n")

    print("[+] Coverage written to lcov.info")


if __name__ == "__main__":
    main()
